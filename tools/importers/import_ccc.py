#!/usr/bin/env python3
"""Import the complete Second Edition English Catechism of the Catholic Church.

Source: the Vatican-approved Second Edition text posted by Saint Charles
Borromeo Catholic Church (Amministrazione Del Patrimonio Della Sede Apostolica
case number 130389).  All paragraphs 1-2865 are verified present exactly once.
"""
from __future__ import annotations

import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "importers"))
from html_reader import inline
from import_gutenberg import Tree
import import_standard  # noqa: E402
from import_standard import dump, write_edition  # noqa: E402
import_standard.OUT = ROOT / ".cache/content/data"

SOURCE_URL = "https://www.scborromeo.org/ccc/ccc_toc.htm"
BASE_URL = "https://www.scborromeo.org/ccc/"
CACHE = ROOT / ".cache" / "source" / "scborromeo-ccc"
BOOK_ID = "catechism-of-the-catholic-church"
TITLE = "Catechism of the Catholic Church"

PAGE_ORDER = [
    "aposletr.htm", "aposcons.htm", "prologue.htm",
    "p1s1c1.htm", "p1s1c2a1.htm", "p1s1c2a2.htm", "p1s1c2a3.htm",
    "p1s1c3a1.htm", "p1s1c3a2.htm", "credo.htm", "p1s2.htm",
    "p1s2c1p1.htm", "p1s2c1p2.htm", "p1s2c1p3.htm", "p1s2c1p4.htm",
    "p1s2c1p5.htm", "p1s2c1p6.htm", "p1s2c1p7.htm", "p1s2c2.htm",
    "p1s2c2a2.htm", "p122a3p1.htm", "p122a3p2.htm", "p122a3p3.htm",
    "p122a4p1.htm", "p122a4p2.htm", "p122a4p3.htm", "p122a5p1.htm",
    "p122a5p2.htm", "p1s2c2a6.htm", "p1s2c2a7.htm", "p1s2c3.htm",
    "p1s2c3a8.htm", "p1s2c3a9.htm", "p123a9p1.htm", "p123a9p2.htm",
    "p123a9p3.htm", "p123a9p4.htm", "p123a9p5.htm", "p123a9p6.htm",
    "p123a10.htm", "p123a11.htm", "p123a12.htm",
    "p2.htm", "p2s1.htm", "p2s1c1a1.htm", "p2s1c1a2.htm", "p2s1c2.htm",
    "p2s1c2a1.htm", "p2s1c2a2.htm", "p2s2.htm", "p2s2c1.htm",
    "p2s2c1a1.htm", "p2s2c1a2.htm", "p2s2c1a3.htm", "p2s2c2.htm",
    "p2s2c2a4.htm", "p2s2c2a5.htm", "p2s2c3.htm", "p2s2c3a6.htm",
    "p2s2c3a7.htm", "p2s2c4a1.htm", "p2s2c4a2.htm",
    "p3.htm", "p3s1.htm", "p3s1c1.htm", "p3s1c1a1.htm", "p3s1c1a2.htm",
    "p3s1c1a3.htm", "p3s1c1a4.htm", "p3s1c1a5.htm", "p3s1c1a6.htm",
    "p3s1c1a7.htm", "p3s1c1a8.htm", "p3s1c2.htm", "p3s1c2a1.htm",
    "p3s1c2a2.htm", "p3s1c2a3.htm", "p3s1c3.htm", "p3s1c3a1.htm",
    "p3s1c3a2.htm", "p3s1c3a3.htm", "command.htm", "p3s2.htm",
    "p3s2c1.htm", "p3s2c1a1.htm", "p3s2c1a2.htm", "p3s2c1a3.htm",
    "p3s2c2.htm", "p3s2c2a4.htm", "p3s2c2a5.htm", "p3s2c2a6.htm",
    "p3s2c2a7.htm", "p3s2c2a8.htm", "p3s2c2a9.htm", "p3s2c2a0.htm",
    "p4s1.htm", "p4s1c1.htm", "p4s1c1a1.htm", "p4s1c1a2.htm",
    "p4s1c1a3.htm", "p4s1c2.htm", "p4s1c2a1.htm", "p4s1c2a2.htm",
    "p4s1c2a3.htm", "p4s1c3.htm", "p4s1c3a1.htm", "p4s1c3a2.htm",
    "p4s1c3a3.htm", "p4s2.htm", "p4s2a1.htm", "p4s2a2.htm",
    "p4s2a3.htm", "p4s2a4.htm", "abbrev.htm",
]

