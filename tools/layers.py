# /// script
# dependencies = ["pillow", "opencv-python-headless", "numpy", "scipy", "huggingface_hub"]
# ///
"""紙娃娃 v2 拆圖層＋自動驗收（CPU）。
   輸入：v2/raw/ 的人台與各素材（都已對齊到同一張 1024x1536 畫布）
   輸出：v2/doll/*.webp（512x768）、v2/doll/manifest.json、v2/qa/*（總覽圖、臉部特寫、驗收報告）

   疊法（由下往上）：背飾 → 後髮 → 人台(光頭的完整人) → 衣服 → 表情 → 前髮 → 頭飾
   每一層都是「跟人台不一樣的部分」，所以任何髮型 × 表情 × 衣服都疊得起來；
   新增素材只要在 gen.py 加一行、重跑兩支程式，驗收報告會告訴你有沒有破洞、白邊、舊眼睛露出、瀏海被砍、怪線。
   新增男生髮型時，名稱要加進 BOYHAIR。"""
import io, json, os, sys
import numpy as np, cv2
from PIL import Image, ImageFilter
from scipy import ndimage
from huggingface_hub import HfApi, hf_hub_download

REPO = "existfor/math-quest-assets"; RAW = "v2/raw/"; OUT = "v2/doll/"; QA = "v2/qa/"
BOYHAIR = ("short", "spiky", "curly", "topknot", "midpart", "sidepart")   # 其餘髮型是女生的
CW, CH = 1024, 1536; S = 0.5
api = HfApi()
files = api.list_repo_files(REPO, repo_type="dataset")
rawnames = sorted(f[len(RAW):-4] for f in files if f.startswith(RAW) and f.endswith(".png"))
def load(n): return np.asarray(Image.open(hf_hub_download(REPO, RAW + n + ".png", repo_type="dataset")).convert("RGB")).copy()
yy, xx = np.mgrid[0:CH, 0:CW]

# ---------- 工具 ----------
def bgmask(a):
    a = a.astype(int); light = (a.min(axis=2) > 232) & ((a.max(axis=2) - a.min(axis=2)) < 22)
    lab, _ = ndimage.label(light)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    return ndimage.binary_opening(np.isin(lab, list(border)), iterations=1)
def whiteish(a):   # 近白色（背景，或被頭髮、手臂圍起來的背景縫）
    a = a.astype(int); return (a.min(axis=2) > 232) & ((a.max(axis=2) - a.min(axis=2)) < 22)
def lab(a): return cv2.cvtColor(a, cv2.COLOR_RGB2LAB).astype(np.float32)
def dE(a, b): return np.sqrt(((lab(a) - lab(b)) ** 2).sum(2))
def keep_big(m, frac=0.002):
    l, n = ndimage.label(m)
    if not n: return m
    s = ndimage.sum(m, l, range(1, n + 1)); return np.isin(l, [i + 1 for i, v in enumerate(s) if v > frac * m.size])
def defringe(rgb, alpha):
    """去白邊：邊緣 4px 內偏白、低彩度的像素拿掉"""
    a0 = alpha > 0.5; edge = a0 & ~ndimage.binary_erosion(a0, iterations=4)
    c = rgb.astype(int); light = (c.min(2) > 200) & ((c.max(2) - c.min(2)) < 40)
    al = alpha.copy(); al[edge & light] = 0; return al
SKIN = {}
def skin_mask(rgb, g):
    ref = SKIN[g]; d = np.sqrt(((lab(rgb) - ref) ** 2).sum(2)); return d < 14
def tan(rgb, g):
    out = rgb.astype(float).copy(); m = skin_mask(rgb, g)
    out[m] = out[m] * np.array([0.80, 0.66, 0.55]); return out.clip(0, 255).astype(np.uint8)
