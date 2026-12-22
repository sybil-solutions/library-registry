#!/usr/bin/env python3
"""Import the newly selected complete short works into the Library."""
from pathlib import Path

from import_additional import INFO, make
from html_reader import read_html, paragraph, rows
from import_gutenberg import normalized

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source" / "additional"


def story_between(path, start_id, end_id=None):
    flat = list(read_html(path).find_all())
    try:
        if start_id is None:
            start = next(i for i, node in enumerate(flat) if node.tag == "h1" and normalized(node.text()).lower() == "an occurrence at owl creek bridge")
        elif start_id:
            try:
                start = next(i for i, node in enumerate(flat) if node.attrs.get("id") == start_id)
            except StopIteration:
                start = next(i for i, node in enumerate(flat) if node.tag == "h1" and normalized(node.text()).lower() == start_id.replace("_", " ").lower())
    except StopIteration:
        raise ValueError(f"missing start {start_id}")
    end = next((i for i, node in enumerate(flat) if end_id and i > start and node.attrs.get("id") == end_id), len(flat))
    current = []
    for node in flat[start + 1:end]:
        if node.tag in {"p", "li", "tr", "pre"} or (node.tag == "div" and "poem" in node.classes):
            block = paragraph(node)
            if block["text"] and "pagenum" not in node.classes:
                current.append(block)
    content = rows(current)
    if not content:
        raise ValueError(f"empty content for {start_id}")
    return [content]



def register(book_id, source_name, start_id, end_id, translator, cover_name, source_url, license_note, note):
    INFO[book_id] = (
        lambda: story_between(SOURCE / source_name, start_id, end_id),
        translator, cover_name, source_url, license_note, note,
    )


def direct(book_id, source_name, translator, cover_name, source_url, license_note, note):
    # A source with a single work can be isolated to its final reading part by
    # a footer boundary without pretending chapters exist in that text.
    INFO[book_id] = (
        lambda: full_text(SOURCE / source_name),
        translator, cover_name, source_url, license_note, note,
    )


def full_text(path):
    root = read_html(path)
    flat = list(root.find_all())
    start = next((i for i, node in enumerate(flat) if node.attrs.get("id") == "pg-footer-heading"), len(flat))
    current = []
    for node in flat[:start]:
        if node.tag in {"p", "li", "tr", "pre"} or (node.tag == "div" and "poem" in node.classes):
            block = paragraph(node)
            if block["text"] and "pagenum" not in node.classes:
                current.append(block)
    content = rows(current)
    if not content:
        raise ValueError(f"empty content for {path.name}")
    return [content]


# Dostoevsky's stories use the next title in the same collection as a boundary.
register("bobok", "dream.html", "BOBOK", "THE_DREAM_OF_A_RIDICULOUS_MAN", "Constance Garnett", "dream-cover.jpg", "https://www.gutenberg.org/ebooks/40745", "Public domain in the USA · Project Gutenberg #40745", "The complete short story, presented here independently of the other works in the collection.")
register("peasant-marey", "dream.html", "THE_PEASANT_MAREY", "THE_CROCODILE", "Constance Garnett", "dream-cover.jpg", "https://www.gutenberg.org/ebooks/40745", "Public domain in the USA · Project Gutenberg #40745", "The complete story, separated from the end of The Heavenly Christmas Tree.")
register("heavenly-christmas-tree", "dream.html", "THE_HEAVENLY_CHRISTMAS_TREE", "THE_PEASANT_MAREY", "Constance Garnett", "dream-cover.jpg", "https://www.gutenberg.org/ebooks/40745", "Public domain in the USA · Project Gutenberg #40745", "A complete Christmas tale from An Honest Thief and Other Stories, ending exactly before The Peasant Marey.")

# Kafka for whom Ian Johnston distributes the text with an explicit PD release.
direct("country-doctor", "country-doctor.html", "Ian Johnston", "", "https://www.kafka.org/translations/english/a-country-doctor-transl-ian-johnston/", "Public-domain declaration by the translator, released October 2003", "A complete short story in Ian Johnston’s public-domain English translation.")

# Project Gutenberg collections: only the intended story per new ID.
register("machine-stops", "machine-stops.html", "THE_MACHINE_STOPS", "THE_POINT_OF_IT", "E. M. Forster", "machine-stops-cover.jpg", "https://www.gutenberg.org/ebooks/72890", "Public domain in the USA", "The Machine Stops, complete, extracted from The Eternal Moment and Other Stories without including subsequent stories.")
register("owl-creek", "owl-creek.html", None, None, "Ambrose Bierce", "owl-creek-cover.jpg", "https://www.gutenberg.org/ebooks/375", "Public domain in the USA · Project Gutenberg #375", "An Occurrence at Owl Creek Bridge, complete, with its three parts preserved.")
register("yellow-wallpaper", "yellow-wallpaper.html", "THE_YELLOW_WALLPAPER", None, "Charlotte Perkins Gilman", "yellow-wallpaper-cover.jpg", "https://www.gutenberg.org/ebooks/1952", "Public domain in the USA · Project Gutenberg #1952", "The complete text of The Yellow Wallpaper in the public-domain English edition.")


def build():
    # Insert a complete direct HTML version for A Hunger Artist only once the
    # verified released file has been downloaded.
    target = SOURCE / "hunger-artist.html"
    if not target.exists():
        raise SystemExit("hunger-artist.html must be present before direct import")
    direct("hunger-artist", "hunger-artist.html", "Ian Johnston", "", "https://www.kafka.org/translations/english/a-hunger-artist-transl-by-ian-johnston/", "Public-domain declaration by the translator, released October 2003", "The complete A Hunger Artist, released by Ian Johnston for public-domain reuse.")
    for book_id in ["bobok", "peasant-marey", "heavenly-christmas-tree", "machine-stops", "owl-creek", "yellow-wallpaper", "country-doctor", "hunger-artist"]:
        result = make(book_id, INFO[book_id][0])
        print(f"{book_id:28} {result['parts']:3} parts {result['words']:8,} words")


if __name__ == "__main__":
    build()
