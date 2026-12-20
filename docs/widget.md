# Widget (iPhone, Sperrbildschirm)

Nachtwache kann einen kleinen Lese-Endpunkt anbieten, den die iOS-App und ihre Widgets abfragen. **Standardmäßig ist er aus.**

## Was er preisgibt
`GET /api/widget` liefert nur Zahlen und ein Zustandswort, keine Auftragstexte, Projektnamen, Pfade oder Hostnamen:

```json
{"v":1,"arbeiter":"Arbeiter","zustand":"arbeitet","laeuft":1,"laeuft_min":42,"wartend":52,
 "heute":{"fertig":23,"fehler":1,"zurueckgestellt":59},"tok_s":21.3,"aktiv":1,"gpu_pct":100,"gpu_c":69,
 "alter_s":4,"jetzt":1797773459}
```

`zustand`: `arbeitet` · `bereit` (nichts zu tun) · `steht` (nichts läuft, es wartet aber etwas: bei Dauer hängt der Arbeiter) ·
`pausiert` · `notfall` · `gestoert` (die Quelle liefert seit über 90 s nichts Neues) · `keine_daten`.
`arbeiter` ist der Anzeigename aus `config.json` (z. B. „Clawbot“ oder „Hermes“).

## Einschalten
1. `python3 widget_token.py` ausführen. Es zeigt einen Zugriffsschlüssel und die Zeile für die Konfiguration. Den Schlüssel tragen Sie in die App ein, in `config.json` kommt nur dessen Hash:
   `"widget": { "token_sha256": "…", "lauschen": "" }`
2. Erreichbarkeit, Sie haben die Wahl:
   - **Nur im Heimnetz:** `"lauschen": "192.168.1.20:8788"` (konkrete Adresse des Rechners, nicht `0.0.0.0`). Dieser zusätzliche Anschluss liefert ausschließlich `/api/widget`. Übertragung unverschlüsselt (HTTP) im eigenen Netz.
   - **Auch unterwegs:** Ihr eigener Tunnel (Cloudflare Tunnel mit Zugangssperre, Tailscale Serve, VPN) auf den Hauptanschluss `127.0.0.1:8787`; der Hostname kommt unter `erlaubte_hosts` in die Konfiguration. Nehmen Sie HTTPS.
3. Dienst neu starten.

Der Zugriffsschlüssel wird als `Authorization: Bearer …` gesendet; falsch oder fehlend ergibt 401 (mit kurzer Verzögerung), ohne Konfiguration 404.
