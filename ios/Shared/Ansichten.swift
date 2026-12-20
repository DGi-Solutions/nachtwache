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
            HStack(spacing: 6) {
                Image(systemName: a.lage.symbol).font(.system(size: 22, weight: .semibold)).foregroundStyle(a.lage.farbe)
                VStack(alignment: .leading, spacing: 0) {
                    Text(a.name).font(.system(size: 13, weight: .semibold)).foregroundStyle(.secondary).lineLimit(1)
                    Text(a.wort).font(.system(size: 17, weight: .bold, design: .rounded)).lineLimit(1).minimumScaleFactor(0.6)
                }
            }
            if a.lage == .nichtEingerichtet {
                Text("App öffnen und den Server eintragen.").font(.system(size: 13)).foregroundStyle(.secondary)
            } else if !a.hatZahlen {
                Text(a.zusatz == nil ? "Noch keine Daten." : "Bitte in der App prüfen.").font(.system(size: 13)).foregroundStyle(.secondary)
            } else {
                HStack(alignment: .firstTextBaseline, spacing: 10) {
                    zahl(a.wartend, "warten"); zahl(a.fertig, "fertig")
                    if breit || a.fehler > 0 { zahl(a.fehler, "Fehler", warn: a.fehler > 0) }
                }
                if breit {
                    Text(details).font(.system(size: 12)).foregroundStyle(.secondary).lineLimit(1).minimumScaleFactor(0.8)
                }
                Spacer(minLength: 0)
                StandZeile(a: a).font(.system(size: 11)).foregroundStyle(a.lage == .veraltet ? Color.orange : Color.secondary)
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

    private func zahl(_ n: Int, _ text: String, warn: Bool = false) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            Text("\(n)").font(.system(size: 24, weight: .bold, design: .rounded)).monospacedDigit().foregroundStyle(warn ? Color.red : Color.primary)
            Text(text).font(.system(size: 11)).foregroundStyle(.secondary).lineLimit(1).minimumScaleFactor(0.7).fixedSize(horizontal: false, vertical: true)
        }
    }
}
