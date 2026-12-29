# -*- coding: utf-8 -*-
"""Kameradan nesne tanımanın ortak yanı (../nesne-tanima.md): model, ayrı işçi süreci, sıra. Ön kamera (on_goz.py) ve aynalar (arka_goz.py) kullanır.

İki kamera TEK işçiyi paylaşır (Ortak): toplam kare hızı en_cok_hz'yi, işçinin çalıştığı süre `pay`ı geçmez, ikinci süreç açılmaz.
Bir kare önün, bir kare aynalarındır; biri istemiyorsa sırası ötekine geçer. İşçi düşük önceliklidir (nice), en çok iki çekirdek kullanır;
takılırsa ya da çökerse öldürülüp açılır. Sürüş döngüsü burayı hiç beklemez. Gizlilikte kare istenmez.

Model dosyası depoda YOKTUR. Beklenen: pi/modeller/object_detection_nanodet_2022nov.onnx (OpenCV'nin NanoDet'i, 3,8 MB). Dosya yoksa tanıma kapalıdır,
nedeni `neden`de yazar. Modelin bilmediği şey (koni, kutu, duvar) uydurulmaz."""
import copy
import importlib.util
import json
import logging
import os
import sys
import threading
import time
from pathlib import Path

import isaret
from isaret import BAS, Tanici

log = logging.getLogger("zifyr")
HERE = Path(__file__).resolve().parent
DOSYA = "modeller/object_detection_nanodet_2022nov.onnx"
VARSAYILAN = {
    "model": DOSYA,                      # ONNX dosyası (NanoDet çıkışlı), pi klasörüne göre ya da tam yol. Boş: model kapalı
    "esik": 0.45,                        # modelin en az güveni
    "en_cok_hz": 8,                      # bütün kameralar için toplam, saniyede en çok kare: gerisi sürüşe ve canlı görüntüye kalsın
    "pay": 0.6,                          # işçi zamanın en çok bu kadarında çalışır: yavaş işlemcide kare hızı kendiliğinden düşer
    "zaman_asimi_s": 1.5,
}
ISARET, HAREKET, MODEL = 1, 2, 4         # işçiden istenenler
TURLER = ("arac", "kisi", "bisiklet", "hayvan", "top", "cisim")
COCO = {0: "kisi", 1: "bisiklet", 2: "arac", 3: "bisiklet", 5: "arac", 7: "arac", 32: "top", **{n: "hayvan" for n in range(14, 24)}}
MODEL_YOK, CV_YOK = "Tanıma modeli yüklü değil", "OpenCV kurulu değil (sudo apt install python3-opencv)"
CEKIRDEK = 2


