# /// script
# dependencies = ["pillow", "huggingface_hub"]
# ///
"""把 v2/items/*.webp 打包成幾張大圖（每格 512x512），給試玩版一次下載後切回單張。輸出 v2/items_sprite_*.webp + v2/items_sprites.json（[張, x, y, 寬, 高]）"""
import io, json
from PIL import Image
from huggingface_hub import HfApi, hf_hub_download, CommitOperationAdd
REPO = "existfor/math-quest-assets"; api = HfApi()
names = sorted(f[9:-5] for f in api.list_repo_files(REPO, repo_type="dataset") if f.startswith("v2/items/") and f.endswith(".webp"))
per = 16; idx = {}; ops = []
for k in range(0, len(names), per):
    sp = Image.new("RGBA", (512 * 4, 512 * 4), (0, 0, 0, 0))
    for j, n in enumerate(names[k:k + per]):
        im = Image.open(hf_hub_download(REPO, f"v2/items/{n}.webp", repo_type="dataset")).convert("RGBA")
        x, y = (j % 4) * 512, (j // 4) * 512
        sp.paste(im, (x, y)); idx[n] = [k // per, x, y, im.width, im.height]
    b = io.BytesIO(); sp.save(b, "WEBP", quality=90, method=6)
    ops.append(CommitOperationAdd(path_in_repo=f"v2/items_sprite_{k // per}.webp", path_or_fileobj=b.getvalue()))
ops.append(CommitOperationAdd(path_in_repo="v2/items_sprites.json", path_or_fileobj=json.dumps(idx).encode()))
api.create_commit(REPO, repo_type="dataset", operations=ops, commit_message="items sprites")
print(len(names), names)
