# /// script
# dependencies = ["huggingface_hub"]
# ///
"""小改工具：python patch.py <檔案路徑> <舊字串> <新字串>（字串必須在檔案裡剛好出現一次），改完直接 commit 到 Hugging Face 資料集。"""
import sys
from huggingface_hub import HfApi, hf_hub_download
REPO = "existfor/math-quest-assets"; api = HfApi()
path, old, new = sys.argv[1], sys.argv[2], sys.argv[3]
s = open(hf_hub_download(REPO, path, repo_type="dataset", force_download=True), encoding="utf-8").read()
assert s.count(old) == 1, f"old string found {s.count(old)} times"
s = s.replace(old, new)
compile(s, path, "exec")
api.upload_file(path_or_fileobj=s.encode("utf-8"), path_in_repo=path, repo_id=REPO, repo_type="dataset", commit_message="patch " + path)
print("patched", path)
