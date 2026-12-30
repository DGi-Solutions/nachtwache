#!/usr/bin/env python3
"""Nachtwache-Sammler: schreibt alle paar Sekunden eine status.json für das Dashboard.

Nur Python 3 mit Standardbibliothek, nur lesend. Sammelt:
- Ollama: geladenes Modell (/api/ps) und das Tempo aus dem Ollama-Protokoll
  (macOS: ~/.ollama/logs/server.log, Linux: journalctl -u ollama),
- Grafikkarte: NVIDIA über nvidia-smi, Apple Silicon über ioreg (nur Auslastung und Speicher),
- System: Last, Arbeitsspeicher, Swap,
- optional eine Warteschlange im Format aus docs/datenformat.md (Ordner neu/, laeuft/, fertig/),
- optional OpenHack-Sicherheitsscans (Läufe, Fortschritt, Befunde nach Schwere; siehe openhack.py).

Aufruf:
  python3 sammler.py                         # schreibt nach ~/.local/share/nachtwache/sammler/status.json
  python3 sammler.py --einmal                # einmal sammeln, ausgeben, beenden (zum Ausprobieren)
  python3 sammler.py --warteschlange ORDNER  # zusätzlich eigene Aufträge zählen
  python3 sammler.py --openhack ORDNER       # zusätzlich OpenHack-Scans zeigen (Arbeitsordner oder .openhack)
Weitere Optionen: --ausgabe DATEI, --ollama URL, --log DATEI|journal|aus, --intervall SEKUNDEN.
"""
import argparse, collections, datetime, glob, json, os, platform, re, shutil, subprocess, sys, threading, time, urllib.request

RX_TG = re.compile(r'print_timing: id +\d+ \| task (\d+) \| n_gen = +(\d+), tg = +([0-9.]+) t/s, tg_3s = +([0-9.]+) t/s')
RX_SUM = re.compile(r'(prompt eval|       eval) time = +([0-9.]+) ms / +(\d+) tokens')
RX_NT = re.compile(r'n_tokens = (\d+)')
MAC = platform.system() == 'Darwin'

lock = threading.Lock()
S = {'live_aus': 0.0, 'live_t': 0.0, 'kontext': 0, 'letzte_ein': None, 'letzte_aus': None,
     'heute_ein': 0, 'heute_aus': 0, 'heute_anfragen': 0, 'tag': None,
     'eimer_ein': 0, 'eimer_aus': 0, 'eimer_aus_s': 0.0, 'protokoll': 'aus'}
VERLAUF = collections.deque(maxlen=720)          # 2 h in 10-s-Schritten


def tag():
    return datetime.date.today().isoformat()


def zeile(l, nachlesen=False):
    """Eine Zeile aus dem Ollama-Protokoll auswerten (llama.cpp-Zeitmeldungen)."""
    with lock:
        if S['tag'] != tag():
            S.update(tag=tag(), heute_ein=0, heute_aus=0, heute_anfragen=0)
        m = RX_TG.search(l)
        if m:
            if not nachlesen:
                S.update(live_aus=float(m.group(4)), live_t=time.time())
            return
        m = RX_SUM.search(l)
        if m:
            ms, n = float(m.group(2)), int(m.group(3))
            r = n / (ms / 1000) if ms > 0 else 0.0
            zeit = None if nachlesen else time.strftime('%H:%M:%S')
            if m.group(1) == 'prompt eval':
                S['heute_ein'] += n; S['heute_anfragen'] += 1; S['eimer_ein'] += 0 if nachlesen else n
                if n >= 50: S['letzte_ein'] = {'token': n, 'tok_s': round(r, 1), 'zeit': zeit}
            else:
                S['heute_aus'] += n
                if not nachlesen: S['eimer_aus'] += n; S['eimer_aus_s'] += ms / 1000
                if n >= 20: S['letzte_aus'] = {'token': n, 'tok_s': round(r, 1), 'zeit': zeit}
            return
        m = RX_NT.search(l)
        if m:
            S['kontext'] = int(m.group(1))


def protokoll_quelle(wahl):
    if wahl == 'aus':
        return None
    if wahl and wahl != 'journal':
        return ('datei', os.path.expanduser(wahl))
    if wahl == 'journal' or (not MAC and shutil.which('journalctl')):
        return ('journal', 'ollama')
    p = os.path.expanduser('~/.ollama/logs/server.log')
    return ('datei', p) if MAC else None


