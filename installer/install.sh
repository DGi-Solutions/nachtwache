#!/bin/bash
# Clawbot Dashboard – Installer für macOS (ohne Administratorrechte, nur im eigenen Benutzerordner).
#
#   ./install.sh                 installiert Dateien und Dienste; Dashboard startet, sobald config.json angepasst ist
#   ./install.sh --demo          installiert mit Testdaten (sofort sichtbar, keine eigene Quelle nötig)
#   Optionen: --port N (Standard 8787)  --no-menubar  --build-menubar (aus Quelltext bauen statt fertige Datei)
#             --prefix ORDNER  --no-launchd
set -euo pipefail

DEMO=0; PORT=8787; MENUBAR=1; LAUNCHD=1; BUILD_MB=0
PREFIX="${CLAWBOT_PREFIX:-$HOME/.local/share/clawbot-dashboard}"
while [ $# -gt 0 ]; do
  case "$1" in
    --demo) DEMO=1 ;;
    --port) PORT="${2:?--port braucht eine Zahl}"; shift ;;
    --no-menubar) MENUBAR=0 ;;
    --build-menubar) BUILD_MB=1 ;;
    --no-launchd) LAUNCHD=0 ;;
    --prefix) PREFIX="${2:?--prefix braucht einen Ordner}"; shift ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
    *) echo "Unbekannte Option: $1" >&2; exit 2 ;;
  esac
  shift
