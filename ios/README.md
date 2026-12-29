# Nachtwache für iPhone (App und Widgets)

Begleit-App zu [Nachtwache](../README.md), dem Dashboard für Ihren lokalen KI-Arbeiter (Quelltext und Dashboard: dieses Repository). Die App braucht ein laufendes Nachtwache auf Ihrem Rechner; ohne Server zeigt sie auf Wunsch eine Demo mit Beispieldaten.

Die App gibt es kostenlos [im App Store](https://apps.apple.com/app/id6849885343) unter dem Namen „Nachtwache Monitor“. Dieses Verzeichnis enthält ihren Quelltext.

Kleine iOS-App mit Widgets für den **Sperrbildschirm** (rund, rechteckig, eine Zeile) und den **Home-Bildschirm** (klein, mittel).
Sie zeigt auf einen Blick, ob Ihr Arbeiter (z. B. Clawbot oder Hermes) richtig arbeitet: arbeitet · bereit · steht still · pausiert ·
Notfall · Quelle gestört · keine Verbindung, dazu wartende und erledigte Aufträge heute. Ist der letzte Abruf zu alt, warnt das Widget
selbst („keine Verbindung“, Ausrufezeichen, „Stand vor 40 Min“), statt alte Werte als aktuell auszugeben.

Auf Geräten mit mehreren Bildschirmen (z. B. iPhone Duo) und auf dem Küchen-Display, das iPhone-Widgets spiegelt, gelten dieselben
Widget-Größen; es gibt keine eigene Anpassung.

**Sicherheitsscans (optional):** Liefert der Sammler den Abschnitt `openhack` (siehe [README](../README.md#sicherheitsscans-mit-openhack-optional)), zeigt die Übersicht eine Karte „Sicherheitsscans“ mit dem laufenden Scan, den letzten Läufen und den Befunden nach Schwere; ohne den Abschnitt erscheint nichts. Die App speichert davon nichts.

**Faltbare Geräte (iPhone Duo):** Halb geklappt teilt die Übersicht sich am Falz: auf der einen Seite Zustand, „Heute“ und Tempo, auf der anderen die Warteschlange und die Grafikkarte. Die App fragt den Falz über die reservierten Bereiche von UIKit ab (iOS 27.1); geschlossen und ganz offen bleibt es eine Spalte. Auf anderen Geräten ändert sich nichts.

## Was die App erhält
**Widgets** (Sperr- und Home-Bildschirm) bekommen von `GET /api/widget` Zahlen und ein Zustandswort (siehe [docs/widget.md](../docs/widget.md)). Nur wenn Sie die Vollansicht zulassen, kommt für das Widget „Läuft jetzt“ der laufende Auftrag dazu (Projekt, Titel, Zeit, gemeldeter Fortschritt).

**Die App selbst** zeigt zusätzlich, wenn Sie es bei der Kopplung zulassen (Standard; abschaltbar mit `"voll": false` unter `widget` in der `config.json`), dieselben Daten wie die Nachtwache-Seite: Tempo, Grafikkarte und Rechner als Diagramme, Warteschlange, alle Aufträge mit Detail. Diese Daten laufen über `GET /api/app/…`, nur mit demselben Zugriffsschlüssel.

**Alles verschlüsselt:** Die App spricht nur https. Beim Koppeln steht der Fingerabdruck des Zertifikats im QR-Code, die App akzeptiert danach nur genau dieses Zertifikat. Der Zugriffsschlüssel liegt im Schlüsselbund des Telefons, die Adresse in den App-Einstellungen. Die App sendet nichts an Dritte und enthält keine Auswertung.

## Einrichten
**Am einfachsten per Kopplung:** Am Mac in der Menüleiste „Nachtwache → iPhone koppeln …“ wählen, die Kamera des iPhones auf den
QR-Code richten, „Nachtwache öffnen“ tippen und in der App „Koppeln“ bestätigen. Adresse und Zugriffsschlüssel sind danach eingetragen
(der Schlüssel erscheint nirgends; siehe [docs/widget.md](../docs/widget.md)). Voraussetzung: Mac und iPhone im selben WLAN.

**Von Hand:**
1. Auf dem Rechner mit Nachtwache `python3 widget_token.py` ausführen und den Hash in `config.json` eintragen; `python3 widget_token.py --fingerabdruck` zeigt den Fingerabdruck des Zertifikats, den Sie ebenfalls in der App eintragen
   (`docs/widget.md` beschreibt beide Wege: Heimnetz oder eigener Tunnel für unterwegs). Dienst neu starten.
2. App auf dem iPhone öffnen, Adresse (https://…), Zugriffsschlüssel und Fingerabdruck eintragen, „Jetzt abrufen“.

3. Sperrbildschirm lange drücken, „Anpassen“, Widgets hinzufügen, Nachtwache.

Der Anzeigename lässt sich wählen (vom Server, Clawbot, Hermes oder eigener Name).

Im Heimnetz fragt iOS einmalig nach dem Zugriff auf das lokale Netzwerk (beim ersten Abruf bestätigen).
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
Für den Simulator: `-sdk iphonesimulator -destination 'generic/platform=iOS Simulator' CODE_SIGN_IDENTITY=- CODE_SIGNING_REQUIRED=NO CODE_SIGNING_ALLOWED=YES` (ad hoc signiert; ganz ohne Signierung verweigert der Simulator den Schlüsselbund).
Wer selbst baut, braucht für Widgets auf einem echten Telefon eine Apple-ID; mit der App aus dem App Store entfällt das. Die Bundle-IDs (`de.dgi.nachtwache`, App Group, Schlüsselbundgruppe)
passen Sie in `project.yml` an Ihr Team an.

## Prüfen ohne iOS-Simulator
- `Vorschau/main.swift` rechnet alle Darstellungen als Bild (macOS): Aufruf siehe Kopfzeile der Datei.
- `Pruefung/main.swift` prüft den Link der Kopplung (gültige und abgelehnte Formen) und den Abruf gegen einen lokalen Demo-Server (richtiger/falscher Schlüssel, falsche Adressen, Endpunkt aus); mit einer Datei mit dem Link als zweitem Argument löst es zusätzlich eine Kopplung ein.
