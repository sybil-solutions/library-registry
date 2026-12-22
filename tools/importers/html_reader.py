"""Tolerant HTML reading helpers for verified non-Standard-Ebooks sources."""
import re
from import_gutenberg import Tree, normalized
from import_standard import verse, rows_for


def text_of(node):
    return normalized(node.text())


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

    def walk(item, style=0, indent=1):
        nonlocal text
        if isinstance(item, str):
            add(item)
            return
        if item.tag in {"script", "style", "svg", "img", "noscript"}:
            return
        own = style
        if item.tag in {"i", "em", "cite"}:
            own = 1
        elif item.tag in {"b", "strong"}:
            own = 5
        elif "smcap" in item.classes:
            own = 6
        start = len(text)
        if item.tag == "br":
            breaks.append([len(text), 2, indent])
        for child in item.children:
            walk(child, own, indent)
        end = len(text)
        if own and end > start:
            spans.append([start, end, own])

    walk(node)
    return text.strip(), spans, breaks


def paragraph(node):
    text, spans, breaks = inline(node)
    quote, ancestor = 0, node
    while ancestor is not None:
        if ancestor.tag == "blockquote":
            headings = {"h1", "h2", "h3", "h4", "h5", "h6"}
            layout_wrapper = any(node.tag in headings for node in ancestor.find_all())
            if not layout_wrapper:
                quote += 1
        ancestor = ancestor.parent
    block = {"kind": "p", "text": text, "spans": spans, "breaks": breaks}
    if quote:
        block["quote"] = min(quote, 2)
    return block


def read_html(path):
    parser = Tree()
    parser.feed(path.read_text(encoding="utf-8", errors="replace") if hasattr(path, "read_text") else str(path))
    return parser.root


def blocks(root, stop=()):
    output = []

    def visit(node):
        if node.tag in {"script", "style", "svg", "img", "noscript", "head"}:
            return
        if node.tag in stop:
            return
        if node.tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            output.append({"heading": True, "node": node})
            return
        if node.tag in {"p", "li", "tr", "pre"} or (node.tag == "div" and "poem" in node.classes):
            # Paragraphs inside list items are preferred to the wrapper itself.
            nested = [child for child in node.children if not isinstance(child, str) and child.tag in {"p", "ol", "ul", "li", "pre"}]
            if nested and node.tag != "pre":
                for child in nested:
                    visit(child)
            else:
                block = paragraph(node)
                if block["text"]:
                    output.append(block)
            return
        for child in node.children:
            if not isinstance(child, str):
                visit(child)

    visit(root)
    return output


def rows(nodes):
    return rows_for([node for node in nodes if not node.get("heading")])


def parts_by_ids(root, ids, stop_id=None):
    """Split an HTML source into reading parts at h1/h2/h3 ids."""
    wanted = list(ids)
    found, current = [], None

    def visit(node):
        nonlocal current
        node_id = node.attrs.get("id", "")
        classes = node.classes
        if node.tag in {"script", "style", "svg", "head"}:
            return
        if node.tag in {"h1", "h2", "h3", "h4", "h5", "h6"} and node_id in wanted:
            if current is not None:
                found.append(current)
            current = {"id": node_id, "node": node, "blocks": []}
            return
        if current is None:
            return
        if stop_id and node_id == stop_id:
            if current is not None and current not in found:
                found.append(current)
            raise StopIteration
        current["blocks"].append(node)

    try:
        visit(root)
    except StopIteration:
        pass
    if current is not None and current not in found:
        found.append(current)
    # The stream above is document order, but nested matching ids need one
    # container per heading rather than recursive duplicate blocks.
    if not found:
        raise ValueError("No matching chapter ids")
    out = []
    for part in found:
        # All block candidates are filtered by position after this heading via
        # `after`; original nodes are retained only for custom chapters below.
        out.append(part)
    return out


def between(root, start_text, stop_text=None, stop_after_first=False):
    """Get blocks between case-insensitive heading texts, inclusive of content."""
    active = False
    output = []
    stopped = False

    def visit(node):
        nonlocal active, stopped
        if stopped:
            return True
        if node.tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            label = normalized(node.text()).lower().rstrip(".")
            start = normalized(start_text).lower().rstrip(".")
            stop = normalized(stop_text).lower().rstrip(".") if stop_text else None
            if not active and label == start:
                active = True
                return False
            if active and stop and label == stop:
                stopped = True
                return True
        if not active:
            return False
        if node.tag in {"script", "style", "svg", "head", "h1", "h2", "h3", "h4", "h5", "h6"}:
            return False
        if node.tag in {"p", "li", "tr", "pre"} or (node.tag == "div" and "poem" in node.classes):
            nested = [child for child in node.children if not isinstance(child, str) and child.tag in {"p", "ol", "ul", "li", "pre"}]
            if nested and node.tag != "pre":
                for child in nested:
                    if visit(child):
                        return True
            else:
                block = paragraph(node)
                if block["text"]:
                    output.append(block)
            return False
        for child in node.children:
            if not isinstance(child, str) and visit(child):
                return True
        return False

    visit(root)
    return output


def by_anchors(root, names):
    """Split at named anchors in source order: names contains the exact targets."""
    positions = {}
    for node in root.find_all("a"):
        name = node.attrs.get("name", "")
        if name in names:
            positions[name] = node
    output = []
    ordered = sorted(names, key=lambda name: positions[name].parent is None and 0 or 1)
    del ordered
    for name in names:
        if name not in positions:
            raise ValueError(f"missing anchor {name}")
        start = positions[name]
        blocks = []
        active = False
        for node in root.find_all():
            if node is start:
                active = True
                continue
            if not active:
                continue
            if any(ch is node for ch in positions.values()):
                break
            if node.tag in {"p", "li", "tr", "pre"} or (node.tag == "div" and "poem" in node.classes):
                block = paragraph(node)
                if block["text"]:
                    blocks.append(block)
        output.append(blocks)
    return output


def katholikon_part(path):
    root = read_html(path)
    titles = [text_of(node) for node in root.find_all("h2") if normalized(node.text()) and "pager" not in node.classes and "trail" not in node.classes]
    blocks = []
    for node in root.find_all("p"):
        if "trail" in node.classes or "pager" in node.classes:
            continue
        block = paragraph(node)
        if block["text"]:
            blocks.append(block)
    return (titles[-1] if titles else "Reading", blocks)


def epub_read_nav(zip_file, nav_name):
    """Return ordered (href, label) from either HTML or NCX navigation."""
    raw = zip_file.read(nav_name).decode("utf-8", errors="replace")
    parser = Tree()
    parser.feed(raw)
    ordered = []
    if nav_name.lower().endswith(".ncx"):
        for node in parser.root.find_all("navpoint"):
            label = ""
            src = ""
            for child in node.find_all():
                if child.tag == "text" and not label:
                    label = normalized(child.text())
                elif child.tag == "content" and not src:
                    src = child.attrs.get("src", "")
            if src and label:
                ordered.append((src, label))
    else:
        for anchor in parser.root.find_all("a"):
            href = anchor.attrs.get("href", "")
            label = normalized(anchor.text())
            if href and label:
                ordered.append((href, label))
    return ordered


def epub_part(zip_file, path):
    root = Tree()
    parser = root
    parser.feed(zip_file.read(path).decode("utf-8", errors="replace"))
    return blocks(root.root)
