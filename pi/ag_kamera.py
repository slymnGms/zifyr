# -*- coding: utf-8 -*-
"""Ağdan gelen kameralar (../kamera-modulu.md): dört kamera küçük Linux modülünde, modülden Pi'ye tek ağ kablosu. "camera": "ag" ile açılır; varsayılan değildir.
USB ve CSI yolları değişmez. Yayın servisi modülde çalışır (kam_yayin.py).

Yüz zifyr.UsbCamera ile aynıdır (frame, wait, kare_t, close), iki farkla:
  * kare_t karenin Pi'ye GELDİĞİ değil modülde ÇEKİLDİĞİ andır. İki saat ayrıdır; fark, gerçek yaştan küçük çıkmayacak biçimde hesaplanır (Saat).
  * TAZE_S'den yaşlı kare hiç verilmez: geç gelen, donan ve kopan yayının hepsi aynı görünür, kare yoktur.
Görüntüyle sürerken gazı kesen kural burada değil koruma.Goruntu'dadır (0,5 sn) ve kare_t'ye bakar; bu dosya onu yalnız besler.
İki ayrı süreçle, sahte kameralarla denendi. Gerçek modülde DENENMEDİ."""
import collections
import copy
import http.client
import json
import logging
import threading
import time

import kam_yayin
import yan_kamera

log = logging.getLogger("zifyr")
TAZE_S = 0.5                                     # koruma.goruntu.donuk_sn ile aynı: bundan yaşlı kare kimseye verilmez
BAGLAN_S, SUS_S = 1.0, 1.0                       # bağlanma süresi; kare gelmeyince bağlantıyı yenileten süre
BEKLE_S, BEKLE_EN_COK_S = 0.2, 2.0
SAAT_ARA_S, SAAT_PENCERE, SAAT_ESKI_S = 0.5, 20, 3.0
SAAT_PAY_S = 0.005                               # bundan çok gelecekte görünen kare: saat eşlemesi bozuk, kare sayılmaz
VARSAYILAN = {"adres": "192.168.77.2", "port": 8090, "kendi": "192.168.77.1"}      # kendi: Pi'nin o hattaki adresi; bağlantı yalnız oradan çıkar


def ayar(cfg):
    a = copy.deepcopy(VARSAYILAN)
    for k, v in (cfg.get("ag_kamera") or {}).items():
        if k not in a:
            raise ValueError(f"ag_kamera: {k} tanınmıyor")
        a[k] = v
    try:
        a["adres"], a["kendi"] = kam_yayin.ozel_adres(a["adres"]), kam_yayin.ozel_adres(a["kendi"], "kendi")
    except ValueError as exc:
        raise ValueError(f"ag_kamera.{exc}") from None
    if not (isinstance(a["port"], int) and not isinstance(a["port"], bool) and 1 <= a["port"] <= 65535):
        raise ValueError("ag_kamera: port 1–65535 olmalı")
    return a


def secili(cfg):
    return cfg["camera"] == "ag"


def _baglan(a, sure=BAGLAN_S):
    return http.client.HTTPConnection(a["adres"], a["port"], timeout=sure, source_address=(a["kendi"], 0))


def durum(a):
    """Modülün /durum yanıtı; ulaşılamazsa OSError."""
    b = _baglan(a)
    try:
        b.request("GET", "/durum")
        r = b.getresponse()
        if r.status != 200:
            raise OSError(f"modül {r.status} yanıtı verdi")
        return json.loads(r.read(65536))
    except (http.client.HTTPException, ValueError) as exc:
        raise OSError(f"modülün yanıtı anlaşılmadı: {exc}") from None
    finally:
        b.close()


