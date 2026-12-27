# -*- coding: utf-8 -*-
"""Zifyr bakım: aralıklı işler, geçmiş, bakım modu ve sınamalar. Belge: bakim.md. HTTP uçları: bakim_web.py.

Bakım modu yeni bir kilit EKLER (Pilot.service: gaz çıkışı tam nötr), var olan hiçbir kilidi kaldırmaz. Moddan çıkınca gaz, tetik bir kez
bırakılana kadar kapalı kalır. Mod yalnız bellektedir: yeniden başlayan araç normal açılır."""
import csv
import io
import logging
import os
import time
from pathlib import Path

from acilis import Acilis
from arac import alt_klasor
from ayar import BIRIM, Ayarlar, AyarHatasi, direksiyon_ters, direksiyon_us, isleri_oku
from kalici import Kalici
from ozellik import acik
from kullanim import Kullanim, Saat

log = logging.getLogger("zifyr")
HERE = Path(__file__).resolve().parent
GECMIS_EN_COK = 500
YEDEK_TUR, YEDEK_SURUM = "zifyr-ayar-yedegi", 1
FX_KAPALI, FX_SINA, LED_FX_ID = 0, 5, 0x318                  # bolge/src/efekt.h FxType; protokol.h ID_LED_FX
BOLGE = {"F": (1, "Ön"), "M": (2, "Orta"), "R": (3, "Arka")}
SERVO = {"fin": "Yüzgeçler", "airbrake": "Hava freni", "shield": "Burun kalkanı", "charge_flap": "Şarj kapağı"}
SERVO_OPS = {"fin": "yuzgec_servo", "airbrake": "hava_freni", "shield": "kalkan", "charge_flap": "sarj_kapak_servo"}
KONTROL_S = ((0.6, 0.2), (1.2, -0.2), (1.8, 0.0))            # küçük direksiyon sınaması: (şu ana kadar sn, komut)


class Hata(Exception):
    """Kullanıcıya gösterilecek ret."""

    def __init__(self, metin, kod=409):
        super().__init__(metin)
        self.metin, self.kod = metin, kod


def _tr(n, k=1):
    m = f"{n:.{k}f}".replace(".", ",")
    return m[:-2] if m.endswith(",0") else m


