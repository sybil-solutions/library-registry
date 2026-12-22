#!/usr/bin/env python3
"""Download the identified Blake plates and complete public-domain fiction sources."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "source" / "additional"

TASKS = {
  "sandman.html": "https://www.gutenberg.org/cache/epub/31377/pg31377-images.html",
  "sandman-cover.jpg": "https://www.gutenberg.org/cache/epub/31377/pg31377.cover.medium.jpg",
  "black-monk.html": "https://www.gutenberg.org/cache/epub/13415/pg13415-images.html",
  "black-monk-cover.jpg": "https://www.gutenberg.org/cache/epub/13415/pg13415.cover.medium.jpg",
  "marriage.html": "https://www.gutenberg.org/cache/epub/45315/pg45315-images.html",
  "job.html": "https://www.gutenberg.org/cache/epub/30526/pg30526-images.html",
}
for n in range(10, 63, 2):
    TASKS[f"marriage-plate-{n:02}.jpg"] = f"https://archive.org/download/bwb_KV-422-474/page/n{n}_w1200.jpg"
JOB_IMAGES = ["004", "006", "020", "022", "024", "026", "032", "008", "010", "012", "014", "016", "018", "028", "030", "034", "036", "038", "040", "042", "044", "046"]
for index, image in enumerate(JOB_IMAGES):
    label = "title" if index == 0 else f"{index:02}"
    TASKS[f"job-{label}.png"] = f"https://www.gutenberg.org/cache/epub/30526/images/img_{image}.png"


def fetch(item):
    name, url = item
    target = OUT / name
    if target.exists() and target.stat().st_size > 100:
        return name, target.stat().st_size, "cached"
    request = Request(url, headers={"User-Agent": "SybilLibrary/1.0 (public-domain plate and text acquisition)"})
    with urlopen(request, timeout=75) as response:
        data = response.read()
        content_type = response.headers.get("Content-Type", "")
    if len(data) < 100:
        raise ValueError(f"short response: {url}")
    target.write_bytes(data)
    return name, len(data), content_type

with ThreadPoolExecutor(max_workers=4) as pool:
    futures = {pool.submit(fetch, item): item for item in TASKS.items()}
    errors = []
    for future, item in futures.items():
        try:
            print(*future.result(), flush=True)
        except Exception as error:
            errors.append((item, str(error)))
            print("ERROR", item, error, flush=True)
if errors:
    raise SystemExit(f"failed: {errors}")
print(f"All {len(TASKS)} Blake and fiction source files present")
