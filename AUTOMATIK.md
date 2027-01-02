# Einen Mod aufnehmen

Ein öffentliches, eigenes Repository unter `r3d42-git` mit dem Präfix `FS25_` genügt. Die Übersicht berücksichtigt auch Mods ohne Topics. Private, archivierte und deaktivierte Repos sowie Forks bleiben außen vor. Reine Alpha-Repos werden übersprungen.

## Beim Veröffentlichen

Der Autor legt vor der Veröffentlichung die Stufe fest. Stabile Versionen und öffentliche Vorabversionen einschließlich Betas gehören in die Übersicht und den Fuhrpark. Alpha bleibt im Mod-Repo. Bei Vorabversionen den GitHub-Schalter „Pre-release“ setzen und Beta bzw. Alpha im Tag oder Titel kennzeichnen, etwa `v0.9.0beta`. Entwürfe bleiben unsichtbar.

Nach dem Upload der Release-Dateien einer stabilen Version oder öffentlichen Vorabversion außer Alpha im lokalen Klon dieser Übersicht ausführen. Dafür werden Python ab 3.9 und eine aktuelle GitHub CLI mit Anmeldung als `r3d42-git` benötigt.

```sh
./aktualisieren
```

Der Befehl ergänzt bei allen passenden Mods die fehlenden Topics `fs25`, `ls25`, `farming-simulator-25` und `r3d-fs25-mods`. Vorhandene Topics bleiben erhalten. Anschließend startet er die [Aktualisierung auf GitHub](https://github.com/r3d42-git/R3D-FS25-Mods/actions/workflows/catalog.yml). Der Lauf aktualisiert die Online-Übersicht und veröffentlicht die [Website](https://ls25.r3d42.eu/). Prüfe dort im Fuhrpark die Version, die ZIP und das Handbuch des Mods. Mit `git pull --ff-only` lässt sich danach die lokale Kopie nachziehen.

## Was automatisch erscheint

- Der Titel stammt aus der ersten Überschrift mit `#` in der README. Ohne Überschrift dient der Repo-Name ohne Präfix als Titel.
- Die Vorschau verwendet das erste Markdown-Bild wie `![Mein Mod](docs/images/Mod.png)` im Standardbranch. Unterstützt werden PNG, JPEG und WebP.
- Neue Mods übernehmen den Beschreibungstext aus dem GitHub-Feld **About**. Kürzere Texte lassen sich optional in `NOTES` in `catalog.py` hinterlegen.
- Die von GitHub als **Latest** geführte stabile Version bleibt der Hauptdownload. Eine später veröffentlichte Beta oder andere Vorabversion mit passender ZIP erscheint zusätzlich mit eigener Kennzeichnung und eigenem Handbuch. Ohne stabile Version ist die neueste spielbare Vorabversion der Hauptdownload. Alpha wird ignoriert. Die spielbare ZIP muss wie das Repo heißen, etwa `FS25_Beispiel.zip`. Genau eine PDF-Datei im Release erscheint als Handbuch. Ohne passende ZIP bleibt der Eintrag ohne Download.
- Die README wird vollständig generiert. Für Änderungen am Aufbau bearbeite `catalog.py`. Mit `python3 catalog.py` lässt sich die Übersicht lokal erzeugen. Die Tests laufen offline mit `python3 -m unittest -v`.

## Website

Die GitHub Page verwendet dieselben öffentlichen Repos und Release-Dateien wie die README. Ein neues Repo braucht keinen Eintrag im Quellcode. Solange die Mod-ZIP fehlt, zeigt die Detailansicht den Entwicklungsstand und den Link zum Repo. Die Website zeigt Version und Dateigröße. Downloadzahlen stehen nur in der README.

- Die Reihenfolge und Zusatzbilder der ersten fünf Mods sind in `website.py` hinterlegt. Weitere Mods übernehmen den README-Titel, die Beschreibung aus **About** und das erste passende Bild. Ohne Bild dient die Triquetta als Platzhalter.
- Für die Filter erkennt die Seite gängige Fahrzeug- und Anhängernamen. Mit dem optionalen GitHub-Topic `fs25-vehicle` oder `fs25-trailer` lässt sich die Zuordnung vorgeben. Sonstige Mods stehen unter **Weitere**.
- Nach einem Push auf `main` und beim manuellen Start veröffentlicht der Workflow die Seite. Beim stündlichen Lauf vergleicht er den erzeugten Stand mit der Datei `build.txt` auf der Website. Geänderte Downloadzahlen allein lösen keine neue Veröffentlichung aus.
- Für eine lokale Vorschau werden zusätzlich `curl`, `cwebp` (WebP) und `pdftohtml` (Poppler) benötigt. `python3 catalog.py --site` erzeugt die README und den Ausgabeordner `_site` neu. Darin keine eigenen Dateien ablegen. Mit `python3 -m http.server 8000 --bind 127.0.0.1 --directory _site` lässt sich die Seite lokal unter <http://127.0.0.1:8000/> prüfen.
- Nur der Inhalt von `_site` wird als Pages-Artefakt veröffentlicht. Das Layout, die Geschichte und die Triquetta liegen unter `web/`. Die Website lädt die optimierten Bilder vom eigenen Pages-Standort. Zum Aufrufen ist keine GitHub-Anmeldung nötig.

## Handbücher

Bei jedem gelisteten Release mit passender Mod-ZIP und genau einer PDF-Datei erstellt `handbook.py` aus dem veröffentlichten Handbuch einen HTML-Artikel mit Kapiteln, Bildern, Listen und Tabellen. Im Fuhrpark öffnet **Handbuch lesen** den Artikel. **PDF laden** führt zum Original im GitHub-Release. Der Text lässt sich mit **A−** und **A+** anpassen. Logo und Titel bleiben beim Lesen sichtbar.

- Der Befehl `./aktualisieren` und der stündliche Lauf verarbeiten neue und geänderte Handbücher automatisch. Es ist keine zweite Textdatei nötig. Verwende wie bisher ein PDF mit auswählbarem Text und eingebetteten Abbildungen. Am besten funktionieren die R3D-Vorlagen mit Kapitelüberschriften, getrennten Textspalten, Tabellenzeilen und nummerierten Schritten.
- Jedes Handbuch hat eine feste Adresse. Für neue Mods ist das `handbuch/<repo-name-in-kleinbuchstaben>/`. Bei parallel angebotener Vorabversion erhält deren Handbuch den Zusatz `-vorschau` am Ordnernamen. Die fünf ursprünglichen Kurzadressen stehen in `SLUGS` in `website.py`. Ein vorhandener Verweis wie `#seite-2` springt zum zugehörigen Abschnitt. Neue Kapitel sind per Inhaltsverzeichnis direkt verlinkbar.
- Lege das PDF wie bisher im Release und möglichst zusätzlich unter `docs/` im zugehörigen Git-Tag ab. Der Generator bevorzugt diese Kopie bei identischer SHA-256-Prüfsumme. Andernfalls lädt er die veröffentlichte PDF-Datei. Ein Prüfsummenfehler oder eine fehlgeschlagene Konvertierung lässt den bisherigen veröffentlichten Stand bestehen.
- Bei neuen Layouts nach dem Lauf besonders Lesereihenfolge, Tabellen und Bilder prüfen. Reine Scans enthalten keinen extrahierbaren Text. Der Generator führt keine Texterkennung durch. Für einen lokalen Test mit einem neuen Handbuch und einem Update dient `python3 -m unittest -v` mit installiertem Poppler.

## Downloadzahlen

Bei jedem Lauf summiert die Übersicht pro Mod den GitHub-Zähler `download_count` für alle noch verfügbaren, vollständig hochgeladenen Dateien namens `<Repositoryname>.zip` in öffentlichen Releases einschließlich Betas. Handbücher, Prüfsummen, andere Archive, Entwürfe und Alpha-Versionen zählen nicht mit.

Ein Mod mit veröffentlichter ZIP beginnt bei **0 Downloads**. Ohne veröffentlichte ZIP bleibt der Zähler ausgeblendet. Mehrere Downloads derselben Person und Testdownloads können mitzählen. Wenn eine Datei gelöscht oder ersetzt wird, kann die Summe sinken.

## Zeitplan und Rechte

GitHub Actions prüft stündlich zur Minute 17 und schreibt nur bei Änderungen in dieses Repository. Der Zeitplan kann sich bei hoher Auslastung verzögern. Über **Actions → Mod-Übersicht aktualisieren → Run workflow** lässt sich der Lauf auch manuell starten.

Nach [60 Tagen ohne Repo-Aktivität](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) kann GitHub den Zeitplan pausieren. Der lokale Befehl aktiviert einen wegen Inaktivität pausierten Workflow wieder. Eine bewusst manuell eingerichtete Pause bleibt bestehen.

Das [Workflow-Token](https://docs.github.com/en/actions/concepts/security/github_token) gilt für das Übersichtsrepo. Die Schreibrechte für die Topics stammen ausschließlich aus der lokalen GitHub-Anmeldung.
