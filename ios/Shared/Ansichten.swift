import SwiftUI

/// Die Darstellungen für Sperrbildschirm und Home-Bildschirm. Reines SwiftUI ohne WidgetKit, damit sie sich auch als
/// Vorschaubild rechnen lassen (siehe Vorschau/). Das Widget setzt sie in die passenden Familien.

struct RundAnsicht: View {
    let a: Anzeige
    var body: some View {
        ZStack {
            Circle().stroke(.primary.opacity(0.22), lineWidth: 5)
            Circle().trim(from: 0, to: a.lage.warnt ? 1 : max(0.02, a.anteil))
                .stroke(.primary, style: StrokeStyle(lineWidth: 5, lineCap: .round, dash: a.lage.warnt ? [3, 5] : []))
                .rotationEffect(.degrees(-90))
            VStack(spacing: 0) {
                Image(systemName: a.lage.symbol).font(.system(size: 17, weight: .semibold))
                Text(a.lage.warnt && a.lage != .pausiert && a.lage != .steht ? "!" : "\(a.wartend)")
                    .font(.system(size: 17, weight: .bold, design: .rounded)).minimumScaleFactor(0.5).lineLimit(1)
            }
            .padding(8)
        }
        .padding(2)
    }
}

struct RechteckAnsicht: View {
    let a: Anzeige
    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            HStack(spacing: 4) {
                Image(systemName: a.lage.symbol)
                if a.lage == .nichtEingerichtet {
                    Text("Nachtwache").fontWeight(.bold)
                } else {
                    Text(a.name).fontWeight(.bold).lineLimit(1).layoutPriority(1)
                    Text(a.kurzwort).fontWeight(.regular).lineLimit(1)
                }
            }
            .font(.system(size: 14)).lineLimit(1)
            if a.lage == .nichtEingerichtet {
                Text("In der App einrichten").font(.system(size: 12)).lineLimit(1)
            } else {
                Text(a.zeile2).font(.system(size: 12)).lineLimit(1).minimumScaleFactor(0.8)
                if a.hatZahlen { StandZeile(a: a).font(.system(size: 11)) }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct ZeileAnsicht: View {
    let a: Anzeige
    var body: some View {
        Label(a.lage == .nichtEingerichtet ? "Nachtwache einrichten" : (a.hatZahlen ? "\(a.name) \(a.kurzwort) · \(a.wartend) warten" : "\(a.name) \(a.kurzwort)"), systemImage: a.lage.symbol)
            .lineLimit(1).minimumScaleFactor(0.7)
    }
}

/// „Stand vor 3 Min“; bei Warnlage mit Ausrufezeichen, damit veraltete Werte nicht als aktuell gelesen werden
struct StandZeile: View {
    let a: Anzeige
    var body: some View {
        if let t = a.alterText {
            HStack(spacing: 3) {
                if a.lage == .veraltet { Image(systemName: "exclamationmark.triangle.fill") }
                Text("Stand \(t)").lineLimit(1).minimumScaleFactor(0.7)
            }
        } else {
            Text("noch kein Abruf")
        }
    }
}

/// Home-Bildschirm klein und mittel: farbig, mit größerem Zustand
struct KachelAnsicht: View {
    let a: Anzeige
    let breit: Bool
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 8) {
                Logo().frame(width: 34, height: 34)
                VStack(alignment: .leading, spacing: 1) {
                    Text(a.name).font(.system(size: 11, weight: .semibold, design: .serif)).tracking(1.6).textCase(.uppercase).foregroundStyle(Nacht.gedaempft).lineLimit(1).minimumScaleFactor(0.7)
                    HStack(spacing: 4) {
                        Image(systemName: a.lage.symbol).font(.system(size: 13, weight: .semibold)).foregroundStyle(a.lage.farbe)
                        Text(breit || a.wort.count <= 11 ? a.wort : a.kurzwort).font(.system(size: 17, weight: .bold, design: .rounded)).foregroundStyle(Nacht.text).lineLimit(1).minimumScaleFactor(breit ? 1 : 0.7)
                    }
                }
            }
            if a.lage == .nichtEingerichtet {
                Text("App öffnen und den Server eintragen.").font(.system(size: 13)).foregroundStyle(Nacht.gedaempft)
            } else if !a.hatZahlen {
                Text(a.zusatz == nil ? "Noch keine Daten." : "Bitte in der App prüfen.").font(.system(size: 13)).foregroundStyle(Nacht.gedaempft)
            } else {
                HStack(alignment: .firstTextBaseline, spacing: 10) {
                    zahl(a.wartend, "warten", farbe: Nacht.akzent); zahl(a.fertig, "fertig", farbe: Nacht.ok)
                    if breit || a.fehler > 0 { zahl(a.fehler, "Fehler", warn: a.fehler > 0) }
                }
                if breit {
                    Text(details).font(.system(size: 12)).foregroundStyle(Nacht.gedaempft).lineLimit(1).minimumScaleFactor(0.8)
                }
                Spacer(minLength: 0)
                StandZeile(a: a).font(.system(size: 11)).foregroundStyle(a.lage == .veraltet ? Nacht.warn : Nacht.gedaempft)
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
    }

    private var details: String {
        var t: [String] = []
        if let l = a.laufzeit { t.append(l) }
        if let tok = a.tokS, tok > 0 { t.append(String(format: "%.0f Tok/s", tok)) }
        if let g = a.gpuPct { t.append("GPU \(g) %") }
        if let c = a.gpuC { t.append("\(c) °C") }
        return t.isEmpty ? a.zahlen : t.joined(separator: " · ")
    }

    private func zahl(_ n: Int, _ text: String, warn: Bool = false, farbe: Color = Nacht.text) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            Text("\(n)").font(.system(size: 24, weight: .bold, design: .rounded)).monospacedDigit().foregroundStyle(warn ? Nacht.schlecht : farbe)
            Text(text).font(.system(size: 11)).foregroundStyle(Nacht.gedaempft).lineLimit(1).minimumScaleFactor(0.7).fixedSize(horizontal: false, vertical: true)
        }
    }
}

