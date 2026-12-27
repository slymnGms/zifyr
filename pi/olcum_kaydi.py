# -*- coding: utf-8 -*-
"""Bütün sürüşün ölçüm kaydı: görüntüsüz, 20 Hz, sürüş başına bir dosya. Belge ve biçim: ../olcum-kaydi.md.

Okumak isteyen yalnız şunları kullanır:  klasor(sim)  ·  dosyalar(klasor)  ·  oku(yol) -> (baslik, satirlar)
Kural: sürüş döngüsü dosyaya dokunmaz. adim() satırı belleğe ekler ve döner; sıkıştırma ve diske yazma ayrı iş parçacığındadır.
Konum (GPS) YAZILMAZ: x ve y, teker ile jiroskoptan çıkan, sürüşün başladığı yere göre izdir. Ölçülmeyen değer null'dur.
Yalnız standart kitaplık."""
import collections
import json
import logging
import math
import os
import re
import tempfile
import threading
import time
import zlib
from pathlib import Path

import yerler

log = logging.getLogger("zifyr")
SURUM, HZ = 1, 20
ALAN = ("t", "v", "yol", "donme", "ax", "ay", "gaz", "direksiyon", "volt", "akim", "tur", "x", "y", "gor")
UZANTI = ".jsonl.gz"
AD_RE = re.compile(r"^(\d{6})-\d{8}-\d{6}$")                 # sıra no + araç saati; sıra önemli: Pi'nin saat pili yok, tarih yanılabilir
G = 9.81
VARSAYILAN = {
    "acik": True,                                            # ilk açılıştaki hâl; sonra telefondaki anahtar geçerlidir
    "kota_mb": 200, "bos_birak_mb": 500,                     # kayıtların en çok kaplayacağı yer; diskte hep boş kalan yer
    "yaz_s": 10,                                             # diske bu aralıkla yazılır (SD kart yıpranmasın); güç kesilirse en çok bu kadarı kaybolur
    "dur_s": 300,                                            # araç bu kadar kıpırdamazsa kayıt kapanır, kıpırdayınca yenisi başlar
    "en_uzun_s": 4 * 3600,
}
KUYRUK = 30 * HZ                                             # yazıcı takılırsa bekleyen en çok satır; fazlası atılır ve sayılır


def ayarla(cfg):
    """config.json → olcum_kaydi, varsayılanların üstüne."""
    c = dict(VARSAYILAN)
    for k, v in (cfg.get("olcum_kaydi") or {}).items():
        if k.startswith("_"):
            continue
        if k not in c or isinstance(v, bool) != isinstance(c[k], bool) or not isinstance(v, (int, float)) or (k != "acik" and v <= 0):
            raise ValueError(f"config.json → olcum_kaydi.{k}: geçersiz ayar")
        c[k] = v
    return c


# --- Okuma: öbür modüllerin kullandığı kısım -----------------------------------
def klasor(sim=False):
    """Kayıtların klasörü. Benzetim gerçek kayıtlara karışmaz (ZIFYR_VERI verilmişse onun altına yazar)."""
    if sim and not os.environ.get("ZIFYR_VERI"):
        return Path(tempfile.gettempdir()) / "zifyr-benzetim-veri" / "olcum"
    return Path(yerler.yol(yerler.KOK)) / "olcum"


def dosyalar(kl):
    """Kayıt dosyaları, eskiden yeniye."""
    try:
        return sorted(p for p in Path(kl).iterdir() if p.name.endswith(UZANTI) and AD_RE.match(p.name[:-len(UZANTI)]))
    except OSError:
        return []


def _satirlar(yol):
    """Açılabilen her satır, sırayla. Sıkıştırma nerede kesilirse kesilsin o ana kadarki satırlar gelir; yarım satır atılır."""
    ac, kalan = zlib.decompressobj(31), b""
    with open(yol, "rb") as f:
        while b := f.read(256):                              # küçük parça: bozuk yere kadar olan kısım kaybolmasın
            try:
                kalan += ac.decompress(b)
            except zlib.error:
                break
            *tam, kalan = kalan.split(b"\n")
            yield from tam


def oku(yol):
    """Dönüş: (baslik, satirlar). satirlar: baslik["alan"] sırasında listeler. Yarım kalmış dosyada okunabilen yere kadar.
    Başlığı okunamayan ya da sürümü tanınmayan dosya: ValueError."""
    bas, out = None, []
    for s in _satirlar(yol):
        try:
            d = json.loads(s)
        except ValueError:
            break
        if bas is None:
            if not isinstance(d, dict) or d.get("surum") != SURUM or not isinstance(d.get("alan"), list):
                raise ValueError(f"{Path(yol).name}: ölçüm kaydı değil ya da sürümü tanınmıyor")
            bas = d
        elif isinstance(d, list) and len(d) == len(bas["alan"]):
            out.append(d)
        else:
            break
    if bas is None:
        raise ValueError(f"{Path(yol).name}: başlık okunamadı")
    return bas, out


