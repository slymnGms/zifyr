# -*- coding: utf-8 -*-
"""Ön kameranın gözü (../nesne-tanima.md): yolda ve kenarda ne var. Tanımayı nesne.py yapar, burası izler, ayırır, kaydeder.

İki ayrı anahtar, ikisi de araçta saklanır:
  tanima  görülen kişi, hayvan, araç, bisiklet ve top ekranda çerçevelenir, kayda etiket olarak geçer. Görüntü kaydedilmez.
  tavan   kişi ya da hayvan görülünce ileri gaz tavanı Hız 1'e iner, TEMIZ_S saniye görünmeyince yumuşakça açılır. Kapalı başlar.

GÜVENLİK SENSÖRÜ DEĞİLDİR: görmediği şey orada olabilir. Yalnız gazın üst sınırını indirir ve engelin yanından geçmeyi (kacis.py) durdurur: frene basmaz,
gazı artırmaz, asistana ve sensörlere dokunmaz. Asistan kısılmamış sınırı görür (Pilot.tick), yoksa hâlâ hızlı giden araçta geç frenlerdi.
Görüntüden metre çıkarılmaz: uzaklık yalnız ön park sensörü ölçtüyse yazılır. Merceğin yeri ve direksiyon yalnız "yolda mı, kenarda mı" sorusu içindir."""
import collections
import logging
import math
import threading
import time

import kalici
import yerler
from arka_goz import Izler
from nesne import MODEL, Ortak

log = logging.getLogger("zifyr")
CANLI = ("kisi", "hayvan")
GECMEZ, GECMEZ_S = (*CANLI, "arac", "bisiklet"), 3.0     # kendi yürüyebilen bir şey görülürse engelin yanından geçilmez; kaçan karelerde bu kadar sn hatırlanır
AD = {"kisi": "kişi", "hayvan": "hayvan", "arac": "araç", "bisiklet": "bisiklet", "top": "top"}
EN_COK = 3
UNUT_S, UNUT_EN = 1.2, 2.8               # tek kaçan karede çerçeve sönmesin: iki kare aralığı kadar, bu sınırlar içinde (yavaş işlemcide kare seyrekleşir)
EMIN = 2                                 # iki karede görülmeyen şey ne çizilir ne sayılır: tek karelik yanlışlar elenir
OYNA = 0.015                             # kenarı bundan az oynayan çerçeve yerinde kalır (kare eninin payı)
TEMIZ_S, INIS_S, CIKIS_S = 3.0, 0.4, 2.0
KOR_S = 10.0                             # tanıma susarsa tavan bu kadar daha kalır, sonra açılır: susan kamera aracı yavaşa kilitlemesin
SENSOR_ACI = 35.0                        # park sensörü ekseninin iki yanında bu kadar dereceye kadar duyar
PAY_M = 0.08                             # gövdenin iki yanında yoldan sayılan pay
KISAN = "insan ya da hayvan görüldü"


class Yol:
    """Kutunun yere değdiği kenar, aracın süpüreceği şeridin üstünde mi? Yalnız ayırmak için; buradan çıkan uzaklık ekrana ve kayda yazılmaz."""

    def __init__(self, cfg, mercek, oran):
        g = cfg["geometry"]
        self.L, self.on, self.yari = g["wheelbase_m"], g["front_m"], g["body_half_m"] + PAY_M
        self.h, self.z, e = mercek["y"], mercek["z"] + self.L / 2, math.radians(mercek["egim"])
        self.s, self.c, self.tx = math.sin(e), math.cos(e), math.tan(math.radians(mercek["fov"]) / 2)
        self.ty = self.tx / oran

    def yer(self, u, v):
        """Görüntüdeki nokta (0…1) → arka aksa göre (ileri, sağ), yerde. Ufkun üstü 8 m sayılır."""
        x, y = (2 * u - 1) * self.tx, (2 * v - 1) * self.ty
        t = self.h / max(self.h / 8, self.s + y * self.c)
        return self.z + t * (self.c - y * self.s), t * x

    def yana(self, f, r, egri):
        """Noktanın arka aksın izleyeceği yaydan sağa uzaklığı. egri: 1 / dönüş yarıçapı, + sağa."""
        if abs(egri) < 1e-3:
            return r
        R = 1 / egri
        return R - math.copysign(math.hypot(f, R - r), R)

    def ustunde(self, k, aci):
        x, y, w, h = k
        egri = math.tan(aci) / self.L
        a, b = sorted(self.yana(*self.yer(q, min(1.0, y + h)), egri) for q in (x, x + w))
        return a < self.yari and b > -self.yari


