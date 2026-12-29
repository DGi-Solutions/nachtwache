import SwiftUI
import Charts

/// Holt Status, Verlauf und Aufträge für die Vollansicht und hält sie bereit.
@MainActor
final class VollModell: ObservableObject {
    @Published var status: VollStatus?
    @Published var punkte: [VollPunkt] = []
    @Published var auftraege: [VollAuftrag] = []
    @Published var fehler: AbrufFehler?
    @Published var geholt: Date?
    @Published var bereich = "2h"
    /// Beispieldaten ohne Server (für die erste Ansicht und die App-Prüfung)
    @Published var demo = false
    static let bereiche = [("30m", "30 Min"), ("1h", "1 Std"), ("2h", "2 Std"), ("6h", "6 Std"), ("12h", "12 Std"), ("24h", "24 Std"), ("7d", "7 Tage")]

    func aktualisieren(_ k: Konfiguration, _ schluessel: String?) async {
        if demo { return }
        do {
            let s = try await VollAbruf.holen("status", als: VollStatus.self, konfiguration: k, schluessel: schluessel)
            status = s; fehler = nil; geholt = Date()
            if let l = try? await VollAbruf.holen("auftraege", abfrage: ["tag": "alle"], als: VollAuftragsliste.self, konfiguration: k, schluessel: schluessel) { auftraege = l.auftraege ?? [] }
            if let v = try? await VollAbruf.holen("verlauf", abfrage: ["bereich": bereich], als: VollVerlauf.self, konfiguration: k, schluessel: schluessel) { punkte = VollText.ausduennen(v.punkte ?? []) }
            else if punkte.isEmpty { punkte = VollText.ausduennen(s.daten?.verlauf ?? []) }
        } catch let f as AbrufFehler { fehler = f } catch { fehler = .netz }
    }

    func bereichWechseln(_ b: String, _ k: Konfiguration, _ schluessel: String?) async {
        bereich = b
        if demo { demoLaden(); return }
        if let v = try? await VollAbruf.holen("verlauf", abfrage: ["bereich": b], als: VollVerlauf.self, konfiguration: k, schluessel: schluessel) { punkte = VollText.ausduennen(v.punkte ?? []) }
    }

    func detail(_ id: String, _ k: Konfiguration, _ schluessel: String?) async -> VollDetail? {
        if demo { return VollDetail(id: id, text: "Beispielauftrag: Die Lint-Warnungen im Modul auswerten und eine kurze Zusammenfassung schreiben.", antwort: "Beispielantwort: 14 Warnungen, 11 davon harmlos. Die drei übrigen sind im Bericht aufgeführt.") }
        return try? await VollAbruf.holen("auftrag", abfrage: ["id": id], als: VollDetail.self, konfiguration: k, schluessel: schluessel)
    }
}

extension VollModell {
    static let demoMeldung: Meldung = {
        var m = Meldung(); m.arbeiter = "Clawbot"; m.zustand = "arbeitet"; m.laeuft = 1; m.laeuftMin = 6; m.wartend = 12
        m.fertig = 18; m.fehler = 4; m.zurueckgestellt = 4; m.tokS = 42.7; m.gpuPct = 80; m.gpuC = 67; m.alterS = 3; m.voll = true
        return m
    }()

    /// Erfundene Beispielscans (nur Demo, keine echten Befunde)
    static var demoScans: String {
        let f = ISO8601DateFormatter(), jetzt = Date()
        func z(_ s: Double) -> String { f.string(from: jetzt.addingTimeInterval(-s)) }
        return """
        {"stand":"\(z(0))","laufend":[{"id":"demo-scan-1","projekt":"shop","modell":"demo-modell:35b","zustand":"laeuft","phase":"Befunde werden geprüft","start":"\(z(1769))","laufzeit_s":1769,"anfragen":18,"token_ein":79760,"token_aus":48225,
        "befunde":{"critical":0,"high":0,"medium":1,"low":0,"info":0},"bestaetigt":0,
        "liste":[{"titel":"Eingabe im Suchfeld wird ungeprüft in die Seite geschrieben","schwere":"medium","cwe":"CWE-79","datei":"suche.php","zeile":41,"pruefung":"pending"}],
        "letztes_ereignis":{"zeit":"\(z(20))","text":"Befund 1 von 1 wird geprüft"}}],
        "letzte":[{"id":"demo-scan-2","projekt":"shop","modell":"demo-modell:35b","zustand":"complete","phase":"Scan beendet","start":"\(z(90000))","ende":"\(z(87700))","laufzeit_s":2280,"anfragen":21,"token_ein":106000,"token_aus":86000,
        "befunde":{"critical":0,"high":1,"medium":0,"low":2,"info":0},"bestaetigt":1,
        "liste":[{"titel":"Passwort-Zurücksetzen ohne Ablaufzeit des Links","schwere":"high","cwe":"CWE-640","datei":"konto.php","zeile":118,"pruefung":"confirmed"},
        {"titel":"Fehlermeldung verrät, ob ein Konto existiert","schwere":"low","cwe":"CWE-204","datei":"login.php","zeile":57,"pruefung":"uncertain"},
        {"titel":"Sitzungs-Cookie ohne SameSite","schwere":"low","cwe":"CWE-1275","datei":"sitzung.php","zeile":9,"pruefung":"uncertain"},
        {"titel":"Vermutete SQL-Einschleusung","schwere":"medium","cwe":"CWE-89","datei":"suche.php","zeile":63,"pruefung":"rejected"}]},
        {"id":"demo-scan-3","projekt":"blog","modell":"demo-modell:35b","zustand":"partial","phase":"Scan teilweise beendet","start":"\(z(172000))","ende":"\(z(170500))","laufzeit_s":1500,"anfragen":16,"token_ein":88000,"token_aus":53000,
        "befunde":{"critical":0,"high":0,"medium":0,"low":0,"info":0},"bestaetigt":0,"fehler":"Modell-Anfrage nach 3 Versuchen abgebrochen (Zeitüberschreitung)","liste":[]}]}
        """
    }

