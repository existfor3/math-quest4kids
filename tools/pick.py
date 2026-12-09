# /// script
# dependencies = ["pillow", "numpy", "opencv-python-headless", "huggingface_hub"]
# ///
"""定稿：把挑中的候選複製到正式位置。
   紙娃娃：python pick.py hair_longcurl:21:legs outfit_boy_dino:42 ...
     → v2/cand/<名稱>/<種子>.png 寫到 v2/raw/<名稱>.png；加 :legs 會用「小腿到鞋子」重新對齊一次
       （長髮會蓋住身體，原本用身體對齊會對歪）
   一般物品：python pick.py home-telescope:37 ...（名稱不是 hair_/outfit_/face_ 開頭）
     → v2/cand/<名稱>/<種子>.webp 縮到最長邊 512，寫到 v2/items/<名稱>.webp"""
import io, sys
import numpy as np, cv2
from PIL import Image
from huggingface_hub import HfApi, hf_hub_download, CommitOperationAdd
REPO = "existfor/math-quest-assets"; api = HfApi(); CW, CH = 1024, 1536
SRC = lambda n: "girl_bald" if any(k in n for k in ("girl", "longcurl", "sidetail", "palace", "tails", "bob", "bun")) else "boy_bald"
def load(p, mode="RGB"): return Image.open(hf_hub_download(REPO, p, repo_type="dataset", force_download=True)).convert(mode)
def realign(ref, im):
    a = cv2.cvtColor(np.asarray(ref), cv2.COLOR_RGB2GRAY).astype(np.float32)
    b = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2GRAY).astype(np.float32)
    m = np.zeros((CH, CW), np.uint8); m[1240:1510, 300:724] = 255          # 小腿、襪子、鞋子：長髮蓋不到
    best = None
    for s0 in (1.0, 0.95, 1.05):
        w = np.array([[s0, 0, CW * (1 - s0) / 2], [0, s0, CH * (1 - s0) / 2]], np.float32)
        try: cc, w = cv2.findTransformECC(a, b, w, cv2.MOTION_AFFINE, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 300, 1e-6), m, 5)
        except cv2.error: continue
        if best is None or cc > best[0]: best = (cc, w)
    if best is None: return im, 0.0
    out = cv2.warpAffine(np.asarray(im), best[1], (CW, CH), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderValue=(255, 255, 255))
    return Image.fromarray(out), best[0]
ops = []
for arg in sys.argv[1:]:
    parts = arg.split(":"); name, seed = parts[0], parts[1]; legs = "legs" in parts[2:]
    if name.startswith(("hair_", "outfit_", "face_")):
        im = load(f"v2/cand/{name}/{seed}.png")
        if legs:
            im, cc = realign(load(f"v2/raw/{SRC(name)}.png"), im); print(name, "legs cc", round(float(cc), 4))
        buf = io.BytesIO(); im.save(buf, "PNG"); ops.append(CommitOperationAdd(path_in_repo=f"v2/raw/{name}.png", path_or_fileobj=buf.getvalue()))
    else:
        im = load(f"v2/cand/{name}/{seed}.webp", "RGBA"); im.thumbnail((512, 512), Image.LANCZOS)
        buf = io.BytesIO(); im.save(buf, "WEBP", quality=90); ops.append(CommitOperationAdd(path_in_repo=f"v2/items/{name}.webp", path_or_fileobj=buf.getvalue()))
    print("picked", name, seed, flush=True)
api.create_commit(REPO, repo_type="dataset", operations=ops, commit_message="pick " + " ".join(sys.argv[1:])[:200])
