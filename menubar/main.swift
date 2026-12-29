import AppKit
import CoreImage

// Menüleisten-Anzeige: liest nur http://127.0.0.1:<Port>/status (lokal, nur lesend).
// Port: Umgebungsvariable NACHTWACHE_PORT (früher CLAWBOT_PORT), sonst 8787.
let port = ProcessInfo.processInfo.environment["NACHTWACHE_PORT"] ?? ProcessInfo.processInfo.environment["CLAWBOT_PORT"] ?? "8787"
final class App: NSObject, NSApplicationDelegate {
    let item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
    let menu = NSMenu()
    var timer: Timer?
    var panel: NSPanel?
    var panelTimer: Timer?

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
        let koppeln = NSMenuItem(title: "iPhone koppeln …", action: #selector(iphoneKoppeln), keyEquivalent: "k"); koppeln.target = self
        menu.addItem(koppeln)
        let quit = NSMenuItem(title: "Beenden", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        menu.addItem(quit)
    }

    @objc func openPage() { NSWorkspace.shared.open(URL(string: "http://127.0.0.1:\(port)/")!) }

    // Kopplung: Der Dienst (nur lokal) liefert einen Einmalcode als Link; er wird als QR-Code gezeigt. Der Zugriffsschlüssel
    // erscheint nirgends: Er entsteht erst, wenn das iPhone den Code einlöst.
    @objc func iphoneKoppeln() {
        var req = URLRequest(url: URL(string: "http://127.0.0.1:\(port)/api/koppeln/start")!)
        req.httpMethod = "POST"; req.timeoutInterval = 6
        req.setValue("application/json", forHTTPHeaderField: "Content-Type"); req.httpBody = Data("{}".utf8)
        URLSession.shared.dataTask(with: req) { [weak self] data, resp, _ in
            var link: String?, gueltig = 120
            if let d = data, (resp as? HTTPURLResponse)?.statusCode == 200,
               let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any], let u = j["url"] as? String {
                link = u; gueltig = (j["gueltig_s"] as? Int) ?? 120
            }
            DispatchQueue.main.async { self?.zeigeKopplung(link: link, gueltig: gueltig) }
        }.resume()
    }

    func qr(_ text: String, seite: CGFloat) -> NSImage? {
        guard let f = CIFilter(name: "CIQRCodeGenerator") else { return nil }
        f.setValue(Data(text.utf8), forKey: "inputMessage"); f.setValue("M", forKey: "inputCorrectionLevel")
        guard let out = f.outputImage else { return nil }
        let k = floor(seite / out.extent.width)
        let gross = out.transformed(by: CGAffineTransform(scaleX: k, y: k))
        let rep = NSCIImageRep(ciImage: gross)
        let img = NSImage(size: rep.size); img.addRepresentation(rep); return img
    }

