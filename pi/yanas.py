# -*- coding: utf-8 -*-
"""İşarete park: araç duvardaki 2 numaralı işaretin tam karşısında, seçilen uzaklıkta durur (../isaretle-surus.md).

isaret_kip.IsaretMerkezi'nin üçüncü kipidir (takip ve çizgi gibi): çıkışı bir İSTEKTİR, kilit, asistan, düşme, çocuk modu ve yardımcı
onun üstündedir. geri_iz.py gibi yalnız düğme basılıyken gider; her durma nedeni kipi KAPATIR, yeniden başlamak için yeniden basılır.
Geri vites hiç kullanılmaz. Yer, işaretten ve tekerden hesaplanır (oda.Kestirici): işaret başlangıç noktası, duvar x = 0."""
import math

import oda

ISARET = 2
VARSAYILAN = {
    "dur_m": 0.40,           # burundan duvara; asistan 0,25 m'de keser, daha azı seçilemez
    "hiz_mps": 0.35,
    "nabiz_s": 0.4,          # telefon bu kadar susarsa durur (geri_iz ile aynı)
    "onay_s": 0.5,           # basınca araç kıpırdamadan önce geçen süre
    "kayip_s": 0.6,          # işaret bu kadar görünmezse durur; son 12 cm'de aranmaz
    "uzak_m": 2.2,           # 10 cm'lik işaret bundan uzakta güvenilir okunmaz
    "yan_m": 0.05,           # varışta kabul edilen yan sapma ve açı (önden hesap)
    "yan_derece": 6.0,
    "egim_derece": 6.0,
}
DUR = (0.35, 1.0)
EN_AZ_GAZ = 0.022            # Pilot 0,02 altını nötr sayar
GORUS = math.radians(30)     # kamera yanlara 34° görür


def kis(x, a, b):
    return max(a, min(b, x))


