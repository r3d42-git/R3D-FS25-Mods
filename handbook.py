"""Reflow the text and original illustrations of R3D release manuals into HTML."""

from dataclasses import dataclass
from hashlib import sha256
from html import escape
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET


# Short navigation labels only. The article itself always comes from the current PDF.
LABELS = {
    "So kommt der Traktor auf den Hof": "Installation",
    "Reifen und Lack zum Truck": "Reifen & Lack",
    "Bordwände und Aufsatz": "Bordwände & Aufsatz",
    "Links, rechts oder nach hinten": "Abkippen",
    "Vier Anhänger im Vergleich": "Modellvergleich",
    "Die R3D-Fahrzeugfamilie": "Fahrzeugfamilie",
    "Zwei oder drei Achsen": "Fahrwerk & Motor",
    "Bereifung und Automatikallrad": "Reifen & Allrad",
    "Heckanschlüsse und Ausstattung": "Heck & Ausstattung",
    "Auflieger, Zugöse oder K80?": "Anschlüsse",
    "Truck und Auflieger abstimmen": "Lackierung",
    "Dein Truck im Shop": "Shop & Mitwirkende",
    "Motor, Reifen und Allrad": "Motor, Reifen & Allrad",
}
SUBTITLES = {
    "FS25_R3DAuflieger": "Dreiseiten-Sattelkipper",
    "FS25_R3DTruck": "Sattelzugmaschine",
    "FS25_R3DTrac": "Traktor",
    "FS25_R3DKipper": "Dreiseitenkipper",
    "FS25_R3DAnhaengerPack": "Dreiseitenkipper",
}


@dataclass
class Cell:
    left: int
    end: int
    size: int
    bold: bool
    text: str
    html: str


@dataclass
class Row:
    top: int
    cells: list

    @property
    def first(self):
        return self.cells[0]

    @property
    def text(self):
        return " ".join(c.text for c in self.cells)

    @property
    def html(self):
        return " ".join(c.html for c in self.cells)

    @property
    def step(self):
        return len(self.cells) > 1 and re.fullmatch(r"\d{2}", self.first.text)


@dataclass
class Photos:
    top: int
    bottom: int
    images: list


def span(node, mod):
    """Use only the literal text and safe annotations, never Poppler's markup."""
    value = " ".join("".join(node.itertext()).split())
    bold = node.find(".//b") is not None
    content = escape(value)
    link = node.find(".//a")
    href = link.get("href", "") if link is not None else ""
    package = mod["name"] + ".zip"
    # Link rectangles in PDFs can include the runs before and after the label.
    if package in value and mod.get("zip"):
        target = escape(mod["zip"])
        caption = escape(package)
        return value, content.replace(caption, f'<a href="{target}">{caption}</a>'), bold
    if href.startswith(mod["repo"] + "/releases/tag/"):
        href = mod.get("release", href) if value.startswith(("Release", "Download")) else ""
    elif href.endswith(".zip") or value == "•":
        href = ""
    elif href.endswith("/LICENSE") and "GPL" not in value and "GNU" not in value:
        href = ""
    elif re.fullmatch(r"https://github.com/r3d42-git/FS25_[\w.-]+", href) and href != mod["repo"]:
        if len(value.split()) > 4:
            href = ""
    if re.fullmatch(r"https://(?:github\.com|www\.farming-simulator\.com)/[^\s]+", href):
        content = f'<a href="{escape(href)}">{content}</a>'
    elif bold:
        content = f"<b>{content}</b>" if value != "U" else "<kbd>U</kbd>"
    return value, content, bold


def lines(page, fonts, mod):
    """Collect adjacent font runs on a baseline, keeping separate columns intact."""
    rows = []
    height = int(page.get("height"))
    page_text = "".join(page.itertext())
    for node in sorted(page.findall("text"), key=lambda n: int(n.get("top"))):
        top = int(node.get("top"))
        size = fonts[node.get("font")]
        value, content, bold = span(node, mod)
        if not value:
            continue
        if size <= 14 and (top < height * .055 or top > height * .95) and "R3D" in page_text:
            if re.search(r"R3D|/|V\d|EINZELSPIELER|PC \+ MAC", value, re.I) or (bold and value.isupper()):
                continue
        if value.startswith("Download auf GitHub") or re.fullmatch("GITHUB */ *V[0-9.]+", value):
            continue
        if not rows or top - rows[-1].top > 2:
            rows.append(Row(top, []))
        left = int(node.get("left"))
        rows[-1].cells.append(Cell(left, left + int(node.get("width")), size, bold, value, content))
    for row in rows:
        cells = []
        for cell in sorted(row.cells, key=lambda c: c.left):
            if cells and cell.left - cells[-1].end < 6:
                previous = cells[-1]
                space = "" if cell.text[0] in ".,;:!?)]" or previous.text.endswith("(") else " "
                previous.text += space + cell.text
                previous.html += space + cell.html
                previous.bold = previous.bold and cell.bold
                previous.end = cell.end
            else:
                cells.append(cell)
        row.cells = cells
    return rows


