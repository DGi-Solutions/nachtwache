# Sicherheit / Security policy

## Schwachstelle melden · Reporting a vulnerability

Bitte **nicht** als öffentliches Issue melden. Nutzen Sie stattdessen auf GitHub
*Security → Report a vulnerability* (privates Melden). Please do not open a public issue; use GitHub's
private vulnerability reporting under the *Security* tab of this repository.

Was wir tun:

- Eingangsbestätigung innerhalb von 7 Tagen.
- Einschätzung und Rückmeldung innerhalb von 14 Tagen, bei bestätigten Lücken ein Korrekturplan.
- Koordinierte Veröffentlichung: Ziel sind 90 Tage ab Meldung, früher, wenn eine Korrektur bereitsteht.
  Gerne nennen wir Sie in der Mitteilung (*Security Advisory*), wenn Sie das möchten.
- Wir zahlen keine Prämien.

## Unterstützte Versionen

Nur der aktuelle Stand des Zweigs `main` bzw. das jüngste Release.

## Geltungsbereich

Im Geltungsbereich: der Dashboard-Server (`server.py`, `auftraege.py`, `verlauf.py`, `konfig.py`), die Oberfläche
(`index.html`), die Menüleisten-App (`menubar/`), das Installationsskript (`installer/`) und die Demo-Werkzeuge.

Nicht im Geltungsbereich: Schwachstellen in Python, macOS, OpenSSH oder in Ihrem eigenen Sammler/Ihrer Konfiguration,
sowie Angriffe, die bereits vollen Zugriff auf Ihr Benutzerkonto voraussetzen.

## Was wir bereits geprüft haben

Eine **interne** Analyse steht in [docs/bedrohungsmodell.md](docs/bedrohungsmodell.md), samt automatischer Tests
(`python3 -m unittest discover -s tests -v`, der Fuzz-Test der Oberfläche braucht Chrome). Der Stand 0.1.0 wurde danach von einer
zweiten, vom Entwickler getrennten internen Stelle geprüft (0 hohe, 1 mittlere, 8 niedrige Funde); alle Funde sind in 0.1.1
behoben, die Einzelheiten stehen im Bedrohungsmodell. Das ist kein unabhängiges externes Audit und keine Zertifizierung.
