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
| 2 | **Skript-Einschleusung (XSS)** über Auftrags- oder Statusfelder. | **In 0.1.0 teilweise falsch eingeschätzt, in 0.1.1 behoben.** Die erste Prüfung deckte nur erwartete Felder ab; eine zweite, getrennte Prüfung fand drei ungeschützte Stellen (`system.kerne`, `ki.active_generations`, `ki.queued_generations`: gespeichertes XSS über die Status-Datei) und mehrere Datumsfelder. Jetzt wird jedes Feld über `esc()`/`n()` ausgegeben (`esc()` maskiert auch `'`), `kachel()` maskiert die Beschriftung. **Fuzz-Test im echten Chrome** (`tests/test_oberflaeche_fuzz.py`): jeder Abschnitt der Status-Datei und jede Auftragsdatei wird komplett mit Nutzlasten gefüllt; weder ein eingeschleustes Element noch ein ausgeführtes Skript darf im fertigen DOM auftauchen. Zweite Linie: Content-Security-Policy mit Nonce (siehe unten). **Regel für Änderungen:** dynamische Werte nur über `esc()`, `n()`, `mio()` oder `eur()` ausgeben; `kachel()` erwartet in Wert und Zusatz HTML. |
| 3 | **Einschleusung in den entfernten Befehl.** | Auftrags-IDs müssen `^w\d{8}-\d{6}-[0-9a-f]{6}$` entsprechen; Pfade aus der Konfiguration werden per `shlex.quote` bzw. `json.dumps` eingesetzt. Test: `test_auftrags_id_wird_geprueft`. Restrisiko: bösartige `config.json` (vertrauenswürdig). |
| 4 | **Man-in-the-Middle auf der SSH-Verbindung.** | `StrictHostKeyChecking=yes`, `BatchMode=yes`; der Host muss vorher in `known_hosts` stehen. |
| 5 | **Zu weitreichender SSH-Zugang.** | Offen, Empfehlung: eigener Schlüssel und eigenes Benutzerkonto auf dem Quellrechner mit reinen Leserechten auf Status-Datei und Warteschlange. |
| 6 | **Andere Benutzer auf demselben Rechner** lesen `127.0.0.1:Port` (keine Anmeldung). | **Offen, dokumentiert.** Nur für Einzelplatzrechner empfohlen. Idee für später: Unix-Socket oder Token. |
| 7 | **Freigabe im Netz** über einen Reverse-Proxy. | Keine eingebaute Anmeldung. Wer es freigibt, braucht Anmeldung und TLS im Proxy und trägt den Namen in `erlaubte_hosts` ein. |
| 8 | **Lokal gespeicherte Daten.** | `verlauf.db` und `tageswerte.json` enthalten nur Messwerte und Zähler, keine Auftragstexte. Der Datenordner wird mit Rechten 0700 angelegt (Test `test_datenordner_privat`), dort liegt auch der SSH-Steuersocket. |
| 9 | **Lieferkette.** | Keine Abhängigkeiten außer der Python-Standardbibliothek. |
| 10 | **Schreibweg „Vorziehen“** (nur wenn `prioritaet.ausgang` gesetzt ist; sonst 404): Eine Fremdseite löst per Browser Anfragen aus, oder jemand legt beliebige Dateien ab. | `POST /api/prioritaet` verlangt erlaubten Host, `Sec-Fetch-Site: same-origin`, passenden `Origin`, `Content-Type: application/json`, das nur der eigenen Seite bekannte, je Start neue Token (`X-Nachtwache-Token`), höchstens 512 Byte, eine gültige ID, die aktuell wartet, und höchstens 100 offene Anfragen. Geschrieben wird nur `<ID>.json` (Rechte 600, Ordner 700); die Warteschlange bleibt unberührt. Wer lokal ohnehin Ihr Benutzerkonto nutzt, kann die Datei ebenfalls anlegen (außerhalb des Modells). |
| 11 | **Schreibweg „Neuer Auftrag“** (nur wenn `eingabe.ausgang` gesetzt ist; sonst 404): Freitext gelangt später in einen Arbeiter, der Aufgaben ausführt (Prompt-Injection, Missbrauch durch eine Fremdseite, Überflutung). | `POST /api/neu` verlangt dieselben Prüfungen wie Zeile 10 (Host, `Sec-Fetch-Site`, `Origin`, JSON, Token), dazu ein Projekt aus der Konfiguration, die Art „frage“ oder „aufgabe“, einen Text von 1 bis 4000 Zeichen ohne Steuerzeichen, höchstens 20 000 Byte, höchstens 10 Aufträge pro Stunde und 100 offene Anfragen. Geschrieben wird nur eine kleine JSON-Datei (Rechte 600, Ordner 700); Nachtwache führt nichts aus. **Verantwortung des Betreibers:** Der Arbeiter dahinter muss den Text als Daten behandeln, nicht als Befehl an das System, und seine eigenen Grenzen (keine Zugangsdaten, nur geprüfte Änderungen) durchsetzen. Die Seite weist darauf hin, keine Zugangsdaten einzugeben. |
| 10 | **Feindlicher Quellrechner** liefert riesiges oder falsches JSON. | Oberfläche maskiert alles (siehe 2). Auftragsdateien: Typen werden geprüft (`von: 7` o. Ä. bricht die Liste nicht mehr), Dateien über 2 MB werden übersprungen, die ID muss dem Muster entsprechen, Texte werden vor dem Kürzen nicht mehr ganz geladen. Das selbst gemeldete `fortschritt` wird auf 0–100, Textlänge und Zahlentypen begrenzt. Das Feld `stand` der Status-Datei muss ein Datum innerhalb von ±2 Tagen sein, sonst werden die Tageszähler nicht fortgeschrieben (verhindert verfälschte Summen und unbegrenztes Wachsen von `tageswerte.json`); beim Laden werden zudem nur Schlüssel `JJJJ-MM-TT` mit Zählern >= 0 übernommen, Altlasten früherer Stände fallen weg. Offen: keine Größenbegrenzung der Status-Datei selbst. |
| 11 | **Dienstverweigerung** durch viele Anfragen. | Einzelabrufe (`/api/auftrag`, startet je einen Fernbefehl) sind auf zwei gleichzeitige begrenzt; sonst nur lokal und ohne Anmeldung, geringe Bedeutung. |
| 12 | **Anfragen fremder Webseiten** (`<img>`, `fetch(no-cors)` auf `127.0.0.1:Port`) lösen SSH-Aufrufe aus. | **Gefunden (zweite Prüfung) und behoben.** Lesen verhindert die Same-Origin-Policy, aber jede Anfrage startete einen Fernbefehl. Jetzt werden Schnittstellen bei `Sec-Fetch-Site: cross-site` oder `same-site` mit 403 abgelehnt (nur die Seite selbst bleibt aufrufbar). Test: `test_querseiten_anfragen_werden_abgelehnt`. Browser ohne diesen Header werden nicht blockiert. |
| 13 | **Installer und Deinstallation** mit gefährlichem `--prefix`, fremden Dateien oder fremden Diensten. | **Gefunden (zweite Prüfung und Nachprüfung) und behoben.** `--prefix` wird physisch aufgelöst (Symlinks) und ohne Beachtung der Groß-/Kleinschreibung geprüft: weder `/` noch der Benutzerordner noch ein Oberordner davon. Installiert wird nur in einen neuen oder leeren Ordner (oder einen früheren Installationsordner mit Markierung). `uninstall.sh --purge` entfernt nur die vom Installer angelegten Einträge (`app`, `menubar`, `daten`, `config.json`, `preise.json`, Markierung) und danach den leeren Ordner; fremde Dateien bleiben. Dienste werden nur abgemeldet und entfernt, wenn der `WorkingDirectory` ihrer Plist **exakt** `<Zielordner>/app` ist (kein Teilstring-Vergleich: verschachtelte Zielordner stören sich nicht). Die Plist wird mit `plistlib` geschrieben; die Quarantäne-Markierung wird nur von den installierten Programmdateien entfernt. Bei der Übernahme einer 0.1.x-Installation werden absolute Pfade der `config.json`, die in den alten Ordner zeigen, auf den neuen umgestellt; alte Dienste, die nicht zu dieser Installation gehören (z. B. eigenes `--prefix`), werden gemeldet statt still belassen. Das mitgelieferte App-Paket wird nur installiert, wenn es von der erwarteten Team-ID mit Developer ID signiert ist und Gatekeeper es akzeptiert (`NACHTWACHE_TEAM_ID`), sonst wird es aus dem Quelltext gebaut. Tests: `tests/test_installer.py` (u. a. Symlink, Groß-/Kleinschreibung, verschachtelte Installationen, Attrappe-`launchctl`, Attrappe-`codesign`). **Menüleisten-App:** seit 0.2.0 als App-Paket mit Developer-ID-Signatur (Hardened Runtime) und Apple-Notarisierung, Ticket angeheftet; Prüfsumme des Archivs weiterhin im Release. |
| 14 | **Optionen als SSH-Host** (`-oProxyCommand=…`). | `ssh.host` darf nicht mit `-` beginnen, vor dem Host steht `--`. Die Konfiguration gilt weiter als vertrauenswürdig. |
| 15 | **Kopplung des iPhones** (`POST /api/koppeln/start` nur lokal, `POST /api/koppeln` am Widget-Anschluss): Fremde lösen eine Kopplung aus, raten den Code oder greifen den Schlüssel ab. | Der Start verlangt Loopback als Gegenstelle, den lokalen Hostnamen (kein Tunnel-Hostname) und keine Proxy-Kopfzeilen (`Cf-*`, `X-Forwarded-*`, `Forwarded`, `Via`). Die Menüleiste ruft ihn ohne `Origin` und `Sec-Fetch-Site` auf (so kommt kein Browser durch). Die Seite nutzt einen eigenen Weg (`/api/koppeln/seite`): zusätzlich das Seiten-Token, `Origin` nur gleich der eigenen Adresse, `Sec-Fetch-Site` nur `same-origin`; die Schaltfläche und das Token stehen nur in einer lokal geöffneten Seite. Antwort ist nur die QR-Matrix, nie Code, Link oder Schlüssel. Der Einmalcode hat 128 Bit, gilt 2 Minuten, einmal, und verfällt nach 5 Fehlversuchen; gespeichert wird nur sein Hash. Der Schlüssel entsteht erst beim Einlösen, in der `config.json` steht nur dessen Hash (Rechte 0600, atomar geschrieben). Der Widget-Anschluss außerhalb von Loopback spricht nur TLS (mindestens 1.2, nur ECDHE mit AES-GCM oder ChaCha20) mit einem eigenen Zertifikat; dessen SHA-256-Fingerabdruck steht im QR-Code und wird in der App fest hinterlegt (Pinning), auch beim Einlösen des Codes. Ein Mithörer im WLAN sieht weder Code noch Schlüssel noch Daten; ein untergeschobener Server fällt am Fingerabdruck auf. **Offen:** Wer den QR-Code fotografiert, bevor er benutzt wird, kann koppeln (2 Minuten, einmal); wer das Zertifikat samt Schlüssel vom Rechner stiehlt, kann sich als Server ausgeben (der Schlüssel liegt nur für Sie lesbar im Datenordner; läuft in 30 Tagen ab, dann wird ein neues erzeugt und neu gekoppelt). Tests: `tests/test_kopplung.py`, `tests/test_qr.py` (der QR-Code wird ohne Fremdcode im Dienst erzeugt und wurde für alle Größen mit dem QR-Leser von Apple gegengelesen). |

