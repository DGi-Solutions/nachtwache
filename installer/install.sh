#!/bin/bash
# Nachtwache – Installer für macOS (ohne Administratorrechte, nur im eigenen Benutzerordner).
#
#   ./install.sh                 installiert Dateien und Dienste; Dashboard startet, sobald config.json angepasst ist
#   ./install.sh --demo          installiert mit Testdaten (sofort sichtbar, keine eigene Quelle nötig)
#   ./install.sh --ollama        richtet zusätzlich den Sammler ein: Ollama läuft auf diesem Mac, keine eigene Quelle nötig
#   Optionen: --port N (Standard 8787)  --no-menubar  --build-menubar (aus Quelltext bauen statt fertige Datei)
#             --prefix ORDNER  --no-launchd  --openhack ORDNER (mit --ollama: OpenHack-Scans in diesem Ordner mitverfolgen)
set -euo pipefail

DEMO=0; OLLAMA=0; PORT=8787; MENUBAR=1; LAUNCHD=1; BUILD_MB=0; OPENHACK=""
PREFIX="${NACHTWACHE_PREFIX:-${CLAWBOT_PREFIX:-$HOME/.local/share/nachtwache}}"
while [ $# -gt 0 ]; do
  case "$1" in
    --demo) DEMO=1 ;;
    --ollama) OLLAMA=1 ;;
    --openhack) OPENHACK="${2:?--openhack braucht einen Ordner}"; shift ;;
    --port) PORT="${2:?--port braucht eine Zahl}"; shift ;;
    --no-menubar) MENUBAR=0 ;;
    --build-menubar) BUILD_MB=1 ;;
    --no-launchd) LAUNCHD=0 ;;
    --prefix) PREFIX="${2:?--prefix braucht einen Ordner}"; shift ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) echo "Unbekannte Option: $1" >&2; exit 2 ;;
  esac
  shift
done
[ "$DEMO$OLLAMA" != 11 ] || { echo "--demo und --ollama schließen sich aus." >&2; exit 2; }
if [ -n "$OPENHACK" ]; then
  [ "$OLLAMA" = 1 ] || { echo "--openhack geht nur zusammen mit --ollama (es erweitert den Sammler)." >&2; exit 2; }
  OPENHACK="$(CDPATH= cd -- "$OPENHACK" 2>/dev/null && pwd -P)" || { echo "--openhack: Ordner nicht gefunden." >&2; exit 2; }