def journal_folgen(unit):
    try:
        alt = subprocess.run(['journalctl', '-u', unit, '--since', 'today', '--no-pager', '-o', 'cat'],
                             capture_output=True, text=True, timeout=120, errors='replace').stdout
        for l in alt.splitlines(): zeile(l, nachlesen=True)
    except Exception:
        pass
    while True:
        p = subprocess.Popen(['journalctl', '-u', unit, '-f', '-n', '0', '--no-pager', '-o', 'cat'],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors='replace')
        for l in p.stdout: zeile(l)
        time.sleep(5)


def datei_folgen(pfad):
    """Wie tail -F: ab dem Ende lesen, nach Umbenennen oder Kürzen (Ollama-Neustart) neu öffnen."""
    f, ino = None, None
    while True:
        try:
            st = os.stat(pfad)
            if f is None or st.st_ino != ino or st.st_size < f.tell():
                if f: f.close()
                f = open(pfad, 'r', errors='replace'); ino = st.st_ino
                if not S.get('_erstmals_offen'):
                    f.seek(0, os.SEEK_END); S['_erstmals_offen'] = True
            l = f.readline()
            if l:
                zeile(l); continue
        except OSError:
            f = None
        time.sleep(0.5)


def lauf(*cmd, timeout=10):
    return subprocess.run(list(cmd), capture_output=True, text=True, timeout=timeout).stdout


def gpu_daten_nvidia():
    """Feste Angaben zur Karte. Eigene Abfrage, damit ein unbekanntes Feld die Messwerte nicht mitreißt."""
    try:
        o = lauf('nvidia-smi', '--query-gpu=name,driver_version,power.limit,clocks.max.sm,clocks.max.memory,'
                 'pcie.link.gen.max,pcie.link.width.current', '--format=csv,noheader,nounits').strip().splitlines()[0]
        name, treiber, watt, takt, speichertakt, gen, breite = [x.strip() for x in o.split(', ')]
    except Exception:
        return {}

    def zahl(x):
        try:
            return int(float(x))
        except ValueError:
            return None
    d = {'name': name, 'treiber': treiber, 'leistung_max_w': zahl(watt), 'takt_max_mhz': zahl(takt),
         'speichertakt_max_mhz': zahl(speichertakt), 'pcie_gen': zahl(gen), 'pcie_breite': zahl(breite)}
    return {k: v for k, v in d.items() if v not in (None, '', '[N/A]', '[Not Supported]')}


def gpu_daten_mac():
    d = {}
    try:
        d['name'] = lauf('sysctl', '-n', 'machdep.cpu.brand_string').strip()
        m = re.search(r'"gpu-core-count"\s*=\s*(\d+)', lauf('ioreg', '-r', '-d', '1', '-c', 'IOAccelerator'))
        if m:
            d['kerne'] = int(m.group(1))
    except Exception:
        pass
    return d


def gpu():
    if shutil.which('nvidia-smi'):
        try:
            o = lauf('nvidia-smi', '--query-gpu=temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw,clocks.sm,fan.speed,clocks.mem',
                     '--format=csv,noheader,nounits').strip().splitlines()[0].split(', ')
            zahl = lambda x, f=int: f(x) if x.strip().replace('.', '', 1).isdigit() else None
            return {**gpu_daten_nvidia(), 'temp_c': zahl(o[0]), 'auslastung_pct': zahl(o[1]), 'vram_mib': zahl(o[2]), 'vram_gesamt_mib': zahl(o[3]),
                    'leistung_w': zahl(o[4], lambda x: round(float(x), 1)), 'takt_mhz': zahl(o[5]), 'luefter_pct': zahl(o[6]), 'speichertakt_mhz': zahl(o[7])}
        except Exception as e:
            return {'fehler': str(e)[:80]}
    if MAC:
        # Apple Silicon: Auslastung und belegter Grafikspeicher ohne Administratorrechte; Temperatur nur mit powermetrics (root), daher leer.
        try:
            t = lauf('ioreg', '-r', '-d', '1', '-c', 'IOAccelerator')
            u = re.search(r'"Device Utilization %"=(\d+)', t)
            m = re.search(r'"In use system memory"=(\d+)', t)
            ges = int(lauf('sysctl', '-n', 'hw.memsize').strip() or 0)
            return {**gpu_daten_mac(), 'temp_c': None, 'auslastung_pct': int(u.group(1)) if u else None,
                    'vram_mib': int(m.group(1)) // 2**20 if m else None, 'vram_gesamt_mib': ges // 2**20 or None,
                    'leistung_w': None, 'takt_mhz': None, 'luefter_pct': None}
        except Exception as e:
            return {'fehler': str(e)[:80]}
    return {'fehler': 'keine unterstützte Grafikkarte gefunden'}