class OnGoz:
    def __init__(self, pilot, cfg, kamera, oran=4 / 3, izleyen=lambda: True, saat=time.monotonic, komut=None, dizin=None):
        self.p, self.cfg, self.kamera, self.izleyen, self.saat = pilot, cfg, kamera, izleyen, saat
        self.oran, self.aci, self.dusuk = oran, math.radians(cfg["geometry"]["max_steer_deg"]), cfg["modes"][0]["limit"]
        self.kayit = kalici.Kalici(dizin or yerler.yol("~/.config/zifyr"), "on-goz", lambda v: {k: v[k] is True for k in ("tanima", "tavan")})
        self.sec_ = dict(self.kayit.veri or {"tanima": True, "tavan": False})
        self.kilit, self.izler, self.oy = threading.Lock(), Izler(UNUT_S), {}
        self.ara = 0.0                                       # iki ön kare arası, yumuşatılmış, sn
        self.canli_t = self.kare_t = -1e9                    # son canlı, son bakılan kare
        self.yuruyen = (-1e9, None)                          # kendi yürüyebilen son şey: (t, tür)
        self.k, self._t, self.kisti = 1.0, None, False       # k: 1 açık, 0 Hız 1'de
        self.son, self.son_t, self.gorunen, self.cizili = [], -1e9, "", {}
        self.yol = Yol(cfg, cfg["konfor"]["cizgi"]["on"], oran)
        ortak = getattr(pilot, "nesne", None)
        self.ortak = ortak or Ortak(cfg, komut)
        self.tanici = self.ortak.ekle(kamera, self.istek, self.gordu, on=True, kendi=ortak is None)

    # ---- işçiyle (onun iş parçacığından) ----
    def istek(self):
        """Tanıma kapalıyken, gizlilikte ya da ne bakan ne süren varken ön kare hiç okunmaz."""
        bak = self.sec_["tanima"] and self.ortak.model and not getattr(self.kamera, "gizli", False) and (self.izleyen() or not self.p.locked)
        return MODEL if bak else 0

    def gordu(self, t, bul):
        if bul is None or getattr(self.kamera, "gizli", False) or not self.sec_["tanima"]:
            return
        with self.kilit:
            if 0 < (ara := t - self.kare_t) < UNUT_EN:
                self.ara += (ara - self.ara) * (0.3 if self.ara else 1.0)
                self.izler.unut = min(UNUT_EN, max(UNUT_S, 2.3 * self.ara))
            self.izler.ver(t, [q for q in bul if q[0] in AD])
            self._tasi(t)
            var = {z["no"]: z for z in self.izler.iz}
            self.oy = {no: q for no, q in self.oy.items() if no in var}
            for no, z in var.items():
                if z["t"] == t:                              # bu karede görüldü
                    self.oy.setdefault(no, collections.Counter())[z["tur"]] += 1
            self.kare_t = t
            if any(z["t"] == t and self._tur(no) in CANLI for no, z in var.items()):
                self.canli_t = t
            if L := [tur for no, z in var.items() if z["t"] == t and (tur := self._tur(no)) in GECMEZ]:
                self.yuruyen = (t, min(L, key=GECMEZ.index))

    def _tasi(self, t):
        """Araç dönerken kutu iki kare arasında örtüşmeyecek kadar kayar: yeni iz, az önce kaybolan aynı türün yakınındaysa onun sürmesidir."""
        for z in [z for z in self.izler.iz if z["no"] not in self.oy and z["t"] == t]:
            uz = lambda e: math.hypot(*(z["k"][i] + z["k"][i + 2] / 2 - e["k"][i] - e["k"][i + 2] / 2 for i in (0, 1)))   # noqa: E731, B023
            e = min((e for e in self.izler.iz if e["t"] < t and e["no"] in self.oy and self.oy[e["no"]].most_common(1)[0][0] == z["tur"]), key=uz, default=None)
            if e and uz(e) < 2 * max(z["k"][2], e["k"][2]) and 0.5 < z["k"][3] / e["k"][3] < 2:
                self.izler.iz.remove(e)
                z["no"] = e["no"]

    def _tur(self, no):
        """İzin en çok oy alan türü; yeterince görülmediyse None. Tür kareden kareye değişse de ekrandaki yazı oynamaz."""
        q = self.oy.get(no)
        return q.most_common(1)[0][0] if q and sum(q.values()) >= EMIN else None

    # ---- gaz tavanı (sürüş döngüsünden, 50 Hz; beklemez) ----
    @property
    def tavan(self):
        return self.sec_["tavan"] and self.sec_["tanima"] and self.ortak.model and not getattr(self.kamera, "gizli", False)

    def sinir(self, limit, now=None):
        """İleri gazın üst sınırı. Yalnız indirir."""
        now = self.saat() if now is None else now
        dt, self._t = 0.0 if self._t is None else max(0.0, min(0.1, now - self._t)), now
        tut = self.tavan and self.kare_t - self.canli_t < TEMIZ_S and now - self.canli_t < KOR_S
        self.k = max(0.0, self.k - dt / INIS_S) if tut else min(1.0, self.k + dt / CIKIS_S)
        out = limit if self.k >= 1.0 or limit <= self.dusuk else self.dusuk + (limit - self.dusuk) * self.k
        self.kisti = out < limit
        return out

    def kisan(self):
        return KISAN if self.kisti else None

    # ---- engelin yanından geçme (kacis.py, sürüş döngüsünden; beklemez) ----
    def gecme(self, now):
        """(bakıyor mu, görülen tür ya da None). Yolda ve kenarda ne varsa sayılır: kenardaki kişi de önüne yürüyebilir. None "yol boş" demek değildir."""
        if not (self.sec_["tanima"] and self.ortak.model) or getattr(self.kamera, "gizli", False):
            return False, None
        t, tur = self.yuruyen
        return now - self.kare_t < UNUT_EN, tur if now - t < GECMEZ_S else None

    # ---- ekran ve kayıt ----
    def _sensor(self, k):
        """Bu kutunun ölçülmüş uzaklığı: nesneye bakan ön sensör, kutunun ayağının düştüğü yere yakın bir yankı aldıysa. Yandaki topun yankısı arkadaki kişiye yazılmaz."""
        ileri, sag = self.yol.yer(k[0] + k[2] / 2, min(1.0, k[1] + k[3]))
        out = []
        for u in self.p.sonar.units.values():
            if u["g"] != "front" or u["st"] != "ok" or u["d"] is None:
                continue
            f, r = ileri - u.get("f", self.yol.on), sag - u.get("r", 0.0)
            m, yan = math.hypot(f, r), abs(math.degrees(math.atan2(r, max(f, 0.01))) - u.get("a", 0.0))
            if yan <= SENSOR_ACI and (k[1] + k[3] > 0.97 or 0.55 * u["d"] - 0.15 <= m <= 1.6 * u["d"] + 0.15):
                out.append(u["d"])
        return min(out, default=None)

    def _bak(self, now):
        with self.kilit:
            iz = [{**z, "tur": tur} for z in self.izler.iz if now - z["t"] <= self.izler.unut and (tur := self._tur(z["no"]))]
        if getattr(self.kamera, "gizli", False) or not self.sec_["tanima"]:
            iz = []
        out, cizili = [], {}
        for z in iz:
            e = self.cizili.get(z["no"])
            k = e if e and max(abs(a - b) for a, b in zip((*e[:2], e[0] + e[2], e[1] + e[3]), (*z["k"][:2], z["k"][0] + z["k"][2], z["k"][1] + z["k"][3]))) < OYNA else z["k"]
            cizili[z["no"]] = k
            out.append({"no": z["no"], "tur": z["tur"], "k": [round(q, 3) for q in k], "yol": self.yol.ustunde(k, self.p.out_s * self.aci), "d": None})
        self.cizili = cizili
        out.sort(key=lambda q: (not q["yol"], q["tur"] not in CANLI, -(q["k"][1] + q["k"][3])))
        yolda = max((q for q in out if q["yol"]), key=lambda q: q["k"][1] + q["k"][3], default=None)
        if yolda and (d := self._sensor(yolda["k"])) is not None:      # yalnız yoldaki en yakın şeye
            yolda["d"] = round(d, 1)
        self.gorunen = ",".join(sorted({f"{q['tur']}:{'yol' if q['yol'] else 'kenar'}" for q in out}))
        return out[:EN_COK]

    def bak(self):
        """Saniyede en çok 10 kez hesaplar. Hata olursa çerçeve çizilmez, sürüş etkilenmez."""
        now = self.saat()
        if now - self.son_t >= 0.1:
            self.son_t = now
            try:
                self.son = self._bak(now)
            except Exception:
                log.warning("Ön göz hesabı durdu", exc_info=True)
                self.son, self.gorunen = [], ""
        return self.son

    def etiket(self):
        """Kayda yazılan: "kisi:yol,top:kenar"; bakılıyor ama bir şey yoksa "", hiç bakılmıyorsa None."""
        self.bak()
        return self.gorunen if self.saat() - self.kare_t < self.izler.unut else None

    def neden(self):
        """Tanıma neden çalışmıyor (yoksa None)."""
        if self.tanici.kamera is None:
            return "Ön kamera yok"
        if getattr(self.kamera, "gizli", False):
            return "Gizlilik açık, kameralar kapalı"
        if self.ortak.neden or not self.ortak.model:
            return self.ortak.neden or "Tanıma modeli kapalı"
        if self.tanici.hata:
            return "Nesne tanıma açılmadı"
        return None if self.saat() - self.kare_t < 3.0 else "Ön kameradan tanıma bekleniyor"

    def ozet(self):
        acik = self.sec_["tanima"]
        return {"tanima": acik, "tavan": self.sec_["tavan"], "n": self.bak() if acik else [], "neden": self.neden() if acik else None, "kisti": self.kisti}

    def mesaj(self, d):
        i, on = d.get("is"), d.get("on")
        if i not in ("tanima", "tavan") or not isinstance(on, bool):
            return {"type": "onGoz", "hata": "İstek anlaşılmadı"}
        self.sec_ = {**self.sec_, i: on, **({"tanima": True} if i == "tavan" and on else {})}
        self.kayit.yaz(self.sec_)
        log.info("Ön göz: tanıma %s, canlı görünce hız tavanı %s", *("açık" if self.sec_[k] else "kapalı" for k in ("tanima", "tavan")))
        return {"type": "onGoz", "hata": None}

    def kapat(self):
        self.tanici.close()
        self.kayit.kapat(1.0)


def kur(app, pilot, cfg, kamera, dizin=None):
    if not pilot.oz["nesne_tanima"]["acik"]:
        return None
    c = pilot.konfor.c["cizgi"]
    g = pilot.on_goz = OnGoz(pilot, {**cfg, "konfor": {"cizgi": c}}, kamera, pilot.konfor.oran, izleyen=lambda: bool(app["clients"]), dizin=dizin)
    oku = pilot.telemetry
    pilot.telemetry = lambda: {**oku(), "onGoz": g.ozet()}

    async def kapat(app):
        g.kapat()
    app.on_cleanup.append(kapat)
    return g
