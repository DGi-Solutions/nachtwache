"""Tests der Installationsskripte: Schutz vor gefährlichen Zielordnern (keine echten Dienste, kein echtes Home)."""
import json, os, shutil, subprocess, tempfile, unittest

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKRIPT = lambda n: os.path.join(WURZEL, "installer", n)


def lauf(skript, *args, home=None):
    env = dict(os.environ, HOME=home or tempfile.mkdtemp())
    return subprocess.run(["bash", SKRIPT(skript), *args], env=env, capture_output=True, text=True, timeout=60)


class Installer(unittest.TestCase):
    def test_gefaehrliche_zielordner_werden_abgelehnt(self):
        home = tempfile.mkdtemp()
        for ziel in ("/", "//", home, home + "/", os.path.dirname(home), "relativ/pfad", home + "/../x", ""):
            r = lauf("install.sh", "--demo", "--no-launchd", "--prefix", ziel, home=home)
            self.assertNotEqual(r.returncode, 0, ziel)
            self.assertFalse(os.path.exists(os.path.join(home, ".local")), ziel)

    def test_uninstall_loescht_nur_markierte_ordner(self):
        home = tempfile.mkdtemp(); fremd = os.path.join(home, "meine-daten"); os.makedirs(fremd)
        open(os.path.join(fremd, "wichtig.txt"), "w").write("x")
        for args in (["--purge", "--prefix", fremd], ["--prefix", fremd], ["--purge", "--prefix", "/"], ["--purge", "--prefix", home]):
            r = lauf("uninstall.sh", *args, home=home)
            self.assertNotEqual(r.returncode, 0, args)
            self.assertTrue(os.path.exists(os.path.join(fremd, "wichtig.txt")), args)

    def test_install_und_entfernen_mit_markierung(self):
        home = tempfile.mkdtemp(); ziel = os.path.join(home, "mit leerzeichen & <sonderzeichen>")
        r = lauf("install.sh", "--demo", "--no-launchd", "--no-menubar", "--prefix", ziel, home=home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(os.path.join(ziel, ".nachtwache-install")))
        self.assertEqual(os.stat(os.path.join(ziel, "config.json")).st_mode & 0o077, 0)
        r = lauf("uninstall.sh", "--purge", "--prefix", ziel, home=home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(os.path.exists(ziel))   # nur eigene Einträge entfernt, danach der leere Ordner

    def test_uninstall_beruehrt_fremde_dienste_nicht(self):
        """Regression: uninstall.sh darf Dienste einer anderen Installation (gleiche Dienstnamen) nie abmelden."""
        home = tempfile.mkdtemp(); bin_ = os.path.join(home, "bin"); os.makedirs(bin_)
        logdatei = os.path.join(home, "launchctl.log")
        with open(os.path.join(bin_, "launchctl"), "w") as f:       # Attrappe, die nur mitschreibt
            f.write(f'#!/bin/sh\necho "$@" >> "{logdatei}"\n')
        os.chmod(os.path.join(bin_, "launchctl"), 0o755)
        env = dict(os.environ, HOME=home, PATH=bin_ + ":" + os.environ["PATH"])
        ziel = os.path.join(home, "installation-a")
        r = subprocess.run(["bash", SKRIPT("install.sh"), "--demo", "--no-launchd", "--no-menubar", "--prefix", ziel],
                           env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        # fremde Installation: gleiche Dienstnamen, aber anderer Zielordner
        la = os.path.join(home, "Library", "LaunchAgents"); os.makedirs(la, exist_ok=True)
        fremd = os.path.join(la, "local.nachtwache.plist")
        open(fremd, "w").write("<plist>/Users/jemand/.local/share/clawbot-dashboard/app/server.py</plist>")
        r = subprocess.run(["bash", SKRIPT("uninstall.sh"), "--purge", "--prefix", ziel], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(fremd), "fremde Plist wurde gelöscht")
        self.assertFalse(os.path.exists(logdatei), "launchctl wurde für einen fremden Dienst aufgerufen")

    def test_install_nur_in_neue_oder_leere_ordner(self):
        """R2: kein Installieren in einen vorhandenen, fremden Ordner (sonst würde --purge später fremde Dateien betreffen)."""
        home = tempfile.mkdtemp(); fremd = os.path.join(home, "Documents"); os.makedirs(fremd)
        open(os.path.join(fremd, "wichtig.txt"), "w").write("x")
        r = lauf("install.sh", "--demo", "--no-launchd", "--no-menubar", "--prefix", fremd, home=home)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(fremd, ".nachtwache-install")))
        leer = os.path.join(home, "leer"); os.makedirs(leer)       # ein leerer Ordner ist erlaubt
        r = lauf("install.sh", "--demo", "--no-launchd", "--no-menubar", "--prefix", leer, home=home)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_purge_loescht_nur_eigene_eintraege(self):
        """R2: --purge entfernt nie den ganzen Ordner; fremde Dateien im Zielordner bleiben."""
        home = tempfile.mkdtemp(); ziel = os.path.join(home, "inst")
        self.assertEqual(lauf("install.sh", "--demo", "--no-launchd", "--no-menubar", "--prefix", ziel, home=home).returncode, 0)
        fremd = os.path.join(ziel, "meine-notizen.txt"); open(fremd, "w").write("x")
        r = lauf("uninstall.sh", "--purge", "--prefix", ziel, home=home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(fremd)); self.assertFalse(os.path.exists(os.path.join(ziel, "app")))
        self.assertFalse(os.path.exists(os.path.join(ziel, ".nachtwache-install")))

    def test_symlink_und_schreibweise_des_home_werden_erkannt(self):
        """R2: Symlink auf das Home und andere Groß-/Kleinschreibung dürfen die Prüfung nicht umgehen."""
        home = tempfile.mkdtemp(); link = os.path.join(tempfile.mkdtemp(), "meinhome"); os.symlink(home, link)
        for ziel in (link, home.upper(), home.lower()):
            r = lauf("install.sh", "--demo", "--no-launchd", "--no-menubar", "--prefix", ziel, home=home)
            self.assertNotEqual(r.returncode, 0, ziel)

    def test_verschachtelte_installationen_stoeren_sich_nicht(self):
        """R1: uninstall von A darf den Dienst von B (liegt in A) nicht anfassen (Teilstring-Vergleich war falsch)."""
        import plistlib
        home = tempfile.mkdtemp(); bin_ = os.path.join(home, "bin"); os.makedirs(bin_)
        logdatei = os.path.join(home, "launchctl.log")
        with open(os.path.join(bin_, "launchctl"), "w") as f: f.write(f'#!/bin/sh\necho "$@" >> "{logdatei}"\n')
        os.chmod(os.path.join(bin_, "launchctl"), 0o755)
        env = dict(os.environ, HOME=home, PATH=bin_ + ":" + os.environ["PATH"])
        a = os.path.join(home, "x", "a"); b = os.path.join(a, "b")
        for p in (a, b):
            r = subprocess.run(["bash", SKRIPT("install.sh"), "--demo", "--no-launchd", "--no-menubar", "--prefix", p], env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
        la = os.path.join(home, "Library", "LaunchAgents")      # Dienst gehört zu B
        for l in ("local.nachtwache", "local.nachtwache-menue"):
            plistlib.dump({"Label": l, "WorkingDirectory": b + "/app"}, open(os.path.join(la, l + ".plist"), "wb"))
        r = subprocess.run(["bash", SKRIPT("uninstall.sh"), "--prefix", a], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(os.path.join(la, "local.nachtwache.plist")), "Dienst von B wurde entfernt")
        self.assertFalse(os.path.exists(logdatei), "launchctl wurde für den Dienst von B aufgerufen")
        # und der eigene Dienst wird sehr wohl entfernt
        plistlib.dump({"Label": "local.nachtwache", "WorkingDirectory": b + "/app"}, open(os.path.join(la, "local.nachtwache.plist"), "wb"))
        r = subprocess.run(["bash", SKRIPT("uninstall.sh"), "--prefix", b], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(os.path.exists(os.path.join(la, "local.nachtwache.plist")))
        self.assertIn("bootout", open(logdatei).read())

    def test_app_dienst_laeuft_nicht_gedrosselt(self):
        # Der Dienst der Mac-App zeigt das Fenster; als "Background" drosselt macOS ihn und die Anzeige ruckelt
        import plistlib, re, sys, tempfile
        block = re.search(r"<<'PYEOF'\n(import plistlib.*?)\nPYEOF", open(SKRIPT("install.sh"), encoding="utf-8").read(), re.S).group(1)
        d = tempfile.mkdtemp()
        for label, art in (("local.nachtwache", "Background"), ("local.nachtwache-menue", "Interactive")):
            ziel = os.path.join(d, label + ".plist")
            r = subprocess.run([sys.executable, "-I", "-c", block, ziel, label, "c", "1", d, "e", "programm"], capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(plistlib.load(open(ziel, "rb"))["ProcessType"], art, label)

    def test_app_paket_vorlage_ist_gueltig(self):
        import shutil
        if not shutil.which("plutil"): self.skipTest("nur macOS")
        vorlage = os.path.join(WURZEL, "menubar", "Info.plist.in")
        r = subprocess.run(["plutil", "-lint", vorlage], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        text = open(vorlage).read()
        for schluessel in ("CFBundleIdentifier", "CFBundleExecutable", "LSUIElement", "@VERSION@"):
            self.assertIn(schluessel, text)

    def test_uebernahme_der_alten_installation(self):
        """Bis 0.1.x hieß das Programm clawbot-dashboard: Ordner, Daten und Einstellungen werden übernommen, alte Dienste entfernt."""
        import plistlib
        home = tempfile.mkdtemp(); bin_ = os.path.join(home, "bin"); os.makedirs(bin_)
        logdatei = os.path.join(home, "launchctl.log")
        with open(os.path.join(bin_, "launchctl"), "w") as f: f.write(f'#!/bin/sh\necho "$@" >> "{logdatei}"\n')
        os.chmod(os.path.join(bin_, "launchctl"), 0o755)
        env = dict(os.environ, HOME=home, PATH=bin_ + ":" + os.environ["PATH"])
        alt = os.path.join(home, ".local", "share", "clawbot-dashboard")
        for d in ("app", "daten"): os.makedirs(os.path.join(alt, d))
        open(os.path.join(alt, ".clawbot-dashboard-install"), "w").close()
        open(os.path.join(alt, "config.json"), "w").write(json.dumps({"port": 8787, "quelle": "ssh", "ssh": {"host": "h", "key": alt + "/schluessel"},
            "pfade": {"status_json": "x", "warteschlange": "y"}, "projekte": [], "datenordner": alt + "/daten", "zusatz": ["~/.local/share/clawbot-dashboard/x", "/anderswo/clawbot-dashboard-x"]}))
        open(os.path.join(alt, "daten", "verlauf.db"), "w").write("meine daten")
        la = os.path.join(home, "Library", "LaunchAgents"); os.makedirs(la)
        for l in ("local.clawbot-dashboard", "local.clawbot-menue"):
            plistlib.dump({"Label": l, "WorkingDirectory": alt + "/app"}, open(os.path.join(la, l + ".plist"), "wb"))
        fremd = os.path.join(la, "local.clawbot-demo.plist")      # gehört einer anderen Installation: bleibt
        plistlib.dump({"Label": "local.clawbot-demo", "WorkingDirectory": "/anderswo/app"}, open(fremd, "wb"))
        r = subprocess.run(["bash", SKRIPT("install.sh"), "--no-launchd", "--no-menubar"], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        neu = os.path.join(home, ".local", "share", "nachtwache")
        self.assertFalse(os.path.exists(alt), "alter Ordner besteht noch")
        self.assertEqual(open(os.path.join(neu, "daten", "verlauf.db")).read(), "meine daten")
        cfg = json.load(open(os.path.join(neu, "config.json")))
        self.assertEqual(cfg["port"], 8787)
        self.assertEqual(cfg["datenordner"], neu + "/daten"); self.assertEqual(cfg["ssh"]["key"], neu + "/schluessel")   # U2
        self.assertEqual(cfg["zusatz"], [neu + "/x", "/anderswo/clawbot-dashboard-x"])                                  # ~-Form ja, fremder Pfad nein
        self.assertEqual(oct(os.stat(os.path.join(neu, "config.json")).st_mode & 0o777), "0o600")
        self.assertTrue(os.path.exists(os.path.join(neu, ".nachtwache-install")))
        self.assertFalse(os.path.exists(os.path.join(neu, ".clawbot-dashboard-install")))
        self.assertFalse(os.path.exists(os.path.join(la, "local.clawbot-dashboard.plist")))
        self.assertFalse(os.path.exists(os.path.join(la, "local.clawbot-menue.plist")))
        self.assertTrue(os.path.exists(fremd), "Dienst einer anderen Installation wurde entfernt")
        log = open(logdatei).read()
        self.assertIn("local.clawbot-dashboard", log); self.assertNotIn("local.clawbot-demo", log)

    def _paket_mit_attrappe(self):
        """Kopie des Projekts mit einer vorgebauten Attrappe-App und Attrappen für lipo/codesign/spctl/swiftc."""
        quelle = os.path.join(tempfile.mkdtemp(), "paket")
        shutil.copytree(WURZEL, quelle, ignore=shutil.ignore_patterns(".git", "dist", "__pycache__", "*.png"))
        exe = os.path.join(quelle, "menubar", "Nachtwache.app", "Contents", "MacOS"); os.makedirs(exe)
        open(os.path.join(exe, "nachtwache"), "w").write("#!/bin/sh\n"); os.chmod(os.path.join(exe, "nachtwache"), 0o755)
        bin_ = os.path.join(tempfile.mkdtemp(), "bin"); os.makedirs(bin_)
        log = os.path.join(bin_, "aufrufe.log")
        skripte = {"lipo": 'echo "$(uname -m)"', "spctl": "exit 0", "swiftc": "exit 1",
                   "codesign": f'echo "$@" >> "{log}"\ncase "$*" in *-R=*) [ "${{FAKE_SIG_OK:-0}}" = 1 ] || exit 1 ;; esac\nexit 0'}
        for name, text in skripte.items():
            open(os.path.join(bin_, name), "w").write("#!/bin/sh\n" + text + "\n"); os.chmod(os.path.join(bin_, name), 0o755)
        return quelle, bin_, log

    def _install_paket(self, quelle, bin_, zusatz_env=None):
        home = tempfile.mkdtemp(); ziel = os.path.join(home, "inst")
        env = dict(os.environ, HOME=home, PATH=bin_ + ":" + os.environ["PATH"]); env.update(zusatz_env or {})
        r = subprocess.run(["bash", os.path.join(quelle, "installer", "install.sh"), "--demo", "--no-launchd", "--prefix", ziel],
                           env=env, capture_output=True, text=True, timeout=60)
        return r, os.path.exists(os.path.join(ziel, "menubar", "Nachtwache.app"))

    def test_s1_fremd_signierte_app_wird_nicht_installiert(self):
        """S1: ein verändertes Archiv mit anders signierter App darf nicht still installiert werden."""
        quelle, bin_, log = self._paket_mit_attrappe()
        r, da = self._install_paket(quelle, bin_)                       # Signaturprüfung schlägt fehl
        self.assertEqual(r.returncode, 0, r.stderr); self.assertFalse(da)
        self.assertIn("Signatur", r.stderr + r.stdout)
        r, da = self._install_paket(quelle, bin_, {"FAKE_SIG_OK": "1"})  # richtiges Team: wird installiert
        self.assertEqual(r.returncode, 0, r.stderr); self.assertTrue(da)
        self.assertIn('subject.OU] = "8CNF936D98"', open(log).read())
        r, da = self._install_paket(quelle, bin_, {"NACHTWACHE_TEAM_ID": "ABCDE12345", "FAKE_SIG_OK": "1"})
        self.assertIn('subject.OU] = "ABCDE12345"', open(log).read())    # eigene Team-ID
        r, da = self._install_paket(quelle, bin_, {"NACHTWACHE_TEAM_ID": ""})   # Prüfung bewusst aus
        self.assertTrue(da)
        r, da = self._install_paket(quelle, bin_, {"NACHTWACHE_TEAM_ID": 'X" or true or "'})   # keine Einschleusung in die Anforderung
        self.assertNotEqual(r.returncode, 0)

    def test_u1_verbliebene_alte_dienste_werden_gemeldet(self):
        """U1: eine 0.1.x-Installation mit eigenem Ordner behält ihre Dienste: der Installer weist darauf hin."""
        import plistlib
        home = tempfile.mkdtemp(); la = os.path.join(home, "Library", "LaunchAgents"); os.makedirs(la)
        eigen = os.path.join(home, "eigener-ordner")
        plistlib.dump({"Label": "local.clawbot-dashboard", "WorkingDirectory": eigen + "/app"}, open(os.path.join(la, "local.clawbot-dashboard.plist"), "wb"))
        r = lauf("install.sh", "--demo", "--no-launchd", "--no-menubar", home=home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("local.clawbot-dashboard", r.stderr); self.assertIn(eigen, r.stderr)
        self.assertTrue(os.path.exists(os.path.join(la, "local.clawbot-dashboard.plist")), "fremder Dienst darf nicht entfernt werden")

    def test_plist_mit_sonderzeichen_ist_gueltig(self):
        import plistlib, shutil
        if not shutil.which("launchctl"): self.skipTest("nur macOS")
        home = tempfile.mkdtemp(); ziel = os.path.join(home, "a&b<c>")
        # Plist schreiben, ohne zu laden: --no-launchd erzeugt keine; deshalb Funktion getrennt prüfen
        skript = open(SKRIPT("install.sh")).read()
        self.assertIn("plistlib.dump", skript)
        self.assertNotIn("echo '<?xml", skript)


class OllamaSammler(unittest.TestCase):
    """--ollama: Sammler als Dienst und Konfiguration mit Quelle "lokal"; alles mit Attrappe für launchctl und fremdem Home."""

    def umgebung(self):
        home = tempfile.mkdtemp(); bin_ = os.path.join(home, "bin"); os.makedirs(bin_)
        logdatei = os.path.join(home, "launchctl.log")
        with open(os.path.join(bin_, "launchctl"), "w") as f:       # schreibt mit; "print" meldet: Dienst nicht vorhanden
            f.write(f'#!/bin/sh\necho "$@" >> "{logdatei}"\n[ "$1" = print ] && exit 1\nexit 0\n')
        os.chmod(os.path.join(bin_, "launchctl"), 0o755)
        return home, logdatei, dict(os.environ, HOME=home, PATH=bin_ + ":" + os.environ["PATH"])

    def lauf_(self, env, skript, *args):
        return subprocess.run(["bash", SKRIPT(skript), *args], env=env, capture_output=True, text=True, timeout=120)

    def test_ollama_richtet_sammler_ein_und_uninstall_entfernt_ihn(self):
        import plistlib
        home, log, env = self.umgebung(); ziel = os.path.join(home, "nw")
        r = self.lauf_(env, "install.sh", "--ollama", "--no-menubar", "--prefix", ziel)
        self.assertEqual(r.returncode, 0, r.stderr)
        cfg = json.load(open(os.path.join(ziel, "config.json")))
        self.assertEqual(cfg["quelle"], "lokal")
        self.assertEqual(cfg["pfade"], {"status_json": "sammler/status.json", "warteschlange": "sammler/warteschlange"})
        self.assertEqual(cfg["projekte"], [])
        self.assertEqual(os.stat(os.path.join(ziel, "config.json")).st_mode & 0o077, 0)
        for d in ("neu", "laeuft", "fertig"):
            self.assertTrue(os.path.isdir(os.path.join(ziel, "sammler", "warteschlange", d)), d)
        self.assertTrue(os.path.exists(os.path.join(ziel, "app", "sammler.py")))
        plist = os.path.join(home, "Library", "LaunchAgents", "local.nachtwache-sammler.plist")
        d = plistlib.load(open(plist, "rb"))
        self.assertEqual(d["Label"], "local.nachtwache-sammler")
        self.assertEqual(d["WorkingDirectory"], os.path.join(ziel, "app"))
        self.assertEqual(d["ProgramArguments"][-3:], [os.path.join(ziel, "app", "sammler.py"), "--ausgabe", os.path.join(ziel, "sammler", "status.json")])
        self.assertIn("bootstrap", open(log).read())
        self.assertIn("local.nachtwache-sammler", open(log).read())
        open(log, "w").close()
        r = self.lauf_(env, "uninstall.sh", "--prefix", ziel)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(os.path.exists(plist))
        self.assertIn("bootout gui/%d/local.nachtwache-sammler" % os.getuid(), open(log).read())

    def test_purge_entfernt_den_sammlerordner(self):
        home, log, env = self.umgebung(); ziel = os.path.join(home, "nw")
        self.assertEqual(self.lauf_(env, "install.sh", "--ollama", "--no-menubar", "--no-launchd", "--prefix", ziel).returncode, 0)
        self.assertTrue(os.path.isdir(os.path.join(ziel, "sammler")))
        r = self.lauf_(env, "uninstall.sh", "--purge", "--prefix", ziel)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(os.path.exists(ziel))

    def test_ollama_ohne_launchd_legt_keinen_dienst_an(self):
        home, log, env = self.umgebung(); ziel = os.path.join(home, "nw")
        r = self.lauf_(env, "install.sh", "--ollama", "--no-menubar", "--no-launchd", "--prefix", ziel)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(os.path.join(ziel, "app", "sammler.py")))
        self.assertFalse(os.path.exists(os.path.join(home, "Library", "LaunchAgents", "local.nachtwache-sammler.plist")))
        self.assertFalse(os.path.exists(log))

    def test_ollama_und_demo_schliessen_sich_aus(self):
        home, log, env = self.umgebung(); ziel = os.path.join(home, "nw")
        r = self.lauf_(env, "install.sh", "--ollama", "--demo", "--no-launchd", "--prefix", ziel)
        self.assertEqual(r.returncode, 2)
        self.assertFalse(os.path.exists(ziel))

    def test_ollama_laesst_bestehende_config_unveraendert(self):
        home, log, env = self.umgebung(); ziel = os.path.join(home, "nw")
        self.assertEqual(self.lauf_(env, "install.sh", "--demo", "--no-launchd", "--no-menubar", "--prefix", ziel).returncode, 0)
        vorher = open(os.path.join(ziel, "config.json")).read()
        r = self.lauf_(env, "install.sh", "--ollama", "--no-launchd", "--no-menubar", "--prefix", ziel)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(open(os.path.join(ziel, "config.json")).read(), vorher)
        self.assertIn("status_json", r.stdout)     # Hinweis, was für den Sammler einzutragen ist

    def test_uninstall_beruehrt_fremden_sammler_dienst_nicht(self):
        home, log, env = self.umgebung(); ziel = os.path.join(home, "nw")
        self.assertEqual(self.lauf_(env, "install.sh", "--demo", "--no-launchd", "--no-menubar", "--prefix", ziel).returncode, 0)
        la = os.path.join(home, "Library", "LaunchAgents"); os.makedirs(la, exist_ok=True)
        fremd = os.path.join(la, "local.nachtwache-sammler.plist")
        open(fremd, "w").write("<plist>/Users/jemand/anderer-ordner/app/sammler.py</plist>")
        r = self.lauf_(env, "uninstall.sh", "--purge", "--prefix", ziel)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(fremd), "fremde Plist wurde gelöscht")
        self.assertFalse(os.path.exists(log), "launchctl wurde für einen fremden Dienst aufgerufen")


class Dateilisten(unittest.TestCase):
    def test_jedes_importierte_modul_wird_installiert_und_ins_release_kopiert(self):
        """Regression: widget.py fehlte einmal in den festen Dateilisten, das Release hätte beim Start abgebrochen."""
        import plistlib, re, sys, tempfile
        eigene = {f[:-3] for f in os.listdir(WURZEL) if f.endswith(".py")}
        quellen = open(os.path.join(WURZEL, "server.py"), encoding="utf-8").read()
        noetig = set()
        for m in re.finditer(r"^\s*import\s+([^#\n]+)", quellen, re.M):
            for name in m.group(1).split(","):
                name = name.split(" as ")[0].strip()
                if name in eigene:
                    noetig.add(name + ".py")
        for m in re.finditer(r"^\s*from\s+([a-z_]+)\s+import", quellen, re.M):
            if m.group(1) in eigene:
                noetig.add(m.group(1) + ".py")
        self.assertTrue(noetig)
        install = open(SKRIPT("install.sh"), encoding="utf-8").read()
        release = open(SKRIPT("build-release.sh"), encoding="utf-8").read()
        for datei in noetig:
            self.assertIn(datei, install, datei + " fehlt im Installer")
            self.assertIn(datei, release, datei + " fehlt im Release-Skript")


if __name__ == "__main__":
    unittest.main()
