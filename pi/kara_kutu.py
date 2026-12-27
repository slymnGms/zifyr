"""Kara kutu: sürüş kaydının dosya biçimi, depoları ve yazıcı iş parçacığı. Yalnız standart kitaplık; araca bağlayan kısım kara_kutu_bag.py.

Kural: sürüş döngüsü dosyaya hiç dokunmaz. ornek() / olay() belleğe ekler ve döner; diske yalnız yazıcı iş parçacığı yazar.
  * Tampon RAM'dedir (son ~45 sn), SD kart sürüş boyunca yazılmaz. Olay olunca öncesi ve sonrası bir dosyaya geçer.
  * USB bellek takılıysa ve araç hareket hâlindeyse son saniyeler ayrıca bellekteki kısa döngü dosyalarına yazılır:
    pil koparsa bir sonraki açılışta "Beklenmedik kapanma" kaydına dönüşür. SD karta döngü yazılmaz.
  * Dosya yalnız sona eklenir, her çerçevenin CRC'si vardır: güç kesilirse son bozuk çerçeve atılır, öncesi okunur.

Dosya (.zkk): çerçeve = 'ZK' + tip (1) + boy (u32) + zaman (f64, sn, monoton) + crc32 (u32) + içerik
  B başlık JSON · O ölçüm JSON · E olay JSON · G ön kamera JPEG · A arka kamera JPEG · S özet JSON; en sonda 'ZKSON' + özetin yeri (u64)."""
import collections
import json
import logging
import os
import re
import shutil
import struct
import subprocess
import threading
import time
import zlib
from pathlib import Path

import yerler

log = logging.getLogger("zifyr")
BAS = struct.Struct("<2scIdI")
SON = struct.Struct("<5sQ")
EN_BUYUK = 8_000_000
# Silme sırası soldan sağa: önce olağan kayıtlar, en son çarpma ve devrilme. Yıldızlılar hiç silinmez.
TURLER = {"kod": "Yeni hata kodu", "acil": "Acil durdurma", "guc": "Beklenmedik kapanma", "devrilme": "Devrilme", "carpma": "Çarpma",
          "elle": "Elle saklandı"}
ONCELIK = {"kod": 0, "acil": 0, "elle": 0, "guc": 1, "devrilme": 1, "carpma": 1}
AD_RE = re.compile(r"^(\d{6})-([a-z]+)\.zkk$")

VARSAYILAN = {
    "acik": True,
    "olcum_hz": 20, "kare_on": 5, "kare_arka": 2,           # saniyedeki ölçüm ve görüntü karesi
    "once_s": 20, "sonra_s": 15, "en_uzun_s": 120,          # olaydan önce / sonra; art arda olaylar aynı kayda eklenir
    "tampon_mb": 32,                                        # RAM'deki görüntü tamponunun üst sınırı
    "sd": {"klasor": "~/.local/share/zifyr/kayit", "kota_mb": 512, "bos_birak_mb": 1024},
    "usb": {"acik": True, "cihaz": "/dev/disk/by-label/ZIFYR", "baglama": "/mnt/zifyr-kayit", "kota_mb": 8192, "bos_birak_mb": 64,
            "dongu": True},
    "olay": {"carpma_g": 2.5, "ani_dur_mps2": 20.0, "teker_onay_s": 0.15, "teker_g": 1.5, "devrilme_deg": 60, "devrilme_s": 0.5, "stop_mps": 0.5,
             "kod_onem": ["K", "U"], "kod_ara_s": 60, "acilis_s": 6},
}


# --- Çerçeve ----------------------------------------------------------------
def gorulen_ekle(liste, etiket):
    """Ön kameranın gördüğü türler (on_goz.py: "kisi:yol,top:kenar") kaydın özetine bir kez yazılır: listede aranır. Yer burada tutulmaz."""
    for q in etiket.split(",") if etiket else ():
        tur = q.split(":")[0]
        if tur not in liste:
            liste.append(tur)


def cerceve(tip, t, veri):
    if not isinstance(veri, (bytes, bytearray)):
        veri = json.dumps(veri, ensure_ascii=False, separators=(",", ":")).encode()
    tip = tip.encode()
    return BAS.pack(b"ZK", tip, len(veri), t, zlib.crc32(veri, zlib.crc32(tip + struct.pack("<Id", len(veri), t)))) + veri


