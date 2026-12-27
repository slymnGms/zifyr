# -*- coding: utf-8 -*-
"""Viraj sonrası koç: biten viraj, sürücünün bu oturumdaki kendi en iyi turuyla karşılaştırılır; tek öneri çıkar. Belge: ../saglik-gecmisi.md § 8.

Araca komut vermez. Virajlar önceden tanımlanmaz: en iyi turun yol eğriliğinden bulunur. Cümleyi telefon söyler (static/surus-ses-kural.js);
burası yalnız önerinin adını ve "şu an virajda mı" bilgisini verir. Virajın içinde öneri çıkmaz, sonraki viraj yakınsa hiç çıkmaz.
Turu tur sayacı (tur.py) sayar; o kapalıysa koç da kapalıdır. Uzaklık tekerin ölçtüğü yoldur, her virajın başında yeniden hizalanır."""
import bisect
import logging
import math

from olcumler import tur_no

log = logging.getLogger("zifyr")
# Hepsi TAHMİN (T): gerçek pistte ilk turlardan sonra yeniden bakılacak
ADIM_M, TUR_EN_COK_M = 0.1, 300.0                            # en çok 3000 örnek: tur sonundaki hesap Pi'de sürüş döngüsünü bekletmesin
EGRI_GIR, EGRI_CIK, EGRI_SN = 0.25, 0.12, 0.15               # 1/m: 4 m'den dar dönüş virajdır; eğrilik bu sürede yumuşatılır
VIRAJ_M, VIRAJ_ACI, ARA_M = 0.8, math.radians(30), 0.6       # bundan kısa ya da az dönen viraj değildir; bu kadar yakın iki parça tek virajdır
ONCE_M, SONRA_M, KAYMA_M = 5.0, 1.5, 1.5                     # viraja bakılan yer: 5 m öncesinden 1,5 m sonrasına; iki turun hizası en çok 1,5 m kayar
KAYIP_S, KAYIP_ORAN = 0.15, 0.04                             # bundan az kaybedilen viraj için konuşulmaz
FREN_M, GAZ_M, HIZ_ORAN = 0.4, 0.4, 0.93
GAZ_VAR = 0.10
SOZ_S = 1.4                                                  # sonraki viraja bundan az kaldıysa susulur (söz ≈ 1 sn)
EN_COK_OZET = 3
ONERI = ("fren_erken", "fren_gec", "gaz_gec", "gaz_erken", "hizli_gir")


class Tur:
    """Bir turun örnekleri, yola göre sıralı: s (m), t (sn), v (m/sn), g (gaz −1…1), k (eğrilik 1/m, + sağ/sol işaretli)."""

    def __init__(self):
        self.s, self.t, self.v, self.g, self.k = [], [], [], [], []

    def ekle(self, s, t, v, g, k):
        if self.s and s - self.s[-1] < ADIM_M:
            return
        for l, x in zip((self.s, self.t, self.v, self.g, self.k), (s, t, v, g, k)):
            l.append(x)

    def i(self, s):
        return min(len(self.s) - 1, bisect.bisect_left(self.s, s))

    def kes(self, t0):
        """t0'dan sonrasını yeni tura taşır; yol sıfırdan başlar."""
        i = bisect.bisect_left(self.t, t0)
        yeni, s0 = Tur(), self.s[min(i, len(self.s) - 1)] if self.s else 0.0
        for ad in ("t", "v", "g", "k"):
            l = getattr(self, ad)
            setattr(yeni, ad, l[i:])
            del l[i:]
        yeni.s = [x - s0 for x in self.s[i:]]
        del self.s[i:]
        return yeni, s0


def virajlar(tur):
    """[(baş, son, yön)] metre."""
    out, bas, isaret = [], None, 0
    for s, k in zip([*tur.s, math.inf], [*tur.k, 0.0]):
        if bas is not None and (abs(k) < EGRI_CIK or k * isaret < 0):
            out.append([bas, min(s, tur.s[-1]), isaret])
            bas = None
        if bas is None and abs(k) >= EGRI_GIR:
            bas, isaret = s, 1 if k > 0 else -1
    birlesik = []
    for v in out:
        if birlesik and v[2] == birlesik[-1][2] and v[0] - birlesik[-1][1] < ARA_M:
            birlesik[-1][1] = v[1]
        else:
            birlesik.append(v)

    def aci(b, s):
        a, z = tur.i(b), tur.i(s)
        return abs(sum((tur.s[j + 1] - tur.s[j]) * tur.k[j] for j in range(a, z)))
    return [tuple(v) for v in birlesik if v[1] - v[0] >= VIRAJ_M and aci(v[0], v[1]) >= VIRAJ_ACI]