class Takip:
    """Bakım işleri ve geçmişi. Yapılan iş o anki sayaçlarla yazılır; geri alınan kayıt silinmez, işaretlenir ve taban bir öncekine döner."""

    def __init__(self, ayar, kullanim, dizin):
        self.b, self.k = ayar, kullanim
        self.kayit = Kalici(dizin, "bakim", self._denetle)
        self.gecmis = self.kayit.veri or []

    @staticmethod
    def _denetle(v):
        out = []
        for x in v["gecmis"]:
            g = x["geri"]
            out.append({"no": int(x["no"]), "is": str(x["is"]), "ad": str(x["ad"]), "zaman": None if x["zaman"] is None else float(x["zaman"]),
                        "geri": None if g is None else float(g), **{b: float(x[b]) for b in ("km", "saat", "cevrim")},
                        "olculen": [b for b in x["olculen"] if b in BIRIM]})
        return out

    def _yaz(self):
        if len(self.gecmis) > GECMIS_EN_COK:                 # eskiler gider, ama her işin son geçerli kaydı kalır
            son = {x["is"]: x["no"] for x in self.gecmis if x["geri"] is None}
            fazla = len(self.gecmis) - GECMIS_EN_COK
            self.gecmis = [x for i, x in enumerate(self.gecmis) if i >= fazla or son.get(x["is"]) == x["no"]]
        self.kayit.yaz({"gecmis": self.gecmis})

    def son(self, is_id):
        return next((x for x in reversed(self.gecmis) if x["is"] == is_id and x["geri"] is None), None)

    def yapildi(self, is_id):
        i = next((x for x in self.b["isler"] if x["id"] == is_id), None)
        if i is None:
            raise Hata("Böyle bir bakım işi yok.", 404)
        x = {"no": 1 + max((g["no"] for g in self.gecmis), default=0), "is": i["id"], "ad": i["ad"], "zaman": self.k.saat.simdi(), "geri": None,
             **self.k.ham(), "olculen": [b for b, v in self.k.olculen().items() if v]}
        self.gecmis.append(x)
        self._yaz()
        return x

    def geri_al(self, no):
        x = next((g for g in self.gecmis if g["no"] == no), None)
        if x is None:
            raise Hata("Bu kayıt geçmişte yok.", 404)
        if x["geri"] is not None:
            raise Hata("Bu kayıt zaten geri alınmış.")
        x["geri"] = self.k.saat.simdi() or 0.0
        self._yaz()
        return x

    def isler(self):
        ham, olculen, simdi, out = self.k.ham(), self.k.olculen(), self.k.saat.simdi(), []
        for i in self.b["isler"]:
            son, boyut = self.son(i["id"]), []
            for b, aralik in i["aralik"].items():
                if b == "gun":
                    t0 = son["zaman"] if son else self.k.d["ilk_saat"]
                    gecen = None if simdi is None or t0 is None else max(0.0, (simdi - t0) / 86400)
                else:
                    gecen = max(0.0, ham[b] - (son[b] if son else 0.0)) if olculen[b] else None
                boyut.append({"b": b, "birim": BIRIM[b][0], "aralik": aralik, "gecen": None if gecen is None else round(gecen, 2),
                              "oran": None if gecen is None else round(gecen / aralik, 3)})
            var_ = [x for x in boyut if x["oran"] is not None]
            en = max(var_, key=lambda x: x["oran"]) if var_ else None
            if en is None:
                durum, yazi = "olculmez", "Ölçülmüyor"
            else:
                kalan = en["aralik"] - en["gecen"]
                hane = 0 if en["b"] in ("gun", "cevrim") and abs(kalan) >= 1 else 1
                durum = "geldi" if en["oran"] >= 1 else "yakin" if en["oran"] >= self.b["yaklasma"] else "tamam"
                yazi = f"{_tr(kalan, hane)} {en['birim']} kaldı" if durum != "geldi" else "Zamanı geldi" if -kalan < 0.05 else f"{_tr(-kalan, hane)} {en['birim']} geçti"
            olcusuz = [x["birim"] for x in boyut if x["oran"] is None]
            out.append({"id": i["id"], "ad": i["ad"], "nasil": i["nasil"], "durum": durum, "yazi": yazi, "oran": en["oran"] if en else None, "boyut": boyut,
                        "olcusuz": olcusuz if en else [], "son": son and {"no": son["no"], "zaman": son["zaman"], "km": round(son["km"], 1) if "km" in son["olculen"] else None}})
        return out

    def ozet(self):
        """Tanılama'daki tek satır; yaklaşan yoksa None."""
        y = sorted((x for x in self.isler() if x["durum"] in ("yakin", "geldi")), key=lambda x: -x["oran"])
        return {"ad": y[0]["ad"], "yazi": y[0]["yazi"], "geldi": y[0]["durum"] == "geldi", "diger": len(y) - 1} if y else None

    def csv(self):
        f = io.StringIO()
        w = csv.writer(f, delimiter=";", lineterminator="\r\n")
        w.writerow(["No", "Tarih", "İş", "Toplam km", "Sürüş saati", "Pil çevrimi", "Durum"])
        gun = lambda t: "" if not t else time.strftime("%Y-%m-%d %H:%M", time.localtime(t))     # noqa: E731
        for x in self.gecmis:
            ad = x["ad"] if x["ad"][:1] not in "=+-@\t\r" else "'" + x["ad"]                     # tablo programı formül sanmasın
            w.writerow([x["no"], gun(x["zaman"]) or "tarih bilinmiyor", ad,
                        *[_tr(x[b], 2) if b in x["olculen"] else "ölçülmedi" for b in ("km", "saat", "cevrim")],
                        "yapıldı" if x["geri"] is None else f"geri alındı {gun(x['geri'])}".strip()])
        return "\ufeff" + f.getvalue()