def cpu_modell():
    """Name des Prozessors, sonst None."""
    try:
        if os.path.exists('/proc/cpuinfo'):
            m = re.search(r'^model name\s*:\s*(.+)$', open('/proc/cpuinfo').read(), re.M)
            return m.group(1).strip() if m else None
        if MAC:
            return lauf('sysctl', '-n', 'machdep.cpu.brand_string').strip() or None
    except Exception:
        pass
    return None


def ram_takt():
    """Eingestellter Speichertakt in MT/s (Linux mit udev, ohne Root), sonst None."""
    if not os.path.exists('/sys/devices/virtual/dmi/id'):
        return None
    try:
        t = lauf('udevadm', 'info', '-q', 'property', '-p', '/devices/virtual/dmi/id')
        werte = [int(x) for x in re.findall(r'^MEMORY_DEVICE_\d+_CONFIGURED_SPEED_MTS=(\d+)$', t, re.M) if int(x) > 0]
        return min(werte) if werte else None
    except Exception:
        return None


CPU_MESSUNG = [None]  # letzter Stand aus /proc/stat, die Auslastung ist der Unterschied zum vorigen Abruf


def cpu_pct():
    try:
        if os.path.exists('/proc/stat'):
            with open('/proc/stat') as f:
                w = [int(x) for x in f.readline().split()[1:9]]
            gesamt, ruhe = sum(w), w[3] + w[4]
            alt, CPU_MESSUNG[0] = CPU_MESSUNG[0], (gesamt, ruhe)
            if alt and gesamt > alt[0]:
                return max(0, min(100, round(100 * (1 - (ruhe - alt[1]) / (gesamt - alt[0])))))
        elif MAC:
            summe = sum(float(x.replace(',', '.')) for x in lauf('ps', '-A', '-o', '%cpu=').split())
            return min(100, round(summe / os.cpu_count()))
    except Exception:
        pass
    return None


def system():
    last = [round(x, 2) for x in os.getloadavg()]
    d = {'last': last, 'cpu_pct': cpu_pct(), 'kerne': os.cpu_count(), 'cpu_modell': cpu_modell(), 'ram_takt_mts': ram_takt(), 'cpu_druck_pct': None, 'ram_frei_gib': None, 'ram_gesamt_gib': None, 'swap_belegt_gib': None}
    try:
        if os.path.exists('/proc/meminfo'):
            mi = {k: int(v.split()[0]) for k, v in (l.split(':', 1) for l in open('/proc/meminfo'))}
            d.update(ram_frei_gib=round(mi['MemAvailable'] / 2**20, 1), ram_gesamt_gib=round(mi['MemTotal'] / 2**20, 1),
                     swap_belegt_gib=round((mi['SwapTotal'] - mi['SwapFree']) / 2**20, 1))
            if os.path.exists('/proc/pressure/cpu'):
                d['cpu_druck_pct'] = float(open('/proc/pressure/cpu').readline().split()[1].split('=')[1])
        elif MAC:
            ges = int(lauf('sysctl', '-n', 'hw.memsize').strip())
            vm = lauf('vm_stat'); seite = int(re.search(r'page size of (\d+)', vm).group(1))
            frei = sum(int(re.search(r'%s:\s+(\d+)' % k, vm).group(1)) for k in ('Pages free', 'Pages inactive', 'Pages speculative'))
            sw = re.search(r'used = ([0-9.]+)M', lauf('sysctl', '-n', 'vm.swapusage'))
            d.update(ram_frei_gib=round(frei * seite / 2**30, 1), ram_gesamt_gib=round(ges / 2**30, 1),
                     swap_belegt_gib=round(float(sw.group(1)) / 1024, 1) if sw else None)
    except Exception:
        pass
    return d


def ki(ollama):
    r = {'active_generations': 0, 'queued_generations': 0, 'emergency': False, 'modell': None}
    try:
        ps = json.load(urllib.request.urlopen(ollama.rstrip('/') + '/api/ps', timeout=5)).get('models') or []
        r['modell'] = [{'name': m.get('name'), 'kontext': m.get('context_length')} for m in ps]
        r['ollama'] = 'active'
    except Exception:
        r['ollama'] = 'nicht erreichbar'
    with lock:
        if time.time() - S['live_t'] < 8: r['active_generations'] = 1
        r['protokoll'] = S['protokoll']
    return r


