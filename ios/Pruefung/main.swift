// Prüfung von Link, Adressen, Zertifikats-Pinning und (optional) Kopplung gegen einen laufenden Demo-Server (macOS).
// Aufruf ohne Argument: nur die Prüfungen ohne Netz. Mit Argument 1 = Datei mit dem Kopplungslink (Einmalcode) zusätzlich Ende-zu-Ende.
import Foundation

var fehlgeschlagen = 0
func pruefe(_ name: String, _ ok: Bool, _ detail: String = "") { print(ok ? "OK    " : "FEHLER", name, detail); if !ok { fehlgeschlagen += 1 } }

func linkPruefung() {
    let code = "Abcdefghijklmnop_-1234", fp = String(repeating: "ab", count: 32)
    func l(_ t: String) -> KopplungsLink? { URL(string: t).flatMap(KopplungsLink.von) }
    let a = "a=https%3A%2F%2F192.168.1.20%3A8790&c=" + code
    let gut = l("nachtwache://koppeln?\(a)&f=\(fp)")
    pruefe("Link: gültig", gut?.adresseText == "https://192.168.1.20:8790" && gut?.code == code && gut?.fingerabdruck == fp, gut?.adresseText ?? "nil")
    pruefe("Link: Pfad und Zugangsdaten der Adresse fallen weg", l("nachtwache://koppeln?a=https%3A%2F%2Fu%3Ap%40h.local%3A8790%2Fx%3Fy%3D1&c=\(code)&f=\(fp)")?.adresseText == "https://h.local:8790")
    pruefe("Link: Fingerabdruck mit Doppelpunkten und Großbuchstaben wird übernommen", l("nachtwache://koppeln?\(a)&f=" + fp.uppercased().enumerated().map { ($0.offset % 2 == 0 && $0.offset > 0 ? ":" : "") + String($0.element) }.joined())?.fingerabdruck == fp)
    let h = "a=http%3A%2F%2Fh%3A1&c=" + code
    for (name, t) in [("falsches Schema", "https://koppeln?\(a)&f=\(fp)"), ("falscher Host", "nachtwache://anders?\(a)&f=\(fp)"),
                      ("ohne Fingerabdruck", "nachtwache://koppeln?\(a)"), ("Fingerabdruck zu kurz", "nachtwache://koppeln?\(a)&f=abcd"),
                      ("Fingerabdruck kein Hex", "nachtwache://koppeln?\(a)&f=" + String(repeating: "zz", count: 32)),
                      ("http-Adresse", "nachtwache://koppeln?\(h)&f=\(fp)"), ("ohne Code", "nachtwache://koppeln?a=https%3A%2F%2Fh%3A1&f=\(fp)"),
                      ("ohne Adresse", "nachtwache://koppeln?c=\(code)&f=\(fp)"), ("ftp-Adresse", "nachtwache://koppeln?a=ftp%3A%2F%2Fh%3A1&c=\(code)&f=\(fp)"),
                      ("Adresse ohne Host", "nachtwache://koppeln?a=https%3A%2F%2F&c=\(code)&f=\(fp)"),
                      ("Code zu kurz", "nachtwache://koppeln?a=https%3A%2F%2Fh%3A1&c=abc&f=\(fp)"),
                      ("Code zu lang", "nachtwache://koppeln?a=https%3A%2F%2Fh%3A1&c=" + String(repeating: "a", count: 129) + "&f=\(fp)"),
                      ("Code mit Sonderzeichen", "nachtwache://koppeln?a=https%3A%2F%2Fh%3A1&c=Abcdefghijklmnop%2F%2F1234&f=\(fp)")] {
        pruefe("Link abgelehnt: " + name, l(t) == nil)
    }
}

/// Optionale Aufgabentafel: gleiche Regeln wie bei den Scans.
func tafelPruefung() {
    let d = JSONDecoder(); d.keyDecodingStrategy = .convertFromSnakeCase
    func daten(_ t: String) -> VollStatus.Daten? { try? d.decode(VollStatus.self, from: Data("{\"daten\":{\"tokens\":{\"heute_ein\":5},\"tafel\":\(t)},\"jetzt\":1}".utf8)).daten }
    let gut = daten("{\"karten\":[{\"nr\":3,\"spalte\":\"Arbeit\",\"titel\":\"A\",\"schritt\":\"B\"}]}")?.tafel?.wert
    pruefe("Tafel: Karte gelesen", gut?.hatInhalt == true && gut?.karten?.first?.nr == 3 && gut?.karten?.first?.schritt == "B")
    for t in ["{\"karten\":[]}", "{\"karten\":5}", "\"x\"", "null"] {
        let s = daten(t)
        pruefe("Tafel: \(t) zeigt nichts, Rest lesbar", s?.tokens?.heuteEin == 5 && s?.tafel?.wert?.hatInhalt != true)
    }
}

