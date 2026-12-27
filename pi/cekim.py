# -*- coding: utf-8 -*-
"""Çekimler: aracın kendi yaptığı kısa videolar. Belge: ../cekimler.md. Araca bağlayan ve web'e açan kısım: cekim_bag.py.

  * Az önceki an: ön kameranın son 30 saniyesi yalnız RAM'de döner. İstenmedikçe diske hiçbir kare yazılmaz.
  * Sürüş döngüsü dosyaya dokunmaz: bütün disk işi ve video yapımı tek iş parçacığındadır (Isci).
  * Kareler önce olduğu gibi yazılır (.ham), video araç dururken ffmpeg ile yapılır (.mp4). Araç yürürse yapım bekler.
    ffmpeg yoksa kareler durur, eksik ekranda yazar; program sonradan kurulursa video kendiliğinden yapılır.
  * Kota ya da boş yer yetmezse en eski çekim silinir; "Silinmesin" işaretli olana dokunulmaz. Araç hiçbir yere veri göndermez.

.olcum dosyası (sürüş videosu ve yakalanan an): videoyla aynı saatte satır satır ölçüm; biçimi video.py'de.
.ham dosyası: çerçeve = zaman (f64, sn) + boy (u32) + JPEG. Güç kesilirse yarım kalan son kare atılır, öncesi okunur.
Yalnız standart kitaplık."""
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
from pathlib import Path

import yerler

log = logging.getLogger("zifyr")
BAS = struct.Struct("<dI")
EN_BUYUK = 8_000_000
TURLER = {"an": "Az önceki an", "park": "Zaman atlama", "yol": "Yol videosu", "klip": "Yakalanan an", "video": "Sürüş videosu", "vusb": "Sürüş videosu"}      # vusb: USB bellekte duran
AD_RE = re.compile(r"^(\d{6})-(" + "|".join(TURLER) + r")$")
EN_BUYUK_DOSYA = 3.9e9                                       # FAT32 bellek 4 GB'den büyük dosya tutamaz
VARSAYILAN = {
    "klasor": "~/.local/share/zifyr/cekim",
    "kota_mb": 1500, "bos_mb": 1000,                         # çekimlerin en çok kaplayacağı yer; diskte hep boş kalan yer
    "an_s": 30, "an_mb": 150,                                # RAM'de dönen süre ve üst sınırı
    "en_cok_fps": 30,
}
YENI_MB = 160                                                # yeni çekim için açılan yer
FFMPEG_YOK = "Video yapan program (ffmpeg) araçta kurulu değil. Kareler saklandı."


def ayarla(cfg):
    """config.json → cekim, varsayılanların üstüne."""
    c = dict(VARSAYILAN)
    for k, v in (cfg.get("cekim") or {}).items():
        if k.startswith("_"):
            continue
        if k not in c or isinstance(v, bool) or isinstance(v, str) != isinstance(c[k], str) or not isinstance(v, (str, int, float)) or not isinstance(v, str) and v <= 0:
            raise ValueError(f"config.json → cekim.{k}: geçersiz ayar")
        c[k] = v
    return c


# --- Son saniyeler (RAM) -----------------------------------------------------
class Tampon:
    """Son sure_s saniyenin kareleri. En çok en_cok_mb yer tutar; dolarsa süre kısalır."""

    def __init__(self, sure_s, en_cok_mb):
        self.sure, self.sinir = sure_s, en_cok_mb * 1e6
        self.q, self.boy, self.kilit = collections.deque(), 0, threading.Lock()

    def ekle(self, t, jpeg):
        with self.kilit:
            self.q.append((t, jpeg))
            self.boy += len(jpeg)
            while self.q and (self.q[0][0] < t - self.sure or self.boy > self.sinir):
                self.boy -= len(self.q.popleft()[1])

    def son(self, t, sure):
        with self.kilit:
            return [x for x in self.q if t - sure <= x[0] <= t]

    def saniye(self):
        with self.kilit:
            return self.q[-1][0] - self.q[0][0] if self.q else 0.0

    def bosalt(self):
        with self.kilit:
            self.q.clear()
            self.boy = 0


