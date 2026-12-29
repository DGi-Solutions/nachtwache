import Foundation

// Vollansicht: dieselben Daten wie die Nachtwache-Seite (Status, Verlauf, Warteschlange, Aufträge), geholt über /api/app/… (nur wenn der Server widget.voll an hat).
// Alle Felder sind optional: Der Server darf Felder ergänzen oder weglassen, ohne dass die App die Antwort verwirft.

struct VollAuftrag: Decodable, Identifiable, Equatable {
    var id: String
    var status: String?, von: String?, projekt: String?, ziel: String?, kategorie: String?, prio: String?
    var rc: Int?, versuch: Int?
    var dauerS: Double?
    var erstellt: String?, gestartet: String?, fertig: String?
    var modus: String?
    var laeuftS: Double?, fristS: Double?
    var fortschritt: Fortschritt?
    struct Fortschritt: Decodable, Equatable { var pct: Double?, restS: Double?; var schritt: String?, stand: String?, schrittSeit: String? }
}

struct VollDetail: Decodable, Equatable {
    var id: String
    var status: String?, projekt: String?, von: String?, prio: String?, modus: String?, repo: String?, kategorie: String?
    var text: String?, antwort: String?
    var rc: Int?, versuch: Int?
    var dauerS: Double?
    var erstellt: String?, gestartet: String?, fertig: String?
    var fortschritt: VollAuftrag.Fortschritt?
}

struct VollPunkt: Decodable, Identifiable, Equatable {
    var t: Double
    var einTokS: Double?, ausTokS: Double?, gpuC: Double?, gpuPct: Double?, gpuLuefter: Double?, last: Double?, cpuDruck: Double?
    var id: Double { t }
    var zeit: Date { Date(timeIntervalSince1970: t) }
}

struct VollVerlauf: Decodable { var bereich: String?; var punkte: [VollPunkt]? }
struct VollAuftragsliste: Decodable { var auftraege: [VollAuftrag]?; var anzahl: Int?; var heute: String? }

struct VollStatus: Decodable {
    var daten: Daten?
    var auftraegeHeute: Heute?
    var gesamt: Gesamt?
    var jetzt: Double?
    var ersparnis: Tolerant<Ersparnis>?

    struct Daten: Decodable {
        var stand: String?
        var ki: KI?
        var tokens: Tokens?
        var gpu: GPU?
        var system: System?
        var warteschlange: Schlange?
        var verlauf: [VollPunkt]?
        var openhack: Tolerant<OpenHack>?
        var tafel: Tolerant<Tafel>?
    }
    struct KI: Decodable { var activeGenerations: Int?, queuedGenerations: Int?; var emergency: Bool?; var modell: [Modell]?; var worker: String?, ollama: String?, proxy: String? }
    struct Modell: Decodable, Equatable { var name: String?; var kontext: Int? }
    struct Tokens: Decodable { var liveAusTokS: Double?; var kontextToken: Int?; var heuteEin: Int?, heuteAus: Int?, heuteAnfragen: Int? }
    struct GPU: Decodable { var tempC: Double?, auslastungPct: Double?, vramMib: Double?, vramGesamtMib: Double?, leistungW: Double?, taktMhz: Double?, luefterPct: Double?
        var name: String?, treiber: String?; var leistungMaxW: Int?, taktMaxMhz: Int?, speichertaktMaxMhz: Int?, pcieGen: Int?, pcieBreite: Int?, kerne: Int? }
    struct System: Decodable { var kerne: Int?; var cpuModell: String?; var ramTaktMts: Int?; var cpuDruckPct: Double?, ramFreiGib: Double?, ramGesamtGib: Double?, swapBelegtGib: Double? }
    struct Schlange: Decodable {
        var pausiert: Bool?
        var laeuft: [VollAuftrag]?
        var wartend: Int?
        var wartendListe: [VollAuftrag]?
        var heuteFertig: Int?, heuteFehler: Int?, heuteZurueckgestellt: Int?
        var letzte: [VollAuftrag]?
    }
    struct Heute: Decodable { var fertig: Int?, fehler: Int?, eingereiht: Int? }
    struct Gesamt: Decodable { var ein: Int?, aus: Int?, anfragen: Int?; var seit: String?; var tage: Int? }
}

/// Gegenwert der lokalen Tokens zu Claude-Listenpreisen (vom Server gerechnet), je Vergleichsmodell
struct Ersparnis: Decodable {
    var id: String?, modell: String?
    var heute: [Double]?, monat: [Double]?
    var tage: Int?
    var vergleiche: [Wert]?

    struct Wert: Decodable, Identifiable, Equatable {
        var id: String
        var modell: String?
        var heute: [Double]?, monat: [Double]?
    }

    /// Die gewählte Rechnung; ohne passende Wahl (oder bei einem älteren Server) die Vorauswahl des Servers
    func gewaehlt(_ wahl: String) -> Wert {
        vergleiche?.first { $0.id == wahl } ?? vergleiche?.first { $0.id == id } ?? Wert(id: id ?? "", modell: modell, heute: heute, monat: monat)
    }
    var hatInhalt: Bool { heute?.count == 2 && monat?.count == 2 }
}

/// Optionale Sicherheitsscans (OpenHack), vom Sammler in `daten.openhack`; fehlt der Abschnitt oder hat er eine unerwartete Form, bleibt er nil
/// und die übrige Ansicht unberührt. Es wird nichts davon gespeichert.
struct Tolerant<T: Decodable>: Decodable {
    var wert: T?
    init(from decoder: Decoder) throws { wert = try? T(from: decoder) }
}

struct OpenHack: Decodable {
    var stand: String?, fehler: String?
    var laufend: [Scan]?, letzte: [Scan]?

