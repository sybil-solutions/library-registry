"""Requested reading list and verified source mappings.

Only entries with a verified reusable English edition are imported. Modern
protected translations remain in the research report, never filled with excerpts.
"""

REQUESTS = [
  ("notes-underground", "Notes from Underground", "Fyodor Dostoevsky", 130, "1864", "existential", 1),
  ("fear-trembling", "Fear and Trembling", "Søren Kierkegaard", 130, "1843", "existential", 2),
  ("ivan-ilyich", "The Death of Ivan Ilyich", "Leo Tolstoy", 85, "1886", "existential", 3),
  ("marriage-heaven-hell", "The Marriage of Heaven and Hell", "William Blake", 50, "1790–1793", "existential", 4),
  ("book-disquiet", "The Book of Disquiet", "Fernando Pessoa", 500, "1913–1935", "existential", 5),
  ("sickness-unto-death", "The Sickness Unto Death", "Søren Kierkegaard", 150, "1849", "existential", 6),
  ("stranger", "The Stranger", "Albert Camus", 120, "1942", "existential", 7),
  ("dream-ridiculous-man", "The Dream of a Ridiculous Man", "Fyodor Dostoevsky", 30, "1877", "existential", 8),
  ("enchiridion", "The Enchiridion", "Epictetus", 40, "c. 125", "existential", 9),
  ("dark-night-soul", "The Dark Night of the Soul", "St. John of the Cross", 150, "16th century", "existential", 10),
  ("myth-sisyphus", "The Myth of Sisyphus", "Albert Camus", 150, "1942", "existential", 11),
  ("metamorphosis", "The Metamorphosis", "Franz Kafka", 70, "1915", "existential", 12),
  ("a-confession", "A Confession", "Leo Tolstoy", 90, "1879–1882", "existential", 13),
  ("where-love-is-god-is", "Where Love Is, God Is", "Leo Tolstoy", 40, "1885", "existential", 22),
  ("spark-neglected", "A Spark Neglected Burns the House", "Leo Tolstoy", 50, "1885", "existential", 23),
  ("young-tsar", "The Young Tsar", "Leo Tolstoy", 20, "1894", "existential", 24),
  ("too-dear", "Too Dear!", "Leo Tolstoy", 20, "1897", "existential", 25),
  ("bobok", "Bobok", "Fyodor Dostoevsky", 40, "1873", "dark", 18),
  ("peasant-marey", "The Peasant Marey", "Fyodor Dostoevsky", 10, "1876", "existential", 26),
  ("heavenly-christmas-tree", "The Heavenly Christmas Tree", "Fyodor Dostoevsky", 20, "1876", "existential", 27),
  ("country-doctor", "A Country Doctor", "Franz Kafka", 20, "1919", "dark", 19),
  ("hunger-artist", "A Hunger Artist", "Franz Kafka", 40, "1922", "dark", 20),
  ("yellow-wallpaper", "The Yellow Wallpaper", "Charlotte Perkins Gilman", 40, "1892", "dark", 21),
  ("machine-stops", "The Machine Stops", "E. M. Forster", 45, "1909", "dark", 22),
  ("owl-creek", "An Occurrence at Owl Creek Bridge", "Ambrose Bierce", 25, "1890", "dark", 23),
  ("the-fall", "The Fall", "Albert Camus", 150, "1956", "existential", 14),
  ("dorian-gray", "The Picture of Dorian Gray", "Oscar Wilde", 250, "1890", "existential", 15),
  ("the-prophet", "The Prophet", "Kahlil Gibran", 100, "1923", "existential", 16),
  ("siddhartha", "Siddhartha", "Hermann Hesse", 150, "1922", "existential", 17),
  ("consolation-philosophy", "The Consolation of Philosophy", "Boethius", 180, "c. 524", "existential", 18),
  ("king-in-yellow", "The King in Yellow", "Robert W. Chambers", 160, "1895", "existential", 19),
  ("grand-inquisitor", "The Grand Inquisitor", "Fyodor Dostoevsky", 30, "1879", "existential", 20),
  ("mystical-theology", "The Mystical Theology", "Pseudo-Dionysius", 15, "5th–6th century", "ancient", 1),
  ("life-moses", "The Life of Moses", "Gregory of Nyssa", 140, "4th century", "ancient", 2),
  ("on-incarnation", "On the Incarnation", "Athanasius", 100, "c. 318", "ancient", 3),
  ("imitation-christ", "The Imitation of Christ", "Thomas à Kempis", 220, "c. 1418–1427", "ancient", 4),
  ("cloud-unknowing", "The Cloud of Unknowing", "Anonymous", 150, "14th century", "ancient", 5),
  ("interior-castle", "The Interior Castle", "Teresa of Ávila", 200, "1577", "ancient", 6),
  ("divine-names", "The Divine Names", "Pseudo-Dionysius", 120, "5th–6th century", "ancient", 7),
  ("on-beauty", "The Enneads, I.6 — On Beauty", "Plotinus", 20, "c. 270", "ancient", 8),
  ("symposium", "The Symposium", "Plato", 90, "c. 385–370 BC", "ancient", 9),
  ("phaedo", "Phaedo", "Plato", 100, "c. 360 BC", "ancient", 10),
  ("epic-gilgamesh", "The Epic of Gilgamesh", "Anonymous", 120, "c. 2100–1200 BC", "ancient", 11),
  ("1-enoch", "1 Enoch", "Multiple authors", 150, "c. 300–100 BC", "ancient", 12),
  ("meditations", "Meditations", "Marcus Aurelius", 100, "c. 170–180", "existential", 21),
  ("golden-key", "The Golden Key", "George MacDonald", 40, "1867", "ancient", 16),
  ("jekyll-hyde", "The Strange Case of Dr. Jekyll and Mr. Hyde", "Robert Louis Stevenson", 100, "1886", "dark", 17),
  ("hymn-pearl", "The Hymn of the Pearl", "Anonymous", 10, "c. 3rd century", "ancient", 13),
  ("martyrdom-perpetua", "The Martyrdom of Perpetua and Felicity", "Multiple authors", 25, "c. 203", "ancient", 14),
  ("desert-fathers", "The Sayings of the Desert Fathers", "Multiple authors", 250, "4th–5th century", "ancient", 15),
  ("horla", "The Horla", "Guy de Maupassant", 40, "1887", "dark", 1),
  ("man-thursday", "The Man Who Was Thursday", "G. K. Chesterton", 180, "1908", "dark", 2),
  ("great-god-pan", "The Great God Pan", "Arthur Machen", 80, "1894", "dark", 3),
  ("white-people", "The White People", "Arthur Machen", 45, "1904", "dark", 4),
  ("willows", "The Willows", "Algernon Blackwood", 60, "1907", "dark", 5),
  ("sandman", "The Sandman", "E. T. A. Hoffmann", 40, "1816", "dark", 6),
  ("black-monk", "The Black Monk", "Anton Chekhov", 45, "1894", "dark", 7),
  ("tunnel", "The Tunnel", "Ernesto Sábato", 140, "1948", "dark", 8),
  ("sailor-grace-sea", "The Sailor Who Fell from Grace with the Sea", "Yukio Mishima", 180, "1963", "dark", 9),
  ("golden-pavilion", "The Temple of the Golden Pavilion", "Yukio Mishima", 250, "1956", "dark", 10),
  ("setting-sun", "The Setting Sun", "Osamu Dazai", 175, "1947", "dark", 11),
  ("blind-owl", "The Blind Owl", "Sadegh Hedayat", 130, "1937", "dark", 12),
  ("book-of-job-blake", "The Book of Job — Blake’s Illustrations", "William Blake", 22, "1825", "dark", 13),
  ("short-stay-hell", "A Short Stay in Hell", "Steven L. Peck", 110, "2012", "dark", 14),
  ("library-of-babel", "The Library of Babel", "Jorge Luis Borges", 10, "1941", "dark", 15),
  ("aleph", "The Aleph", "Jorge Luis Borges", 20, "1945", "dark", 16),
]

