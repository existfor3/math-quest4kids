# /// script
# dependencies = ["torch", "diffusers @ git+https://github.com/huggingface/diffusers", "transformers", "accelerate", "pillow", "numpy", "scipy", "huggingface_hub", "safetensors", "opencv-python-headless"]
# ///
"""一般物品生圖（GPU）：家具、頭飾、背飾、地圖關卡圖示、選單圖示。
   每項畫 N 張候選 → 去背（從圖邊灌白）、裁邊；原圖存 v2/cand_raw/ → 存 v2/cand/<名稱>/<種子>.webp，並為每批輸出候選總覽 v2/qa/cand_<批>.jpg
   （總覽最左一格放一張現有素材當畫風參考）。挑好後用 pick.py 定稿。
   用法：python items.py 批名 [批名...] [--only 名稱,名稱] [--seeds 4]"""
import io, json, sys, time
import numpy as np, torch
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage
from huggingface_hub import HfApi, hf_hub_download, CommitOperationAdd

REPO = "existfor/math-quest-assets"; api = HfApi()
STYLE = ("cute kawaii chibi sticker illustration for a children's game, thick dark chocolate-brown outline of even width around every shape, "
         "soft pastel colors, simple soft cel shading with small white highlights, clean and polished, "
         "single object centered with generous empty margin, isolated on a plain pure white background, no text, no letters, no numbers, no ground shadow")