done
case "$PORT" in ''|*[!0-9]*) echo "Port muss eine Zahl sein." >&2; exit 2 ;; esac
# Zielordner prüfen: absolut, ohne ".." und weder / noch der Benutzerordner noch ein Oberordner davon
case "$PREFIX" in /*) ;; *) echo "--prefix muss ein absoluter Pfad sein." >&2; exit 2 ;; esac
case "$PREFIX" in *"/../"*|*"/.."|*"/./"*|*$'\n'*) echo "--prefix: ungültiger Pfad." >&2; exit 2 ;; esac
while [ "${PREFIX%/}" != "$PREFIX" ]; do PREFIX="${PREFIX%/}"; done
case "$HOME/" in "$PREFIX"/*) echo "--prefix darf nicht der Benutzerordner oder ein Oberordner davon sein." >&2; exit 2 ;; esac

[ "$(uname)" = "Darwin" ] || { echo "Dieser Installer ist für macOS. Unter Linux: python3 server.py (siehe README)." >&2; exit 1; }
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$HERE"; [ -f "$SRC/server.py" ] || SRC="$(dirname "$HERE")"
[ -f "$SRC/server.py" ] || { echo "server.py nicht gefunden (Installer im entpackten Ordner oder im Repository starten)." >&2; exit 1; }

# Python 3.8+ finden (ohne die Installation der Entwicklerwerkzeuge auszulösen)
PY=""
for c in /usr/bin/python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  [ -x "$c" ] || continue
  if [ "$c" = /usr/bin/python3 ] && ! xcode-select -p >/dev/null 2>&1; then continue; fi
  if "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' 2>/dev/null; then PY="$c"; break; fi
done
[ -n "$PY" ] || { echo "Python 3.8 oder neuer fehlt. Installieren Sie die Xcode-Kommandozeilenwerkzeuge (xcode-select --install) oder Python von python.org." >&2; exit 1; }

APP="$PREFIX/app"; LA="$HOME/Library/LaunchAgents"; UID_="$(id -u)"
echo "Installiere nach: $PREFIX (Python: $PY)"
mkdir -p "$APP" "$PREFIX/daten" "$LA"; chmod 700 "$PREFIX/daten"
touch "$PREFIX/.clawbot-dashboard-install"   # Markierung: nur dann entfernt uninstall.sh den Ordner
for f in server.py auftraege.py verlauf.py konfig.py index.html preise.json LICENSE; do
  [ -f "$SRC/$f" ] && install -m 644 "$SRC/$f" "$APP/$f"
done
[ -f "$APP/preise.json" ] || { echo "preise.json fehlt." >&2; exit 1; }
mkdir -p "$APP/demo"; [ -f "$SRC/demo/erzeuge_demo.py" ] && install -m 644 "$SRC/demo/erzeuge_demo.py" "$APP/demo/erzeuge_demo.py"
# bestehende Einstellungen behalten (Update): preise.json neben config.json hat Vorrang vor der mitgelieferten
[ -f "$PREFIX/preise.json" ] || cp "$APP/preise.json" "$PREFIX/preise.json"

CFG="$PREFIX/config.json"; CONFIG_READY=0
if [ ! -f "$CFG" ]; then
  if [ "$DEMO" = 1 ]; then
    "$PY" -I - "$CFG" "$PORT" <<'PYEOF'
import json, sys
json.dump({"port": int(sys.argv[2]), "quelle": "lokal",
           "pfade": {"status_json": "app/demo/daten/status.json", "warteschlange": "app/demo/daten/queue"},
           "projekte": [{"key": "projekt-a", "name": "Projekt A"}, {"key": "projekt-b", "name": "Projekt B"}],
           "datenordner": "daten"}, open(sys.argv[1], "w"), indent=2, ensure_ascii=False)
PYEOF
    CONFIG_READY=1
  elif [ -f "$SRC/config.example.json" ]; then
    "$PY" -I - "$SRC/config.example.json" "$CFG" "$PORT" <<'PYEOF'
import json, sys
d = json.load(open(sys.argv[1])); d["port"] = int(sys.argv[3]); d["datenordner"] = "daten"
json.dump(d, open(sys.argv[2], "w"), indent=2, ensure_ascii=False)
PYEOF
  fi
  chmod 600 "$CFG"
else
  CONFIG_READY=1; echo "Bestehende config.json bleibt unverändert."
fi

# Menüleisten-App: fertige Datei aus dem Release, sonst aus dem Quelltext bauen
MB=0
if [ "$MENUBAR" = 1 ]; then
  mkdir -p "$PREFIX/menubar"
  if [ "$BUILD_MB" = 0 ] && [ -f "$SRC/menubar/clawbot-menue" ] && lipo -archs "$SRC/menubar/clawbot-menue" 2>/dev/null | grep -qw "$(uname -m)"; then
    install -m 755 "$SRC/menubar/clawbot-menue" "$PREFIX/menubar/clawbot-menue"; MB=1
  elif [ -f "$SRC/menubar/main.swift" ] && command -v swiftc >/dev/null 2>&1; then
    echo "Baue Menüleisten-App …"
    (cd "$SRC/menubar" && swiftc -swift-version 5 -O main.swift -o "$PREFIX/menubar/clawbot-menue") && MB=1 || echo "Hinweis: Menüleisten-App konnte nicht gebaut werden (übersprungen)."
  else
    echo "Hinweis: keine Menüleisten-App gefunden und kein Swift-Compiler vorhanden (übersprungen)."
  fi
fi
# Aus dem Internet geladene Dateien tragen eine Quarantäne-Markierung; sie wird nur von den installierten Programmdateien
# entfernt (nicht vom ganzen Zielordner). Die Echtheit der fertigen Menüleisten-App stützt sich auf die Prüfsumme des Releases
# (shasum -a 256 -c ...sha256); wer ihr nicht traut, nutzt --build-menubar.
xattr -dr com.apple.quarantine "$APP" 2>/dev/null || true
[ -f "$PREFIX/menubar/clawbot-menue" ] && xattr -d com.apple.quarantine "$PREFIX/menubar/clawbot-menue" 2>/dev/null || true

plist() { # Label, Programm und Argumente; geschrieben mit plistlib (maskiert Sonderzeichen korrekt)
  local label="$1"; shift
  "$PY" -I - "$LA/$label.plist" "$label" "$CFG" "$PORT" "$APP" "$PREFIX/daten/$label.err" "$@" <<'PYEOF'
import plistlib, sys
pfad, label, cfg, port, app, err, *args = sys.argv[1:]
d = {"Label": label, "ProgramArguments": args, "WorkingDirectory": app, "RunAtLoad": True, "KeepAlive": True,
     "ProcessType": "Background", "StandardErrorPath": err,
     "EnvironmentVariables": {"CLAWBOT_DASHBOARD_CONFIG": cfg, "CLAWBOT_PORT": port}}
with open(pfad, "wb") as f:
    plistlib.dump(d, f)
PYEOF
}

if [ "$LAUNCHD" = 1 ]; then
  plist local.clawbot-dashboard "$PY" -I "$APP/server.py"
  [ "$DEMO" = 1 ] && plist local.clawbot-demo "$PY" -I "$APP/demo/erzeuge_demo.py"
  [ "$MB" = 1 ] && plist local.clawbot-menue "$PREFIX/menubar/clawbot-menue"
  if [ "$CONFIG_READY" = 1 ]; then
    for l in local.clawbot-demo local.clawbot-dashboard local.clawbot-menue; do
      [ -f "$LA/$l.plist" ] || continue
      launchctl bootout "gui/$UID_/$l" 2>/dev/null || true
      # bootout arbeitet asynchron: erst warten, bis der Dienst wirklich weg ist, sonst scheitert bootstrap mit "Input/output error"
      for _ in 1 2 3 4 5 6 7 8 9 10; do launchctl print "gui/$UID_/$l" >/dev/null 2>&1 || break; sleep 0.5; done
      ok=0; for _ in 1 2 3 4 5; do launchctl bootstrap "gui/$UID_" "$LA/$l.plist" 2>/dev/null && { ok=1; break; }; sleep 1; done
      [ "$ok" = 1 ] || echo "Dienst $l konnte nicht gestartet werden; von Hand: launchctl bootstrap gui/$UID_ $LA/$l.plist" >&2
    done
    echo "Fertig. Dashboard: http://127.0.0.1:$PORT/"
  else
    echo "Fertig – aber noch nicht gestartet: Bitte zuerst $CFG anpassen (Quelle, Pfade, Projekte), dann:"
    echo "  launchctl bootstrap gui/$UID_ $LA/local.clawbot-dashboard.plist"
    [ "$MB" = 1 ] && echo "  launchctl bootstrap gui/$UID_ $LA/local.clawbot-menue.plist"
  fi
else
  echo "Dateien installiert (ohne Dienste). Start von Hand: CLAWBOT_DASHBOARD_CONFIG=$CFG $PY $APP/server.py"
fi
echo "Entfernen: $(basename "$0" | sed 's/install/uninstall/') (im selben Ordner) oder uninstall.sh --prefix $PREFIX"