# Extra verified Standard Ebooks editions beyond the requested reading list.
EXTRA_STANDARD = [
  ("divine-comedy", "The Divine Comedy", "Dante Alighieri", 600, "1308–1320", "classics", 23),
]
REQUESTS.extend(EXTRA_STANDARD)

# Standard Ebooks repositories already cloned under source/ebooks.
# `files` is a spine whitelist; an empty list means the whole body.
STANDARD = {
  "notes-underground": {
    "repo": "fyodor-dostoevsky_notes-from-underground_constance-garnett", "translator": "Constance Garnett",
  },
  "ivan-ilyich": {
    "repo": "leo-tolstoy_short-fiction_various-translators", "translator": "Louise and Aylmer Maude",
    "files": ["text/the-death-of-ivan-ilyitch.xhtml"],
  },
  "enchiridion": {
    "repo": "epictetus_short-works_george-long", "translator": "George Long", "files": ["text/the-enchiridion.xhtml"],
  },
  "a-confession": {"repo": "leo-tolstoy_a-confession_aylmer-maude", "translator": "Aylmer Maude"},
  "where-love-is-god-is": {"repo": "leo-tolstoy_short-fiction_various-translators", "translator": "Louise and Aylmer Maude", "files": ["text/where-love-is-god-is.xhtml"]},
  "spark-neglected": {"repo": "leo-tolstoy_short-fiction_various-translators", "translator": "Louise and Aylmer Maude", "files": ["text/a-spark-neglected-burns-the-house.xhtml"]},
  "young-tsar": {"repo": "leo-tolstoy_short-fiction_various-translators", "translator": "Louise and Aylmer Maude", "files": ["text/the-young-tsar.xhtml"]},
  "too-dear": {"repo": "leo-tolstoy_short-fiction_various-translators", "translator": "Louise and Aylmer Maude", "files": ["text/too-dear.xhtml"]},
  "dorian-gray": {"repo": "oscar-wilde_the-picture-of-dorian-gray", "translator": ""},
  "the-prophet": {"repo": "kahlil-gibran_the-prophet", "translator": ""},
  "siddhartha": {
    "repo": "hermann-hesse_siddhartha_various-translators",
    "translator": "Gunther Olesch, Anke Dreher, Amy Coulter, Stefan Langer and Semyon Chaichenets",
  },
  "consolation-philosophy": {"repo": "boethius_the-consolation-of-philosophy_h-r-james", "translator": "H. R. James"},
  "king-in-yellow": {"repo": "robert-w-chambers_the-king-in-yellow", "translator": ""},
  "grand-inquisitor": {
    "repo": "fyodor-dostoevsky_the-brothers-karamazov_constance-garnett", "translator": "Constance Garnett",
    "files": ["text/chapter-2-5-5.xhtml"], "note": "Book V, Chapter V of The Brothers Karamazov, printed complete.",
  },
  "imitation-christ": {"repo": "thomas-a-kempis_the-imitation-of-christ_william-benham", "translator": "William Benham"},
  "symposium": {"repo": "plato_dialogues_benjamin-jowett", "translator": "Benjamin Jowett", "files": ["text/symposium.xhtml"]},
  "phaedo": {"repo": "plato_dialogues_benjamin-jowett", "translator": "Benjamin Jowett", "files": ["text/phaedo.xhtml"]},
  "meditations": {"repo": "marcus-aurelius_meditations_george-long", "translator": "George Long"},
  "golden-key": {"repo": "george-macdonald_short-fiction", "translator": "", "files": ["text/the-golden-key.xhtml"]},
  "jekyll-hyde": {"repo": "robert-louis-stevenson_the-strange-case-of-dr-jekyll-and-mr-hyde", "translator": ""},
  "horla": {
    "repo": "guy-de-maupassant_short-fiction_various-translators", "translator": "Standard Ebooks collected English translations",
    "files": ["text/the-horla.xhtml"],
  },
  "man-thursday": {"repo": "g-k-chesterton_the-man-who-was-thursday", "translator": ""},
  "great-god-pan": {"repo": "arthur-machen_short-fiction", "translator": "", "files": ["text/the-great-god-pan.xhtml"]},
  "white-people": {"repo": "arthur-machen_short-fiction", "translator": "", "files": ["text/the-white-people.xhtml"]},
  "divine-comedy": {
    "repo": "dante-alighieri_the-divine-comedy_henry-wadsworth-longfellow",
    "translator": "Henry Wadsworth Longfellow",
  },
}


