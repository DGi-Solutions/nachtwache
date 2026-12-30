#!/bin/bash
# Entfernt Dienste und Programmdateien. Einstellungen und gesammelte Daten bleiben, außer mit --purge.
set -euo pipefail
PREFIX="${NACHTWACHE_PREFIX:-${CLAWBOT_PREFIX:-$HOME/.local/share/nachtwache}}"; PURGE=0
while [ $# -gt 0 ]; do
  case "$1" in --purge) PURGE=1 ;; --prefix) PREFIX="${2:?}"; shift ;; *) echo "Unbekannte Option: $1" >&2; exit 2 ;; esac; shift
done
case "$PREFIX" in /*) ;; *) echo "--prefix muss ein absoluter Pfad sein." >&2; exit 2 ;; esac
case "$PREFIX" in *"/../"*|*"/.."|*"/./"*) echo "--prefix: ungültiger Pfad." >&2; exit 2 ;; esac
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
[ -f "$PREFIX/.nachtwache-install" ] || [ -f "$PREFIX/.clawbot-dashboard-install" ] || { echo "$PREFIX wurde nicht von install.sh angelegt (Markierungsdatei fehlt); es wird nichts gelöscht." >&2; exit 1; }
UID_="$(id -u)"; LA="$HOME/Library/LaunchAgents"
# Dienste nur abmelden und entfernen, wenn ihre Plist existiert UND zu genau diesem Zielordner gehört
# (sonst würde ein Test oder eine zweite Installation die Dienste einer anderen Installation stoppen).
for l in local.nachtwache-menue local.nachtwache local.nachtwache-demo local.nachtwache-sammler local.clawbot-menue local.clawbot-dashboard local.clawbot-demo; do
  # exakter Vergleich des Arbeitsordners (kein Teilstring: verschachtelte Zielordner dürfen sich nicht stören)
  wd="$(/usr/bin/plutil -extract WorkingDirectory raw -o - "$LA/$l.plist" 2>/dev/null || true)"
  if [ -f "$LA/$l.plist" ] && [ "$wd" = "$PREFIX/app" ]; then
    launchctl bootout "gui/$UID_/$l" 2>/dev/null || true
    rm -f "$LA/$l.plist"
  fi
done
# Fenster-App in „Programme“: nur entfernen, wenn es wirklich die Nachtwache ist
if [ -f "$PREFIX/.nachtwache-app" ]; then
  fapp="$(cat "$PREFIX/.nachtwache-app")"
  case "$fapp" in
    */Nachtwache.app)
      if [ "$(/usr/bin/plutil -extract CFBundleIdentifier raw -o - "$fapp/Contents/Info.plist" 2>/dev/null)" = de.dgi-solutions.nachtwache ]; then rm -rf "$fapp"; fi ;;
  esac
  rm -f "$PREFIX/.nachtwache-app"
fi
rm -rf "$PREFIX/app" "$PREFIX/menubar"
# --purge entfernt nur, was der Installer selbst angelegt hat (nie den ganzen Ordner), und danach den leeren Ordner
if [ "$PURGE" = 1 ]; then
  rm -rf "$PREFIX/app" "$PREFIX/menubar" "$PREFIX/daten" "$PREFIX/sammler" "$PREFIX/config.json" "$PREFIX/preise.json" "$PREFIX/port" "$PREFIX/.nachtwache-install" "$PREFIX/.clawbot-dashboard-install"
  if rmdir "$PREFIX" 2>/dev/null; then echo "Alles entfernt (inkl. Einstellungen und Daten)."
  else echo "Alles Eigene entfernt; $PREFIX enthält weitere, fremde Dateien und bleibt bestehen."; fi
else echo "Entfernt. Einstellungen und Daten bleiben in $PREFIX (komplett löschen: --purge)."; fi
