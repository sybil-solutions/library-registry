#!/usr/bin/env python3
"""Import verified Project Gutenberg public-domain English editions.

Every work here is marked "Public domain in the USA." on its Project Gutenberg
ebook page. Kafka's Project Gutenberg English translations (#7849, #5200) are
translator-copyrighted and are intentionally excluded.
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

from html_reader import read_html, paragraph
from import_gutenberg import normalized
from import_standard import count_words, dump, rows_for, write_edition
from library_sources import GROUPS, GUTENBERG_CLASSICS

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source" / "additional"
OUT = ROOT / ".cache/content" / "data"
REQUEST = {entry[0]: entry for entry in __import__("library_sources").REQUESTS}
CATALOG = {row[0]: row for row in GUTENBERG_CLASSICS}


def title_case(text):
    """Normalize an all-caps PG heading without uppercasing apostrophe suffixes."""
    def word(match):
        word = match.group(0)
        if re.fullmatch(r"[IVXLCDM]+", word):
            return word
        return word[:1].upper() + word[1:].lower()
    return re.sub(r"[A-Za-z]+(?:[’'][A-Za-z]+)*", word, text)


def bold_block(text):
    return {"kind": "p", "text": text, "spans": [[0, len(text), 5]], "breaks": []}


def heading_text(node):
    """Heading text without Project Gutenberg footnote-reference markers."""
    def collect(current):
        if isinstance(current, str):
            return current
        if current.tag == "a" and current.attrs.get("href", "").startswith("#linknote"):
            return ""
        return "".join(collect(child) for child in current.children)
    return normalized(collect(node))


def load_items(path):
    """Extract ordered heading and paragraph blocks, stopping before PG footer."""
    root = read_html(path)
    items = []
    STOP = object()

    def visit(node):
        classes = node.classes
        node_id = node.attrs.get("id", "")
        if node.tag == "footer" or node_id == "pg-footer" or "pgfooter" in classes:
            return STOP
        if node.tag == "h2" and node_id == "pg-footer-heading":
            return STOP
        if node.tag in {"script", "style", "svg", "noscript", "head"}:
            return
        if node.tag == "header" and ("pgheader" in classes or node_id == "pg-header"):
            return
        if node.tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            text = heading_text(node)
            if text:
                items.append({"type": "heading", "tag": node.tag, "text": text,
                              "id": node_id, "classes": set(classes)})
            return
        if node.tag in {"p", "li", "tr", "pre"} or (node.tag == "div" and "poem" in classes):
            nested = [child for child in node.children
                      if not isinstance(child, str) and child.tag in {"p", "ol", "ul", "li", "pre"}]
            if nested and node.tag != "pre":
                for child in nested:
                    if visit(child) is STOP:
                        return STOP
            else:
                block = paragraph(node)
                if block["text"] and "pagenum" not in classes and not re.fullmatch(r"\[\d+\]", block["text"]):
                    items.append({"type": "block", "block": block, "node": node,
                                  "classes": set(classes)})
            return
        for child in node.children:
            if not isinstance(child, str) and visit(child) is STOP:
                return STOP

    visit(root)
    return items


def run_items(items, rules=(), inline_levels=("h3", "h4", "h5", "h6"),
              skip_block=None, stop_block=None, single=None):
    titles, parts, current, active, state = [], [], [], False, {}
    stopped = False

    def flush():
        nonlocal current, active
        if active:
            rows = rows_for(current)
            if not rows:
                raise ValueError(f"empty reading part: {titles[-1]}")
            parts.append(rows)
            current = []
            active = False

    def start(title):
        nonlocal active
        flush()
        titles.append(title)
        active = True

    for item in items:
        if stopped:
            break
        if item["type"] == "heading":
            level, text = item["tag"], item["text"]
            handled = False
            for rule in rules:
                regex = rule.get("match")
                if isinstance(regex, str):
                    regex = re.compile(regex)
                if regex is not None and not regex.match(text):
                    continue
                if rule.get("level") and level != rule["level"]:
                    continue
                if rule.get("levels") and level not in rule["levels"]:
                    continue
                kind = rule["kind"]
                if kind == "ignore":
                    pass
                elif kind == "context":
                    state.update(rule["set"](state, text))
                elif kind == "start":
                    title = rule["title"](state, text)
                    if title is not None:
                        if not (rule.get("coalesce") and titles and titles[-1] == title):
                            start(title)
                elif kind == "stop":
                    flush()
                    stopped = True
                handled = True
                break
            if handled:
                continue
            if not active:
                continue
            if level in inline_levels:
                current.append(bold_block(text))
        else:
            if single is not None and not active:
                start(single)
            if not active:
                continue
            block = item["block"]
            if block["text"].strip() == "." or block["text"].startswith("New original cover art included with this eBook"):
                continue
            if skip_block and skip_block(item):
                continue
            if stop_block and stop_block(item):
                flush()
                stopped = True
                continue
            current.append(block)
    flush()
    return titles, parts


def rules_for(book_id):
    if book_id == "crime-punishment":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"CRIME AND PUNISHMENT"),
            dict(kind="start", level="h2", match=r"TRANSLATOR’S PREFACE", title=lambda s, t: "Translator’s Preface"),
            dict(kind="ignore", level="h2", match=r"CRIME AND PUNISHMENT$"),
            dict(kind="context", level="h2", match=r"PART [IVX]+$", set=lambda s, t: {"part": title_case(t)}),
            dict(kind="context", level="h2", match=r"EPILOGUE$", set=lambda s, t: {"part": "Epilogue"}),
            dict(kind="start", level="h2", match=r"CHAPTER [IVX]+$",
                 title=lambda s, t: f"{s['part']} · {title_case(t)}" if s.get("part") else title_case(t)),
            dict(kind="start", level="h3", match=r"^[IVX]+$",
                 title=lambda s, t: f"{s['part']} · {t}" if s.get("part") == "Epilogue" else None),
        ], inline_levels={"h3"})
    if book_id == "brothers-karamazov":
        def book_label(text):
            match = re.match(r"(Book [IVX]+)", text)
            return match.group(1) if match else text
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"The Brothers Karamazov"),
            dict(kind="ignore", level="h2", match=r"Contents$"),
            dict(kind="context", level="h2", match=r"PART [IVX]+$", set=lambda s, t: {"part": title_case(t)}),
            dict(kind="context", level="h2", match=r"Book [IVX]+", set=lambda s, t: {"book": book_label(t)}),
            dict(kind="context", level="h2", match=r"EPILOGUE$", set=lambda s, t: {"part": "Epilogue", "book": ""}),
            dict(kind="start", level="h2", match=r"Chapter ",
                 title=lambda s, t: " · ".join(x for x in [s.get("part", ""), s.get("book", ""), t] if x)),
        ])
    if book_id == "demons":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"THE POSSESSED"),
            dict(kind="ignore", level="h2", match=r"Contents"),
            dict(kind="context", level="h2", match=r"PART [IVX]+$", set=lambda s, t: {"part": title_case(t)}),
            dict(kind="start", level="h2", match=r"CHAPTER [IVX]+",
                 title=lambda s, t: f"{s['part']} · {title_case(t)}"),
        ])
    if book_id == "idiot":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"The Idiot"),
            dict(kind="ignore", level="h2", match=r"Contents"),
            dict(kind="context", level="h2", match=r"PART [IVX]+$", set=lambda s, t: {"part": title_case(t)}),
            dict(kind="start", level="h3", match=r"^[IVX]+\.$",
                 title=lambda s, t: f"{s['part']} · {t.rstrip('.')}"),
        ], inline_levels=set())
    if book_id == "poor-folk":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"POOR FOLK"),
            dict(kind="ignore", level="h2", match=r"(By Fyodor Dostoyevsky|Contents)$"),
            dict(kind="start", level="h2",
                 match=r"(January|February|March|April|May|June|July|August|September|October|November|December)",
                 title=lambda s, t: t.rstrip(".")),
        ], inline_levels={"h3"})
    if book_id == "gambler":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"The Gambler"),
            dict(kind="ignore", level="h2", match=r"Contents"),
            dict(kind="start", level="h2", match=r"^[IVX]+$", title=lambda s, t: t),
        ], inline_levels=set())
    if book_id == "duel-chekhov":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"THE DUEL AND OTHER STORIES"),
            dict(kind="ignore", level="h2", match=r"By Anton Tchekhov$"),
            dict(kind="stop", level="h2", match=r"EXCELLENT PEOPLE$"),
            dict(kind="start", level="h3", match=r"^[IVX]+$", title=lambda s, t: t),
        ], inline_levels=set())
    if book_id == "anna-karenina":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"ANNA KARENINA"),
            dict(kind="context", level="h2", match=r"PART [A-Z]+$", set=lambda s, t: {"part": title_case(t)}),
            dict(kind="start", level="h3", match=r"Chapter \d+$",
                 title=lambda s, t: f"{s['part']} · {t}"),
        ], inline_levels=set())
    if book_id == "war-peace":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"WAR AND PEACE"),
            dict(kind="ignore", level="h2", match=r"(By Leo Tolstoy/Tolstoi|Contents)$"),
            dict(kind="context", level="h2", match=r"(BOOK [A-Z]+.*|FIRST EPILOGUE.*|SECOND EPILOGUE.*)$",
                 set=lambda s, t: {"book": title_case(t)}),
            dict(kind="start", level="h2", match=r"CHAPTER [IVX]+$",
                 title=lambda s, t: f"{s['book']} · {title_case(t)}"),
        ], inline_levels={"h3", "h4"})
    if book_id == "dead-souls":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"DEAD SOULS"),
            dict(kind="ignore", level="h2", match=r"(Introduction By John Cournos|PREPARER’S NOTE|CONTENTS)$"),
            dict(kind="start", level="h2", match=r"(INTRODUCTION|AUTHOR’S PREFACE.*)$",
                 title=lambda s, t: title_case(t)),
            dict(kind="context", level="h2", match=r"PART [IVX]+$", set=lambda s, t: {"part": title_case(t)}),
            dict(kind="ignore", level="h2", match=r"FOOTNOTES:$"),
            dict(kind="start", level="h3", match=r"CHAPTER [IVX]+$",
                 title=lambda s, t: f"{s['part']} · {title_case(t)}"),
        ], inline_levels={"h3"})
    if book_id == "fathers-sons":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"FATHERS AND SONS"),
            dict(kind="ignore", level="h2", match=r"IVAN S. TURGENEV"),
            dict(kind="ignore", level="h4", match=r"(Translated from|INTRODUCTION$)"),
            dict(kind="start", level="h4", match=r"^[IVX]+$", title=lambda s, t: t),
        ], inline_levels={"h3", "h4"})
    if book_id == "queen-spades":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"THE QUEEN OF SPADES"),
            dict(kind="ignore", level="h2", match=r"By Alexander"),
            dict(kind="ignore", level="h4", match=r"Translated by"),
        ], inline_levels=set(), single="The Queen of Spades")
    if book_id == "call-cthulhu":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"The CALL of CTHULHU"),
            dict(kind="ignore", level="h2", match=r"By H.P. LOVECRAFT"),
        ], inline_levels=set(), single="The Call of Cthulhu",
            skip_block=lambda item: item["block"]["text"].startswith("[Transcriber's Note"))
    if book_id == "dunwich-horror":
        return dict(rules=[], inline_levels=set(), single="The Dunwich Horror",
                    skip_block=lambda item: item["block"]["text"].startswith("[Transcriber's")
                    or item["block"]["text"].strip() == "by H. P. LOVECRAFT")
    if book_id == "shadow-over-innsmouth":
        return dict(rules=[], inline_levels=set(), single="The Shadow Over Innsmouth",
                    skip_block=lambda item: item["block"]["text"].startswith("[Transcriber's")
                    or item["block"]["text"].strip() in {"Horrifying Novelette", "By H. P. LOVECRAFT"}
                    or item["block"]["text"].startswith("Unspeakable monstrousness"))
    if book_id == "mountains-madness":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="ignore", level="h2", match=r"By H. P."),
        ], single="At the Mountains of Madness",
            skip_block=lambda item: item["block"]["text"].startswith("[Transcriber's"))
    if book_id == "colour-out-of-space":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="ignore", level="h2", match=r"By H. P."),
        ], single="The Colour Out of Space",
            skip_block=lambda item: item["block"]["text"].startswith("[Transcriber's")
            or item["block"]["text"].startswith("Here is a totally different story"))
    if book_id == "fall-usher":
        return dict(rules=[dict(kind="ignore", level="h1", match=r".")], single="The Fall of the House of Usher")
    if book_id == "time-machine":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"The Time Machine"),
            dict(kind="ignore", level="h2", match=r"CONTENTS$"),
            dict(kind="start", level="h2", match=r"(?:[IVX]+\.|Epilogue$)", title=lambda s, t: t),
        ], inline_levels={"h3", "h4"})
    if book_id == "war-worlds":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"The War of the Worlds"),
            dict(kind="ignore", level="h2", match=r"(by H. G. Wells|Contents)$"),
            dict(kind="context", level="h2", match=r"BOOK (ONE|TWO)",
                 set=lambda s, t: {"book": title_case(t)}),
            dict(kind="start", level="h2", match=r"^[IVX]+\.", title=lambda s, t: f"{s['book']} · {title_case(t)}"),
        ], inline_levels={"h3", "h4", "h5"})
    if book_id == "dracula":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"D R A C U L A"),
            dict(kind="ignore", level="h2", match=r"(Contents|D R A C U L A)$"),
            dict(kind="start", level="h2", match=r"^CHAPTER ", title=lambda s, t: title_case(t)),
        ], inline_levels={"h3", "h4"},
            stop_block=lambda item: item["block"]["text"].startswith("There’s More to Follow"))
    if book_id == "frankenstein":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"Frankenstein"),
            dict(kind="ignore", level="h2", match=r"(by Mary|CONTENTS$)"),
            dict(kind="start", level="h2", match=r"^(Letter \d+|Chapter \d+)", title=lambda s, t: t),
        ], inline_levels={"h3", "h4"})
    if book_id == "sherlock-holmes":
        def case_title(text):
            match = re.match(r"^([IVX]+)\.\s*(.*)$", text)
            roman, rest = match.group(1), match.group(2)
            small = {"a", "an", "the", "of", "in", "to", "and", "or", "for", "with", "on", "at", "by", "from", "up", "as", "but"}
            words = rest.lower().title().split(" ")
            out = []
            for index, word in enumerate(words):
                low = word.lower().strip(".,:;")
                out.append(word.lower() if 0 < index < len(words) - 1 and low in small else word)
            return f"{roman}. {' '.join(out)}"
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"The Adventures of Sherlock Holmes"),
            dict(kind="ignore", level="h2", match=r"(by Arthur Conan Doyle|Contents)$"),
            dict(kind="start", level="h2", match=r"^[IVX]+\.", title=lambda s, t: case_title(t)),
        ], inline_levels={"h3", "h4", "h5"})
    if book_id == "christmas-carol":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="ignore", level="h2", match=r"(A Ghost Story of Christmas|CHARLES DICKENS|CONTENTS|ILLUSTRATIONS)$"),
            dict(kind="ignore", level="h4", match=r"."),
            dict(kind="start", level="h3", match=r"PREFACE$", title=lambda s, t: "Preface"),
            dict(kind="start", level="h2", match=r"STAVE ", title=lambda s, t: title_case(t).rstrip(".")),
        ], inline_levels={"h3"})
    if book_id == "around-world":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"Around the World"),
            dict(kind="ignore", level="h2", match=r"(by Jules Verne|Contents)$"),
            dict(kind="start", level="h2", match=r"CHAPTER ", title=lambda s, t: title_case(t)),
        ], inline_levels={"h3", "h4", "h5"})
    if book_id == "great-expectations":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="ignore", level="h2", match=r"(by Charles Dickens|Contents)$"),
            dict(kind="start", level="h2", match=r"Chapter ", title=lambda s, t: t.rstrip(".")),
        ], inline_levels={"h3", "h4", "h5"})
    if book_id == "bhagavad-gita":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="start", level="h3", match=r"(PREFACE$|CHAPTER [IVX]+$)",
                 title=lambda s, t: title_case(t)),
        ], inline_levels={"h4", "h5"})
    if book_id == "paradise-regained":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="ignore", level="h2", match=r"(by John Milton|Contents)$"),
            dict(kind="start", level="h2", match=r"THE (FIRST|SECOND|THIRD|FOURTH) BOOK$",
                 title=lambda s, t: title_case(t)),
        ], inline_levels={"h3", "h4"})
    if book_id == "bushido":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="ignore", level="h2", match=r"CONTENTS$"),
            dict(kind="start", level="h2",
                 match=r"^(PREFACE.*|BUSHIDO AS AN ETHICAL SYSTEM.*|SOURCES OF BUSHIDO.*|RECTITUDE.*|COURAGE.*|BENEVOLENCE.*|POLITENESS.*|VERACITY.*|HONOR.*|THE DUTY OF LOYALTY.*|EDUCATION.*|SELF-CONTROL.*|THE INSTITUTIONS.*|THE SWORD.*|THE TRAINING.*|THE INFLUENCE.*|IS BUSHIDO.*|THE FUTURE.*)$",
                 title=lambda s, t: title_case(t).rstrip(",.")),
        ], inline_levels={"h3", "h4"})
    profiles = {c["id"]: c.get("profile") for c in __import__("library_sources")._acquisition_candidates()}
    profile = profiles.get(book_id, "")
    if profile == "numbered-h2":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="ignore", level="h2", match=r"(Contents|Introduction|Preface)$", ),
            dict(kind="start", level="h2", match=r"(Chapter [IVX]+|The [A-Z].*)",
                 title=lambda s, t: t.rstrip(".")),
        ], inline_levels={"h3", "h4"})
    if profile == "books-roman":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="start", level="h2", match=r"BOOK [IVX]+$", title=lambda s, t: title_case(t)),
        ], inline_levels={"h3", "h4", "h5"})
    if profile in {"roman-titled", "roman-titled-prologue"}:
        rules = [
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="ignore", level="h2", match=r"(William Hope Hodgson|by Joseph.*|Contents)$"),
            dict(kind="stop", level="h2", match=r"(FOOTNOTES:|Grief)", ),
        ]
        if profile.endswith("prologue"):
            rules.append(dict(kind="start", level="h2", match=r"PROLOGUE$", title=lambda s, t: "Prologue"))
        rules.append(dict(kind="start", level="h2", match=r"^[IVX]+\b",
                          title=lambda s, t: " · ".join(x.strip().rstrip(".") for x in [t.split(" ", 1)[0], title_case(t.split(" ", 1)[1]) if " " in t else ""] if x)))
        return dict(rules=rules, inline_levels={"h3", "h4"},
                    stop_block=lambda item: item["block"]["text"].startswith("Other books by"))
    if profile == "preface-numeral-chapters":
        def preface_chapter_title(state, text):
            words = title_case(text.rstrip(".")).split()
            small = {"a", "an", "and", "at", "but", "by", "for", "from", "in", "into",
                     "nor", "of", "on", "or", "the", "to", "with"}
            first_word = 1 if re.fullmatch(r"[IVXLCDM]+\.", words[0]) else 0
            return " ".join(w.lower() if index > first_word and w.lower() in small else w
                            for index, w in enumerate(words))
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="ignore", level="h2", match=r"(?:[Bb]y .+|Contents)$"),
            dict(kind="start", level="h2",
                 match=r"^(?:THE CUSTOM-HOUSE|[IVX]+\. .+)$",
                 title=preface_chapter_title),
        ], inline_levels={"h3", "h4", "h5"})
    if profile == "named-h2":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="ignore", level="h2", match=r"(?:[Bb][Yy] .+|Contents)$"),
            dict(kind="ignore", level="h3", match=r"^(?:By |Translated by )"),
            dict(kind="ignore", level="h4", match=r"^(?:By |Translated by )"),
            dict(kind="start", level="h2", match=r".", title=lambda s, t: t.rstrip(".")),
        ], inline_levels={"h3", "h4"})
    if profile == "dialogues":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="start", level="h4", match=r"(INTRODUCTION|AUTHOR['’]S PREFACE|DIALOGUE THE .*)$",
                 title=lambda s, t: ("Author’s Preface" if t.startswith("AUTHOR") else ("Introduction" if t == "INTRODUCTION" else t.split()[0].title()+" "+t.split()[1].lower()+" "+t.split()[2].capitalize()))),
        ], inline_levels={"h3", "h5"},
            skip_block=lambda item: item["block"]["text"].startswith("CONTENTS "))
    if profile == "dialogues-h4":
        return dict(rules=[
            dict(kind="ignore", level="h4",
                 match=r"(TRANSLATED|BY|CHARLES EDWARDES\.|With Biographical Sketch\.|THE END\.)$"),
            dict(kind="start", level="h4", match=r".",
                 title=lambda s, t: title_case(re.sub(r"\s*\[\d+\]", "", t).rstrip(".:"))),
        ], inline_levels={"h3", "h5"})
    if profile == "analects":
        def book_title(s, t):
            m = re.search(r"BOOK ([IVX]+)\.?\s*(.*)", t)
            return ("Book " + m.group(1) + (" · " + title_case(m.group(2)).rstrip(".") if m.group(2).strip() else "")) if m else title_case(t)
        return dict(rules=[
            dict(kind="ignore", level="h2", match=r"THE CHINESE CLASSICS"),
            dict(kind="ignore", level="h4", match=r"IN FIVE VOLUMES"),
            dict(kind="ignore", level="h5", match=r"^CONFUCIAN ANALECTS THE GREAT"),
            dict(kind="start", level="h2", match=r"^CONFUCIAN ANALECTS\. BOOK ", title=book_title),
            dict(kind="start", level="h4", match=r"^BOOK ", title=book_title),
            dict(kind="start", level="h5", match=r"^BOOK ", title=book_title),
        ], inline_levels={"h5"}, stop_block=lambda item: item["block"]["text"].startswith("End of the Project"))
    if profile == "decameron":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"(Decameron)$"),
            dict(kind="ignore", level="h2", match=r"(The|Giovanni Boccaccio|Contents)$"),
            dict(kind="start", level="h2", match=r"^Proem$", title=lambda s, t: t),
            dict(kind="context", level="h1", match=r"^Day the ", set=lambda s, t: {"day": t}),
            dict(kind="start", level="h1", match=r"^(Day the .*|Conclusion of the Author)$",
                 title=lambda s, t: t),
            dict(kind="start", level="h2", match=r"^THE .* STORY$",
                 title=lambda s, t: f"{s.get('day') or 'The Decameron'} · {title_case(t)}"),
            dict(kind="stop", level="h2", match=r"FOOTNOTES"),
        ], inline_levels={"h3", "h4"})
    if profile == "books-numeral":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="ignore", level="h2", match=r"Contents$"),
            dict(kind="ignore", level="h4", match=r"PARADISE LOST\.?$"),
            dict(kind="ignore", level="h5", match=r"THE END OF THE .* BOOK\.$"),
            dict(kind="start", level="h2", match=r"BOOK [IVX]+\.$",
                 title=lambda s, t: title_case(t.rstrip("."))),
        ], inline_levels={"h3"},
            skip_block=lambda item: item["block"]["text"].strip() == "THE END.")
    if profile == "books-numeral-preface":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="ignore", level="h2", match=r"(?:Contents|THE ODYSSEY)$"),
            dict(kind="stop", level="h2", match=r"(?:FOOTNOTES:|THE FULL PROJECT GUTENBERG)"),
            dict(kind="start", level="h2", match=r"(?:PREFACE TO .* EDITION|BOOK [IVX]+)$",
                 title=lambda s, t: title_case(t)),
        ], inline_levels={"h3", "h4"},
            skip_block=lambda item: item["block"]["text"].strip() == "THE END.")
    if profile == "roman-chapters":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="ignore", level="h2", match=r"Contents$"),
            dict(kind="start", level="h2", match=r"^(?:PREFACE|CHAPTER [IVX]+\.?)$",
                 title=lambda s, t: title_case(t.rstrip("."))),
        ], inline_levels={"h3"},
            skip_block=lambda item: item["block"]["text"].strip() == "FINIS.")
    if profile == "roman-chapters-preface":
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="start", level="h2", match=r"^INTRODUCTION$",
                 title=lambda s, t: "Introduction"),
            dict(kind="start", level="h2", match=r"^PREFACE TO THE FIRST EDITION\.?$",
                 title=lambda s, t: "Preface to the First Edition"),
            dict(kind="start", level="h2",
                 match=r"^SONNET TO THE RIGHT HONOURABLE LADY MARY COKE\.?$",
                 title=lambda s, t: "Sonnet to the Right Honourable Lady Mary Coke"),
            dict(kind="start", level="h2", match=r"^CHAPTER [IVX]+\.?$",
                 title=lambda s, t: title_case(t.rstrip("."))),
        ], inline_levels={"h3"},
            skip_block=lambda item: item["block"]["text"].strip() == "FINIS.")
    if profile == "drama-h2":
        def drama_title(text):
            words = title_case(text.rstrip(".")).split()
            small = {"a", "an", "the", "at", "of", "on", "in", "to", "and", "or"}
            return " ".join(w.lower() if index and w.lower() in small else w
                            for index, w in enumerate(words))
        return dict(rules=[
            dict(kind="ignore", level="h1", match=r"."),
            dict(kind="ignore", level="h2", match=r"(Contents|FOOTNOTES)$"),
            dict(kind="ignore", level="h3", match=r"^FOOTNOTES$"),
            dict(kind="start", level="h2",
                 match=r"^(OEDIPUS THE KING|OEDIPUS AT COLONUS|ANTIGONE)$",
                 coalesce=True, title=lambda s, t: drama_title(t)),
        ], inline_levels={"h3", "h4"},
            skip_block=lambda item: "footnote" in item["classes"])
    raise KeyError(book_id)


def white_nights():
    path = SOURCE / "pg36034-images.html"
    items = load_items(path)
    wanted = ["FIRST NIGHT", "SECOND NIGHT", "NASTENKA'S HISTORY", "THIRD NIGHT", "FOURTH NIGHT", "MORNING"]
    display = ["First Night", "Second Night", "Nastenka’s History", "Third Night", "Fourth Night", "Morning"]
    positions = {}
    for index, item in enumerate(items):
        if item["type"] != "block":
            continue
        classes = item["classes"]
        if item["block"]["text"] == "NOTES FROM UNDERGROUND[1]" or item["block"]["text"].startswith("NOTES FROM UNDERGROUND"):
            positions["END"] = index
        if "center" in classes and ("p4" in classes or "p2" in classes):
            for key in wanted:
                if item["block"]["text"].upper() == key:
                    positions[key] = index
    positions.setdefault("END", len(items))
    if not all(key in positions for key in wanted):
        raise ValueError(f"White Nights section markers missing: {sorted(set(wanted)-set(positions))}")
    ordered = sorted((positions[key], key) for key in wanted)
    ordered.append((positions["END"], "END"))
    titles, parts = [], []
    for (start, key), (end, _) in zip(ordered, ordered[1:]):
        blocks = [item["block"] for item in items[start + 1:end] if item["type"] == "block"]
        if not blocks:
            raise ValueError(f"White Nights empty section {key}")
        titles.append(dict(zip(wanted, display))[key])
        parts.append([row for row in rows_for(blocks) if row])
    return titles, parts


DESCRIPTIONS = {
    "crime-punishment": "The complete six-part novel and epilogue in Constance Garnett’s public-domain English translation.",
    "brothers-karamazov": "The complete twelve-book novel and epilogue in Constance Garnett’s public-domain English translation.",
    "demons": "The complete novel—Garnett’s translation is titled The Possessed, also known as The Devils.",
    "idiot": "The complete four-part novel in Eva Martin’s public-domain English translation.",
    "poor-folk": "The complete epistolary novel in C. J. Hogarth’s public-domain English translation.",
    "white-nights": "The complete sentimental story in Constance Garnett’s public-domain English translation, extracted as a standalone work from White Nights and Other Stories without including the other stories.",
    "gambler": "The complete seventeen-chapter novel in C. J. Hogarth’s public-domain English translation.",
    "duel-chekhov": "The complete twenty-one-chapter novella in Constance Garnett’s public-domain English translation, extracted from The Duel and Other Stories without including subsequent stories.",
    "anna-karenina": "The complete eight-part novel in Constance Garnett’s public-domain English translation.",
    "war-peace": "The complete fifteen books and two epilogues in Louise and Aylmer Maude’s public-domain English translation.",
    "dead-souls": "The complete first part and surviving second part in D. J. Hogarth’s public-domain English translation, with the edition’s introduction, author’s preface and notes.",
    "fathers-sons": "The complete twenty-eight-chapter novel in C. J. Hogarth’s public-domain English translation.",
    "queen-spades": "The complete story in H. Twitchell’s public-domain English translation.",
    "around-world": "The complete thirty-seven-chapter novel in George Makepeace Towle’s public-domain English translation.",
    "great-expectations": "The complete sixty-one-chapter novel from the 1867 edition.",
    "christmas-carol": "The complete five-stave novella with its preface.",
    "sherlock-holmes": "All twelve stories of the complete first collection.",
    "time-machine": "The complete novella with its framing chapters and epilogue.",
    "war-worlds": "The complete two-book novel.",
    "paradise-regained": "Milton’s complete four-book epic poem.",
    "bhagavad-gita": "Sir Edwin Arnold’s complete verse translation, with his preface and notes.",
    "bushido": "Inazo Nitobe’s complete study with both prefaces.",
    "call-cthulhu": "The complete story from its first publication text.",
    "dunwich-horror": "The complete story from its first publication text.",
    "shadow-over-innsmouth": "The complete novella from its first publication text.",
    "mountains-madness": "The complete novella from its first publication text.",
    "colour-out-of-space": "The complete story from its first publication text.",
    "fall-usher": "The complete story with Poe’s epigraph and footnotes.",
    "dracula": "The complete epistolary novel; publisher catalogue pages after the story are omitted.",
    "frankenstein": "The complete 1818 text in its four letters and twenty-four chapters.",
}

EXPECT = {
    "crime-punishment": (42, "Translator’s Preface", "A few words about Dostoevsky", "But that is the beginning of a new story"),
    "brothers-karamazov": (96, "Part I · Book I · Chapter I", "Alexey Fyodorovitch Karamazov", "[9] Gogol is meant."),
    "demons": (23, "Part I · Chapter I", "SOME DETAILS OF THE BIOGRAPHY", "THE END"),
    "idiot": (50, "Part I · I", "Towards the end of November", "So spoke the good lady"),
    "poor-folk": (52, "April 8th", "MY DEAREST BARBARA ALEXIEVNA", "Ah, dearest, my pet"),
    "white-nights": (6, "First Night", "It was a wonderful night", "My God, a whole moment of happiness"),
    "gambler": (17, "I", "At length I returned from two weeks", "No; tomorrow all shall be ended!"),
    "duel-chekhov": (21, "I", "It was eight o’clock in the morning", "It began to spot with rain."),
    "anna-karenina": (239, "Part One · Chapter 1", "Happy families are all alike", "I shall go on in the same way"),
    "war-peace": (365, "Book One: 1805 · Chapter I", "Well, Prince, so Genoa", "it was necessary to renounce the consciousness"),
    "dead-souls": (17, "Introduction", "Dead Souls, first published in 1842", "52 (return)"),
    "fathers-sons": (28, "I", '"Well, Peter? Cannot you see them yet?"', "[2] i.e. the emancipation"),
    "queen-spades": (1, "The Queen of Spades", "AT the house of Naroumov", "Herman became a lunatic"),
    "call-cthulhu": (1, "The Call of Cthulhu", '"Of such great powers or beings', "[1] Found among the papers"),
    "dunwich-horror": (1, "The Dunwich Horror", '"Gorgons, and Hydras', '"But as to this thing'),
    "shadow-over-innsmouth": (1, "The Shadow Over Innsmouth", "During the winter of 1927-28", "I shall plan my cousin"),
    "mountains-madness": (1, "At the Mountains of Madness", "I am forced into speech", "THE END"),
    "colour-out-of-space": (1, "The Colour Out of Space", "West of Arkham the hills rise wild", "THE END"),
    "fall-usher": (1, "The Fall of the House of Usher", "Son cœur est un luth suspendu", "* Watson, Dr. Percival"),
    "time-machine": (17, "I. Introduction", "The Time Traveller", "One cannot choose but wonder"),
    "war-worlds": (27, "Book One The Coming Of The Martians · I.", "No one would have believed", "I have counted her, and that she has counted me"),
    "dracula": (27, "Chapter I Jonathan Harker’s Journal", "(Kept in shorthand.)", "THE END"),
    "frankenstein": (28, "Letter 1", "To Mrs. Saville, England.", "He was soon borne away by the waves"),
    "sherlock-holmes": (12, "I. A Scandal in Bohemia", "I.", "And thus was solved the mystery"),
    "christmas-carol": (6, "Preface", "I HAVE endeavoured", "He had no further intercourse with Spirits"),
    "around-world": (37, "Chapter I.", "Mr. Phileas Fogg lived", "Truly, would you not for less than that make the tour around the world?"),
    "great-expectations": (59, "Chapter I", "My father’s family name being Pirrip", "I took her hand in mine"),
    "bhagavad-gita": (19, "Preface", "This famous and marvellous Sanskrit poem", "[FN#37] I omit the concluding shlokas"),
    "paradise-regained": (4, "The First Book", "I, who erewhile the happy Garden sung", "Discovered in his fraud"),
    "bushido": (19, "Preface", "About ten years ago", "Bushido as an independent code of ethics may vanish"),
}


for candidate in __import__("library_sources")._acquisition_candidates():
    if candidate.get("status") == "accepted":
        DESCRIPTIONS.setdefault(candidate["id"], candidate["description"])
        if candidate.get("expect"):
            EXPECT.setdefault(candidate["id"], tuple(candidate["expect"]))


def copy_cover(source_name, book_id):
    target = ROOT / ".cache/content" / "assets" / "covers" / (book_id + ".jpg")
    target.parent.mkdir(parents=True, exist_ok=True)
    source = SOURCE / source_name
    if not source.exists():
        source = ROOT / "source" / "acquisition" / source_name
    if not target.exists():
        shutil.copyfile(source, target)
    return "assets/covers/" + target.name


def tao_parts():
    items = load_items(ROOT / "source" / "acquisition" / "pg216-images.html")
    titles, parts, blocks, active, expected = [], [], [], False, 1
    for item in items:
        if item["type"] == "heading":
            if item["text"].startswith("PART 1"):
                active = True
            continue
        if not active:
            continue
        block = item["block"]
        m = re.match(rf"^(?:Ch\.\s*)?{expected}\.\s*(.*)$", block["text"])
        # Legge also numbers paragraphs. The first five chapters each start
        # with "N. 1.", then chapter 6 opens with a standalone number and verse.
        if m and (expected >= 6 or m.group(1).startswith("1. ")):
            if blocks:
                parts.append(rows_for(blocks))
            titles.append(f"Chapter {expected}")
            blocks = []
            block = {**block, "text": m.group(1)}
            expected += 1
        if item["node"].tag == "pre":
            # The verse lines are separated by literal newlines in this edition.
            lines = [normalized(line) for line in item["node"].text().splitlines() if line.strip()]
            offset = 0
            for line in lines[:-1]:
                offset += len(line) + 1
                block["breaks"].append([offset, 2, 1])
        if block["text"].strip():
            blocks.append(block)
    if blocks:
        parts.append(rows_for(blocks))
    return titles, parts


def build_one(book_id):
    row = CATALOG[book_id]
    _, pg, title, author, pages, written, group_key, rank, translator = row
    request = REQUEST[book_id]
    path = SOURCE / f"pg{pg}-images.html"
    if not path.exists():
        path = ROOT / "source" / "acquisition" / f"pg{pg}-images.html"
    if book_id == "white-nights":
        titles, parts = white_nights()
    elif book_id == "tao-te-ching":
        titles, parts = tao_parts()
    else:
        try:
            config = rules_for(book_id)
        except KeyError:
            raise SystemExit(f"no converter for {book_id}")
        titles, parts = run_items(load_items(path), **config)
    expected_parts, expected_first_title, expected_first_text, expected_last_text = EXPECT[book_id]
    if len(parts) != expected_parts:
        raise ValueError(f"{book_id}: expected {expected_parts} parts, got {len(parts)}")
    if not titles[0].startswith(expected_first_title) or not titles[-1]:
        raise ValueError(f"{book_id}: title invariant failed: {titles[0]!r}")
    first_text = parts[0][0][2]
    last_text = parts[-1][-1][2]
    plain_all = "\n".join(row[2] for part in parts for row in part)
    if expected_first_text.lower() not in plain_all.lower():
        raise ValueError(f"{book_id}: missing opening phrase {expected_first_text!r}")
    if expected_last_text.lower() not in last_text.lower():
        invalid = [t for t in titles if "FULL PROJECT GUTENBERG" in t]
        raise ValueError(f"{book_id}: ending invariant failed: {last_text[:120]!r} titles={invalid}")
    if re.search(r"Project Gutenberg.*License|Start: Full License", plain_all, re.I):
        raise ValueError(f"{book_id}: PG license leaked into text")
    license_note = f"Public domain in the USA · Project Gutenberg #{pg}"
    description = DESCRIPTIONS[book_id]
    abbreviation = translator.split()[-1].upper() if translator else "EN"
    edition_name = (translator + " · Project Gutenberg") if translator else "Project Gutenberg"
    source_url = f"https://www.gutenberg.org/ebooks/{pg}"
    cover = copy_cover(f"pg{pg}.cover.medium.jpg", book_id)
    edition = {
        "id": book_id, "abbrev": abbreviation, "name": edition_name, "language": "en",
        "license": license_note,
        "copyright": license_note + ". Project Gutenberg’s public-domain edition text and cover are used with its licence notice omitted from the reading text.",
        "author": author, "translator": translator, "published": written,
        "description": description, "source": f"Project Gutenberg #{pg}", "sourceUrl": source_url,
        "cover": cover, "pages": pages, "rank": rank,
        "group": GROUPS[group_key]["match"][0],
        "chapterTitles": {book_id: titles}, "editionNote": description,
        "books": [[book_id, title, title, len(parts), 1, f"{title} · Project Gutenberg #{pg}"]],
        "chapters": parts,
    }
    write_edition(edition)
    result = {"id": book_id, "parts": len(parts), "words": count_words(parts), "source": source_url}
    print(f"{book_id:24} {len(parts):4} parts {result['words']:9,} words")
    return result


def build():
    report = {}
    for row in GUTENBERG_CLASSICS:
        report[row[0]] = build_one(row[0])
    dump(OUT / "gutenberg-index.json", report)
    print(f"Imported {len(report)} Project Gutenberg editions")


if __name__ == "__main__":
    build()