# Project Gutenberg public-domain classics (verified against each ebook's PG rights field).
# Tuple order matches REQUESTS: id, pg, title, author, pages, written, group, rank, translator.
GUTENBERG_CLASSICS = [
  ("crime-punishment", 2554, "Crime and Punishment", "Fyodor Dostoevsky", 520, "1866", "classics", 1, "Constance Garnett"),
  ("brothers-karamazov", 28054, "The Brothers Karamazov", "Fyodor Dostoevsky", 840, "1880", "classics", 2, "Constance Garnett"),
  ("demons", 8117, "Demons", "Fyodor Dostoevsky", 780, "1872", "classics", 3, "Constance Garnett"),
  ("idiot", 2638, "The Idiot", "Fyodor Dostoevsky", 700, "1869", "classics", 4, "Eva Martin"),
  ("poor-folk", 2302, "Poor Folk", "Fyodor Dostoevsky", 180, "1846", "classics", 5, "C. J. Hogarth"),
  ("white-nights", 36034, "White Nights", "Fyodor Dostoevsky", 80, "1848", "classics", 6, "Constance Garnett"),
  ("gambler", 2197, "The Gambler", "Fyodor Dostoevsky", 170, "1866", "classics", 7, "C. J. Hogarth"),
  ("duel-chekhov", 13505, "The Duel", "Anton Chekhov", 140, "1891", "classics", 8, "Constance Garnett"),
  ("anna-karenina", 1399, "Anna Karenina", "Leo Tolstoy", 860, "1878", "classics", 9, "Constance Garnett"),
  ("war-peace", 2600, "War and Peace", "Leo Tolstoy", 1225, "1869", "classics", 10, "Louise and Aylmer Maude"),
  ("dead-souls", 1081, "Dead Souls", "Nikolai Gogol", 440, "1842", "classics", 11, "D. J. Hogarth"),
  ("fathers-sons", 47935, "Fathers and Sons", "Ivan Turgenev", 250, "1862", "classics", 12, "C. J. Hogarth"),
  ("queen-spades", 23058, "The Queen of Spades", "Alexander Pushkin", 20, "1834", "classics", 13, "H. Twitchell"),
  ("around-world", 103, "Around the World in Eighty Days", "Jules Verne", 210, "1872", "classics", 14, "George Makepeace Towle"),
  ("great-expectations", 1400, "Great Expectations", "Charles Dickens", 540, "1861", "classics", 15, ""),
  ("christmas-carol", 46, "A Christmas Carol", "Charles Dickens", 90, "1843", "classics", 16, ""),
  ("sherlock-holmes", 1661, "The Adventures of Sherlock Holmes", "Arthur Conan Doyle", 320, "1892", "classics", 17, ""),
  ("time-machine", 35, "The Time Machine", "H. G. Wells", 100, "1895", "classics", 18, ""),
  ("war-worlds", 36, "The War of the Worlds", "H. G. Wells", 190, "1898", "classics", 19, ""),
  ("paradise-regained", 58, "Paradise Regained", "John Milton", 60, "1671", "classics", 20, ""),
  ("bhagavad-gita", 2388, "The Song Celestial — Bhagavad-Gita", "Vyasa", 100, "c. 2nd century BCE", "classics", 21, "Edwin Arnold"),
  ("bushido", 12096, "Bushido: The Soul of Japan", "Inazo Nitobe", 140, "1900", "classics", 22, ""),
  ("call-cthulhu", 68283, "The Call of Cthulhu", "H. P. Lovecraft", 35, "1928", "dark", 24, ""),
  ("dunwich-horror", 50133, "The Dunwich Horror", "H. P. Lovecraft", 40, "1929", "dark", 25, ""),
  ("shadow-over-innsmouth", 73181, "The Shadow Over Innsmouth", "H. P. Lovecraft", 45, "1936", "dark", 26, ""),
  ("mountains-madness", 70652, "At the Mountains of Madness", "H. P. Lovecraft", 90, "1936", "dark", 27, ""),
  ("colour-out-of-space", 68236, "The Colour Out of Space", "H. P. Lovecraft", 35, "1927", "dark", 28, ""),
  ("fall-usher", 932, "The Fall of the House of Usher", "Edgar Allan Poe", 25, "1839", "dark", 29, ""),
  ("dracula", 345, "Dracula", "Bram Stoker", 420, "1897", "dark", 30, ""),
  ("frankenstein", 84, "Frankenstein", "Mary Shelley", 280, "1818", "dark", 31, ""),
]

