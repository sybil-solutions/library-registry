#!/usr/bin/env python3
"""Import the independently verified public-domain/open-license additions."""
from __future__ import annotations

import json
import posixpath
import re
import shutil
from pathlib import Path
from zipfile import ZipFile

from import_gutenberg import normalized
from import_standard import count_words, write_edition, dump
from library_sources import REQUESTS, GROUPS
from html_reader import read_html, blocks as html_blocks, rows, paragraph, katholikon_part, epub_read_nav, epub_part

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source" / "additional"
REQUEST = {entry[0]: entry for entry in REQUESTS}

COVER_SOURCES = {
  "metamorphosis": "https://commons.wikimedia.org/wiki/File:Franz_Kafka_Die_Verwandlung_1916_Orig.-Pappband.jpg",
  "on-beauty": "https://archive.org/details/theenneads01plot",
  "life-moses": "https://commons.wikimedia.org/wiki/File:Philippe_de_Champaigne_-_Moses_Presenting_the_Tablets_of_the_Law_-_c._1648.jpg",
}
COVER_CREDITS = {
  "metamorphosis": "Cover photograph: H.-P. Haack, CC BY 3.0, via Wikimedia Commons.",
  "on-beauty": "1917 volume cover and scan via Internet Archive.",
  "life-moses": "Philippe de Champaigne, Moses Presenting the Tablets of the Law, c.1648; public-domain painting via Wikimedia Commons.",
}


def copy_cover(source_name, book_id):
    target = ROOT / ".cache/content" / "assets" / "covers" / (book_id + "." + source_name.rsplit(".", 1)[-1])
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        shutil.copyfile(SOURCE / source_name, target)
    return "assets/covers/" + target.name


def image_part(book_id, source_name, alt):
    target_dir = ROOT / ".cache/content" / "assets" / "books" / book_id
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / source_name
    if not target.exists():
        shutil.copyfile(SOURCE / source_name, target)
    return [1, 1, alt, [[0, 10, 0, f"assets/books/{book_id}/{source_name}"]], []]


def before_license(root):
    kept = []

    def visit(node):
        if node.attrs.get("id") == "pg-footer-heading":
            return True
        if node.tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            return False
        if node.tag in {"script", "style", "svg", "head"}:
            return False
        if node.tag in {"p", "li", "tr", "pre"} or (node.tag == "div" and "poem" in node.classes):
            nested = [child for child in node.children if not isinstance(child, str) and child.tag in {"p", "ol", "ul", "li", "pre"}]
            if nested and node.tag != "pre":
                for child in nested:
                    if visit(child): return True
            else:
                block = paragraph(node)
                if block["text"] and "pagenum" not in node.classes and not re.fullmatch(r"\[\d+\]", block["text"]):
                    kept.append(block)
            return False
        for child in node.children:
            if not isinstance(child, str) and visit(child):
                return True
        return False

    visit(root)
    return rows(kept)


def by_numbered_headings(root, numbers, final_heading=None):
    flat = list(root.find_all())

    def numbered_at(index):
        if flat[index].tag not in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            return 0
        match = re.match(r"^0*([1-9]\d*)[.](?:\s|$)", normalized(flat[index].text()))
        return int(match.group(1)) if match else 0

    chapters = []
    for number in range(1, numbers + 1):
        try:
            heading = next(i for i, node in enumerate(flat) if numbered_at(i) == number)
        except StopIteration:
            raise ValueError(f"missing section {number}")
        end = len(flat)
        if number < numbers:
            end = next(i for i in range(heading + 1, len(flat)) if numbered_at(i) == number + 1)
        elif final_heading:
            end = next((i for i in range(heading + 1, len(flat)) if normalized(flat[i].text()).lower() == final_heading.lower()), len(flat))
        current = []
        for node in flat[heading + 1:end]:
            if node.tag in {"p", "li", "tr", "pre"} or (node.tag == "div" and "poem" in node.classes):
                block = paragraph(node)
                if block["text"] and "pagenum" not in node.classes:
                    current.append(block)
        chapters.append(rows(current))
    return chapters