class Yanas:
    kaynak, ad = "yanas", "İşarete park"

    def __init__(self, c, geo, asistan, taban_limit=0.15):
        self.c = {**VARSAYILAN, **(c or {})}
        self.c["hiz_mps"] = min(self.c["hiz_mps"], VARSAYILAN["hiz_mps"])
        self.g, self.maks, self.coast = geo, math.radians(geo["max_steer_deg"]), asistan["coast_mps2"]
        self.tavan, self.dur = taban_limit, kis(self.c["dur_m"], *DUR)
        self.durum, self.neden, self.tamam, self.sira = "kapali", None, False, 0      # kapali | hazir | yanasiyor
        self.k, self.gor, self.izle_t, self.nabiz_t, self.bas_t = None, -1e9, -1e9, -1e9, -1e9
        self.lam, self.ref, self.I, self.takili, self.hizli, self.yavas, self.yurudu, self.bas_yol = 0.4, 0.0, 0.0, 0.0, 0.0, 0.0, False, 1.0

    @property
    def acik(self):
        return self.durum != "kapali"

    def gerekli(self, now):
        return self.acik or now - self.izle_t < 3.0

    # ---- yer ----
    def yol(self, now, ds, dth):
        if not self.gerekli(now):
            self.k = None
        elif self.k is None:
            self.k = oda.Kestirici({ISARET: (0.0, 0.0, math.pi)})
        if self.k:
            self.k.yol(now, ds, dth)

    def kare(self, t, bul):
        if (k := self.k) is not None and bul is not None:
            en = [b for b in bul if b["no"] == ISARET]
            self.gor = t if en else self.gor
            k.kare(t, [(ISARET, oda.olcum(min(en, key=lambda b: b["x"]), self.g["front_m"]))] if en else [])

    def yer(self):
        """(kalan yol, yana sapma [+ sağ], yön) ya da None."""
        k = self.k
        if k is None or not k.hazir:
            return None
        x, y, th = k.simdi()
        return -x - self.g["front_m"] - self.dur, y, th

    def _kappa(self, y, th, lam):
        return kis(-y / lam ** 2 - 2 * th / lam, -math.tan(self.maks) / self.g["wheelbase_m"], math.tan(self.maks) / self.g["wheelbase_m"])

    def _varis(self, kalan, y, th, lam):
        """Bu yerden sürülürse varıştaki (yan, yön) ve işaretin görüşten çıkıp çıkmadığı."""
        n = max(1, int(kalan / 0.03))
        ds, x, gor = kalan / n, 0.0, True
        for _ in range(n):
            th += self._kappa(y, th, lam) * ds
            x += ds * math.cos(th)
            y += ds * math.sin(th)
            gor = gor and abs(math.atan2(-y, kalan + self.dur - x) - th) < GORUS
        return abs(y), abs(th), gor

    def rota(self):
        """Kalan yolun noktaları, araç çerçevesinde (arka akstan ileri, sağ). Yalnız ekrana."""
        q = self.yer()
        if not self.acik or q is None:
            return []
        kalan, y0, th0 = q
        x, y, th, o = 0.0, y0, th0, [(0.0, 0.0)]
        for _ in range(int(max(0.0, kalan) / 0.05)):
            th += self._kappa(y, th, self.lam) * 0.05
            x += 0.05 * math.cos(th)
            y += 0.05 * math.sin(th)
            o.append((x * math.cos(th0) + (y - y0) * math.sin(th0), -x * math.sin(th0) + (y - y0) * math.cos(th0)))
        return o

    def plan(self, yer):
        """Varışı en iyi yapan yumuşaklık ya da None (buradan ortalanamaz)."""
        en = None
        for lam in (0.3, 0.4, 0.5, 0.65):
            y, th, gor = self._varis(*yer, lam)
            if gor and y < self.c["yan_m"] and th < math.radians(self.c["yan_derece"]):
                p = y + 0.3 * th
                if en is None or p < en[0]:
                    en = p, lam
        return en and en[1]

    def engel(self, now, p):
        """Açarken: bu kipe özgü ilk neden ya da None (ortak olanlar isaret_kip.engeller'de)."""
        k, q = self.k, self.yer()
        if now - self.gor > 0.5:
            return "Park işareti görünmüyor"
        if q is None or now - k.gor_t.get(ISARET, -1e9) > 0.5:       # görünüyor ama açısı daha kesinleşmedi
            return "İşaret ölçülüyor, uzaksa biraz yaklaş"
        if q[0] + self.dur > self.c["uzak_m"]:
            return "İşaret çok uzak, yaklaş"
        if q[0] < 0.15:
            return "İşaret çok yakın, biraz geri çekil"
        if k.yayin[3] > 0.35 or k.P[2][2] > math.radians(9) ** 2:          # yaklaştıkça kesinleşir; sonuç varışta yeniden ölçülür
            return "İşaret ölçülüyor, uzaksa biraz yaklaş"
        if self.plan(q) is None:
            return "Buradan ortalanamaz, geri çekilip işarete dön"
        return None

    def surerken(self, now, p):
        """Her durumda geçerli ek nedenler (isaret_kip.engeller)."""
        h = p.yardim.h
        if abs(h.yokus) > self.c["egim_derece"] or abs(h.yan) > 2 * self.c["egim_derece"]:
            return "Zemin eğimli"
        return None

    # ---- aç / kapat ----
    def ac(self, now):
        q = self.yer()
        self.lam, self.durum, self.neden, self.tamam = self.plan(q), "hazir", None, False
        self.nabiz_t = self.bas_t = now
        self.ref = self.I = self.takili = self.hizli = self.yavas = 0.0
        self.yurudu = False
        self.bas_yol = max(0.1, q[0])

    def kapat(self, neden, hemen=False, tamam=False):
        """Hız çok düşük: her kapanış gazı o anda keser, araç birkaç santimde durur."""
        if self.acik:
            self.durum, self.neden, self.tamam = "kapali", neden or "Durduruldu", tamam
            self.sira += 1

    def adim(self, now, dt, v, delta, engel=False):
        """Dönüş: (gaz, direksiyon −1…1 [+ sağ]) ya da kapandıysa None."""
        if not self.acik:
            return None
        c, q = self.c, self.yer()
        if now - self.nabiz_t > c["nabiz_s"]:
            self.kapat("Telefon bağlantısı koptu")
        elif q is None:
            self.kapat("İşaret kayboldu")
        elif engel:
            self.kapat("Önde engel var")
        elif q[0] <= 0.005 + v * 0.04 + v * v / (2 * self.coast):
            iyi = abs(q[1]) < 1.5 * c["yan_m"] and abs(q[2]) < math.radians(1.5 * c["yan_derece"])
            self.kapat("Yerine park etti" if iyi else "Durdu ama ortalanamadı, geri çekilip yeniden dene", tamam=iyi)
        elif q[0] > 0.12 and now - self.k.gor_t.get(ISARET, -1e9) > c["kayip_s"]:
            self.kapat("İşaret kayboldu")
        elif abs(q[2]) > math.radians(60) or abs(q[1]) > 1.0:
            self.kapat("Araç yoldan saptı")
        if not self.acik:
            return None
        kalan, y, th = q
        s = kis(math.atan(self._kappa(y, th, self.lam) * self.g["wheelbase_m"]) / self.maks, -1.0, 1.0)
        if now - self.bas_t < c["onay_s"]:
            return 0.0, s
        self.durum = "yanasiyor"
        hedef = min(c["hiz_mps"], max(0.18, math.sqrt(0.5 * max(0.0, kalan))))
        self.ref += kis(hedef - self.ref, -0.5 * dt, 0.5 * dt)
        self.hizli = self.hizli + dt if v > c["hiz_mps"] + 0.25 else 0.0
        self.takili = self.takili + dt if v < 0.02 else 0.0
        # Yürürken ölçülen hız birden düşerse tel kopmuş ya da araç takılmış olabilir: hız denetimi gazı açmadan bırak (duyu_kaybi.py daha geç anlar)
        self.yurudu = self.yurudu or v > 0.1
        self.yavas = self.yavas + dt if self.yurudu and v < 0.5 * self.ref else 0.0
        if self.yavas > 0.4:
            self.kapat("Teker hızı kesildi, araç takılmış ya da sensör susmuş olabilir")
            return None
        if self.hizli > 0.2:
            self.kapat("Araç hızlandı")
            return None
        if self.takili > 3.0:
            self.kapat("Araç kıpırdamıyor, takılmış olabilir")
            return None
        fark = self.ref - v
        self.I = kis(self.I + 0.05 * fark * dt, -0.03, 0.05)
        return (0.0 if v > hedef + 0.08 else kis(self.ref / self.g["v_full_mps"] + 0.05 * fark + self.I, EN_AZ_GAZ, self.tavan)), s

    def ozet(self, now, engel):
        q = self.yer() if self.gerekli(now) else None
        return {"durum": self.durum, "neden": self.neden, "tamam": self.tamam, "sira": self.sira, "engel": engel, "dur": self.dur,
                "kalan": None if q is None else round(q[0], 3), "yan": None if q is None else round(q[1], 3),
                "aci": None if q is None else round(math.degrees(q[2]), 1), "bas": round(self.bas_yol, 2), "hiz": self.c["hiz_mps"]}
