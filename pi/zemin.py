# -*- coding: utf-8 -*-
"""Zemin tutuşu ve --olc ölçümlerinin telefondan başlatılması. Belge: ../olcum-kaydi.md § 2.

Bu modül araca HİÇ KOMUT VERMEZ: aracı sürücü sürer, burası izler. Hız sınırı, asistan ve STOP her zamanki gibi işler; STOP ölçümü de
bitirir. Karakter yalnız önerilir. Ölçülen değer, sahibi istemeden araca yazılmaz.

Tutuş: tam frende gövdenin yavaşlaması ivmeölçerden okunur, teker hızıyla karşılaştırılır. Teker gövdeden belirgin yavaşsa lastik
kaymıştır ve o andaki yavaşlama zeminin sınırıdır. Kaymadıysa sınır bilinmez, yalnız "en az bu kadar" denir."""
import collections
import logging
import math
import os
import statistics
import time

from hiz_sabit import hiz_siniri, teker_olculuyor
from karakter import TAM_FREN, Saklama

log = logging.getLogger("zifyr")
G = 9.81
TUR = {"fren": "esc_brake_mps2", "yavaslama": "coast_mps2", "hiz": "v_full_mps"}      # telefondaki tür = --olc türü
BIRIM = {"fren": "m/sn²", "yavaslama": "m/sn²", "hiz": "m/sn"}
YAZI = {"fren": "Hızlan, sonra tam frenle", "yavaslama": "Hızlan, sonra gazı bırak", "hiz": "Gazı sabit tut, sonra dur"}
N = 3                                                        # sonuç için gereken geçerli fren
GEC_S = 0.4                                                  # frenin başından kol sonuna gelene dek geçebilecek en uzun süre
V_EN_AZ = 1.0                                                # m/sn: bundan yavaş frende örnek sayısı yetmez
EGIM_DEG, BEKLE_S, GECMIS = 3.0, 120.0, 30
DALIS = 0.35                                                 # frende burun dalar (≈ 2°), yer çekimi ivmeölçere karışır (m/sn², tahmin)
UYUSMADI = "Teker ile ivmeölçer uyuşmadı"


class Fren:
    """Tek frenin örnekleri: gövde yavaşlaması (ivmeölçer) ve teker hızı.
    Teker kilitlenince hız sıfır okunur ve Pilot frenden çıkar. Gövdenin o andaki hızı, teker yeniden dönünce tekerden okunur;
    teker hiç dönmezse araç durana kadar beklenir."""

    def __init__(self, t0, v0, ax0):
        """t0, v0: frenden hemen önceki an ve hız (ilk fren örneğinde teker çoktan yavaşlamış olabilir)."""
        self.t0, self.ax0, self.v1 = t0, ax0, None
        self.s = [(t0, v0, 0.0, False)]                      # (t, teker hızı, yavaşlama, frende mi)
        self.dip, self.tepe, self.bos, self.durgun = v0, None, 0, 0      # en düşük teker hızı; yeniden dönen tekerin tepe hızı

    def ekle(self, t, ws, ax, fren, geri=False):
        """fren: araca giden sinyal fren mi; geri: geri vites mi (sürücü freni basılı tutarsa Pilot teker durunca geriye geçer; o zaman
        teker hızı gövdeyi göstermez). Dönüş: gövdenin son hızı belli oldu ya da ölçüm uzadı; değerlendirilebilir."""
        d = (self.ax0 - ax) * G
        if self.tepe is not None and ws <= self.tepe:        # teker tutundu, hızı artık artmıyor: gövdenin hızı bu
            self.v1 = self.tepe
            return True
        self.s.append((t, ws, d, fren))
        self.durgun = self.durgun + 1 if ws < 0.1 and abs(d) < 0.6 and t - self.t0 > 0.1 else 0
        self.bos = self.bos + 1 if not (fren or geri) and ws > 0.3 else 0
        if not geri and ws > self.dip + 0.3:
            self.tepe = ws
        elif self.bos >= 2:                                  # fren bırakıldı, teker hiç kilitlenmedi
            self.v1 = ws
        elif self.durgun >= 2:
            self.v1 = 0.0
        self.dip = min(self.dip, ws)
        return self.v1 is not None or t - self.t0 > 5.0

    def sonuc(self):
        """Dönüş: ({"a": m/sn², "kaydi": bool}, None) ya da (None, neden)."""
        s, yol, top = self.s, [0.0], 0.0
        for (t0, _, d0, _), (t1, _, d1, _) in zip(s, s[1:]):
            top += (d0 + d1) / 2 * (t1 - t0)
            yol.append(top)
        v0 = s[0][1]
        if self.v1 is None:
            return None, UYUSMADI
        dv = v0 - self.v1
        if dv < 0.1 or top < 0.05:
            return None, "Fren çok kısa sürdü"
        # İvmeölçerin toplamı, tekerin başta ve sonda okuduğu hız farkını vermeli; vermiyorsa sensör eğik ya da araç bir şeye değdi
        if not -max(0.4 * dv, 0.3) <= top - dv <= max(0.5 * dv, 0.3):
            return None, UYUSMADI
        kayan, ard, uzun = [], 0, 0
        for (_, ws, d, fren), y in zip(s, yol):
            v = v0 - dv * min(1.0, y / top)                  # gövdenin hızı: başı ve sonu tekerle ölçülmüş eğri
            ard = ard + 1 if fren and v - ws > max(0.35, 0.3 * v) else 0
            uzun = max(uzun, ard)
            if ard:
                kayan.append(d)
        if uzun >= 2:
            return {"a": statistics.median(kayan), "kaydi": True}, None
        fr = [d for _, _, d, fren in s if fren]
        tepe = max(fr, default=0.0)
        if dv < 0.4 or tepe < 0.5 or sum(d > 0.5 for d in fr) < 4:
            return None, "Fren çok kısa sürdü"
        return {"a": statistics.median(d for d in fr if d >= 0.5 * tepe), "kaydi": False}, None


