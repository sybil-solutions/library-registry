#!/usr/bin/env python3
"""Import verified Standard Ebooks editions into the Library reader format."""
from __future__ import annotations

import hashlib
import html
import json
import re
import shutil
import sys
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

from library_sources import REQUESTS, STANDARD, GROUPS

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source" / "ebooks"
OUT = ROOT / ".cache/content" / "data"
OPF = "http://www.idpf.org/2007/opf"
DC = "http://purl.org/dc/elements/1.1/"
EPUB = "http://www.idpf.org/2007/ops"
REQUEST_BY_ID = {entry[0]: entry for entry in REQUESTS}


def local(tag):
    return tag.rsplit("}", 1)[-1]


def types(node):
    raw = set(node.attrib.get("{" + EPUB + "}type", "").split())
    return raw | {value.split(":")[-1] for value in raw}


def fold(text):
    return re.sub(r"[^\w]+", "", text.lower(), flags=re.UNICODE)


def normalized(text):
    return re.sub(r"\s+", " ", text).strip()


def inline(node):
    text = ""
    spans, breaks = [], []

    def add(raw):
        nonlocal text
        value = re.sub(r"\s+", " ", raw or "")
        if not text:
            value = value.lstrip()
        elif text.endswith(" ") and value.startswith(" "):
            value = value.lstrip()
        text += value

    def walk(item, style=0, inherited_indent=0):
        nonlocal text
        tag = local(item.tag)
        if tag in {"script", "style", "svg", "img"} or "noteref" in types(item):
            return
        own = style
        classes = set(item.attrib.get("class", "").split())
        if tag in {"i", "em"}:
            own = 1
        elif tag in {"b", "strong"}:
            own = 5
        elif "smcap" in classes or item.attrib.get("epub:type") == "smallcaps":
            own = 6
        start = len(text)
        if tag == "br":
            breaks.append([len(text), 2, inherited_indent])
        add(item.text)
        indent = inherited_indent
        match = re.match(r"i(\d+)$", " ".join(classes))
        if match:
            indent = min(3, int(match.group(1)[0]) if match.group(1)[0].isdigit() else 1)
        for child in item:
            walk(child, own, indent)
            add(child.tail)
        end = len(text)
        if own and end > start:
            spans.append([start, end, own])

    walk(node)
    return text.strip(), spans, breaks


def block_paragraph(node):
    text, spans, breaks = inline(node)
    return {"kind": "p", "text": text, "spans": spans, "breaks": breaks}


def resolve_asset(source_file, src):
    return (source_file.parent / src).resolve()


def clone_cover(repo, book_id):
    source = SOURCE / repo / "images" / "cover.jpg"
    if not source.exists():
        return ""
    target_dir = ROOT / ".cache/content" / "assets" / "covers"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / (book_id + ".jpg")
    if not target.exists():
        shutil.copyfile(source, target)
    return "assets/covers/" + book_id + ".jpg"


def asset_for(book_id, source_file, src):
    original = resolve_asset(source_file, src)
    images_root = (source_file.parent.parent / "images").resolve()
    if not original.exists() or (images_root not in original.parents and original != images_root):
        raise ValueError(f"missing or unsafe image {original}")
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", src).strip("-.")
    target_dir = ROOT / ".cache/content" / "assets" / "books" / book_id
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / name
    if not target.exists():
        shutil.copyfile(original, target)
    return f"assets/books/{book_id}/{name}"