for book_id, pg, title, author, pages, written, group, rank, translator in GUTENBERG_CLASSICS:
    REQUESTS.append((book_id, title, author, pages, written, group, rank))
# Public Domain Library editions verified from their downloaded EPUB metadata.
# Tuple order matches REQUESTS: slug, title, author, pages, written, group, rank.
PUBLIC_DOMAIN_LIBRARY = [
  ("walden", "Walden", "Henry David Thoreau", 320, "1854", "existential", 28),
  ("thus-spake-zarathustra", "Thus Spake Zarathustra", "Friedrich Nietzsche", 350, "1883–1885", "existential", 29),
  ("heart-of-darkness", "Heart of Darkness", "Joseph Conrad", 120, "1899", "dark", 32),
  ("dubliners", "Dubliners", "James Joyce", 230, "1914", "dark", 33),
  ("the-turn-of-the-screw", "The Turn of the Screw", "Henry James", 130, "1898", "dark", 34),
  ("moby-dick", "Moby-Dick", "Herman Melville", 650, "1851", "classics", 24),
  ("pride-prejudice", "Pride and Prejudice", "Jane Austen", 430, "1813", "classics", 25),
  ("jane-eyre", "Jane Eyre", "Charlotte Brontë", 530, "1847", "classics", 26),
  ("wuthering-heights", "Wuthering Heights", "Emily Brontë", 400, "1847", "classics", 27),
  ("the-iliad", "The Iliad", "Homer", 560, "c. 8th century BCE", "classics", 28),
]

