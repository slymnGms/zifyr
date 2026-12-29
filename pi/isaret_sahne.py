"""Zifyr: işaretler için yapay kamera. Testler ve `zifyr.py --sim --isaret-sahne takip|tur|cizgi|av|bahce|park|levha|oda|slalom|pit|kapi` kullanır; araçta yüklenmez.
Gerçek görüntünün yerine geçmez: düz ışıklı bir zeminde levhaları doğru perspektifle çizer, istenirse bulanıklık, ışık,
gürültü ve kapanma ekler."""
import math
import threading
import time

import cv2
import numpy as np

import isaret

_DOKU = {}


def doku(no, m=40):
    """Beyaz kenarı 1 birim olan işaret (10 × 10 birim, birim başına m piksel)."""
    if no not in _DOKU:
        s = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
        ciz = getattr(cv2.aruco, "generateImageMarker", None) or cv2.aruco.drawMarker
        _DOKU[no] = np.pad(ciz(s, no, 8 * m), m, constant_values=255)
    return _DOKU[no]


def levha(no, x, y, z, bakis_deg=180.0, olcu=0.16, zemin=False, ust_deg=0.0, yatik_deg=0.0):
    """İşaretin araç çerçevesindeki köşeleri (x burundan ileri, y sağ, z yukarı). bakis_deg: levha yüzünün baktığı yön
    (0 ileri, + sağa; 180 araca dönük). zemin: yerde yatar, ust_deg işaretin üst kenarının gösterdiği yön."""
    h = olcu / 2 * 10 / 8                                   # doku beyaz kenarı da içerir
    if zemin:
        a = math.radians(ust_deg)
        u, r = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
    else:
        a, b = math.radians(bakis_deg), math.radians(yatik_deg)
        r = np.array([math.sin(a), -math.cos(a), 0.0])      # levhaya bakana göre sağ
        u = np.array([0, 0, 1.0])
        r, u = r * math.cos(b) + u * math.sin(b), u * math.cos(b) - r * math.sin(b)
    m = np.array([x, y, z], float)
    return no, np.array([m - r * h + u * h, m + r * h + u * h, m + r * h - u * h, m - r * h - u * h])


