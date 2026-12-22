#!/usr/bin/env python3
"""Import six complete mystical classics with explicit source boundaries."""
from __future__ import annotations

import re
import sys
from pathlib import Path

from import_additional import INFO, make
import import_additional as additional
from html_reader import read_html, paragraph, rows
from library_sources import REQUESTS
from import_standard import verse

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source" / "additional"
REQUEST = {entry[0]: entry for entry in [
  ("revelations-divine-love", "Revelations of Divine Love — Comfortable Words for Christ’s Lovers", "Julian of Norwich", 100, "c. 1373", "ancient", 17),
  ("presence-god", "The Practice of the Presence of God", "Brother Lawrence", 60, "1692", "ancient", 18),
  ("on-loving-god", "On Loving God", "Bernard of Clairvaux", 50, "c. 1128", "ancient", 19),
  ("christian-liberty", "Concerning Christian Liberty", "Martin Luther", 45, "1520", "ancient", 20),
  ("didache", "The Didache", "Charles H. Hoole", 20, "c. 50–100", "ancient", 21),
  ("diognetus", "The Epistle to Diognetus", "Anonymous", 20, "c. 130–230", "ancient", 22),
]}
for entry in REQUEST:
    REQUESTS.append(entry)


def part(root, begin, end):
    flat = list(root.find_all())
    current = []
    for node in flat[begin:end]:
        if node.tag in {"p", "li", "tr", "pre"} or (node.tag == "div" and "poem" in node.classes):
            block = paragraph(node)
            if block["text"] and "pagenum" not in node.classes:
                current.append(block)
    if not current:
        raise ValueError("empty source section")
    return rows(current)


def following(root, node, next_node=None):
    return part(root, root.find_all().index(node) + 1, root.find_all().index(next_node) if next_node else len(root.find_all()))


def from_id(root, anchor_id, next_id=None):
    flat = list(root.find_all())
    first = next(i for i, node in enumerate(flat) if node.attrs.get("id") == anchor_id)
    end = next((i for i, node in enumerate(flat) if i > first and next_id and node.attrs.get("id") == next_id), len(flat))
    return part(root, first + 1, end)


def text_slice(root, start_label, end_label=None):
    flat = list(root.find_all())
    start = next(i for i, node in enumerate(flat) if normalized_text(node).lower() == start_label.lower())
    end = next((i for i, node in enumerate(flat) if end_label and normalized_text(node).lower() == end_label.lower()), len(flat))
    # Ensure an exclusive slice, not heading text repeated as its own chapter.
    if end == len(flat) and end_label:
        end = next(i for i, node in enumerate(flat) if i > start and normalized_text(node).lower() == end_label.lower())
    return part(root, start + 1, end if end_label and end_label != start_label else len(flat))


def normalized_text(node):
    return " ".join(node.text().split()).strip().strip(".")


def labelled(root, current_label, next_label=None):
    flat = list(root.find_all())
    start = next(i for i, node in enumerate(flat) if normalized_text(node).lower() == current_label.lower())
    end = next((i for i, node in enumerate(flat) if i > start and node.attrs.get("id") == "pg-footer-heading"), len(flat)) if not next_label else next(i for i, node in enumerate(flat) if i > start and normalized_text(node).lower() == next_label.lower())
    return part(root, start + 1, end)


def presence_of_god():
    root = read_html(SOURCE / "presence-god.html")
    preface_part = labelled(root, "PREFACE", "CONVERSATIONS")
    parts = [("Preface", preface_part)]
    ordinal = {"FIRST": 1, "SECOND": 2, "THIRD": 3, "FOURTH": 4, "FIFTH": 5, "SIXTH": 6, "SEVENTH": 7, "EIGHTH": 8, "NINTH": 9, "TENTH": 10, "ELEVENTH": 11, "TWELFTH": 12, "THIRTEENTH": 13, "FOURTEENTH": 14, "FIFTEENTH": 15}
    flat = list(root.find_all())
    positions = {normalized_text(node).upper(): index for index, node in enumerate(flat) if normalized_text(node) in {"CONVERSATIONS", "LETTERS"} or normalized_text(node).endswith(" CONVERSATION")}
    words = ["FIRST", "SECOND", "THIRD", "FOURTH"]
    for index, word in enumerate(words):
        title_key = word + " CONVERSATION"
        if title_key not in positions:
            raise ValueError(f"missing conversation heading {title_key}")
        start = positions[title_key]
        end = positions[words[index + 1] + " CONVERSATION"] if index + 1 < len(words) else positions["LETTERS"]
        content = part(root, start + 1, end)
        title = next((node.text() for node in root.find_all() if normalized_text(node).upper() == title_key), word.title())
        parts.append((title, content))
    for word, number in ordinal.items():
        letter = f"{word} LETTER"
        next_letter = f"{list(ordinal)[number]} LETTER" if number < 15 else None
        content = labelled(root, letter, next_letter)
        title = next((node.text() for node in root.find_all() if normalized_text(node).upper() == letter), letter.title())
        parts.append((title, content))
    if len(parts) != 20:
        raise ValueError(f"expected preface + 4 conversations + 15 letters, got {len(parts)}")
    return parts


