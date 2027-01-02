"""Generate the public FS25 catalogue, or request a refresh after a release."""

import base64
from datetime import date
import html
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

OWNER = "r3d42-git"
CATALOG = f"{OWNER}/R3D-FS25-Mods"
TOPICS = {"fs25", "ls25", "farming-simulator-25", "r3d-fs25-mods"}
ROOT = Path(__file__).resolve().parent
# Optional short descriptions. New mods use their GitHub description.
NOTES = {
    "FS25_R3DTrac": "Traktor mit 178 bis 320 PS, automatischem Allrad und Differenzialsperren.",
    "FS25_R3DTruck": "Sattelzugmaschine mit 600 bis 780 PS, Zugmaul, K80 und Heckzapfwelle.",
    "FS25_R3DAuflieger": "Dreiseiten-Sattelkipper mit 30.000 oder 40.000 l für Sattelzugmaschinen. Mit dem Tandem-Dolly auch am Traktor einsetzbar.",
    "FS25_R3DKipper": "Dreiseitenkipper auf zwei oder drei Achsen. Mit Bordwanderhöhung steigt das Volumen von 15.000 auf 20.000 l.",
    "FS25_R3DAnhaengerPack": "Vier Dreiseitenkipper mit Tandem-, Tridem- oder Drehschemelfahrwerk für 15.000 bis 26.500 l.",
}


def api(endpoint, *, optional=False, pages=False):
    args = ["gh", "api", "--hostname", "github.com", endpoint]
    if pages:
        args.extend(["--paginate", "--slurp"])
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode:
        if optional and "(HTTP 404)" in result.stderr:
            return None
        raise RuntimeError(f"{endpoint}: {result.stderr.strip()}")
    return json.loads(result.stdout)


def eligible(repo):
    return (repo["owner"]["login"] == OWNER and repo["visibility"] == "public"
            and not repo["private"] and not repo["fork"] and not repo["archived"]
            and not repo["disabled"] and re.fullmatch(r"FS25_[a-zA-Z0-9_.-]+", repo["name"]))


def discover():
    pages = api(f"users/{OWNER}/repos?type=owner&per_page=100&sort=full_name", pages=True)
    mods = {r["name"]: r for page in pages for r in page if eligible(r)}
    if not mods:
        raise RuntimeError("Keine Mods gefunden. Bestehende Übersicht bleibt erhalten.")
    return mods


def publish(mods):
    if api("user")["login"] != OWNER:
        raise RuntimeError(f"Bitte bei GitHub als {OWNER} anmelden.")
    for name in sorted(mods):
        history = releases(name)
        if history and all(channel(r) == "Alpha" for r in history):
            continue
        repo = f"{OWNER}/{name}"
        missing = TOPICS - set(api(f"repos/{repo}/topics")["names"])
        if missing:
            subprocess.run(["gh", "repo", "edit", f"github.com/{repo}",
                            "--add-topic", ",".join(sorted(missing))], check=True)
            if not TOPICS.issubset(api(f"repos/{repo}/topics")["names"]):
                raise RuntimeError(f"Topics fehlen bei {repo}")
        print(f"{name} · Topics vollständig", flush=True)
    workflow = api(f"repos/{CATALOG}/actions/workflows/catalog.yml")
    if workflow["state"] == "disabled_inactivity":
        subprocess.run(["gh", "workflow", "enable", "catalog.yml", "--repo",
                        f"github.com/{CATALOG}"], check=True)
    subprocess.run(["gh", "workflow", "run", "catalog.yml", "--repo",
                    f"github.com/{CATALOG}", "--ref", "main"], check=True)
    print(f"Aktualisierung gestartet: https://github.com/{CATALOG}/actions")


def details(repo):
    name = repo["name"]
    base = f"repos/{OWNER}/{name}"
    release = api(f"{base}/releases/latest", optional=True)
    readme = api(f"{base}/readme", optional=True)
    source = base64.b64decode(readme["content"]).decode("utf-8-sig") if readme else ""
    heading = re.search(r"^# +(.+)$", source, re.M)
    title = heading.group(1).strip() if heading else name[5:].replace("_", " ")
    photo = re.search(r"!\[[^\]]*\]\((?:\./)?(docs/images/[\w ./-]+\.(?:png|jpe?g|webp))\)", source, re.I)
    image = None
    if photo and ".." not in photo.group(1).split("/"):
        branch = quote(repo["default_branch"], safe="/")
        image = f"https://raw.githubusercontent.com/{OWNER}/{name}/{branch}/{quote(photo.group(1))}"
    return title, image, release


def uploaded_files(release):
    return [asset for asset in release["assets"]
            if asset["state"] == "uploaded" and asset["size"] > 0]


def channel(release):
    """Use the publisher's tag or title, including compact tags like v0.9.0beta."""
    label = release["tag_name"] + " " + (release.get("name") or "")
    if re.search(r"(?<![a-z])alpha(?![a-z])", label, re.I):
        return "Alpha"
    if re.search(r"(?<![a-z])beta(?![a-z])", label, re.I):
        return "Beta"
    return "Vorabversion" if release["prerelease"] else ""


def releases(name):
    pages = api(f"repos/{OWNER}/{name}/releases?per_page=100", pages=True)
    return [release for page in pages for release in page if not release["draft"]]


def download_count(name, history):
    # A release can move between pages while new versions are published.
    counts = {}
    for release in history:
        if channel(release) == "Alpha":
            continue
        for asset in uploaded_files(release):
            if asset["name"] == name + ".zip":
                counts[asset["id"]] = asset["download_count"]
    return sum(counts.values()) if counts else None