## Zusätzliche Schutzmaßnahmen im Server

`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` und eine
Content-Security-Policy: `default-src 'none'`; Skripte **nur mit Nonce** (je Antwort neu, keine Inline-Handler, kein `eval`),
`style-src 'unsafe-inline'` (die Seite setzt Style-Attribute), Bilder nur als `data:`, Verbindungen nur zur eigenen Adresse,
keine Einbettung in fremde Seiten. Datenantworten (`/status`, `/api/*`) erlauben gar keine Skripte.

## OpenHack-Befunde (optional, seit 21.12.2026)

Mit `sammler.py --openhack` gelangen Zusammenfassungen von Sicherheitsscans in `status.json` und damit ins Dashboard und zur
gekoppelten App. Befunde beschreiben Schwachstellen; deshalb übernimmt der Sammler je Befund nur Titel, Schwere, CWE, Datei,
Zeile und Prüfurteil, je Lauf außerdem Projektname, Modell, Phase, Zeiten, Token-Zahlen, eine gekürzte Fehlermeldung und beim
laufenden Scan den letzten Schritt (alle Texte gekürzt, Längen in `docs/datenformat.md`). Nie übernommen werden Codeausschnitte,
Datenflüsse, Abhilfetexte, Folgenbeschreibungen, die Erkundung des Projekts und die Liste gelesener Dateien. Pfade außerhalb
des Projekts (absolut, Laufwerksbuchstabe, `~`, URL, `..`) werden auf den Dateinamen gekürzt. Gelesen werden nur Dateien, die
wie ein OpenHack-Scan aufgebaut sind; symbolischen Links folgt der Sammler weder bei Dateien noch bei Ordnern, Dateien über
32 MiB überspringt er. Titel stammen vom KI-Modell und können kurze Codebegriffe enthalten. Wer auch das nicht auf anderen
Geräten sehen möchte, lässt die Option weg.

