#!/usr/bin/env python3
"""Import verified Public Domain Library EPUB editions.

The downloader runs once into source/pdl/<repo>/; rebuilds read those local
files and never need the network. The EPUB package embeds Standard Ebooks
tooling and a United States public-domain / CC0 rights statement.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import import_standard
from import_standard import count_words, dump, write_edition
from library_sources import GROUPS, PUBLIC_DOMAIN_LIBRARY

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source" / "pdl"
OUT = ROOT / ".cache/content" / "data"
DC = "http://purl.org/dc/elements/1.1/"
OPF = "http://www.idpf.org/2007/opf"
BOOKS = {row[0]: row for row in PUBLIC_DOMAIN_LIBRARY}
REQUEST = {entry[0]: entry for entry in __import__("library_sources").REQUESTS}
SKIP = re.compile(r"(?:^|/)(?:titlepage|cover|public-domain|acknowledgments|donate|imprint|colophon|uncopyright|copyright-page|endnotes|footnotes|loi|toc)\.xhtml$")

DESCRIPTIONS = {
    "walden": "Thoreau’s complete eighteen-part account of two years at Walden Pond, including Economy, Where I Lived, and Conclusion.",
    "thus-spake-zarathustra": "The complete four-part philosophical novel and prologue in Thomas Common’s public-domain English translation.",
    "heart-of-darkness": "Conrad’s complete novella of Marlow’s journey up the Congo, in three parts.",
    "dubliners": "All fifteen stories of Joyce’s Dubliners, from The Sisters through The Dead.",
    "the-turn-of-the-screw": "Henry James’s complete frame narrative and twenty-four chapters.",
    "moby-dick": "Melville’s complete novel, from Loomings through The Chase.",
    "pride-prejudice": "Austen’s complete novel in three volumes, with all sixty-one chapters.",
    "jane-eyre": "Charlotte Brontë’s complete novel in thirty-eight chapters.",
    "wuthering-heights": "Emily Brontë’s complete novel in thirty-four chapters.",
    "the-iliad": "Homer’s complete twenty-four books in William Cullen Bryant’s public-domain English translation.",
}

TRANSLATORS = {"thus-spake-zarathustra": "Thomas Common", "the-iliad": "William Cullen Bryant"}
MANIFEST = SOURCE / "pdl-sources.json"


def manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}


def record(slug, values):
    data = manifest()
    data.setdefault(slug, {}).update(values)
    SOURCE.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def fetch(slug):
    detail = f"https://publicdomainlibrary.org/en/ebooks/{slug}"
    page = urllib.request.urlopen(detail, timeout=30).read().decode("utf-8", "replace")
    candidates = []
    for url in re.findall(r'href="([^"]+\.epub)"', page):
        name = url.rsplit("/", 1)[-1]
        if re.search(r"-\d+-" + re.escape(slug) + r"-[^.]+\.epub$", name) and "-kepub." not in name:
            candidates.append(url)
    if not candidates:
        raise FileNotFoundError(f"No EPUB attachment for {slug} on {detail}")
    return detail, candidates[0]


def ensure_source(slug):
    repo_root = SOURCE / slug
    marker = repo_root / "src" / "epub" / "content.opf"
    if marker.exists():
        return repo_root
    detail, url = fetch(slug)
    archive = SOURCE / (slug + ".download.epub")
    SOURCE.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(url, archive)
    sha256 = hashlib.sha256(archive.read_bytes()).hexdigest()
    record(slug, {"detailUrl": detail, "downloadUrl": url, "sha256": sha256})
    staging = repo_root.with_suffix(".staging")
    if staging.exists():
        shutil.rmtree(staging)
    target = staging / "src" / "epub"
    with zipfile.ZipFile(archive) as epub:
        for member in epub.namelist():
            if not member.startswith("epub/") or member.endswith("/"):
                continue
            rel = Path(member[len("epub/"):])
            if rel.is_absolute() or ".." in rel.parts:
                raise ValueError(f"unsafe EPUB member {member}")
            out = target / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            with epub.open(member) as src, out.open("wb") as dst:
                shutil.copyfileobj(src, dst)
    archive.unlink()
    cover = target / "images" / "cover.jpg"
    if cover.exists():
        dest = staging / "images"
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(cover, dest / "cover.jpg")
    if repo_root.exists():
        shutil.rmtree(repo_root)
    staging.rename(repo_root)
    return repo_root


def metadata(repo_root, slug, detail):
    root = ET.parse(repo_root / "src/epub/content.opf").getroot()
    title = root.findtext(f".//{{{DC}}}title", default="")
    author = root.findtext(f".//{{{DC}}}creator", default="")
    rights_raw = root.findtext(f".//{{{DC}}}rights", default="")
    rights = re.sub(r"\s+", " ", rights_raw).strip()
    if "public domain" not in rights.lower() or "cc0" not in rights.lower():
        raise ValueError(f"{slug}: EPUB rights statement does not affirm US public domain and CC0 contributions")
    trans = root.find(f".//{{{DC}}}contributor[@id='translator']")
    detected = re.sub(r"\s+", " ", "".join(trans.itertext())).strip() if trans is not None else ""
    expected = TRANSLATORS.get(slug, "")
    if expected and detected and detected != expected:
        raise ValueError(f"{slug}: translator mismatch {detected!r} != {expected!r}")
    identifier = root.findtext(f".//{{{DC}}}identifier", default="").strip()
    provenance = identifier[len("url:"):] if identifier.startswith("url:https://") else ""
    return title, author, rights, detected or expected, provenance


def build_one(slug):
    row = BOOKS[slug]
    _, title, author, pages, written, group_key, rank = row
    request = REQUEST[slug]
    repo_root = ensure_source(slug)
    detail = f"https://publicdomainlibrary.org/en/ebooks/{slug}"
    epub_title, epub_author, rights, translator, provenance = metadata(repo_root, slug, detail)
    clean = lambda value: re.sub(r"[^a-z0-9]+", "", value.lower())
    if clean(epub_title) != clean(title) or epub_author != author:
        raise ValueError(f"{slug}: source metadata mismatch {epub_title!r} by {epub_author!r}")
    opf_path = repo_root / "src/epub/content.opf"
    standard_source = ROOT / "source" / "ebooks"
    previous_source = import_standard.SOURCE
    import_standard.SOURCE = SOURCE
    try:
        opf = ET.parse(opf_path).getroot()
        manifest_items = {item.attrib["id"]: item.attrib["href"] for item in opf.findall(f"{{{OPF}}}manifest/{{{OPF}}}item")}
        spine = [manifest_items[item.attrib["idref"]] for item in opf.findall(f"{{{OPF}}}spine/{{{OPF}}}itemref")]
        files = [name for name in spine if not SKIP.search(name)]
        spec = {"repo": slug, "translator": translator, "files": files,
                "abbrev": translator.split()[-1].upper() if translator else "EN"}
        edition, fields = import_standard.import_one(slug, request, spec)
    finally:
        import_standard.SOURCE = previous_source
    source_info = manifest()[slug]
    edition.update({
        "name": (translator + " · Public Domain Library") if translator else "Public Domain Library",
        "license": "Public domain in the USA · CC0 edition contributions",
        "copyright": rights, "author": author, "translator": translator,
        "published": written, "source": "Public Domain Library", "sourceUrl": detail,
        "downloadUrl": source_info["downloadUrl"], "sourceSha256": source_info["sha256"],
        "description": DESCRIPTIONS[slug],
        "editionNote": DESCRIPTIONS[slug],
        "group": GROUPS[group_key]["match"][0],
        "books": [[slug, title, title, len(edition["chapters"]), 1, f"{title} · Public Domain Library"]],
    })
    if provenance:
        edition["repoUrl"] = provenance
    else:
        edition.pop("repoUrl", None)
    record(slug, {"title": title, "author": author, "rights": rights, "translator": translator,
                  "provenanceUrl": provenance})
    write_edition(edition)
    result = {"id": slug, "parts": len(edition["chapters"]), "words": count_words(edition["chapters"]),
              "source": detail}
    print(f"{slug:24} {result['parts']:4} parts {result['words']:9,} words")
    return result


def build():
    report = {}
    for row in PUBLIC_DOMAIN_LIBRARY:
        slug = row[0]
        if slug not in BOOKS:
            continue
        report[slug] = build_one(slug)
    dump(OUT / "pdl-index.json", report)
    print(f"Imported {len(report)} Public Domain Library editions")


if __name__ == "__main__":
    build()
