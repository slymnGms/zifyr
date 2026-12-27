# Üretilmiş dosya: yaris/arac/kestirim.py değişince python3 -B yaris/arac/pi_kopya.py. Elle düzenleme.
"""Aracın pistteki yerini kendi kestirmesi: teker yolu + dönüölçer ile ölü hesap, bilinen piste eşleme, varsa kesin düzeltme.

İşaret levhası şart değildir. Eşleme üç şeyi yapar: (1) araç çoğunlukla pistin üstündedir, kestirim pist dışına taşarsa taşan kısım
geri çekilir; (2) son 10 m'de gidilen izin ortalama yönü pistin aynı kesimdeki yönüne yaklaştırılır, kalan fark dönüölçer kayması
olarak öğrenilir; (3) son 10 m'de ölçülen dönüş izi pistin eğrilik profiliyle karşılaştırılır, en iyi oturan kaydırma kadar pist
boyunca düzeltilir (virajlar yer işareti olur), kalan fark teker ölçeği olarak öğrenilir.
Tam bir Kalman süzgeci değildir; kazançlar sabit ve küçüktür, çünkü aracın şerit içindeki yeri bilinmez: tek bir virajdan çıkan
kaydırma ±0,9 m yanılabilir, ancak ortalaması tutar. `benzet` bu yolun ne kadar tuttuğunu benzetimde ölçer."""
import math
import random
from collections import deque

DILIM_M = 0.2                            # dönüş izinin dilimi
IZ_DILIM = 50                            # saklanan iz: 10 m
ARA_M = 3.0                              # pist boyunca aranan en büyük kaydırma
K_BOY, BOY_ADIM_M = 0.02, 0.1            # bulunan kaydırmanın bir çağrıda uygulanan payı ve üst sınırı
K_YAN, YAN_ADIM_M = 0.3, 0.3             # pist dışına taşan kısmın bir çağrıda geri çekilen payı ve üst sınırı
K_YAN_YON = 0.05                         # taşma başına yön düzeltmesi (rad/m)
K_YON, K_KAYMA, KAYMA_SINIR = 0.02, 0.0005, 0.03   # yön hizalama payı; dönüölçer kaymasını öğrenme payı (1/s) ve sınırı (rad/s)
KENAR_PAY_M = 0.15                       # aracın ortası pist kenarına bundan fazla yaklaşmaz sayılır
K_OLCEK = 0.012                          # pist boyunca düzeltmeden teker ölçeğini öğrenme payı (1/m)
DURUS_S, DURUS_DONUS, K_DURUS = 0.5, 0.05, 0.02   # araç bu kadar süredir duruyorsa ve dönüölçer bunun altındaysa okunan değer kaymadır
VIRAJ_EGRI = 0.12                        # izde en az bu kadar eğrilik değişimi yoksa pist boyunca düzeltme yapılmaz
GPS_PAY = 0.1                            # uydu konumu 3 sigmadan uzaksa aradaki fazlalığın bu payı alınır
BUYUME = 0.03                            # belirsizlik: gidilen metre başına


