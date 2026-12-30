# Datenformat

Das Dashboard liest zwei Quellen. Pfade stehen in `config.json` (`pfade.status_json`, `pfade.warteschlange`).

## status.json

Eine JSON-Datei, die Ihr Sammler etwa alle 5 Sekunden aktualisiert (atomar schreiben: Datei schreiben, dann umbenennen).
Zeiten sind ISO-8601 mit Zeitzone. Ein vollständiges Beispiel erzeugt `python3 demo/erzeuge_demo.py --einmal`.

| Feld | Inhalt |
|---|---|
| `stand` | Zeitpunkt der Datei |
| `ki` | `active_generations`, `queued_generations`, `emergency` (bool), `modell` (Liste aus `name`, `kontext`), `laedt` (bool, ein Modell wird gerade geladen); weitere Textfelder (z. B. `ollama: "active"`) erscheinen als Status-Plaketten. `ollama` heißt „die gewählte KI-Engine läuft“ und wird als „KI-Engine“ angezeigt; das optionale `engine` (`"ollama"` oder `"strata"`) ergänzt den Namen; optional `messung` (geplanter Test: `text`, `fertig`, `gesamt` (darf null sein), `seit` als Unixzeit) – dann zeigt die Seite Text und Fortschrittsbalken, und statt abgeschalteter Dienste (`inactive`, sonst rot) steht eine Zeile, dass der Arbeiter während des Tests aus ist |
| `tokens` | `live_aus_tok_s`, `kontext_token`, `letzte_ein` / `letzte_aus` (je `token`, `tok_s`, `zeit`), `heute_ein`, `heute_aus`, `heute_anfragen` (wachsen über den Tag). Meldet die Engine das Tempo erst am Ende einer Antwort, darf `live_aus_tok_s` währenddessen 0 sein: Bei `active_generations` > 0 zeigt die Anzeige dann „arbeitet“ |
| `gpu` | `temp_c`, `auslastung_pct`, `vram_mib`, `vram_gesamt_mib`, `leistung_w`, `takt_mhz`, `luefter_pct`; optional zur Karte selbst: `name`, `treiber`, `leistung_max_w`, `takt_max_mhz`, `speichertakt_mhz` (aktueller Speichertakt), `speichertakt_max_mhz`, `pcie_gen`, `pcie_breite`, `kerne` (Apple) |
| `system` | `last` (Liste: 1/5/15 min), `kerne`, optional `cpu_modell` und `ram_takt_mts` (Speichertakt in MT/s), `cpu_druck_pct`, `cpu_pct` (Auslastung in Prozent), `cpu_w` (Leistungsaufnahme des Prozessors), `nas_w` und `nas_w_quelle` (Leistungsaufnahme des ganzen Geräts und woher der Wert stammt), `ram_frei_gib`, `ram_gesamt_gib`, `swap_belegt_gib` |
| `nas_luefter` | optional: `stufe`, `sys_rpm` (Systemlüfter; ältere Quellen liefern ihn als `rpm`), `cpu_rpm` (Prozessorlüfter, optional; `null` = noch nicht geliefert), `cpu_c` (Prozessortemperatur, optional), `sys_max_rpm` und `cpu_max_rpm` (Höchstdrehzahlen, optional; auch über `luefter_max` in der config.json), `grund`, `system_c`, `nvme_c`, `hdd_c`, `stand` |
| `warteschlange` | `pausiert`, `laeuft` (Liste), `wartend` (Zahl), `wartend_liste` (Reihenfolge der Tagesaufträge), `heute_fertig`, `heute_fehler`, `heute_zurueckgestellt`, `letzte`, `projekte` (je Projekt-Key: `wartend`, `laeuft`, `heute_fertig`, `heute_fehler`, `heute_zurueckgestellt`) |
| `nacht` | Freitext zur Nachtplanung |
| `openhack` | optional, nur mit `sammler.py --openhack`: laufende und letzte Sicherheitsscans, siehe [unten](#openhack-optional) |
| `tafel` | optional: Aufgabentafel, `karten` (Liste mit `nr`, `spalte` (`Offen`, `Arbeit`, `Wartet`, `Fertig`), `fuer`, `titel`, `ziel`, `abnahme`, `stand`, `schritt`, `geaendert`) und `fehler`. Ohne Karten bleibt der Abschnitt ausgeblendet |
| `claude_verbrauch` | optional: Claude-Verbrauch zu Listenpreisen in US-Dollar, `usd_heute`, `usd_monat`, `umfang` (kurzer Hinweis, was gezählt ist). Fehlt das Feld, vergleicht die dritte Ersparnis-Kachel wie bisher mit dem Abopreis |
| `verlauf` | Liste von Messpunkten `{t (Unix-Sekunden), ein_tok_s, aus_tok_s, gpu_c, gpu_pct, gpu_luefter, last, cpu_druck}`, etwa alle 12 s, die letzten ca. 2 Stunden |

Einträge in `laeuft`, `wartend_liste` und `letzte`: `id`, `von`, `projekt`, `modus`, `ziel`, `frist_s`, `gestartet`, `fertig`,
`rc`, `dauer_s` (bei `laeuft` zusätzlich `laeuft_s`).


### `openhack` (optional)

Vom Sammler aus den Ergebnisdateien von [OpenHack](https://github.com/openhackai/OpenHack) zusammengefasst
(`.openhack/projects/*/scans/*.json`, nur lesend). `letzte` enthält je Ziel (`projekt`) nur den neuesten beendeten Lauf, höchstens 40 Ziele:

```json
"openhack": {
  "stand": "2026-12-21T10:55:00+01:00",
  "laufend": [ { …wie unten, mit "zustand": "laeuft" und "letztes_ereignis": {"zeit": "…", "text": "coordinator: …"} } ],
  "letzte": [ {
    "id": "1797844614382-7852e37e", "projekt": "shop", "modell": "qwen3:30b",
    "zustand": "complete", "phase": "Source assignments complete",
    "start": "2026-12-21T10:16:54+01:00", "ende": "2026-12-21T10:53:20+01:00", "laufzeit_s": 2185,
    "anfragen": 21, "token_ein": 106583, "token_aus": 86260, "dateien": 1,
    "befunde": {"critical": 0, "high": 0, "medium": 0, "low": 3, "info": 0}, "bestaetigt": 0,
    "liste": [ {"titel": "…", "schwere": "low", "cwe": "CWE-538", "datei": "contact.php", "zeile": 73, "pruefung": "uncertain"} ],
    "fehler": "nur bei abgebrochenen Läufen, gekürzt"
  } ]
}
```

| Feld | Inhalt |
|---|---|
| `zustand` | `laeuft` (in den letzten 45 min fortgeschrieben und noch ohne Ende oder mit Sperrdatei), sonst der Endzustand von OpenHack (`complete`, `partial`, …), `unterbrochen` (ohne Ende, seit 45 min unverändert) oder `haengt` (ebenso, aber die Sperrdatei von OpenHack liegt noch da) |
| `laufzeit_s` | bei laufenden Scans seit dem Start, sonst die von OpenHack gemessene Arbeitszeit |
| `befunde` | Anzahl je Schwere ohne von OpenHack verworfene Befunde (`pruefung: "rejected"`) |
| `liste` | höchstens 20 Befunde, schwerste zuerst, verworfene zuletzt; ohne Codeausschnitte, Datenflüsse und Abhilfetexte |
| `letzte` | höchstens 5 abgeschlossene Läufe, neueste zuerst |

Textlängen: `projekt` 60, `modell` 80, `phase` 120, `titel` 160, `datei` 120, `fehler` und `letztes_ereignis.text` 200 Zeichen.
Gelesen werden nur Dateien, die wie ein OpenHack-Scan aufgebaut sind (Felder `startedAt` und `state`); eine fehlerhafte
Datei wird übersprungen. Fehlt der Ordner oder ist er leer, sind beide Listen leer. Kann der Sammler den Abschnitt nicht lesen, steht dort
`fehler` und beide Listen sind leer; der Rest von `status.json` bleibt unberührt.

## Warteschlange

Drei Ordner unter `pfade.warteschlange`: `laeuft/`, `neu/`, `fertig/`. Pro Auftrag eine Datei `<id>.json`,
die `id` hat die Form `wJJJJMMTT-HHMMSS-xxxxxx` (sechs Hexziffern).

| Feld | Inhalt |
|---|---|
| `id`, `prio`, `fenster` | `fenster: "nacht"` markiert Aufträge für die Nachtschicht (Ordner `neu/`) |
| `von` | Absender; der Teil nach dem letzten `/` ist der Projekt-Key (z. B. `Tag/projekt-a`) |
| `modus`, `repo`, `frist` (Sekunden), `erstellt`, `gestartet`, `fertig`, `dauer_s`, `versuch`, `wiederholt` | Metadaten |
| `text` | Auftragstext; eine Zeile `Ziel: …` dient als Titel |
| `antwort` | Ergebnis des Arbeiters |
| `fortschritt` | Optional, nur im Ordner `laeuft/`: vom Arbeiter selbst gemeldeter Stand `pct` darf `null` sein, wenn nur der Schritt bekannt ist. Optional `schritt_seit` (ISO 8601): seit wann der Schritt unverändert ist. `{"pct": 35, "schritt": "Entwurf geschrieben", "rest_s": 900, "stand": "2026-12-15T14:31:00+01:00"}`. `pct` ganze Zahl 0–100, `schritt` Text (max. 120 Zeichen), `rest_s` geschätzte Restdauer in Sekunden oder `null`, `stand` Zeitpunkt der Meldung mit Zeitzone. Alle Felder sind optional; ungültige Werte werden verworfen. Das Dashboard zeigt sie unter dem Zeitbalken (ab 10 Minuten ohne neue Meldung als „veraltet“ markiert). Der Arbeiter sollte atomar schreiben (temporäre Datei, dann umbenennen) |
| `rc` | 0 = fertig; `-15` = abgebrochen (Frist oder Stopp); jeder andere Wert = Fehler |

Zuordnung der Kategorien: `laeuft/` → läuft; `neu/` → wartend (oder Nacht); `fertig/` mit `rc` 0 → fertig, sonst Fehler.
**Zurückgestellt** (kein Fehler) sind Aufträge mit `rc` 5 und dem Antworttext „zurück in den Vorrat“ sowie Fehlschläge, zu denen
derselbe Auftrag erneut eingereicht wurde und wartet, läuft oder erfolgreich war (siehe `_bereinige` in `auftraege.py`).
