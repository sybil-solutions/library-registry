#!/usr/bin/env python3
"""Turn the extracted Project Gutenberg HTML into the reader's local data.

Source: The New Life (La Vita Nuova), Project Gutenberg #41085.
The script keeps prose paragraphs, poems, italics/small caps, and all 33 notes.
It drops page-scan markers, the Project Gutenberg wrapper, and publisher ads.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source" / "pg41085-images.html"
OUT = ROOT / ".cache/content" / "data"

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


class Node:
    def __init__(self, tag="root", attrs=None, parent=None):
        self.tag = tag
        self.attrs = dict(attrs or {})
        self.parent = parent
        self.children = []

    @property
    def classes(self):
        return set(self.attrs.get("class", "").split())

    def text(self):
        return "".join(child if isinstance(child, str) else child.text() for child in self.children)

    def find_all(self, tag=None, class_name=None):
        found = []
        for child in self.children:
            if isinstance(child, str):
                continue
            if (tag is None or child.tag == tag) and (class_name is None or class_name in child.classes):
                found.append(child)
            found.extend(child.find_all(tag, class_name))
        return found


class Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.stack.pop()

    def handle_endtag(self, tag):
        for at in range(len(self.stack) - 1, 0, -1):
            if self.stack[at].tag == tag:
                del self.stack[at:]
                return

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def normalized(text):
    return re.sub(r"\s+", " ", text).strip()


def inline(node):
    """Plain text plus Model.js spans: [start, end, style]."""
    text = ""
    spans = []

    def add(raw):
        nonlocal text
        value = re.sub(r"\s+", " ", raw)
        if not text:
            value = value.lstrip()
        elif text.endswith(" ") and value.startswith(" "):
            value = value.lstrip()
        text += value

    def walk(item, style=0):
        nonlocal text
        if isinstance(item, str):
            add(item)
            return
        if item.tag in {"script", "style", "img"} or "pagenum" in item.classes:
            return
        own = style
        if item.tag in {"i", "em"}:
            own = 1
        elif item.tag in {"b", "strong"}:
            own = 5
        elif "smcap" in item.classes:
            own = 6
        start = len(text)
        if item.tag == "br":
            add(" ")
        for child in item.children:
            walk(child, own)
        end = len(text)
        if own and end > start:
            spans.append([start, end, own])

    walk(node)
    return text.strip(), spans


def paragraph(node):
    text, spans = inline(node)
    quote, ancestor = 0, node
    while ancestor is not None:
        if ancestor.tag == "blockquote":
            quote += 1
        ancestor = ancestor.parent
    block = {"kind": "p", "text": text, "spans": spans, "class": " ".join(sorted(node.classes))}
    if quote:
        block["quote"] = min(quote, 2)
    return block


def poem(node):
    lines = []

    def add_line(p):
        text, spans = inline(p)
        if not text:
            return
        indent = 1
        for level, name in ((3, "i8"), (2, "i4"), (1, "i2")):
            if name in p.classes:
                indent = level
                break
        lines.append({"kind": "line", "text": text, "spans": spans, "indent": indent})

    for child in node.children:
        if isinstance(child, str):
            continue
        if child.tag == "p":
            add_line(child)
        elif "stanza" in child.classes:
            if lines:
                lines.append({"kind": "stanza"})
            for p in child.children:
                if not isinstance(p, str) and p.tag == "p":
                    add_line(p)
    while lines and lines[-1]["kind"] == "stanza":
        lines.pop()
    return lines


def top_blocks(container):
    """Source blocks in reading order; headings and illustrations are metadata."""
    blocks = []
    for node in container.children:
        if isinstance(node, str) or "pagenum" in node.classes:
            continue
        if node.tag == "p":
            block = paragraph(node)
            if block["text"]:
                blocks.append(block)
        elif node.tag == "div" and "poem" in node.classes:
            blocks.extend(poem(node))
    return blocks


def verse(number, blocks, poetry=False):
    text = ""
    marks = []
    spans = []
    previous_kind = None
    if poetry and blocks and blocks[0]["kind"] == "line":
        marks.append([0, 2, 1])
    if blocks and blocks[0].get("quote"):
        marks.append([0, 11, blocks[0]["quote"]])
    for block in blocks:
        kind = block["kind"]
        if kind == "stanza":
            marks.append([len(text), 6, 0])
            previous_kind = "stanza"
            continue
        if text:
            if poetry and kind == "line":
                marks.append([len(text), 2, block.get("indent", 1)])
            else:
                marks.append([len(text), 0, 0])
        offset = len(text)
        text += block["text"]
        spans.extend([[start + offset, end + offset, style] for start, end, style in block["spans"]])
        previous_kind = kind
    if not text.strip():
        raise ValueError("Empty source block")
    return [number, number, text, marks, spans]


def chapter_blocks(blocks):
    out = []
    current_poem = []

    def flush_poem():
        nonlocal current_poem
        if current_poem:
            out.append(verse(len(out) + 1, current_poem, poetry=True))
            current_poem = []

    for block in blocks:
        if block["kind"] in {"line", "stanza"}:
            current_poem.append(block)
        else:
            flush_poem()
            out.append(verse(len(out) + 1, [block]))
    flush_poem()
    return out


def chapter(container):
    return chapter_blocks(top_blocks(container))


def main_blocks(start, end):
    """The 1899 body continues through sibling containers before the notes."""
    if start.parent is None or start.parent.parent is None or end not in start.parent.parent.children:
        raise SystemExit("unexpected main-text container structure")
    blocks = []
    active = False
    for node in start.parent.parent.children:
        if node == start.parent:
            active = True
        if node == end:
            break
        if active and not isinstance(node, str):
            blocks.extend(top_blocks(node))
    return chapter_blocks(blocks)


def notes(container):
    groups = []
    current = None
    for block in top_blocks(container):
        match = re.match(r"(\d+)\.\s*", block["text"]) if block["kind"] == "p" else None
        if match:
            if current:
                groups.append(current)
            current = {"number": int(match.group(1)), "blocks": [block]}
        elif current:
            current["blocks"].append(block)
    if current:
        groups.append(current)
    return [verse(group["number"], group["blocks"], any(row["kind"] == "line" for row in group["blocks"])) for group in groups]


def plain(rows):
    bits = []
    for row in rows:
        marks = {mark[0] for mark in row[3] if mark[1] < 7 and mark[0] > 0}
        text = row[2]
        value = ""
        for at, char in enumerate(text):
            if at in marks and value and not value.endswith(" "):
                value += " "
            value += char
        bits.append(value)
    return normalized(" ".join(bits))


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    path.write_bytes(raw)
    return len(raw)


def build():
    if not SOURCE.exists():
        raise SystemExit(f"missing {SOURCE}")
    parser = Tree()
    parser.feed(SOURCE.read_text(encoding="utf-8"))
    chapters = parser.root.find_all("div", "chapter")
    if len(chapters) != 2:
        raise SystemExit(f"expected Prefatory Note and Introduction, got {len(chapters)}")
    main_head = next((h for h in parser.root.find_all("h2") if "THE NEW LIFE." in normalized(h.text()) and "LA VITA NUOVA" in normalized(h.text())), None)
    footnotes = parser.root.find_all("div", "footnotes")
    if main_head is None or len(footnotes) != 1:
        raise SystemExit("main text or notes not found")

    parts = [chapter(chapters[0]), chapter(chapters[1]), main_blocks(main_head, footnotes[0]), notes(footnotes[0])]
    assert parts[2][0][2].startswith("In that part of the book of my memory")
    assert parts[2][-1][2] == "THE END."
    assert [row[0] for row in parts[3]] == list(range(1, 34))
    assert "To every heart which the sweet pain doth move" in plain(parts[2])
    assert "My lady looks so gentle and so pure" in plain(parts[2])
    assert parts[3][-1][2].endswith("“Who is blessed throughout all ages.”")

    edition = {
        "id": "rossetti",
        "abbrev": "1899",
        "name": "Dante Gabriel Rossetti · 1899",
        "language": "en",
        "license": "Public domain",
        "copyright": "Dante Alighieri (1265–1321); English translation by Dante Gabriel Rossetti (1828–1882). The Siddal edition, Ellis and Elvey, London, 1899.",
        "author": "Dante Alighieri",
        "translator": "Dante Gabriel Rossetti",
        "published": "1899",
        "description": "Dante’s intimate book of prose and poetry recounts his love for Beatrice, from their first meeting through grief and poetic transformation. This is the complete English translation by Dante Gabriel Rossetti, with the prefaces and all 33 notes.",
        "source": "Project Gutenberg #41085",
        "sourceUrl": "https://www.gutenberg.org/ebooks/41085",
        "audioUrl": "https://librivox.org/the-new-life-la-vita-nuova-by-dante-alighieri/",
        "cover": "assets/cover.jpg",
        "chapterTitles": {"vita-nuova": ["Prefatory Note", "Introduction", "La Vita Nuova", "Notes"]},
        "books": [["vita-nuova", "La Vita Nuova", "Vita Nuova", 4, 1, "The New Life · The complete 1899 Siddal edition"]],
        "chapters": parts,
    }
    data_dir = OUT / "rossetti"
    if data_dir.exists():
        for file in data_dir.iterdir():
            if file.is_file():
                file.unlink()
    data_dir.mkdir(parents=True, exist_ok=True)
    all_bytes = dump(data_dir / "all.json", edition)
    dump(data_dir / "vita-nuova.json", parts)
    meta = {key: value for key, value in edition.items() if key != "chapters"}
    meta.update({"starts": [0], "total": len(parts), "allBytes": all_bytes})
    dump(data_dir / "meta.json", meta)
    dump(OUT / "catalog.json", [{
        "id": "rossetti", "abbrev": "1899", "name": edition["name"], "language": "en",
        "license": edition["license"], "copyright": edition["copyright"], "books": 1,
        "sources": [["La Vita Nuova", edition["source"]]],
    }])
    digest = hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()[:12]
    (OUT / "version.txt").write_text(digest + "\n")
    counts = {name: len(rows) for name, rows in zip(["Preface", "Introduction", "The New Life", "Notes"], parts)}
    words = sum(len(re.findall(r"\S+", plain(rows))) for rows in parts)
    print(f"wrote {counts}; {words:,} words; {all_bytes:,} bytes; data {digest}")


if __name__ == "__main__":
    build()