def oner(a, kaydi, firm):
    """a: sonucun alt ucu (m/sn²). firm: {karakter: asistanının güvendiği fren ivmesi}. Kayma görülmediyse sınır bilinmez: öneri yok (None)."""
    if not kaydi:
        return None
    return next((k for k in ("normal", "hali", "kaygan") if a >= firm[k]), "kaygan")


class SimTutus:
    """Yalnız benzetim: ivmeölçeri araç modelinin hızından üretir (model ivme vermez) ve zeminin sürtünmesini ZIFYR_SIM_TUTUS kadar sayar.
    Araç modeline dokunmaz, yalnız bu ölçümün okuduğu sayılar değişir."""

    def __init__(self, mu):
        self.mu, self.v, self.ws, self.t = mu, 0.0, 0.0, None

    def oku(self, now, p, d):
        dt, self.t = 0.0 if self.t is None else min(0.1, now - self.t), now
        istek = -p.out_t * p.cfg["assist"]["esc_brake_mps2"] if p.out_t < -0.02 and p.esc_fwd else 0.0
        sinir = self.mu * G
        if istek <= sinir and self.v <= abs(p.v) + 0.05:
            a, self.v = (self.v - abs(p.v)) / dt if dt else 0.0, abs(p.v)
            self.ws = self.v
            return {**d, "ws": self.ws, "ax": -a / G}
        a = min(sinir, self.v / dt) if dt else 0.0
        self.v, self.ws = max(0.0, self.v - a * dt), max(0.0, self.ws - 15.0 * dt)
        return {**d, "ws": self.ws, "ax": -a / G}


