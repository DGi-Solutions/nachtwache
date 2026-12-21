"""Tests für openhack.py: Zusammenfassung von OpenHack-Scans für status.json (ohne OpenHack)."""
import json, os, sys, tempfile, time, unittest

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
import openhack  # noqa: E402
import sammler  # noqa: E402


def befund(titel, schwere, pruefung='uncertain', datei='app/login.php', **mehr):
    return dict(title=titel, severity=schwere, validation=pruefung, file=datei, line=12, cwe='CWE-79',
                evidence='GEHEIMER_BELEG', remediation='ABHILFE_TEXT', dataFlow='DATENFLUSS', **mehr)


class Scans(unittest.TestCase):
    def setUp(self):
        openhack._CACHE.clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.scans = os.path.join(self.tmp.name, '.openhack', 'projects', 'abc', 'scans')
        os.makedirs(self.scans)

    def tearDown(self):
        self.tmp.cleanup()

    def scan(self, name, alter_s=0, sperre=False, **felder):
        j = {'id': name, 'project': 'shop', 'model': 'qwen', 'startedAt': '2026-12-21T09:00:00.000Z', 'state': 'running',
             'phase': 'Reviewing', 'usage': {'input': 1000, 'output': 500, 'requests': 3}, 'inventory': {'files': 4},
             'execution': {'elapsed': 120}, 'events': [{'at': '2026-12-21T09:01:00.000Z', 'message': 'coordinator: Snapshot'}],
             'findings': []}
        j.update(felder)
        p = os.path.join(self.scans, name + '.json')
        with open(p, 'w') as f: json.dump(j, f)
        t = time.time() - alter_s
        os.utime(p, (t, t))
        if sperre:
            open(p[:-5] + '.lock', 'w').close()
        return p

    def test_fertiger_lauf_mit_befunden(self):
        self.scan('a', alter_s=600, state='complete', phase='Scan finished', finishedAt='2026-12-21T09:30:00.000Z', findings=[
            befund('XSS im Login', 'high', 'confirmed'), befund('Kleines Leck', 'low'), befund('Fehlalarm', 'medium', 'rejected')])
        o = openhack.lesen(self.tmp.name)
        self.assertEqual(o['laufend'], [])
        r = o['letzte'][0]
        self.assertEqual(r['zustand'], 'complete')
        self.assertEqual(r['befunde'], {'critical': 0, 'high': 1, 'medium': 0, 'low': 1, 'info': 0})   # abgelehnte zählen nicht
        self.assertEqual(r['bestaetigt'], 1)
        self.assertEqual([b['titel'] for b in r['liste']], ['XSS im Login', 'Kleines Leck', 'Fehlalarm'])  # abgelehnte zuletzt
        self.assertEqual((r['anfragen'], r['token_ein'], r['token_aus'], r['laufzeit_s'], r['dateien']), (3, 1000, 500, 120, 4))
        self.assertEqual(r['start'][:4], '2026')

    def test_keine_belege_oder_abhilfen_in_der_ausgabe(self):
        self.scan('a', state='complete', finishedAt='2026-12-21T09:30:00.000Z', findings=[befund('XSS', 'high')])
        text = json.dumps(openhack.lesen(self.tmp.name))
        for verboten in ('GEHEIMER_BELEG', 'ABHILFE_TEXT', 'DATENFLUSS'):
            self.assertNotIn(verboten, text)

    def test_laufender_scan_mit_sperrdatei(self):
        self.scan('b', sperre=True)
        o = openhack.lesen(self.tmp.name)
        self.assertEqual(len(o['laufend']), 1)
        r = o['laufend'][0]
        self.assertEqual(r['zustand'], 'laeuft')
        self.assertEqual(r['letztes_ereignis']['text'], 'coordinator: Snapshot')
        self.assertGreater(r['laufzeit_s'], 120)    # seit Start gerechnet

    def test_ohne_ende_und_lange_unveraendert_gilt_als_unterbrochen(self):
        self.scan('c', alter_s=openhack.HAENGT_NACH_S + 60)
        r = openhack.lesen(self.tmp.name)['letzte'][0]
        self.assertEqual(r['zustand'], 'unterbrochen')

    def test_fehler_wird_gekuerzt_angezeigt(self):
        self.scan('d', state='partial', finishedAt='2026-12-21T09:30:00.000Z', error='x' * 500)
        r = openhack.lesen(self.tmp.name)['letzte'][0]
        self.assertLessEqual(len(r['fehler']), 200)

    def test_pfade_bleiben_im_projekt(self):
        self.scan('e', state='complete', finishedAt='2026-12-21T09:30:00.000Z', findings=[
            befund('a', 'low', datei='/etc/passwd'), befund('b', 'low', datei='../../geheim/x.php'),
            befund('c', 'low', datei='./.htaccess'), befund('d', 'low', datei='src/a.php')])
        dateien = [b['datei'] for b in openhack.lesen(self.tmp.name)['letzte'][0]['liste']]
        self.assertEqual(dateien, ['passwd', 'x.php', '.htaccess', 'src/a.php'])

    def test_kaputte_und_fremde_dateien_werden_uebersprungen(self):
        with open(os.path.join(self.scans, 'kaputt.json'), 'w') as f: f.write('{nicht json')
        with open(os.path.join(self.scans, 'liste.json'), 'w') as f: f.write('[1, 2]')
        os.symlink('/etc/hostname', os.path.join(self.scans, 'link.json'))
        self.scan('f', state='complete', finishedAt='2026-12-21T09:30:00.000Z')
        o = openhack.lesen(self.tmp.name)
        self.assertEqual([r['id'] for r in o['letzte']], ['f'])

    def test_halb_geschriebene_datei_behaelt_letzten_stand(self):
        p = self.scan('g', sperre=True)
        self.assertEqual(len(openhack.lesen(self.tmp.name)['laufend']), 1)
        with open(p, 'w') as f: f.write('{"id": "g", "find')
        self.assertEqual(len(openhack.lesen(self.tmp.name)['laufend']), 1)

    def test_neueste_zuerst_und_begrenzt(self):
        for i in range(8):
            self.scan('s%d' % i, alter_s=1000 - i * 10, state='complete', finishedAt='2026-12-21T09:30:00.000Z')
        o = openhack.lesen(self.tmp.name, anzahl=3)
        self.assertEqual([r['id'] for r in o['letzte']], ['s7', 's6', 's5'])

    def test_ordnerangaben(self):
        self.scan('h', state='complete', finishedAt='2026-12-21T09:30:00.000Z')
        for ordner in (self.tmp.name, os.path.join(self.tmp.name, '.openhack'), os.path.dirname(self.scans), self.scans):
            openhack._CACHE.clear()
            self.assertEqual(len(openhack.lesen(ordner)['letzte']), 1, ordner)

    def test_leerer_ordner(self):
        o = openhack.lesen(os.path.join(self.tmp.name, 'gibt-es-nicht'))
        self.assertEqual((o['laufend'], o['letzte']), ([], []))


class SammlerAnschluss(unittest.TestCase):
    def test_abschnitt_nur_mit_option(self):
        a = sammler.main.__globals__['argparse'].Namespace(ollama='http://127.0.0.1:9', warteschlange='', projekte=[], openhack='')
        d, _ = sammler.sammeln(a, time.time())
        self.assertNotIn('openhack', d)
        with tempfile.TemporaryDirectory() as t:
            a.openhack = t
            d, _ = sammler.sammeln(a, time.time())
            self.assertEqual(d['openhack']['letzte'], [])


if __name__ == '__main__':
    unittest.main()
