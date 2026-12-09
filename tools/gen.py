# /// script
# dependencies = ["torch", "torchvision", "diffusers @ git+https://github.com/huggingface/diffusers", "transformers", "accelerate", "peft", "pillow", "opencv-python-headless", "numpy", "huggingface_hub", "safetensors", "sentencepiece"]
# ///
"""紙娃娃 v2 生圖（GPU）：從標準人台用千問修出所有素材，每張自動對齊回人台，存到 v2/raw/。
   只負責生圖和對齊；拆圖層、驗收在 layers.py（CPU）。
   用法：python gen.py [項目名稱 ...]   不給就全做；已存在的會跳過（加 --force 重做）"""
import io, json, sys, time, urllib.request
import numpy as np, cv2, torch
from PIL import Image
from diffusers import QwenImageEditPlusPipeline
from huggingface_hub import HfApi, hf_hub_download

REPO = "existfor/math-quest-assets"; RAW = "v2/raw/"
CW, CH = 1024, 1536
BASE_URL = "https://mcp-tools-z-image-turbo.hf.space/--replicas/ll88z/gradio_api/file=/tmp/gradio/b806b0051f9cb37c7c34286e911431062dccc5c6b422fceab47eefa8154c4b55/image.webp"
api = HfApi()
KEEP = ("Keep everything else exactly the same: the same character, same face shape, same body proportions, same pose, "
        "same arms and hands, same position and size in the image, same art style, same thick dark outline, plain white background.")

# 每一項：(來源, 提示詞, 對齊時參考的「沒改到」區域)
# 區域：'all' 全身、'body' 脖子以下、'head' 脖子以上
ITEMS = {
    "boy_bald":   ("seed", "Remove all the hair completely so the head is bald with smooth skin on the scalp and no hair at all. " + KEEP, "body"),
    "girl_bald":  ("boy_bald", "Make this bald child a cute girl: a slim oval V-shaped face with a small softly pointed chin, long curled eyelashes, "
                   "slightly bigger sparkly eyes, small pink lips. The head stays completely bald with no hair. " + KEEP, "body"),
    # 髮型（從光頭人台加頭髮）
    "hair_short": ("boy_bald", "Give the child short neat fluffy dark brown hair with soft bangs. " + KEEP, "body"),
    "hair_spiky": ("boy_bald", "Give the child short spiky dark brown hair sticking up. " + KEEP, "body"),
    "hair_curly": ("boy_bald", "Give the child short curly dark brown hair. " + KEEP, "body"),
    "hair_tails": ("girl_bald", "Give the girl long dark brown twin tails tied high with pink hair ties and cute bangs; the tails hang down beside the body to the waist. " + KEEP, "body"),
    "hair_bob":   ("girl_bald", "Give the girl a cute dark brown bob haircut with straight bangs, chin length. " + KEEP, "body"),
    "hair_bun":   ("girl_bald", "Give the girl a cute dark brown hairstyle: a round bun on top of the head, wispy bangs and two thin face-framing locks beside the cheeks. " + KEEP, "body"),
    # 新髮型（商城販售，2026-12-09）
    "hair_topknot":  ("boy_bald", "Give the boy short dark brown hair on the sides and a small round topknot bun tied on the very top of the head, with short soft bangs. " + KEEP, "body"),
    "hair_midpart":  ("boy_bald", "Give the boy dark brown ear-length hair parted in the middle with soft curtain bangs and the ends slightly flipped out. " + KEEP, "body"),
    "hair_sidepart": ("boy_bald", "Give the boy a neat short dark brown side-parted hairstyle combed smoothly to one side, like a little gentleman. " + KEEP, "body"),
    "hair_longcurl": ("girl_bald", "Give the girl very long dark brown wavy curly princess hair with soft bangs; the long curls flow down behind the shoulders and beside the body to the waist. " + KEEP, "body"),
    "hair_sidetail": ("girl_bald", "Give the girl soft bangs and a low side ponytail of dark brown hair tied with a pink scrunchie, draped forward over her left shoulder down to the chest. " + KEEP, "body"),
    "hair_palace":   ("girl_bald", "Give the girl an elegant ancient Chinese princess palace hairstyle in dark brown: two round looped buns on top of the head decorated with small pink flower hairpins and a little gold hairpin, soft bangs, and long straight hair flowing down behind the back. " + KEEP, "body"),
    # 表情（從光頭人台改表情；微笑就是人台本身；眨眼由 layers.py 用「閉眼」的一隻眼合成，千問直接畫眨眼不穩）
    "face_boy_laugh":  ("boy_bald", "Change only the facial expression to a big happy laugh with the mouth wide open and both eyes open. " + KEEP, "body"),
    "face_boy_closed": ("boy_bald", "Change only the eyes: both eyes happily closed as curved lines like a content smile. " + KEEP, "body"),
    "face_girl_laugh": ("girl_bald", "Change only the facial expression to a big happy laugh with the mouth wide open and both eyes open. " + KEEP, "body"),
    "face_girl_closed": ("girl_bald", "Change only the eyes: both eyes happily closed as curved lines with eyelashes, like a content smile. " + KEEP, "body"),
}
OUTFITS = {
    "sailor": "a navy blue sailor uniform top with a white-striped sailor collar and red neck scarf, navy shorts, white socks, dark brown shoes",
    "track":  "a red zip-up track jacket with white stripes on the sleeves, long red track pants, white sneakers",
    "pjs":    "light yellow pajamas with little star prints, long sleeves and long pants, fluffy white slippers",
    "dress":  "a pink short-sleeve dress with a white round collar that reaches the knees, white socks, pink shoes",
}
OUTFITS.update({   # 新衣（2026-12-09）
    "dino":  "a cute green dinosaur onesie costume with a cream belly panel, soft yellow spikes along the outside of the arms, a short green tail, green footie slippers and a simple round collar; no hood, nothing on the head, nothing beside the head",
    "astro": "a white puffy astronaut suit with light blue and orange details and a small star patch on the chest, white chunky space boots, no helmet",
})
GOUT = {  # 依性別不同的版本（同一件商品）
    "dreamy": {"girl": "a dreamy pastel lavender tulle fairy dress with tiny silver star sparkles, a sheer layered skirt to the knees, silver ballet flats",
               "boy":  "a dreamy pastel lavender tunic with tiny silver stars, a short sheer starry cape on the shoulders, light gray pants, silver shoes"},
    "royal":  {"girl": "a pink princess ball gown with puffy short sleeves, a fitted bodice with a small bow, and a full ruffled skirt down to the ankles, pink shoes",
               "boy":  "a little prince outfit: a royal blue jacket with gold buttons and gold shoulder epaulettes, a red sash across the chest, white pants, black boots"},
}
for g in ("boy", "girl"):
    for o, d in GOUT.items():
        ITEMS[f"outfit_{g}_{o}"] = (f"{g}_bald", f"Change only the clothes to {d[g]}. Keep the bald head and the face unchanged. " + KEEP, "head")
