//! Liest nur http://127.0.0.1:<Port>/status (lokal) und baut daraus den Text für die Menüleiste.
use serde_json::Value;
use std::io::{Read, Write};
use std::net::{SocketAddr, TcpStream};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Farbe {
    Normal,
    Warnung,
    Fehler,
}

pub struct Anzeige {
    pub titel: String,
    pub farbe: Farbe,
    pub zeilen: Vec<String>,
    pub erreichbar: bool,
}

pub fn abrufen(port: u16) -> Option<String> {
    let adresse = SocketAddr::from(([127, 0, 0, 1], port));
    let mut s = TcpStream::connect_timeout(&adresse, Duration::from_secs(2)).ok()?;
    s.set_read_timeout(Some(Duration::from_secs(4))).ok()?;
    s.set_write_timeout(Some(Duration::from_secs(4))).ok()?;
    // HTTP/1.0: der Dienst schickt die Antwort am Stück und schließt die Verbindung
    write!(s, "GET /status HTTP/1.0\r\nHost: 127.0.0.1:{port}\r\n\r\n").ok()?;
    let mut roh = Vec::new();
    s.take(8 * 1024 * 1024).read_to_end(&mut roh).ok()?;
    koerper(&roh)
}

fn koerper(roh: &[u8]) -> Option<String> {
    let text = String::from_utf8_lossy(roh);
    let (kopf, rest) = text.split_once("\r\n\r\n")?;
    kopf.lines().next()?.contains(" 200").then(|| rest.to_string())
}

fn zahl(v: &Value) -> f64 {
    v.as_f64().unwrap_or(0.0)
}

fn de(v: f64, stellen: usize) -> String {
    format!("{v:.stellen$}").replace('.', ",")
}

fn mio(v: &Value) -> String {
    format!("{} Mio.", de(zahl(v) / 1e6, 2))
}

fn kurz(v: &Value, n: usize) -> String {
    v.as_str().unwrap_or("").chars().take(n).collect()
}

fn dauer(v: &Value) -> String {
    let s = zahl(v) as u64;
    let (h, m) = (s / 3600, s % 3600 / 60);
    if h > 0 {
        format!("{h} h {m:02} min")
    } else if m > 0 {
        format!("{m} min")
    } else {
        format!("{s} s")
    }
}

fn leer(zeile: &str) -> Anzeige {
    Anzeige { titel: "Nachtwache –".into(), farbe: Farbe::Fehler, zeilen: vec![zeile.into()], erreichbar: false }
}