    struct Scan: Decodable {
        var id: String?, projekt: String?, modell: String?, zustand: String?, phase: String?, start: String?, ende: String?
        var laufzeitS: Double?
        var anfragen: Int?, tokenEin: Int?, tokenAus: Int?, bestaetigt: Int?
        var befunde: Befunde?
        var fehler: String?
        var liste: [Befund]?
        var letztesEreignis: Ereignis?
    }
    struct Befunde: Decodable, Equatable { var critical: Int?, high: Int?, medium: Int?, low: Int?, info: Int? }
    struct Befund: Decodable {
        var titel: String?, schwere: String?, cwe: String?, datei: String?, pruefung: String?
        var zeile: Int?
    }
    struct Ereignis: Decodable { var zeit: String?, text: String? }

    /// Zeigt die Karte nur, wenn es etwas zu zeigen gibt (keine leere Karte)
    var hatInhalt: Bool { !((laufend ?? []).isEmpty && (letzte ?? []).isEmpty && (fehler ?? "").isEmpty) }
}

/// Optionale Aufgabentafel, vom Sammler in `daten.tafel`; wie bei den Scans bleibt der Rest lesbar, wenn sie fehlt oder unerwartet aussieht.
struct Tafel: Decodable {
    var karten: [AufgabenKarte]?
    var fehler: String?
    var hatInhalt: Bool { !((karten ?? []).isEmpty && (fehler ?? "").isEmpty) }
}
struct AufgabenKarte: Decodable {
    var nr: Int?
    var spalte: String?, fuer: String?, titel: String?, ziel: String?, abnahme: String?, stand: String?, schritt: String?, geaendert: String?
}

enum VollAbruf {
    static let maxBytes = 3_000_000

    /// GET <Adresse>/api/app/<pfad>?<abfrage> mit Zugriffsschlüssel, über TLS mit dem gepinnten Zertifikat.
    static func holen<T: Decodable>(_ pfad: String, abfrage: [String: String] = [:], als typ: T.Type, konfiguration k: Konfiguration, schluessel: String?, session: URLSession? = nil) async throws -> T {
        guard !k.adresse.trimmingCharacters(in: .whitespaces).isEmpty, let schluessel, !schluessel.isEmpty else { throw AbrufFehler.nichtEingerichtet }
        guard let basis = Abruf.adresse(k.adresse), var c = URLComponents(url: basis, resolvingAgainstBaseURL: false) else { throw AbrufFehler.adresseUngueltig }
        let pin = (k.fingerabdruck ?? "").trimmingCharacters(in: .whitespaces)
        if !pin.isEmpty, Verbindung.normalisiert(pin) == nil { throw AbrufFehler.fingerabdruckUngueltig }
        c.path = "/api/app/" + pfad
        c.queryItems = abfrage.isEmpty ? nil : abfrage.sorted { $0.key < $1.key }.map { URLQueryItem(name: $0.key, value: $0.value) }
        guard let url = c.url else { throw AbrufFehler.adresseUngueltig }
        var req = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 15)
        req.setValue("Bearer \(schluessel)", forHTTPHeaderField: "Authorization")
        req.setValue("application/json", forHTTPHeaderField: "Accept")
        let s = session ?? Verbindung.session(fingerabdruck: pin.isEmpty ? nil : pin)
        defer { if session == nil { s.finishTasksAndInvalidate() } }
        let data: Data, antwort: URLResponse
        do { (data, antwort) = try await s.data(for: req) } catch { throw Verbindung.zertifikatAbgelehnt(s) ? AbrufFehler.zertifikatAbweichend : AbrufFehler.netz }
        guard let h = antwort as? HTTPURLResponse else { throw AbrufFehler.ungueltig }
        switch h.statusCode {
        case 200: break
        case 401: throw AbrufFehler.schluesselAbgewiesen
        case 404: throw AbrufFehler.endpunktAus
        default: throw AbrufFehler.netz
        }
        let d = JSONDecoder(); d.keyDecodingStrategy = .convertFromSnakeCase
        guard data.count < maxBytes, let wert = try? d.decode(T.self, from: data) else { throw AbrufFehler.ungueltig }
        return wert
    }
}

/// Aufbereitung für die Anzeige
enum VollText {
    /// Anzeigename einer Kategorie des Servers (laeuft, wartend, fertig, fehler, zurueckgestellt …)
    static func kategorie(_ k: String?) -> String? {
        guard let k, !k.isEmpty else { return nil }
        switch k {
        case "laeuft": return "Läuft"
        case "wartend": return "Wartet"
        case "zurueckgestellt": return "Zurückgestellt"
        default: return k.prefix(1).uppercased() + k.dropFirst()
        }
    }
    static func dauer(_ s: Double?) -> String {
        guard let s, s >= 0 else { return "–" }
        let m = Int((s / 60).rounded())
        if s < 90 { return "\(Int(s)) s" }
        if m < 90 { return "\(m) Min" }
        return String(format: "%d:%02d h", m / 60, m % 60)
    }
    static func zahl(_ n: Int?) -> String {
        guard let n else { return "–" }
        if n >= 1_000_000 { return String(format: "%.1f Mio", Double(n) / 1_000_000) }
        if n >= 10_000 { return String(format: "%.0f Tsd", Double(n) / 1_000) }
        return "\(n)"
    }
    /// Höchstens n Punkte (gleichmäßig ausgewählt), damit Diagramme flüssig bleiben
    static func ausduennen(_ p: [VollPunkt], auf n: Int = 160) -> [VollPunkt] {
        guard p.count > n, n > 1 else { return p }
        let schritt = Double(p.count - 1) / Double(n - 1)
        return (0..<n).map { p[Int((Double($0) * schritt).rounded())] }
    }
}