def loving_god():
    root = read_html(SOURCE / "loving-god.html")
    dedication = from_id(root, "sec-1", "sec-2")
    chapters = [("Dedication", dedication)]
    titles = [node.text() for node in root.find_all("h2") if normalized_text(node).lower().startswith(("chapter i", "chapter ii", "chapter iii", "chapter iv", "chapter v", "chapter vi", "chapter vii", "chapter viii", "chapter ix", "chapter x"))]
    heading_ids = {node.attrs.get("id"): node for node in root.find_all("h2")}
    for index in range(2, 17):
        anchor = f"sec-{index}"
        next_anchor = f"sec-{index + 1}" if f"sec-{index + 1}" in heading_ids else None
        heading = heading_ids[anchor]
        content = from_id(root, anchor, next_anchor)
        chapters.append((normalized_text(heading), content))
    if len(chapters) != 16:
        raise ValueError(f"expected Dedication + 15 chapters, got {len(chapters)}")
    return chapters

    seen = set()
    ordered = [t for t in titles if not (t in seen or seen.add(t))]
    for index, title in enumerate(ordered):
        end_title = ordered[index + 1] if index + 1 < len(ordered) else "Where else to read this work"
        content = labelled(root, title, end_title)
        chapters.append((title, content))
    if len(chapters) != 16:
        raise ValueError(f"expected Bernard dedication + 15 chapters, got {len(chapters)}")
    return chapters


def revelations():
    raw = (SOURCE / "comfortable-words.txt").read_text(encoding="utf-8", errors="replace")
    marks = list(re.finditer(r"^CHAPTER\s+([IVXLC]+)\s*$", raw, re.M))
    glossary = re.search(r"^GLOSSARY\s*$", raw, re.M)
    if not glossary:
        raise ValueError("Julian glossary marker missing")
    if len(marks) != 25:
        raise ValueError(f"Julian chapter count: expected 25, got {len(marks)}")
    roman = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX", "XXI", "XXII", "XXIII", "XXIV", "XXV"]
    if [m.group(1).strip() for m in marks] != roman:
        raise ValueError("Julian chapter sequence is not I–XXV")
    parts = []
    for index, mark in enumerate(marks):
        start = mark.end()
        end = marks[index + 1].start() if index + 1 < len(marks) else glossary.start()
        body = raw[start:end].strip()
        blocks = []
        for offset, paragraph_text in enumerate(re.split(r"\n\s*\n", body)):
            clean = " ".join(paragraph_text.split())
            if clean:
                blocks.append([offset + 1, offset + 1, clean, [], []])
        parts.append((f"Chapter {mark.group(1)}", blocks))
    return parts


def didache():
    root = read_html(SOURCE / "didache.html")
    flat = list(root.find_all())
    begin = next(i for i, node in enumerate(flat) if normalized_text(node) == "CHAPTER 1")
    finish = next(i for i, node in enumerate(flat) if i > begin and "The End of the Didache" in node.text())
    chunks, at = [], 1
    for index in range(begin, finish):
        if normalized_text(flat[index]) == f"CHAPTER {at}":
            end = next((j for j in range(index + 1, finish) if normalized_text(flat[j]) == f"CHAPTER {at + 1}"), finish)
            content = part(root, index + 1, end)
            chunks.append((f"Chapter {at}", content))
            at += 1
    if at != 17 or len(chunks) != 16:
        raise ValueError(f"Didache chapter sequence failed: {len(chunks)}")
    return chunks


