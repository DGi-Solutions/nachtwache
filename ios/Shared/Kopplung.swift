import Foundation

/// Link aus dem QR-Code: nachtwache://koppeln?a=<https-Adresse des Widget-Anschlusses>&c=<Einmalcode>&f=<Fingerabdruck des Zertifikats>
struct KopplungsLink: Equatable {
    let adresse: URL
    let code: String
    /// SHA-256 des Zertifikats des Servers: nur dieses Zertifikat wird bei der Kopplung und danach akzeptiert.
    let fingerabdruck: String

    /// Nur das Schema nachtwache://koppeln mit einer https-Adresse, einem Fingerabdruck (64 Hexzeichen) und einem Code aus URL-sicheren Zeichen.
    static func von(_ url: URL) -> KopplungsLink? {
        guard url.scheme?.lowercased() == "nachtwache", url.host?.lowercased() == "koppeln",
              let q = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems,
              let a = q.first(where: { $0.name == "a" })?.value, let c = q.first(where: { $0.name == "c" })?.value,
              let f = Verbindung.normalisiert(q.first(where: { $0.name == "f" })?.value),
              (16...128).contains(c.count), c.allSatisfy({ $0.isASCII && ($0.isLetter || $0.isNumber || $0 == "-" || $0 == "_") }),
              var k = URLComponents(string: a.trimmingCharacters(in: .whitespaces)), let s = k.scheme?.lowercased(), s == "https",
              let h = k.host, !h.isEmpty else { return nil }
        k.path = ""; k.query = nil; k.fragment = nil; k.user = nil; k.password = nil
        guard let ziel = k.url else { return nil }
        return KopplungsLink(adresse: ziel, code: c, fingerabdruck: f)
    }

    /// Adresse zur Anzeige und zum Speichern, z. B. https://192.168.1.20:8790
    var adresseText: String { adresse.absoluteString }
}

struct Kopplungsergebnis: Equatable {
    let schluessel: String
    let name: String
}

enum Kopplung {
    /// Löst den Einmalcode am Widget-Anschluss ein. Der Server erzeugt dabei den Zugriffsschlüssel und gibt ihn einmal zurück.
    static func einloesen(_ link: KopplungsLink, session: URLSession? = nil) async throws -> Kopplungsergebnis {
        guard var c = URLComponents(url: link.adresse, resolvingAgainstBaseURL: false) else { throw AbrufFehler.adresseUngueltig }
        c.path = "/api/koppeln"
        guard let url = c.url else { throw AbrufFehler.adresseUngueltig }
        var req = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 10)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.setValue("application/json", forHTTPHeaderField: "Accept")
        req.httpBody = try JSONSerialization.data(withJSONObject: ["code": link.code])
        let s = session ?? Verbindung.session(fingerabdruck: link.fingerabdruck)
        defer { if session == nil { s.finishTasksAndInvalidate() } }
        var letzter: Error = AbrufFehler.netz
        for versuch in 0..<2 {   // beim ersten Zugriff fragt iOS nach dem lokalen Netzwerk; die erste Anfrage kann daran scheitern
            if versuch > 0 { try? await Task.sleep(nanoseconds: 2_500_000_000) }
            do {
                let (data, antwort) = try await s.data(for: req)
                guard let h = antwort as? HTTPURLResponse else { throw AbrufFehler.ungueltig }
                switch h.statusCode {
                case 200: break
                case 403: throw AbrufFehler.kopplungAbgelehnt
                case 404, 405: throw AbrufFehler.endpunktAus
                default: throw AbrufFehler.netz
                }
                guard data.count < 4_000, let j = try JSONSerialization.jsonObject(with: data) as? [String: Any],
                      let k = j["schluessel"] as? String, (20...200).contains(k.count) else { throw AbrufFehler.ungueltig }
                let n = (j["name"] as? String).map { String($0.prefix(40)) } ?? ""
                return Kopplungsergebnis(schluessel: k, name: n)
            } catch let f as AbrufFehler where f != .netz {
                throw f
            } catch {
                if Verbindung.zertifikatAbgelehnt(s) { throw AbrufFehler.zertifikatAbweichend }
                letzter = AbrufFehler.netz
            }
        }
        throw letzter
    }
}
