"""Tests für sammler.py: Auswertung der Ollama-Zeitmeldungen und Zählung der Warteschlange (ohne Ollama, ohne Grafikkarte)."""
import json, os, sys, tempfile, time, unittest, datetime

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
import sammler  # noqa: E402


class Protokoll(unittest.TestCase):
    def setUp(self):
        sammler.S.update(tag=None, live_aus=0.0, live_t=0.0, kontext=0, letzte_ein=None, letzte_aus=None,
                         eimer_ein=0, eimer_aus=0, eimer_aus_s=0.0)

    def test_live_tempo_und_summen(self):
        sammler.zeile('slot print_timing: id  0 | task 7 | n_gen =   153, tg =  51.14 t/s, tg_3s =  50.98 t/s')
        self.assertAlmostEqual(sammler.S['live_aus'], 50.98)
        sammler.zeile('prompt eval time =    2000.00 ms /  1000 tokens (    2.00 ms per token,   500.00 tokens per second)')
        sammler.zeile('       eval time =   10000.00 ms /   500 tokens (   20.00 ms per token,    50.00 tokens per second)')
        self.assertEqual(sammler.S['heute_ein'], 1000); self.assertEqual(sammler.S['heute_aus'], 500)
        self.assertEqual(sammler.S['letzte_ein']['tok_s'], 500.0); self.assertEqual(sammler.S['letzte_aus']['tok_s'], 50.0)
        self.assertEqual(sammler.S['heute_anfragen'], 1)

    def test_nachlesen_setzt_kein_live_tempo(self):
        sammler.zeile('slot print_timing: id  0 | task 7 | n_gen =   153, tg =  51.14 t/s, tg_3s =  50.98 t/s', nachlesen=True)
        self.assertEqual(sammler.S['live_aus'], 0.0)

    def test_fremde_zeilen_werden_ignoriert(self):
        sammler.zeile('[GIN] 2026/12/20 - 18:00:00 | 200 | 1.2s | 127.0.0.1 | POST "/api/chat"')
        self.assertEqual(sammler.S['heute_ein'], 0)


class Warteschlange(unittest.TestCase):
    def schreibe(self, d, name, j):
        os.makedirs(os.path.join(self.q, d), exist_ok=True)
        with open(os.path.join(self.q, d, name + '.json'), 'w') as f: json.dump(j, f)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.q = self.tmp.name
        jetzt = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
        self.schreibe('neu', 'w1', {'id': 'w1', 'von': 'Tag/projekt-a', 'text': 'Ziel: Neuer Auftrag mit langem Titel', 'erstellt': jetzt})
        self.schreibe('laeuft', 'w2', {'id': 'w2', 'von': 'Tag/projekt-b', 'text': 'Ziel: Läuft gerade', 'gestartet': jetzt})
        self.schreibe('fertig', 'w3', {'id': 'w3', 'von': 'Tag/projekt-a', 'text': 'Ziel: Erledigt', 'fertig': jetzt, 'rc': 0})
        self.schreibe('fertig', 'w4', {'id': 'w4', 'von': 'Tag/projekt-a', 'text': 'Ziel: Kaputt', 'fertig': jetzt, 'rc': 1})
        self.schreibe('fertig', 'w5', {'id': 'w5', 'von': 'Tag/projekt-a', 'text': 'Ziel: Neuer Auftrag mit langem Titel', 'fertig': jetzt, 'rc': 1})

    def tearDown(self):
        self.tmp.cleanup()

    def test_zaehlung(self):
        w = sammler.warteschlange(self.q, ['projekt-a', 'projekt-b'])
        self.assertEqual(w['wartend'], 1); self.assertEqual(len(w['laeuft']), 1)
        self.assertEqual(w['heute_fertig'], 3); self.assertEqual(w['heute_fehler'], 1); self.assertEqual(w['heute_zurueckgestellt'], 1)
        self.assertEqual(w['projekte']['projekt-a']['wartend'], 1); self.assertEqual(w['projekte']['projekt-b']['laeuft'], 1)

    def test_ohne_warteschlange(self):
        w = sammler.warteschlange('', [])
        self.assertEqual(w['wartend'], 0); self.assertEqual(w['letzte'], [])

    def test_unbekanntes_projekt_ist_sonstige(self):
        w = sammler.warteschlange(self.q, [])
        self.assertEqual(w['projekte']['sonstige']['wartend'], 1)


class Ausgabe(unittest.TestCase):
    def test_einmal_ohne_ollama(self):
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = sammler.main(['--einmal', '--ollama', 'http://127.0.0.1:9', '--log', 'aus'])
        d = json.loads(buf.getvalue())
        self.assertEqual(rc, 0)
        for k in ('stand', 'ki', 'tokens', 'gpu', 'system', 'warteschlange', 'verlauf'): self.assertIn(k, d)
        self.assertEqual(d['ki']['ollama'], 'nicht erreichbar')


if __name__ == '__main__':
    unittest.main()