def content_blocks(container, book_id, source_file):
    output = []

    def visit(node, allow=True, quote=0):
        tag = local(node.tag)
        current_types = types(node)
        if tag in {"script", "style", "svg", "head"} or not allow:
            return
        if tag == "blockquote":
            for child in node:
                if isinstance(child.tag, str):
                    visit(child, quote=min(quote + 1, 2))
            return
        if tag == "hgroup":
            return
        if tag == "figure":
            images = [child for child in node.iter() if local(child.tag) == "img"]
            if not images:
                return
            image = images[0]
            source = image.attrib.get("src", "")
            if not source:
                return
            captions = [child for child in node if local(child.tag) == "figcaption"]
            alt = image.attrib.get("alt", "").strip()
            if not alt and captions:
                alt = normalized(captions[0].itertext())
            output.append({"kind": "figure", "src": asset_for(book_id, source_file, source), "alt": alt})
            return
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            if current_types.intersection({"title", "ordinal", "subtitle"}):
                return
            if any(local(child.tag) == "span" and types(child).intersection({"label", "ordinal", "roman"}) for child in node.iter()):
                return
            block = block_paragraph(node)
            if block["text"]:
                block["kind"] = "heading"
                if quote:
                    block["quote"] = quote
                output.append(block)
            return
        if tag in {"p", "li", "dt", "dd"}:
            # Nested structural items are traversed as containers, while actual
            # prose lines are kept as reader blocks including poem <br/> marks.
            if any(local(child.tag) in {"p", "ol", "ul", "section", "div", "figure", "table", "blockquote"} for child in node):
                for child in node:
                    if isinstance(child.tag, str):
                        visit(child, quote=quote)
            else:
                block = block_paragraph(node)
                if block["text"]:
                    if quote:
                        block["quote"] = quote
                    output.append(block)
            return
        if tag in {"br", "hr"}:
            return
        for child in node:
            if isinstance(child.tag, str):
                visit(child, quote=quote)

    visit(container)
    return output


def verse(number, blocks, poetry=False):
    text, marks, spans = [], [], []
    raw = ""
    if poetry and blocks and blocks[0]["kind"] != "figure":
        marks.append([0, 2, 1])
    if blocks and blocks[0].get("quote"):
        marks.append([0, 11, blocks[0]["quote"]])
    for block in blocks:
        if block["kind"] == "figure":
            if raw:
                # A full-page plate stands on its own only when the source puts
                # it apart; inline images stay separate from text navigation.
                pass
            return [number, number, block["alt"], [[0, 10, 0, block["src"]]], []]
        if raw:
            marks.append([len(raw), 0, 0])
        offset = len(raw)
        raw += block["text"]
        spans.extend([[a + offset, b + offset, style] for a, b, style in block["spans"]])
        marks.extend([[at + offset, kind, level] for at, kind, level in block["breaks"] if at + offset > 0])
    if not raw.strip():
        return None
    if blocks and blocks[0]["kind"] == "heading":
        # Preserve real in-text subheads as bold text with a paragraph break.
        spans.append([0, len(blocks[0]["text"]), 5])
    return [number, number, raw, marks, spans]


def rows_for(blocks):
    rows = []
    # Each source paragraph is independently addressable; adjacent poem lines
    # retain their <br/> marks. Never merge arbitrary prose.
    for block in blocks:
        row = verse(len(rows) + 1, [block], poetry=block["kind"] != "figure" and bool(block["breaks"]))
        if row:
            rows.append(row)
    return rows


def toc_links(repo):
    root = ET.parse(SOURCE / repo / "src" / "epub" / "toc.xhtml").getroot()
    links = {}

    def li_data(li, parents):
        anchors = [child for child in li if local(child.tag) == "a"]
        if not anchors:
            return
        anchor = anchors[0]
        href = anchor.attrib.get("href", "")
        label = normalized("".join(anchor.itertext()))
        child_parents = parents + [label] if label else parents
        if href:
            links[href] = child_parents
        for child in li:
            if local(child.tag) == "ol":
                for grandchild in child:
                    if local(grandchild.tag) == "li":
                        li_data(grandchild, child_parents)

    for element in root.iter():
        if local(element.tag) == "nav" and "toc" in types(element):
            for group in element:
                if local(group.tag) == "ol":
                    for child in group:
                        if local(child.tag) == "li":
                            li_data(child, [])
            break
    return links, root


