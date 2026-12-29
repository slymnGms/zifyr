# -*- coding: utf-8 -*-
"""Profil, hassasiyet, kol ataması ve gecikme ölçümünün sürüşe ve websocket'e bağlandığı yer (kumanda-ve-ekran.md).

zifyr.py yalnız şunları çağırır: Kumanda(pilot), dosya_ac, girdi (Pilot.apply), kol (gamepad_loop), mesaj (ws_handler),
gecikme.ac / kapat (stream) ve gecikme.ozet (pong)."""
import json
import logging
import time

import kol_atama
import profil
from gecikme import Gecikme
from profil import Hata

log = logging.getLogger("zifyr")
SINYAL = {"sinyal_sol": -1, "sinyal_sag": 1}

DUR = "Önce dur ve kumandayı bırak, sonra yeniden dene"
YAKALA_SN = 6.0                                              # atama ekranı bunu yeniler; telefon koparsa tuşlar kendiliğinden geri gelir


class Kumanda:
    def __init__(self, pilot, saat=time.monotonic):
        self.p, self.saat = pilot, saat
        self.profil, self.atama, self.gecikme = profil.Profiller(), kol_atama.KolAtama(), Gecikme()
        self.uyari = []
        self._yakala = float("-inf")
        self._istemciler, self._isler = None, set()

    def dosya_ac(self, dizin, istemciler=None):
        """Yalnız sunucu çağırır; testlerdeki Pilot varsayılanla başlar ve diske yazmaz."""
        self._istemciler = istemciler
        if self.profil.dosya_ac(dizin) == "bozuk":
            self.uyari.append("Profiller okunamadı, varsayılan ayarlarla açıldı")
        if self.atama.dosya_ac(dizin) == "bozuk":
            self.uyari.append("Kol ataması okunamadı, varsayılan tuşlara dönüldü")

    def kapat(self):
        for x in (self.profil.dosya, self.atama.dosya):
            if x:
                x.kapat()

    # ---- sürüş ----
    def girdi(self, t, s):
        if self.p.source not in (None, "ws", "pad"):        # takip / çizgi kipi: denetleyicinin komutu eğriden geçmez
            return t, s
        return self.profil.girdi(t, s, self.p.esc_fwd)

    def hareketsiz(self):
        p = self.p
        return abs(p.v) <= 0.05 and abs(p.out_t) <= 0.02 and abs(p.inp["t"]) <= 0.05 and abs(p.inp["s"]) <= 0.1

    def _dursun(self):
        if not self.hareketsiz():
            raise Hata(DUR)

    # ---- profil ----
    def simdi(self, duzen=None):
        o = {"karakter": self.p.karakter.secili, "titresim": self.p.titresim.siddet, "gaz": self.profil.gaz, "dir": self.profil.dir,
             "selam": self.p.konfor.selam.acik}
        if duzen is not None:
            o["duzen"] = duzen
        return o

    def uygula(self, ayar):
        a = profil.ayar_denetle(ayar)
        self.p.karakter.sec(a["karakter"], self.saat())
        self.p.titresim.ayarla(a["titresim"])
        self.profil.gaz, self.profil.dir = a["gaz"], a["dir"]
        if a.get("selam", self.p.konfor.selam.acik) != self.p.konfor.selam.acik:
            self.p.konfor.selam_sec(a["selam"])

    def _profil(self, ne, d):
        pr = self.profil
        if ne == "profil_sec":
            p = pr.bul(d.get("id"))
            self._dursun()
            self.uygula(p["ayar"])
            pr.aktif = p["id"]
            pr.kaydet()
            log.info("Profil: %s", p["ad"])
            return {"metin": f"Profil: {p['ad']}", "ayar": p["ayar"]}
        if ne == "profil_ekle":
            return {"metin": f"{pr.ekle(d.get('ad'), self.simdi(d.get('duzen')))['ad']} kaydedildi"}
        if ne == "profil_kaydet":
            pr.guncelle(d.get("id"), self.simdi(d.get("duzen")))
            return {"metin": f"{pr.bul(d['id'])['ad']} güncellendi"}
        if ne == "profil_ad":
            return pr.adlandir(d.get("id"), d.get("ad"))
        if ne == "profil_sil":
            return {"metin": f"{pr.sil(d.get('id'))} silindi", "geri": True}
        if ne == "profil_geri":
            return pr.geri_al()
        raise Hata("Bilinmeyen istek")

    # ---- websocket (yalnız sahip: yetki.py misafire bu iletiyi açmaz) ----
    def durum(self):
        return {"profiller": self.profil.liste, "aktif": self.profil.aktif, "gaz": self.profil.gaz, "dir": self.profil.dir,
                "atama": self.atama.tablo, "uyari": self.uyari}

    def isle(self, d):
        """Dönüş: isteyene yanıt. Hata ekranda gösterilecek cümledir; hiçbir hata sürüşe ulaşmaz."""
        ne = d.get("ne")
        try:
            ek = None
            if ne == "yakala":
                self._yakala = self.saat() + YAKALA_SN if d.get("on") else float("-inf")
            elif ne == "hassasiyet":
                yeni = {k: profil.ALANLAR[k](d[k]) for k in ("gaz", "dir") if k in d}
                self._dursun()
                for k, x in yeni.items():
                    setattr(self.profil, k, x)
                self.profil.kaydet()
            elif ne == "kol_ata":
                self._dursun()
                eski = self.atama.ata(d.get("tus"), d.get("islev"), d.get("tasi") is True)
                ek = {"cakisma": eski} if eski else None
            elif ne == "kol_varsayilan":
                self._dursun()
                self.atama.varsayilan()
            elif ne != "oku":
                ek = self._profil(ne, d)
            return {"type": "kumanda", "ne": ne, "tamam": not (ek and "cakisma" in ek), **(ek or {})}
        except Hata as exc:
            return {"type": "kumanda", "ne": ne, "tamam": False, "metin": str(exc)}
        except (ValueError, TypeError, KeyError):
            return {"type": "kumanda", "ne": ne if isinstance(ne, str) else None, "tamam": False, "metin": "Ayar kabul edilmedi"}

    async def mesaj(self, d, ws):
        y = self.isle(d)
        if y["ne"] == "yakala":
            return
        await ws.send_json({**y, "durum": self.durum()})
        if y["tamam"] and y["ne"] != "oku":
            await self._yay({"type": "kumanda", "durum": self.durum()}, haric=ws)

    async def _yay(self, d, haric=None):
        m = json.dumps(d)
        for ws in list(self._istemciler or ()):
            if ws is not haric:
                try:
                    await ws.send_str(m)
                except (ConnectionResetError, RuntimeError):
                    pass

    def panele(self, d):
        """Kol okuyucusundan ekranlara: beklemez, kol okumayı ve sürüşü geciktirmez."""
        import asyncio
        is_ = asyncio.ensure_future(self._yay(d))
        self._isler.add(is_)
        is_.add_done_callback(self._isler.discard)

    # ---- Pi'ye bağlı kol ----
    def yakaliyor(self):
        return self.saat() < self._yakala

    def kol(self, dev, e):
        return KolTus(self, dev, e)


