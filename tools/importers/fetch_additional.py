#!/usr/bin/env python3
"""Download verified public-domain/openly licensed additional source files."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "source" / "additional"
OUT.mkdir(parents=True, exist_ok=True)

FILES = {
  "dream.html": "https://www.gutenberg.org/cache/epub/40745/pg40745-images.html",
  "dream-cover.jpg": "https://www.gutenberg.org/cache/epub/40745/pg40745.cover.medium.jpg",
  "dark-night.epub": "https://files.bibliothecacatholica.com/epub/dark-night-of-the-soul-ia-darknightofsoul00sain.c3d972ae394e.epub",
  "dark-night-cover.jpg": "https://archive.org/download/darknightofsoul00sain/__ia_thumb.jpg",
  "metamorphosis.html": "https://www.kafka.org/translations/english/the-metamorphosis-transl-ian-johnston/",
  "dionysius.epub": "https://archive.org/download/theworksofdionys00dionuoft/theworksofdionys00dionuoft.epub",
  "dionysius-cover.jpg": "https://archive.org/download/theworksofdionys00dionuoft/__ia_thumb.jpg",
  "incarnation.html": "https://www.newadvent.org/fathers/2802.htm",
  "incarnation-cover.jpg": "https://archive.org/download/stathanasiusonth00athauoft/__ia_thumb.jpg",
  "cloud.epub": "https://archive.org/download/bookofcontemplat00unde/bookofcontemplat00unde.epub",
  "cloud-cover.jpg": "https://archive.org/download/bookofcontemplat00unde/__ia_thumb.jpg",
  "interior.epub": "https://archive.org/download/interiorcastleor00tere/interiorcastleor00tere.epub",
  "interior-cover.jpg": "https://archive.org/download/interiorcastleor00tere/__ia_thumb.jpg",
  "plotinus.epub": "https://archive.org/download/theenneads01plot/theenneads01plot.epub",
  "gilgamesh.epub": "https://www.globalgreyebooks.com/ebooks/reginald-campbell-thompson_epic-of-gilgamesh.epub",
  "gilgamesh-cover.jpg": "https://www.globalgreyebooks.com/content/book-covers/reginald-campbell-thompson_epic-of-gilgamesh-large.jpg",
  "enoch-cover.jpg": "https://archive.org/download/bookofenoch0000unse/__ia_thumb.jpg",
  "pearl.epub": "https://archive.org/download/hymnoftherobe10meaduoft/hymnoftherobe10meaduoft.epub",
  "pearl-cover.jpg": "https://archive.org/download/hymnoftherobe10meaduoft/__ia_thumb.jpg",
  "perpetua.html": "https://www.tertullian.org/anf/anf03/anf03-54.htm",
  "perpetua-cover.jpg": "https://archive.org/download/antenicenefather03robeuoft/__ia_thumb.jpg",
  "desert.epub": "https://archive.org/download/ParadiseOfTheHolyFathersV2/ParadiseOfTheHolyFathersV2.epub",
}
for n in range(1, 10):
    FILES[f"moses-1-{n:02}.html"] = f"https://voicesofthefathers.org/library/life-of-moses/part-1-section-{n:02}"
for n in range(1, 29):
    FILES[f"moses-2-{n:02}.html"] = f"https://voicesofthefathers.org/library/life-of-moses/part-2-section-{n:02}"


def fetch(item):
    name, url = item
    target = OUT / name
    if target.exists() and target.stat().st_size > 100:
        return name, target.stat().st_size, "cached"
    request = Request(url, headers={"User-Agent": "SybilLibrary/1.0 (open-text source acquisition)"})
    with urlopen(request, timeout=75) as response:
        data = response.read()
    if len(data) < 100:
        raise ValueError(f"response too short for {url}")
    target.write_bytes(data)
    return name, len(data), "fetched"


errors = []
with ThreadPoolExecutor(max_workers=4) as pool:
    futures = {pool.submit(fetch, item): item for item in FILES.items()}
    for future, item in futures.items():
        try:
            print(*future.result(), flush=True)
        except Exception as error:
            errors.append((item[0], str(error)))
            print("ERROR", item[0], error, flush=True)
if errors:
    raise SystemExit(f"{len(errors)} source files failed: {errors}")
print(f"All {len(FILES)} additional source files are present in {OUT}")
