#!/usr/bin/env python3
"""Zifyr: basılı işaret (AprilTag 36h11) tanıma. Ayrıntı ve menzil hesabı: ../isaret-ve-takip.md

Üç parça:
  * bul()       : gri görüntü → işaretler ve araca göre yerleri (OpenCV; 4.6 ve 4.7+ arayüzlerinin ikisi de)
  * isci_ana()  : AYRI SÜREÇ. Boruyla JPEG alır, JSON satırı döndürür (python3 isaret.py --isci '<ayar>')
  * Tanici      : sunucu tarafı. Son kareyi sürece verir, yanıtı süreyle bekler; süreç takılırsa öldürüp yeniden açar.
Sürüş döngüsü hiçbirini beklemez: yalnız son sonucu okur. Sunucu süreci OpenCV'yi hiç yüklemez.

Çerçeve: x burun ucundan ileri, y sağa, z yerden yukarı (m)."""
import importlib.util
import json
import logging
import math
import os
import select
import struct
import subprocess
import sys
import threading
import time

import cizgi

log = logging.getLogger("zifyr")

VARSAYILAN = {
    # Kamera: Blender v3 cam_front (yerden 5,2 cm, 5,3° aşağı, arka akstan 44,2 cm). fx / fy: OV4689 640 × 480, orta kırpma
    # varsayımı (84° × 54° görüşten 68° × 54°). Kamera gelince ölç: python3 isaret.py --odak 1.00 foto.jpg
    "kamera": {"en": 640, "boy": 480, "fx": 471.0, "fy": 471.0, "ileri_m": 0.4417, "yukseklik_m": 0.052, "egim_deg": 5.3,
               "gecikme_s": 0.08},
    # İşaretler: no → görevi ve siyah karenin kenarı (m). ters: başlangıç levhasının arka yüzü (yanlış yönden gelen bunu görür).
    "isaretler": {"1": {"gorev": "takip", "olcu_m": 0.16}, "10": {"gorev": "baslangic", "olcu_m": 0.16},
                  "11": {"gorev": "ters", "olcu_m": 0.16}, "12": {"gorev": "zemin", "olcu_m": 0.16},
                  # bolum: pistin bölüm sınırları (bolum.py). av: işaret avı, 21 → 1 … 30 → 10 (av.py)
                  **{str(n): {"gorev": "bolum", "olcu_m": 0.16} for n in range(13, 18)},
                  **{str(n): {"gorev": "av", "olcu_m": 0.16} for n in range(21, 31)},
                  # bahce: saksı ya da sıra başı (bahce.py), küçük levha
                  **{str(n): {"gorev": "bahce", "olcu_m": 0.08} for n in range(31, 43)},
                  # park: duvardaki park işareti (yanas.py, kamera_ayar.py). levha: 50 dur, 51 ve 52 hız, 53 sınır bitti (levha.py). oda: oda.py
                  "2": {"gorev": "park", "olcu_m": 0.10}, "18": {"gorev": "gel", "olcu_m": 0.055},      # 18: telefon ekranında (gel.py)
                  **{str(n): {"gorev": "levha", "olcu_m": 0.16} for n in range(50, 54)},
                  # pit: pit durağının çizgisi (pit.py). kapi: sanal pistin kapıları (sanal_pist.py)
                  "80": {"gorev": "pit", "olcu_m": 0.16}, **{str(n): {"gorev": "kapi", "olcu_m": 0.16} for n in range(81, 85)},
                  # Oyunlar (../kapisma.md): 3–9 araçların arkası, 43–49 güç levhaları, 54–59 trafik ışığının altı
                  **{str(n): {"gorev": g, "olcu_m": o} for a, b, g, o in ((3, 10, "arac", 0.08), (43, 50, "guc", 0.16), (54, 60, "isik", 0.10)) for n in range(a, b)},
                  **{str(n): {"gorev": "oda", "olcu_m": 0.16} for n in range(60, 72)},
                  # 100–119 garaj gözleri: yalnız arka kamera arar (garaj_hat.py ArkaGoz); tabloda olmayan numara atlanır
                  # kart: komut kartları (kart.py)
                  **{str(n): {"gorev": "kart", "olcu_m": 0.16} for n in range(90, 98)}},
    "zaman_asimi_s": 0.4,          # tanıma süreci bir kareye bu sürede yanıt vermezse öldürülür ve yeniden açılır
    "en_cok_hz": 30,
}