    func zeigeKopplung(link: String?, gueltig: Int) {
        panelTimer?.invalidate(); panel?.close()
        let p = NSPanel(contentRect: NSRect(x: 0, y: 0, width: 360, height: 440), styleMask: [.titled, .closable], backing: .buffered, defer: false)
        p.title = "iPhone koppeln"; p.level = .floating; p.isReleasedWhenClosed = false
        let text = NSTextField(wrappingLabelWithString: "")
        text.alignment = .center; text.font = .systemFont(ofSize: 13)
        text.frame = NSRect(x: 20, y: 20, width: 320, height: 86)
        // Der QR-Code braucht einen hellen Rand (Ruhezone), auch im dunklen Erscheinungsbild; daher eine weiße Fläche dahinter.
        let flaeche = NSView(frame: NSRect(x: 40, y: 120, width: 280, height: 280))
        flaeche.wantsLayer = true; flaeche.layer?.backgroundColor = NSColor.white.cgColor; flaeche.layer?.cornerRadius = 12
        let bild = NSImageView(frame: NSRect(x: 24, y: 24, width: 232, height: 232))
        guard let link, let img = qr(link, seite: 232) else {
            text.stringValue = "Die Kopplung ist gerade nicht möglich. Läuft der Anzeige-Dienst, und ist der Mac im Heimnetz?"
            text.frame = NSRect(x: 20, y: 150, width: 320, height: 120)
            p.contentView?.addSubview(text); p.center(); p.makeKeyAndOrderFront(nil); NSApp.activate(ignoringOtherApps: true); panel = p; return
        }
        bild.image = img; bild.imageScaling = .scaleProportionallyUpOrDown
        flaeche.addSubview(bild); p.contentView?.addSubview(flaeche); p.contentView?.addSubview(text)
        var rest = gueltig
        func beschriften() {
            text.stringValue = "Kamera des iPhones auf den Code richten und „Nachtwache öffnen“ tippen. Der Code gilt noch \(rest) s und nur einmal; der Zugriffsschlüssel entsteht erst auf dem iPhone."
        }
        beschriften()
        panelTimer = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self, weak p] t in
            rest -= 1
            if rest <= 0 { t.invalidate(); p?.close(); self?.panel = nil } else { beschriften() }
        }
        p.center(); p.makeKeyAndOrderFront(nil); NSApp.activate(ignoringOtherApps: true); panel = p
    }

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
        // Manche Engines melden das Tempo erst am Ende: rechnet gerade etwas ohne Tempo, steht "arbeitet" da.
        let arbeitet = aus == 0 && ((ki["active_generations"] as? Int) ?? 0) > 0
        let letzte = t["letzte_aus"] as? [String: Any] ?? [:]
        let temp = (g["temp_c"] as? Double) ?? 0
        let emergency = (ki["emergency"] as? Bool) ?? false
        let pause = (w["pausiert"] as? Bool) ?? false
        // Optional: OpenHack-Sicherheitsscans (nur wenn der Sammler den Abschnitt liefert; sonst ändert sich nichts)
        var scanLauf: String? = nil, scanLetzter: String? = nil, scanWarnt = false
        if let oh = d["openhack"] as? [String: Any] {
            if let l = (oh["laufend"] as? [[String: Any]])?.first {
                scanLauf = "Sicherheitsscan läuft: " + String((l["projekt"] as? String ?? "").prefix(30)) + " · " + dauer(l["laufzeit_s"])
            }
            if let z = (oh["letzte"] as? [[String: Any]])?.first {
                let b = z["befunde"] as? [String: Any] ?? [:]
                let namen = [("critical", "kritisch"), ("high", "hoch"), ("medium", "mittel"), ("low", "niedrig"), ("info", "Hinweis")]
                let teile = namen.compactMap { k, n -> String? in let c = (b[k] as? Int) ?? 0; return c > 0 ? "\(c) \(n)" : nil }
                scanWarnt = ((b["critical"] as? Int) ?? 0) + ((b["high"] as? Int) ?? 0) > 0
                scanLetzter = (scanWarnt ? "⚠︎ " : "") + "Letzter Scan: " + String((z["projekt"] as? String ?? "").prefix(30)) + " · " + (teile.isEmpty ? "keine Befunde" : teile.joined(separator: ", "))
            }
        }
        let color: NSColor? = emergency || temp >= 83 ? .systemRed : (temp >= 72 || pause ? .systemOrange : nil)
        set((arbeitet ? "arbeitet" : String(format: "%.1f t/s", aus)) + String(format: " · %.0f°C", temp) + (emergency ? " !" : (pause ? " ⏸" : "")) + (scanLauf != nil ? " · Scan" : "") + (scanWarnt ? " ⚠︎" : ""), color)
        let laeuft = (w["laeuft"] as? [[String: Any]])?.first
        let wartend = (w["wartend"] as? Int) ?? 0
        let last = (s["last"] as? [Double]) ?? []
        let vv = ((d["verlauf"] as? [[String: Any]]) ?? []).compactMap { p -> (Double, Double)? in
            guard let tt = p["t"] as? Double, let a = p["aus_tok_s"] as? Double else { return nil }; return (tt, a) }
        let t1 = vv.last?.0 ?? 0
        let st = vv.filter { $0.0 >= t1 - 3600 }
        let mittel = st.isEmpty ? 0 : st.reduce(0.0) { $0 + $1.1 } / Double(st.count)
        var lines = [
            (arbeitet ? "Ausgabe: arbeitet" + ((letzte["tok_s"] as? Double).map { String(format: " (letzte %.1f tok/s um %@)", $0, (letzte["zeit"] as? String) ?? "–") } ?? "")
                      : String(format: "Ausgabe %.1f tok/s", aus))
                + String(format: " · Einlesen %.0f tok/s", ((t["letzte_ein"] as? [String: Any])?["tok_s"] as? Double) ?? 0),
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
        if let x = scanLauf { lines.append(x) }
        if let x = scanLetzter { lines.append(x) }
        if emergency { lines.insert("NOTFALL aktiv", at: 0) }
        rebuild(lines: lines)
    }

    func dauer(_ v: Any?) -> String {
        let sek = Int((v as? Double) ?? 0), h = sek / 3600, m = sek % 3600 / 60
        return h > 0 ? "\(h) h \(String(format: "%02d", m)) min" : (m > 0 ? "\(m) min" : "\(sek) s")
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
