"""OpenHack-Läufe für die Nachtwache lesen (optional, nur lesend, nur Standardbibliothek).

OpenHack (https://github.com/openhackai/OpenHack) legt jeden Sicherheitsscan als JSON-Datei ab:
  <Arbeitsordner>/.openhack/projects/<Projekt>/scans/<id>.json   (während des Laufs zusätzlich <id>.lock)
Die Datei wird während des Laufs fortgeschrieben. Dieses Modul fasst die letzten Läufe für status.json zusammen:
Zustand, Phase, Laufzeit, Anfragen und Tokens, Befunde nach Schwere und eine kurze Befundliste.

Bewusst NICHT übernommen werden Belegausschnitte (evidence), Datenflüsse, Abhilfetexte und Pfade außerhalb des
Projekts: Befunde sind Schwachstellen, und status.json kann auf andere Geräte (Dashboard, iPhone) gehen.
Die Details bleiben in den OpenHack-Dateien auf dem Rechner.
Gelesen werden nur Dateien unter .../projects/*/scans/ bzw. einem angegebenen scans-Ordner, die wie ein OpenHack-Scan
aussehen (Felder startedAt und state); symbolische Links werden weder für Dateien noch für Ordner verfolgt.
"""
import datetime, glob, json, os, re, stat, time

SCHWEREN = ('critical', 'high', 'medium', 'low', 'info')
MAX_DATEI = 32 * 1024 * 1024        # größere Dateien werden übersprungen
MAX_SCANS = 400                     # so viele Ergebnisdateien werden höchstens betrachtet, neueste zuerst
HAENGT_NACH_S = 45 * 60             # ohne Ende, ohne Sperrdatei und so lange unverändert: gilt als unterbrochen
_CACHE = {}                         # Pfad -> ((mtime_ns, size), Zusammenfassung)


def _kurz(s, n):
    s = ' '.join(str(s or '').split())
    return s if len(s) <= n else s[:n - 1] + '…'


def _zeit(s):
    """ISO-Zeit aus OpenHack (UTC, 'Z') → ISO mit lokaler Zeitzone; None, wenn nicht lesbar."""
    try:
        return datetime.datetime.fromisoformat(str(s).replace('Z', '+00:00')).astimezone().isoformat(timespec='seconds')
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _sekunden(s):
    try:
        return datetime.datetime.fromisoformat(str(s).replace('Z', '+00:00')).timestamp()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _zahl(x):
    return x if isinstance(x, int) and not isinstance(x, bool) and x >= 0 else None


def _scan_dateien(ordner):
    """Akzeptiert den Arbeitsordner (mit .openhack/), den .openhack-Ordner, einen Projektordner oder direkt einen scans-Ordner.
    Nur echte Dateien innerhalb des angegebenen Ordners; Links auf Dateien oder Ordner werden nicht verfolgt."""
    o = os.path.realpath(os.path.expanduser(ordner))
    muster = ['projects/*/scans/*.json', '.openhack/projects/*/scans/*.json', 'scans/*.json']
    if os.path.basename(o) == 'scans':
        muster.append('*.json')
    for m in muster:
        treffer = []
        for p in glob.glob(os.path.join(o, m)):
            if os.path.realpath(p) == os.path.join(o, os.path.relpath(p, o)) and os.path.isfile(p):
                treffer.append(p)
        if treffer:
            return treffer
    return []


def _ist_scan(j):
    return isinstance(j, dict) and 'startedAt' in j and 'state' in j