    /// Erfundene Beträge zu den Demo-Tokens (Listenpreise, Kurs 0,924)
    static let demoErsparnis = """
    {"id":"sonnet-5-6","modell":"Sonnet 5.6","heute":[3.09,7.32],"monat":[61.80,146.40],"tage":20,"vergleiche":[
    {"id":"haiku-5-5","modell":"Haiku 5.5","heute":[0.17,0.37],"monat":[3.40,7.40]},
    {"id":"sonnet-5-6","modell":"Sonnet 5.6","heute":[3.09,7.32],"monat":[61.80,146.40]},
    {"id":"opus-5-6","modell":"Opus 5.6","heute":[6.19,14.64],"monat":[123.80,292.80]},
    {"id":"fable-5-2","modell":"Fable 5.2","heute":[11.92,29.28],"monat":[238.40,585.60]}]}
    """

    func demoLaden() {
        demo = true; fehler = nil; geholt = Date()
        let n = 120, jetzt = Date().timeIntervalSince1970
        punkte = (0..<n).map { i in
            let w = Double(i)
            return VollPunkt(t: jetzt - Double(n - i) * 60, einTokS: 5 + 3 * sin(w / 9), ausTokS: 42 + 6 * sin(w / 7) + 2 * cos(w / 3), gpuC: 66 + 3 * sin(w / 15), gpuPct: 80 + 8 * sin(w / 11), gpuLuefter: 60, last: 2, cpuDruck: 1)
        }
        func a(_ i: Int, _ ziel: String, _ kat: String, rc: Int? = nil, dauer: Double? = nil, pct: Double? = nil, seit: Int? = nil) -> String {
            "{\"id\":\"demo-\(i)\",\"ziel\":\"\(ziel)\",\"projekt\":\"projekt-a\",\"kategorie\":\"\(kat)\"" + (rc.map { ",\"rc\":\($0)" } ?? "") + (dauer.map { ",\"dauer_s\":\($0)" } ?? "") +
            (pct.map { ",\"fortschritt\":{\"pct\":\($0),\"rest_s\":540,\"schritt\":\"Aufgabe gelesen, Plan erstellt\"}" } ?? "") +
            (seit.map { ",\"laeuft_s\":\($0),\"frist_s\":1800,\"modus\":\"analyse\"" } ?? "") + "}"
        }
        let laeuft = [a(1, "Lint-Warnungen im Modul auswerten", "laeuft", pct: 38, seit: 372)]
        let wartend = [a(2, "Logausgaben auf Datenschutz durchsehen", "wartend"), a(3, "Beispiele im README prüfen", "wartend"), a(4, "Abhängigkeiten auf Aktualisierungen prüfen", "wartend")]
        let letzte = [a(5, "Tests für den Parser ergänzen", "fertig", rc: 0, dauer: 412), a(6, "Übersetzungen abgleichen", "fertig", rc: 0, dauer: 188), a(7, "Build-Skript vereinfachen", "fehler", rc: 1, dauer: 95)]
        let json = """
        {"daten":{"ki":{"modell":[{"name":"demo-modell:35b","kontext":65536}]},"tokens":{"live_aus_tok_s":42.7,"heute_ein":2409000,"heute_aus":310450,"heute_anfragen":141},
        "gpu":{"name":"Beispiel-Grafikkarte","takt_max_mhz":2600,"speichertakt_max_mhz":8000,"leistung_max_w":300,"pcie_gen":4,"pcie_breite":16,"temp_c":67,"auslastung_pct":80,"vram_mib":21000,"vram_gesamt_mib":24576,"leistung_w":240},
        "system":{"cpu_modell":"Beispiel-Prozessor","ram_takt_mts":5600,"kerne":16,"ram_frei_gib":12.5,"ram_gesamt_gib":32,"cpu_druck_pct":4,"swap_belegt_gib":0},
        "warteschlange":{"pausiert":false,"wartend":12,"heute_fertig":18,"heute_fehler":4,"heute_zurueckgestellt":4,
        "laeuft":[\(laeuft.joined(separator: ","))],"wartend_liste":[\(wartend.joined(separator: ","))],"letzte":[\(letzte.joined(separator: ","))]},"openhack":\(Self.demoScans),"tafel":{"karten":[{"nr":1,"spalte":"Arbeit","fuer":"Projekt A","titel":"Suche beschleunigen","ziel":"Antwort unter einer Sekunde","stand":"Messung fertig","schritt":"Index bauen"},{"nr":2,"spalte":"Offen","fuer":"Projekt B","titel":"Handbuch aktualisieren"}]}},"ersparnis":\(Self.demoErsparnis)}
        """
        let d = JSONDecoder(); d.keyDecodingStrategy = .convertFromSnakeCase
        status = try? d.decode(VollStatus.self, from: Data(json.utf8))
        auftraege = (laeuft + wartend + letzte).compactMap { try? d.decode(VollAuftrag.self, from: Data($0.utf8)) }
    }
}

// MARK: Übersicht

struct UebersichtAnsicht: View {
    @ObservedObject var m: VollModell
    var anzeige: Anzeige
    var konfig: Konfiguration
    var schluessel: String
    var alleAuftraege: () -> Void
    @Environment(\.falz) private var falz
    @State private var gewaehlt: String?
    /// Vom Nutzer gewählte Reihenfolge der Kacheln (Kennungen, mit Komma getrennt); leer = Standard
    @AppStorage("kachelFolge") private var folge = ""
    /// Modell, mit dem die Ersparnis verglichen wird; leer = Vorauswahl des Servers
    @AppStorage("vergleichsmodell") private var vergleichsmodell = ""
    @State private var detail: VollDetail?

    var body: some View {
        NavigationStack {
            GeometryReader { g in
                let fenster = g.frame(in: .global)
                ZStack {
                    Nacht.hintergrund.ignoresSafeArea()
                    if let f = falz, f.rahmen.intersects(fenster) {
                        geteilt(f, fenster)
                    } else {
                        scroll(unten: 24) { oben; unten }
                    }
                }
            }
            .toolbar(.hidden, for: .navigationBar)
            .task { await m.aktualisieren(konfig, schluessel) }
        }
    }

    /// Halb geklappt (iPhone Duo): oberhalb des Falzes der Zustand, unterhalb die Warteschlange und die Messwerte
    @ViewBuilder private func geteilt(_ f: Falz, _ fenster: CGRect) -> some View {
        if f.quer {
            let hoehe = max(0, min(fenster.height, f.rahmen.minY - fenster.minY))
            let spalt = min(f.rahmen.height, max(0, fenster.height - hoehe))
            VStack(spacing: 0) {
                scroll(unten: 12) { oben }.frame(height: hoehe)
                Color.clear.frame(height: spalt)
                scroll(unten: 24) { unten }
            }
        } else {
            let breite = max(0, min(fenster.width, f.rahmen.minX - fenster.minX))
            let spalt = min(f.rahmen.width, max(0, fenster.width - breite))
            HStack(spacing: 0) {
                scroll(unten: 24) { buchLinks }.frame(width: breite)
                Color.clear.frame(width: spalt)
                scroll(unten: 24) { buchRechts }
            }
        }
    }

