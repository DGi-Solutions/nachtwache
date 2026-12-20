"""Minimaler QR-Code-Erzeuger (Byte-Modus, Fehlerkorrektur M, Version 1 bis 10), nur Standardbibliothek.

Für die Kopplung: Die Seite zeichnet den Link als QR-Code, ohne Bibliothek und ohne Fremdcode im Browser.
Aufbau nach ISO/IEC 18004: Datenwörter, Reed-Solomon je Block, Verschachtelung, Funktionsmuster, Maske mit der niedrigsten
Strafpunktzahl. `erzeuge(text)` liefert die Module als Liste von Zeilen (True = dunkel), ohne Ruhezone.
"""

_ECC_JE_BLOCK_M = (None, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26)
_BLOECKE_M = (None, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5)
MAX_VERSION = 10


def _roh_module(v):
    r = (16 * v + 128) * v + 64
    if v >= 2:
        a = v // 7 + 2
        r -= (25 * a - 10) * a - 55
        if v >= 7:
            r -= 36
    return r


def _daten_codewoerter(v):
    return _roh_module(v) // 8 - _ECC_JE_BLOCK_M[v] * _BLOECKE_M[v]


def _mul(x, y):
    z = 0
    for i in range(7, -1, -1):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def _rs_teiler(grad):
    res = [0] * (grad - 1) + [1]
    wurzel = 1
    for _ in range(grad):
        for j in range(grad):
            res[j] = _mul(res[j], wurzel)
            if j + 1 < grad:
                res[j] ^= res[j + 1]
        wurzel = _mul(wurzel, 2)
    return res


def _rs_rest(daten, teiler):
    res = [0] * len(teiler)
    for b in daten:
        f = b ^ res.pop(0)
        res.append(0)
        for i, t in enumerate(teiler):
            res[i] ^= _mul(t, f)
    return res


def _bit(x, i):
    return (x >> i) & 1 != 0


def _codewoerter(daten, v):
    n_bl, ecc_len, roh = _BLOECKE_M[v], _ECC_JE_BLOCK_M[v], _roh_module(v) // 8
    kurze = n_bl - roh % n_bl
    kurz_len = roh // n_bl
    teiler = _rs_teiler(ecc_len)
    bloecke, k = [], 0
    for i in range(n_bl):
        d = daten[k:k + kurz_len - ecc_len + (0 if i < kurze else 1)]
        k += len(d)
        ecc = _rs_rest(d, teiler)
        if i < kurze:
            d = d + [0]
        bloecke.append(d + ecc)
    aus = []
    for i in range(len(bloecke[0])):
        for j, b in enumerate(bloecke):
            if i != kurz_len - ecc_len or j >= kurze:
                aus.append(b[i])
    return aus


