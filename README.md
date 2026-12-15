# Clawbot Dashboard

Ein kleines, rein lesendes Dashboard für lokale KI-Arbeiter („Clawbot“): Es zeigt Auslastung und Temperatur der GPU,
Tokens pro Sekunde, die Warteschlange der Aufträge (wartend, läuft, fertig, Fehler, zurückgestellt) und rechnet aus,
was die lokal erzeugten Tokens zu Claude-API-Listenpreisen gekostet hätten. Dazu gibt es eine Menüleisten-App für macOS.

*English in short: a read-only local web dashboard (Python standard library only, no dependencies) plus a macOS menu-bar
app. It polls a `status.json` and a job-queue folder (over SSH or locally), stores a short history in SQLite and serves
everything on `127.0.0.1`. The UI is in German. Try it without any setup: see "Demo" below.*

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/ueberblick-dunkel.png">
    <img alt="Dashboard mit Kennzahlen, Warteschlange und Diagrammen (Demo-Daten)" src="docs/ueberblick-hell.png" width="900">
  </picture>
</p>

*Die Bilder zeigen die Demo mit erfundenen Daten, in hellem und dunklem Erscheinungsbild.*

## Eigenschaften

- Nur Python 3 und seine Standardbibliothek, keine Abhängigkeiten, kein Build-Schritt.
- Nur lesend: Das Dashboard schreibt nichts auf die Quelle. Es lauscht ausschließlich auf `127.0.0.1`.
- Quelle per SSH (ein Rechner mit dem Sammler) oder lokal (Dateien auf demselben Rechner, z. B. für die Demo).
- Diagramme mit Zeitbereich 30 min bis 7 Tage; der Verlauf wird lokal in SQLite gespeichert (8 Tage).
- Warteschlange mit Reitern, Projektfilter, Suche und Einzelansicht; wieder eingereihte Aufträge gelten nicht als Fehler.
- Laufender Auftrag mit Zeitbalken und, wenn der Arbeiter es meldet, einem zweiten Balken mit seinem **selbst gemeldeten Fortschritt** (Prozent, ungefähre Restdauer, aktueller Schritt); Format in `docs/datenformat.md`.
- „Ersparnis“-Rechnung: Gegenwert der lokalen Tokens zu Listenpreisen (`preise.json`), ausdrücklich keine Barersparnis.
- Menüleisten-App (Swift/AppKit) mit Kurzstatus.

## Demo (ohne eigene Daten)

```bash
python3 demo/erzeuge_demo.py &                                   # erzeugt laufend Testdaten in demo/daten/
CLAWBOT_DASHBOARD_CONFIG=demo/config.demo.json python3 server.py
```

Dann `http://127.0.0.1:8799/` öffnen. Die Demo-Daten sind frei erfunden.

## Installieren (macOS, ohne Administratorrechte)

Laden Sie unter [Releases](https://github.com/DGi-Solutions/clawbot-dashboard/releases) das Archiv
`clawbot-dashboard-<Version>-macos.zip` (Prüfsumme: `.sha256` daneben), entpacken Sie es und führen Sie im Terminal aus:

```bash
./install.sh --demo     # mit Testdaten, sofort sichtbar unter http://127.0.0.1:8787/
./install.sh            # mit eigener Quelle: Einstellungen in ~/.local/share/clawbot-dashboard/config.json anpassen
```

Der Installer legt alles in Ihrem Benutzerordner ab (`~/.local/share/clawbot-dashboard`), richtet Dienste für den
Anmeldezeitpunkt ein (Dashboard, Menüleisten-App, bei `--demo` der Datengenerator) und behält bei einem erneuten Lauf Ihre
`config.json`. Optionen: `--port N`, `--no-menubar`, `--prefix ORDNER`, `--no-launchd`. Entfernen: `./uninstall.sh`
(Einstellungen und Daten bleiben; `--purge` löscht alles).

Die mitgelieferte Menüleisten-App ist **nur „ad hoc“ signiert** (ohne Entwicklerzertifikat, nicht notarisiert) und derzeit
nur für Apple Silicon vorgebaut. Auf Intel-Macs baut der Installer sie aus dem Quelltext, wenn ein Swift-Compiler
(Xcode-Kommandozeilenwerkzeuge) vorhanden ist. Das Release-Archiv selbst bauen: `installer/build-release.sh <Version>`.

## Einrichten (von Hand)

1. `config.example.json` nach `config.json` kopieren und anpassen:
   - `quelle`: `"ssh"` oder `"lokal"`.
   - `ssh.host`, `ssh.key`, `ssh.known_hosts`: Zugang zum Rechner mit dem Sammler. Der Host muss in `known_hosts` stehen
     (es wird mit `StrictHostKeyChecking=yes` verbunden). Ein Schlüssel nur für diesen Zweck ist sinnvoll.
   - `pfade.status_json` und `pfade.warteschlange`: Ort der Status-Datei und der Auftragsordner auf der Quelle.
   - `projekte`: Liste aus `key` und Anzeigename (bis zu sechs Farben); alles andere erscheint als „Sonstige“.
2. `preise.json` prüfen (Modell, Preise je 1 Mio. Token, Wechselkurs, Preis des Abos).
3. Starten: `python3 server.py` und `http://127.0.0.1:8787/` öffnen.
4. Optional als Dienst: `launchd/dashboard.plist.example` (macOS) anpassen und nach `~/Library/LaunchAgents/` legen.

Menüleisten-App bauen (macOS, Swift-Compiler aus den Command Line Tools):

```bash
cd menubar && swiftc -swift-version 5 -O main.swift -o clawbot-menue && ./clawbot-menue
```

Sie liest `http://127.0.0.1:8787/status`; bei anderem Port die Adresse in `main.swift` anpassen.

## Datenformat

Das Dashboard erwartet eine `status.json` und Auftragsdateien in einem festen Format, beschrieben in
[docs/datenformat.md](docs/datenformat.md). Einen passenden Sammler bringt dieses Projekt nicht mit; das Format ist
bewusst einfach gehalten, und `demo/erzeuge_demo.py` zeigt ein vollständiges Beispiel.

## Sicherheit

Schwachstellen bitte privat melden, siehe [SECURITY.md](SECURITY.md); eine erste interne Analyse steht in
[docs/bedrohungsmodell.md](docs/bedrohungsmodell.md). Tests: `python3 -m unittest discover -s tests -v`.


- Das Dashboard bindet nur an `127.0.0.1` und prüft den `Host`-Header (Schutz vor DNS-Rebinding). Wer es im Netz zeigen will, stellt einen Reverse-Proxy mit Anmeldung davor und trägt den Namen unter `erlaubte_hosts` ein.
- `config.json` enthält Zugangsdaten-Pfade und gehört nicht ins Repository (steht in `.gitignore`).
- Die Anzeige reicht Auftragstexte und Antworten (bis 6000 Zeichen) an den Browser durch. Das sind Ihre Daten; denken Sie
  daran, wenn Sie Bildschirmfotos teilen.

## Lizenz

MIT, siehe [LICENSE](LICENSE).