for g in ("boy", "girl"):
    for o, desc in OUTFITS.items():
        ITEMS[f"outfit_{g}_{o}"] = (f"{g}_bald", f"Change only the clothes to {desc}. Keep the bald head and the face unchanged. " + KEEP, "head")

def gray(im): return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2GRAY).astype(np.float32)
def region_mask(kind):
    m = np.zeros((CH, CW), np.uint8)
    if kind == "body": m[1000:1500, 150:870] = 255
    elif kind == "head": m[300:900, 200:820] = 255
    else: m[:, :] = 255
    return m
def register(ref, out, kind):
    """把千問的輸出對回參考圖（千問會整張縮小約 5%、位移幾十 px）。回傳 (對齊後的圖, 分數)"""
    a, b = gray(ref), gray(out)
    best = None
    for init_s in (1.0, 0.95, 1.05):
        w = np.array([[init_s, 0, CW * (1 - init_s) / 2], [0, init_s, CH * (1 - init_s) / 2]], np.float32)
        try:
            cc, w = cv2.findTransformECC(a, b, w, cv2.MOTION_AFFINE,
                                         (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 300, 1e-6), region_mask(kind), 5)
        except cv2.error:
            continue
        if best is None or cc > best[0]: best = (cc, w)
    if best is None: return None, 0.0
    cc, w = best
    al = cv2.warpAffine(np.asarray(out), w, (CW, CH), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                        borderMode=cv2.BORDER_CONSTANT, borderValue=(255, 255, 255))
    return Image.fromarray(al), float(cc)

def upload(im, name):
    buf = io.BytesIO(); im.save(buf, "PNG")
    api.upload_file(path_or_fileobj=buf.getvalue(), path_in_repo=RAW + name + ".png", repo_id=REPO, repo_type="dataset")