def lies(p):
    try:
        with open(p) as f: return json.load(f)
    except Exception:
        return None


def ziel(j):
    t = j.get('text') or ''
    m = re.search(r'Ziel:\s*(.+)', t)
    return (m.group(1) if m else t)[:110].replace('\n', ' ').strip()


def projekt(j, keys):
    v = (j.get('von') or '').split('/')[-1].lower()
    return v if v in keys else 'sonstige'


def kurz(j, keys):
    return {'id': j.get('id'), 'von': j.get('von'), 'projekt': projekt(j, keys), 'modus': j.get('modus'), 'ziel': ziel(j),
            'frist_s': j.get('frist'), 'gestartet': j.get('gestartet'), 'fertig': j.get('fertig'), 'rc': j.get('rc'),
            'dauer_s': j.get('dauer_s'), 'prio': j.get('prio')}


def warteschlange(q, keys):
    leer = {'pausiert': False, 'laeuft': [], 'wartend': 0, 'wartend_liste': [], 'heute_fertig': 0, 'heute_fehler': 0,
            'heute_zurueckgestellt': 0, 'letzte': [], 'projekte': {}}
    if not q or not os.path.isdir(q):
        return leer
    ordner = lambda d: [j for j in (lies(p) for p in glob.glob(os.path.join(q, d, '*.json'))) if isinstance(j, dict)]
    neu, lauf_, grenze = ordner('neu'), ordner('laeuft'), time.time() - 3 * 86400
    neu.sort(key=lambda j: j.get('erstellt') or '')
    alle3 = [j for j in (lies(p) for p in glob.glob(os.path.join(q, 'fertig', '*.json')) if os.path.getmtime(p) > grenze) if isinstance(j, dict)]
    offen = {ziel(j) for j in neu + lauf_}
    def zurueck(j):     # wie docs/datenformat.md: rc 5 oder Fehlschlag mit Nachfolger gilt nicht als Fehler
        if not j.get('rc') or j.get('rc') == -15: return False
        if j.get('rc') == 5 or j.get('wiederholt'): return True
        z = ziel(j)
        return len(z) >= 15 and (z in offen or any(not k.get('rc') and ziel(k) == z and (k.get('fertig') or '') > (j.get('fertig') or '') for k in alle3))
    fertig = sorted((j for j in alle3 if (j.get('fertig') or '')[:10] == tag()), key=lambda j: j.get('fertig') or '')
    laeuft = []
    for j in lauf_:
        k = kurz(j, keys)
        try: k['laeuft_s'] = int(time.time() - datetime.datetime.fromisoformat(j['gestartet']).timestamp())
        except Exception: pass
        laeuft.append(k)
    projekte = {k: {'wartend': 0, 'laeuft': 0, 'heute_fertig': 0, 'heute_fehler': 0, 'heute_zurueckgestellt': 0} for k in list(keys) + ['sonstige']}
    for liste, feld in ((neu, 'wartend'), (lauf_, 'laeuft'), (fertig, 'heute_fertig')):
        for j in liste:
            pr = projekt(j, keys); projekte[pr][feld] += 1
            if feld == 'heute_fertig' and j.get('rc'):
                projekte[pr]['heute_zurueckgestellt' if zurueck(j) else 'heute_fehler'] += 1
    return {'pausiert': os.path.exists(os.path.join(q, 'PAUSE')), 'laeuft': laeuft, 'wartend': len(neu),
            'wartend_liste': [kurz(j, keys) for j in neu[:30]], 'heute_fertig': len(fertig),
            'heute_fehler': sum(1 for j in fertig if j.get('rc') and not zurueck(j)),
            'heute_zurueckgestellt': sum(1 for j in fertig if zurueck(j)),
            'letzte': [kurz(j, keys) for j in fertig[-20:]][::-1], 'projekte': projekte}


def schreiben(pfad, d):
    os.makedirs(os.path.dirname(pfad) or '.', exist_ok=True)
    t = '%s.%d.tmp' % (pfad, os.getpid())
    with open(t, 'w') as f: json.dump(d, f, ensure_ascii=False)
    os.replace(t, pfad)


_OH = []