pub fn auswerten(antwort: Option<&str>) -> Anzeige {
    let Some(j) = antwort.and_then(|a| serde_json::from_str::<Value>(a).ok()) else {
        return leer("keine Daten (Anzeige-Dienst läuft nicht)");
    };
    let d = &j["daten"];
    if !d.is_object() {
        return Anzeige { erreichbar: true, ..leer("keine Daten von der Quelle") };
    }
    let jetzt = j["jetzt"].as_f64().unwrap_or_else(|| SystemTime::now().duration_since(UNIX_EPOCH).map(|x| x.as_secs_f64()).unwrap_or(0.0));
    let alter = jetzt - zahl(&j["geholt"]);
    if alter > 30.0 {
        let mut a = leer(&format!("keine Daten – letzter Abruf vor {} s", alter as u64));
        a.erreichbar = true;
        a.zeilen.push(kurz(&j["fehler"], 80));
        return a;
    }
    let (t, g, s, ki, w) = (&d["tokens"], &d["gpu"], &d["system"], &d["ki"], &d["warteschlange"]);
    let aus = zahl(&t["live_aus_tok_s"]);
    // Manche Engines melden das Tempo erst am Ende: rechnet gerade etwas ohne Tempo, steht "arbeitet" da
    let arbeitet = aus == 0.0 && zahl(&ki["active_generations"]) > 0.0;
    let temp = zahl(&g["temp_c"]);
    let notfall = ki["emergency"].as_bool().unwrap_or(false);
    let pause = w["pausiert"].as_bool().unwrap_or(false);

    let (mut scan_lauf, mut scan_letzter, mut scan_warnt) = (None, None, false);
    if let Some(l) = d["openhack"]["laufend"].get(0) {
        scan_lauf = Some(format!("Sicherheitsscan läuft: {} · {}", kurz(&l["projekt"], 30), dauer(&l["laufzeit_s"])));
    }
    if let Some(z) = d["openhack"]["letzte"].get(0) {
        let b = &z["befunde"];
        let teile: Vec<String> = [("critical", "kritisch"), ("high", "hoch"), ("medium", "mittel"), ("low", "niedrig"), ("info", "Hinweis")]
            .iter()
            .filter_map(|(k, n)| (zahl(&b[*k]) > 0.0).then(|| format!("{} {n}", zahl(&b[*k]) as u64)))
            .collect();
        scan_warnt = zahl(&b["critical"]) + zahl(&b["high"]) > 0.0;
        let befunde = if teile.is_empty() { "keine Befunde".to_string() } else { teile.join(", ") };
        scan_letzter = Some(format!("{}Letzter Scan: {} · {befunde}", if scan_warnt { "⚠︎ " } else { "" }, kurz(&z["projekt"], 30)));
    }

    let mut titel = if arbeitet { "arbeitet".to_string() } else { format!("{} t/s", de(aus, 1)) };
    titel += &format!(" · {}°C", de(temp, 0));
    titel += if notfall { " !" } else if pause { " ⏸" } else { "" };
    if scan_lauf.is_some() {
        titel += " · Scan";
    }
    if scan_warnt {
        titel += " ⚠︎";
    }
    let farbe = if notfall || temp >= 83.0 { Farbe::Fehler } else if temp >= 72.0 || pause { Farbe::Warnung } else { Farbe::Normal };

    let mut z = Vec::new();
    if notfall {
        z.push("NOTFALL aktiv".to_string());
    }
    let letzte = &t["letzte_aus"];
    let ausgabe = match (arbeitet, letzte["tok_s"].as_f64()) {
        (true, Some(v)) => format!("Ausgabe: arbeitet (letzte {} tok/s um {})", de(v, 1), letzte["zeit"].as_str().unwrap_or("–")),
        (true, None) => "Ausgabe: arbeitet".into(),
        _ => format!("Ausgabe {} tok/s", de(aus, 1)),
    };
    z.push(format!("{ausgabe} · Einlesen {} tok/s", de(zahl(&t["letzte_ein"]["tok_s"]), 0)));
    if let Some(namen) = ki["modell"].as_array() {
        let namen: Vec<&str> = namen.iter().filter_map(|m| m["name"].as_str()).collect();
        if !namen.is_empty() {
            z.push(format!("Modell: {}", namen.join(", ")));
        }
    }
    z.push(format!("Heute ein {} / aus {}", mio(&t["heute_ein"]), mio(&t["heute_aus"])));
    if j["gesamt"].is_object() {
        z.push(format!("Gesamt ein {} / aus {}", mio(&j["gesamt"]["ein"]), mio(&j["gesamt"]["aus"])));
    }
    let mut gpu = format!("GPU {} °C · {} % · {} W", de(temp, 0), de(zahl(&g["auslastung_pct"]), 0), de(zahl(&g["leistung_w"]), 0));
    if let Some(l) = g["luefter_pct"].as_f64() {
        gpu += &format!(" · Lüfter {} %", de(l, 0));
    }
    z.push(gpu);
    let mut cpu = match s["cpu_pct"].as_f64() {
        Some(p) => format!("CPU {} %", de(p, 0)),
        None => format!("CPU-Last {}/{}", de(zahl(&s["last"][0]), 1), de(zahl(&s["kerne"]), 0)),
    };
    cpu += &format!(" · RAM frei {} GiB", de(zahl(&s["ram_frei_gib"]), 1));
    z.push(cpu);
    if let Some(n) = s["nas_w"].as_f64() {
        z.push(format!("Leistungsaufnahme gesamt {} W", de(n, 0)));
    }
    let mut ws = format!("Warteschlange: wartend {}{}", zahl(&w["wartend"]) as u64, if pause { " · PAUSIERT" } else { "" });
    let a = &j["auftraege_heute"];
    if a.is_object() {
        ws += &format!(" · heute fertig {}, Fehler {}", zahl(&a["fertig"]) as u64, zahl(&a["fehler"]) as u64);
        if zahl(&a["eingereiht"]) > 0.0 {
            ws += &format!(", zurückgestellt {}", zahl(&a["eingereiht"]) as u64);
        }
    } else {
        ws += &format!(" · heute fertig {}, Fehler {}", zahl(&w["heute_fertig"]) as u64, zahl(&w["heute_fehler"]) as u64);
    }
    z.push(ws);
    if let Some(stufe) = d["nas_luefter"]["stufe"].as_str() {
        let rpm = d["nas_luefter"]["rpm"].as_f64().map(|r| format!(", {} U/min", de(r, 0))).unwrap_or_default();
        z.push(format!("Systemlüfter: {stufe}{rpm}"));
    }
    let e = &j["ersparnis"];
    if let (Some(h), Some(m)) = (e["heute"].as_array(), e["monat"].as_array()) {
        if h.len() > 1 && m.len() > 1 {
            z.push(format!("Ersparnis (Gegenwert {}): heute {} €, Monat {} €", e["modell"].as_str().unwrap_or(""), de(zahl(&h[0]), 2), de(zahl(&m[0]), 2)));
        }
    }
    if let Some(l) = w["laeuft"].get(0) {
        z.push(format!("Läuft: {}", kurz(&l["ziel"], 60)));
    }
    z.extend(scan_lauf);
    z.extend(scan_letzter);
    Anzeige { titel, farbe, zeilen: z, erreichbar: true }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ohne_dienst() {
        let a = auswerten(None);
        assert_eq!((a.titel.as_str(), a.farbe, a.erreichbar), ("Nachtwache –", Farbe::Fehler, false));
    }

    #[test]
    fn normale_antwort() {
        let a = auswerten(Some(r#"{"jetzt":100,"geholt":99,"daten":{"tokens":{"live_aus_tok_s":12.34},"gpu":{"temp_c":73},"system":{"cpu_pct":11},"ki":{"modell":[{"name":"beispiel"}]},"warteschlange":{}}}"#));
        assert_eq!((a.titel.as_str(), a.farbe), ("12,3 t/s · 73°C", Farbe::Warnung));
        assert!(a.zeilen.iter().any(|z| z == "Modell: beispiel"));
    }

    #[test]
    fn alte_daten_und_fehlerseite() {
        assert_eq!(auswerten(Some(r#"{"jetzt":100,"geholt":1,"daten":{}}"#)).farbe, Farbe::Fehler);
        assert_eq!(koerper(b"HTTP/1.0 403 Forbidden\r\n\r\n{}"), None);
        assert_eq!(koerper(b"HTTP/1.0 200 OK\r\nA: b\r\n\r\n{}").as_deref(), Some("{}"));
    }
}