    // MARK: Buchansicht (iPhone Duo halb geklappt, Falz längs)

    /// Linke Seite: die Lage auf einen Blick, mit den beiden Verläufen
    @ViewBuilder private var buchLinks: some View {
        NachtKopf(zeile: m.geholt.map { "Stand \($0.formatted(date: .omitted, time: .shortened))" } ?? "Wird geladen …")
        if let f = m.fehler { Meldungszeile(text: f.text) }
        stapel(["status", "lauf", "heute", "ersparnis", "tempo", "gpu"])
    }

    /// Rechte Seite: Aufträge als Liste, daneben (darunter) der gewählte Auftrag im Detail, ohne Sprung in ein anderes Fenster
    @ViewBuilder private var buchRechts: some View {
        let liste = Array(m.auftraege.prefix(4))
        let aktiv = liste.first(where: { $0.id == gewaehlt }) ?? liste.first
        Karte {
            HStack { Kopf("Aufträge"); Spacer(); Button("Alle", action: alleAuftraege).font(.footnote).tint(Nacht.akzent) }
            if liste.isEmpty { Text("Nichts in der Warteschlange").font(.footnote).foregroundStyle(Nacht.gedaempft) }
            ForEach(liste) { a in
                Button { gewaehlt = a.id } label: {
                    AuftragZeile(a: a, laeuft: a.kategorie == "laeuft")
                        .padding(.horizontal, 8).padding(.vertical, 4)
                        .background(a.id == aktiv?.id ? Nacht.akzent.opacity(0.16) : Color.clear, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
                }.buttonStyle(.plain)
            }
            if m.auftraege.count > liste.count { Text("und \(m.auftraege.count - liste.count) weitere").font(.footnote).foregroundStyle(Nacht.gedaempft) }
        }
        if let a = aktiv {
            Karte {
                Kopf("Auftrag")
                Text(a.ziel ?? a.id).font(.headline)
                Text([a.projekt, VollText.kategorie(a.kategorie), a.rc.map { "Ergebnis \($0)" }, a.dauerS.map { VollText.dauer($0) }].compactMap { $0 }.joined(separator: " · ")).font(.footnote).foregroundStyle(Nacht.gedaempft)
                if let t = detail?.text, !t.isEmpty { Text(t).font(.footnote).lineLimit(3) }
                if let t = detail?.antwort, !t.isEmpty { Divider().overlay(Nacht.kartenRand); Text(t).font(.footnote).foregroundStyle(Nacht.gedaempft).lineLimit(3) }
                if detail == nil { ProgressView().frame(maxWidth: .infinity) }
            }
            .task(id: a.id) { detail = nil; detail = await m.detail(a.id, konfig, schluessel) }
        }
        stapel(["scans", "system"])
    }

    private func scroll<C: View>(unten: CGFloat, @ViewBuilder _ inhalt: () -> C) -> some View {
        ScrollView {
            VStack(spacing: 14) { inhalt() }
                .padding(.horizontal, 16).padding(.top, 4).padding(.bottom, unten)
        }
        .refreshable { await m.aktualisieren(konfig, schluessel) }
    }

    @ViewBuilder private var oben: some View {
        NachtKopf(zeile: m.geholt.map { "Stand \($0.formatted(date: .omitted, time: .shortened))" } ?? "Wird geladen …")
        if let f = m.fehler { Meldungszeile(text: f.text) }
        stapel(["status", "lauf", "heute", "ersparnis", "tempo"])
    }

    @ViewBuilder private var unten: some View {
        stapel(falz == nil ? ["gpu", "system", "schlange", "aufgaben", "scans"] : ["schlange", "aufgaben", "scans", "gpu", "system"])
    }

    // MARK: Kacheln verschieben (gedrückt halten und auf eine andere Kachel ziehen)

    private static let kachelNamen = ["status": "Zustand", "lauf": "Läuft jetzt", "heute": "Heute", "ersparnis": "Ersparnis", "tempo": "Tempo",
                                      "gpu": "Grafikkarte", "system": "Rechner", "schlange": "Warteschlange", "aufgaben": "Aufgaben", "scans": "Sicherheitsscans"]

    private func geordnet(_ ids: [String]) -> [String] {
        let o = folge.split(separator: ",").map(String.init)
        if o.isEmpty { return ids }
        return ids.sorted { (o.firstIndex(of: $0) ?? o.count) < (o.firstIndex(of: $1) ?? o.count) }
    }

    private func verschiebe(_ id: String, auf ziel: String) -> Bool {
        var alle = geordnet(falz == nil ? ["status", "lauf", "heute", "ersparnis", "tempo", "gpu", "system", "schlange", "aufgaben", "scans"]
                                        : ["status", "lauf", "heute", "ersparnis", "tempo", "schlange", "aufgaben", "scans", "gpu", "system"])
        guard id != ziel, let von = alle.firstIndex(of: id), let nach = alle.firstIndex(of: ziel) else { return false }
        alle.remove(at: von)
        alle.insert(id, at: nach)
        withAnimation { folge = alle.joined(separator: ",") }
        return true
    }

    @ViewBuilder private func kachel(_ id: String) -> some View {
        switch id {
        case "status": Karte { KachelAnsicht(a: anzeige, breit: true).frame(minHeight: 110) }
        case "lauf": lauf
        case "heute": heute
        case "ersparnis": ersparnis
        case "tempo": tempo
        case "gpu": gpu
        case "system": system
        case "schlange": schlange
        case "aufgaben": aufgaben
        case "scans": scans
        default: EmptyView()
        }
    }

    private func stapel(_ ids: [String]) -> some View {
        ForEach(geordnet(ids), id: \.self) { id in
            kachel(id)
                .draggable(id) {
                    Text(Self.kachelNamen[id] ?? id).font(.headline).foregroundStyle(.white)
                        .padding(.horizontal, 18).padding(.vertical, 12)
                        .background(Nacht.akzent.opacity(0.85), in: Capsule())
                }
                .dropDestination(for: String.self) { gezogen, _ in
                    gezogen.first.map { verschiebe($0, auf: id) } ?? false
                }
        }
    }

    private var daten: VollStatus.Daten? { m.status?.daten }

    /// Der laufende Auftrag wie auf der Webseite; den selbst gemeldeten Fortschritt liefert die Auftragsliste (gleiche Kennung)
    @ViewBuilder private var lauf: some View {
        if let q = daten?.warteschlange {
            let a = q.laeuft?.first
            LaufKarte(auftrag: a, fortschritt: a.flatMap { l in m.auftraege.first(where: { $0.id == l.id })?.fortschritt ?? l.fortschritt },
                      weitere: max(0, (q.laeuft?.count ?? 0) - 1), pausiert: q.pausiert == true, arbeiter: anzeige.name)
        }
    }

    /// Sicherheitsscans: nur wenn der Sammler sie liefert und es etwas zu zeigen gibt
    @ViewBuilder private var scans: some View {
        if let oh = daten?.openhack?.wert, oh.hatInhalt { ScanKarte(oh: oh) }
    }

    /// Aufgabentafel: nur wenn der Sammler sie liefert und Karten da sind
    @ViewBuilder private var aufgaben: some View {
        if let t = daten?.tafel?.wert, t.hatInhalt { AufgabenListe(t: t) }
    }

    private var heute: some View {
        let q = daten?.warteschlange, t = daten?.tokens
        return Karte {
            Kopf("Heute")
            HStack(spacing: 0) {
                Zahl(q?.heuteFertig, "fertig", Nacht.ok)
                Zahl(q?.heuteFehler, "Fehler", (q?.heuteFehler ?? 0) > 0 ? Nacht.schlecht : Nacht.gedaempft)
                Zahl(q?.heuteZurueckgestellt, "zurückgestellt", Nacht.warn)
                Zahl(q?.wartend, "warten", Nacht.akzent)
            }
            if let t {
                Divider().overlay(Nacht.kartenRand)
                HStack {
                    Label("\(VollText.zahl(t.heuteAnfragen)) Anfragen", systemImage: "arrow.left.arrow.right")
                    Spacer()
                    Text("\(VollText.zahl(t.heuteEin)) ein · \(VollText.zahl(t.heuteAus)) aus").monospacedDigit()
                }.font(.footnote).foregroundStyle(Nacht.gedaempft)
            }
        }
    }

    /// Ersparnis wie auf der Webseite; das Vergleichsmodell wählt man selbst
    @ViewBuilder private var ersparnis: some View {
        if let e = m.status?.ersparnis?.wert, e.hatInhalt {
            let w = e.gewaehlt(vergleichsmodell)
            Karte {
                HStack {
                    Kopf("Ersparnis")
                    Spacer()
                    if let liste = e.vergleiche, liste.count > 1 {
                        Picker("Vergleichsmodell", selection: Binding(get: { w.id }, set: { vergleichsmodell = $0 })) {
                            ForEach(liste) { Text($0.modell ?? $0.id).tag($0.id) }
                        }.pickerStyle(.menu).tint(Nacht.akzent)
                    }
                }
                HStack(spacing: 0) {
                    betrag(w.heute?.first, "heute")
                    betrag(w.monat?.first, "diesen Monat")
                }
                Divider().overlay(Nacht.kartenRand)
                Text("Gegenwert zum API-Listenpreis von Claude \(w.modell ?? "–"), Eingabe zum Cache-Preis. Mit vollem Eingabepreis: \(Self.euro(w.heute?.last)) heute, \(Self.euro(w.monat?.last)) im Monat.")
                    .font(.footnote).foregroundStyle(Nacht.gedaempft)
            }
        }
    }

    private static func euro(_ w: Double?) -> String { w.map { $0.formatted(.currency(code: "EUR").locale(Locale(identifier: "de_DE"))) } ?? "–" }

    private func betrag(_ wert: Double?, _ text: String) -> some View {
        VStack(spacing: 2) {
            Text(Self.euro(wert)).font(.system(size: 28, weight: .semibold, design: .rounded)).monospacedDigit().foregroundStyle(Nacht.ok).lineLimit(1).minimumScaleFactor(0.6)
            Text(text).font(.caption2).foregroundStyle(Nacht.gedaempft)
        }.frame(maxWidth: .infinity)
    }

    private var bereichswahl: some View {
        Picker("Zeitraum", selection: Binding(get: { m.bereich }, set: { b in Task { await m.bereichWechseln(b, konfig, schluessel) } })) {
            ForEach(VollModell.bereiche, id: \.0) { Text($0.1).tag($0.0) }
        }.pickerStyle(.menu).tint(Nacht.akzent)
    }

    private var tempo: some View {
        Karte {
            HStack {
                Kopf("Tempo")
                Spacer()
                bereichswahl
            }
            HStack(alignment: .firstTextBaseline, spacing: 6) {
                Text(daten?.tokens?.liveAusTokS.map { String(format: "%.1f", $0) } ?? "–").font(.system(size: 34, weight: .semibold, design: .rounded)).monospacedDigit()
                Text("Tok/s Ausgabe").font(.footnote).foregroundStyle(Nacht.gedaempft)
            }
            if m.punkte.count > 1 {
                Chart(m.punkte) { p in
                    AreaMark(x: .value("Zeit", p.zeit), y: .value("Tok/s", p.ausTokS ?? 0)).foregroundStyle(LinearGradient(colors: [Nacht.akzent.opacity(0.35), .clear], startPoint: .top, endPoint: .bottom))
                    LineMark(x: .value("Zeit", p.zeit), y: .value("Tok/s", p.ausTokS ?? 0)).foregroundStyle(Nacht.akzent).interpolationMethod(.monotone)
                }
                .chartYAxis { AxisMarks(position: .leading) { _ in AxisGridLine().foregroundStyle(Nacht.kartenRand); AxisValueLabel().foregroundStyle(Nacht.gedaempft) } }
                .chartXAxis { AxisMarks { _ in AxisValueLabel(format: .dateTime.hour().minute()).foregroundStyle(Nacht.gedaempft) } }
                .frame(height: 140)
            } else { Text("Noch kein Verlauf").font(.footnote).foregroundStyle(Nacht.gedaempft) }
        }
    }

    private var gpu: some View {
        let g = daten?.gpu
        return Karte {
            Kopf("Grafikkarte")
            if let name = g?.name {
                Text(name).font(.system(size: 17, weight: .semibold))
                Text(Self.gpuAngaben(g)).font(.footnote).foregroundStyle(Nacht.gedaempft)
            }
            HStack(spacing: 0) {
                Zahl(g?.auslastungPct.map { Int($0) }, "% Auslastung", Nacht.akzent)
                Zahl(g?.tempC.map { Int($0) }, "°C", (g?.tempC ?? 0) >= 80 ? Nacht.warn : Nacht.kalt)
                Zahl(g?.leistungW.map { Int($0) }, "Watt", Nacht.gedaempft)
            }
            if let v = g?.vramMib, let gesamt = g?.vramGesamtMib, gesamt > 0 {
                Balken(titel: "Videospeicher", wert: v / gesamt, text: String(format: "%.1f von %.1f GB", v / 1024, gesamt / 1024), farbe: Nacht.akzent2)
            }
            if m.punkte.count > 1 {
                Chart(m.punkte) { p in
                    LineMark(x: .value("Zeit", p.zeit), y: .value("Auslastung", p.gpuPct ?? 0), series: .value("Reihe", "Auslastung")).foregroundStyle(Nacht.akzent)
                    LineMark(x: .value("Zeit", p.zeit), y: .value("Temperatur", p.gpuC ?? 0), series: .value("Reihe", "Temperatur")).foregroundStyle(Nacht.warn)
                }
                .chartYScale(domain: 0...100)
                .chartYAxis { AxisMarks(position: .leading) { _ in AxisGridLine().foregroundStyle(Nacht.kartenRand); AxisValueLabel().foregroundStyle(Nacht.gedaempft) } }
                .chartXAxis { AxisMarks { _ in AxisValueLabel(format: .dateTime.hour().minute()).foregroundStyle(Nacht.gedaempft) } }
                .frame(height: 110)
                HStack(spacing: 14) { Legende("Auslastung %", Nacht.akzent); Legende("Temperatur °C", Nacht.warn) }
            }
        }
    }

    private static func gpuAngaben(_ g: VollStatus.GPU?) -> String {
        var t: [String] = []
        if let k = g?.kerne { t.append("\(k) GPU-Kerne") }
        if let v = g?.vramGesamtMib { t.append("\(Int((v / 1024).rounded())) GB " + (g?.kerne == nil ? "VRAM" : "gemeinsamer Speicher")) }
        if let w = g?.leistungMaxW { t.append("bis \(w) W") }
        if let m = g?.taktMaxMhz { t.append("Takt bis \(m) MHz") }
        if let m = g?.speichertaktMaxMhz { t.append("VRAM-Takt bis \(m) MHz") }
        if let gen = g?.pcieGen, let breite = g?.pcieBreite { t.append("PCIe \(gen).0 x\(breite)") }
        if let tr = g?.treiber { t.append("Treiber \(tr)") }
        return t.joined(separator: " · ")
    }

    private static func cpuName(_ s: String) -> String {
        s.replacingOccurrences(of: "(R)", with: "").replacingOccurrences(of: "(TM)", with: "")
    }

    private var system: some View {
        let s = daten?.system
        return Karte {
            Kopf("Rechner")
            if let c = s?.cpuModell {
                Label(Self.cpuName(c) + (s?.kerne.map { " · \($0) Kerne nutzbar" } ?? ""), systemImage: "cpu").font(.system(size: 15, weight: .semibold))
            }
            if let f = s?.ramFreiGib, let g = s?.ramGesamtGib, g > 0 {
                Balken(titel: "Arbeitsspeicher belegt", wert: (g - f) / g, text: String(format: "%.1f von %.0f GB", g - f, g), farbe: Nacht.kalt)
            }
            if let t = s?.ramTaktMts { Text("RAM-Takt \(t) MT/s").font(.footnote).foregroundStyle(Nacht.gedaempft) }
            if let c = s?.cpuDruckPct { Balken(titel: "Prozessor-Druck", wert: min(max(c / 100, 0), 1), text: String(format: "%.0f %%", c), farbe: Nacht.akzent) }
            if let sw = s?.swapBelegtGib, sw > 0.05 { Text(String(format: "Auslagerung: %.1f GB", sw)).font(.footnote).foregroundStyle(Nacht.warn) }
            if let mod = daten?.ki?.modell?.first?.name { Label(mod, systemImage: "brain").font(.footnote).foregroundStyle(Nacht.gedaempft) }
        }
    }

    private var schlange: some View {
        let q = daten?.warteschlange
        return Karte {
            HStack { Kopf("Warteschlange"); Spacer(); Button("Alle Aufträge", action: alleAuftraege).font(.footnote).tint(Nacht.akzent) }
            ForEach(q?.laeuft ?? []) { a in AuftragZeile(a: a, laeuft: true) }
            ForEach((q?.wartendListe ?? []).prefix(6)) { a in AuftragZeile(a: a, laeuft: false) }
            if (q?.laeuft ?? []).isEmpty && (q?.wartendListe ?? []).isEmpty { Text("Nichts in der Warteschlange").font(.footnote).foregroundStyle(Nacht.gedaempft) }
            else if (q?.wartend ?? 0) > 6 { Text("und \((q?.wartend ?? 0) - 6) weitere").font(.footnote).foregroundStyle(Nacht.gedaempft) }
        }
    }
}

// MARK: Aufgabentafel (optional)

struct AufgabenListe: View {
    var t: Tafel
    var body: some View {
        let karten = t.karten ?? []
        Karte {
            Kopf("Aufgaben der Chats")
            if let f = t.fehler, !f.isEmpty { Text("Aufgaben nicht lesbar: \(f)").font(.footnote).foregroundStyle(Nacht.warn) }
            ForEach(Array(karten.enumerated()), id: \.offset) { i, k in
                if i > 0 { Divider().overlay(Nacht.kartenRand) }
                AufgabenZeile(k: k)
            }
        }
    }
}

struct AufgabenZeile: View {
    var k: AufgabenKarte