def _lies_json(p):
    fd = os.open(p, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
    with os.fdopen(fd, 'rb') as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_DATEI:
            raise ValueError('keine passende Datei')
        return json.loads(f.read(MAX_DATEI + 1).decode('utf-8'))


def _relativ(datei):
    """Pfad innerhalb des gescannten Projekts. Absolute Pfade (auch Windows-Laufwerke und UNC), ~, URLs und Pfade mit ..
    werden auf den Dateinamen gekürzt."""
    if not datei or not isinstance(datei, str):
        return ''
    roh = datei.replace('\\', '/')
    n = os.path.normpath(roh)
    if (os.path.isabs(n) or n == '..' or n.startswith('../') or roh.startswith('~') or re.match(r'^[A-Za-z][A-Za-z0-9+.-]*:', roh)):
        return os.path.basename(n.rstrip('/'))
    return '' if n == '.' else n


def _zusammenfassen(j, pfad, mtime, jetzt):
    befunde = [b for b in j.get('findings') if isinstance(b, dict)] if isinstance(j.get('findings'), list) else []
    sev = lambda b: b.get('severity') if isinstance(b.get('severity'), str) else ''
    zaehler = {s: 0 for s in SCHWEREN}
    for b in befunde:
        if b.get('validation') != 'rejected' and sev(b) in zaehler:
            zaehler[sev(b)] += 1
    rang = {s: i for i, s in enumerate(SCHWEREN)}
    liste = sorted(befunde, key=lambda b: (b.get('validation') == 'rejected', rang.get(sev(b), 9)))
    usage = j.get('usage') if isinstance(j.get('usage'), dict) else {}
    ausf = j.get('execution') if isinstance(j.get('execution'), dict) else {}
    ende = j.get('finishedAt')
    gesperrt = os.path.exists(pfad[:-5] + '.lock')
    frisch = jetzt - mtime < HAENGT_NACH_S
    laeuft = not ende and frisch or (gesperrt and frisch)
    if laeuft:
        zustand = 'laeuft'
    elif ende:
        zustand = _kurz(j.get('state') or 'unbekannt', 30)
    else:
        zustand = 'haengt' if gesperrt else 'unterbrochen'
    start = _sekunden(j.get('startedAt'))
    laufzeit = _zahl(ausf.get('elapsed'))
    if laeuft and start:
        laufzeit = int(jetzt - start)
    ereignisse = [e for e in j.get('events') if isinstance(e, dict)] if isinstance(j.get('events'), list) else []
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
        'liste': [{'titel': _kurz(b.get('title'), 160), 'schwere': _kurz(sev(b), 12), 'cwe': _kurz(b.get('cwe'), 20),
                   'datei': _kurz(_relativ(b.get('file')), 120),
                   'zeile': _zahl(b.get('line')), 'pruefung': _kurz(b.get('validation'), 20)} for b in liste[:20]],
    }
    if j.get('error') and not laeuft:
        d['fehler'] = _kurz(j['error'], 200)
    if laeuft and ereignisse:
        d['letztes_ereignis'] = {'zeit': _zeit(ereignisse[-1].get('at')), 'text': _kurz(ereignisse[-1].get('message'), 200)}
    return d


def lesen(ordner, anzahl=40):
    """Abschnitt 'openhack' für status.json: {'laufend': [...], 'letzte': [...]} (neueste zuerst).

    'letzte' enthält je Ziel (Projekt) nur den neuesten beendeten Lauf, höchstens 'anzahl' Ziele. So bleibt eine Nacht mit vielen
    Zielen vollständig sichtbar, und wiederholte Läufe eines Ziels verdrängen die anderen nicht."""
    jetzt = time.time()
    laufend, fertig, ziele = [], [], set()
    dateien = []
    for p in _scan_dateien(ordner):
        try:
            st = os.stat(p)
        except OSError:
            continue
        if st.st_size <= MAX_DATEI:
            dateien.append((st.st_mtime, st.st_mtime_ns, st.st_size, p))
    dateien.sort(reverse=True)
    for mtime, mtime_ns, groesse, p in dateien[:MAX_SCANS]:
        if len(fertig) >= max(anzahl, 1):
            break
        schluessel = (mtime_ns, groesse)
        alt = _CACHE.get(p)
        if alt and alt[0] == schluessel and alt[1]['zustand'] != 'laeuft':
            d = alt[1]
        else:
            try:
                j = _lies_json(p)
                if not _ist_scan(j):
                    continue
                d = _zusammenfassen(j, p, mtime, jetzt)
            except Exception:        # eine fehlerhafte Datei darf die übrigen nicht verdrängen
                if not alt:          # Datei wird gerade geschrieben: letzten guten Stand behalten
                    continue
                d = alt[1]
                if d['zustand'] == 'laeuft' and jetzt - mtime >= HAENGT_NACH_S:   # bleibt sie kaputt, nicht ewig „läuft“
                    d = {k: v for k, v in d.items() if k != 'letztes_ereignis'}
                    d['zustand'] = 'haengt'
            _CACHE[p] = (schluessel, d)
        if d['zustand'] == 'laeuft':
            laufend.append(d)
        elif d['projekt'] not in ziele:
            ziele.add(d['projekt'])
            fertig.append(d)
    return {'stand': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
            'laufend': laufend, 'letzte': fertig[:anzahl]}