class Bakim:
    """Sunucunun gördüğü tek nesne. Kurucu donanımdan ÖNCE çağrılır (ayarlar cfg'ye işlensin), bagla() sonra."""

    def __init__(self, cfg, sim, teker=True, dizin=None, saat=None):
        self.cfg, self.sim = cfg, sim
        self.b = isleri_oku(cfg)
        verilen, ortam = dizin or self.b.get("dizin"), os.environ.get("ZIFYR_VERI")
        if sim and ortam and not verilen:                    # benzetimde her araç kendi klasöründe sayar (klasör araç adını zaten içerir)
            dizin = Path(ortam).expanduser()
        else:
            dizin = Path(verilen or HERE / ("veri-benzetim" if sim else "veri")).expanduser() / alt_klasor(cfg)
        self.saat = saat or Saat()
        self.ayar = Ayarlar(cfg, self.b["isler"], dizin, teker)
        self.kullanim = Kullanim(dizin, cfg["battery_mah"], self.saat)
        self.takip = Takip(self.b, self.kullanim, dizin)
        self.pilot = self.acilis = self.sinama = None
        self.son_sinama = None
        self._tel, self._tel_at = {}, None

    def bagla(self, pilot, kameralar=(), kumanda_acik=True, donanim_yok=False):
        self.pilot, pilot.bakim = pilot, self
        self.kullanim.say = not donanim_yok
        self.acilis = Acilis(pilot, self.kullanim, kameralar, kumanda_acik, self.sim, donanim_yok)
        self._cap = self.cfg["esp32"]["wheel_d_m"]
        self.ayar.kanca = self._canli

    def _canli(self):
        """Teker çevresi değişti: toplam yol sıçramasın, yalnız bundan sonraki darbeler yeni çevreyle sayılsın."""
        yeni, eski, esp = self.cfg["esp32"]["wheel_d_m"], self._cap, self.pilot.esp
        if yeni == eski or esp is None:
            return
        self._cap = yeni
        oran = yeni / eski
        if hasattr(esp, "hall"):                             # BoardNav
            esp.hall.step *= oran
            esp.hall.n /= oran
        elif hasattr(esp, "n_total"):                        # BridgeNav
            with esp.lock:
                esp.step *= oran
                esp.n_total /= oran

    # ---- 10 Hz görev ----
    def tik(self, now):
        self.kullanim.tik(self.pilot, now)
        self.acilis.tik(now)
        s = self.sinama
        if s and (now >= s["bitis"] or not self.pilot.service or (s["ne"] == "direksiyon" and self._dir_engel())):
            self.sina_dur()
        if self._tel_at is None or now - self._tel_at >= 1:
            self._tel_at = now
            self._tel = {"bakim": self.takip.ozet(), "kullanim": {k: v for k, v in self.kullanim.ozet().items() if k in ("km", "yolKm", "teker")}}

    def telemetri(self):
        return {"acilis": self.acilis.sonuc, **self._tel}

    def kapat(self):
        if self.sinama:
            self.sina_dur()
        self.ayar.kayit.kapat()
        self.takip.kayit.kapat()
        return self.kullanim.kapat()

    # ---- bakım modu ----
    def mod(self, on):
        p = self.pilot
        if on == p.service:
            return
        if on and (abs(p.v) > 0.05 or abs(p.out_t) > 0.02):
            raise Hata("Araç hareket ediyor. Durunca bakım modunu aç.")
        if not on:
            self.sina_dur()
            self.ayar.bekleyen = None
        p.toggle("service")

    def _modda(self):
        if not self.pilot.service:
            raise Hata("Önce bakım modunu aç.")

    # ---- sınama ----
    def _dir_engel(self):
        p = self.pilot
        if p.locked or not p.power.drive_ok:
            return "Direksiyon çıkışı kapalı. Sürüş ekranında START’ı basılı tut, sonra yeniden dene."
        if p.zones is not None and not p.zones.drive_enabled():
            return "Ana kart sürüş çıkışını açmadı. Kart bağlantısına ve şarj fişine bak."
        return None

    def sina(self, ne, d, now=None):
        self._modda()
        self.sina_dur()
        p, now = self.pilot, time.monotonic() if now is None else now
        s = {"ne": ne, "t0": now}
        if ne in ("direksiyon", "aday"):
            if self.cfg["drive"] != "car":
                raise Hata("Bu yapıda direksiyon servosu yok.")
            if engel := self._dir_engel():
                raise Hata(engel)
            if ne == "direksiyon":                           # açılış kontrolünün isteğe bağlı küçük hareketi
                s.update(ad="Direksiyon", bitis=now + KONTROL_S[-1][0])
            else:                                            # kaydedilmemiş değeri tekerde göster
                yon = d.get("yon")
                if yon not in ("sol", "orta", "sag"):
                    raise Hata("Yön sol, orta ya da sağ olmalı.", 400)
                ver = d.get("degerler") or {}
                if not isinstance(ver, dict) or any(not str(k).startswith("direksiyon.") for k in ver):
                    raise Hata("Yalnız direksiyon ayarı denenir.", 400)
                self.ayar.dogrula(ver)
                al = {k: ver.get(f"direksiyon.{k}", self.ayar.deger(f"direksiyon.{k}")) for k in ("orta", "sol", "sag")}
                us = direksiyon_us(self.cfg, {"sol": -1.0, "orta": 0.0, "sag": 1.0}[yon], **al)
                s.update(ne="direksiyon", ad="Direksiyon " + {"sol": "sol uç", "orta": "orta", "sag": "sağ uç"}[yon], us=us, bitis=now + 4)
        elif ne == "isik":
            z, b = p.zones, d.get("bolge")
            if b not in BOLGE:
                raise Hata("Bölge ön, orta ya da arka olmalı.", 400)
            if z is None:
                raise Hata("Işık sınaması bölge kartlarıyla çalışır; araç profilinde leds.transport \"can\" değil.")
            if not (z.isik_var or z.sade and b == "M"):
                raise Hata("Bu araçta ışık yok.")
            if not z.z[b]["online"]:
                raise Hata(f"{BOLGE[b][1]} bölge kartı yanıt vermiyor.")
            self._isik(b, FX_SINA)
            s.update(ad="Işıklar" if z.sade else f"{BOLGE[b][1]} ışıklar", bolge=b, bitis=now + 6)
        elif ne == "servo":
            ad = d.get("servo")
            if ad not in SERVO or p.zones is None or not p.ops[SERVO_OPS[ad]]:
                raise Hata("Bu servo takılı değil.")
            if ad == "charge_flap" and p.charge and p.charge["plugged"]:
                raise Hata("Fiş takılıyken şarj kapağı oynatılmaz.")
            s.update(ad=SERVO[ad], servo=ad, bitis=now + 4)
        else:
            raise Hata("Bilinmeyen sınama.", 400)
        self.sinama = s
        log.warning("Bakım sınaması: %s", s["ad"])

    def sina_dur(self):
        s, self.sinama = self.sinama, None
        if s:
            self.son_sinama = s["ad"]
            if s["ne"] == "isik":
                self._isik(s["bolge"], FX_KAPALI)

    def _isik(self, bolge, fx):
        """Kart kendi desenini çalar (her çıkış sırayla kırmızı, yeşil, mavi; %25): akım sınırı ve servis nabzı kartta kalır."""
        z = self.pilot.zones
        with z.lock:
            z._tx(LED_FX_ID + BOLGE[bolge][0], bytes([fx, 0, 0, 0, 10, 0]))

    # ---- Pilot'un sorduğu ----
    def direksiyon(self, s):
        """Bakım modunda direksiyon komutu: sınama sürüyorsa onunki, yoksa sürücününki."""
        n = self.sinama
        if not n or n["ne"] != "direksiyon":
            return s
        if "us" in n:
            return direksiyon_ters(self.cfg, n["us"])
        t = time.monotonic() - n["t0"]
        return next((v for son, v in KONTROL_S if t < son), 0.0)

    def servolar(self, z, now):
        """Pilot eklenti servolarını yazdıktan sonra: sınanan servo 0 → 1 → 0."""
        n = self.sinama
        if n and n["ne"] == "servo" and self.pilot.service:
            z.servo(n["servo"], max(0.0, 1 - abs((now - n["t0"]) / 2 - 1)))

    # ---- eğim sıfırı ----
    def egim_oku(self):
        """Ham eğim (sıfır düzeltmesi uygulanmadan) ya da None."""
        e = self.pilot.esp
        d = e.d if e is not None and e.fresh else {}
        v = (d.get("pitch"), d.get("roll"))
        return v if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v) else None

    def egim_goster(self, ornekler):
        """~1 sn'lik örneklerden sıfır önerir. Hareketli ya da yamuk araçta önermez."""
        self._modda()
        o = [x for x in ornekler if x is not None]
        if len(o) < 5:
            raise Hata("Eğim sensöründen veri yok. Ana kart kablosuna bak.")
        if abs(self.pilot.v) > 0.05 or any(max(x[i] for x in o) - min(x[i] for x in o) > 0.8 for i in (0, 1)):
            raise Hata("Araç kıpırdadı. Düz zeminde elini çek, yeniden dene.")
        p, r = (round(sum(x[i] for x in o) / len(o), 1) for i in (0, 1))
        if max(abs(p), abs(r)) > 10:
            raise Hata("Araç 10 dereceden fazla eğik. Düz zemine koy, yeniden dene.")
        return self.ayar.goster({"egim.pitch": p, "egim.roll": r})

    # ---- ayar: hepsi bakım modu ister ----
    def goster(self, degisen):
        self._modda()
        return self.ayar.goster(degisen)

    def uygula(self, onay):
        self._modda()
        self.sina_dur()
        return self.ayar.uygula(onay)

    def ayar_geri(self):
        self._modda()
        return self.ayar.geri_al()

    def fabrika(self):
        self._modda()
        return self.ayar.goster({}, hepsi=True)

    def yedek(self):
        return {"tur": YEDEK_TUR, "surum": YEDEK_SURUM, "zaman": self.saat.simdi(), "ayar": dict(self.ayar.degerler)}

    def yedek_goster(self, d):
        self._modda()
        if not isinstance(d, dict) or d.get("tur") != YEDEK_TUR:
            raise Hata("Bu dosya Zifyr ayar yedeği değil.", 400)
        if d.get("surum") != YEDEK_SURUM:
            raise Hata("Yedek başka bir yazılım sürümünden. Ayarları elle gir.", 400)
        return self.ayar.goster(d.get("ayar"), hepsi=True)

    # ---- ekran ----
    def durum(self, now=None):
        p, now, s = self.pilot, time.monotonic() if now is None else now, self.sinama
        kayitlar = {"Kullanım sayacı": self.kullanim.kayit, "Bakım geçmişi": self.takip.kayit, "Ayarlar": self.ayar.kayit}
        sorun = [f"{ad} okunamadı, baştan başladı. Eski dosya .bozuk adıyla duruyor." for ad, k in kayitlar.items() if k.durum == "bozuk"]
        sorun += [f"{ad} diske yazılamıyor. SD karttaki boş yeri kontrol et." for ad, k in kayitlar.items() if k.hata]
        e = self.egim_oku()
        return {"sim": self.sim, "mod": p.service, "acik": p.power.drive_ok, "kilitli": p.locked, "hiz": round(abs(p.v), 2), "sorun": sorun,
                "acilis": {**self.acilis.sonuc, "liste": self.acilis.liste}, "kullanim": self.kullanim.ozet(), "isler": self.takip.isler(),
                "gecmis": [{"no": x["no"], "ad": x["ad"], "zaman": x["zaman"], "km": round(x["km"], 1) if "km" in x["olculen"] else None, "geri": x["geri"] is not None}
                           for x in reversed(self.takip.gecmis[-40:])],
                "ayar": [{**a, "deger": self.ayar.deger(a["k"])} for a in self.ayar.liste], "surum": self.ayar.surum, "geriVar": len(self.ayar.gecmis),
                "olcum": {"park": {u["id"]: {"d": u["d"], "st": u["st"]} for u in p.sonar.units.values()} if p.zones is not None else None,
                          "egim": None if e is None else [round(e[0] - self.ayar.deger("egim.pitch"), 1), round(e[1] - self.ayar.deger("egim.roll"), 1)]},
                "sinama": s and {"ad": s["ad"], "kalan": round(max(0.0, s["bitis"] - now), 1)}, "sonSinama": self.son_sinama,
                "oz": acik(self.cfg, "surus", "hiz_olcumu", "egim", "park_sensorleri", "konum", "pil"),
                "isikVar": p.zones is not None and bool(p.zones.isik_var or p.zones.sade), "isik": None if p.zones is None else "lamba" if p.zones.sade else "serit" if p.zones.isik_var else "yok",
                 "servolar": [{"id": k, "ad": v} for k, v in SERVO.items() if p.zones is not None and p.ops[SERVO_OPS[k]]]}


__all__ = ["Bakim", "Hata", "AyarHatasi", "Takip"]