PAGE_TITLES = {
    "aposletr.htm": "Apostolic Letter Laetamur Magnopere",
    "aposcons.htm": "Apostolic Constitution Fidei Depositum",
    "prologue.htm": "Prologue",
    "credo.htm": "Part One · Section Two — The Credo",
    "command.htm": "Part Three · Section Two — The Ten Commandments Chart",
    "abbrev.htm": "Abbreviations",
}


def fetch_pages():
    CACHE.mkdir(parents=True, exist_ok=True)
    for name in PAGE_ORDER:
        target = CACHE / name
        if target.exists() and target.stat().st_size > 500:
            continue
        request = urllib.request.Request(BASE_URL + name, headers={"User-Agent": "sybil-library-registry/1.0"})
        target.write_bytes(urllib.request.urlopen(request, timeout=30).read())


def parse_fragment(fragment):
    parser = Tree()
    parser.feed("<div>" + re.sub(r"(?i)<BR\s*/?>", " <br> ", fragment) + "</div>")
    return inline(parser.root.children[0])


def table_cells(table_html):
    inner = re.sub(r"(?is)^\s*<TABLE[^>]*>|</TABLE>\s*$", "", table_html)
    chunks = re.split(r"(?is)<TR[^>]*>", inner)[1:]
    rows = []
    for chunk in chunks:
        chunk = re.sub(r"(?is)</TR>.*$", "", chunk)
        cells = re.split(r"(?is)<TD[^>]*>", chunk)[1:]
        parsed_row = []
        for cell in cells:
            cell = re.sub(r"(?is)</TD>.*$", "", cell)
            parsed_row.append(cell)
        if parsed_row:
            rows.append(parsed_row)
    return rows


def table_blocks(table_html):
    """Convert source tables to readable blocks; comparison charts become columns."""
    rows = table_cells(table_html)
    if not rows:
        return []
    names = ["credo.htm", "command.htm"]
    # Detect multi-column chart tables with a header row.
    header_like = all(re.search(r"(?i)<STRONG>|<B>", cell or "") for cell in rows[0] if cell.strip())
    if len(rows[0]) > 1 and header_like:
        headers = []
        for cell in rows[0]:
            text, spans, breaks = parse_fragment(cell)
            headers.append(text.strip())
        blocks = []
        for column in range(len(headers)):
            heading_text = headers[column]
            if not heading_text:
                continue
            blocks.append({"kind": "heading", "text": heading_text, "bold": True})
            parts = []
            for row in rows[1:]:
                if column < len(row):
                    value, spans, breaks = parse_fragment(re.sub(r"(?i)<BR\s*/?>", " ", row[column]))
                    value = re.sub(r"\s+", " ", value).strip()
                    if value:
                        parts.append(value)
            if parts:
                text = " ".join(re.sub(r"\s+", " ", part).strip() for part in parts)
                blocks.append({"kind": "p", "text": text})
        return blocks
    if len(rows[0]) >= 2:
        blocks = []
        for row in rows:
            values = []
            for cell in row:
                text, spans, breaks = parse_fragment(re.sub(r"(?i)<BR\s*/?>", " ", cell))
                text = re.sub(r"\s+", " ", text).strip()
                if text:
                    values.append(text)
            if values:
                blocks.append({"kind": "p", "text": " — ".join(values)})
        return blocks
    blocks = []
    for row in rows:
        for cell in row:
            text, spans, breaks = parse_fragment(re.sub(r"(?i)<BR\s*/?>", " ", cell))
            if text.strip():
                blocks.append({"kind": "p", "text": text.strip(), "spans": spans, "breaks": breaks})
    return blocks


