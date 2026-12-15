# Bedrohungsmodell (erste interne Analyse, Stand 15.12.2026)

Das ist eine Selbstprüfung des Projektautors, **kein unabhängiges Audit**. Sie beschreibt, was geschützt werden soll,
wovor, und was getestet wurde. Fehlendes bedeutet nicht „sicher“, sondern „nicht geprüft“.

## Was geschützt wird

| Wert | Warum wichtig |
|---|---|
| Auftragstexte und Antworten | können Quellcode, interne Namen oder Kundendaten enthalten; werden im Browser angezeigt |
| SSH-Schlüssel und `config.json` | Zugang zum Rechner mit dem Sammler |
| Messwerte (GPU, Tokens, Verlauf) | wenig sensibel, aber sie verraten Auslastung und Arbeitszeiten |

## Grenzen und Vertrauen

```
Browser  ──HTTP──▶  Dashboard (127.0.0.1)  ──SSH oder lokal──▶  Quellrechner (status.json, Warteschlange)
```

- `config.json` ist **vertrauenswürdig** (gehört dem Betreiber).
- Die Daten des Quellrechners sind **nicht vertrauenswürdig** (Auftragstexte stammen aus beliebigen Quellen).
- Alles, was im Browser läuft, aber nicht von der eigenen Seite stammt (andere Tabs, fremde Webseiten), ist **feindlich**.

## Bedrohungen und Stand

| # | Bedrohung | Stand |
|---|---|---|
| 1 | **DNS-Rebinding:** Eine fremde Webseite lässt ihren Namen auf 127.0.0.1 auflösen und liest über den Browser `/status` und `/api/auftraege` (Auftragstexte). | **Gefunden und behoben.** Der erste veröffentlichte Stand antwortete auf jeden `Host`-Header. Jetzt Prüfung auf die eigenen Adressen, sonst HTTP 421 (`erlaubte_hosts` für Reverse-Proxys). Test: `test_fremder_host_wird_abgelehnt`. |
| 2 | **Skript-Einschleusung (XSS)** über Auftrags- oder Statusfelder. | Alle angezeigten Werte werden maskiert. Geprüft mit Testdaten, die Skriptversuche in jedem Feld enthielten (Titel, Text, Antwort, Projekt, Modellname, Status): nichts wurde ausgeführt, nichts eingefügt. Zweite Linie: Content-Security-Policy ohne externe Ziele. **Regel für Änderungen:** Werte nur über `esc()` ausgeben und Attribute nur in doppelte Anführungszeichen setzen (`esc()` maskiert `'` nicht). |
| 3 | **Einschleusung in den entfernten Befehl.** | Auftrags-IDs müssen `^w\d{8}-\d{6}-[0-9a-f]{6}$` entsprechen; Pfade aus der Konfiguration werden per `shlex.quote` bzw. `json.dumps` eingesetzt. Test: `test_auftrags_id_wird_geprueft`. Restrisiko: bösartige `config.json` (vertrauenswürdig). |
| 4 | **Man-in-the-Middle auf der SSH-Verbindung.** | `StrictHostKeyChecking=yes`, `BatchMode=yes`; der Host muss vorher in `known_hosts` stehen. |
| 5 | **Zu weitreichender SSH-Zugang.** | Offen, Empfehlung: eigener Schlüssel und eigenes Benutzerkonto auf dem Quellrechner mit reinen Leserechten auf Status-Datei und Warteschlange. |
| 6 | **Andere Benutzer auf demselben Rechner** lesen `127.0.0.1:Port` (keine Anmeldung). | **Offen, dokumentiert.** Nur für Einzelplatzrechner empfohlen. Idee für später: Unix-Socket oder Token. |
| 7 | **Freigabe im Netz** über einen Reverse-Proxy. | Keine eingebaute Anmeldung. Wer es freigibt, braucht Anmeldung und TLS im Proxy und trägt den Namen in `erlaubte_hosts` ein. |
| 8 | **Lokal gespeicherte Daten.** | `verlauf.db` und `tageswerte.json` enthalten nur Messwerte und Zähler, keine Auftragstexte. Der Datenordner wird mit Rechten 0700 angelegt (Test `test_datenordner_privat`), dort liegt auch der SSH-Steuersocket. |
| 9 | **Lieferkette.** | Keine Abhängigkeiten außer der Python-Standardbibliothek. |
| 10 | **Feindlicher Quellrechner** liefert riesiges oder falsches JSON. | Oberfläche maskiert alles (siehe 2). Offen: keine Größenbegrenzung der Status-Datei beim Einlesen; Auftragstexte werden nur in der Einzelansicht und auf 6000 Zeichen gekürzt geholt. |
| 11 | **Dienstverweigerung** durch viele Anfragen. | Nur lokal und ohne Anmeldung; nicht gehärtet, geringe Bedeutung. |

## Zusätzliche Schutzmaßnahmen im Server

`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, Content-Security-Policy
(`default-src 'none'`, nur Inline-Skripte und -Stile der eigenen Seite, Verbindungen nur zur eigenen Adresse,
keine Einbettung in fremde Seiten), `Cache-Control: no-store`.

## Nicht geprüft

Menüleisten-App (nur lesender Zugriff auf `127.0.0.1`, nicht gesondert analysiert), Installationsskript unter
fremden Umgebungen, Verhalten bei sehr großen Warteschlangen, Windows und Linux.
