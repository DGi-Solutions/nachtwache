<p align="center"><img src="docs/logo.svg" width="96" alt="Logo: Nachtwache – Mond, Berge und ein Turm mit Wächter und Fackel"></p>

# Nachtwache

Nachtwache ist ein kleines, rein lesendes Dashboard für lokale KI-Arbeiter (Programme, die Aufträge aus einer Warteschlange mit einem lokalen Modell abarbeiten, etwa über Nacht): Es zeigt Auslastung und Temperatur der GPU,
Tokens pro Sekunde, die Warteschlange der Aufträge (wartend, läuft, fertig, Fehler, zurückgestellt) und rechnet aus,
was die lokal erzeugten Tokens zu Claude-API-Listenpreisen gekostet hätten. Dazu gibt es eine Mac-App mit eigenem Fenster und Kurzanzeige in der Menüleiste.

*English in short: a read-only local web dashboard (Python standard library only, no dependencies) plus a macOS app
(window and menu bar). It polls a `status.json` and a job-queue folder (over SSH or locally), stores a short history in SQLite and serves
everything on `127.0.0.1`. The UI is in German. Try it without any setup: see "Demo" below.*

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/ueberblick-dunkel.jpg">
    <img alt="Dashboard mit Kennzahlen, Warteschlange und Diagrammen (Demo-Daten)" src="docs/ueberblick-hell.jpg" width="900">
  </picture>
</p>

<p align="center"><sub>* Demo mit erfundenen Daten, hier im hellen und im dunklen Erscheinungsbild.</sub></p>

## Eigenschaften

