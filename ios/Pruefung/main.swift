// Ende-zu-Ende-Prüfung des Abrufs (macOS, gegen einen lokalen Demo-Server): Schlüssel kommt aus der Datei in Argument 1.
import Foundation

let schluessel = (try? String(contentsOfFile: CommandLine.arguments[1], encoding: .utf8))?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
var fehlgeschlagen = 0
func pruefe(_ name: String, _ ok: Bool, _ detail: String = "") { print(ok ? "OK    " : "FEHLER", name, detail); if !ok { fehlgeschlagen += 1 } }

func linkPruefung() {
    let code = "Abcdefghijklmnop_-1234"
    func l(_ t: String) -> KopplungsLink? { URL(string: t).flatMap(KopplungsLink.von) }
    let gut = l("nachtwache://koppeln?a=http%3A%2F%2F192.168.1.20%3A8790&c=" + code)
    pruefe("Link: gültig", gut?.adresseText == "http://192.168.1.20:8790" && gut?.code == code, gut?.adresseText ?? "nil")
    pruefe("Link: Pfad und Zugangsdaten der Adresse fallen weg", l("nachtwache://koppeln?a=http%3A%2F%2Fu%3Ap%40h.local%3A8790%2Fx%3Fy%3D1&c=" + code)?.adresseText == "http://h.local:8790")
    pruefe("Link: https", l("nachtwache://koppeln?a=https%3A%2F%2Fnw.example.org&c=" + code)?.adresseText == "https://nw.example.org")
    for (name, t) in [("falsches Schema", "https://koppeln?a=http%3A%2F%2Fh%3A1&c=" + code), ("falscher Host", "nachtwache://anders?a=http%3A%2F%2Fh%3A1&c=" + code),
                      ("ohne Code", "nachtwache://koppeln?a=http%3A%2F%2Fh%3A1"), ("ohne Adresse", "nachtwache://koppeln?c=" + code),
                      ("ftp-Adresse", "nachtwache://koppeln?a=ftp%3A%2F%2Fh%3A1&c=" + code), ("Adresse ohne Host", "nachtwache://koppeln?a=http%3A%2F%2F&c=" + code),
                      ("Code zu kurz", "nachtwache://koppeln?a=http%3A%2F%2Fh%3A1&c=abc"), ("Code zu lang", "nachtwache://koppeln?a=http%3A%2F%2Fh%3A1&c=" + String(repeating: "a", count: 129)),
                      ("Code mit Sonderzeichen", "nachtwache://koppeln?a=http%3A%2F%2Fh%3A1&c=Abcdefghijklmnop%2F%2F1234")] {
        pruefe("Link abgelehnt: " + name, l(t) == nil)
    }
}

func lauf() async {
    linkPruefung()
    // Kopplung gegen einen Server: Argument 2 = Datei mit dem Link des Einmalcodes (optional)
    if CommandLine.arguments.count > 2, let t = (try? String(contentsOfFile: CommandLine.arguments[2], encoding: .utf8))?.trimmingCharacters(in: .whitespacesAndNewlines),
       let link = URL(string: t).flatMap(KopplungsLink.von) {
        do {
            let r = try await Kopplung.einloesen(link)
            pruefe("Kopplung eingelöst", r.schluessel.count >= 40, "Name \(r.name)")
            var k = Konfiguration(); k.adresse = link.adresseText
            let m = try await Abruf.holen(konfiguration: k, schluessel: r.schluessel)
            pruefe("Abruf mit dem neuen Schlüssel", m.v >= 1, m.zustand)
        } catch { pruefe("Kopplung eingelöst", false, "\(error)") }
        do { _ = try await Kopplung.einloesen(link); pruefe("Code nur einmal", false) } catch { pruefe("Code nur einmal", (error as? AbrufFehler) == .kopplungAbgelehnt, "\(error)") }
        exit(fehlgeschlagen == 0 ? 0 : 1)
    }
    var k = Konfiguration(); k.adresse = "http://127.0.0.1:18788"
    do {
        let m = try await Abruf.holen(konfiguration: k, schluessel: schluessel)
        pruefe("richtiger Schlüssel", m.zustand == "arbeitet" && m.arbeiter == "Hermes" && m.wartend > 0, "\(m.arbeiter) \(m.zustand) \(m.wartend) warten, \(m.fertig) fertig")
        let a = Anzeige.von(stand: Stand(meldung: m, abgerufen: Date()), fehler: nil, konfiguration: k)
        pruefe("Anzeige", a.lage == .arbeitet && a.name == "Hermes", a.zeile2)
        k.anzeigename = "Clawbot"
        pruefe("Anzeigename überschreibt", Anzeige.von(stand: Stand(meldung: m, abgerufen: Date()), fehler: nil, konfiguration: k).name == "Clawbot")
    } catch { pruefe("richtiger Schlüssel", false, "\(error)") }
    k.adresse = "http://127.0.0.1:18788/irgendein/pfad?x=1"
    do { _ = try await Abruf.holen(konfiguration: k, schluessel: schluessel); pruefe("Pfad der Eingabe wird ersetzt", true) } catch { pruefe("Pfad der Eingabe wird ersetzt", false, "\(error)") }
    do { _ = try await Abruf.holen(konfiguration: k, schluessel: "falsch"); pruefe("falscher Schlüssel", false) } catch { pruefe("falscher Schlüssel", (error as? AbrufFehler) == .schluesselAbgewiesen, "\(error)") }
    do { _ = try await Abruf.holen(konfiguration: k, schluessel: nil); pruefe("kein Schlüssel", false) } catch { pruefe("kein Schlüssel", (error as? AbrufFehler) == .nichtEingerichtet) }
    k.adresse = "ftp://127.0.0.1:18788"
    do { _ = try await Abruf.holen(konfiguration: k, schluessel: schluessel); pruefe("ftp abgelehnt", false) } catch { pruefe("ftp abgelehnt", (error as? AbrufFehler) == .adresseUngueltig) }
    k.adresse = "http://127.0.0.1:1"
    do { _ = try await Abruf.holen(konfiguration: k, schluessel: schluessel); pruefe("nichts am Port", false) } catch { pruefe("nichts am Port", (error as? AbrufFehler) == .netz) }
    k.adresse = "http://127.0.0.1:8787"   // echte Nachtwache: Widget-Endpunkt dort aus -> 404
    do { _ = try await Abruf.holen(konfiguration: k, schluessel: schluessel); pruefe("Endpunkt aus", false) } catch { pruefe("Endpunkt aus (404)", (error as? AbrufFehler) == .endpunktAus, "\(error)") }
    exit(fehlgeschlagen == 0 ? 0 : 1)
}
Task { await lauf() }
RunLoop.main.run()
