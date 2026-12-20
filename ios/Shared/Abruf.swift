import Foundation

enum AbrufFehler: Error, Equatable {
    case nichtEingerichtet, adresseUngueltig, netz, schluesselAbgewiesen, endpunktAus, ungueltig, kopplungAbgelehnt

    var text: String {
        switch self {
        case .nichtEingerichtet: return "Noch nicht eingerichtet"
        case .adresseUngueltig: return "Adresse ungültig (http:// oder https://)"
        case .netz: return "Server nicht erreichbar"
        case .schluesselAbgewiesen: return "Zugriffsschlüssel abgewiesen"
        case .endpunktAus: return "Widget-Schnittstelle ist auf dem Server aus"
        case .ungueltig: return "Unerwartete Antwort"
        case .kopplungAbgelehnt: return "Code abgelaufen oder schon benutzt – am Mac „iPhone koppeln“ neu öffnen"
        }
    }
}

enum Abruf {
    /// Baut aus der eingegebenen Adresse die Abfrage-Adresse. Nur http/https; ein Pfad wird ersetzt.
    static func adresse(_ roh: String) -> URL? {
        let t = roh.trimmingCharacters(in: .whitespacesAndNewlines)
        guard var c = URLComponents(string: t), let s = c.scheme?.lowercased(), s == "http" || s == "https", let h = c.host, !h.isEmpty else { return nil }
        c.path = "/api/widget"; c.query = nil; c.fragment = nil; c.user = nil; c.password = nil
        return c.url
    }

    static func holen(konfiguration k: Konfiguration, schluessel: String?, session: URLSession? = nil) async throws -> Meldung {
        guard !k.adresse.trimmingCharacters(in: .whitespaces).isEmpty, let schluessel, !schluessel.isEmpty else { throw AbrufFehler.nichtEingerichtet }
        guard let url = adresse(k.adresse) else { throw AbrufFehler.adresseUngueltig }
        var req = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 10)
        req.setValue("Bearer \(schluessel)", forHTTPHeaderField: "Authorization")
        req.setValue("application/json", forHTTPHeaderField: "Accept")
        let cfg = URLSessionConfiguration.ephemeral
        cfg.timeoutIntervalForRequest = 10; cfg.timeoutIntervalForResource = 15; cfg.waitsForConnectivity = false
        let s = session ?? URLSession(configuration: cfg)
        let data: Data, antwort: URLResponse
        do { (data, antwort) = try await s.data(for: req) } catch { throw AbrufFehler.netz }
        guard let h = antwort as? HTTPURLResponse else { throw AbrufFehler.ungueltig }
        switch h.statusCode {
        case 200: break
        case 401: throw AbrufFehler.schluesselAbgewiesen
        case 404: throw AbrufFehler.endpunktAus
        default: throw AbrufFehler.netz
        }
        guard data.count < 20_000, let m = try? JSONDecoder().decode(Meldung.self, from: data), m.v >= 1 else { throw AbrufFehler.ungueltig }
        return m
    }

    /// Holt, merkt sich den Erfolg im gemeinsamen Speicher und gibt den neuesten bekannten Stand zurück (bei Fehler den alten).
    static func auffrischen() async -> (stand: Stand?, fehler: AbrufFehler?) {
        let k = Speicher.konfiguration()
        do {
            let m = try await holen(konfiguration: k, schluessel: Zugriff.lesen())
            let s = Stand(meldung: m, abgerufen: Date())
            Speicher.sichern(s)
            return (s, nil)
        } catch let f as AbrufFehler {
            return (Speicher.stand(), f)
        } catch {
            return (Speicher.stand(), .netz)
        }
    }
}