def page_raw_blocks(path):
    raw = path.read_bytes().decode("cp1252", "replace")
    body = raw.split("<BODY>", 1)[1]
    body = re.split(r'(?i)<div\s+id=["\']?footer["\']?|<HR\s+WIDTH=300', body)[0]
    body = re.sub(r"(?is)<script.*?</script>|<style.*?</style>|<sup>.*?</sup>", "", body)
    body = re.sub(r"(?is)<center>\s*<p>\s*<span\s+class=credits>.*?</span>\s*</p>\s*</center>", "", body)
    tables = []

    def hold_table(match):
        tables.append(match.group(0))
        return "<P>@@TABLE%d@@</P>" % (len(tables) - 1)

    body = re.sub(r"(?is)<TABLE[^>]*>.*?</TABLE>", hold_table, body)
    segments = re.split(r"(?i)<P\s*/?>|<DL[^>]*>|</DL>|<HR[^>]*>", body)
    output = []
    for segment in segments:
        if not segment.strip():
            continue
        marker = re.match(r"\s*@@TABLE(\d+)@@", segment)
        if marker:
            output.extend(table_blocks(tables[int(marker.group(1))]))
            continue
        is_quote = bool(re.match(r"(?is)^\s*<dd[^>]*>", segment))
        text, spans, breaks = parse_fragment(segment)
        text = re.sub(r"\s+", " ", text).strip()
        text = re.sub(r"^\*\s+", "", text)
        if not text:
            continue
        bold_wrap = bool(re.search(r"(?i)<B>|<STRONG>|<SPAN[^>]*class=text[34]", segment))
        output.append({"kind": "p", "text": text, "spans": spans, "breaks": breaks,
                       "quote": is_quote, "bold_wrap": bold_wrap})
    return output


def title_words(text):
    small = {"a", "an", "and", "as", "at", "by", "for", "from", "in", "of", "on", "or", "the", "to", "with"}
    words = re.findall(r"[A-Za-z]+(?:['’][A-Za-z]+)*|[0-9]+|\W+", text)
    output, letter_index = [], 0
    for token in words:
        if re.fullmatch(r"[A-Za-z]+(?:['’][A-Za-z]+)*", token):
            if re.fullmatch(r"[IVXLCDM]+", token):
                value = token
            elif token.lower() in small and letter_index > 0:
                value = token.lower()
            else:
                value = token[:1].upper() + token[1:].lower()
            output.append(value)
            letter_index += 1
        else:
            output.append(token)
    return "".join(output)


def clean_label(text):
    text = re.sub(r"\s+", " ", text).strip()
    if text.isupper():
        text = title_words(text)
    return text


def make_title(page_name, blocks):
    if page_name in PAGE_TITLES:
        return PAGE_TITLES[page_name]
    found = {}
    for block in blocks[:10]:
        if block.get("kind") == "heading":
            continue
        text = block["text"].strip()
        patterns = [
            ("part", r"^(PART\s+(?:ONE|TWO|THREE|FOUR))\b[\s:]*(.*)$"),
            ("section", r"^(SECTION\s+(?:ONE|TWO))\b[\s:]*(.*)$"),
            ("chapter", r"^(CHAPTER\s+(?:ONE|TWO|THREE|FOUR))\b[\s:]*(.*)$"),
            ("article", r"^(ARTICLE\s+(?:[0-9]+|[IVX]+))\b[\s:]*(.*)$"),
            ("paragraph", r"^(Paragraph\s+[0-9]+)\.?\s*(.*)$"),
        ]
        for kind, pattern in patterns:
            match = re.match(pattern, text)
            if match and kind not in found:
                found[kind] = (clean_label(match.group(1)), clean_label(match.group(2)))
    def label(kind):
        value = found.get(kind)
        if not value:
            return ""
        return value[0] + (" — " + value[1] if value[1] else "")
    if "paragraph" in found:
        leaf = label("paragraph")
        prefix = " · ".join(x for x in (label("article"), "") if x)
    elif "article" in found:
        leaf = label("article")
        prefix = label("chapter")
    elif "chapter" in found:
        leaf = label("chapter")
        prefix = ""
    elif "section" in found:
        leaf = label("section")
        prefix = ""
    else:
        leaf = label("part") or page_name
        prefix = ""
    if prefix and prefix != leaf:
        title = prefix + " · " + leaf
    else:
        title = leaf
    short_part = found.get("part", ("", ""))[0]
    if short_part and short_part.lower() not in title.lower():
        title = short_part + " · " + title
    return title


def strip_number_prefix(text, spans, number):
    prefix = str(number)
    match = re.match(r"^\s*" + re.escape(prefix) + r"\b[\s\u00a0]*", text)
    if not match:
        raise ValueError(f"expected number {number} at {text[:60]!r}")
    cut = len(text[:match.end()])
    new_text = text[cut:]
    new_spans = []
    for start, end, style in spans:
        if end <= cut:
            continue
        new_spans.append([max(0, start - cut), max(0, end - cut), style])
    return new_text, new_spans


