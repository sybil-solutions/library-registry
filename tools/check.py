#!/usr/bin/env python3
"""Validate registry records and their artifact pins before generated releases."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "registry"
REQUIRED = ("id", "book", "title", "author", "written", "pages", "parts", "group", "groupId",
            "rank", "license", "source", "sourceUrl", "rights", "artifactSha256")
LICENSE_ALLOWED = ("public domain", "public-domain", "cc0", "cc by", "open game", "open software", "used by permission", "personal purchased copy")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check(release=False):
    errors = []
    groups = load(REGISTRY / "groups.json")
    recommended = load(REGISTRY / "recommended.json")
    artifacts = load(REGISTRY / "artifacts.json")
    group_ids = {group["id"] for group in groups}
    books, ids, book_ids = {}, set(), set()
    for path in sorted((REGISTRY / "books").glob("*.json")):
        row = load(path)
        ident = row.get("id", path.stem)
        where = f"registry/books/{path.name}"
        if ident != path.stem:
            errors.append(f"{where}: id must match filename")
        for key in REQUIRED:
            if key not in row or row[key] in ("", None):
                errors.append(f"{where}: missing {key}")
        if ident in ids:
            errors.append(f"{where}: duplicate id {ident}")
        if row.get("book") in book_ids:
            errors.append(f"{where}: duplicate book id {row.get('book')}")
        ids.add(ident); book_ids.add(row.get("book"))
        if row.get("groupId") not in group_ids:
            errors.append(f"{where}: unknown groupId {row.get('groupId')}")
        if not isinstance(row.get("rank"), int) or row["rank"] < 0:
            errors.append(f"{where}: rank must be a non-negative integer")
        if not isinstance(row.get("parts"), int) or row["parts"] < 1:
            errors.append(f"{where}: parts must be positive")
        rights = row.get("rights") or {}
        for key in ("license", "jurisdiction", "basis", "checked"):
            if not rights.get(key):
                errors.append(f"{where}: rights.{key} is required")
        pin = row.get("sourcePin")
        if not isinstance(pin, dict) or not pin.get("kind") or not pin.get("url"):
            errors.append(f"{where}: sourcePin with kind and url is required")
        if pin and pin.get("kind") == "standard-ebooks" and not pin.get("revision"):
            errors.append(f"{where}: sourcePin.revision is required for standard-ebooks")
        if pin and pin.get("kind") == "url" and not pin.get("sha256"):
            errors.append(f"{where}: sourcePin.sha256 is required for url sources")
        lic = (row.get("license") or "").lower()
        if not any(token in lic for token in LICENSE_ALLOWED):
            errors.append(f"{where}: unsupported licence wording: {row.get('license')!r}")
        pin = artifacts.get(ident)
        if not pin:
            errors.append(f"{where}: artifact missing from registry/artifacts.json")
        elif pin.get("artifactSha256") != row.get("artifactSha256"):
            errors.append(f"{where}: artifactSha256 does not match registry/artifacts.json")
        elif not pin.get("files"):
            errors.append(f"{where}: artifact has no files")
        books[ident] = row
    for name in recommended:
        if name not in book_ids:
            errors.append(f"registry/recommended.json: unknown book {name}")
    if set(artifacts) != set(books):
        errors.append(f"registry/artifacts.json has {len(artifacts)} entries for {len(books)} books")
    if release:
        lock = load(ROOT / "release.json")
        for name, expected in lock.get("assets", {}).items():
            target = ROOT / "dist" / name
            if not target.exists():
                errors.append(f"release asset missing locally: {name}")
                continue
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            if digest != expected["sha256"]:
                errors.append(f"{name}: sha256 differs from release.json")
    return errors, len(books)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", action="store_true", help="also verify local dist release assets against release.json")
    args = parser.parse_args()
    errors, count = check(args.release)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        sys.exit(1)
    print(f"OK: {count} registry books valid")


if __name__ == "__main__":
    main()