def ozetle(baslik, satirlar):
    """Listede görünen sayılar."""
    i = {k: n for n, k in enumerate(baslik["alan"])}
    son = lambda k: next((s[i[k]] for s in reversed(satirlar) if s[i[k]] is not None), None)      # noqa: E731
    v = [abs(s[i["v"]]) for s in satirlar if s[i["v"]] is not None]
    return {"sn": round(satirlar[-1][0], 1) if satirlar else 0, "yol": son("yol"), "hiz": max(v) if v else None, "satir": len(satirlar),
            "gor": sorted({q.split(":")[0] for e in {s[i["gor"]] for s in satirlar} if e for q in e.split(",")}) if "gor" in i else []}


# --- Ölçüm: Pilot'tan bir satır --------------------------------------------------
class Iz:
    """Teker + jiroskoptan yol ve iz. Teker sensörü yoksa yol, jiroskop da yoksa x / y ölçülmez."""
    DURGUN_DPS, DURGUN_S = 2.0, 1.0

    def __init__(self):
        self.t = None
        self.yol = self.x = self.y = self.aci = 0.0
        self.sifir, self.durgun = 0.0, 0.0                   # jiroskopun durağan kayması (°/sn)
        self._odo0 = None
        self.teker = self.jiro = False

    def adim(self, now, v, odo, gz):
        dt = 0.0 if self.t is None else max(0.0, min(0.2, now - self.t))
        self.t, self.teker, self.jiro = now, v is not None, gz is not None
        if gz is not None:
            self.durgun = self.durgun + dt if (v is not None and abs(v) < 0.01 and abs(gz) < self.DURGUN_DPS) else 0.0
            if self.durgun > self.DURGUN_S:
                self.sifir += (gz - self.sifir) * min(1.0, dt / 2.0)
            else:
                self.aci += math.radians(gz - self.sifir) * dt
        if v is None:
            self._odo0 = None
            return
        d = abs(v) * dt
        if odo is not None:                                  # sayaç 10 cm adımlı: hız toplamı onun etrafında tutulur
            if self._odo0 is None or odo < self._odo0:       # ilk okuma ya da kart yeniden başladı
                self._odo0 = odo - self.yol
            e = odo - self._odo0 - (self.yol + d)
            if abs(e) > 0.1:
                d = max(0.0, d + (e - math.copysign(0.1, e)) * min(1.0, 2 * dt))
        self.yol += d
        d = math.copysign(d, v)
        self.x += d * math.cos(self.aci)
        self.y += d * math.sin(self.aci)


def olcumler(p, now):
    """Pilot'un şu anki ölçümleri (m, sn, m/sn²). Tahmin edilen hız ölçüm sayılmaz: None."""
    r = lambda x: float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None      # noqa: E731
    n = p.esp.d if p.esp is not None and p.esp.fresh else {}
    b, ivme = p.battery, lambda k: None if r(n.get(k)) is None else r(n[k]) * G
    taze = getattr(b, "v", None) is not None and now - b._t_prev < 2.0
    return {"v": r(p.v) if p.speed_src in ("wheel", "sim") else None, "odo": r(n.get("odo")), "donme": r(n.get("gz")), "ax": ivme("ax"), "ay": ivme("ay"),
            "volt": r(b.v) if taze else None, "akim": r(b.a) if taze else None}