def body_label(repo, root):
    for element in root.iter():
        if local(element.tag) == "nav" and "landmarks" in types(element):
            for anchor in element.iter():
                if local(anchor.tag) == "a":
                    epub_types = types(anchor)
                    if "bodymatter" in epub_types:
                        return anchor.attrib.get("href", "").split("#")[0]
    return ""


def title_for(link_map, href, fallback, book_title, collection_title):
    labels = link_map.get(href)
    if not labels:
        return fallback
    cleaned = []
    for label in labels:
        if fold(label) in {fold(book_title), fold(collection_title), fold("Titlepage"), fold("Short Fiction"), fold("Dialogues")}:
            continue
        cleaned.append(label)
    return " · ".join(cleaned) if cleaned else (labels[-1] if labels else fallback)


def ordinal_title(container, fallback):
    for element in container.iter():
        if local(element.tag).startswith("h") and local(element.tag) in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            title = normalized("".join(element.itertext()))
            if title:
                return title
    return fallback


def part_rows(book_id, source_file, container):
    return rows_for(content_blocks(container, book_id, source_file))


def textual_description(opf, fallback, note=""):
    node = opf.find(f"{{{OPF}}}metadata/{{{DC}}}description")
    if node is not None:
        raw = "".join(node.itertext())
        raw = re.sub(r"<[^>]+>", " ", raw)
        value = normalized(raw)
        if value:
            return value + (" " + note if note else "")
    return fallback + (" " + note if note else "")


def import_one(book_id, request, source_spec):
    repo = source_spec["repo"]
    repo_root = SOURCE / repo
    opf = ET.parse(repo_root / "src" / "epub" / "content.opf").getroot()
    link_map, toc_root = toc_links(repo)
    body_start = body_label(repo, toc_root)
    manifest = {item.attrib["id"]: item.attrib["href"] for item in opf.findall(f"{{{OPF}}}manifest/{{{OPF}}}item")}
    spine = [manifest[item.attrib["idref"]] for item in opf.findall(f"{{{OPF}}}spine/{{{OPF}}}itemref")]
    selected = source_spec["files"] if source_spec.get("files") else (spine[spine.index(body_start):] if body_start else spine)
    excluded = re.compile(r"(?:^|/)(?:titlepage|imprint|colophon|uncopyright|endnotes|footnotes|loi|toc)\.xhtml$")
    selected = [name for name in selected if not excluded.search(name) and not name.startswith("text/halftitle")]
    requested_title, author = request[1], request[2]
    collection_title = opf.findtext(f"{{{OPF}}}metadata/{{{DC}}}title", default=requested_title)
    parts, titles = [], []
    for href in selected:
        source_file = repo_root / "src" / "epub" / href
        if not source_file.exists():
            raise FileNotFoundError(source_file)
        root = ET.parse(source_file).getroot()
        body = next((node for node in root.iter() if local(node.tag) == "body"), root)
        articles = [node for node in body.iter() if local(node.tag) == "article"]
        candidates = []
        if articles:
            candidates = [child for child in articles[0] if local(child.tag) == "section"]
        if len(candidates) >= 2:
            fragments = candidates
        else:
            reading_types = {"chapter", "preface", "foreword", "prologue", "epilogue", "division", "interlude"}
            nested = [
                node for node in body.iter()
                if local(node.tag) == "section" and types(node).intersection(reading_types)
            ]
            leaves = [
                node for node in nested
                if not any(other is not node and other in list(node.iter()) for other in nested)
            ]
            fragments = leaves if len(leaves) >= 2 else [body]
        for fragment in fragments:
            fragment_id = fragment.attrib.get("id", "")
            link = href + ("#" + fragment_id if fragment_id and len(fragments) > 1 else "")
            fallback = ordinal_title(fragment, requested_title if len(fragments) == 1 else f"Part {len(parts) + 1}")
            if len(fragments) > 1 and (types(fragment) & {"preface", "foreword"}):
                fallback = Path(href).stem.replace("-", " ").title() + " · Preface"
            title = title_for(link_map, link, fallback, requested_title, collection_title)
            rows = part_rows(book_id, source_file, fragment)
            if rows:
                parts.append(rows)
                titles.append(title)
    if not parts:
        raise ValueError(f"{book_id}: no book text imported")
    edition_id = source_spec.get("edition", book_id)
    translator = source_spec.get("translator", "")
    abbrev = source_spec.get("abbrev") or (translator.split()[-1].upper() if translator else "EN")
    note = source_spec.get("note", "")
    source_url = opf.findtext(f"{{{OPF}}}metadata/{{{DC}}}identifier", default="https://standardebooks.org/")
    rights = normalized("".join(opf.find(f"{{{OPF}}}metadata/{{{DC}}}rights").itertext()))
    description = textual_description(opf, f"The complete English text of {requested_title} by {author}.", note)
    source_group = GROUPS[request[5]]["match"][0]
    edition = {
        "id": edition_id, "abbrev": abbrev,
        "name": (translator + " · Standard Ebooks") if translator else "Standard Ebooks",
        "language": "en", "license": "Public-domain source text · CC0 edition contributions",
        "copyright": rights, "author": author, "translator": translator, "published": request[4],
        "description": description, "source": "Standard Ebooks",
        "sourceUrl": source_url, "repoUrl": f"https://github.com/standardebooks/{repo}",
        "cover": clone_cover(repo, book_id), "pages": request[3], "rank": request[6], "group": source_group,
        "chapterTitles": {book_id: titles}, "editionNote": note,
        "books": [[book_id, requested_title, requested_title, len(parts), 1, f"{collection_title} · Standard Ebooks"]],
        "chapters": parts,
    }
    fields = {"id": edition_id, "title": requested_title, "author": author, "abbrev": abbrev,
              "pages": request[3], "written": request[4], "group": request[5], "rank": request[6],
              "parts": len(parts), "source": "Standard Ebooks", "sourceUrl": source_url,
              "cover": edition["cover"], "license": edition["license"], "translator": translator,
              "chapters": titles, "words": count_words(parts), "description": description}
    return edition, fields


