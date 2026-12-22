#!/usr/bin/env python3
"""Build the immutable registry release from registry metadata and content staging."""
import argparse
import gzip
import hashlib
import json
import shutil
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import generate_catalog_model as gen  # noqa: E402

MARKER = gen.MARKER
REGISTRY = ROOT / "registry"
DOCS_FILES = ("LICENSES.md", "SOURCE-STATUS.md")
OVERRIDE_FIELDS = (
    "title", "author", "written", "pages", "parts", "group", "groupId", "rank", "cover",
    "sourceUrl", "license", "translator", "description", "downloadUrl", "sourceSha256",
    "repoUrl", "copyright", "editionNote",
)


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def load_registry():
    books = {}
    for path in sorted((REGISTRY / "books").glob("*.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        books[row["id"]] = row
    groups = json.loads((REGISTRY / "groups.json").read_text(encoding="utf-8"))
    recommended = json.loads((REGISTRY / "recommended.json").read_text(encoding="utf-8"))
    return books, groups, recommended


def artifact_digest(content, row):
    paths = []
    folder = content / "data" / row["id"]
    if folder.is_dir():
        paths.extend(sorted(p for p in folder.rglob("*") if p.is_file()))
    if row.get("cover") and (content / row["cover"]).exists():
        paths.append(content / row["cover"])
    artwork = content / "assets" / "books" / row["id"]
    if artwork.is_dir():
        paths.extend(sorted(p for p in artwork.rglob("*") if p.is_file()))
    digest = hashlib.sha256()
    files = []
    for path in paths:
        rel = path.relative_to(content).as_posix()
        files.append({"path": rel, "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        digest.update(rel.encode())
        digest.update(b"\0")
        digest.update(bytes.fromhex(files[-1]["sha256"]))
    return digest.hexdigest(), files


def apply_registry(content):
    gen.DATA = content / "data"
    books, editions = gen.read_catalog()
    registry, groups, recommended = load_registry()
    for edition_id, row in registry.items():
        shelf = editions.get(edition_id)
        if shelf is None:
            raise SystemExit(f"registry/{edition_id}: no normalized artifact in content staging")
        for key in OVERRIDE_FIELDS:
            if key in row:
                shelf[key] = row[key]
        for key in ("author", "translator", "license", "copyright", "description", "sourceUrl", "cover", "editionNote"):
            if key in row and key in shelf.get("meta", {}):
                shelf["meta"][key] = row[key]
        canon = next((item for item in books if item["edition"] == edition_id), None)
        if canon is None:
            raise SystemExit(f"registry/{edition_id}: missing generated canon record")
        canon.update({
            "name": row["title"], "author": row["author"], "written": row["written"],
            "rank": row["rank"], "group": row["group"], "chapterTitles": shelf["chapterTitles"],
            "aliases": [row["title"].lower(), row["book"].replace("-", " "), row["author"].lower()],
        })
    missing = [item["edition"] for item in books if item["edition"] not in registry]
    if missing:
        raise SystemExit(f"content staging has editions missing from registry: {missing}")
    return books, {"books": list(editions.values()), "groups": groups,
                   "recommended": [item for item in recommended if item in {book["id"] for book in books}]}


def build(content, out):
    content = content.resolve()
    out = out.resolve()
    books, shelf = apply_registry(content)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    # Generated runtime catalogue and model tail.
    dump(content / "data" / "library.json", shelf)
    version = hashlib.sha256()
    for folder in sorted(p for p in (content / "data").iterdir() if p.is_dir()):
        for filename in ("meta.json", "all.json"):
            child = folder / filename
            if child.exists():
                version.update((folder.name + "/" + filename).encode())
                version.update(child.read_bytes())
    data_version = version.hexdigest()[:12]
    (content / "data" / "version.txt").write_text(data_version + "\n", encoding="utf-8")
    tail = gen.model_tail(books)
    (out / "model-tail.js").write_text(tail, encoding="utf-8")
    shutil.copyfile(content / "data" / "library.json", out / "library.json")
    if (content / "data" / "catalog.json").exists():
        shutil.copyfile(content / "data" / "catalog.json", out / "catalog.json")
    for name in DOCS_FILES:
        source = ROOT / name
        if source.exists():
            shutil.copyfile(source, out / name)

    artifacts = {}
    for row in sorted((json.loads(p.read_text()) for p in (REGISTRY / "books").glob("*.json")), key=lambda r: r["id"]):
        digest, files = artifact_digest(content, row)
        if digest != row["artifactSha256"]:
            raise SystemExit(f"registry/{row['id']}: artifactSha256 does not match staged content ({digest} != {row['artifactSha256']})")
        artifacts[row["id"]] = {"artifactSha256": digest, "files": files}

    archive_path = out / "library-content.tar.gz"
    entries = []
    for path in sorted(p for p in content.rglob("*") if p.is_file()):
        rel = path.relative_to(content).as_posix()
        entries.append((rel, path))
    files_manifest = []
    with tarfile.open(archive_path, "w:gz", compresslevel=6) as archive:
        for rel, path in entries:
            archive.add(path, arcname=rel, recursive=False)
            files_manifest.append({"path": rel, "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    registry_digest = hashlib.sha256()
    for path in sorted(p for p in REGISTRY.rglob("*.json")):
        registry_digest.update(path.relative_to(REGISTRY).as_posix().encode())
        registry_digest.update(b"\0")
        registry_digest.update(path.read_bytes())
    manifest = {
        "schemaVersion": 1,
        "created": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "registrySha256": registry_digest.hexdigest(),
        "dataVersion": data_version,
        "books": len(shelf["books"]),
        "parts": sum(row["parts"] for row in shelf["books"]),
        "archive": {"path": archive_path.name, "bytes": archive_path.stat().st_size,
                    "sha256": hashlib.sha256(archive_path.read_bytes()).hexdigest()},
        "artifacts": artifacts,
        "files": files_manifest,
    }
    dump(out / "manifest.json", manifest)
    dump(out / "artifacts.json", artifacts)
    print(f"built {len(shelf['books'])} books, {manifest['parts']} parts into {out}; archive {manifest['archive']['bytes']:,} bytes; data {data_version}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--content-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    build(args.content_dir, args.out)


if __name__ == "__main__":
    main()
