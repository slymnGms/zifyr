"""Zifyr tur sayacı: başlangıç işaretinden geçiş anı, tur süreleri, oturum kaydı. Kamera ve sunucu bilmez; zamanı dışarıdan alır.

Geçiş nasıl bulunur: işaret, çizgiye gelmeden önce kameranın görüşünden çıkar (levha 60 cm yandaysa ≈ 90 cm kala). Bu yüzden
"işareti gördüm" anı değil, burnun çizgiyi kestiği an kestirilir: görülen karelerdeki uzaklıklar aracın kat ettiği yola
(tekerlek hızı) oturtulur, uzaklığın sıfırlandığı yol bulunur, o yolun alındığı an karelerin arasından okunur."""
import collections
import json
import logging
import math
import queue
import re
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger("zifyr")

VARSAYILAN = {"en_az_tur_s": 2.0, "en_az_tur_m": 3.0,       # bundan kısa "tur" aynı geçişin tekrarıdır
              "kapi_m": 2.0,                                 # levha bundan uzaktaysa (yanda) başka şeridin levhasıdır
              "en_az_kare": 3, "klasor": "~/.config/zifyr/turlar", "arac": ""}
YON = {1: "dogru", -1: "ters"}
UST = (0.052, 0.40)                                             # kameranın yerden yüksekliği (m), görüşün üst kenarının eğimi (yükseklik / uzaklık)
LEVHA_YARI = 0.10                                               # işaretin ortasından beyaz çerçevenin üstüne (m)


def gorus_ust(k):
    """Kamera ayarından UST: aşağı eğik kameranın görüntüsünün üst kenarı ileriye doğru ne kadar yükseliyor."""
    return k["yukseklik_m"], max(0.05, math.tan(math.atan(k["boy"] / 2 / k["fy"]) - math.radians(k["egim_deg"])))


