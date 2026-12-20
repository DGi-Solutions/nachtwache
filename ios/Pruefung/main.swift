// Ende-zu-Ende-Prüfung des Abrufs (macOS, gegen einen lokalen Demo-Server): Schlüssel kommt aus der Datei in Argument 1.
import Foundation

let schluessel = (try? String(contentsOfFile: CommandLine.arguments[1], encoding: .utf8))?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
var fehlgeschlagen = 0
func pruefe(_ name: String, _ ok: Bool, _ detail: String = "") { print(ok ? "OK    " : "FEHLER", name, detail); if !ok { fehlgeschlagen += 1 } }

func lauf() async {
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
