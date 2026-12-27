# -*- coding: utf-8 -*-
"""Kalkış kipi (../surus-dinamigi.md § 10): fren ve tam gazla hazırlanır, fren bırakılınca gaz tekerin kaymayacağı eğriyle açılır.

Telefonda fren yerine ekrandaki Tut düğmesi vardır, kolda fren tetiği. Yalnız sahibi, araç dururken, önü açıkken ve "alan boş"
dedikten sonra. Kip gazı yalnız kısar: hız kipinin tavanı, asistan ve STOP aynen üsttedir. Fren beklerken ESC'ye gitmez: duran araçta
eksi sinyal geri vites sayılır; araç nötrde bekler. Tut düğmesinin sinyali kesilirse kalkmaz, vazgeçer. Sayılar TAHMİNDİR."""
import math

import hiz_sabit

IVME = {"kaygan": 1.5, "normal": 3.0, "tutan": 4.5}          # eğrinin hızlanması (m/sn²)
PAY = 0.8                                                    # ölçülmüş tutunmanın bu kadarı
HEDEF = 10 / 3.6                                             # süre bu hıza kadar ölçülür
ACIK_M = 1.4                                                 # önde bundan yakın yankı varsa kalkılmaz
GEC_S = 0.35                                                 # motorun gecikmesi: eğri bu kadar önden gider
HAZIR_S, KUR_S, NABIZ_S, KOSU_S = 60.0, 0.6, 0.5, 6.0
TAM, FREN_TUT, FREN_BIRAK = 0.95, 0.8, 0.3
TUT = 10
YENI_S = 8.0                                                 # sonuç ya da iptal nedeni sürüş ekranında bu kadar durur