def by_roman(root, labels, first_label, next_label=None):
    flat = list(root.find_all())
    labels_lower = [label.lower().rstrip(".#") for label in labels]

    def label_at(index):
        return normalized(flat[index].text()).lower().rstrip(".#")

    try:
        start = next(i for i, node in enumerate(flat) if node.tag in {"h1", "h2", "h3", "h4", "h5", "h6"} and normalized(node.text()).lower().rstrip(".#") == first_label.lower().rstrip(".#"))
    except StopIteration:
        raise ValueError(f"missing work heading {first_label}")
    chapters = []
    for part, wanted in enumerate(labels_lower):
        try:
            heading = next(i for i in range(start, len(flat)) if flat[i].tag in {"h1", "h2", "h3", "h4", "h5", "h6"} and label_at(i) == wanted)
        except StopIteration:
            raise ValueError(f"missing Roman-numbered section {wanted}")
        end = len(flat)
        for i in range(heading + 1, len(flat)):
            candidate = label_at(i)
            if candidate == next_label or (part + 1 < len(labels_lower) and candidate == labels_lower[part + 1]):
                end = i
                break
        current = []
        for node in flat[heading + 1:end]:
            if node.tag in {"p", "li", "tr", "pre"} or (node.tag == "div" and "poem" in node.classes):
                block = paragraph(node)
                if block["text"] and "pagenum" not in node.classes:
                    current.append(block)
        chapters.append((wanted.upper(), rows(current)))
        start = end - 1 if end < len(flat) else len(flat)
    return chapters


def dream():
    labels = ["i", "ii", "iii", "iv", "v"]
    return by_roman(read_html(SOURCE / "dream.html"), labels, "the dream of a ridiculous man", "the full project gutenberg™ license")


def kafka():
    return by_roman(read_html(SOURCE / "metamorphosis.html"), ["i.#", "ii.#", "iii.#"], "i.#")


def perpetua():
    root = read_html(SOURCE / "perpetua.html")
    names = ["P12107_3374949", "P12114_3377820", "P12125_3383362", "P12138_3390794", "P12149_3394897", "P12158_3399311", "P12167_3403353"]
    chapters, active, current = [], False, []
    for name in names:
        start = next(node for node in root.find_all("a") if node.attrs.get("name") == name)
        current = []
        collecting = False
        for node in root.find_all():
            if node is start:
                collecting = True
                continue
            if not collecting:
                continue
            if any(other is node for other in [next((n for n in root.find_all("a") if n.attrs.get("name") == later), None) for later in names] if other and other.attrs.get("name") != name):
                break
            if node.tag in {"p", "li", "tr", "pre"}:
                block = paragraph(node)
                if block["text"]:
                    current.append(block)
        chapters.append(rows(current))
    if len(chapters) != 7:
        raise ValueError("martyrdom chapter count")
    return chapters


def perl_sections():
    root = read_html(SOURCE / "pearl-original.html")
    return before_license(root)


def dionysius(prefix, count):
    titles, chapters = [], []
    for n in range(count + 1):
        title, content = katholikon_part(SOURCE / f"dionysius-chapter-{prefix}{n}.html")
        if not content:
            raise ValueError(f"empty {prefix}{n}")
        titles.append(title)
        chapters.append(rows(content))
    if len(titles) != count + 1:
        raise ValueError("Dionysius part count")
    return titles, chapters


def incarnation():
    return by_numbered_headings(read_html(SOURCE / "incarnation.html"), 57)


