# Üretilmiş dosya: yaris/arac/ajan.py değişince python3 -B yaris/arac/pi_kopya.py. Elle düzenleme.
"""Aracın yarış sunucusuyla bağı. Araçta, sürüş sunucusunun yanında çalışır; sürüşe karışmaz.

Görevi: etkinliğe katılmak, konumu saniyede 10 kez bildirmek, sunucunun "komut" iletisini sınırlayıcıya vermek (sinir.py),
saatleri eşlemek ve bağlantı koparsa biletiyle geri gelmek. Konumu kimin ürettiğini bilmez: konum() çağrısı verir
(gerçek araçta kestirim.py, benzetimde dünyanın kendisi).

Sunucu adresi verilmemişse (sunucu=None) araç onu ağda kendi arar: adaylar() bulunan adresleri verir, kodu kabul eden sunucuda kalınır.
Kod sonradan da girilebilir (katil / ayril: katilim.py). onay() True, False ya da None döner; None "sahibi yanıtlayacak" demektir (onayla).
surus: telefonun bağlanacağı "adres:kapı" ya da sunucu adresini alıp bunu veren işlev (araç hangi ağdan bağlandıysa o IP)."""
import asyncio
import json
import time

from . import guc, ws
SURUM = 1


class Ajan:
    def __init__(self, sunucu, kod, ad, konum, sinir, profil=None, surus="", onay=None, saat=time.monotonic, adaylar=None):
        self.sunucu, self.kod, self.ad, self.konum, self.sinir = sunucu, kod, ad, konum, sinir
        self.adaylar, self.sabit, self.aday, self.aday_t = adaylar, sunucu, [], None      # sabit: adres elle verildiyse aranmaz
        self.profil, self.surus, self.onay, self.saat = profil or {}, surus, onay or (lambda kim, ad: True), saat
        self.bilet = self.kimlik = self.bag = None
        self.fark, self.gecikme = 0.0, None                  # sunucu saati − araç saati; en iyi ölçümün gidiş dönüş süresi
        self.pist = self.pist_no = None
        self.bagli, self.dur, self.hata, self.surucu = False, False, "", None
        self.bekleyen, self.istek_ozet, self.guc = [], None, guc.Denetci()

    def olay(self, ad, evre="an"):
        self.bekleyen.append({"tip": "olay", "ad": ad, "evre": evre})

    async def _yaz(self, **d):
        bag = self.bag
        return await bag.yaz(json.dumps(d, separators=(",", ":"))) if bag is not None else None

    def katil(self, kod):
        """Yeni kodla katıl: eski etkinlikten çıkılır, sunucu yeniden aranır."""
        self.ayril()
        self.kod, self.hata = kod, ""

    def ayril(self):
        self._kes({"tip": "ayril"} if self.bagli else None)
        self.kod = self.bilet = self.kimlik = self.surucu = None
        self.hata, self.aday, self.aday_t, self.bagli, self.bekleyen = "", [], None, False, []
        if not self.sabit:
            self.sunucu = None
        self.sinir.cik()

    def _kes(self, ileti=None):
        """Açık bağlantıyı kapatır (önce varsa son iletiyi yollar); okuma döngüsü bunu görüp yeniden başlar."""
        bag = self.bag

        async def kapat():
            try:
                if ileti:
                    await bag.yaz(json.dumps(ileti))
            finally:
                await bag.kapat()
        if bag is not None:
            self.bag = None
            asyncio.ensure_future(kapat())

    def onayla(self, kim, tamam, ad=None):
        """Bekletilen sürücü isteğinin yanıtı (sahibin telefonundan)."""
        if tamam:
            self.surucu = ad
        self.bekleyen.append({"tip": "surucu_onay", "kim": kim, "tamam": bool(tamam)})

    async def _adres(self):
        """Bağlanılacak sunucu: elle verilen, yoksa ağda bulunanlardan sıradaki."""
        if self.sabit:
            return self.sabit
        if not self.aday and self.adaylar:
            if self.aday_t is not None and self.saat() - self.aday_t < 3.0:        # ağı sık arama
                await asyncio.sleep(1.0)
                return None
            self.aday_t = self.saat()
            self.aday = list(await asyncio.get_event_loop().run_in_executor(None, self.adaylar))
            if not self.aday:
                self.hata = "Ağda yarış sunucusu bulunamadı. Araç ve sunucu aynı Wi-Fi’da olmalı."
        return self.aday.pop(0) if self.aday else None

    async def kos(self):
        while not self.dur:
            if not self.kod:
                await asyncio.sleep(0.2)
                continue
            adres = await self._adres()
            if not adres or not self.kod:
                await asyncio.sleep(0.2)
                continue
            self.sunucu = adres
            try:
                self.bag = await ws.baglan(self.sunucu)
            except (OSError, asyncio.TimeoutError):
                await asyncio.sleep(1.0)
                continue
            bag, isler = self.bag, [asyncio.ensure_future(self._gonder())]
            try:
                await self._yaz(tip="merhaba", surum=SURUM, bilet=self.bilet)
                while not self.dur:
                    metin = await bag.oku()
                    if metin is None or self.bag is not bag:             # ayrıldı: yolda kalmış komut sınırı yeniden açmasın
                        break
                    await self._al(json.loads(metin))
            except (ValueError, KeyError, TypeError):
                pass
            finally:
                self.bagli = False
                for i in isler:
                    i.cancel()
                await bag.kapat()
                if self.bag is bag:
                    self.bag = None
            if not self.dur:
                await asyncio.sleep(0.5)

    async def _al(self, d):
        tip = d.get("tip")
        if tip == "hosgeldin":
            if d.get("kimlik"):
                self.kimlik, self.bilet, self.bagli, self.hata = d["kimlik"], d["bilet"], True, ""
                self.guc = guc.Denetci()
                if hasattr(self.sinir, "baglandi"):
                    self.sinir.baglandi()
            else:                                            # bilet yok ya da tanınmadı: yeniden katıl
                self.bilet = None
                await self._yaz(tip="arac_katil", kod=self.kod, ad=self.ad, profil=self.profil, surus=self.surus(self.sunucu) if callable(self.surus) else self.surus)
        elif tip == "komut":
            if "basla_t" in d and isinstance(d["basla_t"], (int, float)):
                d["basla_yerel"] = d["basla_t"] - self.fark
            if d.get("guc") is not None:                     # imzasız, başka araca yazılmış, eski ya da yinelenmiş güç araca ulaşmaz
                d["guc"] = self.guc.al(d["guc"], self.bilet, self.kimlik, self.saat(), None if self.gecikme is None else self.fark)
            self.sinir.komut(d, self.saat())
        elif tip == "saat":
            t1, t0 = self.saat(), d.get("t0")
            if isinstance(t0, (int, float)) and isinstance(d.get("t"), (int, float)) and 0 <= t1 - t0 < 1.0:
                if self.gecikme is None or t1 - t0 <= self.gecikme * 1.5:      # en kısa yoldan gelen ölçüm en doğrusu
                    self.fark, self.gecikme = d["t"] - (t0 + t1) / 2, min(t1 - t0, self.gecikme or 9)
        elif tip == "pist":
            self.pist, self.pist_no = d["pist"], d["no"]
        elif tip == "surucu_istegi":
            self.istek_ozet = d.get("ozet")                  # isteyen telefonun sırrının özeti (pi/yaris_bag.py: misafir girişi)
            tamam = self.onay(d.get("kim"), d.get("ad"))
            if tamam is None:                                # sahibi yanıtlayacak: onayla()
                return
            if tamam:
                self.surucu = d.get("ad")
            await self._yaz(tip="surucu_onay", kim=d.get("kim"), tamam=bool(tamam))
        elif tip == "kapat":
            if self.adaylar:                                 # kodla katılan araç: etkinlikten çıkarıldı, yeni kod bekler
                self.kod = self.bilet = self.surucu = None
                self.sinir.cik()                             # yarışta değil: sınır da kalkar
            else:
                self.dur = True
            self.hata = d.get("metin", "")
        elif tip == "hata":
            self.hata = d.get("metin", "")
            if d.get("istek") == "arac_katil":               # kod yanlış ya da etkinlik daha kurulmadı: biraz bekle, yeniden dene
                await asyncio.sleep(1.0)
                if not self.sabit and self.aday:             # ağda başka sunucu da var: kod onun olabilir
                    self._kes()
                    return
                await self._yaz(tip="arac_katil", kod=self.kod, ad=self.ad, profil=self.profil, surus=self.surus(self.sunucu) if callable(self.surus) else self.surus)

    async def _gonder(self):
        n = 0
        while True:
            await asyncio.sleep(0.1)
            if n % 20 == 0 or n < 5:
                await self._yaz(tip="saat", t0=self.saat())
            n += 1
            if not self.bagli:
                continue
            while self.bekleyen:
                await self._yaz(**self.bekleyen.pop(0))
            k = self.konum()
            if k:
                t, x, y, yon, v, pil = k
                await self._yaz(tip="durum", t=round(t + self.fark, 4), x=round(x, 3), y=round(y, 3), yon=round(yon, 4), v=round(v, 3), pil=pil)