# --- Yazma ----------------------------------------------------------------------
class Yazici:
    """Tek iş parçacığı: kuyruğu boşaltır, sıkıştırır, seyrek yazar, yer açar. Hata olursa kayıt durur, sürüş sürer."""

    def __init__(self, kl, c, thread=True):
        self.kl, self.c = Path(kl), c
        self.q, self.bekleyen, self.kayip = collections.deque(), 0, 0
        self.hata = None                                     # None | "dolu" | "disk"
        self.acik_ad = None                                  # yazılmakta olan kayıt
        self._f = self._z = None
        self._buf, self._yaz_t = bytearray(), 0.0
        self._son, self._kilit = threading.Event(), threading.RLock()
        self._ozet = {}                                      # ad → listede görünen sayılar
        self._is = threading.Thread(target=self._kos, daemon=True, name="olcum-yazici") if thread else None
        if self._is:
            self._is.start()

    # sürüş döngüsünden: yalnız belleğe
    def ac(self, bas):
        self.q.append(("ac", bas))

    def satir(self, s):
        if self.bekleyen >= KUYRUK:
            self.kayip += 1
            return
        self.bekleyen += 1
        self.q.append(("s", s))

    def bitir(self):
        self.q.append(("son", None))

    # yazıcı
    def _kos(self):
        while not self._son.wait(1.0):
            self.bosalt(time.monotonic())
        self.bosalt(time.monotonic(), kapat=True)

    def bosalt(self, t, kapat=False):
        with self._kilit:
            try:
                while self.q:
                    tur, v = self.q.popleft()
                    if tur == "ac":
                        self._bitir()
                        self._ac(v, t)
                    elif tur == "son":
                        self._bitir()
                    else:
                        self.bekleyen -= 1
                        if self._f:
                            self._buf += self._z.compress(_satir(v))
                if kapat:
                    self._bitir()
                elif self._f and t - self._yaz_t >= self.c["yaz_s"]:
                    self._yaz_t = t
                    self._diske()
                    if not self.yer_ac():
                        self._birak("dolu")
            except OSError as exc:
                log.warning("Ölçüm kaydı yazılamadı: %s", exc)
                self._birak("disk")

    def _ac(self, bas, t):
        self.kl.mkdir(parents=True, exist_ok=True)
        if not self.yer_ac():
            self.hata = "dolu"
            return
        self.hata, self.acik_ad = None, bas["kimlik"]
        self._f = open(self.kl / (bas["kimlik"] + UZANTI), "xb")
        self._z, self._buf, self._yaz_t = zlib.compressobj(6, zlib.DEFLATED, 31), bytearray(), t
        self._buf += self._z.compress(_satir(bas))
        self._diske()

    def _diske(self):
        """Eşzamanlama noktası: buraya kadar yazılanlar dosya yarım kalsa da açılır."""
        self._buf += self._z.flush(zlib.Z_SYNC_FLUSH)
        self._f.write(self._buf)
        self._f.flush()
        os.fsync(self._f.fileno())
        self._buf = bytearray()

    def _bitir(self):
        if not self._f:
            return
        self._f.write(self._buf + self._z.flush())
        self._f.flush()
        os.fsync(self._f.fileno())
        self._f.close()
        self._f = self.acik_ad = None

    def _birak(self, neden):
        self.hata = neden
        try:
            if self._f:
                self._f.close()
        except OSError:
            pass
        self._f = self.acik_ad = None

    def yer_ac(self):
        """Kota ya da boş yer yetmiyorsa en eskiden siler; yazılmakta olan kayda dokunmaz. Dönüş: yer var mı."""
        l = [(p, p.stat().st_size) for p in dosyalar(self.kl)]
        top = sum(b for _, b in l)
        s = os.statvfs(self.kl)
        bos = s.f_bavail * s.f_frsize
        for p, b in l:
            if top <= self.c["kota_mb"] * 1e6 and bos >= self.c["bos_birak_mb"] * 1e6:
                return True
            if p.name[:-len(UZANTI)] == self.acik_ad:
                continue
            p.unlink()
            log.info("Ölçüm kaydı: yer için silindi: %s", p.name)
            top, bos = top - b, bos + b
        return top <= self.c["kota_mb"] * 1e6 and bos >= self.c["bos_birak_mb"] * 1e6

    # web iş parçacığından
    def liste(self):
        """Yeniden eskiye. Sayılar bir kez okunur, dosya büyümedikçe yeniden okunmaz."""
        out = []
        for p in reversed(dosyalar(self.kl)):
            ad = p.name[:-len(UZANTI)]
            try:
                boy = p.stat().st_size
                if self._ozet.get(ad, {}).get("boy") != boy:
                    bas, s = oku(p)
                    self._ozet[ad] = {"id": ad, "basla": bas["basla"], "boy": boy, **ozetle(bas, s)}
                out.append({**self._ozet[ad], "suruyor": ad == self.acik_ad})
            except FileNotFoundError:
                continue
            except (OSError, ValueError, KeyError):          # açılamayan dosya da görünür: silinebilsin
                out.append({"id": ad, "bozuk": True, "boy": boy, "suruyor": ad == self.acik_ad})
        return out

    def yol(self, ad):
        """Kayıt adı → dosya; ad biçimi tutmuyorsa ya da dosya yoksa None."""
        p = self.kl / (ad + UZANTI) if AD_RE.match(ad) else None
        return p if p and p.is_file() else None

    def sil(self, ad=None):
        """ad None: yazılmakta olan dışında hepsi. Dönüş: silinen sayısı."""
        with self._kilit:
            n = 0
            for p in dosyalar(self.kl):
                k = p.name[:-len(UZANTI)]
                if k != self.acik_ad and ad in (None, k):
                    p.unlink()
                    self._ozet.pop(k, None)
                    n += 1
            return n

    def kapat(self, sn=5.0):
        self._son.set()
        if self._is:
            self._is.join(sn)
        else:
            self.bosalt(0.0, kapat=True)