- Nur Python 3 und seine Standardbibliothek, keine Abhängigkeiten, kein Build-Schritt.
- Nur lesend: Das Dashboard schreibt nichts auf die Quelle. Einzige, ausschaltbare Ausnahme: der Knopf „Vorziehen“ (siehe `prioritaet.ausgang` unten) legt eine kleine Anfragedatei in einen lokalen Ordner; die Warteschlange selbst bleibt unberührt. Ebenso ausschaltbar: die Eingabezeile „Neuer Auftrag“ (`eingabe.ausgang`), die nur eine Anfragedatei ablegt. Es lauscht ausschließlich auf `127.0.0.1`.
- Quelle per SSH (ein Rechner mit dem Sammler) oder lokal (Dateien auf demselben Rechner, z. B. für die Demo).
- Kennzahlen zur Grafikkarte (Auslastung, Temperatur, Takt, Speichertakt, belegter Grafikspeicher), zu Prozessor, Systemtemperatur und Leistungsaufnahme, soweit die Quelle sie liefert.
- Diagramme mit Zeitbereich 30 min bis 7 Tage; der Verlauf wird lokal in SQLite gespeichert (8 Tage).
- Warteschlange mit Reitern, Projektfilter, Suche, wählbarer Sortierung (nur in der Anzeige), Anheften einzelner Aufträge und Einzelansicht; wieder eingereihte Aufträge gelten nicht als Fehler.
- Laufender Auftrag mit Zeitbalken und, wenn der Arbeiter es meldet, einem zweiten Balken mit seinem **selbst gemeldeten Fortschritt** (Prozent, ungefähre Restdauer, aktueller Schritt); Format in `docs/datenformat.md`.
- „Ersparnis“-Rechnung: Gegenwert der lokalen Tokens zu Listenpreisen (`preise.json`), ausdrücklich keine Barersparnis. Das Vergleichsmodell wählt man auf der Seite selbst, in der iPhone-App ab Version 1.1.
- Mac-App (in Rust geschrieben, Apple Silicon): eigenes Fenster mit der Anzeige in einstellbarer Größe (⌘ +, ⌘ −, ⌘ 0), Symbol in „Programme“ und im Dock, Kurzstatus in der Menüleiste. Für Intel-Macs gibt es die Menüleisten-App (Swift/AppKit).
- Optional: **Sicherheitsscans mit [OpenHack](https://github.com/openhackai/OpenHack)** mitverfolgen (laufender Scan, letzte Läufe, Befunde nach Schwere) – im Dashboard, in der Menüleisten-App und in der iPhone-App; siehe unten.

**Neu hier?** Die [Anleitung für Einsteiger](docs/einsteiger.md) führt Schritt für Schritt durch die Einrichtung mit Ollama.

## Demo (ohne eigene Daten)

```bash
python3 demo/erzeuge_demo.py &                                   # erzeugt laufend Testdaten in demo/daten/
NACHTWACHE_CONFIG=demo/config.demo.json python3 server.py
```

Dann `http://127.0.0.1:8799/` öffnen. Die Demo-Daten sind frei erfunden.

## Installieren (macOS, ohne Administratorrechte)

Laden Sie unter [Releases](https://github.com/DGi-Solutions/nachtwache/releases) das Archiv
`nachtwache-<Version>-macos.zip` (Prüfsumme: `.sha256` daneben), entpacken Sie es und führen Sie im Terminal aus:

```bash
./install.sh --demo     # mit Testdaten, sofort sichtbar unter http://127.0.0.1:8787/
./install.sh --ollama   # Ollama läuft auf diesem Mac: richtet den Sammler mit ein, keine eigene Quelle nötig (siehe docs/einsteiger.md)
./install.sh            # mit eigener Quelle: Einstellungen in ~/.local/share/nachtwache/config.json anpassen
```

Frühere Stände hießen „Clawbot Dashboard“; der Installer übernimmt eine solche Installation samt Einstellungen und Daten und richtet die Dienste neu ein. Der Name des Arbeiters in der Oberfläche lässt sich in `config.json` (`"arbeiter"`) einstellen.

Der Installer legt die Dateien in Ihrem Benutzerordner ab (`~/.local/share/nachtwache`), die Mac-App in „Programme“, richtet Dienste für den
Anmeldezeitpunkt ein (Dashboard, Kurzanzeige in der Menüleiste, bei `--demo` der Datengenerator, bei `--ollama` der Sammler) und behält bei einem erneuten Lauf Ihre
`config.json`. Optionen: `--port N`, `--no-menubar`, `--prefix ORDNER`, `--no-launchd`. Entfernen: `./uninstall.sh`
(Einstellungen und Daten bleiben; `--purge` entfernt alles, was der Installer angelegt hat, und danach den leeren Ordner).

Die Mac-App und die Menüleisten-App (jeweils `Nachtwache.app`) im Release-Archiv sind mit einer **Developer ID signiert und von Apple notarisiert**
(Hardened Runtime, Ticket angeheftet). Der Installer installiert ein mitgeliefertes Paket nur, wenn es von genau diesem Team (8CNF936D98) signiert ist und Gatekeeper es akzeptiert;
sonst baut er die App aus dem Quelltext. Wer selbst mit eigener Developer ID baut, setzt `NACHTWACHE_TEAM_ID=<Ihre Team-ID>` (leer = Prüfung aus).
Nachprüfen: `spctl -a -vv /Applications/Nachtwache.app` und `codesign -dv --verbose=2 …`. Die Mac-App ist für Apple Silicon vorgebaut, die Menüleisten-App für Apple Silicon und Intel; auf Apple Silicon installiert der Installer die Mac-App. Mit `--build-menubar` baut der Installer stattdessen die Menüleisten-App aus dem
Quelltext (ad hoc signiert), dafür braucht es einen Swift-Compiler (Xcode-Kommandozeilenwerkzeuge).

Das Release-Archiv selbst bauen: `installer/build-release.sh <Version>`. Ohne Angaben wird die App nur ad hoc signiert. Mit
`NACHTWACHE_SIGN_IDENTITY` (Developer-ID-Identität im Schlüsselbund) wird sie signiert, mit zusätzlich `NACHTWACHE_NOTARY_PROFILE`
(Profil von `xcrun notarytool store-credentials`) notarisiert. Beides wird nie im Repository gespeichert.

## iPhone-App und Widgets (optional)
Die **Begleit-App Nachtwache für iPhone** ([im App Store](https://apps.apple.com/app/id6849885343) als „Nachtwache Monitor“, Quelltext in [ios/](ios/README.md)) zeigt unterwegs, ob Ihr Arbeiter richtig arbeitet: Widgets für den Sperrbildschirm und den Home-Bildschirm, in der App dazu dieselben Ansichten wie das Dashboard (Tempo, Grafikkarte, Warteschlange, Aufträge). Dafür bietet Nachtwache zwei kleine Lese-Endpunkte an (`/api/widget` mit nur Zahlen, `/api/app/…` mit der Vollansicht), standardmäßig aus, nur mit Zugriffsschlüssel und nur verschlüsselt (https mit eigenem Zertifikat, in der App fest hinterlegt). Einrichtung am einfachsten per QR-Code („iPhone koppeln …“ in der Menüleiste oder oben rechts auf der Seite): [docs/widget.md](docs/widget.md).

## Einrichten (von Hand)

1. `config.example.json` nach `config.json` kopieren und anpassen:
   - `quelle`: `"ssh"` oder `"lokal"`.
   - `ssh.host`, `ssh.key`, `ssh.known_hosts`: Zugang zum Rechner mit dem Sammler. Der Host muss in `known_hosts` stehen
     (es wird mit `StrictHostKeyChecking=yes` verbunden). Ein Schlüssel nur für diesen Zweck ist sinnvoll.
   - `pfade.status_json` und `pfade.warteschlange`: Ort der Status-Datei und der Auftragsordner auf der Quelle.
   - `projekte`: Liste aus `key` und Anzeigename (bis zu sechs Farben); alles andere erscheint als „Sonstige“.
   - `prioritaet.ausgang` (optional, standardmäßig leer = aus): Ordner für Anfragen „Vorziehen“. Ist er gesetzt, zeigt jeder wartende Auftrag einen Knopf
     „↑ Vorziehen“; ein Klick legt dort `<Auftrags-ID>.json` ab (`id`, `aktion: "vorziehen"`, `gewuenscht`). Ihr Arbeiter oder ein eigenes Skript liest den Ordner und
     entscheidet; verarbeitete Dateien nach `erledigt/` verschieben, dann bleibt der Hinweis „angefragt“ sichtbar. Nachtwache ändert die Warteschlange nie selbst.
   - `luefter_max` (optional): Höchstdrehzahl der Gehäuse- und Prozessorlüfter in U/min, z. B. `{"system": 2000, "prozessor": 1800}`. Dann zeigt jeder Lüfter zur Zahl einen Kreis,
     der sich mit der Drehzahl füllt. Ohne Angabe bleibt es bei der Zahl. Der Grafikkartenlüfter meldet seinen Stand in Prozent und hat den Kreis immer.
   - `eingabe.ausgang` (optional, standardmäßig leer = aus): Ordner für neue Aufträge und Fragen. Ist er gesetzt, erscheint über der Warteschlange die Zeile
     „＋ Neuer Auftrag oder Frage“ (Projekt aus `projekte`, Art „Frage“ oder „Aufgabe“, Text bis 4000 Zeichen, höchstens 10 pro Stunde). Ein Klick auf „Senden“ legt dort
     `e<Datum>-<Uhrzeit>-<Zufall>.json` ab (`id`, `aktion: "neu"`, `projekt`, `typ`, `text`, `gewuenscht`). Ihr Arbeiter oder ein eigenes Skript liest den Ordner, legt den
     Auftrag an und verschiebt die Datei nach `erledigt/`. Nachtwache führt nichts aus und legt selbst keinen Auftrag in Ihrer Warteschlange an.
2. `preise.json` prüfen (Modell, Preise je 1 Mio. Token, Wechselkurs, Preis des Abos).
3. Starten: `python3 server.py` und `http://127.0.0.1:8787/` öffnen.
4. Optional als Dienst: `launchd/dashboard.plist.example` (macOS) anpassen und nach `~/Library/LaunchAgents/` legen.

Mac-App bauen (macOS, Rust mit `cargo`):

```bash
cd mac-app && cargo build --release && ./target/release/nachtwache
```

Menüleisten-App bauen (macOS, Swift-Compiler aus den Command Line Tools):

```bash
cd menubar && swiftc -swift-version 5 -O main.swift -o nachtwache && ./nachtwache
```

Sie liest `http://127.0.0.1:8787/status`; bei anderem Port die Adresse in `main.swift` anpassen.

## Datenformat

Das Dashboard erwartet eine `status.json` und Auftragsdateien in einem festen Format, beschrieben in
[docs/datenformat.md](docs/datenformat.md). `demo/erzeuge_demo.py` zeigt ein vollständiges Beispiel.

## Sammler für Ollama

`sammler.py` erzeugt diese `status.json` für einen Rechner mit **Ollama** (nur Standardbibliothek, nur lesend):
geladenes Modell, Tempo aus dem Ollama-Protokoll (macOS `~/.ollama/logs/server.log`, Linux `journalctl -u ollama`),
Grafikkarte (NVIDIA über `nvidia-smi`, Apple Silicon über `ioreg`, dort ohne Temperatur), Last und Arbeitsspeicher und
optional eine eigene Warteschlange (`--warteschlange ORDNER`).

```bash
python3 sammler.py --einmal      # einmal sammeln und anzeigen
python3 sammler.py              # dauerhaft, schreibt ~/.local/share/nachtwache/sammler/status.json
```

Dienstvorlagen: `launchd/sammler.plist.example` (macOS), `systemd/nachtwache-sammler.service.example` (Linux).
Schritt für Schritt für Einsteiger: [docs/einsteiger.md](docs/einsteiger.md).

## Sicherheitsscans mit OpenHack (optional)

[OpenHack](https://github.com/openhackai/OpenHack) ist ein quelloffenes Werkzeug, das Quellcode mit einem KI-Modell auf
Sicherheitslücken prüft – auf Wunsch auch mit einem lokalen Modell über Ollama. Solche Scans laufen oft lange (bei uns mit
einem lokalen Modell 25–60 Minuten für eine einzelne Datei). Der Sammler kann sie mitverfolgen:

```bash
python3 sammler.py --openhack ~/mein-projekt            # Ordner, in dem OpenHack läuft (enthält .openhack/)
./install.sh --ollama --openhack ~/mein-projekt         # Mac: Sammler-Dienst gleich mit dieser Option einrichten
```

Der Sammler liest dafür nur die Ergebnisdateien, die OpenHack ohnehin schreibt (`.openhack/projects/*/scans/*.json`, und
nur solche, die wie ein OpenHack-Scan aufgebaut sind), folgt keinen symbolischen Links und startet oder steuert OpenHack nicht. In `status.json` erscheint dann ein Abschnitt `openhack` mit

- dem **laufenden Scan**: Projektname, Modell, Phase, Laufzeit, Anfragen, Ein- und Ausgabe-Tokens und dem letzten Schritt,
- den **letzten fünf Läufen**: Ergebnis (vollständig, teilweise, unterbrochen, hängt), Dauer, Tokens, gekürzte Fehlermeldung,
- den **Befunden** je Lauf: Anzahl nach Schwere (kritisch bis Info) und eine kurze Liste mit Titel, Schwere, CWE-Nummer,
  Datei, Zeile und Prüfurteil von OpenHack (bestätigt, unsicher, verworfen). Verworfene Befunde zählen nicht mit.

**Bewusst nicht übernommen** werden Codeausschnitte, Datenflüsse und Abhilfetexte: Befunde sind Schwachstellen, und
`status.json` kann zum Dashboard und zur iPhone-App gelangen. Die Einzelheiten bleiben in den OpenHack-Dateien auf dem
Rechner, auf dem gescannt wurde. Dateipfade außerhalb des gescannten Projekts werden auf den Dateinamen gekürzt.

### Was die Anzeige zeigt

Sobald der Sammler den Abschnitt `openhack` liefert, erscheint er an drei Stellen; ohne den Abschnitt (älterer Sammler oder
Option nicht gesetzt) zeigt sich nichts, auch keine leere Karte.

- **Dashboard:** eine Karte „Sicherheitsscans“. Ein laufender Scan zeigt Projekt, Phase, Laufzeit, Anfragen, Tokens und den
  letzten Schritt. Darunter stehen die letzten Läufe mit Ergebnis, Dauer und den Befunden nach Schwere (immer mit Wort und
  Zahl, nie nur als Farbe). „Befunde anzeigen“ klappt die Liste auf; von OpenHack verworfene Befunde stehen zuletzt,
  gedämpft und durchgestrichen.
- **Menüleisten-App:** solange ein Scan läuft, steht „Scan“ im Titel und eine Menüzeile nennt Projekt und Laufzeit. Hat der
  letzte Lauf kritische oder hohe Befunde, erscheint zusätzlich ein Warnzeichen (⚠︎) mit einer Zeile zum letzten Scan.
- **iPhone-App:** dieselbe Karte in der Übersicht, auch in der Buchansicht des iPhone Duo. Widgets sind dafür nicht nötig.

<p align="center">
  <img alt="Dashboard: Karte Sicherheitsscans, hell (Demo-Daten)" src="docs/sicherheitsscans-hell.jpg" width="420">
  <img alt="Dashboard: Karte Sicherheitsscans, dunkel (Demo-Daten)" src="docs/sicherheitsscans-dunkel.jpg" width="420">
  <img alt="iPhone-App: Sicherheitsscans mit aufgeklappter Befundliste (Demo-Daten)" src="docs/sicherheitsscans-iphone.jpg" width="230">
</p>
<p align="center"><sub>Demo mit erfundenen Daten (<code>demo/erzeuge_demo.py</code> enthält Beispielscans).</sub></p>

Die Anzeige speichert nichts aus den Befunden zusätzlich und gibt nichts weiter; sie zeigt nur die knappen Felder aus
`status.json` (Format in [docs/datenformat.md](docs/datenformat.md#openhack-optional)). Texte werden als Text dargestellt,
nie als Seitenquelltext.

## Sicherheit

Schwachstellen bitte privat melden, siehe [SECURITY.md](SECURITY.md); eine erste interne Analyse steht in
[docs/bedrohungsmodell.md](docs/bedrohungsmodell.md). Tests: `python3 -m unittest discover -s tests -v`.


- Das Dashboard bindet nur an `127.0.0.1` und prüft den `Host`-Header (Schutz vor DNS-Rebinding). Wer es im Netz zeigen will, stellt einen Reverse-Proxy mit Anmeldung davor und trägt den Namen unter `erlaubte_hosts` ein.
- `config.json` enthält Zugangsdaten-Pfade und gehört nicht ins Repository (steht in `.gitignore`).
- Die Anzeige reicht Auftragstexte und Antworten (bis 6000 Zeichen) an den Browser durch. Das sind Ihre Daten; denken Sie
  daran, wenn Sie Bildschirmfotos teilen.

## Lizenz

MIT, siehe [LICENSE](LICENSE).
