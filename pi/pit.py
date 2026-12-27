# -*- coding: utf-8 -*-
"""Tek araçlı pit durağı ve sürücü değişimi (../yaris/pit-duragi.md). Yarışta pit yarış sunucusunundur, burası o sırada çalışmaz.

Sahip "Pite gir" der; 80 numaralı levha görülünce araç yavaşlar, levhanın çizgisinde durur, süre dolana kadar gaz kapalı kalır.
Yalnız kısar: gaz() çıkışı hiçbir zaman artırmaz. Levha görülmezse araç durmaz, çağrı sonraki tura kalır; pit güvenlik önlemi sayılmaz.
Kumanda yalnız araç durakta dururken geçer: veren ekran süremez, alan ekran gazı bırakıp yeniden basınca sürer (yetki.py tek sürücü kuralı)."""
import math

from yaris.pit import DURUYOR_MPS, Durak
from yaris_yer import Levha, gor

NO = 80
SURE = (3, 30)
YAVASLA, PAY_M, GEC_M, GIRIS_M = 0.6, 0.12, 0.6, 0.45        # m/sn²; çizgiden önce bırakılan pay; bu kadar geçilirse kaçmıştır; durak bu kadar önceden başlar
DEVIR_S = 60.0


class Pit:
    ad = "pit"

    def __init__(self, pilot, yer, ayar=None, saat=None):
        self.p, self.yer, self.saat = pilot, yer, saat
        self.sure = 5
        if ayar:
            self.ayarla(ayar)
        self.sira, self.olay, self.sayi, self.y, self.ekranlar = 0, None, 0, None, lambda: ()
        self.devir = None                                    # {"veren": Baglanti, "t": …}
        self.birak()

    def ayarla(self, d):
        s = d.get("sure")
        if isinstance(s, bool) or not isinstance(s, (int, float)) or not SURE[0] <= s <= SURE[1]:
            return "Süre 3 ile 30 saniye arasında olmalı"
        if getattr(self, "acik", False):
            return "Önce pit durağını bitir"
        self.sure = round(s)

    def birak(self):
        self.acik, self.levha, self.durak, self.devir = False, None, Durak(self.sure), None

    def _de(self, yazi):
        self.sira, self.olay = self.sira + 1, yazi

    # ---- sahibin işleri ----
    def cagir(self):
        a = getattr(self.p, "yaris_ajan", None)
        if a and a.bagli:
            return "Yarıştayken piti yarış uygulaması yönetir"
        if not self.acik:
            self.birak()
            self.acik = True

    def vazgec(self):
        if self.acik:
            self.birak()

    # ---- kumandanın geçmesi ----
    def baskalari(self, veren):
        return [b for b in self.ekranlar() if b is not veren and b.oturum is not veren.oturum]

    def devret(self):
        if not self.duruyor():
            return "Kumanda yalnız araç pit durağında dururken geçer"
        b = self.y and self.y.surucu
        if not b:
            return "Şu an kimse sürmüyor: öteki telefon gaza basınca kumandayı alır"
        if not self.baskalari(b):
            return "Kumandayı alacak ikinci bir telefon bağlı değil"
        self.y.birak(bag=b, neden="kumanda veriliyor")
        self.devir = {"veren": b, "t": self.saat()}

    def devirden_vazgec(self):
        self.devir = None

    def duruyor(self):
        return self.acik and self.durak.evre in ("dolum", "tamam") and abs(self.p.v) < DURUYOR_MPS

    def sur(self, bag):
        """Yetki.sur'dan önce. True: bu ekran kumandayı verdi, sözü geçmez."""
        d = self.devir
        return bool(d) and bag.oturum is d["veren"].oturum

    def _devir_bak(self, now):
        d = self.devir
        if d is None:
            return
        if self.y.surucu is not None:
            self.devir = None
            self._de("Kumanda öteki telefona geçti")
        elif now - d["t"] > DEVIR_S or not self.baskalari(d["veren"]):
            self.devir = None
            self._de("Kumandayı alan olmadı, yine sende")

    # ---- tanıma ve sürüş ----
    def gerekli(self, now):
        return self.acik and self.durak.evre in ("disarida", "giris")

    def kare(self, t, bul, now):
        if not self.gerekli(now):
            return
        for b in bul:
            if b["no"] == NO and (q := gor(self.yer, t, b)):
                if self.levha is None or math.hypot(q[0] - self.levha.X, q[1] - self.levha.Y) > 1.0:
                    self.levha = Levha(*q, t)
                else:
                    self.levha.kat(*q, t)

    def kalan(self):
        L = self.levha
        return None if L is None or L.n < 2 else L.kalan(self.yer)[0]

    def adim(self, now, dt):
        self._devir_bak(now)
        if not self.acik:
            return
        k, p, evre = self.kalan(), self.p, self.durak.evre
        icinde = k is not None and -GEC_M <= k <= GIRIS_M
        if self.durak.adim(now, icinde, p.v):
            self.sayi += 1
            self._de("Pit bitti, çıkabilirsin")
        if evre == "tamam" and not icinde:
            self.birak()
        elif self.durak.evre in ("dolum",) or evre == "dolum":      # biterken basılı kalan gaz aracı fırlatmasın
            p.birak = True
        elif k is not None and (k < -GEC_M or k > 6.0):
            self.levha = None
            if k < 0:
                self._de("Pit çizgisi geçildi, sonraki turda yeniden dene")

    def izin(self):
        """Şu an izin verilen en yüksek hız (m/sn) ya da None."""
        if not self.acik or self.durak.evre == "tamam":
            return None
        if self.durak.evre == "dolum":
            return 0.0
        k = self.kalan()
        return None if k is None else math.sqrt(2 * YAVASLA * max(0.0, k - PAY_M))

    def gaz(self, out, p):
        izin = self.izin()
        if izin is None:
            return out
        if self.durak.evre == "dolum":
            return min(0.0, out) if p.esc_fwd else 0.0
        if not p.esc_fwd or p.v < -0.05:                     # geri viteste dokunmaz
            return out
        if out > 0:
            out = 0.0 if p.v > izin + 0.08 else min(out, izin / p.cfg["geometry"]["v_full_mps"])
        if p.v > max(0.25, izin + 0.10) and not p.ariza and "esc_brake_mps2" not in p.olculmemis:
            out = min(out, -min(0.5, max(0.05, 0.6 * (p.v - izin))))
        return out

    def ozet(self, now):
        k = self.kalan()
        evre = "kapali" if not self.acik else "cagrildi" if self.durak.evre == "disarida" and k is None else "yaklasiyor" if self.durak.evre in ("disarida", "giris") else self.durak.evre
        b = self.y and self.y.surucu
        return {"evre": evre, "sure": self.sure, "kalan": math.ceil(self.durak.kalan - 1e-6), "uzak": None if k is None else round(max(0.0, k), 1),
                "sayi": self.sayi, "sira": self.sira, "olay": self.olay,
                "devir": None if not self.devir else max(0, math.ceil(DEVIR_S - (now - self.devir["t"]))),
                "devredilir": bool(b and self.duruyor() and self.baskalari(b))}