/// Optionale Sicherheitsscans in der Vollansicht: fehlt der Abschnitt oder ist er fehlerhaft, bleibt der Rest der Antwort lesbar.
func scanPruefung() {
    let d = JSONDecoder(); d.keyDecodingStrategy = .convertFromSnakeCase
    func status(_ oh: String?) -> VollStatus? {
        let teil = oh.map { ",\"openhack\":" + $0 } ?? ""
        return try? d.decode(VollStatus.self, from: Data("{\"daten\":{\"tokens\":{\"heute_ein\":5}\(teil)},\"jetzt\":1}".utf8))
    }
    let ohne = status(nil)
    pruefe("Scans: ohne Abschnitt lesbar, nichts angezeigt", ohne?.daten?.tokens?.heuteEin == 5 && ohne?.daten?.openhack == nil)
    let gut = status("""
        {"stand":"2026-12-21T10:55:00+01:00","laufend":[{"projekt":"shop","zustand":"laeuft","phase":"Review","laufzeit_s":1769,"anfragen":18,"token_ein":79760,"token_aus":48225,
         "letztes_ereignis":{"zeit":"2026-12-21T10:54:00+01:00","text":"Befund 1 wird geprüft"},"befunde":{"medium":1}}],
         "letzte":[{"projekt":"blog","zustand":"complete","befunde":{"critical":0,"high":1,"medium":0,"low":2,"info":0},"bestaetigt":1,
         "liste":[{"titel":"A","schwere":"high","cwe":"CWE-640","datei":"k.php","zeile":118,"pruefung":"confirmed"},{"titel":"B","schwere":"low","pruefung":"rejected"}]}]}
        """)?.daten?.openhack?.wert
    pruefe("Scans: Abschnitt gelesen", gut?.laufend?.first?.projekt == "shop" && gut?.laufend?.first?.laufzeitS == 1769 && gut?.laufend?.first?.tokenEin == 79760 && gut?.letzte?.first?.befunde?.high == 1 && gut?.letzte?.first?.liste?.count == 2 && gut?.laufend?.first?.letztesEreignis?.text == "Befund 1 wird geprüft")
    pruefe("Scans: Karte nur mit Inhalt", gut?.hatInhalt == true && status("{\"laufend\":[],\"letzte\":[]}")?.daten?.openhack?.wert?.hatInhalt == false)
    pruefe("Scans: Fehlerhinweis zeigt die Karte", status("{\"fehler\":\"nicht lesbar\",\"laufend\":[],\"letzte\":[]}")?.daten?.openhack?.wert?.hatInhalt == true)
    for (name, t) in [("Abschnitt ist ein Text", "\"kaputt\""), ("Abschnitt ist eine Liste", "[1,2]"), ("Listen haben falsche Typen", "{\"laufend\":\"x\",\"letzte\":5}"), ("null", "null")] {
        let s = status(t)
        pruefe("Scans: \(name) lässt den Rest lesbar", s?.daten?.tokens?.heuteEin == 5 && s?.daten?.openhack?.wert?.hatInhalt != true)
    }
}

func adressPruefung() async {
    pruefe("Adresse: https, Pfad wird ersetzt", Abruf.adresse("https://h.example:8790/irgendein/pfad?x=1")?.absoluteString == "https://h.example:8790/api/widget")
    for t in ["http://127.0.0.1:8790", "ftp://h", "h.example", "https://", ""] { pruefe("Adresse abgelehnt: \"\(t)\"", Abruf.adresse(t) == nil) }
    pruefe("Fingerabdruck normalisiert", Verbindung.normalisiert("AB:CD:" + String(repeating: "00", count: 30)) == "abcd" + String(repeating: "00", count: 30))
    pruefe("Fingerabdruck ungültig", Verbindung.normalisiert("12") == nil && Verbindung.normalisiert(nil) == nil)
    var k = Konfiguration(); k.adresse = "https://127.0.0.1:1"
    do { _ = try await Abruf.holen(konfiguration: k, schluessel: nil); pruefe("kein Schlüssel", false) } catch { pruefe("kein Schlüssel", (error as? AbrufFehler) == .nichtEingerichtet) }
    k.adresse = "http://127.0.0.1:1"
    do { _ = try await Abruf.holen(konfiguration: k, schluessel: "x"); pruefe("http abgelehnt", false) } catch { pruefe("http abgelehnt", (error as? AbrufFehler) == .adresseUngueltig) }
    k.adresse = "https://127.0.0.1:1"; k.fingerabdruck = "zz"
    do { _ = try await Abruf.holen(konfiguration: k, schluessel: "x"); pruefe("Fingerabdruck ungültig abgelehnt", false) } catch { pruefe("Fingerabdruck ungültig abgelehnt", (error as? AbrufFehler) == .fingerabdruckUngueltig) }
    k.fingerabdruck = nil
    do { _ = try await Abruf.holen(konfiguration: k, schluessel: "x"); pruefe("nichts am Port", false) } catch { pruefe("nichts am Port", (error as? AbrufFehler) == .netz, "\(error)") }
}