    private var zustand: (String, Color) {
        switch k.spalte ?? "" {
        case "Arbeit": return ("in Arbeit", Nacht.ok)
        case "Wartet": return ("wartet", Nacht.warn)
        case "Offen": return ("offen", Nacht.gedaempft)
        case "Fertig": return ("fertig", Nacht.gedaempft)
        case let s: return (s.isEmpty ? "?" : s, Nacht.gedaempft)
        }
    }
    private var angaben: [(String, String)] {
        [("Stand", k.stand), ("Nächster Schritt", k.schritt), ("Ziel", k.ziel), ("Fertig, wenn", k.abnahme)].compactMap { n, w in
            guard let w, !w.isEmpty else { return nil }
            return (n, w)
        }
    }
    var body: some View {
        DisclosureGroup {
            VStack(alignment: .leading, spacing: 4) {
                ForEach(Array(angaben.enumerated()), id: \.offset) { _, a in
                    Text("\(a.0): \(a.1)").font(.footnote).foregroundStyle(Nacht.gedaempft).frame(maxWidth: .infinity, alignment: .leading)
                }
            }
            .padding(.top, 4)
        } label: {
            VStack(alignment: .leading, spacing: 2) {
                Text(k.titel ?? "?").font(.subheadline).multilineTextAlignment(.leading)
                HStack(spacing: 6) {
                    Text(zustand.0).foregroundStyle(zustand.1)
                    Text(k.fuer ?? "").foregroundStyle(Nacht.gedaempft)
                }
                .font(.caption)
            }
        }
    }
}

// MARK: Sicherheitsscans (optional)

struct ScanKarte: View {
    var oh: OpenHack
    var body: some View {
        let alle = (oh.laufend ?? []).map { ($0, true) } + (oh.letzte ?? []).prefix(3).map { ($0, false) }
        Karte {
            Kopf("Sicherheitsscans")
            if let f = oh.fehler, !f.isEmpty { Text("Scans nicht lesbar: \(f)").font(.footnote).foregroundStyle(Nacht.warn) }
            ForEach(Array(alle.enumerated()), id: \.offset) { i, e in
                if i > 0 { Divider().overlay(Nacht.kartenRand) }
                ScanZeile(s: e.0, laeuft: e.1)
            }
        }
    }
}

struct ScanZeile: View {
    var s: OpenHack.Scan
    var laeuft: Bool