def oku(tur, bas, son, once):
    """Bir virajın sayıları: once…son + SONRA_M arasında. Yetmiyorsa None."""
    a, b, z = tur.i(once), tur.i(bas), tur.i(son + SONRA_M)
    if z - a < 8 or tur.s[z] < son + 0.5 * SONRA_M:
        return None
    dip = min(range(b, max(b + 1, tur.i(son) + 1)), key=lambda j: tur.v[j])
    fren = next((j for j in range(a + 1, dip + 1) if tur.g[j] < GAZ_VAR <= tur.g[j - 1]), None)       # gazın bırakıldığı yer
    gaz = next((j for j in range(max(dip, fren or 0), z + 1) if tur.g[j] >= GAZ_VAR), None)
    return {"sure": tur.t[z] - tur.t[a], "dip": tur.v[dip], "cikis": tur.v[z],
            "fren": None if fren is None else tur.s[fren] - bas, "gaz": None if gaz is None else tur.s[gaz] - bas}


def oneri(simdi, iyi):
    """Dönüş: (kaybedilen süre, öneri adı ya da None). En çok bir öneri: önce sebep (fren), sonra sonuç (gaz)."""
    kayip = simdi["sure"] - iyi["sure"]
    if kayip < max(KAYIP_S, KAYIP_ORAN * iyi["sure"]):
        return kayip, None
    fark = lambda k: None if simdi[k] is None or iyi[k] is None else simdi[k] - iyi[k]      # noqa: E731  (+: bu turda daha geç)
    fren, gaz = fark("fren"), fark("gaz")
    yavas_cikis = simdi["cikis"] < HIZ_ORAN * iyi["cikis"]
    if fren is not None and fren > FREN_M and (yavas_cikis or simdi["dip"] < HIZ_ORAN * iyi["dip"]):
        return kayip, "fren_erken"
    if gaz is not None and gaz < -GAZ_M and yavas_cikis:
        return kayip, "gaz_gec"
    if fren is not None and fren < -FREN_M:
        return kayip, "fren_gec"
    if gaz is not None and gaz > GAZ_M:
        return kayip, "gaz_erken"
    if simdi["dip"] < HIZ_ORAN * iyi["dip"]:
        return kayip, "hizli_gir"
    return kayip, None