LAND = {
    1: "standing on top of a small round floating island of bright green grass with a brown rocky earth underside, ",
    2: "standing on a small round sandy beach island surrounded by a ring of shallow turquoise water, ",
    3: "standing on top of a small fluffy white cloud with soft lavender shading, ",
}
B = {}
B["indoor"] = {
    "home-telescope": "a cute star-gazing telescope on a wooden tripod, pastel blue tube with tiny golden star decorations",
    "home-beanbag":   "a squishy round beanbag chair in soft peach color with a small heart patch",
    "home-slide":     "a small indoor wooden play slide for kids with a rainbow striped slide and three little steps",
    "home-fishbowl":  "a round glass fishbowl on a small wooden stand with one cute orange goldfish, water plants and pebbles",
    "home-toybox":    "an open wooden toy box filled with colorful toy building blocks and a small teddy bear peeking out",
}
B["yard"] = {
    "yard-treehouse": "a cozy little wooden treehouse built in a round green tree, with a tiny window, a red roof and a rope ladder",
    "yard-balloon":   "a cute hot air balloon with rainbow pastel stripes and a woven basket, tethered with a rope to a wooden stake",
    "yard-pond":      "a small round pond with clear blue water, lily pads, and a yellow mother duck with two ducklings",
    "yard-campfire":  "a small cozy campfire ring of round stones with crossed logs and friendly orange flames, two marshmallows on sticks",
    "yard-seesaw":    "a wooden seesaw for kids with a rainbow painted plank and two round seats",
}
B["wear"] = {
    "acc-mortarboard": "a small black graduation cap (mortarboard) with a golden tassel, front view, cute and rounded, only the object itself, no character, no animal, no person, no mascot wearing or holding it",
    "acc-cloud":       "a small fluffy white cloud with a cute happy face and two tiny rosy cheeks, soft lavender shading",
    "back-fairy":      "a pair of fairy wings shaped like butterfly wings, pastel pink to lilac gradient with sparkles, symmetric, two separate wings with nothing between them, only the object itself, no character, no animal, no person, no mascot wearing or holding it",
    "back-rocket":     "a toy jetpack: two small white and red rockets side by side joined by a harness strap, with little orange flames at the bottom, only the object itself, no character, no animal, no person, no mascot wearing or holding it",
    "back-dinotail":   "a detached plush costume dinosaur tail: one green tapered tail shape with soft yellow spikes along the top, curving to the side, like a costume accessory, only the object itself, no character, no animal, no person, no mascot wearing or holding it, not a whole dinosaur",
    # 舊圖重畫（畫風不一致：沒外框線、線太細、比例怪）
    "acc-catears":     "a cat ears headband: thick black headband with two cat ears with pink inner ears, front view",
    "back-angel":      "a pair of small white feathered angel wings with soft blue shading, symmetric, two separate wings with nothing between them, only the object itself, no character, no animal, no person, no mascot wearing or holding it",
    "back-devil":      "a pair of small purple bat-like devil wings with rounded tips, symmetric, two separate wings with nothing between them, only the object itself, no character, no animal, no person, no mascot wearing or holding it",
    "back-cape":       "a red superhero cape laid out flat, with a golden star clasp at the collar, flowing hem, only the object itself, no character, no animal, no person, no mascot wearing or holding it",
}
B["home-redo"] = {
    "home-rug":  "a round fluffy rug on the floor seen from above at an angle, pastel rainbow concentric rings, soft fringe edge",
    "home-lamp": "a cute standing floor lamp shaped like a red mushroom with white spots, glowing warm light, wooden base",
}
MAP = {  # 地圖關卡圖示：主題配合觀念；底座依大陸
    "pv": (1, "bundles of ten wooden sticks tied with red ribbons next to a few single sticks"),
    "as": (1, "a woven basket of red apples with two apples hopping in and one apple hopping out"),
    "eq": (1, "a golden balance scale perfectly level with a red apple on each pan"),
    "md": (1, "three identical small baskets each holding the same number of oranges"),
    "ms": (1, "a big yellow wooden ruler and a rolled measuring tape"),
    "sh": (1, "colorful toy shapes: a blue cube, a yellow cylinder, a red cone and an orange ball"),
    "st": (1, "three small bins sorting colorful balls by color: red balls, blue balls and yellow balls"),
    "bn": (2, "a big wooden abacus with colorful beads"),
    "dv": (2, "three small boats each carrying two wooden crates, and one extra crate on a little wooden dock, only the object itself, no character, no animal, no person, no mascot wearing or holding it"),
    "fr": (2, "a round pizza cut into equal slices with one slice pulled out"),
    "dc": (2, "one big shiny gold coin standing upright next to a neat row of small silver coins, only the object itself, no character, no animal, no person, no mascot wearing or holding it"),
    "op": (2, "a cute round robot calculator machine with plus, minus, times and divide buttons"),
    "ag": (2, "three little sailboats with triangle sails of different shapes"),
    "ar": (2, "a small vegetable garden divided into square plots with a little wooden fence around it, only the object itself, no character, no animal, no person, no mascot wearing or holding it"),
    "gr": (2, "colorful little houses of different heights lined up like a bar chart"),
    "fm": (3, "small flower pots arranged in neat rectangular rows and columns"),
    "f2": (3, "a strawberry cream cake cut into slices of different sizes"),
    "mx": (3, "a set of colorful measuring cups of different sizes and a mixing bowl"),
    "rt": (3, "two glass jugs of lemonade and orange juice and a small cup"),
    "vl": (3, "stacked colorful building cubes forming a box shape next to a tall cylinder"),
    "sp": (3, "a little oval race track with a small red toy car and a checkered flag on a pole, only the object itself, no character, no animal, no person, no mascot wearing or holding it"),
    "al": (3, "a wooden treasure chest with a big question mark on its lid"),
    "pr": (3, "an old treasure map scroll and a small brass compass"),
}
B["map1"] = {f"map-{k}": LAND[l] + "a cute icon of " + d for k, (l, d) in MAP.items() if l == 1}
B["map2"] = {f"map-{k}": LAND[l] + "a cute icon of " + d for k, (l, d) in MAP.items() if l == 2}
B["map3"] = {f"map-{k}": LAND[l] + "a cute icon of " + d for k, (l, d) in MAP.items() if l == 3}
B["nav"] = {  # 底部選單、音效開關
    "ui-map":     "app icon of a folded treasure map with a red dotted path and an X mark",
    "ui-house":   "app icon of a small cozy cottage with a red roof and a round window",
    "ui-dress":   "app icon of a small cute t-shirt on a wooden hanger",
    "ui-shop":    "app icon of a cute shopping bag with a heart on it",
    "ui-friends": "app icon of two small cute speech bubbles with a heart, overlapping",
    "ui-sound":   "app icon of a cute round horn-shaped loudspeaker with three curved sound wave lines beside it",
    "ui-mute":    "app icon of a cute round horn-shaped loudspeaker with a small red x mark beside it and no sound waves",
}
REFS = {"indoor": "v1/home-bed.webp", "yard": "v1/yard-pethouse.webp", "wear": "v1/acc-crown.webp", "home-redo": "v1/home-plant.webp",
        "map1": "v1/island-2.webp", "map2": "v1/map-bn.webp", "map3": "v1/island-3.webp", "nav": "v1/acc-star.webp"}

args = [a for a in sys.argv[1:] if not a.startswith("--")]
only = None; nseed = 4
for i, a in enumerate(sys.argv):
    if a == "--only": only = set(sys.argv[i + 1].split(","))
    if a == "--seeds": nseed = int(sys.argv[i + 1])
extra = {}
for i, a in enumerate(sys.argv):     # --prompt 名稱=提示詞（重生時改提示詞）
    if a == "--prompt": k, v = sys.argv[i + 1].split("=", 1); extra[k] = v