def _sar(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


class Kestirim:
    def __init__(self, pist, x, y, yon):
        self.p, self.x, self.y, self.yon = pist, x, y, yon
        self.s, self.yan = pist.yer(x, y)
        self.belirsizlik_m = 0.1
        self.kayma, self.olcek = 0.0, 1.0                    # öğrenilen dönüölçer kayması (rad/s) ve teker ölçeği
        self.iz = deque(maxlen=IZ_DILIM)                     # [s, eğrilik, yön]: son 10 m'nin dönüş izi
        self._yol = self._aci = self._dur = 0.0

    def adim(self, dt, v, donus, gaz=False):
        """Ölü hesap. v: teker hızı (m/s), donus: dönüölçer (rad/s, saat yönünün tersi artı). gaz: motora gaz gidiyor mu; teker hızı ilk iki
        darbeye kadar 0 okunur, o sırada görülen yavaş dönüş kayma değil kalkışın kendisidir."""
        self._dur = self._dur + dt if v == 0 and not gaz else 0.0
        if self._dur > DURUS_S and abs(donus - self.kayma) < DURUS_DONUS:   # araç duruyor: dönüölçerin gösterdiği kaymanın kendisidir
            self.kayma += K_DURUS * (donus - self.kayma)
            return
        w, d = donus - self.kayma, v * self.olcek * dt
        a = self.yon + w * dt / 2
        self.x, self.y, self.yon = self.x + d * math.cos(a), self.y + d * math.sin(a), _sar(self.yon + w * dt)
        self.belirsizlik_m = min(50.0, self.belirsizlik_m + BUYUME * abs(d))
        if d < 0:                                            # geri giderken iz tutulmaz
            self.iz.clear()
            self._yol = self._aci = 0.0
            return
        self._yol, self._aci = self._yol + d, self._aci + w * dt
        if self._yol >= DILIM_M:
            self.s, self.yan = self.p.yer(self.x, self.y, self.s)
            self.iz.append([self.s, self._aci / self._yol, self.yon])
            self._yol = self._aci = 0.0

    def _kaydir(self, ds):
        for q in self.iz:
            q[0] += ds

    def _don(self, da):
        self.yon = _sar(self.yon + da)
        for q in self.iz:
            q[2] += da

    def _yerles(self):
        s = self.s
        self.s, self.yan = self.p.yer(self.x, self.y, self.s)
        return self.p.fark(s, self.s)

    def duzelt_isaret(self, x, y, yon=None, sigma=0.15):
        """Kesin düzeltme: yeri bilinen bir işaret (başlangıç kapısındaki levha) görüldü."""
        k = self.belirsizlik_m ** 2 / (self.belirsizlik_m ** 2 + sigma ** 2)
        self.x, self.y = self.x + k * (x - self.x), self.y + k * (y - self.y)
        if yon is not None:
            self._don(k * _sar(yon - self.yon))
        self.belirsizlik_m *= math.sqrt(1 - k)
        self._kaydir(self._yerles())

    def duzelt_gps(self, x, y, sigma=2.0):
        """Zayıf düzeltme: uydu konumu pistteki ayrıntıdan kaba olduğu için yalnız büyük sapmayı toplar (3 sigmadan ötesinin onda biri)."""
        e = math.hypot(x - self.x, y - self.y)
        if e > 3 * sigma:
            k = GPS_PAY * (e - 3 * sigma) / e
            self.x, self.y = self.x + k * (x - self.x), self.y + k * (y - self.y)
            self.belirsizlik_m = min(self.belirsizlik_m, e)
            self._kaydir(self._yerles())

    def _boy_farki(self):
        """Dönüş izini pistin eğriliğine oturtan kaydırma (m) ve güvenilir mi; viraj yoksa ya da iz kısaysa (0, False)."""
        p, iz = self.p, self.iz
        if len(iz) < IZ_DILIM * 0.6:
            return 0.0, False
        h = [q[1] for q in iz]
        if max(h) - min(h) < VIRAJ_EGRI:
            return 0.0, False
        yer = [q[0] / p.adim for q in iz]
        m = int(ARA_M / p.adim)
        bedel = [sum((e - p.egri[int(i + k) % p.n]) ** 2 for i, e in zip(yer, h)) / len(h) + 2e-4 * (k * p.adim) ** 2 for k in range(-m, m + 1)]
        k = min(range(len(bedel)), key=bedel.__getitem__)
        if k in (0, len(bedel) - 1):                         # en iyisi aramanın kenarında: gerçek yer daha uzakta olabilir, güvenme
            return 0.0, False
        a, b, c = bedel[k - 1], bedel[k], bedel[k + 1]
        return (k - m + (0.5 * (a - c) / (a - 2 * b + c) if a - 2 * b + c > 1e-12 else 0.0)) * p.adim, True

    def esle(self):
        """Piste eşleme; saniyede ~5 kez çağrılır. Konumu bir çağrıda en çok YAN_ADIM_M + BOY_ADIM_M (0,4 m) oynatır."""
        p = self.p
        self._yerles()
        i = int(self.s / p.adim) % p.n
        c, s = math.cos(p.yon[i]), math.sin(p.yon[i])
        sinir = p.en / 2 - KENAR_PAY_M
        tasma = self.yan - max(-sinir, min(sinir, self.yan))
        if tasma:                                            # pist dışına taşan kısım geri çekilir; taşma yön hatasının da izidir
            g = max(-YAN_ADIM_M, min(YAN_ADIM_M, K_YAN * tasma))
            self.x, self.y = self.x + g * s, self.y - g * c
            self._don(-K_YAN_YON * max(-1.0, min(1.0, tasma)))
        d, tamam = self._boy_farki()
        if len(self.iz) >= IZ_DILIM * 0.6:                   # izin ortalama yönü pistin aynı kesimdeki yönüne yaklaştırılır
            h = sum(_sar(p.yon[int((q[0] + d) / p.adim) % p.n] - q[2]) for q in self.iz) / len(self.iz)
            self._don(K_YON * h)
            self.kayma = max(-KAYMA_SINIR, min(KAYMA_SINIR, self.kayma - K_KAYMA * h))
        if tamam:
            g = max(-BOY_ADIM_M, min(BOY_ADIM_M, K_BOY * d))
            self.x, self.y = self.x + g * c, self.y + g * s
            self.olcek = max(0.9, min(1.1, self.olcek + K_OLCEK * g))
            self.belirsizlik_m = max(0.3, self.belirsizlik_m * 0.9)
        self._kaydir(self._yerles())


def _ozet(v):
    v = sorted(abs(x) for x in v)
    return {"ort": round(sum(v) / len(v), 3), "y95": round(v[min(len(v) - 1, int(0.95 * len(v)))], 3), "en_cok": round(v[-1], 3)} if v else {"ort": None, "y95": None, "en_cok": None}


def benzet(pist, tur=5, hiz=3.0, olcek_hata=0.02, gyro_kayma=math.radians(0.3), gurultu=math.radians(0.5), patinaj=0.0, isaret=False, gps=False,
           esleme=True, isaret_once_m=1.5, bekleme_s=2.0, tohum=1):
    """Kusursuz bir aracı pistte dolaştırır, Kestirim'e hatalı ölçüm verir, kestirimin ne kadar tuttuğunu ölçer.

    Araç: bisiklet modeli (dingil 0,329 m, direksiyon ±24°), orta çizginin sağına soluna salınan bir çizgiyi izler, virajda yavaşlar.
    Ölçümler 50 Hz: teker yolu (ölçek hatası, 4,7 cm'lik darbeler, `patinaj` > 0 ise saniyede o olasılıkla 0,3 s teker boşa döner),
    dönüölçer (sabit kayma + gürültü). isaret: gerçek araç başlangıç çizgisine `isaret_once_m` kala levhayı görür (0,1 m hata).
    gps: 5 Hz, yavaş değişen ~1,5 m kayma + 1,3 m gürültü. esleme=False: `esle` hiç çağrılmaz (yalnız ölü hesap)."""
    from .pist import Izleyici
    r, dt, p = random.Random(tohum), 0.02, pist
    DINGIL, DIREK, DARBE = 0.329, math.radians(24), 0.047
    x, y, th = p.nokta(-1.0, 0.0)                                # çizginin 1 m gerisinden kalkar
    v, s, yol, t = min(hiz, 1.5), p.boy - 1.0, -1.0, 0.0
    k = Kestirim(p, x, y, th)
    gi, ki = Izleyici(p), Izleyici(p)
    gercek, kestirilen, kapi_m, kacti = [], [], [], 0
    sayac = darbe = 0
    bos_t, gk, sapma, sicrama = 0.0, [r.gauss(0, 1.5), r.gauss(0, 1.5)], 0.0, 0.0
    faz, dalga = r.uniform(0, 6.28), 17.0
    for _ in range(round(bekleme_s / dt)):                       # kalkıştan önce ızgarada bekleme: dönüölçer kayması burada öğrenilir
        k.adim(dt, 0.0, gyro_kayma + r.gauss(0, gurultu))
    son_t = None
    while (son_t is None or t < son_t + 1.0) and t < 900:        # son çizgiden sonra 1 s daha: geriden gelen kestirim de çizgiyi geçsin
        on = 0.5 + 0.35 * v                                       # saf takip: ilerideki hedef noktaya dön
        hx, hy, _ = p.nokta(s + on, 0.35 * math.sin(2 * math.pi * (yol + on) / dalga + faz))
        alfa = _sar(math.atan2(hy - y, hx - x) - th)
        dire = max(-DIREK, min(DIREK, math.atan(2 * DINGIL * math.sin(alfa) / math.hypot(hx - x, hy - y))))
        i = int(s / p.adim)
        hedef = min(hiz, math.sqrt(4.0 / max(1e-3, max(abs(p.egri[(i + j) % p.n]) for j in range(0, 15)))))
        v += max(-4 * dt, min(3 * dt, hedef - v))
        w = v / DINGIL * math.tan(dire)
        x, y, th = x + v * dt * math.cos(th + w * dt / 2), y + v * dt * math.sin(th + w * dt / 2), _sar(th + w * dt)
        t += dt
        s0 = s
        s, _ = p.yer(x, y, s)
        yol += p.fark(s0, s)
        if patinaj and bos_t <= 0 and r.random() < patinaj * dt:
            bos_t = 0.3
        bos_t -= dt
        sayac += v * dt * (1 + olcek_hata) * (1.3 if bos_t > 0 else 1.0)
        n = int(sayac / DARBE) - darbe
        darbe += n
        k.adim(dt, n * DARBE / dt, w + gyro_kayma + r.gauss(0, gurultu))
        adim = round(t / dt)
        if isaret and p.fark(p.boy - isaret_once_m, s0) < 0 <= p.fark(p.boy - isaret_once_m, s):
            k.duzelt_isaret(x + r.gauss(0, 0.1), y + r.gauss(0, 0.1), th + r.gauss(0, math.radians(2)))
        if gps and adim % 10 == 5:
            gk = [g + (-g / 60 + r.gauss(0, 1.5 * math.sqrt(2 / 60 / 0.2))) * 0.2 for g in gk]
            k.duzelt_gps(x + gk[0] + r.gauss(0, 1.3), y + gk[1] + r.gauss(0, 1.3))
        if esleme and adim % 10 == 0:
            ox, oy = k.x, k.y
            k.esle()
            sicrama = max(sicrama, math.hypot(k.x - ox, k.y - oy))
        for o in gi.besle(t, x, y) if son_t is None else ():
            if o["ad"] == "gecis":
                son_t = t if o["cizgi"] == 0 and sum(1 for c, _ in gercek if c == 0) == tur else None
                gercek.append((o["cizgi"], o["t"]))
                kapi_m.append(p.fark(s, p.yer(k.x, k.y, k.s)[0]))
        for o in ki.besle(t, k.x, k.y) if len(kestirilen) < len(gercek) or son_t is None else ():
            if o["ad"] == "gecis":
                kestirilen.append((o["cizgi"], o["t"]))
            kacti += o["ad"] == "kacti"
        if son_t is None:
            sapma = max(sapma, math.hypot(k.x - x, k.y - y))
    say = lambda liste, c: sum(1 for q, _ in liste if q == c)
    kacan = kacti + sum(abs(say(gercek, c) - say(kestirilen, c)) for c in range(len(p.cizgiler)))
    fark = [(b[1] - a[1]) * 1000 for a, b in zip(gercek, kestirilen) if a[0] == b[0]] if not kacan else []
    turlar = lambda liste: [b - a for a, b in zip(*(lambda z: (z, z[1:]))([q for c, q in liste if c == 0]))]
    return {"tur": len(turlar(gercek)), "tur_s": [round(q, 3) for q in turlar(gercek)], "kapi_fark_ms": [round(q, 1) for q in fark],
            "kapi_hata_m": _ozet(kapi_m), "kapi_hata_liste_m": [round(q, 3) for q in kapi_m], "tur_hata_ms": _ozet([(a - b) * 1000 for a, b in zip(turlar(gercek), turlar(kestirilen))]),
            "kacan_kapi": kacan, "en_cok_sapma_m": round(sapma, 3), "en_cok_sicrama_m": round(sicrama, 3),
            "olcek": round(k.olcek, 4), "kayma": round(k.kayma, 5), "belirsizlik_m": round(k.belirsizlik_m, 2)}