# --- Geometri -----------------------------------------------------------------
def araca(k, v, yon=False, burun_m=0.455):
    """Kamera çerçevesi (x sağ, y aşağı, z ileri) → araç çerçevesi (ileri, sağ, yukarı). yon=True: yalnız döndür."""
    a = math.radians(k["egim_deg"])
    c, s = math.cos(a), math.sin(a)
    x, y, z = (float(q) for q in v)
    f, r, u = z * c - y * s, x, -z * s - y * c
    return (f, r, u) if yon else (f + k["ileri_m"] - burun_m, r, u + k["yukseklik_m"])


def menzil_m(olcu_m, fx, piksel):
    """Karşıdan bakan işaretin kenarı 'piksel' piksele indiği uzaklık."""
    return olcu_m * fx / piksel


# --- OpenCV ------------------------------------------------------------------
class Bulucu:
    def __init__(self, ayar, burun_m=0.455):
        import cv2
        import numpy as np
        self.cv2, self.np, self.k, self.burun = cv2, np, ayar["kamera"], burun_m
        self.isaretler = {int(n): q for n, q in ayar["isaretler"].items()}
        self.uydur = bool(ayar.get("kenar_uydur"))          # küçük işaretin dönüklüğü için (garaj_hat.py)
        cv2.setNumThreads(1)                               # dört çekirdekten birini kullan, gerisi sürüş ve görüntüye
        ar = cv2.aruco
        sozluk = ar.getPredefinedDictionary(ar.DICT_APRILTAG_36h11)
        sozluk.maxCorrectionBits = 5                        # OpenCV bu ailede 0 verir; × 0,4 → en çok 2 bit düzeltilir
        yeni = hasattr(ar, "ArucoDetector")                # 4.7+ (Trixie 4.10) | eski işlevler (Bookworm 4.6)
        p = ar.DetectorParameters() if yeni else ar.DetectorParameters_create()
        p.adaptiveThreshWinSizeMin, p.adaptiveThreshWinSizeMax, p.adaptiveThreshWinSizeStep = 5, 35, 10      # yakında yerdeki işaretin bir birimi 27 piksel
        p.minMarkerPerimeterRate = 0.06                    # ≈ 10 piksel kenar: altı zaten okunmaz
        p.cornerRefinementMethod, p.cornerRefinementWinSize = ar.CORNER_REFINE_SUBPIX, 3
        p.minDistanceToBorder, p.perspectiveRemovePixelPerCell = 0, 8
        p.errorCorrectionRate = 0.4                        # fazlasını düzeltme: yanlış okumaktansa okumasın
        self.ara = ar.ArucoDetector(sozluk, p).detectMarkers if yeni else (lambda g: ar.detectMarkers(g, sozluk, parameters=p))

    def _kenar_uydur(self, gri, c):
        """Köşeler, dört dış kenara uydurulan doğruların kesişiminden. 30 piksellik işarette köşe araması bir pikseli aşan hata yapıyor,
        kenarın bütünü 0,1 pikselin altında kalıyor (yapay görüntü). Dönüş: köşeler ya da None (kenar seçilmiyor)."""
        cv2, np = self.cv2, self.np
        c, L = c.astype(np.float64), []
        orta, G = c.mean(0), gri.astype(np.float32)
        for i in range(4):
            a, e = c[i], c[(i + 1) % 4] - c[i]
            boy = float(np.hypot(*e))
            if boy < 10:
                return None
            e = e / boy
            n = np.array([e[1], -e[0]])
            n = n if n @ (a - orta) > 0 else -n
            s = np.linspace(0.12, 0.88, max(8, int(boy))) * boy
            t = np.arange(-2.5, 2.51, 0.25) * max(1.0, min(1.6, boy / 40))
            P = (a + s[:, None, None] * e + t[None, :, None] * n).astype(np.float32)
            v = cv2.remap(G, P[..., 0], P[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            g = np.clip(np.gradient(v, axis=1), 0, None)     # karadan beyaza
            w = g.sum(1)
            ok = w > 15
            if ok.sum() < 6:
                return None
            y, x = (g * t).sum(1)[ok] / w[ok], s[ok]
            k = np.polyfit(x, y, 1)
            r = np.abs(y - np.polyval(k, x))
            m = r < max(0.15, 2 * float(r.std()))
            if m.sum() < 5:
                return None
            k = np.polyfit(x[m], y[m], 1)
            L.append((a + n * k[1], e + n * k[0]))
        C = []
        for i in range(4):
            (p, u), (q, v) = L[i - 1], L[i]
            A = np.array([u, -v]).T
            if abs(np.linalg.det(A)) < 0.2:
                return None
            C.append(p + u * np.linalg.solve(A, q - p)[0])
        C = np.array(C)
        return C if np.abs(C - c).max() < 4 else None

    def bul(self, gri):
        """Gri görüntüdeki bilinen işaretler: [{no, x, y, z, n, u, px, kenarda}].
        n: yüzün baktığı yön, u: işaretin üstü, px: kenarı kaç piksel, k: köşeleri, kenarda: beyaz çerçevesi görüntüden taşıyor (yönü güvenilmez)."""
        cv2, np = self.cv2, self.np
        k, oran = self.k, gri.shape[1] / self.k["en"]
        K = np.array([[k["fx"] * oran, 0, (gri.shape[1] - 1) / 2], [0, k["fy"] * oran, (gri.shape[0] - 1) / 2], [0, 0, 1.0]])
        koseler, nolar, _ = self.ara(gri)
        out = []
        for c, no in zip(koseler, [] if nolar is None else nolar.ravel()):
            q = self.isaretler.get(int(no))
            if q is None:
                continue
            h = q["olcu_m"] / 2
            c = c.reshape(4, 2)
            if self.uydur and (y := self._kenar_uydur(gri, c)) is not None:
                c = y
            obj = np.array([[-h, h, 0], [h, h, 0], [h, -h, 0], [-h, -h, 0]], np.float64)
            n, R, T, hata = cv2.solvePnPGeneric(obj, c.astype(np.float64), K, None, flags=cv2.SOLVEPNP_IPPE_SQUARE)[:4]
            if not n:
                continue
            cozum = []
            for r, t in zip(R, T):
                M = cv2.Rodrigues(r)[0]
                cozum.append((araca(k, t.ravel(), burun_m=self.burun), araca(k, M[:, 2], True), araca(k, M[:, 1], True)))
            # Kare işaretin iki çözümü vardır. Yerdekinde yukarı bakanı, levhada izdüşümü köşelere daha iyi oturanı (ilki) seç;
            # ilk çözüm levhayı öne arkaya yatık gösteriyor, ikincisi dik gösteriyorsa ikincisi doğrudur.
            if q["gorev"] == "zemin":
                p, nn, uu = max(cozum, key=lambda z: z[1][2])
            else:
                p, nn, uu = cozum[1] if len(cozum) > 1 and abs(cozum[0][1][2]) > abs(cozum[1][1][2]) + 0.25 else cozum[0]
            px = float(np.linalg.norm(c - np.roll(c, 1, 0), axis=1).mean())
            if not all(math.isfinite(z) for z in p) or float(hata[0].ravel()[0]) > max(2.0, px * 0.06):
                continue
            kenar = min(c[:, 0].min(), c[:, 1].min(), gri.shape[1] - 1 - c[:, 0].max(), gri.shape[0] - 1 - c[:, 1].max())
            out.append({"no": int(no), "x": round(p[0], 4), "y": round(p[1], 4), "z": round(p[2], 4),
                        "n": [round(z, 4) for z in nn], "u": [round(z, 4) for z in uu], "px": round(px, 1),
                        "kenarda": bool(kenar < px / 8),
                        # köşeler: ayardaki çözünürlükte, görüntünün ortasından piksel (kamera_ayar.py)
                        "k": [[round(float(u - K[0, 2]) / oran, 2), round(float(v - K[1, 2]) / oran, 2)] for u, v in c]})
        return out


# --- Ayrı süreç ----------------------------------------------------------------
BAS = struct.Struct("<dIB")                                 # karenin zamanı (monotonic, sn), JPEG uzunluğu, ne aranacak
ISARET, CIZGI = 1, 2


def isci_ana(ayar_json):
    """stdin: BAS + JPEG …; stdout: satır başına bir JSON. Boru kapanınca süreç biter."""
    ayar = json.loads(ayar_json)
    try:
        os.nice(5)                                          # sürüş sunucusu her zaman önce
    except OSError:
        pass
    gir, cik = sys.stdin.buffer, sys.stdout
    try:
        import cv2
        import numpy as np
        b, cz = Bulucu(ayar, ayar.get("burun_m", 0.455)), cizgi.CizgiBulucu(ayar, ayar.get("burun_m", 0.455))
    except Exception as exc:                                # OpenCV yok ya da aruco modülü eksik
        print(json.dumps({"hata": f"{type(exc).__name__}: {exc}"}), file=cik, flush=True)
        return
    print(json.dumps({"hazir": cv2.__version__}), file=cik, flush=True)
    while True:
        h = gir.read(BAS.size)
        if len(h) < BAS.size:
            return
        t, n, ne = BAS.unpack(h)
        veri = gir.read(n)
        t0, bul, cizgiler = time.perf_counter(), [], None
        try:
            g = cv2.imdecode(np.frombuffer(veri, np.uint8), cv2.IMREAD_GRAYSCALE)
            bozuk = g is None
            if ne & ISARET and not bozuk:
                bul = b.bul(g)
            if ne & CIZGI and not bozuk:
                cizgiler = cz.bul(g)
        except cv2.error:
            bozuk = True
        print(json.dumps({"t": t, "ms": round((time.perf_counter() - t0) * 1000, 1), "bozuk": bozuk, "bul": bul, "cizgi": cizgiler}), file=cik, flush=True)


class Tanici:
    """Kamerayı ve tanıma sürecini kendi iş parçacığında yürütür. istek(): şu an ne aranacak, ISARET | CIZGI (0 ise kare okunmaz).
    sonuc(t, bulunanlar) her işlenen karede bu iş parçacığından çağrılır; bant parçaları self.cizgi'dedir."""

    def __init__(self, ayar, kamera, istek, sonuc, komut=None):
        self.ayar, self.kamera, self.istek, self.sonuc = ayar, kamera, istek, sonuc
        self.komut = komut or [sys.executable, os.path.abspath(__file__), "--isci", json.dumps(ayar)]
        self.proc, self.surum, self.son_kare, self.son_ok = None, None, -1e9, -1e9
        self.ms = self.cizgi = None
        self.hata = None if komut or importlib.util.find_spec("cv2") else "OpenCV kurulu değil (sudo apt install python3-opencv)"
        self.eskidi = False
        self.yeniden = 0                                    # kaç kez öldürülüp açıldı
        self.kapan = threading.Event()
        self._buf = b""
        self.is_ = None
        self.tak(kamera)

    def tak(self, kamera):
        """Kamera sonradan da gelebilir: benzetimde dünyanın kamerası sunucu kurulduktan sonra bağlanır."""
        self.kamera = kamera
        if kamera is not None and not self.hata and self.is_ is None:
            self.is_ = threading.Thread(target=self._dongu, name="isaret", daemon=True)
            self.is_.start()

    def taze(self, now, sure=0.5):
        """Kamera yeni kare veriyor ve tanıma yanıtlıyor mu?"""
        return now - self.son_ok < sure

    def neden(self, now):
        """Tanıma neden çalışmıyor (yoksa None)."""
        if self.kamera is None:
            return "Ön kamera yok"
        if self.hata:
            return self.hata
        if getattr(self.kamera, "gizli", False):
            return "Gizlilik açık, kameralar kapalı"
        if self.taze(now):
            return None
        if self.surum is None:
            return "İşaret tanıma hazırlanıyor"
        return "Kameradan yeni görüntü gelmiyor" if now - self.son_kare > 0.5 else "İşaret tanıma yanıt vermiyor"

    def yenile(self, ayar):
        """Kamera ayarı değişti: süreç bir sonraki karede yeni ayarla açılır."""
        self.ayar = ayar
        self.komut = [sys.executable, os.path.abspath(__file__), "--isci", json.dumps(ayar)]
        self.eskidi = True

    # Süreç
    def _ac(self):
        self._buf, self.surum = b"", None
        self.proc = subprocess.Popen(self.komut, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
        os.set_blocking(self.proc.stdin.fileno(), False)
        d = self._oku(time.monotonic() + 15.0)              # Pi'de OpenCV'nin ilk yüklenmesi birkaç saniye sürebilir
        if d is None or "hazir" not in d:
            hata = (d or {}).get("hata", "süreç açılmadı")
            self._oldur()
            raise RuntimeError(hata)
        self.surum = d["hazir"]
        log.info("İşaret tanıma hazır (OpenCV %s, ayrı süreç)", self.surum)

    def _oldur(self):
        p, self.proc = self.proc, None
        if p is not None:
            p.kill()
            p.stdin.close()
            p.stdout.close()
            p.wait()

    def _yaz(self, veri, son):
        fd, m = self.proc.stdin.fileno(), memoryview(veri)
        while m:
            kalan = son - time.monotonic()
            if kalan <= 0 or not select.select([], [fd], [], kalan)[1]:
                return False
            m = m[os.write(fd, m):]
        return True

    def _oku(self, son):
        fd = self.proc.stdout.fileno()
        while b"\n" not in self._buf:
            kalan = son - time.monotonic()
            if kalan <= 0 or self.kapan.is_set() or not select.select([fd], [], [], min(kalan, 0.5))[0]:
                if kalan <= 0 or self.kapan.is_set():
                    return None
                continue
            b = os.read(fd, 65536)
            if not b:
                return None
            self._buf += b
        satir, self._buf = self._buf.split(b"\n", 1)
        return json.loads(satir)

    def _dongu(self):
        eski, bos, bekle = None, 0.0, 1.0
        while not self.kapan.is_set():
            ne = int(self.istek())
            if not ne:
                bos = bos or time.monotonic()
                if self.proc is not None and time.monotonic() - bos > 30:      # yarım dakikadır gerekmiyor: belleği bırak
                    self._oldur()
                self.kapan.wait(0.1)
                continue
            bos = 0.0
            try:
                if self.eskidi:
                    self.eskidi = False
                    self._oldur()
                if self.proc is None:
                    self._ac()
                kare = self.kamera.wait(0.3)
                t = time.monotonic()
                if kare is None or kare is eski:            # kamera donarsa wait() son kareyi yeniden verir: o kare sayılmaz
                    self.cizgi = None
                    self.sonuc(t, None)
                    continue
                eski, self.son_kare = kare, t
                yas = max(0.0, t - (getattr(self.kamera, "cekim_t", None) or t))      # ağ kamerası karenin çekildiği anı da verir
                son = t + self.ayar["zaman_asimi_s"]
                d = self._oku(son) if self._yaz(BAS.pack(t, len(kare), ne) + kare, son) else None
                if d is None:
                    if self.kapan.is_set():
                        break
                    raise TimeoutError("süre doldu")
                self.ms, self.son_ok, bekle = d["ms"], time.monotonic(), 1.0
                self.cizgi = d.get("cizgi")
                self.sonuc(t - yas - self.ayar["kamera"]["gecikme_s"], d["bul"])
                self.kapan.wait(max(0.0, 1 / self.ayar["en_cok_hz"] - (time.monotonic() - t) - 0.004))
            except Exception as exc:                        # tanıma ne yaparsa yapsın sunucu sürmeye devam eder
                self._oldur()
                self.yeniden += 1
                log.warning("İşaret tanıma yeniden açılıyor (%s)", exc)
                if isinstance(exc, RuntimeError):
                    self.hata = f"İşaret tanıma açılmadı: {exc}" if self.yeniden >= 3 else None
                    if self.hata:
                        return
                self.kapan.wait(bekle)
                bekle = min(bekle * 2, 10.0)
        self._oldur()

    def close(self):
        self.kapan.set()
        if self.is_:
            self.is_.join(1.5)


def odak_olc(uzaklik_m, yol, no=1):
    """Karşıya, bilinen uzaklığa konmuş işaretten odak uzaklığı (piksel). Uzaklık merceğin önünden ölçülür."""
    import cv2
    import numpy as np
    g = cv2.imread(yol, cv2.IMREAD_GRAYSCALE)
    if g is None:
        return None
    b = Bulucu(VARSAYILAN)
    koseler, nolar, _ = b.ara(g)
    for c, n in zip(koseler, [] if nolar is None else nolar.ravel()):
        if int(n) == no:
            c, m = c.reshape(4, 2), VARSAYILAN["isaretler"][str(no)]["olcu_m"]
            yatay = (np.linalg.norm(c[1] - c[0]) + np.linalg.norm(c[2] - c[3])) / 2
            dusey = (np.linalg.norm(c[3] - c[0]) + np.linalg.norm(c[2] - c[1])) / 2
            return yatay * uzaklik_m / m, dusey * uzaklik_m / m
    return None


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--isci":
        isci_ana(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "--odak":
        r = odak_olc(float(sys.argv[2].replace(",", ".")), sys.argv[3])
        print(f'config.json → isaret.kamera: "fx": {r[0]:.0f}, "fy": {r[1]:.0f}' if r else "1 numaralı işaret bulunamadı")
    else:
        print('Kullanım: isaret.py --odak <mercekten işarete metre> <fotoğraf.jpg>')