/// Zeit gegen die Frist: läuft im Widget von selbst mit
private struct Fristbalken: View {
    let a: Anzeige
    var body: some View {
        if let von = a.laufSeit, let f = a.lauf?.fristS, f > 0 {
            ProgressView(timerInterval: von...von.addingTimeInterval(Double(f)), countsDown: false, label: { EmptyView() }, currentValueLabel: { EmptyView() })
                .progressViewStyle(.linear)
        }
    }
}

/// Text, wenn es keinen Auftrag zu zeigen gibt
private func ohneAuftrag(_ a: Anzeige) -> String {
    if a.lage == .nichtEingerichtet { return "In der App koppeln" }
    if !a.hatZahlen || a.lage == .veraltet { return a.wort }
    if a.laeuft > 0 { return a.voll ? "Auftrag läuft, noch ohne Angaben" : "Auftrag läuft. Titel nur mit freigegebener Vollansicht." }
    return "Läuft gerade nichts."
}

/// Home-Bildschirm: eigene Kachel „Läuft jetzt“
struct AuftragKachel: View {
    let a: Anzeige
    let breit: Bool
    var body: some View {
        VStack(alignment: .leading, spacing: 5) {
            HStack(spacing: 5) {
                Image(systemName: a.lage.symbol).font(.system(size: 11, weight: .semibold)).foregroundStyle(a.lage.farbe)
                Text("Läuft jetzt").font(.system(size: 11, weight: .semibold, design: .serif)).tracking(1.4).textCase(.uppercase).foregroundStyle(Nacht.gedaempft)
                Spacer(minLength: 0)
                if breit, let p = a.lauf?.projekt, a.lage != .veraltet { Text(p).font(.system(size: 11)).foregroundStyle(Nacht.akzent).lineLimit(1).privacySensitive() }
            }
            if let l = a.lauf, a.lage != .veraltet {
                Text(l.ziel).font(.system(size: breit ? 15 : 13, weight: .semibold)).foregroundStyle(Nacht.text).lineLimit(breit ? 2 : 3).privacySensitive()
                Spacer(minLength: 0)
                Fristbalken(a: a).tint(Nacht.akzent)
                HStack(spacing: 4) {
                    if let von = a.laufSeit { Text("seit"); Text(von, style: .timer).monospacedDigit() }
                    Spacer(minLength: 0)
                    if let p = l.pct { Text("\(p) %").fontWeight(.bold).foregroundStyle(Nacht.akzent) }
                }.font(.system(size: 11)).foregroundStyle(Nacht.gedaempft)
                if breit {
                    Text([l.schritt ?? "Noch kein eigener Fortschritt gemeldet", seitText(l.schrittSeit, jetzt: a.jetzt)].compactMap { $0 }.joined(separator: " · ")).font(.system(size: 11)).foregroundStyle(Nacht.gedaempft).lineLimit(1).privacySensitive()
                }
            } else {
                Spacer(minLength: 0)
                Text(ohneAuftrag(a)).font(.system(size: 14, weight: .semibold)).foregroundStyle(Nacht.text).lineLimit(4).minimumScaleFactor(0.8)
                Spacer(minLength: 0)
                if a.hatZahlen { Text(a.zahlen).font(.system(size: 11)).foregroundStyle(Nacht.gedaempft).lineLimit(1) }
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
    }
}

/// Sperrbildschirm: eigene Kachel „Läuft jetzt“
struct AuftragRechteck: View {
    let a: Anzeige
    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            if let l = a.lauf, a.lage != .veraltet {
                Text(l.ziel).fontWeight(.bold).lineLimit(1).privacySensitive()
                HStack(spacing: 4) {
                    if let von = a.laufSeit { Text(von, style: .timer).monospacedDigit().frame(maxWidth: 52, alignment: .leading) }
                    if let p = l.pct { Text("· \(p) %") }
                    if let s = l.schritt { Text("· \(s)").lineLimit(1).privacySensitive() }
                }
                Fristbalken(a: a)
            } else {
                Text("Läuft jetzt").fontWeight(.bold)
                Text(ohneAuftrag(a)).lineLimit(2)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}
