# App Store: Texte (Deutsch)

**Name:** Nachtwache
**Untertitel (max. 30):** Ihr KI-Arbeiter im Blick
**Kategorie:** Entwicklertools (sekundär: Produktivität)
**Altersfreigabe:** 4+ (keine nutzergenerierten Inhalte, kein Web-Browser, keine Käufe)

## Werbetext (max. 170)
Sehen Sie unterwegs, ob Ihr lokaler KI-Arbeiter richtig arbeitet: Widgets für den Sperrbildschirm, dazu Diagramme, Warteschlange und Aufträge.

## Beschreibung
Nachtwache ist die Begleit-App zum gleichnamigen Open-Source-Dashboard für lokale KI-Arbeiter (z. B. Clawbot oder Hermes), das auf Ihrem eigenen Rechner läuft. Die App zeigt, ob der Arbeiter arbeitet, bereit ist, steht oder gestört ist, ohne dass Sie zum Rechner gehen müssen.

• Widgets für Sperrbildschirm und Home-Bildschirm: Zustand, wartende und erledigte Aufträge, Tempo
• Übersicht mit Diagrammen: Tokens pro Sekunde, Grafikkarte, Speicher, Prozessor
• Warteschlange und alle Aufträge mit Fortschritt, Ergebnis und Detail
• Warnung, wenn der Rechner nicht mehr antwortet, statt alte Werte als aktuell auszugeben
• Einrichtung per QR-Code in Sekunden; alles verschlüsselt, das Zertifikat Ihres Rechners ist fest hinterlegt
• Keine Konten, keine Werbung, keine Auswertung; die Daten gehen nur zwischen Ihrem Telefon und Ihrem Rechner
• Demo-Modus mit Beispieldaten

Voraussetzung: ein laufendes Nachtwache auf Ihrem Rechner (kostenlos, Open Source, Quelltext und Anleitung auf GitHub: github.com/DGi-Solutions/nachtwache). Für unterwegs braucht Ihr Rechner einen eigenen Zugang (z. B. VPN oder Tunnel).

## Schlüsselwörter (max. 100 Zeichen)
KI,Arbeiter,Dashboard,Widget,Sperrbildschirm,lokal,Ollama,LLM,Monitoring,Tokens,GPU,Warteschlange

## Hinweise für die App-Prüfung (App Review)
Die App ist die Begleit-App zu einem selbst gehosteten Dashboard (Open Source, github.com/DGi-Solutions/nachtwache) und braucht eine eigene Serverinstanz, die ein Prüfer nicht hat. Deshalb gibt es einen **Demo-Modus**: Beim ersten Start öffnet sich die Einrichtung; ganz unten auf „Demo ansehen (ohne Server)“ tippen. Damit sind alle Bildschirme (Übersicht, Aufträge) mit Beispieldaten zu sehen. Widgets: lange auf den Home-Bildschirm drücken, Plus, Nachtwache; ohne Server zeigen sie „einrichten“.
Netzwerk: Die App verbindet sich ausschließlich per https mit der vom Nutzer gekoppelten Adresse (meist im lokalen Netz) und hinterlegt dessen Zertifikat per Fingerabdruck; deshalb die Erklärung zur lokalen Netzwerknutzung. Kein Konto, keine Anmeldung, keine Käufe, keine Werbung, keine Dritt-SDKs.
Verschlüsselung: nur Standard-TLS des Betriebssystems (Ausnahme nach ITSAppUsesNonExemptEncryption = NO).

## Datenschutz (App-Datenschutz-Angaben im App Store Connect)
**Datenerhebung: „Daten werden nicht erhoben“.** Begründung: Die App sendet keine Daten an den Entwickler oder an Dritte; sie liest nur vom Rechner des Nutzers. Tracking: nein.
Datenschutzerklärung (Text für die verlinkte Seite): siehe [datenschutz.md](datenschutz.md); geplante Adresse der Seite: https://dgi-solutions.de/nachtwache/datenschutz/ (erst eintragen, wenn sie veröffentlicht ist); Verantwortlicher und Kontakt stehen darin (wie im Impressum der Firmenwebsite).

## Was ist neu (Version 1.0)
Erste Fassung: Widgets, Übersicht mit Diagrammen, Aufträge, Kopplung per QR-Code, durchgehend verschlüsselt.