def pictures(page, tmp, folder):
    groups = []
    for image in sorted(page.findall("image"), key=lambda e: int(e.get("top"))):
        top, left, height = (int(image.get(k)) for k in ("top", "left", "height"))
        src = tmp / Path(image.get("src")).name
        if not src.is_file() or src.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            raise ValueError(f"Unbekanntes Handbuchbild: {src.name}")
        dest = folder / ("bild-" + sha256(src.read_bytes()).hexdigest()[:16] + ".webp")
        subprocess.run(["cwebp", "-quiet", "-q", "89", "-metadata", "none", str(src), "-o", str(dest)],
                       check=True, timeout=30)
        if not groups or top - groups[-1].top > 14:
            groups.append(Photos(top, top + height, []))
        group = groups[-1]
        group.bottom = max(group.bottom, top + height)
        width = max(1, int(image.get("width")))
        group.images.append((left, dest.name, width, max(1, height)))
    return groups


def blocks(page, fonts, mod, tmp, folder):
    rows = lines(page, fonts, mod)
    photos = pictures(page, tmp, folder)
    # A studio picture may include blank margins extending under the last line of text.
    for group in photos:
        if len(group.images) == 1:
            for i, row in enumerate(rows[1:], 1):
                if (group.top <= row.top < group.top + 17 and rows[i-1].top < group.top
                        and row.top - rows[i-1].top <= 17 and row.first.size < 12
                        and row.first.left < 100 and group.images[0][0] < 100):
                    group.top = row.top + 1
    return sorted(photos + rows, key=lambda item: item.top)


def figures(group, items, alt):
    count = len(group.images)
    captions = []
    if items and isinstance(items[0], Row):
        row = items[0]
        if (row.first.bold and row.first.size <= 10 and abs(row.top - group.bottom) <= 16
                and not row.step and len(row.cells) in (count, 2)):
            captions = [c.text for c in items.pop(0).cells]
    if count == 1 and captions:
        captions = [" · ".join(captions)]
    result = []
    for i, (_, name, width, height) in enumerate(sorted(group.images)):
        label = captions[i] if i < len(captions) else ""
        desc = escape(label or alt)
        image = f'<img src="{name}" width="{width}" height="{height}" alt="{desc}" loading="lazy">'
        caption = f'<figcaption>{escape(label)}</figcaption>' if label else ""
        result.append(f"<figure>{image}{caption}</figure>")
    if count > 1:
        return '<div class="' + ("trio" if count == 3 else "duo") + '">' + "".join(result) + "</div>"
    return result[0]


def table(columns, rows):
    cells = "".join(f'<th scope="col">{escape(label)}</th>' for label in columns)
    parts = [f"<table><thead><tr>{cells}</tr></thead><tbody>"]
    for row in rows:
        parts.append(f'<tr><th scope="row">{row.first.html}</th>')
        for label, cell in zip(columns[1:], row.cells[1:]):
            parts.append(f'<td data-label="{escape(label)}">{cell.html}</td>')
        parts.append("</tr>")
    return "".join(parts) + "</tbody></table>"


def paragraph(row, items):
    text = [row.html]
    while items and isinstance(items[0], Row):
        other = items[0]
        if (other.step or other.top - row.top > 17 or len(other.cells) != 1
                or other.first.size >= 12 or abs(other.first.left - row.first.left) > 6):
            break
        row = items.pop(0)
        text.append(row.html)
    return " ".join(text)


def content(items, title):
    """Read in logical order, never interleave the lines of paired text columns."""
    parts = []
    while items:
        row = items.pop(0)
        following = items[0] if items and isinstance(items[0], Row) else None
        if isinstance(row, Photos):
            parts.append(figures(row, items, title))
        elif row.step:
            steps = []
            while True:
                text = paragraph(Row(row.top, row.cells[1:]), items)
                steps.append(f"<li><div>{text}</div></li>")
                if not items or not isinstance(items[0], Row) or not items[0].step:
                    break
                row = items.pop(0)
            parts.append("<ol>" + "".join(steps) + "</ol>")
        elif len(row.cells) == 2 and row.first.size >= 14 and row.cells[1].size >= 14:
            body = [[], []]
            last = row.top
            while items and isinstance(items[0], Row) and items[0].top - last <= 26:
                line = items.pop(0)
                for c in line.cells:
                    body[int(c.left >= row.cells[1].left - 5)].append(c.html)
                last = line.top
            cols = [f'<div><h3>{escape(c.text)}</h3><p>{" ".join(text)}</p></div>'
                    for c, text in zip(row.cells, body)]
            parts.append('<div class="duo">' + "".join(cols) + "</div>")
        elif (len(row.cells) >= 2 and following and len(following.cells) == len(row.cells)
              and row.first.size <= 12 and not following.step
              and abs(following.first.left - row.first.left) < 6):
            headers = [c.text for c in row.cells]
            data = []
            if not row.first.bold and len(row.cells) == 2:
                headers = ["Mod", "Beschreibung"]
                data.append(row)
            while items and isinstance(items[0], Row) and len(items[0].cells) == len(headers):
                if items[0].step or abs(items[0].first.left - row.first.left) > 6:
                    break
                data.append(items.pop(0))
            parts.append(table(headers, data))
        elif (row.first.bold and row.first.size >= 12 and len(row.cells) == 1
              and "<a " not in row.html):
            title = row.text
            parts.append(f"<h3>{escape(title)}</h3>")
        else:
            parts.append("<p>" + paragraph(row, items) + "</p>")
    return "\n".join(parts)


