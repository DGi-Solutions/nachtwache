import Foundation

/// Der laufende Auftrag; der Server schickt ihn nur, wenn die Vollansicht freigegeben ist.
struct Lauf: Codable, Equatable {
    var projekt: String?
    var ziel: String = ""
    var laeuftS: Int?, fristS: Int?
    var pct: Int?
    var schritt: String?
    var restS: Int?
    var schrittSeit: String?

    enum CodingKeys: String, CodingKey { case projekt, ziel, pct, schritt, laeuftS = "laeuft_s", fristS = "frist_s", restS = "rest_s", schrittSeit = "schritt_seit" }
}

/// „seit 5 min“ aus einem ISO-8601-Zeitpunkt, sonst nil
func seitText(_ iso: String?, jetzt: Date = Date()) -> String? {
    guard let iso else { return nil }
    let f = ISO8601DateFormatter()
    var d = f.date(from: iso)
    if d == nil { f.formatOptions = [.withInternetDateTime, .withFractionalSeconds]; d = f.date(from: iso) }
    return d.map { "seit \(max(0, Int(jetzt.timeIntervalSince($0) / 60))) min" }
}

/// Antwort von GET /api/widget (Zahlen und ein Zustandswort, mit Vollansicht auch der laufende Auftrag; siehe docs/widget.md).
struct Meldung: Codable, Equatable {
    var v: Int = 1
    var arbeiter: String = "Arbeiter"
    var zustand: String = "keine_daten"
    var laeuft: Int = 0
    var laeuftMin: Int = 0
    var wartend: Int = 0
    var fertig: Int = 0
    var fehler: Int = 0
    var zurueckgestellt: Int = 0
    var tokS: Double?
    var gpuPct: Int?
    var gpuC: Int?
    var alterS: Int?
    /// Der Server bietet die Vollansicht an (widget.voll); sonst zeigt die App nur Einrichtung und Kachel.
    var voll: Bool = false
    var lauf: Lauf?

    enum CodingKeys: String, CodingKey {
        case v, arbeiter, zustand, laeuft, wartend, heute, voll, lauf
        case laeuftMin = "laeuft_min", tokS = "tok_s", gpuPct = "gpu_pct", gpuC = "gpu_c", alterS = "alter_s"
    }
    enum HeuteKeys: String, CodingKey { case fertig, fehler, zurueckgestellt }

    init() {}

    init(from d: Decoder) throws {
        let c = try d.container(keyedBy: CodingKeys.self)
        v = (try? c.decode(Int.self, forKey: .v)) ?? 1
        arbeiter = (try? c.decode(String.self, forKey: .arbeiter)) ?? "Arbeiter"
        zustand = (try? c.decode(String.self, forKey: .zustand)) ?? "keine_daten"
        laeuft = (try? c.decode(Int.self, forKey: .laeuft)) ?? 0
        laeuftMin = (try? c.decode(Int.self, forKey: .laeuftMin)) ?? 0
        wartend = (try? c.decode(Int.self, forKey: .wartend)) ?? 0
        tokS = try? c.decode(Double.self, forKey: .tokS)
        gpuPct = try? c.decode(Int.self, forKey: .gpuPct)
        gpuC = try? c.decode(Int.self, forKey: .gpuC)
        alterS = try? c.decode(Int.self, forKey: .alterS)
        voll = (try? c.decode(Bool.self, forKey: .voll)) ?? false
        lauf = try? c.decode(Lauf.self, forKey: .lauf)
        if let h = try? c.nestedContainer(keyedBy: HeuteKeys.self, forKey: .heute) {
            fertig = (try? h.decode(Int.self, forKey: .fertig)) ?? 0
            fehler = (try? h.decode(Int.self, forKey: .fehler)) ?? 0
            zurueckgestellt = (try? h.decode(Int.self, forKey: .zurueckgestellt)) ?? 0
        }
    }

    func encode(to e: Encoder) throws {
        var c = e.container(keyedBy: CodingKeys.self)
        try c.encode(v, forKey: .v); try c.encode(arbeiter, forKey: .arbeiter); try c.encode(zustand, forKey: .zustand)
        try c.encode(laeuft, forKey: .laeuft); try c.encode(laeuftMin, forKey: .laeuftMin); try c.encode(wartend, forKey: .wartend)
        try c.encodeIfPresent(tokS, forKey: .tokS); try c.encodeIfPresent(gpuPct, forKey: .gpuPct)
        try c.encodeIfPresent(gpuC, forKey: .gpuC); try c.encodeIfPresent(alterS, forKey: .alterS); try c.encode(voll, forKey: .voll); try c.encodeIfPresent(lauf, forKey: .lauf)
        var h = c.nestedContainer(keyedBy: HeuteKeys.self, forKey: .heute)
        try h.encode(fertig, forKey: .fertig); try h.encode(fehler, forKey: .fehler); try h.encode(zurueckgestellt, forKey: .zurueckgestellt)
    }
}

/// Letzter erfolgreicher Abruf, im gemeinsamen Speicher von App und Widget.
struct Stand: Codable, Equatable {
    var meldung: Meldung
    var abgerufen: Date
}
