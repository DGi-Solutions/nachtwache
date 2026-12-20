# Nachtwache für iPhone (Widgets)

Kleine iOS-App mit Widgets für den **Sperrbildschirm** (rund, rechteckig, eine Zeile) und den **Home-Bildschirm** (klein, mittel).
Sie zeigt auf einen Blick, ob Ihr Arbeiter (z. B. Clawbot oder Hermes) richtig arbeitet: arbeitet · bereit · steht still · pausiert ·
Notfall · Quelle gestört · keine Verbindung, dazu wartende und erledigte Aufträge heute. Ist der letzte Abruf zu alt, warnt das Widget
selbst („keine Verbindung“, Ausrufezeichen, „Stand vor 40 Min“), statt alte Werte als aktuell auszugeben.

Auf Geräten mit mehreren Bildschirmen (z. B. iPhone Duo) und auf dem Küchen-Display, das iPhone-Widgets spiegelt, gelten dieselben
Widget-Größen; es gibt keine eigene Anpassung.

## Was die App erhält
Nur Zahlen und ein Zustandswort von `GET /api/widget` (siehe [docs/widget.md](../docs/widget.md)): keine Auftragstexte, keine
Projektnamen. Der Zugriffsschlüssel liegt im Schlüsselbund des Telefons, die Adresse in den App-Einstellungen.

## Einrichten
1. Auf dem Rechner mit Nachtwache `python3 widget_token.py` ausführen und den Hash in `config.json` eintragen
   (`docs/widget.md` beschreibt beide Wege: Heimnetz oder eigener Tunnel für unterwegs). Dienst neu starten.
2. App auf dem iPhone öffnen, Adresse und Zugriffsschlüssel eintragen, „Jetzt abrufen“. Der Anzeigename lässt sich wählen
   (vom Server, Clawbot, Hermes oder eigener Name).
3. Sperrbildschirm lange drücken, „Anpassen“, Widgets hinzufügen, Nachtwache.

Heimnetz über http:// fragt iOS einmalig nach dem Zugriff auf das lokale Netzwerk (in der App beim ersten Abruf bestätigen).
Die Widgets aktualisiert iOS nach eigenem Ermessen etwa alle 15 Minuten und seltener bei knapper Batterie; die Anzeige
rechnet das Alter des letzten Abrufs selbst nach.

## Bauen
Voraussetzung: Xcode, [XcodeGen](https://github.com/yonaskolb/XcodeGen) (`brew install xcodegen`) und für ein echtes Gerät ein
Apple-Entwicklerkonto (Team).
```bash
cd ios && xcodegen generate
xcodebuild -project Nachtwache.xcodeproj -scheme Nachtwache -sdk iphoneos \
  DEVELOPMENT_TEAM=<Ihre Team-ID> -allowProvisioningUpdates build
```
Für den Simulator genügt `-sdk iphonesimulator -destination 'generic/platform=iOS Simulator' CODE_SIGNING_ALLOWED=NO`.
Ohne Apple-ID kommt kein Widget auf ein echtes Telefon. Die Bundle-IDs (`de.dgi.nachtwache`, App Group, Schlüsselbundgruppe)
passen Sie in `project.yml` an Ihr Team an.

## Prüfen ohne iOS-Simulator
- `Vorschau/main.swift` rechnet alle Darstellungen als Bild (macOS): Aufruf siehe Kopfzeile der Datei.
- `Pruefung/main.swift` prüft den Abruf gegen einen lokalen Demo-Server (richtiger/falscher Schlüssel, falsche Adressen, Endpunkt aus).