# --- İşçi süreci --------------------------------------------------------------
def coz_nanodet(cikis, np, boy=416, esik=0.45):
    """NanoDet çıkışı → [(sınıf, güven, x0, y0, x1, y1)], model karesinin pikselinde. cikis: adım başına (sınıf N×80, kenar N×4k)."""
    out = []
    for (skor, kenar), adim in zip(zip(cikis[::2], cikis[1::2]), (8, 16, 32)):
        skor, kenar = np.asarray(skor).reshape(-1, 80), np.asarray(kenar)
        n, k = boy // adim, kenar.shape[-1] // 4
        kenar = kenar.reshape(-1, 4, k)
        en, no = skor.max(1), skor.argmax(1)
        for i in np.nonzero(en >= esik)[0]:
            e = np.exp(kenar[i] - kenar[i].max(1, keepdims=True))
            sol, ust, sag, alt = (e / e.sum(1, keepdims=True) * np.arange(k)).sum(1) * adim
            cx, cy = (i % n) * adim + (adim - 1) / 2, (i // n) * adim + (adim - 1) / 2
            out.append((int(no[i]), float(en[i]), cx - sol, cy - ust, cx + sag, cy + alt))
    return out


def ortusme(a, b):
    """İki kutunun (x, y, w, h) kesişimi / birleşimi."""
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    k = max(0.0, w) * max(0.0, h)
    return k / (a[2] * a[3] + b[2] * b[3] - k) if k else 0.0


class Model:
    """Sinir ağı, OpenCV'nin kendi çalıştırıcısıyla (ek kitaplık istemez). Başka bir model için yalnız bu sınıf değişir."""
    BOY, ORT, SAP = 416, (103.53, 116.28, 123.675), (57.375, 57.12, 58.395)

    def __init__(self, yol, esik, cv2, np):
        self.cv2, self.np, self.esik = cv2, np, esik
        self.ag = cv2.dnn.readNetFromONNX(yol)

    def bul(self, bgr):
        cv2, np, B = self.cv2, self.np, self.BOY
        h, w = bgr.shape[:2]
        o = B / max(h, w)
        kare = np.zeros((B, B, 3), np.float32)
        k = cv2.resize(bgr, (round(w * o), round(h * o)))
        kare[:k.shape[0], :k.shape[1]] = (k - np.float32(self.ORT)) / np.float32(self.SAP)
        self.ag.setInput(kare.transpose(2, 0, 1)[None])
        out = []
        for no, g, x0, y0, x1, y1 in sorted(coz_nanodet(self.ag.forward(self.ag.getUnconnectedOutLayersNames()), np, B, self.esik), key=lambda q: -q[1]):
            x0, y0, x1, y1 = max(0, x0 / o / w), max(0, y0 / o / h), min(1, x1 / o / w), min(1, y1 / o / h)
            q = (x0, y0, x1 - x0, y1 - y0)
            if no in COCO and q[2] > 0 and q[3] > 0 and all(ortusme(q, z[1:5]) < 0.5 for z in out):
                out.append((COCO[no], *q))
        return out


class Hareket:
    """Duran kamerada kımıldayan en büyük bölge. Kamera da yürüyorsa her şey değişir: o zaman hiç sorulmaz."""

    def __init__(self, cv2, np):
        self.cv2, self.np, self.eski = cv2, np, []

    def bul(self, t, gri):
        cv2, np = self.cv2, self.np
        g = cv2.GaussianBlur(cv2.resize(gri, (160, 120)), (5, 5), 0).astype(np.int16)
        self.eski = [q for q in self.eski if 0 < t - q[0] < 0.6]
        once = next((q[1] for q in self.eski if t - q[0] >= 0.2), None)
        self.eski.append((t, g))
        if once is None:
            return []
        f = g - once
        m = (np.abs(f - int(np.median(f))) > 16).astype(np.uint8)      # ortanca: lamba, bulut ve pozlama bütün kareyi birlikte değiştirir
        if m.mean() > 0.6:
            return []
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        n, _, s, _ = cv2.connectedComponentsWithStats(m)
        if n < 2:
            return []
        x, y, w, h, alan = s[1:][s[1:, 4].argmax()]
        return [("cisim", x / 160, y / 120, w / 160, h / 120)] if alan > 190 else []


def isci_ana(ayar_json):
    """isaret.isci_ana ile aynı dil: stdin BAS + JPEG, stdout satır başına bir JSON. bul: [tür, x, y, w, h, işaret no | null], ham karede 0…1."""
    a = json.loads(ayar_json)
    try:
        os.nice(8)
    except OSError:
        pass
    gir = sys.stdin.buffer
    try:
        import cv2
        import numpy as np
        cv2.setNumThreads(CEKIRDEK)
        b, hr = isaret.Bulucu(a["isaret"]), Hareket(cv2, np)
        model = Model(a["model"], a["esik"], cv2, np) if a["model"] else None
    except Exception as exc:
        print(json.dumps({"hata": f"{type(exc).__name__}: {exc}"}), flush=True)
        return
    print(json.dumps({"hazir": cv2.__version__}), flush=True)
    while True:
        h = gir.read(BAS.size)
        if len(h) < BAS.size:
            return
        t, n, ne = BAS.unpack(h)
        veri, t0, bul = gir.read(n), time.perf_counter(), []
        try:
            im = cv2.imdecode(np.frombuffer(veri, np.uint8), cv2.IMREAD_COLOR)
            if im is not None:
                H, W = im.shape[:2]
                gri = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
                if ne & MODEL and model:
                    bul += [(*q, None) for q in model.bul(im)]
                if ne & ISARET:
                    for c, no in zip(*[x if x is not None else () for x in b.ara(gri)[:2]]):
                        q = b.isaretler.get(int(no[0]))
                        if q and q["gorev"] == "arac":
                            c = c.reshape(4, 2)
                            (x0, y0), (x1, y1) = c.min(0), c.max(0)
                            bul.append(("arac", x0 / W, y0 / H, (x1 - x0) / W, (y1 - y0) / H, int(no[0])))
                if ne & HAREKET:
                    bul += [(*q, None) for q in hr.bul(t, gri)]
        except cv2.error:
            bul = []
        print(json.dumps({"t": t, "ms": round((time.perf_counter() - t0) * 1000, 1), "bul": [[q[0], *(round(float(z), 4) for z in q[1:5]), q[5]] for q in bul]}), flush=True)


def ayarla(cfg, sahte=False):
    """sahte: gerçek işçi yok (testler). nesne bölümü; eski arka_goz.model ve eşikleri de geçer. Dönüş: (ayar, model neden kapalı ya da None). Ayardaki "model" tam yol ya da boştur."""
    a, cv = dict(VARSAYILAN), sahte or importlib.util.find_spec("cv2")
    for bolum in ("arka_goz", "nesne"):
        a.update({k: v for k, v in (cfg.get(bolum) or {}).items() if k in a})
    a["model"] = a["model"] and str((HERE / a["model"]).resolve())
    neden = CV_YOK if not cv else MODEL_YOK if a["model"] and not sahte and not Path(a["model"]).is_file() else None
    if neden:
        a["model"] = ""
    return a, neden


class Uc:
    """Bir kullanıcının işçideki yeri. kamera sonradan değişebilir. istek(): ne aransın (0: kare okunmaz); gordu(t, bul | None)."""

    def __init__(self, ortak, kamera, istek, gordu, on, kendi):
        self.ortak, self.kamera, self.istek, self.gordu, self.on, self.kendi = ortak, kamera, istek, gordu, on, kendi

    hata = property(lambda self: self.ortak.tanici and self.ortak.tanici.hata)
    yeniden = property(lambda self: self.ortak.tanici.yeniden if self.ortak.tanici else 0)

    def taze(self, now, sure=0.5):
        return bool(self.ortak.tanici) and self.ortak.tanici.taze(now, sure)

    def close(self):
        self.ortak.birak(self)


class Ortak:
    """Tek işçi, birden çok kamera. Tanici'nin tek kamerası gibi davranır: istek() sıradakini seçer, wait() onun karesini verir."""

    def __init__(self, cfg, komut=None, saat=time.monotonic):
        self.ayar, self.neden = ayarla(cfg, bool(komut))
        self.model = bool(self.ayar["model"])
        self.ayar.update(isaret=copy.deepcopy(isaret.VARSAYILAN), kamera={"gecikme_s": 0.0})
        self.komut = komut or [sys.executable, os.path.abspath(__file__), "--isci", json.dumps(self.ayar)]
        self.cv = bool(komut) or importlib.util.find_spec("cv2") is not None
        self.saat, self.uclar, self.tanici, self.kilit = saat, [], None, threading.Lock()
        self.sira, self.i, self.eski, self.verildi = None, 0, {}, None
        self.kapan = threading.Event()

    def ekle(self, kamera, istek, gordu, on=False, kendi=False):
        """on: ön kamera. kendi: bu işçiyi yalnız bu uç kullanıyor, kapanınca işçi de kapanır."""
        u = Uc(self, kamera, istek, gordu, on, kendi)
        with self.kilit:
            self.uclar.append(u)
            if self.tanici is None and self.cv:
                self.tanici = Tanici(self.ayar, self, self._istek, self._gordu, self.komut)
        return u

    def birak(self, u):
        with self.kilit:
            if u in self.uclar:
                self.uclar.remove(u)
        if u.kendi:
            self.kapat()

    def kapat(self):
        self.kapan.set()
        if self.tanici:
            self.tanici.close()

    # ---- Tanici'nin iş parçacığından ----
    def _istek(self):
        """Sırada kim var: bir kare ön, bir kare aynalar. Sırası gelen istemiyorsa öteki alır."""
        self.i += 1
        for u in sorted(self.uclar, key=lambda u: u.on != (self.i % 2 == 0)):
            try:
                ne = int(u.istek()) if u.kamera is not None else 0
            except Exception:                                # bir kullanıcının hatası ötekinin tanımasını durdurmasın
                log.warning("Tanıma isteği okunamadı", exc_info=True)
                ne = 0
            if ne:
                self.sira = u
                return ne
        self.sira = None
        return 0

    @property
    def cekim_t(self):
        return getattr(getattr(self.sira, "kamera", None), "cekim_t", None)

    def wait(self, timeout=1.0):
        if self.verildi is not None and self.tanici and self.tanici.ms:      # son karenin süresi payını doldurana kadar bekle; kare beklemeden SONRA alınır, bayat olmaz
            dinlen = self.tanici.ms / 1000 / self.ayar["pay"] - (self.saat() - self.verildi)
            if dinlen > 0:
                self.kapan.wait(min(dinlen, 1.0))
        u = self.sira
        if u is None or u.kamera is None:
            return None
        f = u.kamera.wait(timeout)
        if f is None or f is self.eski.get(id(u)):           # donmuş kamera son kareyi yeniden verir: araya öteki kamera girince Tanici anlayamaz
            return None
        self.eski[id(u)], self.verildi = f, self.saat()
        return f

    def _gordu(self, t, bul):
        u = self.sira
        if u is not None:
            u.gordu(t, bul)


def kur(app, pilot, cfg):
    """Aracın tek işçisi. Süreç, ilk kamera kare isteyince açılır."""
    o = pilot.nesne = Ortak(cfg)

    async def kapat(app):
        o.kapat()
    app.on_cleanup.append(kapat)
    return o


if __name__ == "__main__" and "--isci" in sys.argv:
    isci_ana(sys.argv[sys.argv.index("--isci") + 1])
