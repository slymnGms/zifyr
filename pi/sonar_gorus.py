# -*- coding: utf-8 -*-
"""Sonar görüşü (../operasyon.md): ekranda kamera görüntüsü kapanır, dünya yalnız mesafe sensörlerinin noktalarıyla çizilir.

Sürücü aracı görmeden süreceği için kurallar sıkıdır ve hepsi burada denetlenir, ekranda değil:
  * Yalnız duran araçta, bütün park sensörleri ölçerken ve asistan açıkken başlar.
  * Açık kaldıkça gaz Hız 1 sınırını aşmaz (Pilot._garaj_nedeni), asistan kapatılamaz (Pilot.toggle).
  * Tek bir sensör, teker hızı ya da asistan giderse kip kapanır (ekran kameraya döner) ve araç frenle durur. Gaz bırakılmadan yeniden gitmez.
  * Buradaki bir hata da sensör susması sayılır.
Kip hiçbir sınırı yükseltmez, direksiyona dokunmaz. Nokta haritası ve görülen boş yer yalnız çizim içindir; aracı durduran şey yine asistandır."""
import logging
import math
import time

from kip_ortak import Olcer

log = logging.getLogger("zifyr")

ATLA_S = 0.3                             # "skip": kart o turda ölçmedi. Öbür arızalar (kopuk, arızalı, panel yok) o anda sayılır
FREN, DUR_S = 0.25, 4.0                  # duruş: misafirin yumuşak duruşuyla aynı fren, en çok bu kadar
OMUR_S, UZAK_M, KARE_M, EN_COK, ARA_S = 20.0, 4.0, 0.06, 140, 0.1      # nokta bu kadar yaşar; aynı 6 cm'lik kareye düşen yenisi eskisinin yerine geçer
GOZ_M, YON_SAY, MERKEZ_F, ISIN = 0.08, 72, 0.17, [0.09 * i for i in range(-4, 5)]      # boş yer: kare boyu, yön sayısı, bakışın başladığı yer (gövde ortası), demetten örnek ışınlar (rad; menzil ucunda araları iki kareyi geçmez)
KIT_KAPATIR = "Takılı kit park sensörlerini kapatıyor"


