# -*- coding: utf-8 -*-
"""Sürerken fotoğraf (surus-konforu.md § 5): ön kameradan tek kare. Çekim, sıkıştırma ve diske yazma kendi iş
parçacığındadır; sürüş çevrimi ve canlı görüntü beklemez.

CSI kamera iki akışla açılır: küçük akış canlı görüntü, büyük akış fotoğraf (csi_ayar). Kamera kipi hiç değişmez, bu yüzden
çekimde görüntü durmaz. USB kamera aynı anda tek çözünürlük verir: fotoğraf canlı görüntünün çözünürlüğündedir.
Dosyaya konum YAZILMAZ; kameranın kattığı EXIF / XMP / yorum bölümleri de silinir (temizle)."""
import concurrent.futures
import logging
import os
import re
import shutil
import struct
import threading
import time
from pathlib import Path

import yerler

log = logging.getLogger("zifyr")
AD = re.compile(r"^zifyr-\d{8}-\d{6}(-\d{1,3})?\.jpg$")


# --- JPEG -------------------------------------------------------------------
def temizle(j):
    """EXIF (GPS), XMP, üretici ve yorum bölümlerini çıkarır; görüntü verisine dokunmaz. Dönüş: (jpeg, (en, boy))."""
    if j[:2] != b"\xff\xd8":
        raise ValueError("kare JPEG değil")
    out, i, boyut = [j[:2]], 2, None
    while i + 4 <= len(j):
        if j[i] != 0xFF:
            raise ValueError("JPEG bölümü bozuk")
        m = j[i + 1]
        if m == 0xFF:                                        # dolgu
            i += 1
            continue
        n = struct.unpack(">H", j[i + 2:i + 4])[0]
        if n < 2 or i + 2 + n > len(j):
            raise ValueError("JPEG yarım")
        if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
            boyut = struct.unpack(">HH", j[i + 5:i + 9])[::-1]
        if m == 0xDA:                                        # görüntü verisi
            son = j.rfind(b"\xff\xd9")
            if son < i or boyut is None:
                raise ValueError("JPEG yarım")
            return b"".join(out) + j[i:son + 2], tuple(boyut)
        gizli = m == 0xFE or 0xE1 <= m <= 0xEF and m != 0xEE and not (m == 0xE2 and j[i + 4:i + 15] == b"ICC_PROFILE")
        if not gizli:                                        # 0xEE: Adobe renk bilgisi, çözmek için gerekir
            out.append(j[i:i + 2 + n])
        i += 2 + n
    raise ValueError("JPEG yarım")


# --- CSI kamera (picamera2). Araçta DENENMEDİ --------------------------------
def foto_boyutu(kipler, akis, fps):
    """Kare hızını düşürmeden alınabilen en büyük boyut, canlı akışla aynı en-boy oranında (iki akış aynı kırpmayı paylaşır)."""
    uygun = [k["size"] for k in kipler if k.get("fps", 0) >= fps * 1.05]
    if not uygun:
        return None
    w, h = max(uygun, key=lambda s: s[0] * s[1])
    o = akis[0] / akis[1]
    w, h = (h * o, h) if w / h > o else (w, w / o)
    w, h = int(w) // 16 * 16, int(h) // 2 * 2
    return (w, h) if w > akis[0] else None


def csi_ayar(cam, size, fps, kw):
    """İki akışlı ayar; kamera buna uygun değilse None (tek akış, fotoğraf canlı görüntünün boyutunda)."""
    try:
        b = foto_boyutu(cam.sensor_modes, size, fps)
        if b is None:
            return None
        log.info("Fotoğraf boyutu: %d×%d", *b)
        return cam.create_video_configuration(main={"size": b, "format": "BGR888"}, lores={"size": size}, encode="lores",
                                              buffer_count=4, controls={"FrameRate": fps}, **kw)
    except Exception as exc:
        log.warning("Büyük fotoğraf akışı açılamadı (%s): fotoğraf canlı görüntünün boyutunda", exc)
        return None