def ciz(levhalar, ayar=None, isik=1.0, bulanik=0.0, hareket=(0, 0), gurultu=0.0, kapali=(), burun=0.455, parlak=0.0, tohum=0, zemin=None, parlak_yer=(0.45, 0.4)):
    """640 × 480 gri görüntü. hareket: karede (yatay, düşey) piksel kayması; kapali: [(x0, y0, x1, y1)] piksel dikdörtgenleri.
    zemin: (Zemin, x, y, yön): yerdeki bantlar; araç arka aksının dünyadaki yeri."""
    k = (ayar or isaret.VARSAYILAN)["kamera"]
    W, H = k["en"], k["boy"]
    a = math.radians(k["egim_deg"])
    c, s = math.cos(a), math.sin(a)
    ufuk = H / 2 - k["fy"] * math.tan(a)
    im = np.full((H, W), 92, np.float32)
    im[int(max(0, ufuk)):] = 70
    im[:, ::80] *= 0.8
    if zemin:
        zemin[0].ciz(im, k, burun, *zemin[1:])
    for no, P in sorted(levhalar, key=lambda q: -q[1][:, 0].mean()):
        q = P - np.array([k["ileri_m"] - burun, 0, k["yukseklik_m"]])
        cam = np.stack([q[:, 1], -q[:, 0] * s - q[:, 2] * c, q[:, 0] * c - q[:, 2] * s], 1)
        if (cam[:, 2] < 0.03).any():
            continue
        n = np.cross(cam[1] - cam[0], cam[3] - cam[0])
        if n @ cam[0] <= 0:                                  # arka yüzü görünüyor
            continue
        px = np.stack([k["fx"] * cam[:, 0] / cam[:, 2] + (W - 1) / 2, k["fy"] * cam[:, 1] / cam[:, 2] + (H - 1) / 2], 1).astype(np.float32)
        kenar = np.linalg.norm(px - np.roll(px, 1, 0), axis=1).max()
        t = doku(no)
        olcek = 1
        while t.shape[0] / olcek > 3 * kenar and t.shape[0] // (olcek * 2) >= 20:      # küçükken örtüşme olmasın
            olcek *= 2
        if olcek > 1:
            t = cv2.resize(t, None, fx=1 / olcek, fy=1 / olcek, interpolation=cv2.INTER_AREA)
        d, S = t.shape[0], 4                                 # 4× büyük çiz, küçült: kenarlar gerçek pikselleme gibi
        x0, y0 = np.floor(np.clip(px.min(0) - 2, 0, [W, H])).astype(int)
        x1, y1 = np.ceil(np.clip(px.max(0) + 2, 0, [W, H])).astype(int)
        if x1 - x0 < 3 or y1 - y0 < 3:
            continue
        M = cv2.getPerspectiveTransform(np.array([[0, 0], [d, 0], [d, d], [0, d]], np.float32) - 0.5, ((px - [x0, y0] + 0.5) * S - 0.5).astype(np.float32))
        b = ((x1 - x0) * S, (y1 - y0) * S)
        g = cv2.resize(cv2.warpPerspective(t, M, b, flags=cv2.INTER_LINEAR).astype(np.float32), (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
        m = cv2.resize(cv2.warpPerspective(np.ones_like(t, np.float32), M, b), (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
        im[y0:y1, x0:x1] = im[y0:y1, x0:x1] * (1 - m) + (g * 0.82 + 18 * m) * 1.0
    for x0, y0, x1, y1 in kapali:
        im[int(max(0, y0)):int(max(0, y1)), int(max(0, x0)):int(max(0, x1))] = 60
    L = math.hypot(*hareket)
    if L >= 1:
        n = int(L) + 1
        K = np.zeros((2 * n + 1, 2 * n + 1), np.float32)
        for t in np.linspace(-0.5, 0.5, 4 * n + 1):
            K[int(round(n + hareket[1] * t)), int(round(n + hareket[0] * t))] += 1
        im = cv2.filter2D(im, -1, K / K.sum())
    if bulanik:
        im = cv2.GaussianBlur(im, (0, 0), bulanik)
    if parlak:                                               # bir köşeden parlama
        yy, xx = np.mgrid[0:H, 0:W]
        im = im + parlak * np.exp(-((xx - W * parlak_yer[0]) ** 2 + (yy - H * parlak_yer[1]) ** 2) / (2 * 90 ** 2))
    im = im * isik
    if gurultu:
        im = im + np.random.default_rng(tohum).normal(0, gurultu, im.shape)
    return np.clip(im, 0, 255).astype(np.uint8)


class Zemin:
    """Yukarıdan görünen zemin resmi (2 mm / piksel); bantlar, gölge, derz. Kamera görüntüsüne perspektifle aktarılır."""
    OLCEK = 500.0

    def __init__(self, x0, y0, x1, y1, ton=165, leke=5, tohum=1):
        self.x0, self.y0 = x0, y0
        h, w = int((y1 - y0) * self.OLCEK), int((x1 - x0) * self.OLCEK)
        r = np.random.default_rng(tohum)
        kaba = cv2.resize(r.normal(0, leke, (h // 25 + 2, w // 25 + 2)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
        self.im = np.clip(ton + kaba, 0, 255).astype(np.uint8)

    def _p(self, noktalar):
        return np.round((np.array(noktalar, float) - [self.x0, self.y0]) * self.OLCEK * 16).astype(np.int32)

    def bant(self, noktalar, en=0.025, ton=35):
        cv2.polylines(self.im, [self._p(noktalar)], False, int(ton), max(1, int(round(en * self.OLCEK))), cv2.LINE_AA, 4)

    def golge(self, kose, oran=0.45):
        m = np.zeros_like(self.im)
        cv2.fillPoly(m, [self._p(kose)], 255, cv2.LINE_AA, 4)
        m = cv2.GaussianBlur(m, (0, 0), 3).astype(np.float32) / 255
        self.im = (self.im * (1 - m * (1 - oran))).astype(np.uint8)

    def ciz(self, im, k, burun, X, Y, yon):
        a, H, W, S = math.radians(k["egim_deg"]), im.shape[0], im.shape[1], 2
        ust = int(H / 2 - k["fy"] * math.tan(a)) + 3
        # Resim pikseli → kamera ışını → zemin (araç) → dünya → doku; hepsi doğrusal, tek homografi
        K = np.array([[1 / k["fx"], 0, -(W - 1) / 2 / k["fx"]], [0, 1 / k["fy"], (ust - (H - 1) / 2) / k["fy"]], [0, 0, 1]])
        c, s, h, kx = math.cos(a), math.sin(a), k["yukseklik_m"], k["ileri_m"]
        A = np.array([[0, -s * h, c * h], [h, 0, 0], [0, c, s]])            # (ileri, sağ, w) = A · ışın
        D = np.array([[math.cos(yon), -math.sin(yon), X + kx * math.cos(yon)], [math.sin(yon), math.cos(yon), Y + kx * math.sin(yon)], [0, 0, 1]])
        T = np.array([[self.OLCEK, 0, -self.x0 * self.OLCEK], [0, self.OLCEK, -self.y0 * self.OLCEK], [0, 0, 1]])
        Q = np.array([[1 / S, 0, (0.5 / S - 0.5)], [0, 1 / S, (0.5 / S - 0.5)], [0, 0, 1]])
        g = cv2.warpPerspective(self.im, T @ D @ A @ K @ Q, (W * S, (H - ust) * S), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                                borderMode=cv2.BORDER_CONSTANT, borderValue=150)
        im[ust:] = cv2.resize(g, (W, H - ust), interpolation=cv2.INTER_AREA)


def jpeg(im, q=75):
    return cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, q])[1].tobytes()


def goreli(px, py, yon, burun, X, Y):
    """Dünyadaki (X, Y) noktası, arka aksı (px, py)'de ve yönü yon (rad, + sağa) olan araçta: (burundan ileri, sağ)."""
    dx, dy = X - px, Y - py
    return dx * math.cos(yon) + dy * math.sin(yon) - burun, -dx * math.sin(yon) + dy * math.cos(yon)


class SahneKamera:
    """--sim için kamera: Pilot'un benzetilen hızı ve direksiyonuyla ilerleyen aracın önünü çizer. UsbCamera ile aynı arayüz."""

    def __init__(self, tur, ayar, geo, hz=20):
        self.tur, self.ayar, self.geo, self.hz = tur, ayar, geo, hz
        self.x = self.y = self.yon = 0.0
        self.t0 = time.monotonic()
        self.kisi = 1.75 + geo["front_m"]                    # kişinin dünyadaki yeri (m)
        self.kisi_v, self.gizle, self.sure = 0.0, False, 0.0
        self.frame, self.kare_t, self.cond, self.bitti = None, 0.0, threading.Condition(), False
        self.pilot = None
        self.zemin = None
        if tur == "cizgi":                                   # kısa kopması ve kesişmesi olan, sonunda biten pist
            self.zemin = Zemin(-1.5, -1.5, 9.0, 3.0)
            x = np.linspace(-1.2, 2.2, 40)
            p = [(q, 0.0) for q in x] + [(2.2 + 1.5 * math.sin(t), 1.5 - 1.5 * math.cos(t)) for t in np.linspace(0, 0.7, 40)]
            ux, uy = p[-1]
            p += [(ux + q * math.cos(0.7), uy + q * math.sin(0.7)) for q in np.linspace(0.05, 0.9, 20)]
            self.zemin.bant(p[:25])
            self.zemin.bant([(p[25][0], 0.0)] + p[26:])
            self.zemin.bant([(1.9, -1.2), (1.9, 1.2)])
        # Dünyada duran levhalar: (no, x, y, yüzün açısı, boy, ortasının yüksekliği). park: 1,3 m ilerideki duvar; levha: pist; oda: 4 × 3 m
        self.duvar, self.durgun = 1.3 + geo["front_m"], 0.0
        self.sabit = {"park": [(2, self.duvar, 0.05, 180, 0.10, 0.10)],
                      "levha": [(51, 5.0, 0.5, 180, 0.16, 0.14), (53, 10.0, 0.5, 180, 0.16, 0.14), (50, 15.0, 0.5, 180, 0.16, 0.14)],
                      "pit": [(80, 6.0, 0.5, 180, 0.16, 0.14)],
                      "kapi": [(81 + i, 3.0 + 4.0 * i, 0.6, 180, 0.16, 0.14) for i in range(4)],
                      "oda": [(60, 3.0, 0.3, 180, 0.16, 0.2), (61, 1.8, 1.5, -90, 0.16, 0.2), (62, -1.0, 0.4, 0, 0.16, 0.2), (63, 0.8, -1.5, 90, 0.16, 0.2)]}.get(tur)
        threading.Thread(target=self._dongu, daemon=True).start()

    def bagla(self, pilot):
        self.pilot = pilot
        pilot.sonar.sim_step = self.sonar

    def sonar(self, v, dt):
        """Park sensörlerinin göreceği (kişinin bacakları) ve aracın yeri; sürüş döngüsünden, 50 Hz."""
        p, g = self.pilot, self.geo
        kappa = math.tan(p.out_s * math.radians(g["max_steer_deg"])) / g["wheelbase_m"]
        if self.zemin:
            self.x += math.cos(self.yon) * v * dt
            self.y += math.sin(self.yon) * v * dt
            self.yon += v * kappa * dt
            if p.isaret and p.isaret.cizgi.acik:
                self.sure = 1.0
            elif self.sure and v < 0.01:                     # kip kapanıp araç durunca başa dön
                self.sure -= dt
                if self.sure <= 0:
                    self.x = self.y = self.yon = self.sure = 0.0
            uz = None
        elif self.tur in ("tur", "slalom"):                  # 14 m'lik turu kendiliğinden dönen araç: yalnız ileri uzaklık
            self.x = (self.x + v * dt) % 14.0
            uz = None
        elif self.tur == "bahce":
            self.x = (self.x + v * dt) % 9.0
            uz = None
        elif self.sabit:
            self.x += math.cos(self.yon) * v * dt
            self.y += math.sin(self.yon) * v * dt
            self.yon += v * kappa * dt
            uz = None
            if self.x > {"levha": 18, "pit": 9, "kapi": 17}.get(self.tur, 1e9):          # pistin sonu: başa dön
                self.x = self.y = self.yon = 0.0
            if self.tur == "park":
                uz = (self.duvar - self.x) / max(0.5, math.cos(self.yon)) - g["front_m"]
                self.durgun = self.durgun + dt if uz < 0.6 and abs(v) < 0.01 else 0.0
                if self.durgun > 12:                         # park ettikten 12 sn sonra yeniden denenebilsin
                    self.x, self.y, self.yon, self.durgun = 0.0, 0.0, 0.0, 0.0
        elif self.tur == "av":                               # 21–30 arası işaretler 2 m arayla dizili; sonuna gelince başa döner
            self.x = (self.x + v * dt) % 20.0
            uz = None
        else:
            self.x += math.cos(self.yon) * v * dt
            self.y += math.sin(self.yon) * v * dt
            self.yon += v * kappa * dt
            tak = p.isaret and p.isaret.takip.acik
            self.sure = self.sure + dt if tak else 0.0       # kip açıldıktan 20 sn sonra işaret kaybolur: yumuşak duruş görülsün
            self.gizle = self.sure > 20 or (self.gizle and v > 0.01)
            self.kisi_v += max(-1.0 * dt, min(0.8 * dt, (0.9 if tak else 0.0) - self.kisi_v))
            self.kisi += self.kisi_v * dt
            uz = self.kisi - self.x - g["front_m"]
        p.sonar.set({u["id"]: (uz + g["front_m"] - u["f"] if uz is not None and (u["id"] in ("F2", "F3") or self.tur == "park" and u["g"] == "front") else None) for u in p.sonar.units.values()})

    def _dongu(self):
        i = 0
        while not self.bitti:
            time.sleep(1 / self.hz)
            i += 1
            L, b = [], self.geo["front_m"]
            if self.tur == "tur":
                L.append(levha(10, 6.0 - self.x - b, 0.55, 0.14))
            elif self.tur == "slalom":                       # koni parkuru: başlangıç işareti 4 m'de, bitiş işareti 11 m'de
                L += [levha(n, d, 0.55, 0.14) for n, yer in ((10, 4.0), (13, 11.0)) if (d := yer - self.x - b) > 0.1]
            elif self.tur == "av":
                L += [levha(21 + i, d, 0.35, 0.14) for i in range(10) if 0.1 < (d := (2.0 * i + 1.5 - self.x) % 20.0 - b) < 5]
            elif self.tur == "bahce":                        # üç saksı, 1,5 m arayla, yolun biraz sağında
                L += [levha(31 + i, d, 0.12, 0.08, olcu=0.08) for i in range(3) if 0.1 < (d := (1.5 * i + 1.2 - self.x) % 9.0 - b + 0.4) < 3]
            elif self.sabit:
                for no, X, Y, a, boy, z in self.sabit:
                    x, y = goreli(self.x, self.y, self.yon, b, X, Y)
                    if 0.05 < x < 5:
                        L.append(levha(no, x, y, z, a - math.degrees(self.yon), boy))
            elif not self.gizle and not self.zemin:
                x, y = goreli(self.x, self.y, self.yon, b, self.kisi, 0.12)
                L.append(levha(1, x, y, 0.35))
            f = jpeg(ciz(L, self.ayar, gurultu=3, tohum=i, zemin=(self.zemin, self.x, self.y, self.yon) if self.zemin else None))
            with self.cond:
                self.frame, self.kare_t = f, time.monotonic()
                self.cond.notify_all()

    def wait(self, timeout=1.0):
        with self.cond:
            self.cond.wait(timeout)
            return self.frame

    def close(self):
        self.bitti = True