def _openhack():
    """openhack.py aus dem Ordner dieses Skripts laden (auch bei python3 -I, wo dieser Ordner nicht im Suchpfad steht)."""
    if not _OH:
        import importlib.util
        pfad = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'openhack.py')
        spec = importlib.util.spec_from_file_location('nachtwache_openhack', pfad)
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); _OH.append(m)
    return _OH[0]


def sammeln(a, letzter_eimer):
    g, s, k, w = gpu(), system(), ki(a.ollama), warteschlange(a.warteschlange, a.projekte)
    now = time.time()
    with lock:
        live = S['live_aus'] if now - S['live_t'] < 8 else 0.0
        tok = {'live_aus_tok_s': live, 'kontext_token': S['kontext'], 'letzte_ein': S['letzte_ein'], 'letzte_aus': S['letzte_aus'],
               'heute_ein': S['heute_ein'], 'heute_aus': S['heute_aus'], 'heute_anfragen': S['heute_anfragen']}
        if now - letzter_eimer >= 10:
            dt = now - letzter_eimer
            VERLAUF.append({'t': int(now), 'ein_tok_s': round(S['eimer_ein'] / dt, 1),
                            'aus_tok_s': round(S['eimer_aus'] / S['eimer_aus_s'], 1) if S['eimer_aus_s'] else live,
                            'gpu_c': g.get('temp_c'), 'gpu_pct': g.get('auslastung_pct'), 'gpu_luefter': g.get('luefter_pct'),
                            'last': s['last'][0], 'cpu_druck': s['cpu_druck_pct']})
            S.update(eimer_ein=0, eimer_aus=0, eimer_aus_s=0.0); letzter_eimer = now
    nacht = 'Sammler ohne Nachtplanung.' if not a.warteschlange else ''
    oh = None
    if a.openhack:
        try:
            oh = _openhack().lesen(a.openhack)
        except Exception as e:
            oh = {'fehler': 'OpenHack-Abschnitt nicht lesbar (%s)' % type(e).__name__, 'laufend': [], 'letzte': []}
    d = {'stand': datetime.datetime.now().astimezone().isoformat(timespec='seconds'), 'ki': k, 'tokens': tok, 'gpu': g,
         'system': s, 'warteschlange': w, 'nacht': nacht, 'verlauf': list(VERLAUF)}
    if oh is not None:
        d['openhack'] = oh
    return d, letzter_eimer


def main(argv=None):
    p = argparse.ArgumentParser(description='Nachtwache-Sammler: schreibt status.json für das Dashboard (nur lesend).')
    p.add_argument('--ausgabe', default='~/.local/share/nachtwache/sammler/status.json')
    p.add_argument('--ollama', default=os.environ.get('OLLAMA_HOST_URL') or 'http://127.0.0.1:11434')
    p.add_argument('--log', default='', help='Ollama-Protokoll: Datei, "journal" oder "aus" (Standard: automatisch)')
    p.add_argument('--warteschlange', default='', help='Ordner mit neu/, laeuft/, fertig/ (optional)')
    p.add_argument('--projekte', default='', help='Projekt-Keys, durch Komma getrennt (optional)')
    p.add_argument('--openhack', default='', help='OpenHack-Arbeitsordner oder .openhack-Ordner (optional)')
    p.add_argument('--intervall', type=float, default=5.0)
    p.add_argument('--einmal', action='store_true', help='einmal sammeln, als JSON ausgeben und beenden')
    a = p.parse_args(argv)
    a.ausgabe = os.path.expanduser(a.ausgabe)
    a.warteschlange = os.path.expanduser(a.warteschlange) if a.warteschlange else ''
    a.projekte = [x.strip().lower() for x in a.projekte.split(',') if x.strip()]
    a.openhack = os.path.expanduser(a.openhack) if a.openhack else ''
    quelle = protokoll_quelle(a.log)
    if quelle and not a.einmal:
        S['protokoll'] = '%s:%s' % quelle
        ziel_f = journal_folgen if quelle[0] == 'journal' else datei_folgen
        threading.Thread(target=ziel_f, args=(quelle[1],), daemon=True).start()
    letzter = time.time()
    if a.einmal:
        d, _ = sammeln(a, letzter)
        print(json.dumps(d, ensure_ascii=False, indent=1)); return 0
    while True:
        d, letzter = sammeln(a, letzter)
        try: schreiben(a.ausgabe, d)
        except OSError as e: print('status.json nicht schreibbar: %s' % e, file=sys.stderr)
        time.sleep(a.intervall)


if __name__ == '__main__':
    sys.exit(main())