func lauf() async {
    linkPruefung()
    scanPruefung()
    tafelPruefung()
    await adressPruefung()
    if CommandLine.arguments.count > 1, let t = (try? String(contentsOfFile: CommandLine.arguments[1], encoding: .utf8))?.trimmingCharacters(in: .whitespacesAndNewlines),
       let link = URL(string: t).flatMap(KopplungsLink.von) {
        // 1. Falscher Fingerabdruck: die Verbindung wird abgelehnt, bevor irgendetwas gesendet wird (der Code bleibt gültig)
        let falsch = KopplungsLink(adresse: link.adresse, code: link.code, fingerabdruck: String(repeating: "0", count: 64))
        do { _ = try await Kopplung.einloesen(falsch); pruefe("falscher Fingerabdruck abgelehnt", false) } catch { pruefe("falscher Fingerabdruck abgelehnt", (error as? AbrufFehler) == .zertifikatAbweichend, "\(error)") }
        // 2. Ohne Pinning (Systemprüfung) scheitert das selbst ausgestellte Zertifikat
        do { _ = try await Kopplung.einloesen(link, session: Verbindung.session(fingerabdruck: nil)); pruefe("ohne Fingerabdruck abgelehnt", false) } catch { pruefe("ohne Fingerabdruck abgelehnt (Systemprüfung)", (error as? AbrufFehler) == .netz, "\(error)") }
        // 3. Richtig koppeln, dann abrufen
        var k = Konfiguration(); k.adresse = link.adresseText; k.fingerabdruck = link.fingerabdruck
        var schluessel = ""
        do {
            let r = try await Kopplung.einloesen(link)
            schluessel = r.schluessel
            pruefe("Kopplung eingelöst", r.schluessel.count >= 40, "Name \(r.name)")
            let m = try await Abruf.holen(konfiguration: k, schluessel: r.schluessel)
            pruefe("Abruf mit dem neuen Schlüssel (verschlüsselt, gepinnt)", m.v >= 1, m.zustand)
        } catch { pruefe("Kopplung eingelöst", false, "\(error)") }
        // Vollansicht: gleiche Verbindung, gleicher Schlüssel, nur wenn der Server sie anbietet
        do {
            let st = try await VollAbruf.holen("status", als: VollStatus.self, konfiguration: k, schluessel: schluessel)
            pruefe("Vollansicht: Status", (st.daten?.warteschlange?.wartend ?? -1) >= 0 && st.daten?.gpu?.auslastungPct != nil && (st.daten?.verlauf?.count ?? 0) > 10, "Wartend \(st.daten?.warteschlange?.wartend ?? -1)")
            let li = try await VollAbruf.holen("auftraege", abfrage: ["tag": "alle"], als: VollAuftragsliste.self, konfiguration: k, schluessel: schluessel)
            pruefe("Vollansicht: Aufträge", (li.auftraege?.count ?? 0) > 0 && li.auftraege?.first?.id.isEmpty == false, "\(li.auftraege?.count ?? 0) Aufträge")
            let ve = try await VollAbruf.holen("verlauf", abfrage: ["bereich": "24h"], als: VollVerlauf.self, konfiguration: k, schluessel: schluessel)
            pruefe("Vollansicht: Verlauf", (ve.punkte?.count ?? 0) > 5 && ve.punkte?.first?.ausTokS != nil)
            if let id = li.auftraege?.first?.id {
                let de = try await VollAbruf.holen("auftrag", abfrage: ["id": id], als: VollDetail.self, konfiguration: k, schluessel: schluessel)
                pruefe("Vollansicht: Auftragsdetail", de.id == id)
            }
        } catch { pruefe("Vollansicht", false, "\(error)") }
        do { _ = try await VollAbruf.holen("status", als: VollStatus.self, konfiguration: k, schluessel: "falsch"); pruefe("Vollansicht: falscher Schlüssel", false) } catch { pruefe("Vollansicht: falscher Schlüssel", (error as? AbrufFehler) == .schluesselAbgewiesen, "\(error)") }
        do { _ = try await Kopplung.einloesen(link); pruefe("Code nur einmal", false) } catch { pruefe("Code nur einmal", (error as? AbrufFehler) == .kopplungAbgelehnt, "\(error)") }
        do { _ = try await Abruf.holen(konfiguration: k, schluessel: "falsch"); pruefe("falscher Schlüssel", false) } catch { pruefe("falscher Schlüssel", (error as? AbrufFehler) == .schluesselAbgewiesen, "\(error)") }
        var anders = k; anders.fingerabdruck = String(repeating: "f", count: 64)
        do { _ = try await Abruf.holen(konfiguration: anders, schluessel: schluessel); pruefe("Abruf mit fremdem Zertifikat", false) } catch { pruefe("Abruf mit fremdem Zertifikat abgelehnt", (error as? AbrufFehler) == .zertifikatAbweichend, "\(error)") }
    }
    exit(fehlgeschlagen == 0 ? 0 : 1)
}
Task { await lauf() }
RunLoop.main.run()
