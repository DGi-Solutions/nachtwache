"""Anzeige der Sicherheitsscans: die Karte ist optional und darf ohne den Abschnitt nichts zeigen (statische Prüfungen der Quelltexte)."""
import os, re, unittest

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)


def lesen(*teile):
    with open(os.path.join(WURZEL, *teile), encoding="utf-8") as f:
        return f.read()


class Dashboard(unittest.TestCase):
    def test_karte_ist_standardmaessig_versteckt(self):
        s = lesen("index.html")
        self.assertRegex(s, r'<details[^>]*id="s-oh"[^>]*\bhidden\b')

    def test_zeichnen_ruft_die_karte_auf_und_blendet_ohne_abschnitt_aus(self):
        s = lesen("index.html")
        self.assertIn("ohBau(d.openhack)", s)
        self.assertRegex(s, r"if\(!o\|\|typeof o!=='object'\|\|Array\.isArray\(o\)\)\{sec\.hidden=true;OHDATA=null;return\}")

    def test_karte_hat_projektfilter_und_sortierung(self):
        s = lesen("index.html")
        self.assertRegex(s, r'id="s-oh"[^>]*>.*?<div id="ohT" class="wtools"></div><div id="oh"></div>')
        for k in ("neu", "alt", "projekt", "schwere"):
            self.assertIn("['" + k + "',", s[s.index("const OH_SORTS"):s.index("const OHUI")], k)
        self.assertIn("data-ohp=", s)
        self.assertIn("data-ohn=", s)
        self.assertIn("oh-ui", s)

    def test_filterleiste_maskiert_projektnamen_und_prueft_gespeicherte_werte(self):
        s = lesen("index.html")
        teil = s[s.index("function ohZeichnen"):s.index("function draw")]
        self.assertIn('data-ohp="${esc(k)}"', teil)
        self.assertRegex(teil, r"\$\{esc\(k\)\} <small>")
        self.assertIn("!pn.includes(OHUI.proj)", teil)        # gespeicherter Filter ohne Treffer fällt auf „Alle“ zurück
        kopf = s[s.index("const OHUI"):s.index("let OHDATA")]
        self.assertIn("OH_SORTS.some(", kopf)                 # unbekannte gespeicherte Sortierung wird ersetzt
        self.assertIn("catch(e){}", kopf)                     # kaputtes JSON im Speicher bricht die Seite nicht

    def test_laufende_scans_stehen_immer_oben(self):
        s = lesen("index.html")
        teil = s[s.index("function ohZeichnen"):s.index("function draw")]
        self.assertLess(teil.index("for(const x of la2)"), teil.index("for(const x of le2)"))

    def test_befundtexte_werden_maskiert(self):
        s = lesen("index.html")
        teil = s[s.index("function ohBefunde"):s.index("function ohBau")]
        for feld in ("x.titel", "x.cwe", "x.datei"):
            self.assertRegex(teil, r"esc\([^)]*" + re.escape(feld), feld)
        teil = s[s.index("function ohBau"):s.index("function draw")]
        for feld in ("x.projekt", "x.phase", "x.fehler", "ev.text", "o.fehler"):
            self.assertRegex(teil, r"esc\(" + re.escape(feld), feld)
        self.assertNotIn("innerHTML=x.", teil)

    def test_schwere_steht_immer_als_wort_da(self):
        s = lesen("index.html")
        for wort in ("kritisch", "hoch", "mittel", "niedrig", "Hinweis"):
            self.assertIn(wort, s)


class Apps(unittest.TestCase):
    def test_menueleiste_liest_den_abschnitt_nur_wenn_vorhanden(self):
        s = lesen("menubar", "main.swift")
        self.assertIn('d["openhack"] as? [String: Any]', s)
        self.assertIn("scanLauf", s)

    def test_iphone_modell_ist_fehlertolerant(self):
        s = lesen("ios", "Shared", "Voll.swift")
        self.assertIn("var openhack: Tolerant<OpenHack>?", s)
        self.assertIn("try? T(from: decoder)", s)

    def test_iphone_zeigt_die_karte_nur_mit_inhalt(self):
        s = lesen("ios", "App", "VollAnsicht.swift")
        self.assertIn("oh.hatInhalt", s)
        self.assertIn("scans", s)


class Demo(unittest.TestCase):
    def test_demo_liefert_beispielscans(self):
        import importlib.util, json, tempfile
        spec = importlib.util.spec_from_file_location("erzeuge_demo", os.path.join(WURZEL, "demo", "erzeuge_demo.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        self.assertTrue(hasattr(m, "ZIEL"))


if __name__ == "__main__":
    unittest.main()