class SonarGorus:
    def __init__(self, pilot, cfg, saat=None):
        self.p, self.saat = pilot, saat or time.monotonic
        e, g = cfg["esp32"], cfg["geometry"]
        self._olcer = lambda: Olcer(math.pi * e["wheel_d_m"] / e["pulses_per_rev"], g["wheelbase_m"], math.radians(g["max_steer_deg"]))
        self.acik, self.neden, self.sira = False, None, 0    # sira: her kapanışta artar, ekran nedeni bir kez gösterir
        self.olcer, self.nokta, self.goz, self.bos = None, {}, {}, []
        self.menzil = cfg["park_sensors"]["range_m"]
        self.govde = (g["front_m"] + 0.06, -g["rear_m"] - 0.06, g["body_half_m"] + 0.06)
        self._atla, self._nokta_t, self.dur_t = {}, -1e9, None
        yr = pilot.yardim
        gaz, adim = yr.gaz, yr.adim
        yr.gaz = lambda out, p: self._gaz(gaz(out, p), p)

        def a(now, dt, p):
            adim(now, dt, p)
            self.adim(self.saat(), dt)
        yr.adim = a

    # ---- koşullar ----
    def susan(self, now):
        """Ölçmeyen park sensörleri. Yan sensörler de sayılır: sürücü yanını da yalnız onlardan görür."""
        s, out = self.p.sonar, []
        for u in s.units.values():
            if u["st"] == "skip":
                if now - self._atla.setdefault(u["id"], now) > ATLA_S:
                    out.append(u["id"])
                continue
            self._atla.pop(u["id"], None)
            if u["st"] in s.UNKNOWN:
                out.append(u["id"])
        return out

    def _suregen(self, now):
        """Kip açıkken de geçerli koşullar: ilk bozulan ya da None."""
        p = self.p
        if not p.assist:
            return "Sürüş asistanı kapalı"
        if not p.sonar.available:
            return "Park sensörleri bağlı değil"
        if any(u["st"] == "kit" for u in p.sonar.units.values()):
            return KIT_KAPATIR
        if u := self.susan(now):
            return f"Park sensörü ölçmüyor: {', '.join(u)}"
        if p.esp is None or p.esp.wheel_speed() is None or p.kayip.kopuk:
            return "Tekerlek hız sensörü ölçmüyor"
        return None

    def engel(self, now):
        """Açılamama nedeni ya da None."""
        p = self.p
        if not p.oz["sonar_gorusu"]["acik"]:
            return "Bu araçta yok"
        if p.ilk:
            return "İlk deneme kipi açık"
        if p.yetki and p.yetki.misafir():
            return "Araç misafirde"
        if p.isaret and p.isaret.aktif:
            return f"Önce şunu bitir: {p.isaret.aktif.ad}"
        if n := self._suregen(now):
            return n
        if abs(p.v) > 0.05 or abs(p.inp["t"]) > 0.02:
            return "Önce aracı durdur"
        return None

    # ---- aç / kapat ----
    def ac(self):
        if self.acik:
            return None
        if n := self.engel(self.saat()):
            return n
        self.olcer, self.nokta, self.neden, self.dur_t = self._olcer(), {}, None, None
        self.goz, self.bos = {}, []
        self.acik = True
        log.warning("Sonar görüşü AÇIK")
        return None

    def kapat(self, neden=None, dur=False):
        """dur: sensör sustu, araç frenle dursun. Her kapanışta gaz önce bırakılmalı: Hız 1 sınırı kalkınca basılı gazla fırlamasın."""
        if not self.acik:
            return
        self.acik, self.neden, self.nokta, self.goz, self.bos = False, neden, {}, {}, []
        self.sira += 1
        p = self.p
        p.birak = True
        if dur:
            self.dur_t = self.saat()
            p.notice = ("Sonar görüşü kapandı, araç duruyor. Kamera geri geldi", time.monotonic())
        log.warning("Sonar görüşü kapandı: %s", neden or "telefondan")

    # ---- sürüş döngüsü ----
    def adim(self, now, dt):
        if not self.acik:
            return
        try:
            if n := self._suregen(now):
                return self.kapat(n, dur=True)
            if self.p.power.dark or self.p.nobet and self.p.nobet.acik:
                return self.kapat("Araç kapandı")
            self.olcer.adim(now, dt, self.p)
            if now - self._nokta_t >= ARA_S:
                self._nokta_t = now
                self._topla(now)
        except Exception:
            log.exception("Sonar görüşü hata verdi")
            self.kapat("Sonar görüşü hata verdi", dur=True)

    def _topla(self, now):
        """Yankıları aracın yerel çerçevesine yazar. Önde ve arkada yer asistanın kestirimindendir (PathAssist.locate), yanda sensörün ekseni."""
        p, o = self.p, self.olcer
        U = list(p.sonar.units.values())
        q = [(a["x"], a["y"], a["kind"] != "axis") for a in p.pa.locate(U, 1)] + [(-a["x"], a["y"], a["kind"] != "axis") for a in p.pa.locate(U, -1)]
        for u in U:
            if u["g"] not in ("front", "rear") and u["st"] == "ok":
                t = math.radians(u["a"])
                q.append((u["f"] + u["d"] * math.cos(t), u["r"] + u["d"] * math.sin(t), False))
        c, s = math.cos(o.th), math.sin(o.th)
        for f, r, kesin in q:
            x, y = o.x + f * c - r * s, o.y + f * s + r * c
            self.nokta[round(x / KARE_M), round(y / KARE_M)] = (now, x, y, kesin)
        kal = [(k, n) for k, n in self.nokta.items() if now - n[0] < OMUR_S and math.hypot(n[1] - o.x, n[2] - o.y) < UZAK_M]
        self.nokta = dict(sorted(kal, key=lambda n: n[1][0])[-EN_COK:])
        self._bak(now, U, o, c, s)

    def _bak(self, now, U, o, c, s):
        """Görülen boş yer: ışının engele kadar geçtiği kareler 20 sn boş sayılır. Ekrana 72 yönde "buraya kadar boş" (cm) gider; 0: o yönü görmedik."""
        G = self.goz
        for u in U:
            d = u["d"] if u["st"] == "ok" else self.menzil if u["st"] == "clear" else 0.0
            if d < 0.1:
                continue
            x, y, a = o.x + u["f"] * c - u["r"] * s, o.y + u["f"] * s + u["r"] * c, o.th + math.radians(u["a"])
            for q in ISIN:
                p, r, k = math.cos(a + q) / GOZ_M, math.sin(a + q) / GOZ_M, 0.04
                while k < d - 0.06:
                    G[round(x / GOZ_M + k * p), round(y / GOZ_M + k * r)] = now
                    k += 0.075
        for n in [k for k, t in G.items() if now - t >= OMUR_S]:
            del G[n]
        for n in self.nokta.values():                                  # yeni görülen engel, eskiden boş görülen kareyi kapatır
            k = round(n[1] / GOZ_M), round(n[2] / GOZ_M)
            if G.get(k, now) < n[0]:
                del G[k]
        on, arka, yan = self.govde
        x0, y0, bos = o.x + MERKEZ_F * c, o.y + MERKEZ_F * s, []
        for i in range(YON_SAY):
            a = i * 2 * math.pi / YON_SAY
            p, r, k, en = math.cos(a), math.sin(a), 0.16, 0.0
            P, R, bosluk = math.cos(o.th + a), math.sin(o.th + a), 0
            while k < UZAK_M:
                if (round((x0 + k * P) / GOZ_M), round((y0 + k * R) / GOZ_M)) in G:
                    en, bosluk = k, 0
                elif not (arka < MERKEZ_F + k * p < on and abs(k * r) < yan):
                    bosluk += 1
                    if bosluk > 1:                                      # tek karelik delik yuvarlama hatasıdır
                        break
                k += GOZ_M
            bos.append(round(en * 100))
        self.bos = bos

    def _gaz(self, out, p):
        """Yalnız sensör sustuktan sonraki duruş. Gaz zaten kesiktir (birak); bu, kendi yavaşlamasına freni ekler."""
        if self.dur_t is None:
            return out
        if abs(p.v) < 0.05 or self.saat() - self.dur_t > DUR_S:
            self.dur_t = None
            return out
        if not p.esc_fwd:
            return 0.0
        return min(out, -FREN if p.v > 0.05 and not p.ariza and "esc_brake_mps2" not in p.olculmemis else 0.0)

    # ---- telefon ----
    def mesaj(self, d):
        i = d.get("is")
        if i == "ac":
            h = self.ac()
        elif i == "kapat":
            h = self.kapat("Telefondan kapatıldı")
        else:
            h = "İstek anlaşılmadı"
        return {"type": "sonar", "hata": h}

    def ozet(self):
        """nokta: [ileri m, sağ m, yaş sn, kesin mi]; başlangıcı arka aks. bos: 72 yönde görülen boş yer, cm (_bak)."""
        now = self.saat()
        d = {"acik": self.acik, "neden": self.neden, "sira": self.sira, "engel": None if self.acik else self.engel(now), "duruyor": self.dur_t is not None}
        if self.acik:
            o, c, s = self.olcer, math.cos(self.olcer.th), math.sin(self.olcer.th)
            d["nokta"] = [[round((x - o.x) * c + (y - o.y) * s, 2), round((y - o.y) * c - (x - o.x) * s, 2), round(now - t, 1), int(k)] for t, x, y, k in self.nokta.values()]
            d["bos"] = self.bos
        return d


def kur(app, pilot, cfg):
    if not pilot.oz["sonar_gorusu"]["acik"]:
        return None
    g = pilot.sonar_gorus = SonarGorus(pilot, cfg)
    oku = pilot.telemetry
    pilot.telemetry = lambda: {**oku(), "sonarGorus": g.ozet()}
    return g