def moses():
    titles, chapters = [], []
    for part, sections in ((1, 9), (2, 28)):
        for n in range(1, sections + 1):
            path = SOURCE / f"moses-{part}-{n:02}.html"
            content = read_html(path)
            paragraphs = [paragraph(node) for node in content.find_all("p") if "unit-copy" in node.classes]
            if not paragraphs:
                raise ValueError(f"empty Moses section {part}.{n}")
            chapters.append(rows(paragraphs))
            title_text = read_html(path).find_all("title")[0].text()
            match = re.search(r"(\d+\.\d+)(?:–\d+)?", title_text)
            first = match.group(1) if match else f"{part}.{n}"
            last = re.search(r"–(\d+)$", title_text)
            if n == 1 and part == 1:
                titles.append(f"Part I · §§{first}.1–{first}.10")
            else:
                titles.append(f"Part {['I', 'II'][part - 1]} · §§{first}" + (f"–{last.group(1)}" if last else ""))
    return titles, chapters


def pearl():
    root = read_html(SOURCE / "pearl-original.html")
    # The three source sections are Preamble, Hymn, and Mead's commentary/notes.
    labels = ["preamble", "the hymn", "comments"]
    boundaries = []
    for label in labels:
        match = next((node for node in root.find_all() if node.tag in {"h1", "h2", "h3", "h4", "p", "b"} and normalized(node.text()).lower().rstrip(".") == label), None)
        if match is not None:
            boundaries.append(match)
    if len(boundaries) != len(labels):
        raise ValueError("pearl section labels")
    content = []
    for at in range(len(boundaries)):
        start, end = boundaries[at], boundaries[at + 1] if at + 1 < len(boundaries) else None
        current, active = [], False
        for node in root.find_all():
            if node is start:
                active = True
                continue
            if end is not None and node is end:
                break
            if active and node.tag in {"p", "li", "tr", "pre"}:
                block = paragraph(node)
                if block["text"]:
                    current.append(block)
        content.append(rows(current))
    return content


def epub_series(name, wanted):
    with ZipFile(SOURCE / name) as z:
        navs = [n for n in z.namelist() if n.endswith((".ncx", "nav.xhtml", "toc.xhtml"))]
        if not navs:
            raise ValueError(f"no navigation in {name}")
        ordered = epub_read_nav(z, navs[0])
        result = []
        for expected in wanted:
            path, title = next(item for item in ordered if item[1] == expected)
            href = path.split("#", 1)[0]
            if href not in z.namelist():
                href = posixpath.normpath(posixpath.join(posixpath.dirname(navs[0]), href))
            result.append((title, rows(epub_part(z, href))))
        return result


def plotinus():
    chapters = []
    with ZipFile(SOURCE / "plotinus.epub") as z:
        for n in range(101, 117):
            name = f"EPUB/page_{n}.html"
            raw_rows = epub_part(z, name)
            for block in raw_rows:
                main = block["text"]
                if n == 101:
                    if "SIXTH TRACTATE" not in main:
                        continue
                    main = main[main.index("SIXTH TRACTATE"):]
                if n == 116 and re.search(r"E?F?IGHTH TRACTATE", main):
                    main = main[:re.search(r"E?F?IGHTH TRACTATE", main).start()]
                if main and "Page " not in main[:5]:
                    trimmed = dict(block)
                    trimmed["text"] = main
                    chapters.append(trimmed)
            if n == 116:
                break
    if not chapters or not chapters[0]["text"].startswith("SIXTH TRACTATE"):
        raise ValueError("On Beauty start not isolated")
    plain = " ".join(block["text"] for block in chapters)
    if "materia] forms" not in plain and "material forms" not in plain:
        raise ValueError("On Beauty content check")
    return [rows(chapters)]


def enoch():
    source = json.loads((ROOT.parent / "omarchy-bible" / "data" / "apocrypha.json").read_text(encoding="utf-8"))
    start = 0
    for book in source["books"]:
        if book[0] == "1en":
            break
        start += book[3]
    chapters = source["chapters"][start:start + 108]
    if len(chapters) != 108 or not chapters[0]:
        raise ValueError("1 Enoch source count")
    if "Enoch" not in json.dumps(source):
        raise ValueError("1 Enoch metadata not found")
    return chapters


