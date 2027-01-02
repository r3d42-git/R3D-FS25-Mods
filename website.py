"""Build the static Pages artifact from the same public entries as the README."""

from hashlib import sha256
from html import escape
from string import Template
import handbook
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import quote

WEB = Path(__file__).resolve().parent / "web"
# Optional editorial copy, ordered as in the original showroom.
FEATURES = {
    "FS25_R3DTrac": (
        "Mein erster Mod für den Landwirtschafts-Simulator 25.", ["178–320 PS", "65 km/h"],
        "Cockpit.jpg", "Fahrerplatz mit analogen Instrumenten und Triquetta am Lenkrad"),
    "FS25_R3DTruck": (
        "Vom Feld zum Verkauf und mit dem Drehschemel zurück zum Hof.", ["600–780 PS", "70 km/h"],
        "triord-truck-sk30.webp", "R3D-truck mit dem zweiachsigen Sattelkipper R3D SK 30 in Seitenansicht, TRIORD-Embleme an Fahrertür und Bordwand"),
    "FS25_R3DKipper": (
        "Ein Dreiseitenkipper auf zwei oder drei Achsen.", ["15.000–20.000 l", "70 km/h"],
        "Dreiachser.png", "Dreiachsige Ausführung des R3D-Kippers"),
    "FS25_R3DAuflieger": (
        "Am Gitter zur Seite kippen, am Fahrsilo nach hinten.", ["30.000–40.000 l", "2 Achsen"],
        "Auflieger.png", "R3D SK 30 von hinten"),
    "FS25_R3DAnhaengerPack": (
        "Vier Dreiseitenkipper für enge Höfe und große Ernten.", ["15.000–26.500 l", "4 Modelle"],
        "TK15.png", "Tandemkipper TK 15"),
}


def category(entry):
    topics = entry["topics"]
    if "fs25-trailer" in topics:
        return "Anhänger"
    if "fs25-vehicle" in topics:
        return "Fahrzeuge"
    text = (entry["name"] + " " + entry["title"]).lower()
    if any(key in text for key in ("anhänger", "anhaenger", "auflieger", "trailer", "sattelkipper")):
        return "Anhänger"
    if entry["name"] in FEATURES or re.search("truck|trac|traktor|lkw|schlepper|tractor", text):
        return "Fahrzeuge"
    return "Weitere"


def web_image(url, target):
    """Only public README images on the owner's raw GitHub host are eligible."""
    if not url or not url.startswith("https://raw.githubusercontent.com/r3d42-git/FS25_"):
        return None
    with TemporaryDirectory() as tmp:
        source = Path(tmp) / "photo"
        status = subprocess.check_output([
            "curl", "--silent", "--show-error", "--max-time", "30", "--retry", "2",
            "--max-filesize", "25000000", "--output", str(source), "--write-out", "%{http_code}", url,
        ], text=True)
        if status == "404":
            return None
        if status != "200":
            raise RuntimeError(f"GitHub image HTTP {status} ({url})")
        subprocess.run(["cwebp", "-quiet", "-q", "89", "-metadata", "none",
                        str(source), "-o", str(target)], check=True)
    return target.name


def product(entry, out):
    name = entry["name"]
    title = entry["title"].removeprefix("Lizard ")
    if name == "FS25_R3DAnhaengerPack" and title == "R3D Anhänger-Pack":
        title = "Anhänger-Pack"
    photo = web_image(entry["image"], out / f"{name}.webp") or "triquetta.svg"
    files = entry["files"].copy()
    files.pop("digest", None)
    subtitle = entry["description"] or "Mod für den Landwirtschafts-Simulator 25."
    specs = [files.get("channel"), files.get("tag", "In Entwicklung"), files.get("size")]
    detail, alt = photo, title
    if name in FEATURES:
        subtitle, specs, filename, alt = FEATURES[name]
        if (WEB / filename).is_file():
            shutil.copyfile(WEB / filename, out / filename)
            detail = filename
        else:
            url = (f'https://raw.githubusercontent.com/r3d42-git/{name}/'
                   f'{quote(entry["branch"], safe="/")}/docs/images/{filename}')
            detail = web_image(url, out / f"{name}-detail.webp") or photo
            if detail == photo:
                alt = title
    hero, hero_alt = photo, title
    if name == "FS25_R3DAnhaengerPack" and detail != photo:
        hero, hero_alt, detail, alt = detail, alt, photo, title
    return dict(name=name, repo=entry["repo"], title=title, description=entry["description"],
                category=category(entry), img=photo, hero=hero, heroAlt=hero_alt,
                detail=detail, detailAlt=alt, sub=subtitle, spec=list(filter(None, specs)), **files)