def simdi_utc(t=None):
    return datetime.fromtimestamp(time.time() if t is None else t, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Gecis:
    """Başlangıç çizgisinden geçişler. yol(): sürüş döngüsünden hız; kare(): tanıma iş parçacığından işaretler."""

    def __init__(self, c, gorevler, gorus_tan=0.68, ust=UST):
        self.c, self.gorev, self.tan = c, gorevler, gorus_tan      # gorus_tan: kameranın yatay yarı açısının tanjantı
        self.ust = ust
        self.kilit = threading.Lock()
        self.D, self.gecmis = 0.0, collections.deque(maxlen=400)   # (t, kat edilen işaretli yol): 50 Hz'de 8 sn
        self.iz = None                                             # yaklaşılan çizgi: {"yon", "no", "o": [(t, s, y, px, D, z)]}
        self.son = None                                            # son geçiş: (t, D, yon)
        self.k = 1.0                                               # gerçek yol / tekerleğin ölçtüğü yol

    def yol(self, t, v):
        with self.kilit:
            if self.gecmis:
                self.D += v * max(0.0, min(0.2, t - self.gecmis[-1][0]))
            self.gecmis.append((t, self.D))

    def _D(self, t):
        g = self.gecmis
        if not g:
            return 0.0
        if t >= g[-1][0]:
            return g[-1][1]
        for i in range(len(g) - 1, 0, -1):
            (a, x), (b, y) = g[i - 1], g[i]
            if a <= t:
                return x + (y - x) * (t - a) / max(1e-9, b - a)
        return g[0][1]

    def _an(self, D):
        """Kat edilen yolun D olduğu en son an (yalnız ileri giderken)."""
        g = self.gecmis
        for i in range(len(g) - 1, 0, -1):
            (a, x), (b, y) = g[i - 1], g[i]
            if x <= D <= y and y > x:
                return a + (b - a) * (D - x) / (y - x)
        return None

    def _cizgi(self, q):
        """İşaretten çizgiye uzaklık (burundan, aracın yaklaştığı yönde), yandaki uzaklık, yön ve işaretin yüksekliği."""
        gorev = self.gorev.get(q["no"])
        if gorev not in ("baslangic", "ters", "zemin"):
            return None
        a = q["u"] if gorev == "zemin" else [-z for z in q["n"]]    # doğru sürüş yönü: yerde ok, levhada yüzün tersi
        L = math.hypot(a[0], a[1])
        if L < 0.5:
            return None
        f, r = a[0] / L, a[1] / L
        yon = 1 if f > 0 else -1
        if abs(f) < 0.35:                                          # ≈ 70°'den yatık: araç çizgiye paralel gidiyor
            return None
        s, y = (q["x"] * f + q["y"] * r) * yon, -q["x"] * r + q["y"] * f
        return s, abs(y), yon if gorev != "ters" else -1, q.get("z", 0.0)

    def kare(self, t, bul, simdi):
        """t: karenin çekildiği an, simdi: işlendiği an. Dönüş: [geçiş] ({"t", "yon", "no", "belirsizlik_s", "geri"})."""
        with self.kilit:
            out = []
            Dt = self._D(t)
            aday = [(q["px"], q, z) for q in bul or [] if (z := self._cizgi(q)) and z[1] <= self.c["kapi_m"] and z[0] > 0.0 and not q.get("kenarda")]
            if aday:
                _, q, (s, y, yon, z) = max(aday, key=lambda a: a[0])
                if self.son and self.iz is None and s > 0.1 and yon == self.son[2]:
                    net = Dt - self.son[1]
                    if -(s + 1.0) < net < -0.5 * s:                # çizgiyi geçtikten sonra geri vitesle geri döndü
                        out.append({"t": t, "yon": -yon, "no": q["no"], "belirsizlik_s": 0.2, "geri": True})
                        self.son = None
                if self.iz is None or self.iz["yon"] != yon:
                    self.iz = {"yon": yon, "no": q["no"], "o": collections.deque(maxlen=40)}
                self.iz["o"].append((t, s, y, q["px"], Dt, z))
                self.iz["no"] = q["no"]
            if self.iz and (g := self._kestir(simdi)):
                out.append(g)
                self.iz = None
            return out

    def _kestir(self, simdi):
        o = self.iz["o"]
        tson, sson, yson, _, Dson, zson = o[-1]
        if self._D(simdi) < Dson - sson - 0.5 or simdi - tson > 120:
            self.iz = None                                         # geri çekildi ya da çok beklendi
            return None
        if self._D(simdi) > Dson + 1.5 * sson + 0.5:
            self.iz = None                                         # yeterince görülmeden geçilip gidildi: sonraki tura taşınmasın
            return None
        ornek = [q for q in o if q[1] <= sson + 1.5]                    # uzaktaki ölçüm sistemli olarak birkaç cm uzun çıkıyor
        if len(ornek) < self.c["en_az_kare"]:
            return None
        zamanla = max(q[4] for q in ornek) - min(q[4] for q in ornek) < 0.05 and ornek[0][1] - sson > 0.15
        X = [q[0] if zamanla else q[4] for q in ornek]             # yol ölçülmüyorsa (araç itiliyor) sabit hız varsay
        W = [q[3] ** 4 for q in ornek]                              # uzaklık hatası uzaklığın karesiyle büyür
        top = sum(W)
        mx, ms = sum(w * x for w, x in zip(W, X)) / top, sum(w * q[1] for w, q in zip(W, ornek)) / top
        vx = sum(w * (x - mx) ** 2 for w, x in zip(W, X)) / top
        if zamanla or math.sqrt(vx) > 0.04:
            egim = -sum(w * (x - mx) * (q[1] - ms) for w, x, q in zip(W, X, ornek)) / top
            if zamanla:
                k = egim / max(vx, 1e-12)
            else:                                                  # tekerlek ölçeği turdan tura değişmez: önceki turların değerine yaslan
                on = 0.25 / len(ornek)
                k = max(0.7, min(1.4, (egim + on * self.k) / (vx + on)))
        else:
            k = self.k
        if k <= 0:
            return None
        X0 = mx + ms / k                                           # uzaklığın sıfırlandığı yol (ya da an)
        t = X0 if zamanla else (self._an(X0) if self._D(simdi) >= X0 else None)
        if t is None or t > simdi:
            return None
        # Son görüldüğü yer, levhanın görüşten çıkması beklenen yere yakın olmalı: 2 m uzakta kaybolan işaret geçiş sayılmaz.
        # Yandaki levha görüntünün yanından, kapının üstüne asılan levha üstünden çıkar (≈ 1 m kala)
        v = abs(self._D(simdi) - self._D(simdi - 0.2)) / 0.2 if not zamanla else k
        cikis = max(yson / self.tan, (zson + LEVHA_YARI - self.ust[0]) / self.ust[1])
        if sson > 1.35 * cikis + 0.35 + 0.15 * v:
            self.iz = None
            return None
        artik = math.sqrt(sum(w * (q[1] - ms + k * (x - mx)) ** 2 for w, x, q in zip(W, X, ornek)) / top)
        D = self._D(t)
        g = {"t": t, "yon": self.iz["yon"], "no": self.iz["no"], "geri": False,
             "belirsizlik_s": round(min(1.0, (artik + 0.05 * sson) / max(v, 0.1)), 4)}
        if self.son and self.son[2] == g["yon"] and (D - self.son[1] < self.c["en_az_tur_m"] or t - self.son[0] < self.c["en_az_tur_s"]):
            log.info("tur: aynı geçişin tekrarı yok sayıldı (%.2f m)", D - self.son[1])
            self.iz = None
            return None
        self.son = (t, D, g["yon"])
        if not zamanla:
            self.k += 0.5 * (k - self.k)
        return g


class TurSayaci:
    """Oturum: ilk doğru geçiş saati başlatır, sonraki her doğru geçiş bir turu bitirir. Ters geçiş tur saymaz ve
    bir sonraki doğru geçişi "çizgiye dönüş" yapar; tur saati ilk doğru geçişten işlemeye devam eder."""

    def __init__(self, c, gorevler, gorus_tan=0.68, saat=time.time, ust=UST):
        self.c = {**VARSAYILAN, **c}
        self.gorev, self.tan, self.saat, self.ust = gorevler, gorus_tan, saat, ust
        self.klasor = Path(self.c["klasor"]).expanduser()
        self.arac = self._kimlik()
        self.gecmis = self._gecmis_oku()                           # sunucu açılırken bir kez; sonra bellekte tutulur
        self.kilit = threading.RLock()
        self.acik, self.olay = False, None
        self.kuyruk = queue.Queue()
        threading.Thread(target=self._yazici, name="tur-kayit", daemon=True).start()
        self._sifirla()

    def _sifirla(self):
        self.turlar, self.bas, self.borc, self.sira, self.dosya = [], None, False, 0, None
        self.fark = None
        self.gecis = Gecis(self.c, self.gorev, self.tan, self.ust)

    # Kayıt
    def _kimlik(self):
        """Araç kimliği: config'te yoksa bir kez rastgele üretilir ve saklanır (seri no ya da MAC adresi kullanılmaz)."""
        if self.c["arac"]:
            return re.sub(r"[^A-Za-z0-9_-]", "-", self.c["arac"])[:40]
        yol = self.klasor / "arac.json"
        try:
            return json.loads(yol.read_text(encoding="utf-8"))["arac"]
        except (OSError, ValueError, KeyError, TypeError):
            kimlik = "zifyr-" + uuid.uuid4().hex[:8]
            try:
                self.klasor.mkdir(parents=True, exist_ok=True)
                yol.write_text(json.dumps({"arac": kimlik}), encoding="utf-8")
            except OSError as exc:
                log.warning("Tur klasörü yazılamıyor (%s): geçmiş saklanmayacak", exc)
            return kimlik

    def _yaz(self, d):
        """Dosyaya yazmayı kuyruğa bırakır: SD kart takılırsa sürüş döngüsü beklemez."""
        if self.dosya is None:
            self.dosya = self.klasor / f"{self.basladi[:19].replace(':', '')}-{self.oturum[:8]}.jsonl"
            self._yaz({"v": 1, "olay": "oturum", "oturum": self.oturum, "arac": self.arac, "zaman": self.basladi})
        self.kuyruk.put((self.dosya, json.dumps(d, ensure_ascii=False) + "\n"))

    def _yazici(self):
        while True:
            yol, satir = self.kuyruk.get()
            try:
                yol.parent.mkdir(parents=True, exist_ok=True)
                with open(yol, "a", encoding="utf-8") as f:
                    f.write(satir)
            except OSError as exc:
                log.warning("Tur kaydı yazılamadı: %s", exc)
            finally:
                self.kuyruk.task_done()

    def _gecmis_oku(self, n=20):
        out = []
        for yol in sorted(self.klasor.glob("*.jsonl"), reverse=True)[:n * 2]:
            try:
                tur, bas = [], None
                for satir in yol.read_text(encoding="utf-8").splitlines():
                    try:
                        d = json.loads(satir)
                    except ValueError:
                        continue                                    # güç kesilince yarım kalan son satır
                    if d.get("olay") == "oturum":
                        bas = d["zaman"]
                    elif d.get("olay") == "tur":
                        tur.append(d["sure_ms"])
                if bas and tur:
                    out.append({"zaman": bas, "tur": len(tur), "en_iyi": min(tur), "toplam": sum(tur)})
            except (OSError, KeyError, TypeError):
                continue
        return out[:n]

    # Oturum
    def ac(self):
        with self.kilit:
            self._sifirla()
            self.oturum, self.basladi = uuid.uuid4().hex, simdi_utc(self.saat())
            self.acik, self.olay = True, None

    def kapat(self):
        with self.kilit:
            if not self.acik:
                return
            self.acik = False
            if self.turlar:
                self._yaz({"v": 1, "olay": "kapanis", "oturum": self.oturum, "arac": self.arac, "zaman": simdi_utc(self.saat())})
                self.gecmis = [{"zaman": self.basladi, "tur": len(self.turlar), "en_iyi": min(self.turlar),
                                "toplam": sum(self.turlar)}] + self.gecmis[:19]

    def tur_no(self):
        """İçinde bulunulan turun numarası; çizgiden ilk geçişe kadar ve oturum kapalıyken None (ölçüm kaydındaki "tur" sütunu)."""
        return len(self.turlar) + 1 if self.acik and self.bas is not None else None

    def yol(self, t, v):
        if self.acik:
            self.gecis.yol(t, v)

    def kare(self, t, bul, simdi):
        if not self.acik:
            return
        with self.kilit:
            for g in self.gecis.kare(t, bul, simdi) if self.acik else ():
                self._isle(g, simdi)

    def _isle(self, g, simdi):
        self.sira += 1
        utc = simdi_utc(self.saat() - (simdi - g["t"]))
        # Ham geçiş: ortak merkez yalnız bunları toplayıp kendi sıralamasını çıkarabilir (id tekrar gönderimi ayıklar)
        self._yaz({"v": 1, "olay": "gecis", "id": uuid.uuid4().hex, "arac": self.arac, "oturum": self.oturum, "sira": self.sira,
                   "isaret": g["no"], "yon": YON[g["yon"]], "geri_vites": g["geri"], "zaman": utc, "mono_ms": round(g["t"] * 1000),
                   "belirsizlik_ms": round(g["belirsizlik_s"] * 1000)})
        if g["yon"] < 0:
            self.borc = self.bas is not None
            self._bildir("ters", "Ters yön, tur sayılmadı", simdi)
        elif self.borc:
            self.borc = False
            self._bildir("donus", "Çizgiye dönüldü, tur sürüyor", simdi)
        elif self.bas is None:
            self.bas = g["t"]
            self._bildir("basladi", "Tur 1 başladı", simdi)
        else:
            ms = round((g["t"] - self.bas) * 1000)
            self.fark = ms - min(self.turlar) if self.turlar else None
            self.turlar.append(ms)
            self.bas = g["t"]
            self._yaz({"v": 1, "olay": "tur", "arac": self.arac, "oturum": self.oturum, "tur": len(self.turlar), "sure_ms": ms,
                       "zaman": utc, "gecis": self.sira})
            self._bildir("tur", f"Tur {len(self.turlar)} bitti", simdi)

    def _bildir(self, tur, yazi, simdi):
        self.olay = {"sira": self.sira, "tur": tur, "yazi": yazi}
        log.info("tur: %s", yazi)

    def ozet(self, now):
        with self.kilit:
            T = self.turlar
            return {"acik": self.acik, "sayi": len(T), "sure": None if self.bas is None or not self.acik else round((now - self.bas) * 1000),
                    "son": T[-1] if T else None, "en_iyi": min(T) if T else None, "fark": self.fark,
                    "turlar": T[-30:], "olay": self.olay, "borc": self.borc}