class Zemin:
    def __init__(self, cfg, olcer, kaydet=None, dosya=None, sim=False, duvar=time.time):
        """olcer: zifyr.SurusOlcer. kaydet(ad, değer) → bool: araç profiline yazar (benzetimde None)."""
        self.olcer, self.kaydet, self.duvar = olcer, kaydet, duvar
        self.cfg = cfg
        self.durum, self.tur, self.yazi, self.sonuc = "bos", None, "", None          # bos | hazir | bitti | gecersiz
        self.dosya = Saklama(dosya) if dosya else None
        x = (self.dosya.oku() if self.dosya else {}).get("gecmis")
        self.gecmis = [q for q in x if isinstance(q, dict) and q.get("tur") in TUR and isinstance(q.get("deger"), (int, float))][-GECMIS:] if isinstance(x, list) else []
        self.silinen = None
        self.dinlenme = collections.deque(maxlen=20)         # dururken (ax, eğim)
        self.simt = SimTutus(float(os.environ.get("ZIFYR_SIM_TUTUS") or 0.9)) if sim else None
        self._et = self._olc = self.fren = None
        self.ornek, self.supheli, self._olculen, self.son_t = [], False, None, 0.0

    # ---- koşullar ----
    def _egim(self):
        e = [q for _, q in self.dinlenme if q is not None]
        return sum(e) / len(e) if len(e) >= 5 else None

    def kosullar(self, tur, p, now):
        o, e = [], self._egim()
        ekle = lambda ad, ok, iyi, kotu: o.append({"ad": ad, "tamam": bool(ok), "yazi": iyi if ok else kotu})      # noqa: E731
        ekle("Teker sensörü", teker_olculuyor(p, now, 0.3), "Ölçüyor", "Veri gelmiyor")
        if tur == "fren":
            ekle("İvmeölçer", len(self.dinlenme) >= 5, "Ölçüyor", "Araç dururken bekle")
        ust, ad = hiz_siniri(p, False)
        if p.park and p._park_auto:                          # geri viteste kendiliğinden açıldı, ileri gidince kendiliğinden kapanır
            ust, ad = V_EN_AZ, "park modu, ileri gidince kapanır"
        ekle("Hız sınırı", ust >= V_EN_AZ, ad, "En az 3,6 km/sa gerekir")
        ekle("Düz zemin", e is None or abs(e) <= EGIM_DEG, "Eğim ölçülemiyor" if e is None else f"Eğim {abs(e):.1f}°".replace(".", ","),
             "" if e is None else f"Eğim {abs(e):.1f}°, en çok {EGIM_DEG:g}°".replace(".", ","))
        ekle("Araç duruyor", abs(p.v) < 0.05, "Evet", "Önce dur")
        k = self._engel(p)
        ekle("Sürüşe hazır", k is None, "Evet", k or "")
        return o

    @staticmethod
    def _engel(p):
        return ("STOP açık" if p.locked else "Araç kapalı" if not p.power.drive_ok else "Bakım modu açık" if p.service else "Park modu açık" if p.park and not p._park_auto
                else "Sürüş kilitli" if p.engel or p.zone_hold else "Batarya zayıf" if p.battery.state != "ok" else None)

    # ---- komutlar (web) ----
    def basla(self, tur, onay, p, now):
        """Dönüş: None ya da başlamama nedeni."""
        if tur not in TUR:
            return "Bilinmeyen ölçüm"
        if onay is not True:
            return "Önce alanın boş olduğunu onayla"
        if self.durum == "hazir" or p.olcucu is not None or p.konfor.olcum.durum in ("hazir", "suruyor"):
            return "Başka bir ölçüm sürüyor"
        for k in self.kosullar(tur, p, now):
            if not k["tamam"]:
                return f"{k['ad']}: {k['yazi']}"
        self.tur, self.durum, self.yazi, self.sonuc = tur, "hazir", YAZI[tur], None
        self.ornek, self.fren, self.son_t = [], None, now
        self._olculen, self.supheli, self._once = None, False, (0.0, 0.0)      # _once: frenden önceki son (an, teker hızı)
        self._olc = p.olcucu = self.olcer(tur, self._olcer_bitti)
        log.info("Zemin ölçümü telefondan başladı: %s", tur)
        return None

    def _olcer_bitti(self, ad, deger):
        self._olculen = deger

    def iptal(self, p, neden=None):
        if self._olc is not None and p.olcucu is self._olc:
            p.olcucu = None
        self._olc = self.fren = None
        self.durum, self.yazi = ("gecersiz", neden) if neden and self.durum == "hazir" else ("bos", "")

    def araca_yaz(self):
        """Ölçülen değeri araç profiline yazar; sahibi ister. Dönüş: None ya da hata."""
        s = self.sonuc
        if self.durum != "bitti" or not s or s.get("araca") is None:
            return "Yazılacak ölçüm yok"
        if self.kaydet is None:
            return "Benzetimde ölçülen değer araca yazılmaz"
        if not self.kaydet(TUR[s["tur"]], s["araca"]):
            return "Araca yazılamadı, değer sınırların dışında olabilir"
        s["yazildi"] = True
        self._sakla()
        return None

    def sil(self):
        if self.gecmis:
            self.silinen, self.gecmis = self.gecmis, []
            self._sakla()

    def geri_al(self):
        if self.silinen:
            self.gecmis, self.silinen = (self.silinen + self.gecmis)[-GECMIS:], None
            self._sakla()

    def _sakla(self):
        if self.dosya:
            self.dosya.yaz({"gecmis": self.gecmis})

    # ---- izleme (50 Hz) ----
    def adim(self, now, p):
        e = p.esp
        if e is None or not e.fresh or e.t == self._et:
            if self.durum == "hazir" and not teker_olculuyor(p, now, 0.5):
                self.iptal(p, "Teker hızı ölçülemiyor")
            elif self.durum == "hazir":
                self._denetle(now, p)
            return
        self._et = e.t
        d = self.simt.oku(now, p, e.d) if self.simt else e.d
        f = lambda k: float(d[k]) if isinstance(d.get(k), (int, float)) and math.isfinite(d[k]) else None      # noqa: E731
        ws, ax = f("ws"), f("ax")
        if ws is not None and ws < 0.03 and abs(p.out_t) < 0.02 and ax is not None and self.fren is None:
            self.dinlenme.append((ax, f("pitch")))
        if self.durum != "hazir" or self._denetle(now, p):
            return
        if self.tur == "fren":
            self._tutus(now, p, ws, ax)
        else:
            n = len(self._olc.ornek)
            if n != len(self.ornek):
                self.ornek, self.son_t = list(self._olc.ornek), now
                self.yazi = "Bir kez de farklı gazla sür" if n >= N else YAZI[self.tur]
            if self._olculen is not None:
                self._bitir(p, {"deger": round(self._olculen, 2), "araca": self._olculen})

    def _denetle(self, now, p):
        neden = ("STOP’a basıldı" if p.locked else "Araç kapandı" if not p.power.drive_ok else "Sürüş kilitlendi" if p.service or p.zone_hold
                 else "Süre doldu" if now - self.son_t > BEKLE_S else None)
        if neden:
            self.iptal(p, neden)
        return neden is not None

    def _tutus(self, now, p, ws, ax):
        if ws is None or ax is None:
            return self.iptal(p, "İvmeölçer sustu")
        gercek = p.esc_fwd and p.out_t < -0.02
        if self.fren is None:
            if gercek and p.inp["t"] <= -TAM_FREN:
                if p.esp.t - self._once[0] > GEC_S:          # asistan ya da yarım fren aracı çoktan yavaşlattı
                    self.yazi = "Fren yavaş başladı, yeniden hızlan ve kolu bir anda çek"
                    return
                if self._once[1] < V_EN_AZ:
                    if self._once[1] > 0.3:
                        self.yazi = "Biraz daha hızlı git, sonra frenle"
                    return
                self.fren = Fren(*self._once, statistics.median(a for a, _ in self.dinlenme))
                self.fren.ekle(p.esp.t, ws, ax, True)
            elif not gercek:
                self._once = (p.esp.t, ws)
            return
        if not self.fren.ekle(p.esp.t, ws, ax, gercek, not p.esc_fwd and p.out_t < -0.02):
            return
        (s, neden), self.fren, self._once = self.fren.sonuc(), None, (p.esp.t, ws)
        if s is None:
            self.yazi, self.supheli = neden + ", yeniden dene", self.supheli or neden == UYUSMADI
            return
        self.ornek.append(s)
        self.son_t, self.yazi = now, YAZI["fren"]
        if len(self.ornek) >= N:
            self._tutus_bitir(p)

    def _tutus_bitir(self, p):
        kayan = [s["a"] for s in self.ornek if s["kaydi"]]
        kaydi = len(kayan) >= 2
        a = kayan if kaydi else [s["a"] for s in self.ornek]
        deger = statistics.median(a)
        bel = max(DALIS + abs(math.sin(math.radians(self._egim() or 0.0))) * G, (max(a) - min(a)) / 2)
        firm = {k: min(self.cfg["assist"]["firm_mps2"], p.karakter.t[k]["asistan"].get("firm_mps2", 99.0)) for k in ("normal", "hali", "kaygan")}
        # Bir frende bile teker kaydıysa teker hızından çıkan ESC fren değeri olduğundan iyi görünür: araca yazılmaz
        self._bitir(p, {"deger": round(deger, 1), "bel": round(bel + 0.049, 1), "kaydi": kaydi, "oneri": oner(deger - bel, kaydi, firm),
                        "cok_kaygan": kaydi and deger - bel < firm["kaygan"], "araca": None if kayan or self.supheli else self._olculen})

    def _bitir(self, p, s):
        no = max([x.get("no", 0) for x in self.gecmis] + [0]) + 1
        tur, secili = self.tur, p.karakter.secili
        self.iptal(p)
        self.durum = "bitti"
        self.sonuc = {"no": no, "tur": tur, "birim": BIRIM[tur], "saat": int(self.duvar()), "karakter": secili, **s}
        self.gecmis = (self.gecmis + [self.sonuc])[-GECMIS:]
        self._sakla()
        log.info("Zemin ölçümü bitti: %s", self.sonuc)

    # ---- durum ----
    def ozet(self):
        """Sürüş ekranındaki şerit (telemetri)."""
        return {"durum": self.durum, "tur": self.tur, "yazi": self.yazi, "n": min(len(self.ornek), N), "gerek": N}

    def liste(self, tur, p, now):
        tur = tur if tur in TUR else "fren"
        return {"tur": tur, "kosul": self.kosullar(tur, p, now), **{k: v for k, v in self.ozet().items() if k != "tur"}, "olculen": self.tur,
                "sonuc": self.sonuc if self.durum == "bitti" else None, "secili": p.karakter.secili, "gecmis": [x for x in reversed(self.gecmis) if x["tur"] == tur],
                "geri": bool(self.silinen), "yazilir": self.kaydet is not None}
