#!/bin/bash
# Baut das Release-Archiv für macOS:  installer/build-release.sh 0.2.0
# Ergebnis: dist/nachtwache-<Version>-macos.zip (+ .sha256).
#
# Die Menüleisten-App wird als App-Paket (Nachtwache.app) gebaut.
#   Ohne Umgebungsvariablen:   nur "ad hoc" signiert (läuft lokal, ist aber nicht notarisiert).
#   NACHTWACHE_SIGN_IDENTITY      Name oder Hash einer "Developer ID Application"-Identität im Schlüsselbund:
#                              signiert mit Hardened Runtime und Zeitstempel.
#   NACHTWACHE_NOTARY_PROFILE     Name eines notarytool-Schlüsselbundprofils (xcrun notarytool store-credentials):
#                              notarisiert das Paket bei Apple und heftet das Ticket an (stapler).
# Beides wird nie im Repository gespeichert. Gebaut wird für alle Architekturen, die der Compiler hier linken kann.
set -euo pipefail
V="${1:?Version angeben, z. B. 0.2.0}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; OUT="$ROOT/dist"; NAME="nachtwache-$V-macos"; D="$OUT/$NAME"
rm -rf "$D" "$OUT/$NAME.zip" "$OUT/$NAME.zip.sha256"; mkdir -p "$D/menubar" "$D/demo" "$D/docs"
cd "$ROOT"
cp server.py auftraege.py verlauf.py konfig.py kopplung.py qr.py tls.py widget.py widget_token.py sammler.py openhack.py index.html preise.json config.example.json LICENSE README.md SECURITY.md "$D/"
cp demo/erzeuge_demo.py "$D/demo/"; cp docs/*.md "$D/docs/"
cp installer/install.sh installer/uninstall.sh "$D/"; chmod +x "$D/install.sh" "$D/uninstall.sh"
cp menubar/main.swift menubar/Info.plist.in "$D/menubar/"; echo "$V" > "$D/VERSION"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
ARCHS=()
for a in arm64 x86_64; do
  if (cd menubar && swiftc -swift-version 5 -O -target "$a-apple-macos12.0" main.swift -o "$T/m-$a") 2>"$T/err-$a"; then ARCHS+=("$T/m-$a"); else echo "Hinweis: $a nicht gebaut: $(head -c 200 "$T/err-$a")"; fi
done
[ ${#ARCHS[@]} -gt 0 ] || { echo "Menüleisten-App konnte nicht gebaut werden." >&2; exit 1; }
APPB="$D/menubar/Nachtwache.app"; mkdir -p "$APPB/Contents/MacOS"
lipo -create "${ARCHS[@]}" -output "$APPB/Contents/MacOS/nachtwache"
sed "s/@VERSION@/$V/g" menubar/Info.plist.in > "$APPB/Contents/Info.plist"
echo "Menüleisten-App: $(lipo -info "$APPB/Contents/MacOS/nachtwache" | sed 's/.*are: //')"

signieren() {   # $1 = App-Paket, $2 = Name für die Meldungen
  local app="$1" STATUS="ad hoc signiert, nicht notarisiert"
  if [ -n "${NACHTWACHE_SIGN_IDENTITY:-}" ]; then
    codesign --force --sign "$NACHTWACHE_SIGN_IDENTITY" --options runtime --timestamp "$app"
    STATUS="Developer ID signiert"
    if [ -n "${NACHTWACHE_NOTARY_PROFILE:-}" ]; then
      rm -f "$T/notar.zip"; ditto -c -k --keepParent "$app" "$T/notar.zip"
      echo "Notarisierung läuft (dauert meist wenige Minuten) …"
      xcrun notarytool submit "$T/notar.zip" --keychain-profile "$NACHTWACHE_NOTARY_PROFILE" --wait --output-format json > "$T/notar.json"
      NS="$(plutil -extract status raw -o - "$T/notar.json")"; NID="$(plutil -extract id raw -o - "$T/notar.json")"
      if [ "$NS" != "Accepted" ]; then
        echo "Notarisierung abgelehnt ($NS):" >&2; xcrun notarytool log "$NID" --keychain-profile "$NACHTWACHE_NOTARY_PROFILE" >&2 || true; exit 1
      fi
      xcrun stapler staple "$app" >/dev/null
      xcrun stapler validate "$app" >/dev/null
      STATUS="Developer ID signiert, notarisiert, Ticket angeheftet"
    fi
  else
    codesign --force --sign - "$app"
  fi
  codesign --verify --deep --strict "$app"
  echo "$2: $STATUS"
  if [ -n "${NACHTWACHE_NOTARY_PROFILE:-}" ] && [ -n "${NACHTWACHE_SIGN_IDENTITY:-}" ]; then
    spctl --assess --type execute -vv "$app" 2>&1 | head -3
  fi
}
signieren "$APPB" "Menüleisten-App"

# Fenster-App (Rust, Apple Silicon): nur wenn cargo vorhanden ist; die Abhängigkeiten stehen in mac-app/Cargo.lock
mkdir -p "$D/mac-app/src"
cp mac-app/Cargo.toml mac-app/Cargo.lock mac-app/Info.plist.in mac-app/Nachtwache.icns mac-app/THIRD-PARTY-LICENSES.txt "$D/mac-app/"
cp mac-app/src/*.rs "$D/mac-app/src/"
if command -v cargo >/dev/null 2>&1 && [ "$(uname -m)" = arm64 ]; then
  CARGO_TARGET_DIR="$T/cargo" MACOSX_DEPLOYMENT_TARGET=12.0 cargo build --release --locked --manifest-path mac-app/Cargo.toml
  FAPP="$D/mac-app/Nachtwache.app"; mkdir -p "$FAPP/Contents/MacOS" "$FAPP/Contents/Resources"
  cp "$T/cargo/release/nachtwache" "$FAPP/Contents/MacOS/nachtwache"
  cp mac-app/Nachtwache.icns mac-app/THIRD-PARTY-LICENSES.txt "$FAPP/Contents/Resources/"
  sed "s/@VERSION@/$V/g" mac-app/Info.plist.in > "$FAPP/Contents/Info.plist"
  signieren "$FAPP" "Fenster-App"
else
  echo "Hinweis: Fenster-App nicht gebaut (cargo auf Apple Silicon nötig)."
fi
# ditto statt zip: erhält die Struktur des App-Pakets sicher
ditto -c -k --keepParent "$D" "$OUT/$NAME.zip"
(cd "$OUT" && shasum -a 256 "$NAME.zip" > "$NAME.zip.sha256")
echo "Fertig: $OUT/$NAME.zip"; cat "$OUT/$NAME.zip.sha256"
