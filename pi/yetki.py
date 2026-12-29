#!/usr/bin/env python3
"""Zifyr yetki kuralları: sahip oturumu, misafir daveti, tek sürücü. Web sunucusuna bağımlı değildir (misafir.py bağlar).

Kurallar:
  * Tanınmayan istek reddedilir. Yeni bir uç ya da mesaj türü, tabloya yazılmadıkça yalnız sahibe açıktır.
  * Sahip olmak için araca dokunmak gerekir: kod, burun kaputunun altındaki ekranda düğmeyle açılır.
  * Diskte anahtar değil, SHA-256 özeti durur (anahtar 256 bit rastgeledir). Kod ve davet yalnız bellektedir.
  * Süreler monotonik saatle ölçülür: araçta internet yoktur, duvar saati yanlış olabilir. Yeniden başlayınca davetler ve misafir düşer.
  * STOP yetki istemez.
"""
import collections
import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from pathlib import Path

log = logging.getLogger("zifyr")

SAHIP, MISAFIR, YARDIMCI, IZLEYICI = "sahip", "misafir", "yardimci", "izleyici"      # izleyici: yalnız izler ve STOP (izle.py); yardımcı: yalnız yavaşlatır, durdurur, direksiyonu az düzeltir (ortak.py)
OGRENCI = "ogrenci"                      # sınıf modu (sinif.py): yalnız program gönderir ve kendi sırasını görür. Süremez, aracı açamaz
MURETTEBAT = "murettebat"                # mürettebat kipi (murettebat.py): enerji, ışık, radar ve hedef; süremez, STOP verebilir
KOD_SN, KOD_HAK = 180, 5                 # eşleştirme kodu: 3 dk, toplam 5 yanlış; sonra düğmeye yeniden basılır
DAVET_SN = 600                           # davet bağlantısı 10 dk içinde ve bir kez kullanılır
SURE_DK = (1, 60)                        # misafir süresi sınırı
YARISCI_SN = 600                         # yarış sürücüsü: yarış sunucusu "sürücü hâlâ o" dedikçe uzar, susarsa bu kadar sonra biter
MISAFIR_SUS_SN = 0.5                     # misafirden komut gelmezse yumuşak duruş
BOS_SN = 1.0                             # direksiyon bu kadar boşta kalırsa başkası alabilir
MAX_SAHIP, MAX_MISAFIR = 10, 1

# Misafire açık her şey. Burada olmayan ret alır.
MISAFIR_MESAJ = frozenset({"drive", "stop", "start", "ping"})
YARISCI_MESAJ = MISAFIR_MESAJ | {"lock", "yanki"}      # yarış uygulaması: STOP / START ve bağlantı ölçümü. Kip, asistan, ışık, ayar yok
KONUK_MESAJ = MISAFIR_MESAJ | {"korna"}                 # misafir kornaya basabilir; süreyi ve arayı arac_sesi.py sınırlar, sahip kapatabilir
PROGRAM_MESAJ = MISAFIR_MESAJ | {"isik"}               # Python kumandası (program.py): yalnız bellekte duran geçici ışık
HERKES_UC = frozenset({("GET", "/"), ("GET", "/giris"), ("GET", "/api/oturum"), ("POST", "/api/dur"), ("POST", "/api/esles"),
                       ("POST", "/api/davet/kullan"), ("POST", "/api/ortak/kullan"), ("POST", "/api/izle/kullan"), ("POST", "/api/murettebat/kullan"), ("POST", "/api/yaris/giris"), ("POST", "/api/program/esles"), ("POST", "/api/cikis"),
                       ("GET", "/sinif"), ("POST", "/api/sinif/katil"), ("GET", "/ws/garaj")})      # /ws/garaj: kendi imzası var (garaj_hat.py)
