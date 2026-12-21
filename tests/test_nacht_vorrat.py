"""Nachtvorrat: vor der Zuteilung steht der Vorrat statt einer 0 (Zeilenleser läuft in JavaScriptCore, falls vorhanden)."""
import json, os, re, subprocess, tempfile, unittest

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"


def quelle():
    with open(os.path.join(WURZEL, "index.html"), encoding="utf-8") as f:
        return f.read()


def baustein(s):
    return s[s.index("const NACHT_AB"):s.index("function nachtBau")]


def jsc_lauf(code):
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(code); pfad = f.name
    try:
        r = subprocess.run([JSC, pfad], capture_output=True, timeout=30)
        return r.stdout.decode("utf-8", "replace").strip()
    finally:
        os.unlink(pfad)


class Statisch(unittest.TestCase):
    def test_karte_ist_kein_rohtext_mehr(self):
        s = quelle()
        self.assertIn('<div id="nacht"></div>', s)
        self.assertNotIn("textContent=d.nacht", s)
        self.assertIn("nachtBau(d.nacht)", s)

    def test_texte_werden_maskiert(self):
        teil = quelle()
        teil = teil[teil.index("function nachtBau"):teil.index("function wsBau")]
        self.assertIn("esc(z.roh)", teil)
        self.assertIn("esc(nachtHinweis(z))", teil)
        self.assertNotRegex(teil, r"innerHTML=\s*z\.")

    def test_reiter_zeigt_vorrat_nur_ohne_zugeteilte(self):
        s = quelle()
        self.assertRegex(s, r"k==='nacht'&&!cnt\(k\)&&nachtSumme\(\)>0")
        self.assertIn("im Vorrat", s)

    def test_anspruchsvoll_steht_als_mindestziel_da(self):
        # 21/7 heisst: 21 anspruchsvoll, Mindestziel 7 (keine Obergrenze)
        s = quelle()
        self.assertIn("' (mind. '+z.anspr[1]+')'", s)
        self.assertNotIn("z.anspr[0]+'/'+z.anspr[1]", s)

    def test_zuteilungszeit_ist_eine_konstante(self):
        self.assertRegex(quelle(), r"const NACHT_AB='\d\d:\d\d'")


@unittest.skipUnless(os.path.exists(JSC), "JavaScriptCore (jsc) nicht gefunden")
class Verhalten(unittest.TestCase):
    def lauf(self, ausdruck, text):
        code = ("const PJ={'projekt-a':['Projekt A','--p1']};const esc=s=>String(s);const dot=k=>'';\n" + baustein(quelle())
                + "\nprint(JSON.stringify(" + ausdruck + "));")
        code = code.replace("__TEXT__", json.dumps(text))
        return json.loads(jsc_lauf(code))

    def test_echte_zeile_wird_gelesen(self):
        t = ("projekt-a: Vorrat 21 offen; heute Nacht zugeteilt 0 (Reserve 0); zählt 21/21 anspruchsvoll 21/7\n"
             "projekt-b: Vorrat 20 offen; heute Nacht zugeteilt 0 (Reserve 0); zählt 20/29 anspruchsvoll 10/9")
        z = self.lauf("nachtZeilen(" + json.dumps(t) + ")", t)
        self.assertEqual(len(z), 2)
        self.assertEqual((z[0]["p"], z[0]["vorrat"], z[0]["zugeteilt"], z[0]["reserve"]), ("projekt-a", 21, 0, 0))
        self.assertEqual(z[0]["zaehlt"], [21, 21]); self.assertEqual(z[0]["anspr"], [21, 7])
        self.assertEqual(z[1]["anspr"], [10, 9])

    def test_kurzform_ohne_reserve_und_zaehlung(self):
        t = "probe: Vorrat 5 offen; heute Nacht zugeteilt 2"
        z = self.lauf("nachtZeilen(" + json.dumps(t) + ")", t)
        self.assertEqual((z[0]["vorrat"], z[0]["zugeteilt"], z[0]["reserve"], z[0]["zaehlt"]), (5, 2, None, None))

    def test_unbekanntes_bleibt_als_text_und_leer_ist_leer(self):
        self.assertEqual(self.lauf("nachtZeilen(" + json.dumps("irgendwas ganz anderes") + ")", "")[0], {"roh": "irgendwas ganz anderes"})
        for leer in ("null", "undefined", "''", "{}"):
            r = self.lauf("nachtZeilen(" + leer + ").length", "")
            self.assertIn(r, (0, 1), leer)

    def test_hinweis_vor_und_nach_der_zuteilung(self):
        z = '{p:"x",vorrat:21,zugeteilt:0}'
        # Uhr festlegen: 10:00 -> vor der Zuteilung, 20:00 -> danach
        def mit_uhr(h):
            return ("(()=>{const D=Date;globalThis.Date=function(){return new D(2026,11,21,%d,0,0)};const r=nachtHinweis(%s);globalThis.Date=D;return r})()" % (h, z))
        self.assertEqual(self.lauf(mit_uhr(10), ""), "Zuteilung ab 19:00")
        self.assertEqual(self.lauf(mit_uhr(20), ""), "heute Nacht nichts zugeteilt")
        self.assertEqual(self.lauf("nachtHinweis({p:'x',vorrat:21,zugeteilt:4})", ""), "4 für heute Nacht zugeteilt")
        self.assertEqual(self.lauf("nachtHinweis({p:'x',vorrat:0,zugeteilt:0})", ""), "Vorrat leer")


if __name__ == "__main__":
    unittest.main()
