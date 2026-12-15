#!/bin/bash
# Entfernt Dienste und Programmdateien. Einstellungen und gesammelte Daten bleiben, außer mit --purge.
set -euo pipefail
PREFIX="${CLAWBOT_PREFIX:-$HOME/.local/share/clawbot-dashboard}"; PURGE=0
while [ $# -gt 0 ]; do
  case "$1" in --purge) PURGE=1 ;; --prefix) PREFIX="${2:?}"; shift ;; *) echo "Unbekannte Option: $1" >&2; exit 2 ;; esac; shift
done
case "$PREFIX" in /*) ;; *) echo "--prefix muss ein absoluter Pfad sein." >&2; exit 2 ;; esac
case "$PREFIX" in *"/../"*|*"/.."|*"/./"*) echo "--prefix: ungültiger Pfad." >&2; exit 2 ;; esac
while [ "${PREFIX%/}" != "$PREFIX" ]; do PREFIX="${PREFIX%/}"; done
case "$HOME/" in "$PREFIX"/*) echo "--prefix darf nicht der Benutzerordner oder ein Oberordner davon sein." >&2; exit 2 ;; esac
[ -f "$PREFIX/.clawbot-dashboard-install" ] || { echo "$PREFIX wurde nicht von install.sh angelegt (Markierungsdatei fehlt); es wird nichts gelöscht." >&2; exit 1; }
UID_="$(id -u)"; LA="$HOME/Library/LaunchAgents"
# Dienste nur abmelden und entfernen, wenn ihre Plist existiert UND zu genau diesem Zielordner gehört
# (sonst würde ein Test oder eine zweite Installation die Dienste einer anderen Installation stoppen).
for l in local.clawbot-menue local.clawbot-dashboard local.clawbot-demo; do
  if [ -f "$LA/$l.plist" ] && grep -qF "$PREFIX/" "$LA/$l.plist"; then
    launchctl bootout "gui/$UID_/$l" 2>/dev/null || true
    rm -f "$LA/$l.plist"
  fi
done
rm -rf "$PREFIX/app" "$PREFIX/menubar"
if [ "$PURGE" = 1 ]; then rm -rf "$PREFIX"; echo "Alles entfernt (inkl. Einstellungen und Daten)."
else echo "Entfernt. Einstellungen und Daten bleiben in $PREFIX (komplett löschen: --purge)."; fi
