#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zifyr sürüş videosunu bilgisayarda düzeltir: titremeyi aracın hareket sensörüyle alır, istenen yeri kapatır. Araca bağlanmaz. Belge: video_duzelt.md

    python3 video_duzelt.py surus.mp4                              yanındaki surus.olcum ile titremeyi al
    python3 video_duzelt.py surus.mp4 --yalniz-kapat --yuz         titremeye dokunma, yüz sandığı yerleri kapat
    python3 video_duzelt.py surus.mp4 --kapat 60,20,25,30@3-8      soldan %60, üstten %20, en %25, boy %30, 3. ile 8. saniye arası

OpenCV ister (python3 -m pip install opencv-python). Asıl video değişmez, yanına "-duzgun.mp4" yazılır."""
import argparse
import collections
import math
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = np = None

FOV = 92.0                               # ön kameranın yatay görüşü (pi/konfor.py → cizgi.on.fov); ölçülünce --gorus ile verilir
YAKIN = 1.12                             # kenarda boşluk görünmesin diye görüntü bu kadar büyütülür
YUMUSAK_S = 0.5                          # bundan yavaş dönüş sürüşün kendisidir, dokunulmaz
GECIKME_S = 0.15                         # kare anı ile sensör anı arasında aranan en büyük kayma
ACIKLAMA = 0.5                           # sensör, görüntüdeki dönmenin en az bu kadarını açıklamalı
KAZANC = 0.10                            # titreme en az bu kadar azalmadıysa video yazılmaz
HUCRE = 6                                # kapatılan yerde kalan en çok renk karesi
TUT_S = 0.5                              # bulunan yüz bu kadar önce ve sonra da kapalı kalır
# Aracın eksenleri (x ileri, y sol, z yukarı) → kameranınkiler (x sağ, y aşağı, z ileri). Başlangıç tahminidir, kayıttan düzeltilir.
EKSEN = ((0.0, -1.0, 0.0), (0.0, 0.0, -1.0), (1.0, 0.0, 0.0))


class Olmadi(Exception):
    pass


def olcum_oku(yol):
    """→ (kare anları, sensör anları, dönme rad/sn [n×3])"""
    k, t, g = [], [], []
    for s in Path(yol).read_text("ascii", "replace").splitlines():
        p = s.split(",")
        try:
            if p[0] == "K" and len(p) == 2:
                k.append(float(p[1]))
            elif p[0] == "I" and len(p) == 8:
                x = [float(a) for a in p[1:]]
                t.append(x[0]), g.append([math.radians(a) for a in x[4:7]])
        except ValueError:
            continue                     # güç kesilince yarım kalan son satır
    return np.array(k), np.array(t), np.array(g).reshape(-1, 3)


def odak(w, gorus):
    return w / 2 / math.tan(math.radians(gorus) / 2)


def donme(a, b, f):
    """İki gri kare arasında kameranın dönmesi (rad, x y z). Yol akışı ve hareket eden cisimler ayıklanır; bulunamazsa None."""
    p = cv2.goodFeaturesToTrack(a, 300, 0.01, 8)
    if p is None or len(p) < 20:
        return None
    q, st, _ = cv2.calcOpticalFlowPyrLK(a, b, p, None, winSize=(21, 21), maxLevel=3)
    st = st.ravel() == 1
    if st.sum() < 20:
        return None
    h, w = a.shape
    x, y = ((p[st].reshape(-1, 2) - (w / 2, h / 2)) / f).T
    d = (q[st] - p[st]).reshape(-1, 2) / f
    # Dönen kamerada duran nokta: u = xy·rx − (1+x²)·ry + y·rz,  v = (1+y²)·rx − xy·ry − x·rz. Son sütun ileri gidişin yayılmasıdır.
    A = np.concatenate([np.stack([x * y, -(1 + x * x), y, x], 1), np.stack([1 + y * y, -x * y, -x, y], 1)])
    B, n = np.concatenate([d[:, 0], d[:, 1]]), len(x)
    agir = np.ones(n)
    r = None
    for _ in range(8):
        W = np.sqrt(np.concatenate([agir, agir]))
        r = np.linalg.lstsq(A * W[:, None], B * W, rcond=None)[0]
        e = ((A * r).sum(1) - B).reshape(2, n)
        e = np.hypot(e[0], e[1])
        s = max(1.5 * np.median(e), 0.2 / f)
        agir = 1 / (1 + (e / s) ** 2)
    return r[:3]


def kareler(yol):
    v = cv2.VideoCapture(str(yol))
    if not v.isOpened():
        raise Olmadi(f"Video açılamadı: {yol}")
    try:
        while True:
            var, k = v.read()
            if not var:
                return
            yield k
    finally:
        v.release()


def donmeler(kare_akisi, gorus):
    """→ (n−1)×3 dönme; ölçülemeyen satır NaN"""
    once, l = None, []
    for k in kare_akisi:
        g = cv2.cvtColor(k, cv2.COLOR_BGR2GRAY)
        kat = 480 / g.shape[1]
        if kat < 1:
            g = cv2.resize(g, None, fx=kat, fy=kat, interpolation=cv2.INTER_AREA)
        if once is not None:
            r = donme(once, g, odak(g.shape[1], gorus))
            l.append([math.nan] * 3 if r is None else r)
        once = g
    return np.array(l).reshape(-1, 3)


def sensor_donme(k, t, g, gecikme):
    """Kareler arasında sensörün gördüğü toplam dönme (n−1)×3."""
    top = np.vstack([np.zeros(3), np.cumsum((g[1:] + g[:-1]) / 2 * np.diff(t)[:, None], 0)])
    an = np.stack([np.interp(k + gecikme, t, top[:, i]) for i in range(3)], 1)
    return np.diff(an, axis=0)


def esle(goz, k, t, g):
    """Kare anı ile sensör anı arasındaki kaymayı ve eksen eşlemesini kayıttan bulur → (gecikme, eşleme 3×3, açıklanan oran)"""
    var = np.isfinite(goz).all(1)
    if var.sum() < 30:
        raise Olmadi("Görüntü çok karanlık ya da çok düz, titreme ölçülemedi")
    y, E = goz[var] - goz[var].mean(0), np.array(EKSEN)
    en = (0.0, E, -math.inf)

    def dene(d):
        x = sensor_donme(k, t, g, d)[var]
        x = x - x.mean(0)
        bag = 0.02 * np.trace(x.T @ x) + 1e-9        # az dönen eksende tahmin eksende kalır
        M = np.linalg.solve(x.T @ x + bag * np.eye(3), x.T @ y + bag * E.T).T
        return d, M, 1 - ((y - x @ M.T) ** 2).sum() / max((y ** 2).sum(), 1e-12)
    for adim, yari in ((0.01, GECIKME_S), (0.001, 0.01)):
        for d in np.arange(en[0] - yari, en[0] + yari + adim / 2, adim):
            s = dene(d)
            en = s if s[2] > en[2] else en
    return en


def yumusat(x, sigma):
    n = max(1, int(3 * sigma))
    c = np.exp(-0.5 * (np.arange(-n, n + 1) / max(sigma, 1e-6)) ** 2)
    c /= c.sum()
    return np.stack([np.convolve(np.pad(x[:, i], n, mode="reflect", reflect_type="odd") if len(x) > n else np.pad(x[:, i], n, mode="edge"), c, "valid") for i in range(x.shape[1])], 1)


def duzeltme(don, fps, w, h, gorus):
    """Kare başına uygulanacak dönme n×3; büyütme payını aşmaz."""
    yol = np.vstack([np.zeros(3), np.cumsum(don, 0)])
    f, pay = odak(w, gorus), (YAKIN - 1) / 2 / YAKIN
    sinir = np.array([math.atan(pay * h / f), math.atan(pay * w / f), 2 * pay * h / w]) * 0.7
    return sinir * np.tanh((yol - yumusat(yol, YUMUSAK_S * fps)) / sinir)      # kameradan olması gereken kameraya


def cevir(k, r, gorus):
    h, w = k.shape[:2]
    f = odak(w, gorus)
    K = np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]])
    Z = np.array([[f * YAKIN, 0, w / 2], [0, f * YAKIN, h / 2], [0, 0, 1]])
    return cv2.warpPerspective(k, Z @ cv2.Rodrigues(np.array(r, float))[0] @ np.linalg.inv(K), (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def titreme(don):
    """Kareden kareye dönmenin hızlı değişen payı (derece)."""
    d = don[np.isfinite(don).all(1)]
    return math.degrees(float(np.sqrt((np.diff(d, axis=0) ** 2).sum(1).mean()))) if len(d) > 2 else 0.0


# ---- Kapatma ----
def kutu_oku(m):
    """'60,20,25,30@3-8' → (x, y, w, h oran, başlangıç sn, bitiş sn)"""
    yer, _, sure = m.partition("@")
    try:
        x, y, w, h = (float(a) / 100 for a in yer.split(","))
        b, s = (float(a) for a in sure.split("-")) if sure else (0.0, math.inf)
    except ValueError:
        raise argparse.ArgumentTypeError(f"“{m}” okunamadı. Örnek: 60,20,25,30 ya da 60,20,25,30@3-8") from None
    if not (0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1 and 0 < h <= 1 and b < s):
        raise argparse.ArgumentTypeError(f"“{m}”: sayılar yüzdedir, soldan ve üstten 0–99, en ve boy 1–100")
    return x, y, w, h, b, s


def kapla(k, x, y, w, h):
    """Yeri birkaç kaba kareye indirir; asıl görüntü geri çıkarılamaz."""
    H, W = k.shape[:2]
    x0, y0, x1, y1 = max(0, int(x)), max(0, int(y)), min(W, math.ceil(x + w)), min(H, math.ceil(y + h))
    if x1 <= x0 or y1 <= y0:
        return
    en, boy = x1 - x0, y1 - y0
    n, m = max(1, round(HUCRE * en / max(en, boy))), max(1, round(HUCRE * boy / max(en, boy)))
    k[y0:y1, x0:x1] = cv2.resize(cv2.resize(k[y0:y1, x0:x1], (n, m), interpolation=cv2.INTER_AREA), (en, boy), interpolation=cv2.INTER_NEAREST)


class Bulucu:
    """OpenCV ile gelen hazır tanıyıcılar; indirme yok. Karanlıkta, yandan ya da uzaktan bakan yüzü kaçırır."""
    def __init__(self, yuz, plaka):
        ad = (["haarcascade_frontalface_default.xml", "haarcascade_profileface.xml"] if yuz else []) + (["haarcascade_russian_plate_number.xml"] if plaka else [])
        self.l = [cv2.CascadeClassifier(cv2.data.haarcascades + a) for a in ad]
        if any(c.empty() for c in self.l):
            raise Olmadi("OpenCV’nin yüz dosyaları eksik. opencv-python paketini yeniden kur.")

    def __call__(self, k):
        g = cv2.equalizeHist(cv2.cvtColor(k, cv2.COLOR_BGR2GRAY))
        ayna, W = cv2.flip(g, 1), g.shape[1]
        l = []
        for i, c in enumerate(self.l):
            l += [tuple(map(int, r)) for r in c.detectMultiScale(g, 1.1, 4, minSize=(24, 24))]
            if i == 1:                   # yan yüz tanıyıcısı yalnız bir yöne bakanı bilir
                l += [(W - int(x) - int(w), int(y), int(w), int(h)) for x, y, w, h in c.detectMultiScale(ayna, 1.1, 4, minSize=(24, 24))]
        return [(x - w * 0.25, y - h * 0.3, w * 1.5, h * 1.6) for x, y, w, h in l]


def kapat(akis, kutular, bulucu, fps, say=None):
    """Kareleri kapatarak verir. Bulunan yer TUT_S önce ve sonra da kapalı kalır, tek karelik kaçırma yüzü göstermez."""
    n = max(1, round(TUT_S * fps)) if bulucu else 0
    ara = collections.deque()            # (sıra, kare, bulunanlar)
    gecmis = collections.deque(maxlen=n or 1)

    def ver():
        i, k, bulunan = ara.popleft()
        yer = [b for g in gecmis for b in g] + bulunan + [b for _, _, g in ara for b in g]
        if bulucu:
            gecmis.append(bulunan)
        H, W = k.shape[:2]
        for b in yer:
            kapla(k, *b)
        for x, y, w, h, b, s in kutular:
            if b <= i / fps <= s:
                kapla(k, x * W, y * H, w * W, h * H)
        return k
    for i, k in enumerate(akis):
        b = bulucu(k) if bulucu else []
        if say is not None:
            say[0] += bool(b)
        ara.append((i, k.copy(), b))
        if len(ara) > n:
            yield ver()
    while ara:
        yield ver()


def yaz(akis, yol, fps, w, h):
    """H.264 (ffmpeg varsa) ya da OpenCV'nin kendi yazıcısı. Yarım dosya bırakmaz."""
    gecici = yol.with_name("." + yol.stem + ".yarim.mp4")
    try:
        if shutil.which("ffmpeg"):
            p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", f"{fps:.4f}", "-i", "-", "-an", "-c:v", "libx264", "-crf", "19",
                                  "-pix_fmt", "yuv420p", "-vf", "crop=trunc(iw/2)*2:trunc(ih/2)*2", "-movflags", "+faststart", str(gecici)], stdin=subprocess.PIPE)
            try:
                for k in akis:
                    p.stdin.write(k.tobytes())
            except BrokenPipeError:
                pass
            finally:
                try:
                    p.stdin.close()
                except BrokenPipeError:
                    pass
                kod = p.wait()
            if kod:
                raise Olmadi("Video yazılamadı, ffmpeg hata verdi")
        else:
            v = cv2.VideoWriter(str(gecici), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
            if not v.isOpened():
                raise Olmadi("Video yazılamadı")
            for k in akis:
                v.write(k)
            v.release()
        gecici.replace(yol)
    finally:
        gecici.unlink(missing_ok=True)


def duzelt(video, cikti, olcum=None, gorus=FOV, kutular=(), bulucu=None, sabitle=True, soyle=print):
    v = cv2.VideoCapture(str(video))
    if not v.isOpened():
        raise Olmadi(f"Video açılamadı: {video}")
    fps, w, h = v.get(cv2.CAP_PROP_FPS) or 30.0, int(v.get(cv2.CAP_PROP_FRAME_WIDTH)), int(v.get(cv2.CAP_PROP_FRAME_HEIGHT))
    v.release()
    akis, sonuc = (lambda: kareler(video)), {}
    if sabitle:
        soyle("Titreme ölçülüyor…")
        goz = donmeler(kareler(video), gorus)
        k, t, g = olcum_oku(olcum)
        if abs(len(k) - len(goz) - 1) > 2 or len(t) < 50:
            raise Olmadi(f"Hareket kaydı bu videonun değil ya da eksik: videoda {len(goz) + 1}, kayıtta {len(k)} kare var. Titremeye dokunmadan kapatmak için --yalniz-kapat yaz.")
        n = min(len(k) - 1, len(goz))
        k, goz = k[:n + 1], goz[:n]
        gec, M, oran = esle(goz, k, t, g)
        if oran < ACIKLAMA:
            raise Olmadi(f"Hareket kaydı görüntüyle uyuşmadı (uyum %{max(0, oran) * 100:.0f}, en az %{ACIKLAMA * 100:.0f} gerekir), video yazılmadı. Araç bu videoda neredeyse hiç sarsılmamış olabilir.")
        don = sensor_donme(k, t, g, gec) @ M.T
        gercek = n / max(k[-1] - k[0], 1e-6)              # saniyede gerçek kare: kare atlandıysa videonunkinden farklıdır
        duz = duzeltme(don, gercek, w, h, gorus)
        akis = lambda: (cevir(x, duz[min(i, n)], gorus) for i, x in enumerate(kareler(video)))  # noqa: E731
        once, sonra = titreme(goz), titreme(donmeler(akis(), gorus) / YAKIN)
        sonuc = {"gecikme_ms": gec * 1000, "uyum": oran, "once": once, "sonra": sonra}
        soyle(f"Kare ile sensör arasındaki kayma {gec * 1000:.0f} ms, uyum %{oran * 100:.0f}. Titreme {once:.2f}°, düzeltince {sonra:.2f}°.")
        if sonra > once * (1 - KAZANC):
            raise Olmadi("Video belirgin biçimde düzelmedi, yazılmadı.")
    say = [0]
    soyle("Video yazılıyor…")
    yaz(kapat(akis(), kutular, bulucu, fps, say) if kutular or bulucu else akis(), Path(cikti), fps, w, h)
    if bulucu:
        sonuc["bulunan"] = say[0]
        soyle(f"{say[0]} karede yer bulundu ve kapatıldı. Bu araç yüz ya da plaka kaçırabilir: paylaşmadan önce videoyu baştan sona izle, kalan yeri --kapat ile kapat.")
    return sonuc


def main(argv=None):
    a = argparse.ArgumentParser(description="Zifyr sürüş videosunu düzeltir: titremeyi alır, istenen yeri kapatır.")
    a.add_argument("video", type=Path)
    a.add_argument("--olcum", type=Path, help="hareket kaydı (yoksa videonun yanındaki .olcum)")
    a.add_argument("--cikti", type=Path)
    a.add_argument("--gorus", type=float, default=FOV, help=f"kameranın yatay görüşü, derece ({FOV:.0f})")
    a.add_argument("--kapat", type=kutu_oku, action="append", default=[], metavar="X,Y,EN,BOY[@BAŞ-SON]", help="yüzde olarak kapatılacak yer, saniye aralığı isteğe bağlı")
    a.add_argument("--yuz", action="store_true", help="yüz sandığı yerleri kapat (kaçırabilir)")
    a.add_argument("--plaka", action="store_true", help="plaka sandığı yerleri kapat (kaçırabilir)")
    a.add_argument("--yalniz-kapat", action="store_true", help="titremeye dokunma")
    s = a.parse_args(argv)
    if cv2 is None:
        print("OpenCV kurulu değil. Kurmak için: python3 -m pip install opencv-python", file=sys.stderr)
        return 1
    if s.yalniz_kapat and not (s.kapat or s.yuz or s.plaka):
        a.error("--yalniz-kapat yanında --kapat, --yuz ya da --plaka gerekir")
    if not 30 <= s.gorus <= 150:
        a.error("--gorus 30 ile 150 arasında olmalı")
    olcum, cikti = s.olcum or s.video.with_suffix(".olcum"), s.cikti or s.video.with_name(s.video.stem + "-duzgun.mp4")
    try:
        if not s.video.is_file():
            raise Olmadi(f"Video bulunamadı: {s.video}")
        if cikti.resolve() == s.video.resolve():
            raise Olmadi("Çıktı asıl videonun üstüne yazılamaz, --cikti ile başka ad ver")
        if not s.yalniz_kapat and not olcum.is_file():
            raise Olmadi(f"Hareket kaydı bulunamadı: {olcum}. Panelde videonun altındaki “Hareket kaydı” düğmesiyle indir, videoyla aynı klasöre koy.")
        duzelt(s.video, cikti, olcum, s.gorus, s.kapat, Bulucu(s.yuz, s.plaka) if s.yuz or s.plaka else None, not s.yalniz_kapat)
    except (Olmadi, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    print(f"Hazır: {cikti}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
