# Einen Mod aufnehmen

Ein öffentliches, eigenes Repository unter `r3d42-git` mit dem Präfix `FS25_` genügt. Die Übersicht berücksichtigt auch Mods ohne Topics. Private, archivierte und deaktivierte Repos sowie Forks bleiben außen vor.

## Beim Veröffentlichen

Nach dem Upload der Release-Dateien im lokalen Klon dieser Übersicht ausführen. Dafür werden Python ab 3.9 und eine aktuelle GitHub CLI mit Anmeldung als `r3d42-git` benötigt.

```sh
./aktualisieren
```

Der Befehl ergänzt bei allen passenden Mods die fehlenden Topics `fs25`, `ls25`, `farming-simulator-25` und `r3d-fs25-mods`. Vorhandene Topics bleiben erhalten. Anschließend startet er die [Aktualisierung auf GitHub](https://github.com/r3d42-git/R3D-FS25-Mods/actions/workflows/catalog.yml). Der Lauf aktualisiert die Online-Übersicht. Mit `git pull --ff-only` lässt sich danach die lokale Kopie nachziehen.

## Was automatisch erscheint

- Der Titel stammt aus der ersten Überschrift mit `#` in der README. Ohne Überschrift dient der Repo-Name ohne Präfix als Titel.
- Die Vorschau verwendet das erste Markdown-Bild wie `![Mein Mod](docs/images/Mod.png)` im Standardbranch. Unterstützt werden PNG, JPEG und WebP.
- Neue Mods übernehmen den Beschreibungstext aus dem GitHub-Feld **About**. Kürzere Texte lassen sich optional in `NOTES` in `catalog.py` hinterlegen.
- Maßgeblich ist das neueste von GitHub als **Latest** geführte stabile Release. Die spielbare ZIP muss wie das Repo heißen, etwa `FS25_Beispiel.zip`. Genau eine PDF-Datei im Release erscheint als Handbuch. Ohne passende ZIP bleibt der Eintrag ohne Download.
- Die README wird vollständig generiert. Für Änderungen am Aufbau bearbeite `catalog.py`. Mit `python3 catalog.py` lässt sich die Übersicht lokal erzeugen. Die Tests laufen offline mit `python3 -m unittest -v`.

## Downloadzahlen

Bei jedem Lauf summiert die Übersicht pro Mod den GitHub-Zähler `download_count` für alle noch verfügbaren, vollständig hochgeladenen Dateien namens `<Repositoryname>.zip` in stabilen Releases. Der Downloadlink führt weiterhin nur zur aktuellen Version. Handbücher, Prüfsummen, andere Archive, Entwürfe und Vorabversionen zählen nicht mit.

Ein Mod mit veröffentlichter ZIP beginnt bei **0 Downloads**. Ohne veröffentlichte ZIP bleibt der Zähler ausgeblendet. Mehrere Downloads derselben Person und Testdownloads können mitzählen. Wenn eine Datei gelöscht oder ersetzt wird, kann die Summe sinken.

## Zeitplan und Rechte

GitHub Actions prüft stündlich zur Minute 17 und schreibt nur bei Änderungen in dieses Repository. Der Zeitplan kann sich bei hoher Auslastung verzögern. Über **Actions → Mod-Übersicht aktualisieren → Run workflow** lässt sich der Lauf auch manuell starten.

Nach [60 Tagen ohne Repo-Aktivität](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) kann GitHub den Zeitplan pausieren. Der lokale Befehl aktiviert einen wegen Inaktivität pausierten Workflow wieder. Eine bewusst manuell eingerichtete Pause bleibt bestehen.

Das [Workflow-Token](https://docs.github.com/en/actions/concepts/security/github_token) gilt für das Übersichtsrepo. Die Schreibrechte für die Topics stammen ausschließlich aus der lokalen GitHub-Anmeldung.