MISAFIR_UC = frozenset({("GET", "/ws"), ("GET", "/stream.mjpg")})
YARDIMCI_UC = frozenset({("GET", "/ws/yardim")})
IZLEYICI_UC = frozenset({("GET", "/ws/izle"), ("GET", "/ws/ikiz")})
MURETTEBAT_UC = frozenset({("GET", "/ws/murettebat")})
OGRENCI_UC = frozenset({("GET", "/api/sinif/ben"), ("POST", "/api/sinif/gonder"), ("POST", "/api/sinif/geri-cek")})
HERKES_DOSYA = frozenset({"dil.js", "dil-en.js", "basma.js", "giris.js", "misafir.js", "cocuk.js", "yardim.js", "izle.js", "izle.css", "murettebat.js", "murettebat.css", "yetki.css", "ortak.css", "blok.js", "blok.css", "ogrenci.js", "panel.webmanifest", "gorsel/simge-192.png", "gorsel/simge-512.png"})


class Hata(Exception):
    """Kullanıcıya gösterilecek ret. kod: HTTP durumu, ad: arayüzün tanıdığı neden."""

    def __init__(self, ad, metin, kod=403):
        super().__init__(metin)
        self.ad, self.metin, self.kod = ad, metin, kod


def ozet(anahtar):
    return hashlib.sha256(anahtar.encode("utf-8", "replace")).hexdigest()


class Oturum:
    def __init__(self, rol, arac, kimlik=None, **k):
        self.rol, self.arac = rol, arac
        self.kimlik = kimlik or secrets.token_hex(4)     # listede görünen ad; anahtar değildir
        self.ad = k.get("ad", "")
        self.tavan = k.get("tavan")                      # güç sınırı 0…1 (yalnız misafir)
        self.sinir_ad = k.get("sinir_ad", "")
        self.kamera = bool(k.get("kamera", rol == SAHIP))
        self.bitis = k.get("bitis")                      # monotonik; None: süresiz
        self.yaris = bool(k.get("yaris"))                # yarış sürücüsü (yaris_bag.py): misafirdir, ekranı yarış uygulaması
        self.program = bool(k.get("program"))            # bilgisayardaki program (program.py): misafirdir, en düşük hızla
        self.beklemede = False                           # sahip kontrolü geri aldı
        self.bitti = None                                # kapanış nedeni


class Baglanti:
    """Bir websocket. Direksiyon oturuma değil bağlantıya verilir: aynı telefonda iki sekme de iki sürücü sayılır."""

    def __init__(self, oturum, ws=None):
        self.oturum, self.ws = oturum, ws
        self.notr = False                                # gaz önce sıfırda görülmeli
        self.sifir = False                               # direksiyonu almadan önce gazı bırakık görüldü (Pilot.notr bağlantı ayırmaz)


class Sinirla:
    """Adres başına kayan pencere: pencere_sn içinde en çok hak kadar yanlış."""

    def __init__(self, hak=10, pencere_sn=60, saat=time.monotonic, en_cok=512):
        self.hak, self.pencere, self.saat, self.en_cok = hak, pencere_sn, saat, en_cok
        self.d = collections.OrderedDict()

    def _taze(self, ip):
        q = self.d.get(ip)
        while q and self.saat() - q[0] > self.pencere:
            q.popleft()
        return q

    def dolu(self, ip):
        q = self._taze(ip)
        return bool(q) and len(q) >= self.hak

    def yanlis(self, ip):
        q = self._taze(ip)
        if q is None:
            q = self.d[ip] = collections.deque(maxlen=self.hak)
        q.append(self.saat())
        self.d.move_to_end(ip)
        while len(self.d) > self.en_cok:
            self.d.popitem(last=False)