def csi_kare(cam):
    """Büyük akıştan bir kare → JPEG. Kamera akışı sürer; sıkıştırma (simplejpeg) Python kilidini bırakır."""
    r = cam.capture_request(wait=2.0)
    try:
        a = r.make_array("main")
    finally:
        r.release()
    try:
        import numpy
        import simplejpeg
        return simplejpeg.encode_jpeg(numpy.ascontiguousarray(a), quality=92, colorspace="RGB")
    except ImportError:
        import io
        from PIL import Image
        b = io.BytesIO()
        Image.fromarray(a).save(b, "JPEG", quality=92)
        return b.getvalue()


# --- Depo --------------------------------------------------------------------
class Fotograf:
    def __init__(self, c, cam=None, clock=time.time):
        self.c, self.cam, self.clock = c, cam, clock
        self.yer = Path(yerler.yol(c["klasor"]))
        self.cop = {}                                        # ad → silinme anı (monotonic)
        self.sayi = self.bayt = 0
        self.is_ = concurrent.futures.ThreadPoolExecutor(2, thread_name_prefix="foto")
        self.kilit = threading.Lock()                        # aynı anda tek çekim
        self._t, self.hazir = -1e9, threading.Event()
        if cam is None:
            self.hazir.set()
        else:
            self.is_.submit(self._ac)

    def _ac(self):
        try:
            for a in (self.yer, self.yer / ".cop", self.yer / ".kucuk"):
                a.mkdir(parents=True, exist_ok=True)
            for f in list((self.yer / ".cop").glob("*.jpg")) + list(self.yer.glob("*.yeni")):
                f.unlink()                                   # önceki açılışta silinmiş ya da yarım kalmış
            self._say()
        except OSError as exc:
            log.warning("Fotoğraf klasörü açılamadı: %s", exc)
        finally:
            self.hazir.set()

    def _hep(self):
        return sorted((f for f in self.yer.glob("zifyr-*.jpg") if AD.match(f.name)), reverse=True) if self.yer.is_dir() else []

    def _say(self):
        x = [f.stat().st_size for f in self._hep()]
        self.sayi, self.bayt = len(x), sum(x)

    @property
    def dolu(self):
        return self.sayi >= self.c["en_cok"] or self.bayt >= self.c["kota_mb"] * 1e6

    def _kare(self):
        """Düğmeye basıldıktan SONRA gelen kare."""
        if hasattr(self.cam, "foto"):
            return self.cam.foto()
        if getattr(self.cam, "gizli", False):
            raise OSError("Gizlilik açık, kameralar kapalı")
        eski, bitis = self.cam.frame, time.monotonic() + 1.5
        while time.monotonic() < bitis:
            k = self.cam.wait(0.3)
            if k is not None and k is not eski:
                return k
        raise OSError("Kamera yanıt vermiyor")

    def cek(self):
        """İş parçacığında çalışır. Dönüş: dosya kaydı; olmazsa ekran metniyle OSError."""
        if self.cam is None:
            raise OSError("Fotoğraf için ön kamera gerekir")
        if not self.kilit.acquire(blocking=False):
            raise OSError("Fotoğraf çekiliyor")
        try:
            self.hazir.wait(5)                               # açılış temizliği yarım dosyaları siler
            if self.dolu:                                    # eskiler kendiliğinden silinmez: kişinin fotoğrafları
                raise OSError("Fotoğraf alanı dolu, önce birkaçını sil")
            self.yer.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(self.yer).free < self.c["bos_mb"] * 1e6:
                raise OSError("Aracın diskinde yer kalmadı")
            try:
                j, boyut = temizle(self._kare())
            except ValueError as exc:
                log.warning("fotoğraf: %s", exc)
                raise OSError("Kare bozuk geldi, yeniden dene") from exc
            if getattr(self.cam, "gizli", False):            # kare alındıktan sonra perde indi
                raise OSError("Gizlilik açık, kameralar kapalı")
            ad = time.strftime("zifyr-%Y%m%d-%H%M%S", time.localtime(self.clock()))
            f, n = self.yer / f"{ad}.jpg", 1
            while f.exists() or (self.yer / ".cop" / f.name).exists():
                n += 1
                f = self.yer / f"{ad}-{n}.jpg"
            g = f.with_suffix(".yeni")
            with open(g, "wb") as d:
                d.write(j)
                d.flush()
                os.fsync(d.fileno())
            os.replace(g, f)
            self.sayi, self.bayt = self.sayi + 1, self.bayt + len(j)
            return self._kayit(f, boyut)
        finally:
            self.kilit.release()

    @staticmethod
    def _kayit(f, boyut=None):
        s = f.stat()
        if boyut is None:
            with open(f, "rb") as d:
                try:
                    boyut = _boyut(d.read(65536))
                except ValueError:
                    boyut = None
        return {"ad": f.name, "saat": int(s.st_mtime), "bayt": s.st_size, "en": boyut and boyut[0], "boy": boyut and boyut[1]}

    def liste(self):
        self._say()
        return {"foto": [self._kayit(f) for f in self._hep()], "sayi": self.sayi, "bayt": self.bayt, "en_cok": self.c["en_cok"],
                "kota_mb": self.c["kota_mb"], "dolu": self.dolu}

    def sil(self, ad):
        """Çöpe taşır; geri_al_s boyunca geri alınabilir."""
        f = self.yol(ad)
        if f is None:
            return False
        (self.yer / ".cop").mkdir(exist_ok=True)
        os.replace(f, self.yer / ".cop" / ad)
        self.cop[ad] = time.monotonic()
        self._say()
        return True

    def geri_al(self, ad):
        if not (isinstance(ad, str) and AD.match(ad)) or self.cop.pop(ad, None) is None:
            return False
        os.replace(self.yer / ".cop" / ad, self.yer / ad)
        self._say()
        return True

    def cop_bosalt(self, now):
        for ad in [a for a, t in list(self.cop.items()) if now - t > self.c["geri_al_s"]]:
            if self.cop.pop(ad, None) is not None:
                for f in (self.yer / ".cop" / ad, self.yer / ".kucuk" / ad):
                    try:
                        f.unlink()
                    except OSError:
                        pass

    def adim(self, now):
        if self.cop and now - self._t > 5:
            self._t = now
            self.is_.submit(self.cop_bosalt, now)

    def yol(self, ad):
        if not (isinstance(ad, str) and AD.match(ad)):
            return None
        f = self.yer / ad
        return f if f.is_file() else None

    def kucuk(self, ad):
        """Liste için küçük kopya; yapılamazsa asıl dosya."""
        f = self.yol(ad)
        if f is None:
            return None
        k = self.yer / ".kucuk" / ad
        if k.is_file():
            return k
        try:
            from PIL import Image
            with Image.open(f) as im:
                im.draft("RGB", (480, 480))
                im.thumbnail((480, 480))
                k.parent.mkdir(exist_ok=True)
                im.convert("RGB").save(k, "JPEG", quality=78)
            return k
        except Exception:
            return f

    def kapat(self):
        self.is_.shutdown(wait=True)
        self.cop_bosalt(float("inf"))


def _boyut(bas):
    """Dosyanın başından en × boy (görüntü verisine kadar okumak yeter)."""
    i = 2
    while i + 9 <= len(bas) and bas[i] == 0xFF:
        m = bas[i + 1]
        if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
            return tuple(struct.unpack(">HH", bas[i + 5:i + 9])[::-1])
        i += 2 + struct.unpack(">H", bas[i + 2:i + 4])[0]
    raise ValueError("boyut yok")