class _Gitter:
    def __init__(self, v):
        self.v = v
        self.n = v * 4 + 17
        self.m = [[False] * self.n for _ in range(self.n)]
        self.f = [[False] * self.n for _ in range(self.n)]
        self._funktionsmuster()

    def _setze(self, x, y, dunkel):
        self.m[y][x] = dunkel
        self.f[y][x] = True

    def _funktionsmuster(self):
        n, v = self.n, self.v
        for i in range(n):
            self._setze(6, i, i % 2 == 0)
            self._setze(i, 6, i % 2 == 0)
        for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    x, y, d = cx + dx, cy + dy, max(abs(dx), abs(dy))
                    if 0 <= x < n and 0 <= y < n:
                        self._setze(x, y, d not in (2, 4))
        pos = self._ausrichtung()
        for i, cx in enumerate(pos):
            for j, cy in enumerate(pos):
                if (i == 0 and j == 0) or (i == 0 and j == len(pos) - 1) or (i == len(pos) - 1 and j == 0):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        self._setze(cx + dx, cy + dy, max(abs(dx), abs(dy)) != 1)
        self.format(0)
        if v >= 7:
            rest = v
            for _ in range(12):
                rest = (rest << 1) ^ ((rest >> 11) * 0x1F25)
            bits = (v << 12) | rest
            for i in range(18):
                b = _bit(bits, i)
                a, c = n - 11 + i % 3, i // 3
                self._setze(a, c, b)
                self._setze(c, a, b)

    def _ausrichtung(self):
        v, n = self.v, self.n
        if v == 1:
            return []
        k = v // 7 + 2
        schritt = (v * 8 + k * 3 + 5) // (k * 4 - 4) * 2
        return [6] + [n - 7 - (k - 2 - i) * schritt for i in range(k - 1)]

    def format(self, maske):
        n = self.n
        daten = (0 << 3) | maske   # Fehlerkorrektur M = 00
        rest = daten
        for _ in range(10):
            rest = (rest << 1) ^ ((rest >> 9) * 0x537)
        bits = ((daten << 10) | rest) ^ 0x5412
        for i in range(0, 6):
            self._setze(8, i, _bit(bits, i))
        self._setze(8, 7, _bit(bits, 6))
        self._setze(8, 8, _bit(bits, 7))
        self._setze(7, 8, _bit(bits, 8))
        for i in range(9, 15):
            self._setze(14 - i, 8, _bit(bits, i))
        for i in range(0, 8):
            self._setze(n - 1 - i, 8, _bit(bits, i))
        for i in range(8, 15):
            self._setze(8, n - 15 + i, _bit(bits, i))
        self._setze(8, n - 8, True)

    def daten_setzen(self, cw):
        n, i = self.n, 0
        for rechts in range(n - 1, 0, -2):
            if rechts == 6:
                rechts = 5
            for senkr in range(n):
                for j in range(2):
                    x = rechts - j
                    y = n - 1 - senkr if ((rechts + 1) & 2) == 0 else senkr
                    if not self.f[y][x] and i < len(cw) * 8:
                        self.m[y][x] = _bit(cw[i >> 3], 7 - (i & 7))
                        i += 1

    def maske(self, k):
        n = self.n
        for y in range(n):
            for x in range(n):
                if self.f[y][x]:
                    continue
                if k == 0: t = (x + y) % 2 == 0
                elif k == 1: t = y % 2 == 0
                elif k == 2: t = x % 3 == 0
                elif k == 3: t = (x + y) % 3 == 0
                elif k == 4: t = (x // 3 + y // 2) % 2 == 0
                elif k == 5: t = x * y % 2 + x * y % 3 == 0
                elif k == 6: t = (x * y % 2 + x * y % 3) % 2 == 0
                else: t = ((x + y) % 2 + x * y % 3) % 2 == 0
                self.m[y][x] ^= t

    def strafe(self):
        n, m = self.n, self.m
        res = 0

        def hist_add(lauf, h):
            if h[0] == 0:
                lauf += n
            h.pop()
            h.insert(0, lauf)

        def muster(h):
            k = h[1]
            kern = k > 0 and h[2] == k and h[3] == k * 3 and h[4] == k and h[5] == k
            return (1 if kern and h[0] >= k * 4 and h[6] >= k else 0) + (1 if kern and h[6] >= k * 4 and h[0] >= k else 0)

        def abschluss(farbe, lauf, h):
            if farbe:
                hist_add(lauf, h)
                lauf = 0
            hist_add(lauf + n, h)
            return muster(h)

        for transp in (False, True):
            for a in range(n):
                farbe, lauf, h = False, 0, [0] * 7
                for b in range(n):
                    px = m[b][a] if transp else m[a][b]
                    if px == farbe:
                        lauf += 1
                        res += 3 if lauf == 5 else (1 if lauf > 5 else 0)
                    else:
                        hist_add(lauf, h)
                        if not farbe:
                            res += muster(h) * 40
                        farbe, lauf = px, 1
                res += abschluss(farbe, lauf, h) * 40
        for y in range(n - 1):
            for x in range(n - 1):
                c = m[y][x]
                if c == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                    res += 3
        dunkel = sum(1 for z in m for p in z if p)
        gesamt = n * n
        res += ((abs(dunkel * 20 - gesamt * 10) + gesamt - 1) // gesamt - 1) * 10
        return res


def erzeuge(text):
    """QR-Code für `text` (UTF-8, Byte-Modus, Fehlerkorrektur M): Liste von Zeilen, True = dunkel. ValueError, wenn zu lang."""
    roh = text.encode("utf-8")
    for v in range(1, MAX_VERSION + 1):
        cc_bits = 8 if v < 10 else 16
        if 4 + cc_bits + 8 * len(roh) <= _daten_codewoerter(v) * 8:
            break
    else:
        raise ValueError("Text zu lang für den QR-Code")
    bits = [0, 1, 0, 0] + [(len(roh) >> i) & 1 for i in range(cc_bits - 1, -1, -1)]
    for b in roh:
        bits += [(b >> i) & 1 for i in range(7, -1, -1)]
    kap = _daten_codewoerter(v) * 8
    bits += [0] * min(4, kap - len(bits))
    bits += [0] * (-len(bits) % 8)
    daten = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = (0xEC, 0x11)
    while len(daten) < _daten_codewoerter(v):
        daten.append(pad[(len(daten) - len(bits) // 8) % 2])
    g = _Gitter(v)
    g.daten_setzen(_codewoerter(daten, v))
    beste, bestes = None, 0
    for k in range(8):
        g.maske(k)
        g.format(k)
        s = g.strafe()
        if beste is None or s < beste:
            beste, bestes = s, k
        g.maske(k)
    g.maske(bestes)
    g.format(bestes)
    return [list(z) for z in g.m]


def zeilen(modules):
    """Als Textzeilen aus '0' und '1' (für die JSON-Antwort)."""
    return ["".join("1" if p else "0" for p in z) for z in modules]