def tara(f, kare=False):
    """Sağlam çerçeveleri sırayla verir: (tip, t, içerik, yer). İlk bozuk çerçevede durur. kare=False: JPEG içeriği okunmaz (None)."""
    boy = os.fstat(f.fileno()).st_size
    yer = 0
    while True:
        f.seek(yer)
        b = f.read(BAS.size)
        if len(b) < BAS.size:
            return
        im, tip, n, t, crc = BAS.unpack(b)
        if im != b"ZK" or n > EN_BUYUK or yer + BAS.size + n > boy:
            return
        if tip in b"GA" and not kare:
            veri = None
        else:
            veri = f.read(n)
            if zlib.crc32(veri, zlib.crc32(tip + struct.pack("<Id", n, t))) != crc:
                return
        yield tip.decode(), t, veri, yer
        yer += BAS.size + n


def saglam_boy(yol):
    """Dosyanın sağlam kısmının uzunluğu (bütün CRC'ler okunur)."""
    son = 0
    with open(yol, "rb") as f:
        for tip, _t, v, yer in tara(f, kare=True):
            if tip == "S":
                break
            son = yer + BAS.size + len(v)
    return son


def klasor_yaz(yol):
    """Ad değişikliği de diske insin. FAT / exFAT'ta desteklenmeyebilir."""
    try:
        fd = os.open(yol, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass


class Dosya:
    """Yazılmakta olan kayıt: 000012-carpma.yaz → bitince .zkk."""

    def __init__(self, yol, baslik, t, fsync_s):
        self.yol, self.fsync_s = Path(yol), fsync_s
        self.f = open(self.yol, "xb", buffering=1 << 18)
        self.boy = 0
        self.t_sync = time.monotonic()
        self.ozet = {"t0": None, "t1": None, "olay": [], "n": 0, "kare": [0, 0], "kayip": 0, "gor": []}
        self.yaz("B", t, baslik)

    def yaz(self, tip, t, veri):
        c = cerceve(tip, t, veri)
        self.f.write(c)
        self.boy += len(c)
        z = self.ozet
        if tip in "OGA":
            z["t0"] = t if z["t0"] is None else min(z["t0"], t)
            z["t1"] = t if z["t1"] is None else max(z["t1"], t)
            if tip == "O":
                z["n"] += 1
                if isinstance(veri, dict) or b'"gor":"' in veri:            # yarım kayıt kurtarılırken ham gelir
                    gorulen_ekle(z["gor"], (veri if isinstance(veri, dict) else json.loads(veri)).get("gor"))
            else:
                z["kare"]["GA".index(tip)] += 1
        elif tip == "E":
            z["olay"].append([t, veri])

    def indir(self, zorla=False):
        self.f.flush()
        if zorla or time.monotonic() - self.t_sync >= self.fsync_s:
            os.fsync(self.f.fileno())
            self.t_sync = time.monotonic()

    def bitir(self, t):
        yer = self.boy
        self.yaz("S", t, self.ozet)
        self.f.write(SON.pack(b"ZKSON", yer))
        self.indir(True)
        self.f.close()
        son = self.yol.with_suffix(".zkk")
        os.replace(self.yol, son)
        klasor_yaz(son.parent)
        return son

    def birak(self):
        try:
            self.f.close()
        except OSError:
            pass


def ozet_oku(yol):
    """(başlık, özet, yarım mı). Sondaki özet yoksa ya da bozuksa dosya baştan taranır."""
    with open(yol, "rb") as f:
        ilk = next(tara(f), None)
        if ilk is None or ilk[0] != "B":
            raise ValueError("başlık okunamadı")
        baslik = json.loads(ilk[2])
        try:
            f.seek(-SON.size, os.SEEK_END)
            im, yer = SON.unpack(f.read(SON.size))
            if im == b"ZKSON":
                f.seek(yer)
                _, tip, n, t, crc = BAS.unpack(f.read(BAS.size))
                v = f.read(n) if tip == b"S" and n < EN_BUYUK else b""
                if tip == b"S" and zlib.crc32(v, zlib.crc32(tip + struct.pack("<Id", n, t))) == crc:
                    return baslik, json.loads(v), False
        except (OSError, struct.error, ValueError):
            pass
        z = {"t0": None, "t1": None, "olay": [], "n": 0, "kare": [0, 0], "kayip": 0, "gor": []}
        for tip, t, v, _y in tara(f):
            if tip in "OGA":
                z["t0"], z["t1"] = t if z["t0"] is None else z["t0"], t
                if tip == "O":
                    z["n"] += 1
                    if b'"gor":"' in v:
                        gorulen_ekle(z["gor"], json.loads(v).get("gor"))
                else:
                    z["kare"]["GA".index(tip)] += 1
            elif tip == "E":
                z["olay"].append([t, json.loads(v)])
        return baslik, z, True


# --- Depolar ------------------------------------------------------------------
class Depo:
    """Bir klasördeki kayıtlar. ad: 'sd' | 'usb'."""
    ETIKET = {"sd": "SD kart", "usb": "USB bellek"}

    def __init__(self, ad, klasor, kota_mb, bos_birak_mb, fsync_s=2.0):
        self.ad, self.klasor = ad, Path(yerler.yol(klasor))
        self.kota, self.bos_birak, self.fsync_s = int(kota_mb * 1e6), int(bos_birak_mb * 1e6), fsync_s
        self.hata_son = 0.0                                   # bu ana kadar kullanılmaz (yazma hatası)
        self.hazirlandi = False
        self._bellek = {}
        self._kilit = threading.Lock()

    def hazir(self):
        return True

    def ac(self, saat):
        """Klasörü kurar, yarım kalan dosyaları kurtarır. Hata: OSError."""
        self.klasor.mkdir(parents=True, exist_ok=True)
        for y in self.klasor.glob("*.sil"):
            y.unlink()
        for y in self.klasor.glob("*.yaz"):
            self._kurtar(y)
        self.hazirlandi = True

    def _kurtar(self, yol):
        n = saglam_boy(yol)
        ad = yol.with_suffix(".zkk")
        try:
            _b, z, _y = ozet_oku(yol)
        except (OSError, ValueError):
            z = None
        if not z or not z["n"] or ad.exists():
            yol.unlink()
            return
        with open(yol, "r+b") as f:
            f.truncate(n)
            os.fsync(f.fileno())
        os.replace(yol, ad)
        klasor_yaz(self.klasor)
        log.warning("Kara kutu: yarım kalan kayıt kurtarıldı (%s)", ad.name)

    def dosyalar(self):
        """[(no, tür, yol, boy, yıldız)], eskiden yeniye."""
        out, yildiz = [], set()
        try:
            with os.scandir(self.klasor) as d:
                for e in d:
                    m = AD_RE.match(e.name)
                    if m:
                        out.append((int(m[1]), m[2], Path(e.path), e.stat().st_size))
                    elif e.name.endswith(".yildiz"):
                        yildiz.add(e.name[:6])
        except OSError:
            return []
        return [(*x, f"{x[0]:06d}" in yildiz) for x in sorted(out)]

    def yeni_no(self):
        n = 0
        for e in os.listdir(self.klasor):
            if e[:6].isdigit():
                n = max(n, int(e[:6]))
        return n + 1

    def yer_ac(self, gerek):
        """gerek bayt için kota ve boş alan sağlar: önce olağan, sonra önemli kayıtlar, eskiden yeniye. Yıldızlılara dokunmaz."""
        ds = self.dosyalar()
        dolu, bos = sum(d[3] for d in ds), shutil.disk_usage(self.klasor).free
        sira = sorted((d for d in ds if not d[4]), key=lambda d: (ONCELIK.get(d[1], 0), d[0]))
        eksik = lambda: max(dolu + gerek - self.kota, gerek + self.bos_birak - bos)   # noqa: E731
        if eksik() > sum(d[3] for d in sira):
            return False                                     # hepsini silmek de yetmeyecekse hiçbirini silme
        for d in sira:
            if eksik() <= 0:
                break
            d[2].unlink()
            dolu, bos = dolu - d[3], bos + d[3]
            log.info("Kara kutu: yer açmak için silindi: %s", d[2].name)
        return eksik() <= 0

    def durum(self):
        ds = self.dosyalar()
        return {"adet": len(ds), "dolu_mb": round(sum(d[3] for d in ds) / 1e6, 1), "kota_mb": round(self.kota / 1e6),
                "bos_mb": round(shutil.disk_usage(self.klasor).free / 1e6)}

    # ---- okuma (web iş parçacıkları) ----
    def liste(self):
        out, gor = [], {}
        for no, tur, yol, boy, yildiz in self.dosyalar():
            k = (yol.name, boy)
            try:
                b, z, yarim = self._bellek.get(k) or ozet_oku(yol)
            except (OSError, ValueError, KeyError, TypeError):
                gor[k] = None
                out.append({"id": f"{self.ad}-{no:06d}", "yer": self.ad, "tur": tur, "ad": TURLER.get(tur, "Kayıt"), "bozuk": True,
                            "yildiz": yildiz, "boyut": boy, "zaman": None, "sure": 0, "kodlar": [], "olay": 0, "kare": 0, "yarim": True})
                continue
            gor[k] = (b, z, yarim)
            t_olay = z["olay"][0][0] if z["olay"] else z["t0"] or 0
            out.append({"id": f"{self.ad}-{no:06d}", "yer": self.ad, "tur": tur, "ad": TURLER.get(tur, "Kayıt"), "yildiz": yildiz, "boyut": boy,
                        "zaman": None if b.get("duvar") is None else round((b["duvar"] + t_olay - b["mono"]) * 1000),
                        "sure": round((z["t1"] or 0) - (z["t0"] or 0), 1), "kodlar": sorted({e["kod"] for _t, e in z["olay"] if e.get("kod")}),
                        "olay": len(z["olay"]), "anlar": [round(t, 2) for t, _e in z["olay"]], "oturum": b.get("oturum"), "kare": sum(z["kare"]), "gor": z.get("gor", []), "yarim": yarim, "kayip": z.get("kayip", 0)})
        self._bellek = {k: v for k, v in gor.items() if v}
        return out

    def bul(self, no):
        return next((d for d in self.dosyalar() if d[0] == no), None)

    def yildizla(self, no, acik):
        y = self.klasor / f"{no:06d}.yildiz"
        if acik:
            with open(y, "wb") as f:
                os.fsync(f.fileno())
        elif y.exists():
            y.unlink()
        klasor_yaz(self.klasor)

    def sil(self, no):
        """Geri alınabilir silme: .sil adını alır; bosalt() ya da sonraki açılış gerçekten siler."""
        d = self.bul(no)
        if not d:
            return False
        os.replace(d[2], d[2].with_suffix(".sil"))
        return True

    def geri_al(self, no):
        for y in self.klasor.glob(f"{no:06d}-*.sil"):
            os.replace(y, y.with_suffix(".zkk"))
            return True
        return False

    def bosalt(self, no):
        for y in self.klasor.glob(f"{no:06d}-*.sil"):
            y.unlink()
            (self.klasor / f"{no:06d}.yildiz").unlink(missing_ok=True)


class UsbDepo(Depo):
    """USB bellek. klasor_modu (benzetim ve test): bağlama yapılmaz, klasör varsa bellek takılı sayılır.
    durum_adi: yok | hazir | cikarildi (güvenle çıkarıldı, bellek çekilene kadar kullanılmaz) | hata"""

    def __init__(self, c, klasor=None):
        self.klasor_modu = klasor is not None
        self.bag = Path(klasor or c["baglama"])
        super().__init__("usb", self.bag / "zifyr-kayit", c["kota_mb"], c["bos_birak_mb"], fsync_s=1.0)
        self.cihaz = c["cihaz"]
        self.durum_adi, self.not_ = "yok", None

    def takili(self):
        return self.bag.is_dir() if self.klasor_modu else os.path.exists(self.cihaz)

    def bagli(self):
        return self.bag.is_dir() if self.klasor_modu else os.path.ismount(self.bag)

    def hazir(self):
        return self.durum_adi == "hazir" and self.bagli()

    def _komut(self, *k):
        r = subprocess.run(k, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=30)
        if r.returncode:
            raise OSError(r.stderr.decode(errors="replace").strip() or f"{k[0]} başarısız")

    def yokla(self, saat):
        """Saniyede bir, yazıcı iş parçacığında: takıldı mı, çıkarıldı mı?"""
        if not self.takili():
            if self.durum_adi != "yok":
                log.info("Kara kutu: USB bellek yok, SD karta geçildi")
                if not self.klasor_modu and self.bagli():     # çıkarmadan çekildi: ölü bağlamayı kaldır
                    try:
                        self._komut("umount", str(self.bag))
                    except (OSError, subprocess.SubprocessError):
                        pass
            self.durum_adi, self.not_, self.hazirlandi, self.hata_son = "yok", None, False, 0.0
            return
        if self.durum_adi == "cikarildi" or saat < self.hata_son:
            return
        if self.durum_adi != "hazir" or not self.bagli() or not self.hazirlandi:
            try:
                if not self.bagli():
                    self._komut("mount", str(self.bag))
                self.ac(saat)
                self.durum_adi, self.not_ = "hazir", None
                log.info("Kara kutu: USB bellek hazır")
            except (OSError, subprocess.SubprocessError) as exc:
                self.arizala(saat, exc)

    def arizala(self, saat, exc):
        if self.durum_adi != "hata":
            log.warning("Kara kutu: USB bellek kullanılamıyor (%s)", exc)
        self.durum_adi, self.not_, self.hata_son, self.hazirlandi = "hata", str(exc), saat + 20.0, False

    def ayir(self):
        try:
            if not self.klasor_modu and self.bagli():
                self._komut("umount", str(self.bag))
        except (OSError, subprocess.SubprocessError) as exc:
            log.warning("Kara kutu: bellek ayrılamadı (%s)", exc)
            return False
        self.durum_adi, self.hazirlandi = "cikarildi", False
        return True


# --- Yazıcı -------------------------------------------------------------------
class KaraKutu:
    GECIKME = 25.0                                           # yavaş belleğe tanınan süre (tamponda fazladan tutulan)
    PARCA_S, PARCA_ADET, BOSTA_S = 10.0, 4, 30.0             # USB döngü dosyaları; araç bu kadar durursa döngü silinir
    COP_S = 30.0                                             # silinen kayıt bu sürede geri alınabilir
    KAYIT_MB = 40                                            # yeni kayıt için ayrılan yer

    def __init__(self, c, sd, usb=None, saat=time.monotonic, duvar=time.time, thread=True):
        self.c, self.sd, self.usb, self.saat, self.duvar = c, sd, usb, saat, duvar
        self.kilit = threading.Lock()                        # yalnız tampon işlemleri; dosya işi sırasında asla tutulmaz
        self.n = 0
        self.olcum, self.kare = collections.deque(), collections.deque()
        self.kare_boy = 0
        self.istek = collections.deque()
        self.emir = collections.deque()                      # web'den gelen işler: (ad, değer)
        self.oturum = os.urandom(4).hex()
        self.acik = None                                     # açık kayıt: {d, depo, olaylar, bitis, n}
        self.dongu = None                                    # açık döngü parçası: {f, n, t}
        self.hareket_t = None
        self.cop = {}
        self.kayit_var = False
        self.sorun = None                                    # None | dolu | yazilamadi
        self.yavas_son = 0.0
        self.mesgul = None                                   # yazıcı bu andan beri diskte
        self._yokla = -10.0
        self._durum = {}
        self.gizli = lambda: False                           # gizlilik.py: açıkken tampondaki kare de yazılmaz
        self.cikarken = None                                 # bellek ayrılmadan önce çağrılır: aynı belleğe yazan bıraksın (video.py)
        self.dinle = None                                    # her olayda çağrılır: fn(t, olay) (surus_ozet.py)
        self.aktarma = None                                  # bilgisayara aktarmanın durumu (kayit_aktar.py)
        self.kapaniyor = False
        self.uyan = threading.Event()
        self.thread = None
        if thread:
            self.thread = threading.Thread(target=self._kos, name="kara-kutu", daemon=True)
            self.thread.start()

    # ---- sürüş tarafı: yalnız belleğe ekler ----
    def _ekle(self, q, t, tip, veri):
        with self.kilit:
            self.n += 1
            q.append((self.n, t, tip, veri))
            sinir = t - self.c["once_s"] - self.GECIKME
            while self.olcum and self.olcum[0][1] < sinir:
                self.olcum.popleft()
            if tip in "GA":
                self.kare_boy += len(veri)
            while self.kare and (self.kare[0][1] < sinir or self.kare_boy > self.c["tampon_mb"] * 1e6):
                self.kare_boy -= len(self.kare.popleft()[3])
            return self.n

    def ornek(self, t, d):
        if abs(d.get("v") or 0) > 0.1 or abs(d.get("g") or 0) > 0.02:
            self.hareket_t = t
        self._ekle(self.olcum, t, "O", d)

    def goruntu(self, yon, t, jpeg):
        self._ekle(self.kare, t, "G" if yon == "on" else "A", jpeg)

    def olay(self, tur, t, metin=None, kod=None):
        e = {"tur": tur, "ad": TURLER[tur], **({"metin": metin} if metin else {}), **({"kod": kod} if kod else {})}
        self._ekle(self.olcum, t, "E", e)
        self.istek.append((t, e))
        self.kayit_var = True                                # ekranda hemen görünsün
        if self.dinle:
            self.dinle(t, e)
        self.uyan.set()

    # ---- yazıcı ----
    def _kos(self):
        while not self.kapaniyor:
            self.uyan.wait(0.25)
            self.uyan.clear()
            try:
                self.adim()
            except Exception:                                # yazıcı ölmesin: kayıt yan iştir, sürüşü etkilemez
                log.exception("Kara kutu: beklenmeyen hata")
                self.mesgul = None
                time.sleep(1.0)

    def adim(self):
        t = self.saat()
        self.mesgul = t
        try:
            if t - self._yokla >= 1.0:
                self._yokla = t
                self._depolar(t)
            while self.emir:
                ad, deger = self.emir.popleft()
                getattr(self, "_emir_" + ad)(t, deger)
            while self.istek:
                self._olay(*self.istek.popleft())
            if self.acik:
                self._kaydet(t)
            else:
                self._dongu(t)
            for k, son in list(self.cop.items()):
                if t >= son:
                    del self.cop[k]
                    try:
                        self.depo(k[0]).bosalt(k[1])
                    except OSError:
                        pass
        finally:
            sure = self.saat() - t
            if sure > 2.0:
                self.yavas_son = self.saat() + 60.0
            self.kayit_var = bool(self.acik or self.istek)
            self.mesgul = None

    def depo(self, ad):
        return self.usb if ad == "usb" else self.sd

    def _depolar(self, t):
        if self.usb:
            once = self.usb.hazirlandi
            self.usb.yokla(t)
            if self.usb.hazir() and not once:
                self._dongu_kurtar(t)
        if not self.sd.hazirlandi and t >= self.sd.hata_son:
            try:
                self.sd.ac(t)
            except OSError as exc:
                self.sd.hata_son = t + 20.0
                log.warning("Kara kutu: SD klasörü açılamadı (%s)", exc)
        d = {}
        for dp in (self.usb, self.sd):
            if dp and dp.hazir() and dp.hazirlandi:
                try:
                    d[dp.ad] = dp.durum()
                except OSError:
                    pass
        self._durum = d

    def _adaylar(self, t):
        return [d for d in (self.usb, self.sd) if d and d.hazir() and d.hazirlandi and t >= d.hata_son]

    def _tampon(self, n0):
        with self.kilit:
            a = [x for x in self.olcum if x[0] > n0] + [x for x in self.kare if x[0] > n0]
        return sorted(a)

    def _baslik(self, t):
        w = self.duvar()
        # Pi'nin saati ağ ya da pilli RTC olmadan yanlış olabilir: 2026'dan eskiyse tarih yazılmaz
        return {"surum": 1, "oturum": self.oturum, "mono": t, "duvar": w if w > 1767225600 else None,
                "once_s": self.c["once_s"], "sonra_s": self.c["sonra_s"]}

    def _olay(self, t, e):
        a = self.acik
        if a:
            a["bitis"] = min(a["olaylar"][0][0] + self.c["en_uzun_s"], t + self.c["sonra_s"])
            a["olaylar"].append((t, e))
            if e["tur"] == "elle":
                self._yildiz(a)
            return
        self._ac([(t, e)], t + self.c["sonra_s"])

    def _yildiz(self, a):
        try:
            a["depo"].yildizla(a["no"], True)
        except OSError as exc:
            log.warning("Kara kutu: kayıt işaretlenemedi (%s)", exc)

    def _ac(self, olaylar, bitis):
        """Kaydı ilk uygun depoda açar ve tamponu yazar; USB olmazsa SD."""
        now = self.saat()
        self.acik, self.sorun = None, "yazilamadi"
        for depo in self._adaylar(now):
            d = None
            try:
                if not depo.yer_ac(int(self.KAYIT_MB * 1e6)):
                    self.sorun = "dolu"
                    log.warning("Kara kutu: %s dolu, silinebilecek kayıt yok", depo.ETIKET[depo.ad])
                    continue
                no = depo.yeni_no()
                d = Dosya(depo.klasor / f"{no:06d}-{olaylar[0][1]['tur']}.yaz", self._baslik(now), now, depo.fsync_s)
                bas = olaylar[0][0] - self.c["once_s"]
                ilk = [x for x in self._tampon(0) if x[1] >= bas]
                self.acik = {"d": d, "depo": depo, "no": no, "olaylar": olaylar, "bitis": bitis, "n": ilk[0][0] - 1 if ilk else self.n}
                self.sorun = None
                if any(e["tur"] == "elle" for _t, e in olaylar):
                    self._yildiz(self.acik)
                self._yaz(self.acik, zorla=True)
                self._dongu_sil()
                log.info("Kara kutu: %s, kayıt %s", olaylar[0][1]["ad"], depo.ETIKET[depo.ad])
                return
            except OSError as exc:
                if d:
                    d.birak()
                self.acik = None
                self._ariza(depo, exc)
                self.sorun = "yazilamadi"

    def _ariza(self, depo, exc):
        if isinstance(depo, UsbDepo):
            depo.arizala(self.saat(), exc)
        else:
            depo.hata_son, depo.hazirlandi = self.saat() + 20.0, False
            log.warning("Kara kutu: SD karta yazılamadı (%s)", exc)

    def _yaz(self, a, zorla=False):
        hepsi = self._tampon(a["n"])
        if hepsi:
            a["d"].ozet["kayip"] += hepsi[-1][0] - a["n"] - len(hepsi)      # bellek yetişemedi, tampondan düştü
            a["n"] = hepsi[-1][0]
        for _n, t, tip, veri in hepsi:
            if t <= a["bitis"] and not (tip in "GA" and self.gizli()):
                a["d"].yaz(tip, t, veri)
        a["d"].indir(zorla)

    def _kaydet(self, t):
        a = self.acik
        try:
            if a["depo"] is self.usb and not self.usb.hazir():
                raise OSError("bellek çıkarıldı")
            self._yaz(a)
            if t >= a["bitis"] or a["d"].boy > 4 * self.KAYIT_MB * 1e6:
                self._bitir(t)
        except OSError as exc:                               # olay tampondayken öbür depoya baştan yaz
            a["d"].birak()
            self._ariza(a["depo"], exc)
            self._ac(a["olaylar"], a["bitis"])

    def _bitir(self, t):
        a = self.acik
        a["d"].bitir(t)
        self.acik = None
        self._yokla = -10.0

    # ---- USB döngüsü: yalnız ani güç kesilmesine karşı ----
    def _dongu(self, t):
        u = self.usb
        if not u or not self.c["usb"]["dongu"] or not u.hazir() or t < u.hata_son:
            if self.dongu:
                self.dongu["d"].birak()
                self.dongu = None
            return
        if self.hareket_t is None or t - self.hareket_t > self.BOSTA_S:
            if self.dongu:
                self._dongu_sil()
            return
        try:
            g = self.dongu
            if g is None or t - g["t"] >= self.PARCA_S:
                k = u.klasor / "dongu"
                k.mkdir(exist_ok=True)
                if g is None and not u.yer_ac(int(self.KAYIT_MB * 1e6)):
                    return
                if g:
                    g["d"].indir(True)
                    g["d"].birak()
                sira = g["sira"] + 1 if g else 0
                n = g["n"] if g else self.n
                self.dongu = g = {"d": Dosya(k / f"{self.oturum}-{sira:06d}.zkd", self._baslik(t), t, 1.0), "t": t, "n": n, "sira": sira}
                eski = k / f"{self.oturum}-{sira - self.PARCA_ADET:06d}.zkd"
                eski.unlink(missing_ok=True)
            for n, tt, tip, veri in self._tampon(g["n"]):
                if not (tip in "GA" and self.gizli()):
                    g["d"].yaz(tip, tt, veri)
                g["n"] = n
            g["d"].indir()
        except OSError as exc:
            if self.dongu:
                self.dongu["d"].birak()
                self.dongu = None
            self._ariza(u, exc)

    def _dongu_sil(self):
        if self.dongu:
            self.dongu["d"].birak()
            self.dongu = None
        if self.usb and self.usb.hazir():
            shutil.rmtree(self.usb.klasor / "dongu", ignore_errors=True)

    def _dongu_kurtar(self, t):
        """Önceki oturum düzgün kapanmadıysa döngüdeki son saniyeler tek kayda çevrilir."""
        u, k = self.usb, self.usb.klasor / "dongu"
        try:
            yollar = sorted(k.glob("*.zkd"), key=lambda p: (p.stat().st_mtime, p.name)) if k.is_dir() else []
            yollar = [p for p in yollar if not p.name.startswith(self.oturum)]
            if yollar:
                son = yollar[-1].name.split("-")[0]
                yollar = [p for p in yollar if p.name.startswith(son)]
                b = ozet_oku(yollar[0])[0]
                if u.yer_ac(int(self.KAYIT_MB * 1e6)):
                    d, t1 = Dosya(u.klasor / f"{u.yeni_no():06d}-guc.yaz", b, b["mono"], 5.0), b["mono"]
                    for p in yollar:
                        with open(p, "rb") as f:
                            for tip, tt, v, _y in tara(f, kare=True):
                                if tip in "OGA":
                                    d.yaz(tip, tt, bytes(v))
                                    t1 = max(t1, tt)
                    d.yaz("E", t1, {"tur": "guc", "ad": TURLER["guc"], "metin": "Kayıt burada kesildi"})
                    d.bitir(t1)
                    log.warning("Kara kutu: önceki sürüş beklenmedik biçimde kapanmış, son saniyeler kurtarıldı")
            shutil.rmtree(k, ignore_errors=True)
        except (OSError, ValueError, KeyError) as exc:
            log.warning("Kara kutu: döngü kurtarılamadı (%s)", exc)
            shutil.rmtree(k, ignore_errors=True)

    # ---- web'den gelen işler (yazıcıda çalışır) ----
    def iste(self, ad, sure=10.0, **kw):
        """İşi yazıcıya verir ve sonucunu bekler (sürüş döngüsünden çağrılmaz). Zaman aşımı: TimeoutError."""
        son = {"ev": threading.Event(), **kw}
        self.emir.append((ad, son))
        self.uyan.set()
        if not son["ev"].wait(sure):
            raise TimeoutError
        if "hata" in son:
            raise son["hata"]
        return son.get("sonuc")

    def _emir(self, f, s):
        try:
            s["sonuc"] = f()
        except Exception as exc:
            s["hata"] = exc
        s["ev"].set()

    def _emir_cikar(self, t, s):
        def f():
            u = self.usb
            if not u or u.durum_adi not in ("hazir", "hata"):
                return False
            if self.acik and self.acik["depo"] is u:
                self._yaz(self.acik)
                self._bitir(t)
            self._dongu_sil()
            if self.cikarken:
                self.cikarken()
            tamam = u.ayir()
            self._yokla = -10.0
            return tamam
        self._emir(f, s)

    def _emir_sil(self, t, s):
        def f():
            d = self.depo(s["yer"])
            tamam = bool(d) and d.hazir() and d.sil(s["no"])
            if tamam:
                self.cop[(s["yer"], s["no"])] = t + self.COP_S
                self.sorun = None
            return tamam
        self._emir(f, s)

    def _emir_geri(self, t, s):
        def f():
            d = self.depo(s["yer"])
            self.cop.pop((s["yer"], s["no"]), None)
            return bool(d) and d.hazir() and d.geri_al(s["no"])
        self._emir(f, s)

    def _emir_yildiz(self, t, s):
        def f():
            d = self.depo(s["yer"])
            if not d or not d.hazir() or not d.bul(s["no"]):
                return False
            d.yildizla(s["no"], s["acik"])
            return True
        self._emir(f, s)

    # ---- durum ----
    def takiliyor(self):
        m = self.mesgul
        return m is not None and self.saat() - m > 5.0

    def durum(self):
        """Hazır tutulan bilgiler; dosyaya gitmez."""
        a, u, t = self.acik, self.usb, self.saat()
        yer = a["depo"].ad if a else next((d.ad for d in self._adaylar(t)), None) if u is None or not self.takiliyor() else None
        return {"kaydediyor": self.kayit_var, "yer": yer, "usb": u.durum_adi if u else "yok",
                "sorun": "takildi" if self.takiliyor() else self.sorun or ("yavas" if t < self.yavas_son else None), "depo": self._durum,
                **({"aktarma": self.aktarma} if self.aktarma else {})}

    def kapat(self, sure=5.0):
        """Düzgün kapanış: açık kayıt tamamlanır, döngü silinir. Bellek takılmışsa sure kadar beklenir."""
        self.kapaniyor = True
        self.uyan.set()
        if self.thread:
            self.thread.join(sure)
            if self.thread.is_alive():
                log.warning("Kara kutu: bellek yanıt vermiyor, kayıt yarım kalabilir")
                return
        try:
            while self.istek:
                self._olay(*self.istek.popleft())
            if self.acik:
                self._yaz(self.acik)
                self._bitir(self.saat())
            self._dongu_sil()
        except OSError as exc:
            log.warning("Kara kutu: kapanışta yazılamadı (%s)", exc)