class KolTus:
    """Bağlı kolun tuşları: basışta işlevi çalıştırır, turboyu basılı tutulduğu sürece verir."""

    def __init__(self, kumanda, dev, e):
        self.k, self.e = kumanda, e
        self.kod = kol_atama.evdev_tuslari(dev, e)
        self.basili = {}                                     # tuş: basıldığı andaki işlevi. Atama arada değişse de o bırakılır

    @property
    def turbo(self):
        return "turbo" in self.basili.values()

    def olay(self, ev):
        """True: tuş ya da yön tuşuydu, burada bitti."""
        e = self.e
        if ev.type == e.EV_ABS and ev.code in (e.ABS_HAT0X, e.ABS_HAT0Y):
            eksi, arti = ("sol", "sag") if ev.code == e.ABS_HAT0X else ("yukari", "asagi")
            self._yaz(eksi, ev.value < 0)
            self._yaz(arti, ev.value > 0)
            return True
        if ev.type == e.EV_KEY:
            if ev.code in self.kod and ev.value in (0, 1):   # 2: tuşun kendi yinelemesi
                self._yaz(self.kod[ev.code], ev.value == 1)
            return True
        return False

    def _yaz(self, tus, basili):
        if not basili:
            if tus in self.basili:
                self.birakildi(self.basili.pop(tus))
            return
        if tus in self.basili:
            return
        k = self.k
        islev = kol_atama.etkin(k.atama.tablo, k.p.konfor.gercek_etkin() and k.p.konfor.gercek["sinyal"])[tus]
        if k.yakaliyor():
            k.panele({"type": "kol", "tus": tus})
            if islev != "stop" and k.hareketsiz():           # atama ekranında yalnız STOP çalışır; araç gidiyorsa hepsi
                return
        self.basili[tus] = islev
        self.calistir(islev)

    def birakildi(self, islev):
        f = self.k.p.konfor
        if islev in SINYAL:
            f.sinyal_elle(SINYAL[islev], False)
        elif islev == "far":
            f.far_tus(False)
        elif islev == "korna":
            f.korna_kol(False)

    def calistir(self, islev):
        p, now = self.k.p, time.monotonic()
        dugme = {"stop": "lock", "asistan": "assist", "park": "park", "baslat": "power", "ses": "sound",
                 "sabitle": "cruise"}.get(islev)
        if islev == "stop" and sum(self.k.atama.tablo[x] == "stop" for x in self.basili) > 1:
            p.set_lock(True)                                 # iki STOP tuşuna birden basmak kilidi geri açmasın
        elif dugme:
            p.toggle(dugme)
        elif islev in ("mod_ust", "mod_alt"):
            p.set_mode(delta=1 if islev == "mod_ust" else -1)
        elif islev in ("karakter_sonraki", "karakter_onceki"):
            if p.yok("karakter"):
                return
            p.notice = ("Sürüş karakteri: " + p.karakter.kaydir(1 if islev == "karakter_sonraki" else -1, now), now)
        elif islev in SINYAL:
            if not p.yok("konfor", {"ne": "sinyal"}):
                p.konfor.sinyal_elle(SINYAL[islev], True)
        elif islev == "far":
            if not p.yok("head"):
                p.konfor.far_tus(True)
        elif islev == "korna":
            if not p.yok("korna"):
                p.konfor.korna_kol(True)
        elif islev == "dortlu":
            p.konfor.dortlu_elle()
        elif islev in ("kamera", "sakla"):                   # telefonda yapılan işler
            self.k.panele({"type": "kol", "islev": islev})