class Kalkis:
    ad, oz = "kalkis", "kalkis_kipi"
    EKRAN = {"zemin"}

    def __init__(self, d):
        self.d, self.ayar = d, {"zemin": "normal", "gecmis": []}
        self.durum, self.neden, self.sonuc = "kapali", None, None      # kapali | hazir | kurulu | kosu | bitti | iptal
        self.t0 = self.nabiz = float("-inf")
        self.telefon, self.kol = False, False
        self.kilit = False                                   # kip gaz basılıyken bitti: gaz bırakılmadan araç fırlamasın
        self._son = ("kapali", float("-inf"))
        self._kur, self.v, self.a, self.kaydi, self._kis_t = 0.0, 0.0, 0.0, False, float("-inf")

    # ---- ayar ----
    def ayarla(self, a):
        z, g = a.get("zemin"), a.get("gecmis", self.ayar["gecmis"])
        if z not in IVME or not isinstance(g, list) or not all(isinstance(x, dict) and type(x.get("sn")) in (int, float) and 0 < x["sn"] < 60 for x in g):
            return "Ayar kabul edilmedi"
        if self.durum in ("hazir", "kurulu", "kosu"):
            return "Önce kalkışı bitir"
        self.ayar = {"zemin": z, "gecmis": g[-TUT:]}

    def ivme(self):
        t = self.d.tutunma()
        return min([IVME[self.ayar["zemin"]]] + ([PAY * t] if t is not None else []))

    # ---- koşullar ----
    def engel(self, now):
        """Kalkışa izin vermeyen ilk neden, yoksa None."""
        p, d = self.d.p, self.d
        if d.konuk():
            return "Kalkış kipini yalnız aracın sahibi kullanır"
        if (q := d.parca.get("denge")) and q.yaris():
            return "Yarış sürerken kullanılmaz"
        if p.engel:
            return "Araç sürüşe hazır değil"
        if not d.guvenilir():
            return "Teker hızı ölçülmüyor"
        if not p.yardim.h.taze(now):
            return "Hareket sensörü ölçmüyor"
        if not p.assist or p.pa.stage == "off" or p.blind:
            return "Asistan açık olmalı ve önü görmeli"
        if p.park or not p.esc_fwd:
            return "Araç ileri viteste olmalı"
        if abs(p.v) > 0.05:
            return "Önce dur"
        if any(u["g"] == "front" and (u["st"] == "near" or u["st"] == "ok" and u["d"] is not None and u["d"] < ACIK_M) for u in p.sonar.units.values()):
            return "Önünde engel var"
        ust, ad = hiz_sabit.hiz_siniri(p)
        if ust < 1.05 * HEDEF:
            return f"Hız sınırı 10 km/sa’in altında ({ad})"
        return None

    # ---- sahibin emirleri ----
    def emir(self, ne, a):
        now = self.d.saat()
        if ne == "hazirla":
            if a.get("bos") is not True:
                return "Önce alanın boş olduğunu onayla"
            if n := self.engel(now):
                return n
            self.durum, self.neden, self.sonuc, self.t0 = "hazir", None, None, now
            self.nabiz, self.telefon, self.kol, self._kur = float("-inf"), False, False, 0.0
        elif ne == "tut":
            if self.durum not in ("hazir", "kurulu"):
                return "Önce kalkışı hazırla"
            self.telefon, self.nabiz = True, now
        elif ne == "birak":
            if self.telefon and self.durum == "kurulu" and now - self.nabiz <= NABIZ_S:
                self._basla(now)
            else:
                self.telefon = False
        elif ne == "vazgec":
            self.kilit = self.kilit or self.durum in ("hazir", "kurulu", "kosu")
            self.durum, self.neden, self.telefon, self.kol = "kapali", None, False, False
        elif ne == "sil":
            self.ayar = {**self.ayar, "gecmis": []}
            self.d.sakla()
        else:
            return "İstek anlaşılmadı"

    def _iptal(self, neden):
        self.durum, self.neden, self.telefon, self.kol, self.kilit = "iptal", neden, False, False, True

    def _basla(self, now):
        if n := self.engel(now):
            return self._iptal(n)
        self.durum, self.t0, self.v, self.a, self.kaydi, self._kis_t = "kosu", now, 0.0, self.ivme(), False, float("-inf")

    # ---- sürüş ----
    def _tetikler(self, p):
        """(gaz, fren): koldaki iki tetik ayrı ayrı (zifyr.gamepad_loop yazar); telefonda gaz kolu."""
        g, f = getattr(p, "kol_tetik", None) or (0.0, 0.0) if p.source == "pad" else (0.0, 0.0)
        return max(g, p.inp["t"]), f

    def gaz(self, out, p, now, dt):
        if self.kilit:
            if self._tetikler(p)[0] > 0.05:
                return min(out, 0.0)
            self.kilit = False
        if self.durum in ("hazir", "kurulu"):
            return self._bekle(out, p, now, dt)
        return self._kos(out, p, now, dt) if self.durum == "kosu" else out

    def _bekle(self, out, p, now, dt):
        """Kalkana kadar ileri gaz geçmez: Tut'a basmadan gaza basan araç da yerinde kalır."""
        g, f = self._tetikler(p)
        if self.telefon and now - self.nabiz > NABIZ_S:      # parmak mı kalktı bağlantı mı koptu bilinmez: kalkma
            self._iptal("Tut düğmesinin sinyali kesildi")
        elif n := self.engel(now):
            self._iptal(n)
        elif now - self.t0 > HAZIR_S:
            self._iptal("Bir dakika içinde kalkılmadı")
        else:
            self.kol = self.kol or f >= FREN_TUT
            if self.telefon or self.kol and f > FREN_BIRAK:
                self._kur = self._kur + dt if g >= TAM else 0.0
                self.durum = "kurulu" if self._kur >= KUR_S else "hazir"
            elif self.kol and self.durum == "kurulu" and g >= TAM:
                self._basla(now)
                if self.durum == "kosu":
                    return self._kos(out, p, now, dt)
            else:
                self.durum, self.kol, self._kur = "hazir", False, 0.0
        return 0.0

    def _kos(self, out, p, now, dt):
        h, vf, gecen = p.yardim.h, p.cfg["geometry"]["v_full_mps"], now - self.t0
        if out <= 0.02 and gecen > 0.1 or p.engel or p.pa.brake > 0.02:
            self._iptal("Asistan ya da STOP durdurdu" if p.engel or p.pa.brake > 0.02 else "Gaz bırakıldı")
            return min(out, 0.0)
        if not self.d.guvenilir() or not h.taze(now):
            self._iptal("Ölçüm kesildi")
            return min(out, 0.0)
        if h.m["patinaj"].on:                                # teker kaydı: eğri yatıklaşır ve gövdenin hızından sürer
            self.kaydi = True
            if now - self._kis_t > 0.3:
                self.a, self._kis_t = max(0.8, 0.7 * self.a), now
            self.v = min(self.v, max(0.0, h.vb) + 0.1)
        self.v = min(self.v + self.a * dt, max(0.0, p.v) + 0.8)
        if self.sonuc is None and p.v >= HEDEF:
            self._yaz(gecen, p)
        if gecen > KOSU_S and self.sonuc is None:
            self._iptal("10 km/sa’e ulaşılamadı")
            return min(out, 0.0)
        tavan = (self.v + self.a * GEC_S) / vf
        if self.sonuc is not None and tavan >= out:          # eğri sürücünün gazına yetişti: bırakırken sıçrama yok
            self.durum = "bitti"
        return min(out, tavan)

    def _yaz(self, sn, p):
        e = p.cfg["esp32"]
        adim = math.pi * e["wheel_d_m"] / e["pulses_per_rev"]
        self.sonuc = {"sn": round(sn, 2), "bel": round(adim / HEDEF + 0.02, 2), "kaydi": self.kaydi, "zemin": self.ayar["zemin"], "saat": self.d.duvar()}
        self.ayar = {**self.ayar, "gecmis": (self.ayar["gecmis"] + [self.sonuc])[-TUT:]}
        self.d.sakla()

    def ozet(self, now):
        if self.durum != self._son[0]:
            self._son = (self.durum, now)
        iyi = [x["sn"] for x in self.ayar["gecmis"] if not x.get("kaydi")]
        return {"zemin": self.ayar["zemin"], "durum": self.durum, "yeni": self.durum in ("bitti", "iptal") and now - self._son[1] < YENI_S, "neden": self.neden, "sonuc": self.sonuc, "eniyi": min(iyi) if iyi else None}

    def detay(self, now):
        return {"engel": None if self.durum in ("hazir", "kurulu", "kosu") else self.engel(now), "gecmis": self.ayar["gecmis"][::-1]}
