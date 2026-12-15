import AppKit

// Menüleisten-Anzeige: liest nur http://127.0.0.1:<Port>/status (lokal, nur lesend).
// Port: Umgebungsvariable NACHTWACHE_PORT (früher CLAWBOT_PORT), sonst 8787.
let port = ProcessInfo.processInfo.environment["NACHTWACHE_PORT"] ?? ProcessInfo.processInfo.environment["CLAWBOT_PORT"] ?? "8787"
final class App: NSObject, NSApplicationDelegate {
    let item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
    let menu = NSMenu()
    var timer: Timer?

    func applicationDidFinishLaunching(_ n: Notification) {
        item.button?.title = "Nachtwache …"
        item.menu = menu
        rebuild(lines: ["lädt …"])
        timer = Timer.scheduledTimer(withTimeInterval: 5, repeats: true) { [weak self] _ in self?.poll() }
        poll()
    }

    func rebuild(lines: [String]) {
        menu.removeAllItems()
        for l in lines { let i = NSMenuItem(title: l, action: nil, keyEquivalent: ""); i.isEnabled = false; menu.addItem(i) }
        menu.addItem(.separator())
        let open = NSMenuItem(title: "Anzeige öffnen", action: #selector(openPage), keyEquivalent: "o"); open.target = self
        menu.addItem(open)
        let quit = NSMenuItem(title: "Beenden", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        menu.addItem(quit)
    }

    @objc func openPage() { NSWorkspace.shared.open(URL(string: "http://127.0.0.1:\(port)/")!) }

    func set(_ text: String, _ color: NSColor?) {
        let a = NSMutableAttributedString(string: text, attributes: [.font: NSFont.monospacedDigitSystemFont(ofSize: 12, weight: .medium)])
        if let c = color { a.addAttribute(.foregroundColor, value: c, range: NSRange(location: 0, length: a.length)) }
        item.button?.attributedTitle = a
    }

    func poll() {
        var req = URLRequest(url: URL(string: "http://127.0.0.1:\(port)/status")!); req.timeoutInterval = 4
        URLSession.shared.dataTask(with: req) { [weak self] data, _, _ in
            DispatchQueue.main.async { self?.show(data) }
        }.resume()
    }

    func show(_ data: Data?) {
        guard let data, let j = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let d = j["daten"] as? [String: Any] else {
            set("Nachtwache –", .systemRed); rebuild(lines: ["keine Daten (Anzeige-Dienst oder SSH)"]); return
        }
        let jetzt = j["jetzt"] as? Double ?? Date().timeIntervalSince1970
        let geholt = j["geholt"] as? Double ?? 0
        if jetzt - geholt > 30 { set("Nachtwache –", .systemRed); rebuild(lines: ["keine Daten – letzter Abruf vor \(Int(jetzt - geholt)) s", (j["fehler"] as? String) ?? ""]); return }
        let t = d["tokens"] as? [String: Any] ?? [:], g = d["gpu"] as? [String: Any] ?? [:]
        let s = d["system"] as? [String: Any] ?? [:], ki = d["ki"] as? [String: Any] ?? [:]
        let w = d["warteschlange"] as? [String: Any] ?? [:]
        let aus = (t["live_aus_tok_s"] as? Double) ?? 0
        let temp = (g["temp_c"] as? Double) ?? 0
        let emergency = (ki["emergency"] as? Bool) ?? false
        let pause = (w["pausiert"] as? Bool) ?? false
        let color: NSColor? = emergency || temp >= 83 ? .systemRed : (temp >= 72 || pause ? .systemOrange : nil)
        set(String(format: "%.1f t/s · %.0f°C", aus, temp) + (emergency ? " !" : (pause ? " ⏸" : "")), color)
        let laeuft = (w["laeuft"] as? [[String: Any]])?.first
        let wartend = (w["wartend"] as? Int) ?? 0
        let last = (s["last"] as? [Double]) ?? []
        let vv = ((d["verlauf"] as? [[String: Any]]) ?? []).compactMap { p -> (Double, Double)? in
            guard let tt = p["t"] as? Double, let a = p["aus_tok_s"] as? Double else { return nil }; return (tt, a) }
        let t1 = vv.last?.0 ?? 0
        let st = vv.filter { $0.0 >= t1 - 3600 }
        let mittel = st.isEmpty ? 0 : st.reduce(0.0) { $0 + $1.1 } / Double(st.count)
        var lines = [
            String(format: "Ausgabe %.1f tok/s · Einlesen %.0f tok/s", aus, ((t["letzte_ein"] as? [String: Any])?["tok_s"] as? Double) ?? 0),
            String(format: "Stundenmittel Ausgabe: %.1f tok/s", mittel),
            String(format: "Heute ein %@ / aus %@", fmt(t["heute_ein"]), fmt(t["heute_aus"])),
            ((j["gesamt"] as? [String: Any]).map { String(format: "Gesamt ein %@ / aus %@", fmt($0["ein"]), fmt($0["aus"])) } ?? "Gesamt –"),
            String(format: "GPU %.0f °C · %.0f %% · %.0f W", temp, (g["auslastung_pct"] as? Double) ?? 0, (g["leistung_w"] as? Double) ?? 0) + ((g["luefter_pct"] as? Double).map { String(format: " · Lüfter %.0f %%", $0) } ?? ""),
            String(format: "CPU-Last %.1f/%.0f · RAM frei %.1f GiB", last.first ?? 0, (s["kerne"] as? Double) ?? 0, (s["ram_frei_gib"] as? Double) ?? 0),
            "Warteschlange: wartend \(wartend)" + (pause ? " · PAUSIERT" : "") + { () -> String in
                if let a = j["auftraege_heute"] as? [String: Any] {
                    let z = (a["eingereiht"] as? Int) ?? 0
                    return " · heute fertig \((a["fertig"] as? Int) ?? 0), Fehler \((a["fehler"] as? Int) ?? 0)" + (z > 0 ? ", zurückgestellt \(z)" : "")
                }
                return " · heute fertig \((w["heute_fertig"] as? Int) ?? 0), Fehler \((w["heute_fehler"] as? Int) ?? 0)"
            }(),
        ]
        if let nl = d["nas_luefter"] as? [String: Any], let stufe = nl["stufe"] as? String {
            lines.append("NAS-Lüfter: \(stufe)" + ((nl["rpm"] as? Double).map { String(format: ", %.0f U/min", $0) } ?? ""))
        }
        if let e = j["ersparnis"] as? [String: Any], let h = e["heute"] as? [Double], let mo = e["monat"] as? [Double] {
            lines.append(String(format: "Ersparnis (Gegenwert %@): heute %.2f €, Monat %.2f € (Eingabe voll gerechnet: %.2f € / %.2f €)", (e["modell"] as? String) ?? "", h[0], mo[0], h[1], mo[1]))
        }
        if let l = laeuft { lines.append("Läuft: " + String((l["ziel"] as? String ?? "").prefix(60))) }
        if emergency { lines.insert("NOTFALL aktiv", at: 0) }
        rebuild(lines: lines)
    }

    func fmt(_ v: Any?) -> String {
        let n = (v as? Double) ?? Double((v as? Int) ?? 0)
        return String(format: "%.2f Mio.", n / 1_000_000).replacingOccurrences(of: ".", with: ",")
    }
}

let app = NSApplication.shared
let delegate = App()
app.delegate = delegate
app.setActivationPolicy(.accessory)
app.run()