args = [a for a in args if a in B]

from diffusers import ZImagePipeline
t0 = time.time()
pipe = ZImagePipeline.from_pretrained("Tongyi-MAI/Z-Image-Turbo", torch_dtype=torch.bfloat16).to("cuda")
print("ready", round(time.time() - t0), flush=True)

def cutout(im):
    """去背：只把「從圖邊連進來的純白」當背景（貼紙風有粗外框，物件裡的白色——雲、白衣、玻璃——都會保留）。
       rembg 會把物件裡的白色一起挖掉，不要用。"""
    a = np.asarray(im).astype(int)
    light = (a.min(2) > 236) & ((a.max(2) - a.min(2)) < 20)
    lab, _ = ndimage.label(light)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    bg = ndimage.binary_opening(np.isin(lab, list(border)), iterations=1)
    fg = ~bg
    l2, n = ndimage.label(fg)
    if n:
        sizes = ndimage.sum(fg, l2, range(1, n + 1)); big = sizes.max()
        fg = np.isin(l2, [i + 1 for i, v in enumerate(sizes) if v > big * 0.004])
    # 邊緣 2px 依「多白」給半透明，避免鋸齒和白邊
    ring = fg & ~ndimage.binary_erosion(fg, iterations=2)
    al = fg.astype(float)
    al[ring] = np.clip((250 - a.min(2)[ring]) / 70.0, 0, 1)
    out = np.dstack([a.astype(np.uint8), (al * 255).astype(np.uint8)])
    o = Image.fromarray(out, "RGBA"); bb = o.getbbox()
    return o.crop(bb) if bb else o
def checker(w, h):
    bg = Image.new("RGB", (w, h), (236, 236, 236)); d = ImageDraw.Draw(bg)
    for y in range(0, h, 16):
        for x in range(0, w, 16):
            if (x // 16 + y // 16) % 2: d.rectangle([x, y, x + 15, y + 15], fill=(206, 206, 206))
    return bg
try: font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
except Exception: font = ImageFont.load_default()
def tile(im, T=300):
    t = checker(T, T); c = im.copy(); c.thumbnail((T - 10, T - 10)); t.paste(c, ((T - c.width) // 2, (T - c.height) // 2), c); return t

ops = []; seeds = [11, 23, 37, 59, 71, 83][:nseed]
for bname in args:
    items = {k: v for k, v in B[bname].items() if not only or k in only}
    if not items: continue
    ref = Image.open(hf_hub_download(REPO, REFS[bname], repo_type="dataset")).convert("RGBA")
    T = 300; sheet = Image.new("RGB", ((nseed + 1) * T, len(items) * (T + 26)), (255, 255, 255)); d = ImageDraw.Draw(sheet)
    for r, (name, desc) in enumerate(items.items()):
        prompt = extra.get(name, desc) + ". " + STYLE
        y = r * (T + 26); sheet.paste(tile(ref, T), (0, y)); d.text((4, y + T + 3), "ref " + REFS[bname][3:-5], fill=(120, 120, 120), font=font)
        for c, s in enumerate(seeds):
            with torch.inference_mode():
                im = pipe(prompt=prompt, height=1024, width=1024, num_inference_steps=9, guidance_scale=0.0,
                          generator=torch.Generator("cuda").manual_seed(s)).images[0].convert("RGB")
            rb = io.BytesIO(); im.save(rb, "JPEG", quality=93)      # 原圖也存，之後改去背不用重畫
            ops.append(CommitOperationAdd(path_in_repo=f"v2/cand_raw/{name}/{s}.jpg", path_or_fileobj=rb.getvalue()))
            co = cutout(im)
            buf = io.BytesIO(); co.save(buf, "WEBP", lossless=True)
            ops.append(CommitOperationAdd(path_in_repo=f"v2/cand/{name}/{s}.webp", path_or_fileobj=buf.getvalue()))
            sheet.paste(tile(co, T), ((c + 1) * T, y)); d.text(((c + 1) * T + 4, y + T + 3), f"{name} #{s}", fill=(0, 0, 0), font=font)
        print(bname, name, round(time.time() - t0), flush=True)
    buf = io.BytesIO(); sheet.save(buf, "JPEG", quality=86)
    tag = bname + ("_" + "_".join(sorted(only)) if only else "")
    ops.append(CommitOperationAdd(path_in_repo=f"v2/qa/cand_{tag[:60]}.jpg", path_or_fileobj=buf.getvalue()))
api.create_commit(REPO, repo_type="dataset", operations=ops, commit_message="item candidates " + " ".join(args))
print("done", round(time.time() - t0), flush=True)