def sandman():
    root = read_html(SOURCE / "sandman.html")
    flat = list(root.find_all())
    start = next(i for i, node in enumerate(flat) if node.attrs.get("id") == "div1_sand_man")
    end = next(i for i, node in enumerate(flat) if i > start and node.attrs.get("id") == "div1_entail")
    current = []
    for node in flat[start + 1:end]:
        if node.tag in {"p", "li", "tr", "pre"} or (node.tag == "div" and "poem" in node.classes):
            block = paragraph(node)
            if block["text"] and "pagenum" not in node.classes:
                current.append(block)
    return [rows(current)]


def willows():
    return by_roman(read_html(SOURCE / "willows.html"), ["i", "ii", "iii", "iv", "v"], "the willows", "the full project gutenberg™ license")


def black_monk():
    root = read_html(SOURCE / "black-monk.html")
    return by_roman(root, ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix"], "the black monk", "volodya")


def marriage():
    titles, chapters = [], []
    text = read_html(SOURCE / "marriage.html")
    labels = ["THE ARGUMENT", "THE VOICE OF THE DEVIL", "A MEMORABLE FANCY", "PROVERBS OF HELL", "A MEMORABLE FANCY", "A MEMORABLE FANCY", "A MEMORABLE FANCY", "A MEMORABLE FANCY", "A SONG OF LIBERTY", "CHORUS"]
    # Repeated Memorable Fancy headings intentionally stay separate in Blake.
    positions = []
    for h in text.find_all("h2"):
        if normalized(h.text()) in labels:
            positions.append(h)
    def segment(at):
        start, end = positions[at], positions[at + 1] if at + 1 < len(positions) else None
        current, active = [], False
        for node in text.find_all():
            if node is start:
                active = True
                continue
            if end is not None and node is end:
                break
            if active and (node.tag in {"p", "li", "tr", "pre"} or (node.tag == "div" and "poem" in node.classes)):
                block = paragraph(node)
                if block["text"] and "pagenum" not in node.classes:
                    current.append(block)
        return rows(current)
    chapters = [segment(at) for at in range(len(positions))]
    if len(chapters) != 10:
        raise ValueError(f"marriage heading count {len(chapters)}")
    for number, plate in enumerate(range(10, 63, 2), 1):
        chapters.append([image_part("marriage-heaven-hell", f"marriage-plate-{plate:02}.jpg", f"Blake’s original Marriage of Heaven and Hell · facsimile plate {number} of 27")])
    # The complete reading text and all 27 plates are one illustrated edition.
    return chapters


def job():
    names = ["job-title.png"] + [f"job-{n:02}.png" for n in range(1, 22)]
    titles, chapters = [], []
    index = read_html(SOURCE / "job.html")
    front_matter = before_license(index)
    titles.append("Source and front matter")
    chapters.append(front_matter)
    titles.append("Engraved title page")
    chapters.append([image_part("book-of-job-blake", names[0], "Blake’s engraved title page for the Book of Job")])
    for n in range(1, 22):
        titles.append(f"Job · engraving {n} of 21")
        chapters.append([image_part("book-of-job-blake", names[n], f"William Blake’s engraved illustration {n} of 21 for the Book of Job")])
    return titles, chapters


INFO = {
  "dream-ridiculous-man": (dream, "Constance Garnett", "dream-cover.jpg", "https://www.gutenberg.org/ebooks/40745", "Public domain in the USA · Project Gutenberg #40745", "The complete five-section story from An Honest Thief and Other Stories, in Constance Garnett’s translation."),
  "dark-night-soul": (lambda: [title and content for title, content in []], "", "dark-night-cover.jpg", "https://bibliothecacatholica.com/work/dark-night-of-the-soul/", "Public domain in the USA", ""),
  "metamorphosis": (kafka, "Ian Johnston", "metamorphosis.jpg", "https://www.kafka.org/translations/english/the-metamorphosis-transl-ian-johnston/", "Public-domain declaration by the translator, released October 2003", "The complete three-chapter Ian Johnston translation, with its public-domain declaration."),
  "mystical-theology": (lambda: dionysius("mt", 5), "John Parker", "dionysius-cover.jpg", "https://katholikon.org/dionysius-the-areopagite/mystical-theology", "Public domain in the USA", "The complete five chapters and Parker’s preface, from the 1897 translation."),
  "divine-names": (lambda: dionysius("dn", 14), "John Parker", "dionysius-cover.jpg", "https://katholikon.org/dionysius-the-areopagite/divine-names", "Public domain in the USA", "The complete 13 chapters, preface, and Ignatius note from the 1897 translation."),
  "on-incarnation": (incarnation, "Archibald Robertson", "incarnation-cover.jpg", "https://www.newadvent.org/fathers/2802.htm", "Public domain in the USA", "The complete 57-section treatise in Robertson’s revised 1891 translation."),
  "cloud-unknowing": (lambda: [part for part in []], "", "cloud-cover.jpg", "https://soulspiritself.com/texts/cloud-of-unknowing/", "Public domain in the USA", ""),
  "interior-castle": (lambda: [part for part in []], "", "interior-cover.jpg", "https://bibliothecacatholica.com/work/interior-castle/", "Public domain in the USA", ""),
  "on-beauty": (plotinus, "Stephen MacKenna", "on-beauty.jpg", "https://archive.org/details/theenneads01plot", "Public domain in the USA", "The complete Ennead I.6, On Beauty, §§1–7, from the 1917 first volume, isolated at the boundaries of the source’s print pages."),
  "epic-gilgamesh": (lambda: epub_series("gilgamesh.epub", ["Preface", "The First Tablet: Of The Tyranny Of Gilgamish, And The Creation Of Enkidu", "The Second Tablet: Of The Meeting Of Gilgamish And Enkidu", "The Third Tablet: The Expedition To The Forest Of Cedars Against Humbaba", "The Fourth Tablet: The Arrival At The Gate Of The Forest", "The Fifth Tablet: Of The Fight With Humbaba", "The Sixth Tablet: Of The Goddess Ishtar, Who Fell In Love With The Hero After His Exploit Against Humbaba", "The Seventh Tablet: The Death Of Enkidu", "The Eighth Tablet: Of The Mourning Of Gilgamish, And What Came Of It", "The Ninth Tablet: Gilgamish In Terror Of Death Seeks Eternal Life", "The Tenth Tablet: How Gilgamish Reached Uta-Napishtim", "The Eleventh Tablet: The Flood", "The Twelfth Tablet: Gilgamish, In Despair, Enquires Of The Dead"]), "R. Campbell Thompson", "gilgamesh-cover.jpg", "https://www.globalgreyebooks.com/epic-of-gilgamesh-ebook.html", "Public domain in the USA", "Thompson’s twelve-tablet edition, including lacunae and restorations. Not a universally complete reconstruction; later discoveries and the independent Sumerian poems are outside this edition."),
  "1-enoch": (enoch, "R. H. Charles", "enoch-cover.jpg", "https://www.gutenberg.org/ebooks/77935", "Public domain in the USA", "All 108 chapters of 1 Enoch from Charles’s second-edition translation."),
  "hymn-pearl": (pearl, "G. R. S. Mead", "pearl-cover.jpg", "http://www.gnosis.org/library/grs-mead/grsm_robeofglory.htm", "Public domain in the USA", "The complete hymn with Mead’s preamble, commentary and notes, from Echoes from the Gnosis, 1908."),
  "martyrdom-perpetua": (perpetua, "R. E. Wallis", "perpetua-cover.jpg", "https://www.tertullian.org/anf/anf03/anf03-54.htm", "Public domain in the USA", "The complete preface and six chapters of the Passion of Perpetua and Felicity from Ante-Nicene Fathers III, 1885."),
  "desert-fathers": (lambda: [part for part in []], "", "desert-cover.jpg", "https://katholikon.org/paradise-of-the-holy-fathers", "Public domain in the USA", ""),
  "life-moses": (moses, "Voices of the Fathers", "life-moses.jpg", "https://voicesofthefathers.org/library/life-of-moses", "CC BY-NC 4.0 · noncommercial reuse only", "Gregory of Nyssa’s complete treatise in 37 reading sections: I.1–77 and II.1–321. This modern English edition is openly licensed for noncommercial use; it is not public domain."),
  "dark-night-soul": (lambda: [part for part in []], "", "dark-night-cover.jpg", "https://bibliothecacatholica.com/work/dark-night-of-the-soul/", "Public domain in the USA", ""),
  "willows": (willows, "Algernon Blackwood", "willows-cover.jpg", "https://www.gutenberg.org/ebooks/11438", "Public domain in the USA", "The complete five-section story from Algernon Blackwood, 1907, sourced from Project Gutenberg #11438."),
  "sandman": (sandman, "J. T. Bealby", "sandman-cover.jpg", "https://www.gutenberg.org/ebooks/31377", "Public domain in the USA", "The complete story and footnotes from Weird Tales, vol. I, 1885."),
  "black-monk": (black_monk, "Constance Garnett", "black-monk-cover.jpg", "https://www.gutenberg.org/ebooks/13415", "Public domain in the USA", "The complete nine-chapter story from The Lady with the Dog and Other Stories, 1917."),
  "marriage-heaven-hell": (marriage, "William Blake", "marriage-plate-10.jpg", "https://www.gutenberg.org/ebooks/45315", "Public domain in the USA", "Blake’s complete text plus all 27 plates from the 1826–27 Fitzwilliam copy, as reproduced by Dent/Dutton in 1927."),
  "book-of-job-blake": (job, "William Blake", "job-title.png", "https://www.gutenberg.org/ebooks/30526", "Public domain in the USA", "Blake’s engraved title page and all 21 numbered illustrations, plus the source’s front matter. The plain text is not represented as a continuous transcription of the biblical Book of Job."),
}

# Two functions whose navigation labels are longer than this import's metadata
# wants to repeat inline are set here.
def night():
    return epub_series("dark-night.epub", ["I. Of the Night of Sense", "II. Of the Night of the Spirit", "After the last chapter"])
INFO["dark-night-soul"] = (night, "David Lewis", "dark-night-cover.jpg", "https://bibliothecacatholica.com/work/dark-night-of-the-soul/", "Public domain in the USA", "The complete 1908 edited English text of both nights, including the source’s closing note.")


def interior():
    return epub_series("interior-clean.epub", ["The Interior Castle; or, The Mansions", "I. The First Mansions", "II. The Second Mansions", "III. The Third Mansions", "IV. The Fourth Mansions", "V. The Fifth Mansions", "VI. The Sixth Mansions", "VII. The Seventh Mansions", "After the last chapter"])
INFO["interior-castle"] = (interior, "Benedictines of Stanbrook; revised by Benedict Zimmerman", "interior-cover.jpg", "https://bibliothecacatholica.com/work/interior-castle/", "Public domain in the USA", "All seven mansions plus the 1921 edition’s prefatory material and closing note.")


def cloud():
    root = read_html(SOURCE / "cloud-clean.html")
    article = next(node for node in root.find_all("article") if "prose" in node.classes and "text-body" in node.classes)
    wanted = ["the-prayer-on-the-prologue", "the-prologue"] + [f"chapter-{n}" for n in range(1, 76)]
    boundaries = [next(node for node in article.find_all("h2") if node.attrs.get("id") == target) for target in wanted]
    parts = []
    for at, start in enumerate(boundaries):
        end = boundaries[at + 1] if at + 1 < len(boundaries) else None
        current, active = [], False
        for node in article.find_all():
            if node is start:
                active = True
                continue
            if end is not None and node is end:
                break
            if active and node.tag in {"p", "li", "tr", "pre"}:
                block = paragraph(node)
                if block["text"]:
                    current.append(block)
        if not current:
            raise ValueError(f"cloud section {wanted[at]} is empty")
        parts.append(rows(current))
    return [title.replace("-", " ").title() for title in wanted], parts
INFO["cloud-unknowing"] = (cloud, "Evelyn Underhill, 1922", "cloud-cover.jpg", "https://soulspiritself.com/texts/cloud-of-unknowing/", "Public domain in the USA", "All 75 chapters plus the Prayer on the Prologue and Prologue, transcribed from the CCEL text without substituting IA OCR.")


def desert():
    titles = ["Preface"] + [f"Book I · section {n}" for n in range(1, 15)] + [f"Book II · section {n}" for n in range(1, 5)]
    names = ["d1"] + [f"s{i}" for i in range(1, 15)] + [f"t{i}" for i in range(1, 5)]
    chapters, out_titles = [], []
    for title, name in zip(titles, names):
        heading, content = katholikon_part(SOURCE / f"desert-chapter-{name}.html")
        if not content:
            raise ValueError(f"empty Desert Fathers {name}")
        out_titles.append(heading if name == "d1" else title)
        chapters.append(rows(content))
    return out_titles, chapters
INFO["desert-fathers"] = (desert, "E. A. Wallis Budge", "desert-cover.jpg", "https://katholikon.org/paradise-of-the-holy-fathers", "Public domain in the USA", "The complete counsels and questions/answers of the 1907 Syriac recension, Book I §§1–14 and Book II §§1–4. Not a universally complete Apophthegmata Patrum or Benedicta Ward’s different selection.")


def make(book_id, parts, titles=None):
    request = REQUEST[book_id]
    loader, translator, cover_name, source_url, licence, note = INFO[book_id]
    if callable(parts):
        parts = parts()
    if isinstance(parts, tuple) and len(parts) == 2 and isinstance(parts[0], list) and isinstance(parts[1], list):
        parts = list(zip(parts[0], parts[1]))
    if titles is None:
        if parts and isinstance(parts[0], tuple):
            titles, chapters = zip(*parts)
            titles = list(titles)
            chapters = list(chapters)
        else:
            chapters = parts
            titles = [f"Part {n}" for n in range(1, len(chapters) + 1)] if len(chapters) > 1 else [request[1]]
    else:
        chapters = parts
    if not chapters or not titles or len(titles) != len(chapters):
        raise ValueError(f"{book_id}: invalid reading-part output")
    if any(not chapter for chapter in chapters):
        raise ValueError(f"{book_id}: empty reading part")
    source_group = GROUPS[request[5]]["match"][0]
    cover = copy_cover(cover_name, book_id) if cover_name else ""
    edition = {
        "id": book_id, "abbrev": translator.split()[-1].upper() if translator else "EN",
        "name": translator + " · verified English edition", "language": "en", "license": licence,
        "copyright": licence + ". Source and edition provenance are retained in the collection notices; Project Gutenberg, Standard Ebooks and other host terms apply separately where named.",
        "author": request[2], "translator": translator, "published": request[4], "description": note,
        "source": source_url, "sourceUrl": source_url, "cover": cover, "coverSourceUrl": COVER_SOURCES.get(book_id, ""),
        "pages": request[3], "rank": request[6], "group": source_group,
        "chapterTitles": {book_id: titles}, "editionNote": note,
        "books": [[book_id, request[1], request[1], len(chapters), 1, source_url]], "chapters": chapters,
    }
    if COVER_CREDITS.get(book_id):
        edition["editionNote"] += " " + COVER_CREDITS[book_id]
        edition["copyright"] += " " + COVER_CREDITS[book_id]
    write_edition(edition)
    return {"id": book_id, "parts": len(chapters), "words": count_words(chapters), "source": source_url}


def build(selected=None):
    ids = selected or list(INFO)
    report = {}
    for book_id in ids:
        result = make(book_id, INFO[book_id][0])
        report[book_id] = result
        print(f"{book_id:28} {result['parts']:3} parts {result['words']:8,} words")
    dump(ROOT / ".cache/content" / "data" / "additional-index.json", report)
    print(f"Imported {len(report)} additional editions")


if __name__ == "__main__":
    import sys
    build(sys.argv[1:] or None)
