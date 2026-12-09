# /// script
# dependencies = ["pillow", "huggingface_hub"]
# ///
"""驗收總覽：把 v2/items/ 的定稿排成幾張總覽（重畫的舊圖旁邊放 v1 舊版對照），上傳 v2/qa/final_*.jpg"""
import io
from PIL import Image, ImageDraw, ImageFont
from huggingface_hub import HfApi, hf_hub_download, CommitOperationAdd
REPO = "existfor/math-quest-assets"; api = HfApi()
files = set(api.list_repo_files(REPO, repo_type="dataset"))
try: font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
except Exception: font = ImageFont.load_default()
def get(p): return Image.open(hf_hub_download(REPO, p, repo_type="dataset", force_download=True)).convert("RGBA")
def sheet(rows, T=240, bg=(246, 241, 230)):
    cols = max(len(r[1]) for r in rows)
    out = Image.new("RGB", (cols * T, len(rows) * (T + 22)), bg); d = ImageDraw.Draw(out)
    for r, (title, names) in enumerate(rows):
        for c, (label, path) in enumerate(names):
            if path not in files: continue
            im = get(path); im.thumbnail((T - 16, T - 16)); x, y = c * T, r * (T + 22)
            out.paste(im, (x + (T - im.width) // 2, y + (T - im.height) // 2), im)
            d.text((x + 4, y + T + 2), label, fill=(60, 40, 30), font=font)
    return out
NEW = {
    "indoor": ["home-telescope", "home-beanbag", "home-slide", "home-fishbowl", "home-toybox"],
    "yard": ["yard-treehouse", "yard-balloon", "yard-pond", "yard-campfire", "yard-seesaw"],
    "wear": ["acc-mortarboard", "acc-cloud", "back-fairy", "back-rocket"],
}
REDO = ["acc-catears", "back-angel", "back-devil", "back-cape", "home-rug", "home-lamp"]
NAV = ["ui-map", "ui-house", "ui-dress", "ui-shop", "ui-friends", "ui-sound", "ui-mute"]
MAPS = {1: ["pv", "as", "eq", "md", "ms", "sh", "st"], 2: ["bn", "dv", "fr", "dc", "op", "ag", "ar", "gr"], 3: ["fm", "f2", "mx", "rt", "vl", "sp", "al", "pr"]}
out = {}
out["new"] = sheet([(k, [(n, f"v2/items/{n}.webp") for n in v]) for k, v in NEW.items()])
out["redo"] = sheet([("old", [(n + " (old)", f"v1/{n}.webp") for n in REDO]), ("new", [(n, f"v2/items/{n}.webp") for n in REDO])])
out["nav"] = sheet([("nav", [(n, f"v2/items/{n}.webp") for n in NAV])], T=160)
out["map"] = sheet([(str(l), [("map-" + c, f"v2/items/map-{c}.webp") for c in cs]) for l, cs in MAPS.items()], T=200)
ops = []
for k, im in out.items():
    b = io.BytesIO(); im.save(b, "JPEG", quality=88); ops.append(CommitOperationAdd(path_in_repo=f"v2/qa/final_{k}.jpg", path_or_fileobj=b.getvalue()))
api.create_commit(REPO, repo_type="dataset", operations=ops, commit_message="final overview sheets")
print("ok")