def append_block(row, block, heading=False):
    """Append prose/quote continuation to a numbered row with a paragraph break."""
    current_text, spans, breaks = row["text"], row["spans"], row["breaks"]
    if heading:
        offset = len(current_text)
        if current_text:
            breaks.append([offset, 0, 0])
            current_text += "\n"
            offset += 1
        clean = re.sub(r"\s+", " ", block["text"]).strip()
        spans.append([offset, offset + len(clean), 5])
        current_text += clean
        row["text"] = current_text
        return
    offset = len(current_text)
    if current_text:
        breaks.append([offset, 0, 0])
        current_text += "\n"
        offset += 1
    text = block["text"].strip()
    current_text += text
    for start, end, style in block.get("spans", []):
        spans.append([offset + start, offset + end, style])
    for at, kind, level in block.get("breaks", []):
        if at > 0 or kind == 2:
            breaks.append([offset + at, kind, level])
    row["text"] = current_text


def prepare_page(page_name, blocks, title_map):
    title = make_title(page_name, blocks)
    title_map.append(title)
    # Drop source page banner and page-level title headings from reading rows.
    cleaned = []
    saw_salutation = False
    for index, block in enumerate(blocks):
        text = block["text"]
        if index == 0 and re.match(r"(?i)^CATECHISM OF THE CATHOLIC CHURCH\s*SECOND EDITION", text):
            continue
        if block.get("kind") == "heading":
            if text.lower() in ("abbreviations",):
                continue
            cleaned.append({"kind": "heading", "text": text})
            continue
        if page_name in ("aposletr.htm", "aposcons.htm") and not saw_salutation:
            if text.startswith("JOHN PAUL, BISHOP"):
                saw_salutation = True
            else:
                continue
        if page_name == "abbrev.htm" and text.strip() == "Abbreviations":
            continue
        if block.get("bold_wrap"):
            if re.match(r"(?i)^(PART|SECTION|CHAPTER|ARTICLE)\b", text) or re.match(r"(?i)^Paragraph\s+\d", text):
                continue
        cleaned.append(dict(block))

    def block_number(block):
        text = block["text"]
        match = re.match(r"^(\d{1,4})\b[\s\u00a0]+(.+)", text, re.S)
        if match and len(text) > len(match.group(1)) + 2:
            number = int(match.group(1))
            if 1 <= number <= 2865:
                return number
        return None

    page_has_numbers = page_name not in ("aposletr.htm", "aposcons.htm", "credo.htm", "command.htm", "abbrev.htm") and any(
        block.get("kind") != "heading" and block_number(block)
        for block in cleaned
    )
    rows = []
    pending_headings = []
    pending_preamble = []
    current = None
    if not page_has_numbers:
        for block in cleaned:
            number = len(rows) + 1
            row = {"number": number, "text": block["text"],
                   "spans": [[a, b, st] for a, b, st in block.get("spans", [])],
                   "breaks": [[at, k, l] for at, k, l in block.get("breaks", []) if at > 0 or k == 2]}
            rows.append(row)
        if pending_headings:
            pass
        return rows, title
    for block in cleaned:
        text = block["text"]
        if block.get("kind") == "heading":
            pending_headings.append({"kind": "heading", "text": text})
            continue
        number = block_number(block)
        if number is not None:
            body_text, body_spans = strip_number_prefix(text, block.get("spans", []), number)
            row = {"number": number, "text": "", "spans": [], "breaks": []}
            for item in pending_preamble:
                append_block(row, item)
            pending_preamble.clear()
            for heading in pending_headings:
                append_block(row, heading, heading=True)
            pending_headings.clear()
            if row["text"]:
                row["breaks"].append([len(row["text"]), 0, 0])
                row["text"] += "\n"
            offset = len(row["text"])
            row["text"] += body_text
            for start, end, style in body_spans:
                row["spans"].append([offset + start, offset + end, style])
            for at, kind, level in block.get("breaks", []):
                if at > 0 or kind == 2:
                    row["breaks"].append([offset + at, kind, level])
            rows.append(row)
            current = row
            continue
        if block.get("bold_wrap") and len(text) <= 160:
            pending_headings.append({"kind": "heading", "text": text})
            continue
        if current is not None:
            append_block(current, block)
        else:
            pending_preamble.append(dict(block))
    if pending_headings and current is not None:
        for heading in pending_headings:
            append_block(current, heading, heading=True)
    elif pending_headings:
        row = {"number": len(rows) + 1, "text": "", "spans": [], "breaks": []}
        for heading in pending_headings:
            append_block(row, heading, heading=True)
        rows.append(row)
    return rows, title