    private var zustand: (String, Color) {
        switch s.zustand ?? "" {
        case "laeuft": return ("läuft", Nacht.ok)
        case "complete": return ("fertig", Nacht.ok)
        case "partial": return ("teilweise", Nacht.warn)
        case "unterbrochen": return ("unterbrochen", Nacht.warn)
        case "haengt": return ("hängt", Nacht.schlecht)
        case let z: return (z.isEmpty ? "?" : z, Nacht.gedaempft)
        }
    }
    private var zeit: String? {
        guard let t = laeuft ? nil : (s.ende ?? s.start), let d = ISO8601DateFormatter().date(from: t) else { return nil }
        return d.formatted(.dateTime.day().month().hour().minute())
    }
    private var ereignis: String? {
        guard laeuft, let e = s.letztesEreignis, let t = e.text, !t.isEmpty else { return nil }
        return t
    }
    private var befunde: [(String, Int)] {
        let b = s.befunde ?? .init()
        return [("critical", b.critical ?? 0), ("high", b.high ?? 0), ("medium", b.medium ?? 0), ("low", b.low ?? 0), ("info", b.info ?? 0)].filter { $0.1 > 0 }
    }
    /// Verworfene Befunde zuletzt (der Server liefert sie schon so; hier nur abgesichert)
    private var liste: [OpenHack.Befund] {
        let l = s.liste ?? []
        return l.filter { $0.pruefung != "rejected" } + l.filter { $0.pruefung == "rejected" }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 8) {
                Text(zustand.0).font(.caption.weight(.semibold)).padding(.horizontal, 8).padding(.vertical, 2)
                    .background(zustand.1.opacity(0.18), in: Capsule()).foregroundStyle(zustand.1)
                Text(s.projekt ?? "–").font(.subheadline.weight(.semibold)).lineLimit(1)
                Spacer(minLength: 0)
                if let z = zeit { Text(z).font(.caption).foregroundStyle(Nacht.gedaempft).monospacedDigit() }
            }
            if laeuft, let p = s.phase, !p.isEmpty { Text(p).font(.footnote).foregroundStyle(Nacht.gedaempft) }
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 126), spacing: 6, alignment: .leading)], alignment: .leading, spacing: 6) {
                if befunde.isEmpty { SchwereChip(art: "keine", text: "keine Befunde") }
                ForEach(befunde, id: \.0) { SchwereChip(art: $0.0, text: "\(SchwereChip.name($0.0)) \($0.1)") }
                if let b = s.bestaetigt, b > 0 { SchwereChip(art: "keine", text: "\(b) bestätigt") }
            }
            Text("\(laeuft ? "seit " : "")\(VollText.dauer(s.laufzeitS)) · \(VollText.zahl(s.anfragen)) Anfragen · \(VollText.zahl(s.tokenEin)) ein / \(VollText.zahl(s.tokenAus)) aus")
                .font(.caption).foregroundStyle(Nacht.gedaempft).monospacedDigit()
            if let e = ereignis { Text(e).font(.caption).foregroundStyle(Nacht.gedaempft).lineLimit(2) }
            if let f = s.fehler, !f.isEmpty { Text(f).font(.caption).foregroundStyle(Nacht.warn).lineLimit(3) }
            if !liste.isEmpty {
                DisclosureGroup("\(liste.count) Befund\(liste.count == 1 ? "" : "e")") {
                    VStack(alignment: .leading, spacing: 10) {
                        ForEach(Array(liste.enumerated()), id: \.offset) { _, b in
                            let verworfen = b.pruefung == "rejected"
                            HStack(alignment: .firstTextBaseline, spacing: 8) {
                                SchwereChip(art: b.schwere ?? "info", text: SchwereChip.name(b.schwere ?? "info")).frame(width: 78, alignment: .leading)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(b.titel ?? "–").font(.footnote).strikethrough(verworfen)
                                    Text([b.cwe, b.datei.map { $0 + (b.zeile.map { ":\($0)" } ?? "") }].compactMap { $0 }.joined(separator: " · "))
                                        .font(.caption2).foregroundStyle(Nacht.gedaempft)
                                    if let p = b.pruefung { Text(Self.pruefung(p)).font(.caption2).foregroundStyle(Nacht.gedaempft) }
                                }
                            }.opacity(verworfen ? 0.55 : 1)
                        }
                    }.padding(.top, 6)
                }.font(.footnote).tint(Nacht.akzent).foregroundStyle(Nacht.gedaempft)
            }
        }
    }

    static func pruefung(_ p: String) -> String {
        switch p { case "confirmed": return "bestätigt"; case "uncertain": return "unsicher"; case "pending": return "offen"; case "rejected": return "verworfen"; default: return p }
    }
}