class Saat:
    """Modülün saatini Pi'nin saatine çevirir. Soru p0'da çıktı, modül m1'de yanıtladı: m1 anı p0'dan önce olamaz, yani fark ≥ p0 − m1. En büyük alt sınır
    kullanılır; kare olduğundan genç görünmez, en çok hattın gidiş süresi kadar yaşlı görünür. Örnekler 10 sn'lik pencerededir (saatlerin kayması < 1 ms, T)."""

    def __init__(self, a, saat=time.monotonic):
        self.a, self.saat = a, saat
        self.kilit = threading.Lock()
        self.acilis, self.ornek, self.son = None, collections.deque(maxlen=SAAT_PENCERE), -1e9
        self.kapan = threading.Event()
        self.is_ = None

    def basla(self):
        self.is_ = threading.Thread(target=self._kos, name="ag-saat", daemon=True)
        self.is_.start()
        return self

    def ekle(self, acilis, p0, m1, p2):
        with self.kilit:
            if acilis != self.acilis:                        # modül yeniden açıldı: eski fark geçersiz
                self.acilis = acilis
                self.ornek.clear()
            self.ornek.append(p0 - m1)
            self.son = p2

    def cevir(self, acilis, m):
        """Modülün m anı, Pi saatiyle; eşleme yoksa ya da eskiyse None."""
        with self.kilit:
            if acilis is None or acilis != self.acilis or not self.ornek or self.saat() - self.son > SAAT_ESKI_S:
                return None
            return m + max(self.ornek)

    def _kos(self):
        b = None
        while not self.kapan.is_set():
            try:
                if b is None:
                    b = _baglan(self.a)
                    b.connect()
                p0 = self.saat()
                b.request("GET", "/saat")
                d = json.loads(b.getresponse().read(4096))
                self.ekle(str(d["acilis"]), p0, float(d["t"]), self.saat())
                self.kapan.wait(SAAT_ARA_S if len(self.ornek) >= 4 else 0.05)
            except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
                if b is not None:
                    b.close()
                b = None
                self.kapan.wait(BEKLE_S)
        if b is not None:
            b.close()

    def close(self):
        self.kapan.set()


class Modul:
    """Modüle giden ortak saat bağlantısı: ilk kamerayla açılır, son kamerayla kapanır."""

    def __init__(self, a):
        self.a, self.saat, self.n, self.kilit = a, None, 0, threading.Lock()

    def al(self):
        with self.kilit:
            self.n += 1
            if self.saat is None:
                self.saat = Saat(self.a).basla()
            return self.saat

    def birak(self):
        with self.kilit:
            self.n -= 1
            if self.n == 0:
                self.saat.close()
                self.saat = None


