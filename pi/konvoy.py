# -*- coding: utf-8 -*-
"""Konvoy (../kendi-surus.md): iki Zifyr aynı Wi-Fi ağındayken öndeki hızını ve frenini söyler, arkadaki sensörü görmeden gazını keser.

İleti yalnız yavaşlatabilir: arkadaki araç, sensörünün izin verdiğinden hızlı gitmez. İleti kesilirse mesafe koruma tek başına sürer.
Ortak kod telefondan iki araca da girilir; iletiler onunla imzalanır (HMAC-SHA256). İçerik gizli değildir: hız, fren ve duruş."""
import hashlib
import hmac
import json
import logging
import math
import re
import secrets
import socket

import kalici

log = logging.getLogger("zifyr")
KAPI = 40417
ARA_S, ESKI_S = 0.05, 0.4
HARF = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"                    # karıştırılan 0/O ve 1/I yok
KOD_BOY = 12


def kod_duzelt(x):
    """Yazılan kod: boşluk, tire ve küçük harf kabul. Geçersizse None."""
    x = re.sub(r"[\s-]", "", x).translate({0x131: "I"}).upper() if isinstance(x, str) and len(x) < 60 else ""
    return x if len(x) == KOD_BOY and all(h in HARF for h in x) else None


def denetle(v):
    if kod_duzelt(v["kod"]) != v["kod"]:
        raise ValueError("konvoy kodu geçersiz")
    return {"kod": v["kod"]}


class Hat:
    """Aynı ağdaki araçlara yayın. Beklemez; ağ yoksa sessizce atlar."""

    def __init__(self, kapi=KAPI):
        self.kapi = kapi
        self.s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            self.s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.s.setblocking(False)
            self.s.bind(("", kapi))
        except OSError:
            self.s.close()
            raise

    def yolla(self, b):
        try:
            self.s.sendto(b, ("255.255.255.255", self.kapi))
        except OSError:
            pass

    def al(self):
        """Bekleyen iletiler, en çok 8: sel gelse de sürüş döngüsü oyalanmaz."""
        o = []
        for _ in range(8):
            try:
                o.append(self.s.recv(512))
            except OSError:
                break
        return o

    def close(self):
        self.s.close()


class Konvoy:
    """rol: None | "on" (söyler) | "arka" (dinler). Açılışta her zaman None."""

    def __init__(self, dizin, hat=Hat):
        self.kayit = kalici.Kalici(dizin, "konvoy", denetle)
        self.kod = (self.kayit.veri or {}).get("kod")
        self._hat, self.hat, self.rol = hat, None, None
        self._sifirla()

    def _sifirla(self):
        self.oturum, self.no, self.yol_t = secrets.token_hex(8), 0, -1e9
        self.son, self.gor_t, self.gorulen = None, -1e9, {}      # gorulen: oturum → en son sıra no

    def yeni_kod(self):
        self.kod_yaz("".join(secrets.choice(HARF) for _ in range(KOD_BOY)))

    def kod_yaz(self, x):
        """Dönüş: neden olmadı ya da None."""
        k = kod_duzelt(x)
        if k is None:
            return f"Kod {KOD_BOY} harf ve rakam olmalı"
        self.kod = k
        self.kayit.yaz({"kod": k})
        self._sifirla()
        return None

    def sec(self, rol):
        """Dönüş: neden olmadı ya da None."""
        if rol not in (None, "on", "arka"):
            return "Seçim geçersiz"
        if rol and not self.kod:
            return "Önce konvoy kodunu belirle"
        if rol and self.hat is None:
            try:
                self.hat = self._hat()
            except OSError as e:
                log.warning("konvoy hattı açılamadı: %s", e)
                return "Ağ kapısı açılamadı"
        if rol is None and self.hat:
            self.hat.close()
            self.hat = None
        self.rol = rol
        self._sifirla()
        return None

    # ---- ileti ----
    def _imza(self, b):
        return hmac.new(b"zifyr-konvoy-1:" + self.kod.encode(), b, hashlib.sha256).hexdigest()[:32].encode()

    def paket(self, v, fren):
        self.no += 1
        b = json.dumps({"o": self.oturum, "n": self.no, "v": round(max(0.0, v), 2), "f": bool(fren)}, separators=(",", ":")).encode()
        return self._imza(b) + b

    def coz(self, paket):
        """Dönüş: {"v", "fren"} ya da None (imza, sıra ya da biçim yanlış)."""
        if len(paket) > 400 or not hmac.compare_digest(paket[:32], self._imza(paket[32:])):
            return None
        try:
            d = json.loads(paket[32:])
            o, n, v = d["o"], d["n"], float(d["v"])
        except (ValueError, KeyError, TypeError):
            return None
        if o == self.oturum or not isinstance(o, str) or not isinstance(n, int) or not (math.isfinite(v) and 0 <= v < 40) or n <= self.gorulen.get(o, 0):
            return None                                      # kendi sesimiz ya da yinelenen eski ileti
        if o not in self.gorulen and len(self.gorulen) > 16:
            self.gorulen.pop(next(iter(self.gorulen)))
        self.gorulen[o] = n
        return {"v": v, "fren": d.get("f") is True}

    def adim(self, now, v, fren):
        """50 Hz. fren: bu araç şu an frenliyor ya da STOP'ta."""
        if self.hat is None:
            return
        if self.rol == "on":
            if now - self.yol_t >= ARA_S:
                self.yol_t = now
                self.hat.yolla(self.paket(v, fren))
            self.hat.al()                                    # kendi yayınımız birikmesin
        else:
            for b in self.hat.al():
                if d := self.coz(b):
                    self.son, self.gor_t = d, now

    def oncu(self, now):
        """Öndekinin son sözü ya da None (susmuş)."""
        return self.son if self.rol == "arka" and self.son and now - self.gor_t < ESKI_S else None

    def ozet(self, now):
        o = self.oncu(now)
        return {"rol": self.rol, "kodVar": bool(self.kod), "duyuyor": o is not None, "v": None if o is None else round(o["v"] * 3.6, 1), "fren": bool(o and o["fren"])}

    def close(self):
        if self.hat:
            self.hat.close()
