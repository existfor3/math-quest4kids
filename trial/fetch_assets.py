"""Fetch the pinned public WebP assets used by the isolated Pages trial."""
import concurrent.futures
import hashlib
import json
from pathlib import Path, PurePosixPath
from urllib.parse import quote
from urllib.request import urlopen

BUCKET = "https://huggingface.co"
DATASET = "existfor/math-quest-assets"
REV = "9853c4d4018bab858186b3cc2cf356fa5c444d87"
TRIAL = Path(__file__).resolve().parent
FOLDERS = {"v1": "v1", "v2/doll": "v2", "v2/items": "v2/items"}


def fetch(entry, target):
    path = entry["path"]
    dest = TRIAL / target / PurePosixPath(path).name
    lfs = entry.get("lfs", {})
    digest = lfs.get("oid")

    def valid(data):
        return (len(data) == entry["size"]
                and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
                and (not digest or hashlib.sha256(data).hexdigest() == digest))

    if dest.is_file() and valid(dest.read_bytes()):
        return
    with urlopen(f"{BUCKET}/datasets/{DATASET}/resolve/{REV}/{quote(path)}", timeout=45) as response:
        data = response.read()
    if not valid(data):
        raise ValueError(f"Unexpected content or size: {path}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)


def main():
    jobs = []
    for source, target in FOLDERS.items():
        with urlopen(f"{BUCKET}/api/datasets/{DATASET}/tree/{REV}/{source}", timeout=30) as response:
            listing = json.load(response)
        names = set()
        for entry in listing:
            path = PurePosixPath(entry["path"])
            if entry["type"] == "file" and str(path.parent) == source and path.suffix == ".webp":
                if path.name in names:
                    raise ValueError(f"Duplicate name: {path.name}")
                jobs.append((entry, target))
                names.add(path.name)
        if not names:
            raise ValueError(f"No WebP files found in {source}")

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(fetch, *job) for job in jobs]
        for future in concurrent.futures.as_completed(futures):
            future.result()
    print(f"Trial: {len(jobs)} verified WebP files at {REV}")


if __name__ == "__main__":
    main()