# --- Ham kareler → video -------------------------------------------------------
def ham_yaz(f, t, jpeg):
    f.write(BAS.pack(t, len(jpeg)) + jpeg)


def ham_dizin(yol):
    """[(t, yer, boy)]: sağlam karelerin yeri. Yarım kalan son kare sayılmaz."""
    out, yer, boy = [], 0, os.path.getsize(yol)
    with open(yol, "rb") as f:
        while yer + BAS.size <= boy:
            f.seek(yer)
            t, n = BAS.unpack(f.read(BAS.size))
            if not 0 < n <= EN_BUYUK or yer + BAS.size + n > boy:
                break
            out.append((t, yer + BAS.size, n))
            yer += BAS.size + n
    return out


def sirala(zamanlar, fps):
    """Kare zamanları → sabit hızlı videonun her karesi için kaynak karenin sırası (o ana kadar gelmiş son kare)."""
    out, i, t0 = [], 0, zamanlar[0]
    for k in range(int(round((zamanlar[-1] - t0) * fps)) + 1):
        while i + 1 < len(zamanlar) and zamanlar[i + 1] <= t0 + k / fps + 1e-6:
            i += 1
        out.append(i)
    return out


def olc_fps(zamanlar, en_cok):
    """Gerçek kare hızı (ortanca aralıktan), 5 … en_cok."""
    a = sorted(y - x for x, y in zip(zamanlar, zamanlar[1:]) if y > x)
    return max(5, min(en_cok, round(1 / a[len(a) // 2]))) if a else en_cok


class VideoHatasi(Exception):
    """Ekranda gösterilecek cümle."""


def video_yap(ham, mp4, fps, bekle=lambda: False, dur=lambda: False, ilerle=lambda oran: None, ffmpeg=None):
    """Ham karelerden H.264 video. bekle(): True iken durur (araç yürüyor); dur(): True olursa bırakır. Dönüş: (saniye, bitti mi)."""
    ffmpeg = ffmpeg or shutil.which("ffmpeg")
    if not ffmpeg:
        raise VideoHatasi(FFMPEG_YOK)
    d = ham_dizin(ham)
    if len(d) < 2:
        raise VideoHatasi("Kare gelmemiş, video yapılamadı.")
    sira = sirala([x[0] for x in d], fps)
    gecici = Path(mp4).with_suffix(".yeni")
    # Çözme ve sıkıştırma en düşük öncelikte ve iki çekirdekle: sürüş yazılımı her zaman önce gelir
    k = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-f", "mjpeg", "-framerate", str(fps), "-i", "pipe:0", "-an",
         "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
         "-threads", "2", "-movflags", "+faststart", "-f", "mp4", str(gecici)]
    p = subprocess.Popen((["nice", "-n", "19"] if shutil.which("nice") else []) + k, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    hata = collections.deque(maxlen=20)
    oku = threading.Thread(target=lambda: hata.extend(p.stderr), daemon=True)      # hata borusu dolup ffmpeg'i durdurmasın
    oku.start()
    try:
        with open(ham, "rb") as f:
            for n, i in enumerate(sira):
                while bekle() and not dur():
                    time.sleep(0.2)
                if dur():
                    return 0.0, False
                f.seek(d[i][1])
                p.stdin.write(f.read(d[i][2]))
                if n % 10 == 0:
                    ilerle(n / len(sira))
        p.stdin.close()
        if p.wait(120):
            raise OSError("ffmpeg")
        oku.join(1)
        os.replace(gecici, mp4)
        return len(sira) / fps, True
    except (OSError, subprocess.TimeoutExpired) as exc:
        p.kill()
        oku.join(1)
        log.warning("Çekim videosu yapılamadı (%s): %s", exc, b" ".join(hata).decode(errors="replace").strip()[-300:])
        raise VideoHatasi("Video yapılamadı. Kareler saklandı.") from exc
    finally:
        if p.poll() is None:
            p.kill()
        p.wait()
        try:
            p.stdin.close()
        except OSError:
            pass
        oku.join(1)
        p.stderr.close()
        gecici.unlink(missing_ok=True)


# --- Depo ------------------------------------------------------------------------
class Depo:
    """Çekim = 000012-an.json (bilgi) + .ham (kareler) ya da .mp4 (bitmiş video)."""

    def __init__(self, c):
        self.c, self.yer = c, Path(yerler.yol(c["klasor"]))
        self.kilit = threading.RLock()
        self.acik = set()                                    # yazılmakta ya da videosu yapılmakta olan: silinmez
        self.silinen = {}                                    # ad → an: GERI_S boyunca geri alınabilir
        self.bilgi = {}

    GERI_S = 30.0

    def ac(self):
        """Klasörü kurar, önceki açılıştan kalanları toplar. Dönüş: videosu yapılacaklar."""
        self.yer.mkdir(parents=True, exist_ok=True)
        for f in self.yer.glob("*.yeni"):
            f.unlink()
        out = []
        for j in sorted(self.yer.glob("*.json")):
            if not AD_RE.match(j.stem):
                continue
            try:
                b = json.loads(j.read_text(encoding="utf-8"))
                b["tur"], b["durum"]
            except (OSError, ValueError, KeyError, TypeError):
                b = {"tur": AD_RE.match(j.stem)[2], "durum": "kare", "basla": None}
            self.bilgi[j.stem] = b
            if not self._dosya(j.stem, ".mp4").exists():
                if not self._dosya(j.stem, ".ham").exists():
                    self._kaldir(j.stem)
                    continue
                b["durum"] = "bekliyor"
                out.append(j.stem)
            elif b["durum"] != "hazir":                      # video bitmiş ama bilgi yazılamadan kapanmış
                b["durum"] = "hazir"
                self.yaz(j.stem)
        return out

    def _dosya(self, ad, uzanti):
        return self.yer / (ad + uzanti)

    def yaz(self, ad, **ek):
        with self.kilit:
            b = self.bilgi.setdefault(ad, {})
            b.update(ek)
            g = self.yer / (ad + ".json.yeni")
            with open(g, "w", encoding="utf-8") as f:
                json.dump(b, f, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(g, self._dosya(ad, ".json"))

    def yeni(self, tur, **ek):
        with self.kilit:
            no = max((int(a[:6]) for a in self.bilgi), default=0) + 1
            ad = f"{no:06d}-{tur}"
            w = time.time()
            self.acik.add(ad)
            try:                                             # saat ağdan gelmemişse tarih yazılmaz (kara_kutu.py ile aynı kural)
                self.yaz(ad, tur=tur, durum="kaydediliyor", basla=round(w) if w > 1767225600 else None, sakla=False, **ek)
            except OSError:
                self.acik.discard(ad)
                self.bilgi.pop(ad, None)
                raise
            return ad

    def boy(self, ad):
        return sum(f.stat().st_size for u in (".ham", ".mp4", ".olcum") if (f := self._dosya(ad, u)).exists())

    def _kaldir(self, ad):
        for u in (".ham", ".mp4", ".olcum", ".jpg", ".json"):
            self._dosya(ad, u).unlink(missing_ok=True)
        self.bilgi.pop(ad, None)
        self.silinen.pop(ad, None)

    def yer_ac(self, gerek):
        """gerek bayt için yer: önce silinmiş, sonra en eski çekim gider. Hepsini silmek de yetmeyecekse hiçbirine dokunmaz."""
        with self.kilit:
            b = {a: self.boy(a) for a in self.bilgi}
            dolu, bos = sum(b.values()), shutil.disk_usage(self.yer).free
            aday = sorted((a for a in b if a not in self.acik and not self.bilgi[a].get("sakla")), key=lambda a: (a not in self.silinen, a))
            eksik = lambda: max(dolu + gerek - self.c["kota_mb"] * 1e6, gerek + self.c["bos_mb"] * 1e6 - bos)      # noqa: E731
            if eksik() > sum(b[a] for a in aday):
                return False
            for a in aday:
                if eksik() <= 0:
                    break
                self._kaldir(a)
                dolu, bos = dolu - b[a], bos + b[a]
                log.info("Çekim: yer açmak için silindi: %s", a)
            return True

    # web
    def liste(self):
        with self.kilit:
            return [{"id": a, "ad": TURLER[b["tur"]], **b, "boy": self.boy(a)} for a, b in sorted(self.bilgi.items(), reverse=True) if a not in self.silinen]

    def yol(self, ad, uzanti=".mp4"):
        """Bitmiş videonun (ya da kapağının) dosyası ya da None."""
        f = self._dosya(ad, uzanti) if AD_RE.match(ad) and ad in self.bilgi and ad not in self.silinen else None
        return f if f and f.is_file() else None

    def sil(self, ad, now):
        with self.kilit:
            if ad not in self.bilgi or ad in self.acik:
                return False
            self.silinen[ad] = now
            return True

    def geri(self, ad):
        with self.kilit:
            return self.silinen.pop(ad, None) is not None

    def sakla(self, ad, acik):
        with self.kilit:
            if ad not in self.bilgi:
                return False
            self.yaz(ad, sakla=bool(acik))
            return True

    def bosalt(self, now):
        with self.kilit:
            for a in [a for a, t in self.silinen.items() if now - t > self.GERI_S]:
                self._kaldir(a)


# --- İşçi ----------------------------------------------------------------------------
class Isci:
    """Tek iş parçacığı: kareleri yazar, videoyu yapar. yuruyor(): araç hareketli mi (video yapımı bekler)."""
    KUYRUK = 90                                              # disk yetişmezse bekleyen en çok kare; fazlası atılır

    def __init__(self, c, yuruyor=lambda: False, thread=True, gizli=lambda: False):
        """gizli(): gizlilik açık; sırada bekleyen kare yazılmaz, video yapımı bekler."""
        self.c, self.yuruyor, self.depo, self.gizli = c, lambda: yuruyor() or gizli(), Depo(c), gizli
        self.q, self.sira = collections.deque(), collections.deque()
        self.bekleyen, self.kayip = 0, 0
        self.f = {}                                          # açık ham dosyalar
        self.yapilan = None                                  # {"id", "oran"}
        self.sorun, self.haber = None, (0, "")               # sorun: disk | dolu | None; haber: (no, ekrana bir kez yazılacak cümle)
        self.hazir, self.bitti, self.uyan = False, False, threading.Event()
        self._t = 0.0
        self.is_ = self.video_is = None
        if thread:
            self.is_ = threading.Thread(target=self._kos, args=(self.adim,), name="cekim", daemon=True)
            self.video_is = threading.Thread(target=self._kos, args=(self.video_adim,), name="cekim-video", daemon=True)
            self.is_.start()
            self.video_is.start()

    def soyle(self, yazi):
        self.haber = (self.haber[0] + 1, yazi)

    # sürüş ve kamera tarafından: yalnız belleğe
    def ver(self, is_, *a):
        self.q.append((is_, a))
        self.uyan.set()

    def kare(self, kap, t, jpeg):
        """kap: bir çekimin kabı ({"ad": …}); çekim daha açılmadıysa kareler sırada bekler."""
        if self.bekleyen >= self.KUYRUK:
            self.kayip += 1
            return False
        self.bekleyen += 1
        self.ver(self._kare, kap, t, jpeg)
        return True

    # iş parçacığı
    def _kos(self, adim):
        while not self.bitti:
            self.uyan.wait(0.5)
            self.uyan.clear()
            try:
                adim()
            except Exception:                                # yan iş: sürüşü etkilemez, iş parçacığı ölmesin
                log.exception("Çekim: beklenmeyen hata")
                time.sleep(1.0)

    def adim(self):
        if not self.hazir:
            try:
                self.sira.extend(self.depo.ac())
                self.hazir = True
            except OSError as exc:
                if self.sorun != "disk":
                    log.warning("Çekim klasörü açılamadı (%s)", exc)
                self.sorun = "disk"
                while self.q:                                # klasör yokken gelen işler birikmesin
                    is_, a = self.q.popleft()
                    self.bekleyen -= is_ == self._kare
                    if is_ != self._kare:
                        self.soyle("Aracın diskine yazılamadı, çekim yapılamadı")
                return
        while self.q:
            is_, a = self.q.popleft()
            is_(*a)
        now = time.monotonic()
        if now - self._t > 5:
            self._t = now
            self.depo.bosalt(now)

    def ac(self, kap, tur, ek):
        """Yeni çekim. Olmazsa kap["hata"] yazılır, kareleri atılır."""
        try:
            if not self.depo.yer_ac(YENI_MB * 1e6):
                self.sorun, kap["hata"] = "dolu", "Diskte yer yok. Birkaç çekimi sil."
                return self.soyle(kap["hata"])
            ad = self.depo.yeni(tur, **ek)
            try:
                self.f[ad] = open(self.depo._dosya(ad, ".ham"), "xb", buffering=1 << 18)
            except OSError:
                self.depo.acik.discard(ad)
                self.depo._kaldir(ad)
                raise
            kap["ad"], self.sorun = ad, None
        except OSError as exc:
            self._disk(kap, exc)

    def _disk(self, kap, exc):
        log.warning("Çekim yazılamadı: %s", exc)
        self.sorun, kap["hata"] = "disk", "Aracın diskine yazılamadı, çekim durdu"
        self.soyle(kap["hata"])

    def _kare(self, kap, t, jpeg):
        self.bekleyen -= 1
        f = self.f.get(kap.get("ad"))
        if f and not kap.get("hata") and not self.gizli():
            try:
                ham_yaz(f, t, jpeg)
                kap.setdefault("t0", t)
                kap["n"] = kap.get("n", 0) + 1
                kap["boy"] = kap.get("boy", 0) + len(jpeg)
                if kap["n"] % 100 == 0:                      # uzun çekim büyüdükçe kota yeniden denetlenir
                    f.flush()
                    if kap["boy"] > EN_BUYUK_DOSYA:
                        kap["hata"] = "Dosya sınırına gelindi, çekim durdu"
                        self.soyle(kap["hata"])
                    elif not self.depo.yer_ac(YENI_MB * 1e5):
                        self.sorun, kap["hata"] = "dolu", "Diskte yer kalmadı, çekim durdu"
                        self.soyle(kap["hata"])
            except OSError as exc:
                self._disk(kap, exc)

    def olcum(self, kap, satirlar):
        """Videoyla aynı saatte ölçüm satırları; yarım saniyede bir, kendi dosyasının sonuna."""
        ad = kap.get("ad")
        if not ad or kap.get("hata") or ad not in self.depo.bilgi:
            return
        try:
            with open(self.depo._dosya(ad, ".olcum"), "a", encoding="ascii") as f:
                f.write("".join(satirlar))
        except OSError as exc:
            self._disk(kap, exc)

    def kapat_cekim(self, kap, fps, en_az, ek):
        """Çekim bitti: video sırasına girer. en_az kareden kısaysa silinir."""
        ad = kap.get("ad")
        f = self.f.pop(ad, None)
        if not f:
            return
        try:
            f.flush()
            os.fsync(f.fileno())
        except OSError as exc:
            self._disk(kap, exc)
        f.close()
        self.depo.acik.discard(ad)
        if kap.get("n", 0) < en_az:
            self.depo._kaldir(ad)
            return self.soyle("Çekim çok kısa oldu, video yapılmadı")
        try:
            self.depo.yaz(ad, durum="bekliyor", fps=fps, kare=kap["n"], t0=round(kap["t0"], 4), **ek)
        except OSError as exc:
            self._disk(kap, exc)
        self.sira.append(ad)
        self.uyan.set()

    def an(self, kareler, ek, tur="an", foto=None, bitince=None):
        """Az önceki an: hazır kareler tek seferde. foto: hemen kapak olacak kare; bitince(ad): kaydın adı belli olunca."""
        if self.gizli():
            return
        kap = {}
        self.ac(kap, tur, ek)
        if foto and kap.get("ad"):
            try:
                self.depo._dosya(kap["ad"], ".jpg").write_bytes(foto)
            except OSError as exc:
                self._disk(kap, exc)
        for t, j in kareler:
            self.bekleyen += 1
            self._kare(kap, t, j)
        self.kapat_cekim(kap, olc_fps([t for t, _j in kareler], self.c["en_cok_fps"]), 2, {})
        if kap.get("ad") and not kap.get("hata"):
            if bitince:
                bitince(kap["ad"])
            else:
                self.soyle("Az önceki an saklandı")

    def video_adim(self):
        if not self.sira or self.yuruyor() or self.bitti:
            return
        ad = self.sira.popleft()
        b = self.depo.bilgi.get(ad)
        if not b or ad in self.depo.silinen:                 # silindi; geri alınırsa sonraki açılışta yapılır
            return
        self.depo.acik.add(ad)
        ham, mp4 = self.depo._dosya(ad, ".ham"), self.depo._dosya(ad, ".mp4")
        self.yapilan = {"id": ad, "oran": 0.0}
        try:
            sn, tamam = video_yap(ham, mp4, b.get("fps") or 24, self.yuruyor, lambda: self.bitti, lambda o: self.yapilan.update(oran=round(o, 2)))
            if tamam:
                self._kapak(ham, ad)
                self.depo.yaz(ad, durum="hazir", sn=round(sn, 1), neden=None)
                ham.unlink(missing_ok=True)
                self.soyle("Video hazır, Çekimler’den izle")
        except VideoHatasi as exc:
            self.depo.yaz(ad, durum="kare", neden=str(exc))
            self.soyle(str(exc))
        finally:
            self.yapilan = None
            self.depo.acik.discard(ad)
            if self.sira:
                self.uyan.set()

    def _kapak(self, ham, ad):
        """Listede görünen kare: çekimin ortası."""
        if self.depo._dosya(ad, ".jpg").exists():            # yakalanan anın fotoğrafı çekim sırasında yazıldı
            return
        d = ham_dizin(ham)
        _t, yer, n = d[len(d) // 2]
        with open(ham, "rb") as f:
            f.seek(yer)
            self.depo._dosya(ad, ".jpg").write_bytes(f.read(n))

    def yeniden(self, ad):
        """Videosu yapılamamış çekim için bir deneme daha."""
        b = self.depo.bilgi.get(ad)
        if not b or b["durum"] != "kare" or ad in self.sira:
            return False
        self.depo.yaz(ad, durum="bekliyor", neden=None)
        self.sira.append(ad)
        self.uyan.set()
        return True

    def kapat(self, sure=5.0):
        self.bitti = True
        self.uyan.set()
        for i in (self.is_, self.video_is):
            if i:
                i.join(sure)
        if self.is_ and self.is_.is_alive():
            return
        while self.q:
            is_, a = self.q.popleft()
            try:
                is_(*a)
            except OSError:
                break
        for f in self.f.values():
            f.close()