/// Schwere als Wort und Umriss (nie nur Farbe)
struct SchwereChip: View {
    var art: String
    var text: String
    static func name(_ a: String) -> String {
        switch a { case "critical": return "kritisch"; case "high": return "hoch"; case "medium": return "mittel"; case "low": return "niedrig"; case "info": return "Hinweis"; default: return a }
    }
    private var farbe: Color {
        switch art { case "critical", "high": return Nacht.schlecht; case "medium": return Nacht.warn; case "low": return Nacht.text; default: return Nacht.gedaempft }
    }
    var body: some View {
        Text(text).font(.caption.weight(art == "critical" || art == "high" ? .bold : .semibold)).monospacedDigit().lineLimit(1)
            .padding(.horizontal, 9).padding(.vertical, 2)
            .foregroundStyle(art == "critical" ? Nacht.grund : farbe)
            .background(art == "critical" ? Nacht.schlecht : Color.clear, in: Capsule())
            .overlay(Capsule().stroke(art == "critical" ? Nacht.schlecht : (art == "keine" ? Nacht.kartenRand : farbe.opacity(0.7)), lineWidth: 1))
    }
}

// MARK: Aufträge

struct AuftraegeAnsicht: View {
    @ObservedObject var m: VollModell
    var konfig: Konfiguration
    var schluessel: String
    @State private var filter = "alle"
    @State private var offen: VollAuftrag?