class VirajKoc:
    def __init__(self):
        self.sayi = 0                                        # verilen öneri sayısı: telefon artınca konuşur
        self.kapat()

    def kapat(self):
        self.tur, self.no, self.s, self._t, self._k = Tur(), None, 0.0, None, 0.0
        self.iyi = self.iyi_ms = None                        # en iyi tur ve süresi
        self.viraj, self.deger = [], []                      # en iyi turun virajları ve sayıları
        self.sira = 0                                        # bu turda sıradaki viraj
        self.son, self.virajda = None, False
        self.kayip = {}                                      # viraj no → [(kayıp, öneri)]

    def adim(self, now, p):
        n = tur_no(p)
        if n is None:                                        # oturum kapalı ya da ilk geçiş olmadı
            if self.no is not None or self.sira:
                self.kapat()
            return
        dt, self._t = 0.0 if self._t is None else min(0.1, now - self._t), now
        sayac = p.isaret.tur
        if self.no != n:
            self._tur_degisti(n, sayac)
        h = p.yardim.h if p.yardim and not p.yardim.bozuk else None
        v = max(0.0, p.v)
        self.s += v * dt
        k = h.wz / v if h is not None and v > 0.4 else 0.0
        self._k += (max(-3.0, min(3.0, k)) - self._k) * min(1.0, dt / EGRI_SN)
        esik = EGRI_CIK if self.virajda else EGRI_GIR
        self.virajda = v > 0.4 and (abs(self._k) >= esik or self._girmek_uzere(v))
        if self.s <= TUR_EN_COK_M and p.speed_src != "model":
            self.tur.ekle(self.s, now, v, p.out_t, self._k)
            self._viraj_bitti_mi(v)

    def _girmek_uzere(self, v):
        """En iyi turda viraj buradan başlıyorsa söz virajın kapısında başlamasın."""
        return any(0 <= b - self.s < 0.3 * v for b, _, _ in self.viraj[self.sira:self.sira + 1])

    # ---- tur ----
    def _tur_degisti(self, n, sayac):
        if self.no is None or n != self.no + 1 or sayac.bas is None:
            self.tur, self.s, self.no, self.sira = Tur(), 0.0, n, 0      # ilk tur ya da atlanan sayı: baştan
            return
        self._viraj_bitti_mi(0.0, son=True)                  # çizgiye yakın biten son viraj
        yeni, s0 = self.tur.kes(sayac.bas)                   # geçiş, çizgi geçildikten biraz sonra anlaşılır
        biten, ms = self.tur, sayac.turlar[-1]
        self.tur, self.s, self.no, self.sira = yeni, max(0.0, self.s - s0), n, 0
        if biten.s and biten.s[-1] < TUR_EN_COK_M - 1 and (self.iyi_ms is None or ms < self.iyi_ms):
            v = virajlar(biten)
            deger = [oku(biten, b, s, self._once(v, i)) for i, (b, s, _) in enumerate(v)]
            if len(v) != len(self.viraj):                    # viraj sayısı değiştiyse numaralar da değişti
                self.kayip = {}
            self.iyi, self.iyi_ms, self.viraj, self.deger = biten, ms, v, deger

    @staticmethod
    def _once(v, i):
        """Virajın bakılmaya başlandığı yer: 5 m öncesi ama önceki virajın çıkışından sonra."""
        return max(0.0, v[i][0] - ONCE_M, v[i - 1][1] if i else 0.0)

    # ---- viraj ----
    def _viraj_bitti_mi(self, v, son=False):
        if self.iyi is None or self.sira >= len(self.viraj):
            return
        i, (bas, bit, yon) = self.sira, self.viraj[self.sira]
        if not son and self.s < bit + SONRA_M + KAYMA_M:
            return
        self.sira += 1
        kay = self._hiza(bas, yon)
        if kay is None or self.deger[i] is None:             # bu turda orada viraj yok: yoldan çıkıldı ya da kısa yoldan gidildi
            return
        x = oku(self.tur, bas + kay, bit + kay, self._once(self.viraj, i) + kay)
        if x is None:
            return
        kayip, o = oneri(x, self.deger[i])
        self.kayip.setdefault(i, []).append((kayip, o))
        del self.kayip[i][:-5]
        if o is None or son or self.virajda:
            return
        yol = self.viraj[i + 1][0] - self.s if i + 1 < len(self.viraj) else self.iyi.s[-1] - self.s + (self.viraj[0][0] if self.viraj else 0)
        if yol / max(v, 0.5) >= SOZ_S:
            self.sayi += 1
            self.son = (o, i + 1)

    def _hiza(self, bas, yon):
        """Bu turda viraj, en iyi turdakinden kaç metre sonra başladı? Beklenen yerin yakınında yoksa None."""
        a, z = self.tur.i(bas - KAYMA_M), self.tur.i(bas + KAYMA_M)
        j = next((j for j in range(a, z + 1) if self.tur.k[j] * yon >= EGRI_GIR), None)
        return None if j is None else self.tur.s[j] - bas

    # ---- ekran ----
    def ozet(self):
        """Telemetri; tur oturumu yoksa None. viraj: susma işareti, no: artınca yeni öneri vardır."""
        if self.no is None:
            return None
        l = []
        for i, k in self.kayip.items():
            o = [x for _, x in k if x]
            ort = sum(max(0.0, a) for a, _ in k) / len(k)
            if ort >= 0.05 and i < len(self.viraj):
                l.append({"viraj": i + 1, "yon": "sag" if self.viraj[i][2] * YON_SAG > 0 else "sol", "kayip": round(ort, 2), "oneri": max(set(o), key=o.count) if o else None})
        l.sort(key=lambda x: -x["kayip"])
        return {"no": self.sayi, "oneri": self.son and self.son[0], "virajNo": self.son and self.son[1], "viraj": self.virajda, "sayi": len(self.viraj), "liste": l[:EN_COK_OZET]}


YON_SAG = -1                                                 # hareket.py: wz artı ise sola dönüş (sahte araçta da)
