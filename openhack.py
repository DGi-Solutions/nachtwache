"""OpenHack-Läufe für die Nachtwache lesen (optional, nur lesend, nur Standardbibliothek).

OpenHack (https://github.com/openhackai/OpenHack) legt jeden Sicherheitsscan als JSON-Datei ab:
  <Arbeitsordner>/.openhack/projects/<Projekt>/scans/<id>.json   (während des Laufs zusätzlich <id>.lock)
Die Datei wird während des Laufs fortgeschrieben. Dieses Modul fasst die letzten Läufe für status.json zusammen:
Zustand, Phase, Laufzeit, Anfragen und Tokens, Befunde nach Schwere und eine kurze Befundliste.

Bewusst NICHT übernommen werden Belegausschnitte (evidence), Datenflüsse, Abhilfetexte und Pfade außerhalb des
Projekts: Befunde sind Schwachstellen, und status.json kann auf andere Geräte (Dashboard, iPhone) gehen.
Die Details bleiben in den OpenHack-Dateien auf dem Rechner.
"""
import datetime, glob, json, os, time

SCHWEREN = ('critical', 'high', 'medium', 'low', 'info')
MAX_DATEI = 32 * 1024 * 1024        # größere Dateien werden übersprungen
HAENGT_NACH_S = 45 * 60             # ohne Ende, ohne Sperrdatei und so lange unverändert: gilt als unterbrochen
_CACHE = {}                         # Pfad -> ((mtime_ns, size), Zusammenfassung)


def _kurz(s, n):
    s = ' '.join(str(s or '').split())
    return s if len(s) <= n else s[:n - 1] + '…'


def _zeit(s):
    """ISO-Zeit aus OpenHack (UTC, 'Z') → ISO mit lokaler Zeitzone; None, wenn nicht lesbar."""
    try:
        return datetime.datetime.fromisoformat(str(s).replace('Z', '+00:00')).astimezone().isoformat(timespec='seconds')
    except (TypeError, ValueError):
        return None


def _sekunden(s):
    try:
        return datetime.datetime.fromisoformat(str(s).replace('Z', '+00:00')).timestamp()
    except (TypeError, ValueError):
        return None


def _zahl(x):
    return x if isinstance(x, int) and not isinstance(x, bool) and x >= 0 else None


def _scan_dateien(ordner):
    """Akzeptiert den .openhack-Ordner, den Arbeitsordner darüber, einen Projektordner oder direkt den scans-Ordner."""
    o = os.path.abspath(os.path.expanduser(ordner))
    for muster in ('projects/*/scans/*.json', '.openhack/projects/*/scans/*.json', 'scans/*.json', '*.json'):
        treffer = [p for p in glob.glob(os.path.join(o, muster)) if os.path.isfile(p) and not os.path.islink(p)]
        if treffer:
            return treffer
    return []


def _relativ(datei):
    """Pfad innerhalb des gescannten Projekts; absolute Pfade oder solche mit .. werden auf den Dateinamen gekürzt."""
    if not datei:
        return ''
    n = os.path.normpath(str(datei).replace('\\', '/'))
    if os.path.isabs(n) or n == '..' or n.startswith('../'):
        return os.path.basename(n)
    return '' if n == '.' else n


def _zusammenfassen(j, pfad, mtime, jetzt):
    befunde = [b for b in (j.get('findings') or []) if isinstance(b, dict)]
    zaehler = {s: 0 for s in SCHWEREN}
    for b in befunde:
        if b.get('validation') != 'rejected' and b.get('severity') in zaehler:
            zaehler[b['severity']] += 1
    rang = {s: i for i, s in enumerate(SCHWEREN)}
    liste = sorted(befunde, key=lambda b: (b.get('validation') == 'rejected', rang.get(b.get('severity'), 9)))
    usage = j.get('usage') if isinstance(j.get('usage'), dict) else {}
    ausf = j.get('execution') if isinstance(j.get('execution'), dict) else {}
    ende = j.get('finishedAt')
    gesperrt = os.path.exists(pfad[:-5] + '.lock')
    laeuft = gesperrt or (not ende and jetzt - mtime < HAENGT_NACH_S)
    zustand = 'laeuft' if laeuft else (str(j.get('state') or 'unbekannt') if ende else 'unterbrochen')
    start = _sekunden(j.get('startedAt'))
    laufzeit = _zahl(ausf.get('elapsed'))
    if laeuft and start:
        laufzeit = int(jetzt - start)
    ereignisse = [e for e in (j.get('events') or []) if isinstance(e, dict)]
    d = {
        'id': _kurz(j.get('id') or os.path.basename(pfad)[:-5], 60),
        'projekt': _kurz(j.get('project'), 60),
        'modell': _kurz(j.get('model'), 80),
        'zustand': zustand,
        'phase': _kurz(j.get('phase'), 120),
        'start': _zeit(j.get('startedAt')),
        'ende': _zeit(ende),
        'laufzeit_s': laufzeit,
        'anfragen': _zahl(usage.get('requests')),
        'token_ein': _zahl(usage.get('input')),
        'token_aus': _zahl(usage.get('output')),
        'dateien': _zahl((j.get('inventory') or {}).get('files')) if isinstance(j.get('inventory'), dict) else None,
        'befunde': zaehler,
        'bestaetigt': sum(1 for b in befunde if b.get('validation') == 'confirmed'),
        'liste': [{'titel': _kurz(b.get('title'), 160), 'schwere': _kurz(b.get('severity'), 12), 'cwe': _kurz(b.get('cwe'), 20),
                   'datei': _kurz(_relativ(b.get('file')), 120),
                   'zeile': _zahl(b.get('line')), 'pruefung': _kurz(b.get('validation'), 20)} for b in liste[:20]],
    }
    if j.get('error') and not laeuft:
        d['fehler'] = _kurz(j['error'], 200)
    if laeuft and ereignisse:
        d['letztes_ereignis'] = {'zeit': _zeit(ereignisse[-1].get('at')), 'text': _kurz(ereignisse[-1].get('message'), 200)}
    return d


def lesen(ordner, anzahl=5):
    """Abschnitt 'openhack' für status.json: {'laufend': [...], 'letzte': [...]} (neueste zuerst)."""
    jetzt = time.time()
    laufend, fertig = [], []
    dateien = []
    for p in _scan_dateien(ordner):
        try:
            st = os.stat(p)
        except OSError:
            continue
        if st.st_size <= MAX_DATEI:
            dateien.append((st.st_mtime, st.st_mtime_ns, st.st_size, p))
    dateien.sort(reverse=True)
    for mtime, mtime_ns, groesse, p in dateien[:max(anzahl, 1) + 5]:
        schluessel = (mtime_ns, groesse)
        alt = _CACHE.get(p)
        if alt and alt[0] == schluessel and alt[1]['zustand'] != 'laeuft':
            d = alt[1]
        else:
            try:
                with open(p, encoding='utf-8') as f:
                    j = json.load(f)
                if not isinstance(j, dict):
                    continue
                d = _zusammenfassen(j, p, mtime, jetzt)
            except (OSError, ValueError):
                if not alt:          # Datei wird gerade geschrieben: letzten guten Stand behalten
                    continue
                d = alt[1]
            _CACHE[p] = (schluessel, d)
        (laufend if d['zustand'] == 'laeuft' else fertig).append(d)
    return {'stand': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
            'laufend': laufend, 'letzte': fertig[:anzahl]}