def count_words(parts):
    return sum(len(re.findall(r"\S+", row[2])) for part in parts for row in part)


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    path.write_bytes(raw)
    return len(raw)


def write_edition(edition):
    book_id = edition["books"][0][0]
    data_dir = OUT / edition["id"]
    if data_dir.exists():
        shutil.rmtree(data_dir)
    data_dir.mkdir(parents=True)
    all_bytes = dump(data_dir / "all.json", edition)
    dump(data_dir / f"{book_id}.json", edition["chapters"])
    meta = {key: value for key, value in edition.items() if key != "chapters"}
    meta.update({"starts": [0], "total": len(edition["chapters"]), "allBytes": all_bytes})
    dump(data_dir / "meta.json", meta)
    return meta["allBytes"]


def build(selected=None):
    catalog, index = [], {}
    ids = selected or list(STANDARD)
    for book_id in ids:
        request = REQUEST_BY_ID[book_id]
        edition, fields = import_one(book_id, request, STANDARD[book_id])
        write_edition(edition)
        catalog.append(fields)
        index[book_id] = fields
        print(f"{book_id:26} {fields['parts']:3} parts {fields['words']:7,} words")
    if not selected:
        dump(OUT / "standard-catalog.json", catalog)
        dump(OUT / "standard-index.json", index)
        digest = hashlib.sha256(json.dumps(index, ensure_ascii=False).encode()).hexdigest()[:12]
        (OUT / "standard-version.txt").write_text(digest + "\n")
        print(f"Imported {len(catalog)} editions; version {digest}")


if __name__ == "__main__":
    chosen = sys.argv[1:] or None
    build(chosen)