def opening(items, mod):
    """Recognize the R3D cover with a hero followed by two aligned rows of facts."""
    for i, group in enumerate(items[:8]):
        if not isinstance(group, Photos) or len(group.images) != 1 or len(items) < i + 3:
            continue
        values, labels = items[i+1:i+3]
        if any(isinstance(item, Photos) or item.first.size < 9 for item in items[:i]):
            continue
        if not (isinstance(values, Row) and isinstance(labels, Row)
                and 1 <= len(values.cells) == len(labels.cells) <= 4
                and values.first.size >= 14 and labels.first.size <= 11
                and all(c.text.isupper() for c in labels.cells)):
            continue
        del items[:i+3]
        _, photo, width, height = group.images[0]
        facts = "".join(f"<div><dt>{escape(label.text)}</dt><dd>{escape(value.text)}</dd></div>"
                        for value, label in zip(values.cells, labels.cells))
        layout = ' class="wide-mid"' if len(values.cells) == 3 and len(values.cells[1].text) > 15 else ""
        hero = f'<img class="cover" width="{width}" height="{height}" src="{photo}" alt="{escape(mod["title"])}"><dl{layout}>{facts}</dl>'
        if items and isinstance(items[0], Row) and items[0].first.size < 14:
            intro = paragraph(items.pop(0), items)
            # Keep long introductions readable, without splitting tags or decimal values.
            if len(intro) > 200:
                intro = re.sub(r"(?<=\.) (?=Der R3D)", "</p><p>", intro, count=1)
            hero += f'<p class="lead">{intro}</p>'
        elif mod.get("description"):
            hero += f'<p class="lead">{escape(mod["description"])}</p>'
        return hero
    return ""


def chapters(doc, mod, tmp, folder):
    fonts = {f.get("id"): int(f.get("size")) for f in doc.iter("fontspec")}
    sections = []
    for number, page in enumerate(doc.findall("page"), 1):
        items = blocks(page, fonts, mod, tmp, folder)
        if not items:
            raise ValueError(f'{mod["name"]}: Seite {number} enthält keinen lesbaren Inhalt')
        anchor = f'<span id="seite-{number}" aria-hidden="true"></span>'
        hero = opening(items, mod) if number == 1 else ""
        if hero:
            sections.append(("ueberblick", "Überblick", anchor + hero))
            anchor = ""
            if not items:
                continue
        title = ""
        if items and isinstance(items[0], Row) and items[0].first.size >= 14 and len(items[0].cells) == 1:
            title = items.pop(0).text
        label = LABELS.get(title, title) or ("Überblick" if not sections else f"Seite {number}")
        key = {"Überblick": "ueberblick", "Installation": "installation", "Bordwände & Aufsatz": "aufbau",
               "Reifen & Lack": "ausstattung", "Abkippen": "einsatz"}.get(label, f"kapitel-{number}")
        if any(s[0] == key for s in sections):
            key = f"abschnitt-{number}"
        heading = f"<h2>{escape(title or label)}</h2>"
        sections.append((key, label, anchor + heading + content(items, title or mod["title"])))
    if not sections or not any("".join(t.itertext()).strip() for t in doc.iter("text")):
        raise ValueError(f'{mod["name"]}: Keine Textschicht im Handbuch')
    return sections


def article(mod, pdf):
    with TemporaryDirectory() as work:
        tmp = Path(work)
        subprocess.run(["pdftohtml", "-q", "-xml", "-zoom", "1", "-nomerge",
                        str(pdf.resolve()), "manual.xml"], cwd=tmp, check=True, timeout=90)
        doc = ET.parse(tmp / "manual.xml").getroot()
        sections = chapters(doc, mod, tmp, pdf.parent)
    nav, options, body = [], [], []
    for i, (key, label, html) in enumerate(sections, 1):
        nav.append(f'<a href="#{key}" class="navlink"><span>{i:02}</span>{escape(label)}</a>')
        options.append(f'<option value="{key}">{i:02} · {escape(label)}</option>')
        body.append(f'<section id="{key}">{html}</section>')
    body.append('<footer><p><a href="#' + sections[0][0] + '">↑ Zum Anfang</a></p></footer>')
    subtitle = SUBTITLES.get(mod["name"])
    return dict(article="\n".join(body), nav="\n".join(nav), options="".join(options),
                subtitle=escape(f" · {subtitle} für LS25" if subtitle else ""))