def existing():
    try: return {f.split("/")[-1][:-4] for f in api.list_repo_files(REPO, repo_type="dataset") if f.startswith(RAW) and f.endswith(".png")}
    except Exception: return set()
def fetch(name):
    return Image.open(hf_hub_download(REPO, RAW + name + ".png", repo_type="dataset", force_download=True)).convert("RGB")

args = [a for a in sys.argv[1:] if not a.startswith("--")]; force = "--force" in sys.argv
cands = "--cands" in sys.argv; CANDS = {}      # 候選模式：每個種子都存到 v2/cand/，並輸出 v2/qa/cand_doll.jpg 給人挑
todo = args or list(ITEMS)
allf = existing(); have = allf if not force else set()   # --force 只重畫指定項目，不會重抓種子圖
t0 = time.time()
if "seed" not in allf:
    raw = Image.open(io.BytesIO(urllib.request.urlopen(BASE_URL).read())).convert("RGB")
    seed = Image.new("RGB", (CW, CH), (255, 255, 255)); seed.paste(raw, ((CW - raw.width) // 2, 230)); upload(seed, "seed"); have.add("seed")
pipe = QwenImageEditPlusPipeline.from_pretrained("Qwen/Qwen-Image-Edit-2511", torch_dtype=torch.bfloat16).to("cuda")
pipe.load_lora_weights("lightx2v/Qwen-Image-Edit-2511-Lightning", weight_name="Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors")
pipe.fuse_lora()
print("model ready", round(time.time() - t0), "s", flush=True)
cache, report = {}, {}
def get(name):
    if name not in cache: cache[name] = fetch(name)
    return cache[name]
# 依相依順序做（人台先）
order = sorted(todo, key=lambda k: 0 if k == "boy_bald" else 1 if k == "girl_bald" else 2)
for name in order:
    if name in have: print("skip", name); continue
    src, prompt, kind = ITEMS[name]
    ref = get(src)
    best = None
    for seed in (7, 21, 42, 77):
        with torch.inference_mode():
            out = pipe(image=[ref], prompt=prompt, negative_prompt=" ", generator=torch.manual_seed(seed),
                       num_inference_steps=4, true_cfg_scale=1.0, guidance_scale=1.0, height=CH, width=CW).images[0].convert("RGB")
        if out.size != (CW, CH): out = out.resize((CW, CH), Image.LANCZOS)
        al, cc = register(ref, out, kind)
        print(name, "seed", seed, "cc", round(cc, 4), flush=True)
        if cands and al is not None:
            CANDS.setdefault(name, []).append((seed, cc, al))
            buf = io.BytesIO(); al.save(buf, "PNG")
            api.upload_file(path_or_fileobj=buf.getvalue(), path_in_repo=f"v2/cand/{name}/{seed}.png", repo_id=REPO, repo_type="dataset")
        if al is not None and (best is None or cc > best[1]): best = (al, cc, seed)
        if cc >= 0.97 and not cands: break        # 夠準就不再重抽（候選模式四張都畫）
    upload(best[0], name); cache[name] = best[0]
    report[name] = {"cc": round(best[1], 4), "seed": best[2]}
if CANDS:
    from PIL import ImageDraw
    T = 340; rows = list(CANDS.items()); n = max(len(v) for _, v in rows)
    sheet = Image.new("RGB", (n * T, len(rows) * int(T * 1.5)), (255, 255, 255)); d = ImageDraw.Draw(sheet)
    for r, (name, lst) in enumerate(rows):
        for c, (sd, cc, al) in enumerate(lst):
            t = al.resize((T, int(T * 1.5)), Image.LANCZOS); sheet.paste(t, (c * T, r * int(T * 1.5)))
            d.text((c * T + 6, r * int(T * 1.5) + 6), f"{name} #{sd} cc={cc:.3f}", fill=(200, 0, 0))
    buf = io.BytesIO(); sheet.save(buf, "JPEG", quality=85)
    api.upload_file(path_or_fileobj=buf.getvalue(), path_in_repo="v2/qa/cand_doll.jpg", repo_id=REPO, repo_type="dataset")
api.upload_file(path_or_fileobj=json.dumps(report, indent=1).encode(), path_in_repo=RAW + "report_%d.json" % int(time.time()), repo_id=REPO, repo_type="dataset")
print("done", round(time.time() - t0), "s", json.dumps(report), flush=True)