for row in PUBLIC_DOMAIN_LIBRARY:
    REQUESTS.append((row[0], row[1], row[2], row[3], row[4], row[5], row[6]))

REQUESTED_ORDER = [entry[0] for entry in REQUESTS]

RECOMMENDED_ORDER = [
  "dream-ridiculous-man", "vita-nuova", "symposium", "fear-trembling",
  "marriage-heaven-hell", "a-confession", "notes-underground", "mystical-theology",
  "aleph", "sickness-unto-death",
]

GROUPS = {
  "existential": {"id": "existential", "title": "Existential & modern classics", "match": ["Existential literature"]},
  "ancient": {"id": "ancient", "title": "Ancient & religious masterpieces", "match": ["Ancient & religious"]},
  "dark": {"id": "dark", "title": "Dark & psychologically disturbing", "match": ["Dark literature"]},
  "classics": {"id": "classics", "title": "Public-domain classics", "match": ["Public-domain classics"]},
}


def _acquisition_candidates():
    """Accepted candidates from the bounded automatic acquisition queue."""
    import json
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / "source" / "acquisition-candidates.json"
    if not path.exists():
        return []
    return json.loads(path.read_text())["candidates"]

for candidate in _acquisition_candidates():
    if candidate.get("status") != "accepted" or candidate["pg"] in {row[1] for row in GUTENBERG_CLASSICS}:
        continue
    REQUESTS.append((candidate["id"], candidate["title"], candidate["author"], candidate["pages"],
                     candidate["written"], candidate["group"], candidate["rank"]))
    GUTENBERG_CLASSICS.append((candidate["id"], candidate["pg"], candidate["title"], candidate["author"],
                               candidate["pages"], candidate["written"], candidate["group"],
                               candidate["rank"], candidate.get("translator", "")))


def requested():
    return [
        {"id": entry[0], "title": entry[1], "author": entry[2], "pages": entry[3],
         "written": entry[4], "group": entry[5], "rank": entry[6]}
        for entry in REQUESTS
    ]