    private var kategorien: [String] { ["alle"] + Array(Set(m.auftraege.compactMap { $0.kategorie })).sorted() }
    private var gefiltert: [VollAuftrag] { filter == "alle" ? m.auftraege : m.auftraege.filter { $0.kategorie == filter } }

    var body: some View {
        NavigationStack {
            List {
                Section {
                    Picker("Zustand", selection: $filter) { ForEach(kategorien, id: \.self) { Text($0 == "alle" ? "Alle" : (VollText.kategorie($0) ?? $0)).tag($0) } }.pickerStyle(.menu).tint(Nacht.akzent)
                }.listRowBackground(Nacht.karte)
                Section("\(gefiltert.count) Aufträge") {
                    ForEach(gefiltert) { a in
                        Button { offen = a } label: { AuftragZeile(a: a, laeuft: a.kategorie == "laeuft") }.buttonStyle(.plain)
                    }
                }.listRowBackground(Nacht.karte)
            }
            .scrollContentBackground(.hidden)
            .background(Nacht.hintergrund.ignoresSafeArea())
            .navigationTitle("Aufträge")
            .refreshable { await m.aktualisieren(konfig, schluessel) }
            .task { if m.auftraege.isEmpty { await m.aktualisieren(konfig, schluessel) } }
            .sheet(item: $offen) { a in AuftragDetailAnsicht(m: m, auftrag: a, konfig: konfig, schluessel: schluessel) }
        }
    }
}

struct AuftragDetailAnsicht: View {
    @ObservedObject var m: VollModell
    var auftrag: VollAuftrag
    var konfig: Konfiguration
    var schluessel: String
    @State private var d: VollDetail?
    @State private var geladen = false
    @Environment(\.dismiss) private var schliessen

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    Karte {
                        Text(auftrag.ziel ?? auftrag.id).font(.headline)
                        Text([auftrag.projekt, VollText.kategorie(auftrag.kategorie), auftrag.rc.map { "Ergebnis \($0)" }, auftrag.dauerS.map { VollText.dauer($0) }].compactMap { $0 }.joined(separator: " · ")).font(.footnote).foregroundStyle(Nacht.gedaempft)
                        if let f = auftrag.fortschritt?.schritt { Text(f).font(.footnote) }
                    }
                    if let t = d?.text, !t.isEmpty { Block("Auftrag", t) }
                    if let a = d?.antwort, !a.isEmpty { Block("Antwort", a) }
                    if geladen && d == nil { Meldungszeile(text: "Details nicht verfügbar") }
                    if !geladen { ProgressView().frame(maxWidth: .infinity) }
                }.padding(16)
            }
            .background(Nacht.hintergrund.ignoresSafeArea())
            .navigationTitle("Auftrag").navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Fertig") { schliessen() } } }
            .task { d = await m.detail(auftrag.id, konfig, schluessel); geladen = true }
        }
        .presentationDetents([.medium, .large])
    }
}

// MARK: Bausteine

/// „Läuft jetzt“: Projekt, Auftrag, Zeit gegen die Frist und der Fortschritt, den der Arbeiter selbst meldet
struct LaufKarte: View {
    let auftrag: VollAuftrag?, fortschritt: VollAuftrag.Fortschritt?
    let weitere: Int, pausiert: Bool, arbeiter: String

    var body: some View {
        Karte {
            HStack {
                Kopf("Läuft jetzt")
                Spacer()
                if pausiert { Text("Warteschlange pausiert").font(.caption2).foregroundStyle(Nacht.warn) }
            }
            if let a = auftrag {
                if let p = Self.projekt(a) { Label(p, systemImage: "folder").font(.footnote).foregroundStyle(Nacht.akzent) }
                Text(a.ziel ?? a.id).font(.headline).lineLimit(3)
                zeit(a)
                Divider().overlay(Nacht.kartenRand)
                eigener
                if weitere > 0 { Text("und \(weitere) weitere laufen").font(.caption2).foregroundStyle(Nacht.gedaempft) }
            } else {
                Text("Läuft gerade nichts.").font(.footnote).foregroundStyle(Nacht.gedaempft)
            }
        }
    }

    /// Projektname des Auftrags, sonst der letzte Teil von „von“
    static func projekt(_ a: VollAuftrag) -> String? {
        let p = (a.projekt?.isEmpty == false ? a.projekt : a.von?.split(separator: "/").last.map(String.init)) ?? ""
        return p.isEmpty ? nil : p
    }

    static func uhr(_ s: Double) -> String {
        let n = max(0, Int(s.rounded()))
        return String(format: "%d:%02d", n / 60, n % 60)
    }

    @ViewBuilder private func zeit(_ a: VollAuftrag) -> some View {
        if let s = a.laeuftS, let f = a.fristS, f > 0 {
            let anteil = min(max(s / f, 0), 1), spaet = anteil >= 0.85
            ProgressView(value: anteil).tint(spaet ? Nacht.warn : Nacht.akzent)
            HStack {
                Text(["seit \(Self.uhr(s)) von \(Self.uhr(f)) min", a.modus].compactMap { $0 }.joined(separator: " · "))
                Spacer()
                Text("\(Int(anteil * 100)) % der Frist").foregroundStyle(spaet ? Nacht.warn : Nacht.gedaempft)
            }.font(.caption).monospacedDigit().foregroundStyle(Nacht.gedaempft)
        } else if let s = a.laeuftS {
            Text("seit \(Self.uhr(s)) min").font(.caption).monospacedDigit().foregroundStyle(Nacht.gedaempft)
        }
    }