def card(mod):
    meta = [mod.get("tag", "In Entwicklung"), mod.get("size")]
    if "tag" in mod and "zip" not in mod:
        meta[1] = "ZIP ausstehend"
    if mod.get("channel"):
        meta.insert(0, mod["channel"])
    elif mod.get("preview"):
        meta.append(mod["preview"]["channel"] + " verfügbar")
    info = "<span>·</span>".join(escape(value) for value in meta if value)
    return (f'<a class="card" href="{escape(mod["repo"])}">'
            f'<div class="photo"><img alt="" src="{escape(mod["img"])}" loading="lazy"></div>'
            f'<div class="line"><h3>{escape(mod["title"])}</h3>'
            '<svg aria-hidden="true"><use href="#out"/></svg></div>'
            f'<div class="meta">{info}</div></a>')


SLUGS = {
    "FS25_R3DTrac": "r3d-trac",
    "FS25_R3DTruck": "r3d-truck",
    "FS25_R3DKipper": "r3d-kipper",
    "FS25_R3DAuflieger": "r3d-sk-30",
    "FS25_R3DAnhaengerPack": "anhaenger-pack",
}


def add_reader(out):
    for file in ("reader.js", "reader.css"):
        shutil.copyfile(WEB / file, out / file)


def fetch_pdf(url, target):
    status = subprocess.check_output([
        "curl", "--silent", "--show-error", "--location", "--proto", "=https",
        "--retry", "2", "--max-time", "75", "--max-filesize", "95000000",
        "-o", str(target), "-w", "%{http_code}", url,
    ], text=True)
    return status == "200" and target.read_bytes()[:5] == b"%PDF-"


def manual(mod, digest, out):
    name = mod["name"]
    suffix = "-vorschau" if mod.get("alternate") else ""
    path = "handbuch/" + SLUGS.get(name, name.lower()) + suffix + "/"
    folder = out / path
    folder.mkdir(parents=True)
    target = folder / "handbuch.pdf"
    # Prefer the byte-identical tagged copy so scheduled builds do not inflate asset counters.
    filename = mod["pdf"].rsplit("/", 1)[1]
    raw = (f"https://raw.githubusercontent.com/r3d42-git/{name}/refs/tags/"
           f'{quote(mod["tag"], safe="/")}/docs/{filename}')

    def matches():
        return digest == "sha256:" + sha256(target.read_bytes()).hexdigest()

    if not (digest and fetch_pdf(raw, target) and matches()):
        if not fetch_pdf(mod["pdf"], target) or (digest and not matches()):
            raise RuntimeError(f"Handbuch für {name} stimmt nicht mit dem Release überein")
    doc = Template((WEB / "manual.html").read_text(encoding="utf-8")).substitute(
        title=escape(mod["title"]), tag=escape(mod["tag"]),
        reader_css=sha256((WEB / "reader.css").read_bytes()).hexdigest()[:12],
        reader_js=sha256((WEB / "reader.js").read_bytes()).hexdigest()[:12],
        download=escape(mod["pdf"]), **handbook.article(mod, target),
    )
    (folder / "index.html").write_text(doc, encoding="utf-8")
    return path


def build(entries, target):
    if not entries:
        raise ValueError("Keine Mods für die Website")
    order = {name: i for i, name in enumerate(FEATURES)}
    ordered = sorted(entries, key=lambda e: (order.get(e["name"], len(order)), e["title"].casefold()))
    with TemporaryDirectory(dir=target.parent) as tmp:
        out = Path(tmp)
        for file in ("grill.webp", "triquetta.svg", "triord.svg", "app.js", "style.css"):
            shutil.copyfile(WEB / file, out / file)
        mods = [product(entry, out) for entry in ordered]
        for mod, entry in zip(mods, ordered):
            if entry.get("preview"):
                mod["preview"] = entry["preview"].copy()
                mod["preview"].pop("digest", None)
            for key, data in (("files", mod), ("preview", mod.get("preview", {}))):
                if "pdf" in data:
                    if not (out / "reader.js").exists():
                        add_reader(out)
                    edition = dict(mod, **data, alternate=key == "preview")
                    data["manual"] = manual(edition, entry[key].get("digest"), out)
        payload = json.dumps(mods, ensure_ascii=False).replace("<", r"\u003c")
        page = (WEB / "index.html").read_text(encoding="utf-8")
        page = page.replace('href="style.css"', f'href="style.css?v={sha256((out / "style.css").read_bytes()).hexdigest()[:12]}"')
        page = page.replace("__FIRST__", escape(mods[0]["hero"]))
        page = page.replace("__DATA__", payload).replace("__CARDS__", "\n".join(map(card, mods)))
        page = page.replace('src="app.js"', f'src="app.js?v={sha256((out / "app.js").read_bytes()).hexdigest()[:12]}"')
        (out / "index.html").write_text(page, encoding="utf-8")
        digest = sha256()
        for file in sorted(out.rglob("*")):
            if not file.is_file():
                continue
            digest.update(file.relative_to(out).as_posix().encode())
            digest.update(file.read_bytes())
        (out / "build.txt").write_text(digest.hexdigest() + "\n")
        if target.exists():
            if target.name != "_site" or not (target / "build.txt").is_file():
                raise RuntimeError(f"Kein generiertes Verzeichnis: {target}")
            shutil.rmtree(target)
        out.rename(target)