class Yetki:
    def __init__(self, dosya, pilot, saat=time.monotonic):
        self.dosya, self.pilot, self.saat = Path(dosya), pilot, saat
        self.oturumlar = {}                              # anahtar özeti → Oturum
        self.kod = None                                  # {"kod", "bitis", "hak"}
        self.davet = None                                # {"anahtar", "bitis", "sure", ...}: yalnız bellekte, sahibe kare kodu yeniden göstermek için
        self.surucu = None                               # Baglanti
        self.son_komut = self.son_hareket = 0.0
        self.duran = set()                               # STOP'a basanlar: "sahip", "herkes" ya da misafir kimliği
        self.sinir = Sinirla(saat=saat)
        self.son_dur = self.son_basla = None             # (Oturum | None, an): güvenlik günlüğü STOP'a kimin bastığını buradan okur
        self.kapat = lambda oturum: None                 # misafir.py: bağlantıları ve kamera akışlarını keser
        self._oku()

    # ---- kalıcı kayıt ----
    def _oku(self):
        try:
            d = json.loads(self.dosya.read_text(encoding="utf-8"))
            self.arac = str(d["arac"])
            for h, s in d["sahipler"].items():
                self.oturumlar[h] = Oturum(SAHIP, self.arac, s["kimlik"], ad=s.get("ad", ""))
        except FileNotFoundError:
            self.arac = "zfr-" + secrets.token_hex(4)
            self._yaz()
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            # Bozuk kayıt kapıyı açmaz: sahip kalmaz, araçtaki düğmeyle yeniden eşleşilir.
            log.error("Yetki kaydı okunamadı (%s): telefonunu araçtaki düğmeyle yeniden eşleştir", exc)
            self.oturumlar.clear()
            try:
                os.replace(self.dosya, self.dosya.with_suffix(".bozuk"))
            except OSError:
                pass
            self.arac = "zfr-" + secrets.token_hex(4)
            self._yaz()

    def _yaz(self):
        d = {"arac": self.arac, "sahipler": {h: {"kimlik": o.kimlik, "ad": o.ad} for h, o in self.oturumlar.items() if o.rol == SAHIP}}
        gecici = self.dosya.with_name(self.dosya.name + ".yeni")
        try:
            gecici.unlink()
        except FileNotFoundError:
            pass
        fd = os.open(gecici, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(gecici, self.dosya)

    # ---- oturum ----
    def bul(self, anahtar):
        if not anahtar or len(anahtar) > 128:
            return None
        o = self.oturumlar.get(ozet(anahtar))
        return o if o and self.gecerli(o) else None

    def gecerli(self, o):
        return o.bitti is None and o.arac == self.arac and (o.bitis is None or self.saat() < o.bitis)

    def _ekle(self, o):
        anahtar = secrets.token_urlsafe(32)
        self.oturumlar[ozet(anahtar)] = o
        return anahtar

    def bitir(self, o, neden):
        """Oturumu kapatır. Sürüyorsa araç yumuşak durur."""
        if o.bitti:
            return
        o.bitti = neden
        self.oturumlar = {h: x for h, x in self.oturumlar.items() if x is not o}
        self.birak(o)
        self.kapat(o)
        log.info("%s oturumu kapandı (%s): %s", o.rol, o.kimlik, neden)

    def sahipler(self):
        return [o for o in self.oturumlar.values() if o.rol == SAHIP]

    def misafir(self):
        return next((o for o in self.oturumlar.values() if o.rol == MISAFIR and self.gecerli(o)), None)

    def misafir_durum(self):
        m = self.misafir()
        return m and ("suruyor" if self.surucu and self.surucu.oturum is m else "bagli")

    def sahip_cikar(self, kimlik):
        o = next((x for x in self.sahipler() if x.kimlik == kimlik), None)
        if o is None:
            raise Hata("yok", "Bu telefon listede yok.", 404)
        self.bitir(o, "cikarildi")
        self._yaz()

    # ---- eşleştirme ----
    def kod_ac(self, kod=None):
        self.kod = {"kod": kod or f"{secrets.randbelow(10 ** 6):06d}", "bitis": self.saat() + KOD_SN, "hak": KOD_HAK}
        return self.kod["kod"]

    def kod_acik(self):
        if self.kod and self.saat() >= self.kod["bitis"]:
            self.kod = None
        return self.kod is not None

    def ekran(self):
        """Teşhis ekranı satırları. Ekran iki satırlık iki sayfa gösterir; ikisi de aynı."""
        if not self.kod_acik():
            return None
        k = self.kod["kod"]
        return ["EŞLEŞTİRME KODU", f"{k[:3]} {k[3:]}"] * 2

    def kod_dogrula(self, kod, ip):
        """Araçtaki ekrandan okunan kod doğru mu. Doğruysa kod harcanır, değilse Hata."""
        if self.sinir.dolu(ip):
            raise Hata("cok", "Çok fazla deneme oldu. Bir dakika bekle.", 429)
        if not self.kod_acik():
            raise Hata("kapali", "Kodun süresi doldu ya da henüz açılmadı. Araçtaki düğmeyle yeni kod aç.", 409)
        temiz = "".join(c for c in str(kod)[:32] if c in "0123456789")
        if not hmac.compare_digest(temiz, self.kod["kod"]):
            self.sinir.yanlis(ip)
            self.kod["hak"] -= 1
            if self.kod["hak"] <= 0:
                self.kod = None
                log.warning("Eşleştirme kapandı: %d yanlış kod (son: %s)", KOD_HAK, ip)
                raise Hata("kapali", "Çok fazla yanlış kod girildi. Araçtaki düğmeyle yeni kod aç.", 409)
            raise Hata("yanlis", f"Kod yanlış. {self.kod['hak']} deneme hakkın kaldı.", 403)
        self.kod = None                                  # tek kullanımlık

    def esles(self, kod, ip, ad=""):
        acik = self.kod
        self.kod_dogrula(kod, ip)
        if len(self.sahipler()) >= MAX_SAHIP:
            self.kod = acik                              # yer açılınca aynı kod geçerli kalsın
            raise Hata("dolu", f"En çok {MAX_SAHIP} telefon eşleşir. Eşleşmiş bir telefondan birini çıkar.", 409)
        o = Oturum(SAHIP, self.arac, ad=str(ad)[:40])
        anahtar = self._ekle(o)
        self._yaz()
        self.pilot.notice = ("Yeni telefon eşleşti", time.monotonic())
        log.warning("Yeni sahip telefonu eşleşti: %s (%s)", o.kimlik, ip)
        return anahtar, o

    # ---- davet ----
    def davet_yarat(self, tavan, sinir_ad, dakika, kamera):
        if isinstance(dakika, bool) or not isinstance(dakika, int) or not SURE_DK[0] <= dakika <= SURE_DK[1]:
            raise Hata("sure", f"Süre {SURE_DK[0]} ile {SURE_DK[1]} dakika arasında olmalı.", 400)
        if not isinstance(kamera, bool):
            raise Hata("istek", "Kamera izni açık ya da kapalı olmalı.", 400)
        if sum(o.rol == MISAFIR and self.gecerli(o) for o in self.oturumlar.values()) >= MAX_MISAFIR:
            raise Hata("dolu", "Araçta zaten bir misafir var. Önce onu çıkar.", 409)
        anahtar = secrets.token_urlsafe(24)
        self.davet = {"anahtar": anahtar, "bitis": self.saat() + DAVET_SN, "sure": dakika * 60, "tavan": float(tavan),
                      "sinir_ad": sinir_ad, "kamera": kamera}
        return anahtar

    def davet_kullan(self, anahtar, ip):
        if self.sinir.dolu(ip):
            raise Hata("cok", "Çok fazla deneme oldu. Bir dakika bekle.", 429)
        d = self.davet
        if d and self.saat() >= d["bitis"]:
            d = self.davet = None
        if not (d and isinstance(anahtar, str) and len(anahtar) <= 128 and hmac.compare_digest(ozet(anahtar), ozet(d["anahtar"]))):
            self.sinir.yanlis(ip)
            raise Hata("gecersiz", "Bu davet kullanılmış ya da süresi dolmuş. Araç sahibinden yeni davet iste.", 403)
        if self.misafir():
            raise Hata("dolu", "Araçta zaten bir misafir var. Önce onun sürüşü bitmeli.", 409)
        self.davet = None                                # tek kullanımlık
        o = Oturum(MISAFIR, self.arac, tavan=d["tavan"], sinir_ad=d["sinir_ad"], kamera=d["kamera"], bitis=self.saat() + d["sure"])
        log.warning("Misafir bağlandı: %s (%s)", o.kimlik, ip)
        return self._ekle(o), o

    # ---- izin tablosu ----
    def uc_izinli(self, o, yontem, yol):
        """HTTP ucu. o: Oturum ya da None. yol: çözülmüş yol."""
        yontem = "GET" if yontem == "HEAD" else yontem
        if (yontem, yol) in HERKES_UC or (yontem == "GET" and yol.startswith("/s/") and yol[3:] in HERKES_DOSYA):
            return True
        if o is None or not self.gecerli(o):
            return False
        if o.rol == SAHIP:
            return True
        if o.rol == YARDIMCI:
            return (yontem, yol) in YARDIMCI_UC
        if o.rol == IZLEYICI:
            return (yontem, yol) in IZLEYICI_UC
        if o.rol == MURETTEBAT:
            return (yontem, yol) in MURETTEBAT_UC
        if o.rol == OGRENCI:
            return (yontem, yol) in OGRENCI_UC
        if (yontem, yol) == ("POST", "/benzetim/koy") and o.yaris:      # uç yalnız benzetimde vardır (yaris_bag.py)
            return True
        return o.rol == MISAFIR and (yontem, yol) in MISAFIR_UC and (yol != "/stream.mjpg" or o.kamera)

    def mesaj_izinli(self, o, tur):
        if not self.gecerli(o):
            return False
        return o.rol == SAHIP or (o.rol == MISAFIR and isinstance(tur, str) and tur in (YARISCI_MESAJ if o.yaris else PROGRAM_MESAJ if getattr(o, "program", False) else KONUK_MESAJ))

    # ---- sürüş ----
    def yarisci_ekle(self, ad):
        """Sahibin yarışta sürmesine izin verdiği telefon. Güç payı 1: hızı sahibin seçtiği kip ve yarış sınırı belirler."""
        if self.misafir():
            raise Hata("dolu", "Araçta zaten bir misafir var. Önce onu çıkar.", 409)
        o = Oturum(MISAFIR, self.arac, ad=str(ad)[:40], tavan=1.0, sinir_ad="Yarış", kamera=True, bitis=self.saat() + YARISCI_SN, yaris=True)
        return self._ekle(o), o

    def _bos(self):
        p = self.pilot
        if self.surucu is None:
            return p.source != "pad" or abs(p.inp["t"]) + abs(p.inp["s"]) < 0.02
        return self.saat() - self.son_hareket > BOS_SN and abs(p.v) < 0.1

    def sur(self, bag, t, s, boost=False):
        """Sürüş komutu. Dönüş: None (işlendi ya da yapacak iş yok) ya da ret nedeni."""
        self._esitle()                                   # boşta duran ekranın sıfırları takip kipini kapatmasın
        o, p, now = bag.oturum, self.pilot, self.saat()
        hareket = abs(t) + abs(s) > 0.02
        if not self.gecerli(o):
            return "bitti"
        if o.rol not in (SAHIP, MISAFIR):                # yardımcı ve öğrenci hiçbir yoldan sürücü olamaz
            return "yetki"
        if o.rol == MISAFIR:
            boost = False
            if o.beklemede:
                bag.notr = False
                return "beklemede"
            if p.locked or not p.power.drive_ok:
                bag.notr = False                         # kilit açılınca basılı kalmış gaz aracı fırlatmasın
                return "kilitli"
            if not bag.notr:
                if hareket:
                    return "notr"
                bag.notr = True
        if self.surucu is not bag:
            if not hareket:
                bag.sifir = True
                return None                              # boşta duran ekran direksiyonu almaz
            if not self._bos():
                return "mesgul"
            self.surucu = bag
            p.bosta("ws") if bag.sifir else p.notr.discard("ws")
        p.tavan = o.tavan
        self.son_komut = now
        if hareket:
            self.son_hareket = now
        p.command("ws", t, s, boost, kim=id(bag.ws) if bag.ws is not None else None)
        return None

    def birak(self, oturum=None, bag=None, neden="sürücü ayrıldı"):
        """Direksiyonu boşaltır (oturum ya da bağlantı sürücüyse). Misafirse yumuşak duruş."""
        b = self.surucu
        if b is None or (oturum is not None and b.oturum is not oturum) or (bag is not None and b is not bag):
            return False
        self.surucu = None
        b.sifir = False
        self.pilot.tavan = None
        if self.pilot.source == "ws":
            self.pilot.release(neden, yumusak=b.oturum.rol == MISAFIR)
        return True

    def dur(self, kim):
        """STOP: yalnız motor. kim: Oturum ya da None. Yeniden basmak kilidi asla açmaz."""
        ad = "herkes" if kim is None else "sahip" if kim.rol == SAHIP else kim.kimlik
        p = self.pilot
        if self.surucu and self.surucu.oturum.rol == MISAFIR:
            self.birak(neden="STOP")
        if p.locked and not self.duran:
            self.duran.add("dugme")                      # kilit zaten düğmeden ya da koldan: misafir üstüne basıp sahiplenemesin
        self.duran.add(ad)
        if not p.locked:
            self.son_dur = (kim, self.saat())
            p.toggle("lock")
        if ad == "sahip":
            self._beklet()

    def basla(self, kim):
        """START. Misafir yalnız kendi STOP'unu kaldırır; sahibin, düğmenin ya da başkasının STOP'unu kaldıramaz."""
        p = self.pilot
        if kim.rol in (YARDIMCI, IZLEYICI, MURETTEBAT, OGRENCI) or kim.rol == MISAFIR and (kim.beklemede or (p.locked and self.duran != {kim.kimlik})):
            return False
        self.duran.clear()
        if p.locked:
            self.son_basla = (kim, self.saat())
            p.toggle("lock")
        return True

    def _beklet(self):
        for o in list(self.oturumlar.values()):
            if o.rol == MISAFIR and not o.beklemede:
                o.beklemede = True
                self.birak(o, neden="sahip kontrolü geri aldı")

    def geri_al(self):
        self._beklet()

    def geri_ver(self, sahip):
        o = self.misafir()
        if o is None:
            raise Hata("yok", "Bağlı misafir yok.", 404)
        o.beklemede = False
        self.basla(sahip)

    def kol_aldi(self):
        """Araçla eşleşmiş oyun kolu sahibindir: kıpırdadığı an misafirin sürüşü biter."""
        if self.surucu and self.surucu.oturum.rol == MISAFIR:
            self._beklet()

    def duran_benim(self, o):
        return self.pilot.locked and self.duran == {o.kimlik}

    def _esitle(self):
        """Pilot bıraktı (süre aşımı) ya da aracı kol / takip kipi aldı: bu ekran artık sürücü değildir."""
        if self.surucu and self.pilot.source != "ws":
            self.surucu.sifir = False
            self.surucu, self.pilot.tavan = None, None

    def tick(self):
        """Pilot döngüsü her turda çağırır (50 Hz)."""
        now, p = self.saat(), self.pilot
        for o in [x for x in self.oturumlar.values() if x.bitis is not None and now >= x.bitis]:
            self.bitir(o, "sure")
        if self.davet and now >= self.davet["bitis"]:
            self.davet = None
        self.kod_acik()
        if not p.locked:
            self.duran.clear()
        elif not self.duran or self.duran & {"sahip", "dugme"}:    # düğmeden, koldan ya da sahipten gelen kilit
            self._beklet()
        self._esitle()
        b = self.surucu
        if b and b.oturum.rol == MISAFIR and now - self.son_komut > MISAFIR_SUS_SN:
            self.birak(neden="misafirden komut gelmiyor")