Die Anzeige (Dashboard, Menüleisten-App, iPhone-App) stellt Titel, Dateinamen und Fehlertexte nur als Text dar: im Dashboard
maskiert, in den Apps als reiner Text, nie als Seitenquelltext oder Link. Sie speichert nichts davon und leitet es nicht weiter;
die iPhone-App hält die Scans nur im Arbeitsspeicher, solange die Ansicht geladen ist. Ein fehlerhafter Abschnitt `openhack`
lässt den Rest der Anzeige unberührt (das Dashboard blendet die Karte aus, die App ignoriert ihn).

## Nicht geprüft

Mac-App mit Fenster (seit 0.10.0: liest `/status` nur von `127.0.0.1` und zeigt im Fenster die lokale Anzeige in einer WebKit-Ansicht; Links mit eigenem Fenster öffnet der Standardbrowser; noch nicht unabhängig geprüft), Menüleisten-App (nur lesender Zugriff auf `127.0.0.1`; der Quelltext wurde in der zweiten Prüfung gelesen: nur JSON, kein WebView), Reproduzierbarkeit der fertig gebauten Menüleisten-App (signiert und notarisiert, aber nicht aus dem Quelltext nachgebaut verglichen), Einzelansicht eines Auftrags im Fuzz-Test (nur im Code gelesen), Verhalten bei sehr großen Warteschlangen, Windows und Linux. Ein Port, den ein anderer lokaler Benutzer belegt, während der Dienst gestoppt ist, kann der Menüleiste fremde Inhalte zeigen (siehe 6).