def build():
    fetch_pages()
    title_map = []
    chapters = []
    numbers_seen = []
    for page_name in PAGE_ORDER:
        blocks = page_raw_blocks(CACHE / page_name)
        rows, title = prepare_page(page_name, blocks, title_map)
        out_rows = []
        for row in rows:
            text = row["text"].strip()
            if not text:
                continue
            spans = [[a, b, style] for a, b, style in row["spans"] if b > a]
            breaks = [[at, kind, level] for at, kind, level in row["breaks"] if at > 0 or kind == 2]
            if re.fullmatch(r"\d{1,4}", text):
                continue
            out_rows.append([row["number"], row["number"], text, breaks, spans])
            if row["number"] <= 2865 and page_name not in ("aposletr.htm", "aposcons.htm", "credo.htm", "command.htm", "abbrev.htm"):
                numbers_seen.append(row["number"])
        if not out_rows:
            raise ValueError(f"empty reading part for {page_name}")
        chapters.append(out_rows)
    # Verify no numbered paragraph lost or duplicated anywhere in main body.
    from collections import Counter
    counts = Counter(numbers_seen)
    missing = [n for n in range(1, 2866) if counts[n] == 0]
    duplicates = [n for n, count in counts.items() if count > 1]
    if missing or duplicates:
        raise ValueError(f"paragraph coverage error missing={missing[:10]} duplicates={duplicates[:10]}")
    return chapters, title_map


def main():
    chapters, titles = build()
    description = (
        "The complete Second Edition English text of the Catechism of the Catholic Church, "
        "with the Apostolic Letter Laetamur Magnopere, the Apostolic Constitution Fidei Depositum, "
        "the Prologue, all four parts and paragraphs 1–2865, the Credo and Ten Commandments charts, "
        "Abbreviations, and the 2018 revision of paragraph 2267."
    )
    license_text = (
        "© Libreria Editrice Vaticana · USCCB English translation · all rights reserved · "
        "source posted with permission (APSA case 130389)"
    )
    rights_basis = (
        "English translation for the United States © 1994, 1997 United States Conference of Catholic "
        "Bishops—Libreria Editrice Vaticana; Latin text © 1994, 1997 Libreria Editrice Vaticana. "
        "Second Edition revised according to the 1997 Latin text, with the 2018 revision of paragraph "
        "2267 promulgated by Pope Francis. Mounted from the Vatican-approved text posted by Saint "
        "Charles Borromeo Catholic Church under Amministrazione Del Patrimonio Della Sede Apostolica "
        "case number 130389; attribution and all rights reserved notices retained. This is not a "
        "public-domain or openly licensed edition."
    )
    edition = {
        "id": BOOK_ID,
        "abbrev": "CCC",
        "name": "Second Edition · Libreria Editrice Vaticana / USCCB English translation",
        "language": "en",
        "license": license_text,
        "copyright": rights_basis,
        "author": "Catholic Church",
        "translator": "United States Conference of Catholic Bishops · Libreria Editrice Vaticana",
        "published": "1992",
        "description": description,
        "source": SOURCE_URL,
        "sourceUrl": SOURCE_URL,
        "cover": f"assets/covers/{BOOK_ID}.jpg",
        "coverSourceUrl": "https://www.usccb.org/sites/default/files/styles/resource_image/public/2020-03/catechism.png.jpg?itok=o2sPrEu2",
        "pages": 925,
        "rank": 30,
        "group": "Ancient & religious",
        "chapterTitles": {BOOK_ID: titles},
        "editionNote": description,
        "books": [[BOOK_ID, TITLE, "CCC", len(chapters), 1, SOURCE_URL]],
        "chapters": chapters,
    }
    size = write_edition(edition)
    print(f"{BOOK_ID}: {len(chapters)} parts, {sum(len(p) for p in chapters)} rows, {size:,} bytes")


if __name__ == "__main__":
    main()