fi
case "$PORT" in ''|*[!0-9]*) echo "Port muss eine Zahl sein." >&2; exit 2 ;; esac
# Zielordner prüfen: absolut, ohne ".." und weder / noch der Benutzerordner noch ein Oberordner davon
case "$PREFIX" in /*) ;; *) echo "--prefix muss ein absoluter Pfad sein." >&2; exit 2 ;; esac
case "$PREFIX" in *"/../"*|*"/.."|*"/./"*|*$'\n'*) echo "--prefix: ungültiger Pfad." >&2; exit 2 ;; esac
while [ "${PREFIX%/}" != "$PREFIX" ]; do PREFIX="${PREFIX%/}"; done
# Zielordner physisch auflösen (Symlinks) und ohne Beachtung der Groß-/Kleinschreibung vergleichen (APFS):
# weder "/" noch der Benutzerordner noch ein Oberordner davon.
pfad_aufloesen() {
  local d="$1" rest=""
  while [ ! -d "$d" ] && [ "$d" != "/" ]; do rest="/$(basename "$d")$rest"; d="$(dirname "$d")"; done
  printf '%s%s' "$(cd -P "$d" && pwd -P)" "$rest" | tr '[:upper:]' '[:lower:]'
}
pfad_pruefen() {
  local p h; p="$(pfad_aufloesen "$1")"; h="$(pfad_aufloesen "$HOME")"
  p="${p%/}"; [ -n "$p" ] || { echo "--prefix darf nicht / sein." >&2; exit 2; }
  case "$h/" in "$p"/*) echo "--prefix darf nicht der Benutzerordner oder ein Oberordner davon sein." >&2; exit 2 ;; esac
}
pfad_pruefen "$PREFIX"

# --- Übernahme früherer Stände (bis 0.1.x hieß das Programm "Clawbot Dashboard") ---
LEGACY_PREFIX="$HOME/.local/share/clawbot-dashboard"
LEGACY_LABELS="local.clawbot-dashboard local.clawbot-menue local.clawbot-demo"
alte_dienste_entfernen() {   # Dienste mit den alten Namen nur entfernen, wenn ihr Arbeitsordner exakt zu diesem Ordner gehört
  local dir="$1" l wd
  for l in $LEGACY_LABELS; do
    wd="$(/usr/bin/plutil -extract WorkingDirectory raw -o - "$HOME/Library/LaunchAgents/$l.plist" 2>/dev/null || true)"
    if [ "$wd" = "$dir/app" ]; then launchctl bootout "gui/$(id -u)/$l" 2>/dev/null || true; rm -f "$HOME/Library/LaunchAgents/$l.plist"; fi
  done
}
if [ "$PREFIX" = "$HOME/.local/share/nachtwache" ] && [ ! -e "$PREFIX" ] && [ -f "$LEGACY_PREFIX/.clawbot-dashboard-install" ]; then
  echo "Übernehme die bisherige Installation (clawbot-dashboard → nachtwache) …"
  alte_dienste_entfernen "$LEGACY_PREFIX"
  mkdir -p "$(dirname "$PREFIX")"; mv "$LEGACY_PREFIX" "$PREFIX"
  MIGRIERT=1
fi
[ -f "$PREFIX/.clawbot-dashboard-install" ] && mv "$PREFIX/.clawbot-dashboard-install" "$PREFIX/.nachtwache-install"
# Nur in einen neuen oder leeren Ordner installieren (oder in einen früheren Installationsordner mit Markierung):
# sonst würde ein späteres "uninstall --purge" fremde Dateien im gewählten Ordner betreffen.
if [ -d "$PREFIX" ] && [ ! -f "$PREFIX/.nachtwache-install" ] && [ -n "$(ls -A "$PREFIX" 2>/dev/null)" ]; then
  echo "$PREFIX ist nicht leer und stammt nicht von diesem Installer. Bitte einen neuen oder leeren Ordner wählen (z. B. --prefix \"$PREFIX/nachtwache\")." >&2; exit 2
fi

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
touch "$PREFIX/.nachtwache-install"   # Markierung: nur dann entfernt uninstall.sh den Ordner
for f in server.py auftraege.py verlauf.py konfig.py kopplung.py qr.py tls.py widget.py widget_token.py sammler.py openhack.py index.html preise.json LICENSE; do
  [ -f "$SRC/$f" ] && install -m 644 "$SRC/$f" "$APP/$f"
done
[ -f "$APP/preise.json" ] || { echo "preise.json fehlt." >&2; exit 1; }
mkdir -p "$APP/demo"; [ -f "$SRC/demo/erzeuge_demo.py" ] && install -m 644 "$SRC/demo/erzeuge_demo.py" "$APP/demo/erzeuge_demo.py"
# bestehende Einstellungen behalten (Update): preise.json neben config.json hat Vorrang vor der mitgelieferten
[ -f "$PREFIX/preise.json" ] || cp "$APP/preise.json" "$PREFIX/preise.json"

# Nach der Übernahme: absolute Pfade der config.json, die in den alten Ordner zeigen, auf den neuen Ordner umstellen
if [ "${MIGRIERT:-0}" = 1 ] && [ -f "$PREFIX/config.json" ]; then
  "$PY" -I - "$PREFIX/config.json" "$LEGACY_PREFIX" "$PREFIX" "$HOME" <<'PYEOF'
import json, os, sys
p, alt, neu, home = sys.argv[1:5]
alte = [alt]
if alt.startswith(home + "/"):
    alte.append("~" + alt[len(home):])
def ersetze(x):
    if isinstance(x, str):
        for a in alte:
            if x == a or x.startswith(a + "/"):
                return neu + x[len(a):]
        return x
    if isinstance(x, list):
        return [ersetze(v) for v in x]
    if isinstance(x, dict):
        return {k: ersetze(v) for k, v in x.items()}
    return x
try:
    d = json.load(open(p))
except Exception:
    sys.exit(0)
n = ersetze(d)
if n != d:
    json.dump(n, open(p, "w"), indent=2, ensure_ascii=False)
    os.chmod(p, 0o600)
    print("Pfade in config.json zeigen jetzt auf den neuen Ordner.")
PYEOF
fi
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
  elif [ "$OLLAMA" = 1 ]; then
    # Ollama auf diesem Mac: Quelle "lokal" mit der Datei des Sammlers und einer leeren Warteschlange (relative Pfade: gelten auch bei --prefix)
    mkdir -p "$PREFIX/sammler/warteschlange/neu" "$PREFIX/sammler/warteschlange/laeuft" "$PREFIX/sammler/warteschlange/fertig"
    "$PY" -I - "$CFG" "$PORT" <<'PYEOF'
import json, sys
json.dump({"port": int(sys.argv[2]), "quelle": "lokal", "arbeiter": "Ollama",
           "pfade": {"status_json": "sammler/status.json", "warteschlange": "sammler/warteschlange"},
           "projekte": [], "datenordner": "daten"}, open(sys.argv[1], "w"), indent=2, ensure_ascii=False)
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
  [ "$OLLAMA" = 1 ] && echo "Hinweis: Für den Sammler muss in config.json quelle \"lokal\" und pfade.status_json = $PREFIX/sammler/status.json stehen."
fi

# Menüleisten-App (App-Paket): fertiges, signiertes Paket aus dem Release, sonst aus dem Quelltext bauen
MB=0; MBAPP="$PREFIX/menubar/Nachtwache.app"; MBEXE="$MBAPP/Contents/MacOS/nachtwache"
VERSION_TXT="$(cat "$SRC/VERSION" 2>/dev/null || echo dev)"
# Das mitgelieferte Paket wird nur installiert, wenn es mit einer Developer ID dieses Teams signiert ist und Gatekeeper es
# akzeptiert (sonst würde ein verändertes Archiv still installiert). Eigene Builds: NACHTWACHE_TEAM_ID=IHRE_TEAM_ID setzen,
# oder NACHTWACHE_TEAM_ID= (leer), um die Prüfung bewusst auszuschalten.
TEAM="${NACHTWACHE_TEAM_ID-8CNF936D98}"
case "$TEAM" in *[!A-Z0-9]*) echo "NACHTWACHE_TEAM_ID darf nur Großbuchstaben und Ziffern enthalten." >&2; exit 2 ;; esac
app_signatur_ok() {   # $1 = App-Paket
  [ -z "$TEAM" ] && return 0
  codesign --verify --deep --strict -R="anchor apple generic and certificate leaf[field.1.2.840.113635.100.6.1.13] exists and certificate leaf[subject.OU] = \"$TEAM\"" "$1" >/dev/null 2>&1 \
    && spctl -a -t exec "$1" >/dev/null 2>&1
}
# Fenster-App (Apple Silicon): aus dem Release, nur mit gültiger Signatur. Sonst die Menüleisten-App wie bisher.
FENSTER=0; FAPP_SRC="$SRC/mac-app/Nachtwache.app"
if [ "$MENUBAR" = 1 ] && [ "$BUILD_MB" = 0 ] && [ "$(uname -m)" = arm64 ] && [ -d "$FAPP_SRC" ]; then
  if app_signatur_ok "$FAPP_SRC"; then FENSTER=1
  else echo "Hinweis: Die mitgelieferte Fenster-App trägt keine gültige Signatur des erwarteten Teams ($TEAM) und wird nicht installiert." >&2; fi
fi
ist_nachtwache() { [ "$(/usr/bin/plutil -extract CFBundleIdentifier raw -o - "$1/Contents/Info.plist" 2>/dev/null)" = de.dgi-solutions.nachtwache ]; }
if [ "$FENSTER" = 1 ]; then
  ZIEL="$PREFIX/menubar/Nachtwache.app"
  # nach „Programme“ nur bei der normalen Installation; eigene Zielordner und --no-launchd bleiben in sich geschlossen
  if [ "$LAUNCHD" = 1 ] && [ "$PREFIX" = "$HOME/.local/share/nachtwache" ]; then
    for ordner in /Applications "$HOME/Applications"; do
      mkdir -p "$ordner" 2>/dev/null || true
      [ -w "$ordner" ] || continue
      if [ -e "$ordner/Nachtwache.app" ] && ! ist_nachtwache "$ordner/Nachtwache.app"; then continue; fi
      ZIEL="$ordner/Nachtwache.app"; break
    done
  fi
  mkdir -p "$(dirname "$ZIEL")"
  rm -rf "$ZIEL"; /usr/bin/ditto "$FAPP_SRC" "$ZIEL"
  [ "$ZIEL" = "$PREFIX/menubar/Nachtwache.app" ] || rm -rf "$PREFIX/menubar/Nachtwache.app"
  MBAPP="$ZIEL"; MBEXE="$MBAPP/Contents/MacOS/nachtwache"; MB=1
  printf '%s\n' "$MBAPP" > "$PREFIX/.nachtwache-app"
  printf '%s\n' "$PORT" > "$PREFIX/port"
elif [ "$MENUBAR" = 1 ]; then
  mkdir -p "$PREFIX/menubar"
  RELAPP="$SRC/menubar/Nachtwache.app"
  RELAPP_OK=0
  if [ "$BUILD_MB" = 0 ] && [ -d "$RELAPP" ] && lipo -archs "$RELAPP/Contents/MacOS/nachtwache" 2>/dev/null | grep -qw "$(uname -m)"; then
    if app_signatur_ok "$RELAPP"; then RELAPP_OK=1
    else echo "Hinweis: Die mitgelieferte Menüleisten-App trägt keine gültige Signatur des erwarteten Teams ($TEAM) und wird nicht installiert." >&2; fi
  fi
  if [ "$RELAPP_OK" = 1 ]; then
    rm -rf "$MBAPP"; /usr/bin/ditto "$RELAPP" "$MBAPP"; MB=1
  elif [ -f "$SRC/menubar/main.swift" ] && [ -f "$SRC/menubar/Info.plist.in" ] && command -v swiftc >/dev/null 2>&1; then
    echo "Baue Menüleisten-App …"
    T="$(mktemp -d)"
    if (cd "$SRC/menubar" && swiftc -swift-version 5 -O main.swift -o "$T/nachtwache"); then
      rm -rf "$MBAPP"; mkdir -p "$MBAPP/Contents/MacOS"
      install -m 755 "$T/nachtwache" "$MBEXE"
      sed "s/@VERSION@/$VERSION_TXT/g" "$SRC/menubar/Info.plist.in" > "$MBAPP/Contents/Info.plist"
      codesign --force --sign - "$MBAPP" 2>/dev/null && MB=1 || echo "Hinweis: Menüleisten-App konnte nicht signiert werden (übersprungen)."
    else
      echo "Hinweis: Menüleisten-App konnte nicht gebaut werden (übersprungen)."
    fi
    rm -rf "$T"
  else
    echo "Hinweis: keine Menüleisten-App gefunden und kein Swift-Compiler vorhanden (übersprungen)."
  fi
  rm -f "$PREFIX/menubar/nachtwache"   # Stand vor 0.2.0 (einzelne Datei statt App-Paket)
fi
# Aus dem Internet geladene Dateien tragen eine Quarantäne-Markierung; sie wird nur von den installierten Programmdateien
# entfernt (nicht vom ganzen Zielordner). Das Release-Paket der Menüleisten-App ist mit einer Developer ID signiert und
# notarisiert (prüfbar mit: spctl -a -vv ~/.local/share/nachtwache/menubar/Nachtwache.app); wer lieber selbst
# baut, nutzt --build-menubar.
xattr -dr com.apple.quarantine "$APP" 2>/dev/null || true
[ -d "$MBAPP" ] && xattr -dr com.apple.quarantine "$MBAPP" 2>/dev/null || true

plist() { # Label, Programm und Argumente; geschrieben mit plistlib (maskiert Sonderzeichen korrekt)
  local label="$1"; shift
  "$PY" -I - "$LA/$label.plist" "$label" "$CFG" "$PORT" "$APP" "$PREFIX/daten/$label.err" "$@" <<'PYEOF'
import plistlib, sys
pfad, label, cfg, port, app, err, *args = sys.argv[1:]
# die Menüleiste darf man beenden; neu gestartet wird sie nur nach einem Absturz
wach = {"SuccessfulExit": False} if label.endswith("-menue") else True
# Die Mac-App zeigt auch das Fenster: als Hintergrunddienst würde macOS sie so stark drosseln, dass es ruckelt
art = "Interactive" if label.endswith("-menue") else "Background"
d = {"Label": label, "ProgramArguments": args, "WorkingDirectory": app, "RunAtLoad": True, "KeepAlive": wach,
     "ProcessType": art, "StandardErrorPath": err,
     "EnvironmentVariables": {"NACHTWACHE_CONFIG": cfg, "NACHTWACHE_PORT": port}}
with open(pfad, "wb") as f:
    plistlib.dump(d, f)
PYEOF
}

if [ "$LAUNCHD" = 1 ]; then
  alte_dienste_entfernen "$PREFIX"
  plist local.nachtwache "$PY" -I "$APP/server.py"
  [ "$DEMO" = 1 ] && plist local.nachtwache-demo "$PY" -I "$APP/demo/erzeuge_demo.py"
  [ "$OLLAMA" = 1 ] && plist local.nachtwache-sammler "$PY" -I "$APP/sammler.py" --ausgabe "$PREFIX/sammler/status.json" ${OPENHACK:+--openhack "$OPENHACK"}
  [ "$MB" = 1 ] && plist local.nachtwache-menue "$MBEXE" --nur-menue
  if [ "$CONFIG_READY" = 1 ]; then
    for l in local.nachtwache-sammler local.nachtwache-demo local.nachtwache local.nachtwache-menue; do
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
    echo "  launchctl bootstrap gui/$UID_ $LA/local.nachtwache.plist"
    [ "$MB" = 1 ] && echo "  launchctl bootstrap gui/$UID_ $LA/local.nachtwache-menue.plist"
  fi
else
  echo "Dateien installiert (ohne Dienste). Start von Hand: NACHTWACHE_CONFIG=$CFG $PY $APP/server.py"
fi
# Alte Dienste (bis 0.1.x), die nicht zu dieser Installation gehören, laufen eventuell weiter (z. B. nach einer Installation mit
# eigenem --prefix) und belegen dann denselben Port: melden statt stillschweigend zu lassen.
for l in $LEGACY_LABELS; do
  [ -f "$LA/$l.plist" ] || continue
  wd="$(/usr/bin/plutil -extract WorkingDirectory raw -o - "$LA/$l.plist" 2>/dev/null || true)"
  echo "Hinweis: Der alte Dienst $l ist noch eingerichtet (Arbeitsordner: ${wd:-unbekannt}). Er kann denselben Port belegen." >&2
  echo "  Entfernen: ${wd:+uninstall.sh --prefix ${wd%/app} oder }launchctl bootout gui/$UID_/$l && rm \"$LA/$l.plist\"" >&2
done
echo "Entfernen: $(basename "$0" | sed 's/install/uninstall/') (im selben Ordner) oder uninstall.sh --prefix $PREFIX"
