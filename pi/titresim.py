# -*- coding: utf-8 -*-
"""Titreşimli kumanda (surus-karakteri.md § Titreşim).

Sürüş çevrimi buraya hiç girmez: dongu() ayrı bir görevde pilotun durumunu okur, kola yazan _Yazici ayrı iş parçacığındadır.
Pi'ye bağlı kol evdev kuvvet geri bildirimiyle, telefona bağlı kol tarayıcıda (static/surus-titresim.js) titrer; ikisi de aynı
DESEN'i kullanır, telefona olay telemetriyle gider. Kayma ve çarpma olaylar.py'den, pil kademesi pil_sure.py'den
(pilot.pil) gelir; o modüller yoksa bu titreşimler kapalıdır."""
import asyncio
import collections
import logging
import threading
import time

from isik_ek import HIZ
from karakter import Saklama

try:
    from olaylar import OLAYLAR
except ImportError:                                          # konum / hareket modülü takılı değil
    OLAYLAR = None

log = logging.getLogger("zifyr")

# ad: öncelik (büyük olan keser), en az ara (sn), ekrandaki karşılığı, vuruşlar [güçlü motor, zayıf motor, süre ms, ardından ara ms]
DESEN = {
    "sinyal": {"once": -1, "ara_s": 0.0, "yazi": "Sinyal", "vurus": [[0.0, 0.22, 25, 0]]},      # gerçek sürüş kipi; ötekilerin hepsi keser
    "engel": {"once": 0, "ara_s": 0.0, "yazi": "Engel", "vurus": [[0.0, 0.55, 60, 0]]},
    "kor": {"once": 1, "ara_s": 1.0, "yazi": "Yanında bir şey var", "vurus": [[0.0, 0.7, 120, 90], [0.0, 0.7, 120, 0]]},      # sinyal verilen yan (kor_nokta.py)
    "kayma": {"once": 2, "ara_s": 1.5, "yazi": "Araç kayıyor", "vurus": [[0.0, 0.9, 80, 60], [0.0, 0.9, 80, 60], [0.0, 0.9, 80, 0]]},
    "pil": {"once": 3, "ara_s": 60.0, "yazi": "Batarya zayıf", "vurus": [[0.5, 0.0, 450, 250], [0.5, 0.0, 450, 0]]},
    "koptu": {"once": 4, "ara_s": 5.0, "yazi": "Bağlantı koptu", "vurus": [[0.8, 0.8, 350, 120], [0.8, 0.8, 100, 120], [0.8, 0.8, 350, 0]]},
    "carpma": {"once": 5, "ara_s": 1.0, "yazi": "Çarpma", "vurus": [[1.0, 1.0, 500, 0]]},
}
OLAY = {"carpma": "carpma", "patinaj": "kayma", "savrulma": "kayma"}      # olaylar.py adı → desen
ENGEL_S = (0.12, 0.45, 0.14, 0.70)          # vuruş aralığı = taban + eğim × mesafe (m), en az, en çok
PIL_YAZI = {1: "Batarya azaldı, dönüşe geç", 2: "Batarya bitti, hemen dur"}      # pil_sure.KADEME sırası
SIDDET = (0.0, 0.4, 0.7, 1.0)               # Kapalı, Hafif, Orta, Güçlü


def aralik(d):
    a, b, en_az, en_cok = ENGEL_S
    return max(en_az, min(en_cok, a + b * max(0.0, d)))


class _Yazici(threading.Thread):
    """Kola yazan iş parçacığı. Kendi dosya tanıtıcısını açar; Bluetooth takılırsa yalnız bu iş parçacığı bekler."""

    def __init__(self, yol, bozuldu, evdev=None):
        super().__init__(daemon=True)
        self.yol, self.bozuldu, self._evdev = yol, bozuldu, evdev
        self._c = threading.Condition()
        self._is, self._once, self._dur = None, -1, False

    def cal(self, once, vurus):
        """Beklemez. Daha önemlisi çalıyorsa bu düşer."""
        with self._c:
            if once < self._once:
                return False
            self._is, self._once = vurus, once
            self._c.notify()
        return True

    def kapat(self):
        with self._c:
            self._dur = True
            self._c.notify()

    def _bekle(self, sn):
        """Yeni iş ya da kapanış gelince erken döner."""
        with self._c:
            return self._c.wait_for(lambda: self._dur or self._is is not None, sn)

    def run(self):
        try:
            ev = self._evdev
            if ev is None:
                import evdev as ev
            dev = ev.InputDevice(self.yol)
        except (ImportError, OSError) as exc:
            return self.bozuldu(exc)
        e, ff = ev.ecodes, ev.ff
        try:
            while True:
                with self._c:
                    self._c.wait_for(lambda: self._dur or self._is is not None)
                    if self._dur:
                        return
                    vurus, self._is = self._is, None
                for g, z, ms, ara in vurus:
                    etki = ff.Effect(e.FF_RUMBLE, -1, 0, ff.Trigger(0, 0), ff.Replay(ms, 0),
                                     ff.EffectType(ff_rumble_effect=ff.Rumble(strong_magnitude=int(g * 0xFFFF), weak_magnitude=int(z * 0xFFFF))))
                    no = dev.upload_effect(etki)
                    try:
                        dev.write(e.EV_FF, no, 1)
                        kes = self._bekle(ms / 1000)
                    finally:
                        dev.erase_effect(no)                 # çalan etkiyi de durdurur
                    if kes or (ara and self._bekle(ara / 1000)):
                        break
                with self._c:
                    if self._is is None:
                        self._once = -1
        except OSError as exc:
            self.bozuldu(exc)
        finally:
            dev.close()


