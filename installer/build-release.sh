#!/bin/bash
# Baut das Release-Archiv für macOS:  installer/build-release.sh 0.1.0
# Ergebnis: dist/clawbot-dashboard-<Version>-macos.zip (+ .sha256). Die Menüleisten-App wird für alle Architekturen
# gebaut, die der Compiler hier linken kann, und nur "ad hoc" signiert (ohne Entwicklerzertifikat, nicht notarisiert).
# Der Installer baut sie bei fehlender passender Architektur aus dem Quelltext.
set -euo pipefail
V="${1:?Version angeben, z. B. 0.1.0}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; OUT="$ROOT/dist"; NAME="clawbot-dashboard-$V-macos"; D="$OUT/$NAME"
rm -rf "$D" "$OUT/$NAME.zip"; mkdir -p "$D/menubar" "$D/demo" "$D/docs"
cd "$ROOT"
cp server.py auftraege.py verlauf.py konfig.py index.html preise.json config.example.json LICENSE README.md SECURITY.md "$D/"
cp demo/erzeuge_demo.py "$D/demo/"; cp docs/*.md "$D/docs/"
cp installer/install.sh installer/uninstall.sh "$D/"; chmod +x "$D/install.sh" "$D/uninstall.sh"
cp menubar/main.swift "$D/menubar/"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
ARCHS=()
for a in arm64 x86_64; do
  if (cd menubar && swiftc -swift-version 5 -O -target "$a-apple-macos12.0" main.swift -o "$T/m-$a") 2>"$T/err-$a"; then ARCHS+=("$T/m-$a"); else echo "Hinweis: $a nicht gebaut: $(head -c 200 "$T/err-$a")"; fi
done
[ ${#ARCHS[@]} -gt 0 ] || { echo "Menüleisten-App konnte nicht gebaut werden." >&2; exit 1; }
lipo -create "${ARCHS[@]}" -output "$D/menubar/clawbot-menue"
codesign --force --sign - "$D/menubar/clawbot-menue"
echo "Menüleisten-App: $(lipo -info "$D/menubar/clawbot-menue" | sed 's/.*are: //')"
(cd "$OUT" && /usr/bin/zip -qr -X "$NAME.zip" "$NAME" && shasum -a 256 "$NAME.zip" > "$NAME.zip.sha256")
echo "Fertig: $OUT/$NAME.zip"; cat "$OUT/$NAME.zip.sha256"