def _satir(d):
    return (json.dumps(d, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()


class OlcumKaydi:
    """Sürüş döngüsündeki uç. Kayıt araç kıpırdayınca başlar; kapanınca, dur_s boyunca durunca ya da ayar kapanınca biter."""
    ONCE = 2 * HZ                                            # kıpırdamadan önceki 2 sn de kayda girer

    def __init__(self, c, kl, arac="", duvar=time.time, thread=True):
        self.c, self.arac, self.duvar, self.acik = c, arac, duvar, c["acik"]
        self.y = Yazici(kl, c, thread)
        self.kimlik = None                                   # süren kaydın kimliği
        self.son_kimlik = None                               # en son başlayan kayıt (bittikten sonra da)
        son = dosyalar(kl)
        self.no = int(son[-1].name[:6]) if son else 0
        self.sonraki = 0.0
        self._sifirla()

    def _sifirla(self):
        self.iz, self.once, self.t0, self.hareket_t = Iz(), collections.deque(maxlen=self.ONCE), None, None

    def sec(self, acik):
        self.acik = bool(acik)
        if not self.acik:
            self.bitir()

    def bitir(self):
        if self.kimlik:
            self.y.bitir()
            self.kimlik = None
        self._sifirla()

    def adim(self, now, p, m=None, tur=None):
        """50 Hz çağrılır, 20 Hz satır yazar. m: olcumler(p, now); tur: tur sayacındaki tur no ya da None."""
        if not self.acik:
            return
        if p.power.state == "off":
            if self.kimlik or self.once:
                self.bitir()
            return
        m = m or olcumler(p, now)
        self.iz.adim(now, m["v"], m["odo"], m["donme"])
        if now < self.sonraki:
            return
        self.sonraki = max(self.sonraki + 1.0 / HZ, now)     # ortalama 20 Hz: döngü 20 ms adımlı olduğu için tek tek aralıklar 40–60 ms
        kipir = abs(p.v) > 0.05 or abs(p.out_t) > 0.02
        self.hareket_t = now if kipir else self.hareket_t
        r = lambda x, n: None if x is None else round(x, n)  # noqa: E731
        z = self.iz
        s = [now, r(m["v"], 3), r(z.yol, 3) if z.teker else None, r(m["donme"], 2), r(m["ax"], 2), r(m["ay"], 2), r(p.out_t, 3), r(p.out_s, 3),
             r(m["volt"], 3), r(m["akim"], 2), tur, *((r(z.x, 3), r(z.y, 3)) if z.teker and z.jiro else (None, None)),
             g.etiket() if (g := getattr(p, "on_goz", None)) else None]      # önde görülenler: "kisi:yol"; "" bakıldı, yok; None bakılmadı
        if not self.kimlik:
            self.once.append(s)
            if kipir:
                self._basla()
            return
        self._yaz(s)
        if now - self.hareket_t > self.c["dur_s"] or s[0] - self.t0 > self.c["en_uzun_s"]:
            self.bitir()

    def _basla(self):
        self.no += 1
        basla = self.duvar()
        self.t0 = self.once[0][0]
        basla -= self.once[-1][0] - self.t0
        self.kimlik = self.son_kimlik = f"{self.no:06d}-{time.strftime('%Y%m%d-%H%M%S', time.localtime(basla))}"
        self.y.ac({"surum": SURUM, "kimlik": self.kimlik, "basla": round(basla, 2), "arac": self.arac, "hz": HZ, "alan": list(ALAN)})
        for s in self.once:
            self._yaz(s)
        self.once.clear()

    def _yaz(self, s):
        self.y.satir([round(s[0] - self.t0, 3), *s[1:]])

    def durum(self):
        return {"acik": self.acik, "kaydediyor": bool(self.kimlik) and not self.y.hata, "hata": self.y.hata, "kayip": self.y.kayip}

    def kapat(self):
        self.bitir()
        self.y.kapat()