def release_data(name, release):
    if not release or release["draft"] or channel(release) == "Alpha":
        return {}
    base = f"https://github.com/{OWNER}/{name}/releases"
    tag = release["tag_name"]
    encoded = quote(tag, safe="")
    data = {"tag": tag, "release": f"{base}/tag/{encoded}"}
    if channel(release):
        data["channel"] = channel(release)
    if release.get("published_at"):
        data["date"] = date.fromisoformat(release["published_at"][:10]).strftime("%d.%m.%Y")
    files = {a["name"]: a["size"] for a in uploaded_files(release)}
    package = name + ".zip"
    if package not in files:
        return data
    url = f"{base}/download/{encoded}"
    data["zip"] = f"{url}/{package}"
    data["size"] = f"{files[package] / 1_000_000:.1f}".replace(".", ",") + " MB"
    manuals = [f for f in files if f.lower().endswith(".pdf")]
    if len(manuals) == 1:
        data["pdf"] = f'{url}/{quote(manuals[0], safe="")}'
        asset = next(a for a in uploaded_files(release) if a["name"] == manuals[0])
        data["digest"] = asset.get("digest")
    return data


def downloads(data):
    if not data:
        return "In Entwicklung"
    version = f'<a href="{data["release"]}">{html.escape(data["tag"])}</a>'
    if data.get("channel"):
        version = f'<strong>{data["channel"]}</strong> · {version}'
    if "zip" not in data:
        return version + "<br>Mod-ZIP ausstehend"
    size = data["size"].replace(" ", "&nbsp;")
    links = [f'<a href="{data["zip"]}"><strong>Mod-ZIP</strong></a> ({size})']
    if "pdf" in data:
        links.append(f'<a href="{data["pdf"]}">Handbuch (PDF)</a>')
    links.append(version)
    if data.get("channel"):
        links.insert(0, links.pop())
    return "<br>".join(links)


def collect(mods):
    entries = []
    for name, repo in mods.items():
        title, image, release = details(repo)
        history = releases(name)
        if not release and history and all(channel(r) == "Alpha" for r in history):
            continue
        files = release_data(name, release)
        # Keep GitHub Latest as the default. Also show the newest playable
        # preview until a later stable release supersedes it.
        since = (release or {}).get("published_at") or ""
        previews = [r for r in history if channel(r) not in ("", "Alpha")
                    and (r.get("published_at") or "") > since
                    and any(a["name"] == name + ".zip" for a in uploaded_files(r))]
        preview = release_data(name, max(previews, key=lambda r: r["published_at"], default=None))
        entries.append({
            "name": name, "title": title, "image": image,
            "branch": repo["default_branch"], "topics": repo.get("topics", []),
            "description": NOTES.get(name) or repo.get("description") or "",
            "repo": f"https://github.com/{OWNER}/{name}",
            "files": files or preview, "preview": preview if files else {},
            "count": download_count(name, history),
        })
    return entries


def render(entries):
    rows = []
    for entry in entries:
        image, count = entry["image"], entry["count"]
        links = downloads(entry["files"])
        if entry.get("preview"):
            links += "<br><br>" + downloads(entry["preview"])
        if count is not None:
            number = f"{count:,}".replace(",", ".")
            label = "Download" if count == 1 else "Downloads"
            links += f"<br><strong>{number}&nbsp;{label}</strong>"
        description, url = entry["description"], entry["repo"]
        title = html.escape(entry["title"])
        preview = f'<a href="{url}"><img width="220" src="{image}" alt="{title}"></a>' if image else ""
        row = (f'<tr>\n<td width="220">{preview}</td>\n'
               f'<td><a href="{url}"><strong>{title}</strong></a><br>{html.escape(description)}</td>\n'
               f'<td width="170">{links}</td>\n</tr>')
        rows.append((title.casefold().removeprefix("lizard "), row))
    table = "\n".join(row for _, row in sorted(rows))
    return f"""# R3D · Mods für Farming Simulator 25

[Zum Fuhrpark von R3D42](https://ls25.r3d42.eu/)

Hier findest du meine LS25-Mods für PC und Mac. Ein Klick auf das Bild oder den Namen öffnet die ausführliche Beschreibung mit weiteren Bildern.

<table>
<thead><tr><th>Vorschau</th><th>Mod</th><th>Download</th></tr></thead>
<tbody>
{table}
</tbody>
</table>

Die Zahlen zeigen, wie oft die jeweilige Mod-ZIP über alle gelisteten Versionen einschließlich früherer Releases heruntergeladen wurde. Sie werden stündlich aktualisiert.

## So installierst du einen Mod

1. Lade die **Mod-ZIP** aus der Tabelle herunter und beende das Spiel.
2. Lege die ZIP **ungeöffnet** in den Ordner `mods` deines LS25-Profils. Ersetze eine ältere Version derselben Datei.
3. Aktiviere den Mod bei der Auswahl deines Spielstands.

Für Fragen und Fehlerberichte öffne bitte ein Issue im jeweiligen Mod-Repository. Gib dabei die Version aus der Tabelle an.

[Alle Mod-Repos](https://github.com/search?q=user%3A{OWNER}+topic%3Ar3d-fs25-mods&type=repositories) · [So aktualisiert sich die Übersicht](AUTOMATIK.md)
"""


if __name__ == "__main__":
    if sys.argv[1:] == ["--publish"]:
        publish(discover())
    elif sys.argv[1:] in ([], ["--site"]):
        entries = collect(discover())
        if sys.argv[1:]:
            from website import build
            build(entries, ROOT / "_site")
        (ROOT / "README.md").write_text(render(entries), encoding="utf-8")
    else:
        sys.exit("Aufruf: python3 catalog.py [--publish | --site]")