def save(rgb, alpha, name, g=None, tanv=False):
    alpha = defringe(rgb, alpha)
    for suf, img in [("", rgb)] + ([("_tan", tan(rgb, g))] if tanv else []):
        a = Image.fromarray((np.clip(alpha, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
        im = Image.fromarray(img); im.putalpha(a); im = im.resize((int(CW * S), int(CH * S)), Image.LANCZOS)
        buf = io.BytesIO(); im.save(buf, "WEBP", quality=88); LAYERS[name + suf] = buf.getvalue(); PREVIEW[name + suf] = im
BGM = {}   # 各原圖的背景（縮成 512），破洞檢查用：原圖本來就是背景的縫（長髮和手臂之間）不算破洞
LAYERS, PREVIEW, MAN, REPORT = {}, {}, {"canvas": [int(CW * S), int(CH * S)], "genders": {}, "hair": {}}, {"problems": []}

# ---------- 人台 ----------
BASE, SIL, FACE, NECKY, FEAT, EYEB, MOUTHT, WINKY, MOUTHM, EYES, WINKC, EYES_TOP = {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}
for g in ("boy", "girl"):
    b = load(f"{g}_bald"); BASE[g] = b
    sil = ~bgmask(b); sil = keep_big(sil, 0.01); SIL[g] = sil
    # 臉：頭部（上半）的膚色連通區，填洞
    cand = (yy < 1000) & sil
    L = lab(b); center = L[600:700, CW // 2 - 40:CW // 2 + 40].reshape(-1, 3); ref = np.median(center, 0); SKIN[g] = ref
    sk = (np.sqrt(((L - ref) ** 2).sum(2)) < 16) & cand
    sk = ndimage.binary_closing(sk, iterations=4); sk = ndimage.binary_fill_holes(sk)
    l, _ = ndimage.label(sk); face = l == l[650, CW // 2]
    ys = np.nonzero(face.any(1))[0]; NECKY[g] = int(ys.max())          # 下巴最低點
    # 臉的範圍直接用「頭的實心剪影」（下巴以上、含耳朵）：用膚色去找會被睫毛、腮紅切斷，眼睛會變成破洞
    head = ndimage.binary_fill_holes(sil) & (yy <= NECKY[g])
    lh, _ = ndimage.label(head); face = lh == lh[650, CW // 2]
    FACE[g] = face
    # 五官區：眼睛（高度 > 40px 的深色區塊）的上緣到下巴、左右眼外眼角之間。
    # 髮型圖是千問重畫的，裡面的眼睛嘴巴會和人台差一點點，若被算進前髮層就會疊出「第二雙眼睛」。
    fin = ndimage.binary_erosion(face, iterations=8)
    nonskin = fin & (np.sqrt(((L - ref) ** 2).sum(2)) > 25) & (L[..., 0] < 140)   # 深色（眼睛、睫毛），排除腮紅
    # 眼睛 = 臉中間面積最大的兩塊深色區（耳朵連接線、輪廓線是細線，面積小，不會被誤認）
    lb, nb = ndimage.label(nonskin & (np.abs(xx - CW // 2) < 260)); eyes = np.zeros_like(nonskin)
    areas = ndimage.sum(nonskin, lb, range(1, nb + 1))
    for i in np.argsort(areas)[::-1][:2]: eyes |= lb == i + 1
    ey, ex = np.nonzero(eyes); EYES[g] = eyes; EYES_TOP[g] = int(ey.min())
    EYEB[g] = int(ey.max()) + 15
    # 嘴巴上緣：眼睛下面的深色區塊
    lm, _ = ndimage.label(fin & (L[..., 0] < 140) & (yy > ey.max() + 5) & (np.abs(xx - CW // 2) < 120))
    my = np.nonzero(lm > 0)[0]; MOUTHT[g] = int(my.min()) if len(my) else EYEB[g] + 60
    WINKY[g] = EYEB[g] + 50                             # 眨眼換到這條線為止：蓋住整隻眼睛和腮紅上半
    MOUTHM[g] = ndimage.binary_dilation(lm > 0, iterations=22)
    # 五官區 = 人台的兩隻眼睛和嘴巴各外擴 22px（不是整塊矩形：長髮、側邊髮束本來就會垂在臉旁，不能被砍）
    FEAT[g] = fin & (ndimage.binary_dilation(eyes, iterations=22) | MOUTHM[g])
    # 眨眼替換區：左眼那一側、眼睛下方 50px 以上；臉中線兩側 30px（鼻子）和嘴巴周圍一大塊都保留人台
    # 但左眼本身（外擴 20px）一定要整隻換掉：男生嘴巴離眼睛近，嘴巴保留區會切到眼睛下半，露出半隻舊眼睛
    leye = ndimage.binary_dilation(eyes & (xx < CW // 2), iterations=20)
    WINKC[g] = (((xx < CW // 2 - 30) & (yy < WINKY[g]) & ~((yy >= MOUTHT[g] - 35) & (np.abs(xx - CW // 2) < 170)) & ~MOUTHM[g]) | leye)
    print(g, "eyes y", ey.min(), ey.max(), "x", ex.min(), ex.max(), "mouth_top", MOUTHT[g], "wink_y", WINKY[g])
    ys = np.nonzero(face.any(1))[0]
    xs = np.nonzero(face.any(0))[0]
    MAN["genders"][g] = {"head_top": int(np.nonzero(sil[:, CW // 2])[0].min() * S), "chin": int(NECKY[g] * S),
                         "face_box": [int(xs.min() * S), int(ys.min() * S), int(xs.max() * S), int(ys.max() * S)],
                         "hairs": [], "faces": ["smile"], "outfits": ["tee"]}
    save(b, sil.astype(float), f"base_{g}", g, tanv=True); BGM[f"base_{g}"] = whiteish(b)

# ---------- 表情：只取臉裡面改變的部分 ----------
REF = {}
for n in rawnames:
    if not n.startswith("face_") or n.endswith("_wink"): continue
    _, g, e = n.split("_"); im = load(n)
    # 只用平移再對一次：參考頭的外輪廓（表情不會改輪廓），千問常把整張臉上下挪 10～20px
    hsil = SIL[g] & (yy < NECKY[g])
    ring = (ndimage.binary_dilation(hsil, iterations=6) & ~ndimage.binary_erosion(hsil, iterations=6) & (yy < NECKY[g] - 60))
    a_ = cv2.cvtColor(BASE[g], cv2.COLOR_RGB2GRAY).astype(np.float32); b_ = cv2.cvtColor(im, cv2.COLOR_RGB2GRAY).astype(np.float32)
    w_ = np.eye(2, 3, dtype=np.float32)
    try:
        _, w_ = cv2.findTransformECC(a_, b_, w_, cv2.MOTION_TRANSLATION, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-6), ring.astype(np.uint8) * 255, 5)
        if abs(w_[0, 2]) < 40 and abs(w_[1, 2]) < 40:
            im = cv2.warpAffine(im, w_, (CW, CH), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderValue=(255, 255, 255))
    except cv2.error:
        w_ = np.eye(2, 3, dtype=np.float32)
    inner = ndimage.binary_erosion(FACE[g], iterations=8)
    ch = (dE(im, BASE[g]) > 8) & inner
    ch = keep_big(ch, 0.0002)
    reg = ndimage.binary_erosion(FACE[g], iterations=12)        # 整個臉的裡面都用新表情，不留人台的五官（避免疊出兩雙眼睛）
    if e == "closed":
        # 眨眼 = 閉眼版的左半臉（含左眼、左腮紅），切線在鼻樑和嘴巴上方，用 12px 寬的漸層融合，腮紅不會被切一半
        cut = WINKC[g]
        soft = ndimage.gaussian_filter(cut.astype(float), 6)
        alpha = np.clip(soft, 0, 1) * reg; e = "wink"
        # 自檢：眨眼只准改左眼附近；其他地方（嘴角、鼻子）若跟人台不一樣，代表閉眼版的嘴巴/鼻子被帶進來了
        res = (BASE[g] * (1 - alpha[..., None]) + im * alpha[..., None]).astype(np.uint8)
        leye = EYES[g] & (xx < CW // 2); outside = reg & (yy > EYEB[g]) & ~ndimage.binary_dilation(leye, iterations=25)   # 只看眼睛以下（鼻子、嘴角）；眉毛跟著眨眼動是正常的
        dark2 = (lab(res)[..., 0] < 150) | (lab(BASE[g])[..., 0] < 150)          # 只算線條（深色），腮紅深淺不同是正常的
        stray = int(((dE(res, BASE[g]) > 25) & outside & dark2).sum())
        REPORT.setdefault("wink_stray_px", {})[g] = stray
        if stray > 40: REPORT["problems"].append(f"face_{g}_wink: 左眼以外有 {stray}px 被閉眼版改到（嘴角或鼻子會有怪線）")
    else:
        core = ndimage.binary_erosion(reg, iterations=2)
        alpha = np.clip(ndimage.gaussian_filter(core.astype(float), 1.5) * 1.6, 0, 1) * inner     # 實心＋2px 柔邊，人台的五官不會透出來
    REF[f"{g}/{e}"] = (im, alpha)
    # 結構自檢：要換掉的那隻（或兩隻）人台眼睛，必須 100% 被新表情蓋住，不然就會露出半隻舊眼睛
    swap = EYES[g] & ((xx < CW // 2) if e == "wink" else True)
    leak = int((swap & (alpha < 0.95)).sum())
    REPORT.setdefault("eye_leak_px", {})[f"{g}/{e}"] = leak
    if leak > 30: REPORT["problems"].append(f"face_{g}_{e}: 人台眼睛有 {leak}px 沒被蓋住（會露出舊眼睛）")
    save(im, alpha, f"face_{g}_{e}", g, tanv=True); MAN["genders"][g]["faces"].append(e)
    REPORT[f"face_{g}_{e}"] = {"changed_px": int(ch.sum()), "shift": [round(float(w_[0, 2]), 1), round(float(w_[1, 2]), 1)]}

# ---------- 衣服：脖子以下改變的部分（含袖子、手臂、變寬的裙子）----------
for n in rawnames:
    if not n.startswith("outfit_"): continue
    _, g, o = n.split("_"); im = load(n); b = BASE[g]
    sil = keep_big(~bgmask(im), 0.01)
    zone = yy > NECKY[g] - 25
    ch = ((dE(im, b) > 10) & zone & (sil | SIL[g]))
    ch = ndimage.binary_closing(keep_big(ch, 0.0005), iterations=3)
    ch = ndimage.binary_fill_holes(ch) & zone
    ch = ndimage.binary_dilation(ch, iterations=3) & zone & (sil | SIL[g])
    al = (ch & sil)
    # 人台有、這件衣服沒有的地方：8px 以內的窄縫用最近的衣服顏色補起來，蓋住人台
    hole = SIL[g] & ~sil & zone
    near = hole & ndimage.binary_dilation(al, iterations=8)
    if near.any() and al.any():
        src = ndimage.binary_erosion(al, iterations=2)
        _, (iy, ix) = ndimage.distance_transform_edt(~src, return_indices=True)
        im = im.copy(); im[near] = im[iy[near], ix[near]]; al = al | near
    hole = hole & ~near
    al = al.astype(float)
    BGM[f"outfit_{g}_{o}"] = whiteish(im)
    save(im, al, f"outfit_{g}_{o}", g, tanv=True); MAN["genders"][g]["outfits"].append(o)
    REPORT[f"outfit_{g}_{o}"] = {"changed_px": int(ch.sum()), "base_shows_outside": int(hole.sum())}
    if hole.sum() > 600: REPORT["problems"].append(f"outfit_{g}_{o}: 人台有 {int(hole.sum())} px 露在衣服外（衣服比人台窄）")

# ---------- 髮型：比光頭多出來的部分，分前髮／後髮 ----------
for n in rawnames:
    if not n.startswith("hair_"): continue
    h = n[5:]; im = load(n)
    g = "boy" if h in BOYHAIR else "girl"
    b = BASE[g]; sil = keep_big(~bgmask(im), 0.01)
    c = im.astype(int); dark = (c.max(2) < 150)            # 頭髮或輪廓線
    ch = (dE(im, b) > 12) & sil & (yy < 1350)
    ch = keep_big(ndimage.binary_opening(ch, iterations=1), 0.0003)
    # 只留跟深色頭髮連在一起的區塊（髮圈等配色也算在內）
    l, k = ndimage.label(ndimage.binary_dilation(ch, iterations=2))
    keep = set(np.unique(l[ch & dark])) - {0}; hair = np.isin(l, list(keep)) & sil
    wh = whiteish(im)
    hair = hair | (ndimage.binary_fill_holes(ndimage.binary_closing(hair, iterations=2)) & sil & ~wh)   # 補洞但不補「圈起來的背景」（髮髻圈圈中間）
    # 只留連到頭上的頭髮（脖子以下單獨出現的區塊，多半是身體邊線沒對齊，不是頭髮）
    l2, _ = ndimage.label(hair); keep2 = set(np.unique(l2[hair & (yy < NECKY[g] + 20)])) - {0}
    hair = np.isin(l2, list(keep2))
    # 頭髮不會是膚色：千問重畫的臉（腮紅、眉毛周圍）跟人台差一點點就會被當成「有變」，先排除
    skinlike = np.sqrt(((lab(im) - SKIN[g]) ** 2).sum(2)) < 30
    hair = hair & ~skinlike
    # 細線（位移了幾 px 的耳朵輪廓、衣領線、身體外框）去掉：只留粗區塊和它旁邊 3px（頭髮自己的外框線）。
    # 不要用「頭髮色」直接篩：頭髮的反光、髮飾（髮圈、花、金簪）顏色都不像頭髮，會被誤砍成禿一塊。
    hair = hair & ndimage.binary_dilation(ndimage.binary_opening(hair, iterations=3), iterations=3)
    hc = np.median(lab(im)[hair & (yy < NECKY[g]) & dark & (c.max(2) > 45)], 0) if (hair & (yy < NECKY[g]) & dark).any() else None
    near_hair = (np.sqrt(((lab(im) - hc) ** 2).sum(2)) < 22) if hc is not None else dark
    core = ndimage.binary_opening(hair & near_hair, iterations=5)          # 真正的頭髮：頭髮色、而且夠粗（眉毛、線條都不夠粗）
    l3, _ = ndimage.label(hair); keep3 = set(np.unique(l3[core])) - {0}
    hair = np.isin(l3, list(keep3))
    # 身體範圍裡（脖子以下）只收「確實蓋在身體上的粗髮束」旁 4px（側馬尾、垂在胸前的捲髮和它們的外框、髮圈）。
    # 只是貼著手臂垂在身體兩側的長髮，進到身體裡只有幾 px，不算——不然人台的身體外框會被一起帶進前髮層，畫在衣服上
    onbody = ndimage.binary_opening(core & SIL[g] & (yy > NECKY[g] + 10), iterations=6)
    frontok = ndimage.binary_dilation(onbody, iterations=4)
    # 身體裡面、又不在粗髮束旁的東西（人台外框線、衣服色差）直接丟掉；身體外面的照常當後髮
    hair = hair & ~(SIL[g] & (yy > NECKY[g] + 10) & ~frontok)
    # 頭髮裡的洞補回來：小洞（反光、髮絲間隙，< 800px）一律補；大洞只有「不是背景白、也不是皮膚」才補（髮髻圈圈中間、臉不補）
    hl_, nh_ = ndimage.label(ndimage.binary_fill_holes(hair) & ~hair)
    if nh_:
        sz = ndimage.sum(np.ones_like(hair), hl_, range(1, nh_ + 1))
        whf = ndimage.mean(wh | skinlike, hl_, range(1, nh_ + 1))
        hair = hair | np.isin(hl_, [i + 1 for i in range(nh_) if sz[i] < 800 or whf[i] < 0.3])
    # 臉的範圍裡（眼睛上緣以下：臉頰、耳朵、下巴）只留粗頭髮旁 3px：千問重畫、位移幾 px 的耳朵弧線、下巴線不准進前髮層（會變雙線）
    lowface = ndimage.binary_dilation(FACE[g], iterations=10) & (yy > EYES_TOP[g] - 20)
    thick = core | (ndimage.binary_opening(hair & dark, iterations=2) & (yy > MOUTHT[g] + 40))   # 下巴兩側粗的深色區（妹妹頭內側陰影）也算頭髮；耳朵高度不算（耳朵弧線會混進來）
    hair = hair & ~(lowface & ~ndimage.binary_dilation(thick, iterations=3))
    # 人台剪影外面（下巴和頭髮之間原本是背景的縫）有顏色的像素一定是頭髮：補回來，不然會露出背景破洞
    hair = hair | (lowface & ~SIL[g] & sil & ~wh & ndimage.binary_dilation(hair, iterations=6))
    # 千問有時把頭髮畫得比光頭小一圈 → 人台的頭皮從頭髮上緣露出來（像戴了一條膚色髮箍）。
    # 眉毛以上、頭頂外圈的頭皮（人台頭的外框往內 6～60px，外框線本身保留當頭髮外框）沒被頭髮蓋到的，用最近的頭髮顏色補滿。
    scalp = (ndimage.binary_erosion(FACE[g], iterations=6) & ~ndimage.binary_erosion(FACE[g], iterations=60)
             & (yy < EYES_TOP[g] - 70) & ~hair)         # 只補頭頂外圈 60px 的帶狀（露額頭的髮型，額頭不會被誤補）
    if scalp.any() and core.any():
        _, (iy, ix) = ndimage.distance_transform_edt(~core, return_indices=True)
        im = im.copy(); im[scalp] = im[iy[scalp], ix[scalp]]; hair = hair | scalp
    REPORT.setdefault("hair_scalp_filled", {})[h] = int(scalp.sum())
    # 後髮：脖子以下、在人台身體外面的部分（畫在身體後面）
    back = hair & (yy > NECKY[g] + 10) & ~frontok          # 脖子以下：蓋在身體上的粗髮束算前髮，其餘（身體兩側、後面）都是後髮
    front = hair & ~back & ~FEAT[g]          # 前髮不准帶五官（瀏海不會蓋到眼睛以下）
    front = front & ~((yy > NECKY[g]) & (dE(im, b) < 14) & ~core)   # 脖子以下跟人台一模一樣的像素（衣領、身體線）不放進前髮層
    cf = core & FEAT[g]                                     # 只算「和五官區外的頭髮連在一起」的粗頭髮被切掉多少（重畫的眼睛、嘴巴本來就該切，不算）
    removed = int(ndimage.binary_propagation(cf & ndimage.binary_dilation(core & ~FEAT[g], iterations=2), mask=cf).sum())
    REPORT.setdefault("hair_feat_removed", {})[h] = removed
    if removed > 4000: REPORT["problems"].append(f"hair_{h}: 五官區切掉 {removed}px 頭髮（五官區抓錯，瀏海可能被砍）")
    # 後髮塞到身體底下 6px，避免和身體之間留縫
    back_ext = back | (ndimage.binary_dilation(back, iterations=6) & SIL[g] & (yy > NECKY[g] + 10) & (dE(im, b) > 12))
    back_ext = back_ext | (ndimage.binary_dilation(back, iterations=8) & hair)     # 往上和前髮重疊 8px，接縫不會透出一條細線
    # 最後補縫：前髮＋後髮＋人台疊起來後，被圍住的空隙若在髮型原圖裡不是背景白（例如下巴和頭髮之間），一律補進後髮層（後髮在人台底下，補多了也不會蓋到臉）
    un = front | back_ext | SIL[g]
    gap = ndimage.binary_fill_holes(un) & ~un & ~wh & sil
    gap = ndimage.binary_dilation(gap, iterations=2) & ~wh & sil & ~front
    back_ext = back_ext | gap; back = back | gap
    REPORT.setdefault("hair_gap_filled", {})[h] = int(gap.sum())
    save(im, front.astype(float), f"hair_{h}"); BGM[f"hair_{h}"] = whiteish(im)
    if back.sum() > 2000: save(im, back_ext.astype(float), f"hairb_{h}")
    ys, xs = np.nonzero(hair[:, CW // 2 - 60:CW // 2 + 60])
    top = int(ys.min()) if len(ys) else 0
    hx = np.nonzero(hair.any(0))[0]
    MAN["hair"][h] = {"gender": g, "back": bool(back.sum() > 2000), "crown_y": int(top * S),
                      "width": int((hx.max() - hx.min()) * S) if len(hx) else 0}
    MAN["genders"][g]["hairs"].append(h)
    REPORT[n] = {"front_px": int(front.sum()), "back_px": int(back.sum()), "crown_y": top}

# ---------- 自動驗收：所有組合疊一次 ----------
def comp(names):
    c = Image.new("RGBA", (int(CW * S), int(CH * S)), (0, 0, 0, 0))
    for n in names:
        if n in PREVIEW: c.alpha_composite(PREVIEW[n])
    return c
def shrinkm(m): return np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize((int(CW * S), int(CH * S)), Image.NEAREST)) > 0
def check(c, legit=None):
    a = np.asarray(c)[..., 3] > 128
    holes = ndimage.binary_fill_holes(a) & ~a
    if legit is not None: holes = holes & ~ndimage.binary_dilation(legit, iterations=2)
    holes = keep_big(holes, 0.00003)                     # 小於 ~12px 的不算
    rgb = np.asarray(c)[..., :3].astype(int)
    edge = a & ~ndimage.binary_erosion(a, iterations=2)
    white = edge & (rgb.min(2) > 225) & ((rgb.max(2) - rgb.min(2)) < 25)
    return int(holes.sum()), int(white.sum())
# 臉部自檢：疊好的成品，臉（五官＋腮紅區）要跟「這個表情原本該長的樣子」一致
#   大笑 → 千問的大笑原圖；微笑 → 人台；眨眼 → 左半閉眼原圖、右半人台。被頭髮蓋住的地方不算。
#   差異大的像素 > 0.5% 就列為問題（抓：眼睛被挖洞露出人台的眼睛、疊出兩雙眼、腮紅被切）
def small(a): return np.asarray(Image.fromarray(a).resize((int(CW * S), int(CH * S)), Image.LANCZOS)).astype(np.uint8)
def shrink(m): return np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize((int(CW * S), int(CH * S)), Image.NEAREST)) > 0
EXPECT = {}
for g in ("boy", "girl"):
    EXPECT[f"{g}/smile"] = small(BASE[g])
    if f"{g}/laugh" in REF: EXPECT[f"{g}/laugh"] = small(REF[f"{g}/laugh"][0])
    if f"{g}/wink" in REF:
        cl = REF[f"{g}/wink"][0].copy(); m = ~WINKC[g]; cl[m] = BASE[g][m]
        EXPECT[f"{g}/wink"] = small(cl)
    wc = WINKC[g]; band = ndimage.binary_dilation(wc, iterations=14) & ~ndimage.binary_erosion(wc, iterations=14)
    ZONE = {}
    ZONE[g] = shrink(ndimage.binary_erosion(FACE[g], iterations=14) & (yy >= EYEB[g] - 140) & ~band)
    EXPECT[g + "_zone"] = ZONE[g]
FACECROPS = {"boy": [], "girl": []}
def face_check(c, g, e, h):
    a = np.asarray(c).astype(np.uint8); hairA = np.asarray(PREVIEW[f"hair_{h}"])[..., 3] > 12
    z = EXPECT[g + "_zone"] & ~ndimage.binary_dilation(hairA, iterations=2)
    d = dE(a[..., :3].copy(), EXPECT[f"{g}/{e}"][..., :3].copy())
    bad = (d > 25) & z
    return round(100 * bad.sum() / max(1, z.sum()), 2)
sheets = {}
for g in ("boy", "girl"):
    G = MAN["genders"][g]; tiles = []
    for h in G["hairs"]:
        for i, o in enumerate(G["outfits"]):
            for e in G["faces"]:
                names = ([f"hairb_{h}"] if MAN["hair"][h]["back"] else []) + [f"base_{g}"] + \
                        ([f"outfit_{g}_{o}"] if o != "tee" else []) + ([f"face_{g}_{e}"] if e != "smile" else []) + [f"hair_{h}"]
                legit = shrinkm(BGM[f"hair_{h}"] & BGM[f"outfit_{g}_{o}" if o != "tee" else f"base_{g}"])
                c = comp(names); hl, wh = check(c, legit)
                key = f"{g}/{h}/{o}/{e}"; fb = face_check(c, g, e, h) if o == "tee" else None
                REPORT[key] = {"holes": hl, "white_edge": wh, "face_mismatch_pct": fb}
                if hl > 40 or wh > 150: REPORT["problems"].append(f"{key}: 破洞 {hl}px、白邊 {wh}px")
                if fb is not None and fb > 0.5: REPORT["problems"].append(f"{key}: 臉和表情原圖不一致 {fb}%（可能有雙眼／破洞／腮紅被切）")
                if o == "tee":   # 臉部特寫（給人眼複查）
                    bx = MAN["genders"][g]["face_box"]; FACECROPS[g].append(c.crop((bx[0] - 10, bx[1] - 70, bx[2] + 10, bx[3] + 10)))
                if e == G["faces"][i % len(G["faces"])]: tiles.append(c)
    cols = len(G["outfits"]); rows = max(1, len(tiles) // cols)
    tw, th = 256, 384
    sheet = Image.new("RGB", (tw * cols, th * rows), (90, 140, 110))
    for k, t in enumerate(tiles):
        bg = Image.new("RGBA", t.size, (90, 140, 110, 255)); bg.alpha_composite(t)
        sheet.paste(bg.convert("RGB").resize((tw, th)), ((k % cols) * tw, (k // cols) * th))
    sheets[g] = sheet
    fc = FACECROPS[g]; fw, fh = fc[0].size; ncol = len(G["faces"])
    fs = Image.new("RGB", (fw * ncol, fh * ((len(fc) + ncol - 1) // ncol)), (90, 140, 110))
    for k, t in enumerate(fc):
        bg = Image.new("RGBA", t.size, (90, 140, 110, 255)); bg.alpha_composite(t); fs.paste(bg.convert("RGB"), ((k % ncol) * fw, (k // ncol) * fh))
    sheets[g + "_faces"] = fs

# 單一圖層檢查表（規範第 3 條）：每個髮型的前髮、後髮各一格，淺灰底，看有沒有混進眼睛弧線、耳朵輪廓、身體外框
hl_names = sorted(n for n in PREVIEW if n.startswith(("hair_", "hairb_")))
ls = Image.new("RGB", (256 * 6, 384 * ((len(hl_names) + 5) // 6)), (215, 215, 215))
for k, n in enumerate(hl_names):
    t = Image.new("RGBA", (512, 768), (215, 215, 215, 255)); t.alpha_composite(PREVIEW[n])
    ls.paste(t.convert("RGB").resize((256, 384)), ((k % 6) * 256, (k // 6) * 384))
sheets["layers_hair"] = ls

# ---------- 打包成幾張大圖（方便一次下載到別的環境，例如試玩版）----------
names = sorted(PREVIEW); per = 12; sprites = {}; idx = {}
for k in range(0, len(names), per):
    grp = names[k:k + per]; sp = Image.new("RGBA", (512 * 4, 768 * 3), (0, 0, 0, 0))
    for j, n in enumerate(grp):
        sp.paste(PREVIEW[n], ((j % 4) * 512, (j // 4) * 768)); idx[n] = [k // per, j % 4, j // 4]
    buf = io.BytesIO(); sp.save(buf, "WEBP", lossless=True, quality=60); sprites[k // per] = buf.getvalue()

# ---------- 上傳 ----------
from huggingface_hub import CommitOperationAdd
ops = [CommitOperationAdd(path_in_repo=OUT + n + ".webp", path_or_fileobj=v) for n, v in LAYERS.items()]
ops.append(CommitOperationAdd(path_in_repo=OUT + "manifest.json", path_or_fileobj=json.dumps(MAN, ensure_ascii=False, indent=1).encode()))
for g, sh in sheets.items():
    buf = io.BytesIO(); sh.save(buf, "JPEG", quality=88); ops.append(CommitOperationAdd(path_in_repo=QA + f"sheet_{g}.jpg", path_or_fileobj=buf.getvalue()))
for k, v in sprites.items(): ops.append(CommitOperationAdd(path_in_repo=OUT + f"sprite_{k}.webp", path_or_fileobj=v))
ops.append(CommitOperationAdd(path_in_repo=OUT + "sprites.json", path_or_fileobj=json.dumps(idx).encode()))
ops.append(CommitOperationAdd(path_in_repo=QA + "report.json", path_or_fileobj=json.dumps(REPORT, ensure_ascii=False, indent=1).encode()))
api.create_commit(REPO, repo_type="dataset", operations=ops, commit_message="doll v2 layers + QA")
print("layers", len(LAYERS), "problems", len(REPORT["problems"]))
for p in REPORT["problems"][:40]: print(" -", p)
print("hair_feat_removed", REPORT.get("hair_feat_removed"), "eye_leak", REPORT.get("eye_leak_px"), "wink_stray", REPORT.get("wink_stray_px"))
print("face_mismatch", {k: v["face_mismatch_pct"] for k, v in REPORT.items() if isinstance(v, dict) and v.get("face_mismatch_pct") is not None})
print(json.dumps(MAN, ensure_ascii=False)[:1500])
