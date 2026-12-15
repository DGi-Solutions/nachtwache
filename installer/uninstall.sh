#!/bin/bash
# Entfernt Dienste und Programmdateien. Einstellungen und gesammelte Daten bleiben, außer mit --purge.
set -euo pipefail
PREFIX="${CLAWBOT_PREFIX:-$HOME/.local/share/clawbot-dashboard}"; PURGE=0
while [ $# -gt 0 ]; do
  case "$1" in --purge) PURGE=1 ;; --prefix) PREFIX="${2:?}"; shift ;; *) echo "Unbekannte Option: $1" >&2; exit 2 ;; esac; shift
done
UID_="$(id -u)"; LA="$HOME/Library/LaunchAgents"
for l in local.clawbot-menue local.clawbot-dashboard local.clawbot-demo; do
  launchctl bootout "gui/$UID_/$l" 2>/dev/null || true
  rm -f "$LA/$l.plist"
done
rm -rf "$PREFIX/app" "$PREFIX/menubar"
if [ "$PURGE" = 1 ]; then rm -rf "$PREFIX"; echo "Alles entfernt (inkl. Einstellungen und Daten)."
else echo "Entfernt. Einstellungen und Daten bleiben in $PREFIX (komplett löschen: --purge)."; fi