    @ViewBuilder private var eigener: some View {
        if let f = fortschritt, f.pct != nil || f.schritt?.isEmpty == false {
            HStack {
                Text("Fortschritt laut \(arbeiter)").font(.footnote).foregroundStyle(Nacht.gedaempft)
                Spacer()
                if let p = f.pct { Text("\(Int(p)) %").font(.system(size: 22, weight: .semibold, design: .rounded)).monospacedDigit().foregroundStyle(Nacht.akzent) }
            }
            if let p = f.pct { ProgressView(value: min(max(p, 0), 100), total: 100).tint(Nacht.akzent) }
            Text(f.schritt?.isEmpty == false ? f.schritt ?? "" : "kein Schritt genannt").font(.footnote)
            if let s = seitText(f.schrittSeit) { Text(s).font(.caption2).foregroundStyle(Nacht.gedaempft) }
            Text(Self.rest(f)).font(.caption).foregroundStyle(Nacht.gedaempft)
        } else {
            Text("\(arbeiter) meldet noch keinen eigenen Fortschritt.").font(.footnote).foregroundStyle(Nacht.gedaempft)
        }
    }

    static func rest(_ f: VollAuftrag.Fortschritt) -> String {
        var teile = [f.restS.map { "noch ca. \($0 >= 3600 ? String(format: "%.1f h", $0 / 3600) : "\(max(1, Int(($0 / 60).rounded()))) min")" } ?? "Restdauer unbekannt"]
        if let s = f.stand, let d = ISO8601DateFormatter().date(from: s) {
            let alt = max(0, Int(Date().timeIntervalSince(d) / 60))
            teile.append("letzte Meldung vor \(alt < 1 ? "weniger als 1" : String(alt)) min")
            if alt >= 10 { teile.append("Meldung veraltet") }
        }
        return teile.joined(separator: " · ")
    }
}

struct Kopf: View {
    let t: String
    init(_ t: String) { self.t = t }
    var body: some View { Text(t).font(.system(size: 13, weight: .semibold)).tracking(1.5).textCase(.uppercase).foregroundStyle(Nacht.gedaempft) }
}

struct Zahl: View {
    let wert: Int?, text: String, farbe: Color
    init(_ w: Int?, _ t: String, _ f: Color) { wert = w; text = t; farbe = f }
    var body: some View {
        VStack(spacing: 2) {
            Text(wert.map { "\($0)" } ?? "–").font(.system(size: 28, weight: .semibold, design: .rounded)).monospacedDigit().foregroundStyle(farbe)
            Text(text).font(.caption2).foregroundStyle(Nacht.gedaempft).lineLimit(1).minimumScaleFactor(0.7)
        }.frame(maxWidth: .infinity)
    }
}

struct Balken: View {
    let titel: String, wert: Double, text: String, farbe: Color
    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack { Text(titel).font(.footnote).foregroundStyle(Nacht.gedaempft); Spacer(); Text(text).font(.footnote).monospacedDigit() }
            GeometryReader { g in
                ZStack(alignment: .leading) {
                    Capsule().fill(Nacht.kartenRand)
                    Capsule().fill(farbe).frame(width: max(4, g.size.width * min(max(wert, 0), 1)))
                }
            }.frame(height: 8)
        }
    }
}

struct Legende: View {
    let t: String, f: Color
    init(_ t: String, _ f: Color) { self.t = t; self.f = f }
    var body: some View { HStack(spacing: 5) { Circle().fill(f).frame(width: 8, height: 8); Text(t).font(.caption2).foregroundStyle(Nacht.gedaempft) } }
}

struct Meldungszeile: View {
    let text: String
    var body: some View {
        Label(text, systemImage: "exclamationmark.triangle").font(.footnote).foregroundStyle(Nacht.warn)
            .frame(maxWidth: .infinity, alignment: .leading).padding(10)
            .background(Nacht.warn.opacity(0.12), in: RoundedRectangle(cornerRadius: 10, style: .continuous))
    }
}

struct Block: View {
    let titel: String, text: String
    init(_ t: String, _ x: String) { titel = t; text = x }
    var body: some View {
        Karte {
            Kopf(titel)
            Text(text.count > 6000 ? String(text.prefix(6000)) + "\n…" : text).font(.system(size: 12, design: .monospaced)).textSelection(.enabled)
        }
    }
}

struct AuftragZeile: View {
    let a: VollAuftrag, laeuft: Bool
    private var farbe: Color {
        if laeuft { return Nacht.akzent }
        switch a.kategorie ?? a.status ?? "" {
        case "laeuft": return Nacht.akzent
        case "fertig": return Nacht.ok
        case "fehler": return Nacht.schlecht
        case "zurueckgestellt": return Nacht.warn
        default: return Nacht.gedaempft
        }
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Circle().fill(farbe).frame(width: 8, height: 8)
                Text(a.ziel ?? a.id).font(.subheadline).lineLimit(2)
                Spacer(minLength: 4)
                if laeuft, let p = a.fortschritt?.pct { Text("\(Int(p)) %").font(.footnote).monospacedDigit().foregroundStyle(Nacht.akzent) }
                else if let d = a.dauerS { Text(VollText.dauer(d)).font(.footnote).monospacedDigit().foregroundStyle(Nacht.gedaempft) }
            }
            HStack(spacing: 6) {
                Text([a.projekt, VollText.kategorie(a.kategorie)].compactMap { $0 }.joined(separator: " · ")).font(.caption2).foregroundStyle(Nacht.gedaempft)
                if let r = a.rc, r != 0 { Text("Ergebnis \(r)").font(.caption2).foregroundStyle(Nacht.schlecht) }
            }
            if laeuft, let p = a.fortschritt?.pct { ProgressView(value: min(max(p, 0), 100), total: 100).tint(Nacht.akzent) }
            if laeuft, let s = a.fortschritt?.schritt, !s.isEmpty { Text(s).font(.caption).foregroundStyle(Nacht.gedaempft).lineLimit(1) }
        }.padding(.vertical, 2)
    }
}