def diognetus():
    root = read_html(SOURCE / "diognetus.html")
    candidates = [node for node in root.find_all("h2") if normalized_text(node).upper() == "THE EPISTLE TO DIOGNETUS"]
    if not candidates:
        raise ValueError("missing Diognetus title")
    start = root.find_all().index(candidates[0])
    chapters = []
    flat = list(root.find_all())
    roman = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii"]
    for number, numeral in enumerate(roman, 1):
        expr = re.compile(r"^chap\.\s+" + re.escape(numeral) + r"\.", re.I)
        match = next(i for i in range(start, len(flat)) if flat[i].tag.startswith("h") and expr.search(normalized_text(flat[i])))
        end = next((j for j in range(match + 1, len(flat)) if flat[j].attrs.get("id") == "hermas"), len(flat)) if number == 12 else next(j for j, node in enumerate(flat) if j > match and node.tag.startswith("h") and re.match(r"^chap\.\s+" + re.escape(roman[number]) + r"\.", normalized_text(node), re.I))
        content = part(root, match + 1, end)
        chapters.append((normalized_text(flat[match]), content))
        start = match + 1
    if len(chapters) != 12:
        raise ValueError(f"Diognetus expected 12 chapters, got {len(chapters)}")
    return chapters



INFO["revelations-divine-love"] = (revelations, "Rev. Dundas Harford", "comfortable-words-cover.jpg", "https://archive.org/details/comfortablewords00juliuoft", "Public domain in the USA · 1911 Harford Amherst Short Text edition", "The complete recovered Amherst Short Text, not the 86-chapter Long Text and not an abridgement. Rev. Dundas Harford’s spelling, punctuation and paragraphing, including all 25 chapters and the introduction, through CHAPTER XXV before the GLOSSARY.")
INFO["presence-god"] = (presence_of_god, "English translation attributed to no named translator; Joseph de Beaufort, compiler", "presence-god-cover.jpg", "https://www.gutenberg.org/ebooks/13871", "Public domain in the USA · Project Gutenberg #13871", "All four conversations and all 15 letters, plus the preface. This is the complete 1895 Fleming H. Revell English edition, not the copyrighted Lightheart edition.")
INFO["on-loving-god"] = (loving_god, "William Harman van Allen", "loving-god-cover.jpg", "https://exchanged.education/read/49/on-loving-god", "Public domain in the US", "All 15 chapters and dedication from Saint Bernard On Loving God, translated by William Harman van Allen, Caldey Books no. 1, 1909. Not the incomplete Patmore selection.")
INFO["christian-liberty"] = (lambda: [("Letter of Martin Luther to Pope Leo X.", from_id_root("link2H_4_0001")), ("Concerning Christian Liberty", from_id_root("link2H_4_0002"))], "R. S. Grignon", "christian-liberty-cover.jpg", "https://www.gutenberg.org/ebooks/1911", "Public domain in the USA · Project Gutenberg #1911", "The complete Grignon translation with the dedicatory letter to Pope Leo X followed by Concerning Christian Liberty. No invented chapter divisions.")
INFO["didache"] = (didache, "Charles H. Hoole", "didache-cover.jpg", "https://www.earlychristianwritings.com/text/didache-hoole.html", "Public domain in the USA · 1894", "The complete 16 chapters and 100 verse labels from Hoole’s 1894 translation, ending at {The End of the Didache}.")
INFO["diognetus"] = (diognetus, "Alexander Roberts and James Donaldson", "diognetus-cover.jpg", "https://www.gutenberg.org/ebooks/77576", "Public domain in the USA · Project Gutenberg #77576", "The complete 12-chapter Epistle to Diognetus, from its second occurrence to the start of Hermas. Other works in the Apostolic Fathers volume are excluded.")

# Only one helper is shared here. The direct source for Luther in the page cache
# differs from Diognetus/others, so make its boundary explicit.
def from_id_root(anchor_id):
    return from_id(read_html(SOURCE / "christian-liberty.html"), anchor_id)


def build(selected=None):
    additional.REQUEST.update(REQUEST)
    for book_id in selected or REQUEST:
        result = make(book_id, INFO[book_id][0])
        print(f"{book_id:28} {result['parts']:3} parts {result['words']:8,} words")


if __name__ == "__main__":
    build(sys.argv[1:] or None)
