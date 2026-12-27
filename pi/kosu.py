# -*- coding: utf-8 -*-
"""Bir programı araçta koşturur: blok programı, komut kartları ve sınıf modu aynı koşuyu kullanır (../egitim.md).

Sürüş isteği Python kumandasının yolundan geçer: araç kendine süreli bir program oturumu açar (yetki.Oturum, program=True) ve her isteği
program.Program.isle ile yollar. Hız tavanı, tek sürücü, STOP, sahibin geri alması ve 0,5 sn sessizlikte duruş orada; burada hiçbiri aşılmaz.
Üstüne eklenenler yalnız kısıtlar: düğme basılı tutulur, asistan açık kalır, süre doludur."""
import logging
import time

from program import Yon
from yetki import MISAFIR, Baglanti, Oturum

log = logging.getLogger("zifyr")
NABIZ_SN = 0.5                           # telefondaki düğmenin nabzı bu kadar susarsa koşu biter
SURE_SN = 120                            # tek koşu en çok
ISIK_SN = 5.0                            # program bitince yaktığı ışık bu kadar kalır: son blok "ışık yak" olabilir
DURUM = {"kapali": "Araç kapalı", "beklemede": "Kontrol geri alındı", "durdum": "STOP’a basıldı", "durduruldu": "STOP’a basıldı", "engel": "Araç bakım modunda ya da kartlar hazır değil",
         "mesgul": "Aracı başka biri sürüyor", "doldu": "Çocuk sürüşünün süresi doldu", "yardimsiz": "Yardımcının bağlantısı koptu"}


def engeller(kapi, kart=False, now=None):
    """Koşu neden başlayamaz: ekranda gösterilecek cümleler. Boşsa başlar."""
    p, y, n = kapi.pilot, kapi.y, []
    now = time.monotonic() if now is None else now
    if x := p.yok("davet"):
        return [x]
    if kapi.cocuk and kapi.cocuk.mod:
        n.append("Çocuk modu açık. Önce onu kapat.")
    if y.misafir():
        n.append("Araçta misafir ya da başka bir program var. Önce onu çıkar.")
    if p.locked:
        n.append("Araç kilitli. Sürüş ekranında START’a bas.")
    elif not p.power.drive_ok:
        n.append("Araç kapalı. Sürüş ekranında Başlat’a bas.")
    elif e := p.engel_nedeni(now):
        n.append("Araç sürüşe hazır değil: " + e)
    if y.surucu is not None or abs(p.v) > 0.05:
        n.append("Araç şu an sürülüyor. Önce durdur.")
    if p.ilk or p.olculmemis:
        n.append("Aracın hızı ve freni ölçülmedi. Önce Bakım sayfasındaki ölçümü yap.")
    if not p.assist:
        n.append("Sürüş asistanı kapalı. Sürüş ekranından aç.")
    if not p.sonar.available or getattr(p, "algisiz", None) or p.sonar.unknown("front"):
        n.append("Ön park sensörleri ölçmüyor.")
    if p.esp is None or p.esp.wheel_speed() is None or p.kayip.kopuk:
        n.append("Tekerlek hız sensörü ölçmüyor.")
    elif not p.oz["egim"]["acik"]:
        n.append("Bu araçta hareket sensörü yok, dönüş ölçülemez.")
    if kart and p.isaret and (x := p.isaret.tanici.neden(now)):
        n.append(x)
    return n


class Kosu:
    def __init__(self, kapi, kosucu, tur, ad, sure=SURE_SN, saat=time.monotonic, bilgi=None):
        """bilgi: çağıranın koşuya bağladığı değer (sınıf modunda öğrenci). Çağıran önce engeller()'e bakar."""
        y = kapi.y
        self.kapi, self.k, self.tur, self.saat, self.bilgi = kapi, kosucu, tur, saat, bilgi
        self.sure = min(SURE_SN, sure)
        self.bas = self.nabiz = saat()
        self.o = Oturum(MISAFIR, y.arac, ad=ad, tavan=kapi.program.tavan(), sinir_ad="Program", kamera=False, bitis=y.saat() + self.sure + 5, program=True)
        y._ekle(self.o)                                      # anahtarı kimseye verilmez: bu oturumla dışarıdan girilemez
        self.bag = Baglanti(self.o)
        self.bag.yon = Yon(kapi.pilot)
        self.sonuc, self.son_uyari = None, None
        self._birak_t, self._isik = None, None
        kapi.pilot.notice = (ad + " çalışıyor", time.monotonic())
        log.warning("%s başladı", ad)

    def bas_(self):
        self.nabiz = self.saat()

    def bitir(self, neden, tamam=False):
        if self.sonuc:
            return
        self.sonuc = {"neden": neden, "tamam": bool(tamam), "sn": round(self.saat() - self.bas, 1), "not": self.k.not_}
        pr, y = self.kapi.program, self.kapi.y
        y.birak(self.o, neden="program bitti")
        y.bitir(self.o, "program")
        if not tamam:
            pr.isik_al().birak()
        log.warning("Program bitti: %s", neden)

    def _neden(self, o):
        y = self.kapi.y
        if self.o.bitti or not y.gecerli(self.o):
            return "Kontrol geri alındı" if self.o.bitti == "sahip" else "Süre doldu"
        if self.kapi.pilot.locked:                           # sahibin STOP'u kontrolü de geri alır; ekranda STOP yazsın
            return DURUM["durduruldu"]
        if o["durum"] != "hazir":
            return DURUM.get(o["durum"], "Araç durdu")
        if o["engel"]:
            return "Araç durdu: " + o["engel"]
        if not o["asistan_acik"]:
            return "Sürüş asistanı kapandı"
        now = self.saat()
        if now - self.nabiz > NABIZ_SN:
            return "Düğme bırakıldı"
        if now - self.bas > self.sure:
            return "Süre doldu"
        if o["gazi_birak"]:
            self._birak_t = self._birak_t or now
            if now - self._birak_t > 1.0:
                return "Araç gazı kabul etmedi"
        else:
            self._birak_t = None
        return None

    def adim(self):
        """20 Hz. Dönüş: koşu sürüyor mu."""
        if self.sonuc:
            return False
        pr = self.kapi.program
        o = pr.veri(self.bag)
        if n := self._neden(o):
            self.bitir(n)
            return False
        t, s = self.k.adim(o, self.saat())
        if self.k.isik is not None and self.k.isik is not self._isik:
            self._isik = self.k.isik
            pr.isle(self.bag, {"type": "isik", "bolge": self._isik})
        self.son_uyari, _ = pr.isle(self.bag, {"type": "drive", "t": t, "s": s})
        if self.k.bitti:
            self.bitir(*self.k.bitti)
            return False
        return True

    def ozet(self):
        k = self.k
        return {"tur": self.tur, "no": k.no, "gecen": round(self.saat() - self.bas, 1), "sure": self.sure, "yol": round(k.gidilen, 2), "yer": [round(k.x, 2), round(k.y, 2), round(k.aci, 3)],
                "not": k.not_, "kartlar": getattr(k, "yapilanlar", None), "sonuc": self.sonuc}