class Titresim:
    def __init__(self, cfg, olaylar=OLAYLAR):
        self.siddet = 2                                      # SIDDET sırası
        self.dosya = None
        self.olay_var = olaylar is not None
        self.kol, self._yazici, self._evdev = "yok", None, None      # kol: yok | var | desteksiz
        self._gelen = collections.deque(maxlen=20)
        self._son = {}                                       # ad → son çalındığı an
        self.sira, self.olay = 0, None                       # telefona giden son olay
        self.engel, self.engel_d, self._engel_t = None, None, -9e9
        self.kaynak = None                                   # en son hangi kumanda sürdü: ws | pad
        self._pil, self._bagli_t, self._sinyal_n = 0, None, None
        if olaylar is not None:
            olaylar.abone(self._dinle)

    def _dinle(self, o):
        if o["ad"] in OLAY and o["evre"] != "bitti":         # yayınlayanın (sürüş çevriminin) içinde: yalnız sıraya koy
            self._gelen.append(OLAY[o["ad"]])

    def dosya_ac(self, yol):
        self.dosya = Saklama(yol)
        n = self.dosya.oku().get("siddet")
        if type(n) is int and 0 <= n < len(SIDDET):
            self.siddet = n

    def ayarla(self, n):
        if type(n) is not int or not 0 <= n < len(SIDDET):
            return False
        self.siddet = n
        if self.dosya:
            self.dosya.yaz({"siddet": n})
        return True

    # ---- Pi'ye bağlı kol ----
    def takildi(self, dev, e):
        self.cikti()
        if e.FF_RUMBLE not in dev.capabilities().get(e.EV_FF, []):
            self.kol = "desteksiz"
            return
        self.kol = "var"
        y = self._yazici = _Yazici(dev.path, lambda exc: self._bozuldu(y, exc), self._evdev)
        y.start()

    def cikti(self):
        if self._yazici:
            self._yazici.kapat()
        self._yazici, self.kol = None, "yok"

    def _bozuldu(self, y, exc):
        if y is self._yazici:
            log.info("Kolun titreşimi kullanılamıyor: %s", exc)
            self._yazici, self.kol = None, "desteksiz"

    def _cal(self, ad):
        k, d = SIDDET[self.siddet], DESEN[ad]
        if self._yazici and k:
            self._yazici.cal(d["once"], [[g * k, z * k, ms, ara] for g, z, ms, ara in d["vurus"]])

    # ---- olaylar ----
    def bildir(self, ad, now, dene=False, yazi=None):
        if not dene and now - self._son.get(ad, -9e9) < DESEN[ad]["ara_s"]:
            return False
        if not dene:
            self._son[ad] = now
        self.sira += 1
        self.olay = {"sira": self.sira, "ad": ad, "yazi": yazi or DESEN[ad]["yazi"], "dene": dene}
        if dene or self.kaynak == "pad":                     # masada duran kol titremesin
            self._cal(ad)
        return True

    def adim(self, now, p):
        self.kaynak = p.source or self.kaynak
        while self._gelen:
            self.bildir(self._gelen.popleft(), now)
        pil = getattr(getattr(p, "pil", None), "i", None) or 0
        if pil > self._pil:
            if pil == 2:
                self._son.pop("pil", None)                   # ağırlaşınca hemen yeniden haber ver
            self.bildir("pil", now, yazi=PIL_YAZI[pil])
        self._pil = pil
        # Araç içi bağlantı: kartlar en az 2 sn sağlam çalıştıktan sonra susarsa (açılışta zaten susuyorlar)
        kopuk = any(n.endswith(" yok") or " yok (" in n for n in p.zone_hold)
        if kopuk and self._bagli_t is not None and now - self._bagli_t > 2.0:
            self.bildir("koptu", now)
        self._bagli_t = None if kopuk or p.zones is None else self._bagli_t or now
        k = getattr(p, "konfor", None)
        n = int((now - k.elle.t0) * HIZ) if k and k.elle.yon and k.gercek["ses"] else None      # her yanışta bir vuruş
        if n is not None and n != self._sinyal_n and self.kaynak == "pad":
            self._cal("sinyal")
        self._sinyal_n = n
        pa = p.pa
        yakin = pa.stage in ("slow", "brake", "stop") and pa.d is not None and abs(p.v) > 0.08 and not p.locked
        self.engel_d = max(0.0, pa.d) if yakin else None
        self.engel = aralik(pa.d) if yakin else None
        if yakin and self.kaynak == "pad" and now - self._engel_t >= self.engel:
            self._engel_t = now
            self._cal("engel")

    async def dongu(self, p):
        while True:
            await asyncio.sleep(0.05)
            try:
                self.adim(time.monotonic(), p)
            except Exception:
                log.exception("Titreşim durdu, sürüş sürüyor")
                self.engel = self.engel_d = None
                return

    def ozet(self):
        return {"siddet": self.siddet, "kol": self.kol, "olay": self.olay, "kaynak": self.kaynak,
                "engel": None if self.engel is None else round(self.engel, 2),
                "engelCm": None if self.engel_d is None else round(self.engel_d * 100)}