class AgKamera:
    ham = None                                               # USB kameradaki ikinci akış burada yok: yayın zaten kameranın kendi karesidir

    def __init__(self, modul, ad):
        self.modul, self.ad, self.saat = modul, ad, modul.al()
        self.cond = threading.Condition()
        self._kare, self.kare_t, self.sira = None, None, None
        self.sayac = collections.Counter()                   # kare, gec, atlanan, ayni, saatsiz, baglanti
        self.kapan, self.hata, self._b = threading.Event(), None, None
        self.is_ = threading.Thread(target=self._kos, name=f"ag-{ad}", daemon=True)
        self.is_.start()

    @property
    def cekim_t(self):
        """Son karenin çekildiği an (isaret.py): kareyi alan, onu aldığı anda çekilmiş saymasın."""
        return self.kare_t

    @property
    def frame(self):
        with self.cond:
            return self._kare if self._kare is not None and time.monotonic() - self.kare_t <= TAZE_S else None

    def wait(self, timeout=1.0):
        with self.cond:
            return self._kare if self.cond.wait(timeout) and time.monotonic() - self.kare_t <= TAZE_S else None      # donmuş kare yeni diye verilmez

    def _al(self, acilis, sira, m, jpeg):
        """Gelen kare. Dönüş: yeni sayıldı mı."""
        if self.sira is not None and acilis == self.sira[0]:
            if sira <= self.sira[1]:
                self.sayac["ayni"] += 1
                return False
            self.sayac["atlanan"] += sira - self.sira[1] - 1
        self.sira = (acilis, sira)
        if jpeg == self._kare:                               # sıra ilerliyor ama görüntü bayt bayt aynı: kamera takılmış, gerçek görüntüde gürültü hep değişir
            self.sayac["ayni"] += 1
            return False
        t, now = self.saat.cevir(acilis, m), time.monotonic()
        if t is None or t > now + SAAT_PAY_S:
            self.sayac["saatsiz"] += 1
            return False
        if now - t > TAZE_S:
            self.sayac["gec"] += 1
            return False
        with self.cond:
            if self.kare_t is not None and t <= self.kare_t:      # saat eşlemesi inceldi ya da modül yeniden açıldı: zaman geri gitmez
                self.sayac["ayni"] += 1
                return False
            self._kare, self.kare_t = jpeg, t
            self.sayac["kare"] += 1
            self.cond.notify_all()
        return True

    def _oku(self, r):
        """Bir parça: (sıra, zaman, jpeg). Biçim bozuksa OSError: bağlantı yenilenir."""
        bas = {}
        for _ in range(16):
            s = r.readline(512)
            if not s:
                raise OSError("yayın kapandı")
            s = s.strip()
            if not s:
                if bas:
                    break
                continue
            if b":" in s:
                k, v = s.split(b":", 1)
                bas[k.strip().lower()] = v.strip()
        try:
            n, sira, m = int(bas[b"content-length"]), int(bas[b"x-sira"]), float(bas[b"x-zaman"])
        except (KeyError, ValueError):
            raise OSError("yayın biçimi tanınmadı") from None
        if not 4 <= n <= kam_yayin.KARE_EN_COK:
            raise OSError("kare boyu geçersiz")
        jpeg = r.read(n)
        if len(jpeg) != n:
            raise OSError("kare yarım kaldı")
        if jpeg[:2] != b"\xff\xd8" or jpeg[-2:] != b"\xff\xd9":
            raise OSError("kare JPEG değil")
        return sira, m, jpeg

    def _kos(self):
        bekle, uyardi = BEKLE_S, False
        while not self.kapan.is_set():
            b = self._b = _baglan(self.modul.a)
            try:
                b.connect()
                b.sock.settimeout(SUS_S)
                b.request("GET", "/kamera/" + self.ad)
                r = b.getresponse()
                if r.status != 200:
                    raise OSError(f"modül {r.status} yanıtı verdi")
                acilis = r.getheader("X-Acilis")
                self.sayac["baglanti"] += 1
                while not self.kapan.is_set():
                    if self._al(acilis, *self._oku(r)):
                        if uyardi:
                            log.info("Ağ kamerası geri geldi (%s)", self.ad)
                        bekle, uyardi, self.hata = BEKLE_S, False, None
            except (OSError, http.client.HTTPException, ValueError, AttributeError) as exc:      # AttributeError: close() soketi okuma sürerken kapattı
                if self.kapan.is_set():
                    break
                self.hata = "kare gelmiyor" if isinstance(exc, TimeoutError) or "timed out" in str(exc) else str(exc) or type(exc).__name__
                if not uyardi:
                    log.warning("Ağ kamerası kesildi (%s: %s), yeniden denenecek", self.ad, self.hata)
                    uyardi = True
            finally:
                b.close()
            self.kapan.wait(bekle)
            bekle = min(BEKLE_EN_COK_S, bekle * 2)

    def close(self):
        if self.kapan.is_set():
            return
        self.kapan.set()
        if self.is_ is not threading.current_thread():
            self.is_.join(SUS_S + 0.5)
        self.modul.birak()
        with self.cond:
            self._kare = None
            self.cond.notify_all()


_modul, _kilit = {}, threading.Lock()


def modul(cfg):
    a = ayar(cfg)
    with _kilit:
        return _modul.setdefault((a["adres"], a["port"], a["kendi"]), Modul(a))


def ac(cfg, ad, cevir=False):
    """Kamera hemen gelmeyebilir: modül Pi'den geç açılır, bağlantı arkada sürer."""
    if cevir:
        log.warning("Ağ kamerası (%s) Pi'de çevrilmez: modülün ayarında \"cevir\" yap", ad)
    return AgKamera(modul(cfg), ad)


def yanlar(cfg):
    """Yan aynalar: {"sol": YanKamera, "sag": YanKamera}. USB'deki gibi ilk bakanla açılır. Her kameranın hattı ayrı sayılır, sıraya konmaz."""
    if not yan_kamera.takili(cfg):
        return {}
    m = modul(cfg)
    return {y: yan_kamera.YanKamera(y, lambda ver, y=y: yan_kamera.UsbYan(AgKamera(m, y), ver)) for y in yan_kamera.YANLAR}
