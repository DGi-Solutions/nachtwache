import Foundation
import CryptoKit
import Security

/// Verbindungsaufbau für App und Widget: nur https. Mit hinterlegtem Fingerabdruck (Heimnetz, eigenes Zertifikat des Servers) wird genau
/// dieses Zertifikat akzeptiert und sonst keines (Pinning); ohne Fingerabdruck gilt die normale Prüfung des Systems (z. B. Tunnel mit
/// öffentlichem Zertifikat).
enum Verbindung {
    /// 64 Hexzeichen, klein; Doppelpunkte und Leerzeichen (wie `openssl x509 -fingerprint` sie ausgibt) werden vorher entfernt.
    static func normalisiert(_ roh: String?) -> String? {
        guard let roh else { return nil }
        let t = roh.lowercased().filter { $0 != ":" && !$0.isWhitespace }
        return t.count == 64 && t.allSatisfy({ $0.isASCII && $0.isHexDigit }) ? t : nil
    }

    static func session(fingerabdruck: String?, zeitlimit: TimeInterval = 10) -> URLSession {
        let cfg = URLSessionConfiguration.ephemeral
        cfg.timeoutIntervalForRequest = zeitlimit; cfg.timeoutIntervalForResource = zeitlimit + 5; cfg.waitsForConnectivity = false
        cfg.tlsMinimumSupportedProtocolVersion = .TLSv12
        return URLSession(configuration: cfg, delegate: Pruefer(soll: normalisiert(fingerabdruck)), delegateQueue: nil)
    }

    /// True, wenn die Sitzung ein Zertifikat wegen abweichenden Fingerabdrucks abgelehnt hat.
    static func zertifikatAbgelehnt(_ s: URLSession) -> Bool { (s.delegate as? Pruefer)?.abgelehnt ?? false }

    final class Pruefer: NSObject, URLSessionDelegate {
        let soll: String?
        private(set) var abgelehnt = false
        init(soll: String?) { self.soll = soll }

        func urlSession(_ session: URLSession, didReceive challenge: URLAuthenticationChallenge,
                        completionHandler: @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
            guard challenge.protectionSpace.authenticationMethod == NSURLAuthenticationMethodServerTrust,
                  let trust = challenge.protectionSpace.serverTrust, let soll else { completionHandler(.performDefaultHandling, nil); return }
            guard let blatt = (SecTrustCopyCertificateChain(trust) as? [SecCertificate])?.first else { abgelehnt = true; completionHandler(.cancelAuthenticationChallenge, nil); return }
            let ist = SHA256.hash(data: SecCertificateCopyData(blatt) as Data).map { String(format: "%02x", $0) }.joined()
            if ist == soll { completionHandler(.useCredential, URLCredential(trust: trust)) }
            else { abgelehnt = true; completionHandler(.cancelAuthenticationChallenge, nil) }
        }
    }
}
