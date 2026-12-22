#!/usr/bin/env python3
"""Download Project Gutenberg source texts and covers for the classic editions."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

from library_sources import GUTENBERG_CLASSICS

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "source" / "additional"
OUT.mkdir(parents=True, exist_ok=True)
FILES = {}
for book_id, pg, *_ in GUTENBERG_CLASSICS:
    if pg != 36034:  # White Nights shares the already archived collection file.
        FILES[f"pg{pg}-images.html"] = f"https://www.gutenberg.org/cache/epub/{pg}/pg{pg}-images.html"
    FILES[f"pg{pg}.cover.medium.jpg"] = f"https://www.gutenberg.org/cache/epub/{pg}/pg{pg}.cover.medium.jpg"


def fetch(item):
    name, url = item
    target = OUT / name
    if target.exists() and target.stat().st_size > 100:
        return name, target.stat().st_size, "cached"
    request = Request(url, headers={"User-Agent": "SybilLibrary/1.0 (public-domain source acquisition)"})
    with urlopen(request, timeout=75) as response:
        data = response.read()
    if len(data) < 100:
        raise ValueError(f"response too short for {url}")
    target.write_bytes(data)
    return name, len(data), "fetched"


if __name__ == "__main__":
    errors = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(fetch, item): item for item in FILES.items()}
        for future, item in futures.items():
            try:
                print(*future.result(), flush=True)
            except Exception as error:
                errors.append((item[0], str(error)))
                print("ERROR", item[0], error, flush=True)
    if errors:
        raise SystemExit(f"{len(errors)} source files failed: {errors}")
    print(f"All {len(FILES)} Project Gutenberg source files are present in {OUT}")
