# Nachtwache einrichten – Anleitung für Einsteiger

Nachtwache zeigt Ihnen, was Ihre lokale KI gerade tut: wie schnell sie schreibt, wie stark die Grafikkarte arbeitet
und – wenn Sie eine haben – welche Aufträge in der Warteschlange stehen. Nachtwache verändert dabei nichts, sie liest nur mit.

Diese Anleitung setzt voraus, dass Sie **Ollama** benutzen (https://ollama.com) und schon ein Modell geladen haben.
Sie brauchen keine Programmierkenntnisse, nur das Programm **Terminal** (auf dem Mac unter Programme → Dienstprogramme).

Nachtwache besteht aus drei Teilen:

| Teil | Aufgabe |
|---|---|
| **Sammler** | läuft dort, wo Ollama läuft, und schreibt alle 5 Sekunden eine kleine Datei mit den Messwerten |
| **Dashboard** | zeigt die Messwerte im Browser unter `http://127.0.0.1:8787/` |
| **Mac-App** | zeigt die Anzeige in einem eigenen Fenster und das Wichtigste oben in der Menüleiste |

Suchen Sie sich unten den Fall aus, der zu Ihnen passt.

---

## Fall A: Ollama läuft auf demselben Mac (der einfachste Fall)

1. Laden Sie auf https://github.com/DGi-Solutions/nachtwache/releases die neueste Datei
   `nachtwache-<Version>-macos.zip` herunter und entpacken Sie sie mit einem Doppelklick.
2. Öffnen Sie das Terminal, wechseln Sie in den entpackten Ordner und starten Sie die Einrichtung:

   ```bash
   cd ~/Downloads/nachtwache-*-macos
   ./install.sh --ollama
   ```

3. Öffnen Sie `http://127.0.0.1:8787/` im Browser. Nach etwa 10 Sekunden erscheinen die ersten Werte.
   Schicken Sie Ollama eine Frage – das Tempo (Token pro Sekunde) erscheint, während die Antwort geschrieben wird.

Das war es. Sammler, Dashboard und die Anzeige in der Menüleiste starten ab jetzt automatisch, wenn Sie sich anmelden.

**Was auf dem Mac fehlt:** Temperatur, Stromverbrauch und Lüfter der Grafikkarte zeigt macOS ohne Administratorrechte
nicht an. Diese Felder bleiben leer; Auslastung und Speicher der Grafikkarte sind zu sehen.

---

## Fall B: Ollama läuft auf einem Linux-Rechner mit NVIDIA-Grafikkarte

Hier läuft der Sammler auf dem Linux-Rechner, das Dashboard auf Ihrem Mac. Der Mac holt die Messwerte über eine
verschlüsselte SSH-Verbindung ab.

**Auf dem Linux-Rechner:**

1. Nachtwache herunterladen:

   ```bash
   git clone https://github.com/DGi-Solutions/nachtwache.git ~/nachtwache
   ```

2. Ausprobieren – der Befehl gibt einmal alle Messwerte aus:

   ```bash
   python3 ~/nachtwache/sammler.py --einmal
   ```

   Steht dort bei `"ollama"` der Wert `"active"` und bei `"gpu"` eine Temperatur, ist alles bereit.
3. Den Sammler dauerhaft starten:

   ```bash
   mkdir -p ~/.config/systemd/user
   cp ~/nachtwache/systemd/nachtwache-sammler.service.example ~/.config/systemd/user/nachtwache-sammler.service
   systemctl --user daemon-reload
   systemctl --user enable --now nachtwache-sammler
   sudo loginctl enable-linger "$USER"     # läuft dann auch, wenn Sie nicht angemeldet sind
   ```

   Für die Tempo-Werte muss Ihr Benutzer das Ollama-Protokoll lesen dürfen: `sudo usermod -aG systemd-journal "$USER"`
   (danach einmal ab- und wieder anmelden).

**Auf dem Mac:**

4. Installieren Sie Nachtwache wie in Fall A, aber ohne `--ollama`: `./install.sh`
5. Öffnen Sie die Datei `~/.local/share/nachtwache/config.json` mit TextEdit und tragen Sie ein:
   - bei `"quelle"`: `"ssh"`
   - bei `"ssh"` → `"host"`: den Namen oder die Adresse des Linux-Rechners (so, wie Sie sich sonst mit `ssh` verbinden)
   - bei `"pfade"` → `"status_json"`: `/home/<Benutzername>/.local/share/nachtwache/sammler/status.json`
6. Verbinden Sie sich einmal von Hand mit `ssh <host>`, damit der Mac den Rechner kennt, und starten Sie dann
   Nachtwache neu: `./install.sh` noch einmal ausführen.

---

## Fall C: Sie haben eine eigene Warteschlange mit Aufträgen

Wenn Ihr eigenes Programm Aufträge für die KI in Ordnern ablegt, kann Nachtwache sie anzeigen. Die Ordner und
Dateien müssen dem Format in [datenformat.md](datenformat.md) folgen (Ordner `neu/`, `laeuft/`, `fertig/`,
je Auftrag eine kleine JSON-Datei). Dann geben Sie dem Sammler den Ordner mit:

```bash
python3 sammler.py --warteschlange /pfad/zur/warteschlange --projekte projekt-a,projekt-b
```

und tragen denselben Ordner in `config.json` unter `"pfade"` → `"warteschlange"` ein.

---

## Zusatz: Sicherheitsscans mit OpenHack mitverfolgen (optional)

Nutzen Sie [OpenHack](https://github.com/openhackai/OpenHack), um Ihren Code auf Sicherheitslücken prüfen zu lassen,
kann die Nachtwache solche Scans mitverfolgen. Geben Sie dem Sammler den Ordner an, in dem Sie OpenHack starten
(dort liegt ein versteckter Ordner `.openhack`):

```bash
python3 sammler.py --einmal --openhack ~/mein-projekt
```

Unter `"openhack"` sehen Sie dann den laufenden Scan und die letzten Läufe mit der Zahl der Befunde. In der Anzeige erscheint dazu die Karte „Sicherheitsscans“ (im Dashboard, in der Menüleisten-App und in der iPhone-App); fehlt der Abschnitt, bleibt sie weg. Solange in dem Ordner
noch kein Scan lief, bleiben die Listen leer. Für den Dauerbetrieb:

- **Mac (Fall A):** Installieren Sie mit `./install.sh --ollama --openhack ~/mein-projekt`. Geben Sie die Option auch bei
  jeder späteren Aktualisierung wieder mit an, sonst richtet der Installer den Sammler ohne sie ein.
- **Linux (Fall B):** Hängen Sie `--openhack ~/mein-projekt` hinten an die Zeile `ExecStart=` des Sammler-Dienstes an und
  starten Sie ihn neu (`systemctl --user restart nachtwache-sammler`).

Liegt das Projekt auf dem Mac in „Dokumente“, „Schreibtisch“ oder „Downloads“, fragt macOS beim ersten Zugriff des Dienstes
nach einer Freigabe (oder verweigert sie still); bleiben die Listen leer, erlauben Sie Python unter Systemeinstellungen →
Datenschutz & Sicherheit → Dateien und Ordner, oder legen Sie das Projekt woanders ab.

Der Sammler liest nur; er startet keine Scans und ändert nichts an OpenHack.
Codeausschnitte und Lösungsvorschläge aus den Befunden zeigt die Nachtwache absichtlich nicht – die stehen in OpenHack selbst.

---

## Häufige Fragen

**Das Dashboard zeigt „keine Daten“.** Läuft der Sammler? Prüfen Sie mit `python3 sammler.py --einmal`, ob er Werte
liefert. In Fall B: Klappt `ssh <host>` ohne Passwortabfrage?

**Das Tempo bleibt bei 0.** Das Tempo erscheint nur, während Ollama gerade schreibt. Bleibt es auch dann bei 0,
findet der Sammler das Ollama-Protokoll nicht: auf dem Mac liegt es unter `~/.ollama/logs/server.log`, unter Linux
fehlt meist die Gruppe `systemd-journal` (siehe Fall B). Sie können den Ort auch angeben: `--log /pfad/zur/datei`.

**Läuft Ollama auf einem anderen Port?** Geben Sie ihn an: `python3 sammler.py --ollama http://127.0.0.1:PORT`.

**Wird etwas ins Internet geschickt?** Nein. Sammler und Dashboard arbeiten nur auf Ihren Rechnern; das Dashboard ist
nur auf diesem Mac selbst erreichbar (`127.0.0.1`). Nutzen Sie die iPhone-Kopplung, ist zusätzlich ein verschlüsselter Anschluss
(https) in Ihrem Heimnetz geöffnet (Port ab 8790); er wird erst bei der Kopplung eingerichtet und ist nur lesend.

**Wie entferne ich alles?** Im entpackten Ordner `./uninstall.sh --purge`. Unter Linux zusätzlich
`systemctl --user disable --now nachtwache-sammler` und den Ordner `~/nachtwache` löschen.
