# Üretilmiş dosya: yaris/arac/carpisma.py değişince python3 -B yaris/arac/pi_kopya.py. Elle düzenleme.
"""Yarışta çarpışma koruması (sorular.md 1. madde). Aracın kendi çarpışma asistanı (pi/zifyr.py PathAssist) yarışta AÇIK kalır;
yalnız önündeki engel başka bir yarış aracıysa daha geç ve daha kararlı frenler, böylece arkadan yaklaşan araç her seferinde durmaz.

Kurallar (hepsi tests/test_carpisma.py'de sınanır):
  - Aracın genel sınırlarına dokunulmaz: pi/ değişmez, asistanın ayar sözlüğü yerinde kalır. Gevşek ayar bir kopyadır ve yalnız o adımda kullanılır.
  - Gevşek eşik yalnız YARIŞ sürerken geçerlidir (evre "yaris"): lobi, ızgara, geri sayım, sarı ve kırmızı bayrak, bitiş ve serbest sürüşte normal eşik.
  - Yalnız araç-araç: yoldaki yankıların HEPSİ, sunucunun bildirdiği yakın bir aracın konumuna düşmeli. Biri bile düşmüyorsa (insan, duvar, koni,
    bilinmeyen cisim) normal eşik. Araç ile başka engel ayırt edilemiyorsa da normal eşik: sunucu susmuşsa, konum bayatsa, kendi konumu yoksa.
  - Duran ya da takılan rakip bildirilmez (sunucu, YAKIN_EN_AZ_MPS): başında onu almaya gelen biri olabilir, ona normal eşikle yaklaşılır.
    Kalan açık: yürüyen bir aracın 0,6 m yakınındaki insan da araç sayılır; araç yine frenler ama payı 10 cm'dir.
  - Korumayı kapatmak sürücünün kendi aracı için kendi seçimidir (telefondaki Asistan düğmesi); bu modül kapalı asistanı açmaz, açık olanı kapatmaz.
  - Fren gücü ve durma hesabı asistanındır; burada yalnız iki sayı değişir: durma payı (stop_m) ve yumuşak yavaşlama (soft_mps2, firm_mps2'yi geçemez).

(T) Sayılar tahminidir, sahada iki araçla doğrulanana kadar öyle kalır: GEVSEK, ARAC_YARICAP_M. Doğrulama: iki araç art arda, arkadaki tam gazda;
dokunmadan durmalı ve önündeki araç yürüyünce takılmadan sürmeli."""
import math

GEVSEK = {"stop_m": 0.10, "soft_mps2": 3.0}      # (T) araç-araç: 25 cm yerine 10 cm pay, 1,5 yerine 3 m/sn² yavaşlama
ARAC_YARICAP_M = 0.6                             # (T) yankı, bildirilen araç konumuna bundan yakınsa o araçtır (gövde ≈ 0,6 m + konum hatası)
TAZE_S = 0.6                                     # sunucu iletisi ve kendi konumu bundan eskiyse ayırt edilemez sayılır
VARSAYILAN_ACIK = True                           # gerçek yarışta koruma açık başlar


def gevsek(a):
    """Asistan ayarının araç-araç kopyası. Hiçbir sınırı aşmaz: pay büyümez, yavaşlama sert fren sınırını geçmez."""
    return {**a, "stop_m": min(a["stop_m"], GEVSEK["stop_m"]), "soft_mps2": min(a["firm_mps2"], max(a["soft_mps2"], GEVSEK["soft_mps2"]))}


def _sayi(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


class Secici:
    """Her adımda karar verir: önümdeki engel yarıştaki başka bir araç mı? Emin değilse hayır der."""

    def __init__(self):
        self.yakin, self.evre, self.t = [], "", None        # sunucudan: yakın araçların [x, y] konumları, evre, geliş anı
        self.poz = self.poz_t = None                        # kendi konumum (x, y, yön radyan) ve anı
        self.son = "normal"                                 # son karar: "arac" | "normal" (gösterge ve günlük)

    def komut(self, d, t):
        if not isinstance(d, dict) or d.get("tip") != "komut":
            return
        l = d.get("yakin")
        self.evre, self.t = str(d.get("evre", "")), t
        self.yakin = [(float(p[0]), float(p[1])) for p in l[:8] if isinstance(p, list) and len(p) == 2 and _sayi(p[0]) and _sayi(p[1])] if isinstance(l, list) else []

    def konum(self, x, y, yon, t):
        self.poz, self.poz_t = ((x, y, yon), t) if _sayi(x) and _sayi(y) and _sayi(yon) else (None, None)

    def cik(self):
        self.__init__()

    def arac_mi(self, noktalar, yon, t):
        """noktalar: asistanın yolda gördüğü yankılar, gidiş çerçevesinde {"x" ileri, "y" sağa} (arka akstan, metre). yon: +1 ileri, −1 geri."""
        self.son = "normal"
        if self.evre != "yaris" or not noktalar or not self.yakin or self.t is None or t - self.t > TAZE_S or self.poz is None or t - self.poz_t > TAZE_S:
            return False
        x0, y0, a = self.poz
        c, s = math.cos(a), math.sin(a)
        for p in noktalar:
            f, r = p["x"] * yon, p["y"]                      # araç çerçevesi: f ileri, r sağa
            x, y = x0 + f * c + r * s, y0 + f * s - r * c
            if not any(math.hypot(x - ax, y - ay) <= ARAC_YARICAP_M for ax, ay in self.yakin):
                return False
        self.son = "arac"
        return True


def tak(pa, secici, saat):
    """Seçiciyi aracın çarpışma asistanına bağlar: step'ten önce yoldaki yankılara bakılır, hepsi araçsa o adım gevşek ayarla hesaplanır.
    Asistanın kendi ayarı (pa.a) her adımın sonunda yerine konur; zemin değişimi (karakter.py) aynen işler."""
    asil = type(pa)

    class YarisAsistan(asil):
        def step(self, dt, units, v, delta, direction, limit, enabled):
            kendi = self.a
            if enabled:
                self.path_dist(units, delta, direction)
                yolda = [p for p in self.points if p["id"] in self.hits]
                if secici.arac_mi(yolda, direction, saat()):
                    self.a = gevsek(kendi)
            else:
                secici.son = "normal"
            try:
                return asil.step(self, dt, units, v, delta, direction, limit, enabled)
            finally:
                self.a = kendi

    pa.__class__ = YarisAsistan
