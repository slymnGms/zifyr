# Üretilmiş dosya: yaris/arac/sinir.py değişince python3 -B yaris/arac/pi_kopya.py. Elle düzenleme.
"""Araçtaki yarış sınırlayıcısı: sunucudan gelen "komut" iletisini aracın sürüş döngüsüne çevirir.

Kural tektir ve test edilir: bu modül gazı yalnız KISAR, freni yalnız kısa ve hafif EKLER.
  - Gazın işaretini değiştiremez, büyüklüğünü artıramaz. Direksiyona hiç dokunmaz.
  - Çıkışı aracın kendi sınırlarından ÖNCE uygulanır: mod sınırı, misafir tavanı, asistan, koruma, STOP ve kilit sonra gelir ve hepsi üstündür.
  - Fren yalnız kırmızı bayrakta, en çok %25, en çok 0,6 sn; iki fren arasında en az 2 sn; araç yavaşsa (0,45 m/sn altı) ya da geri gidiyorsa hiç.
    (Yavaşta fren istenmez: motor sürücüsü nötrden sonraki freni geri vites sayabiliyor, bkz. simulasyon/README.md § 3.)
  - Yarış güçleri (Guc) yalnız tavana dokunur: sunucu etkinin adını ve kalan süresini söyler, ne kadar kısılacağını ve en uzun süreyi araç bilir.
  - Sunucu susarsa (iletinin süresi dolarsa) fren hemen bırakılır, itki kapanır: tavan en çok "taban" olur. Tavan kendiliğinden YÜKSELMEZ;
    sürücü yarıştan çıkınca (cik) sınır kalkar.
Yalnız standart kütüphane; zamanı dışarıdan alır."""
import math

from . import guc as gucm

FREN_EN_COK, FREN_SURE_S, FREN_ARA_S, FREN_EN_AZ_MPS = 0.25, 0.6, 2.0, 0.45
INIS, CIKIS = 2.0, 1.0                   # tavanın saniyedeki değişimi: çekiş birden kesilmez, geri gelirken atılmaz
SARI_INIS = 0.2                          # sarı bayrak kimseyi birden yavaşlatmaz: %80'den %40'a 2 sn'de iner, arkadan gelen de yetişir
GECERLI_EN_COK_S = 1.5
GUC_INIS, GUC_CIKIS = 0.6, 0.5           # güçte tavanın saniyedeki değişimi: vurulan araç birden yavaşlamaz, arkadaki binmez; süre bitince atılmaz
VURUS_EN_COK_S, DINLENME_S = 3.0, 2.0    # üst üste gelen vuruşlar toplam bu kadar yavaşlatır, sonra araç bu kadar süre vurulmaz
SIKISTI_GAZ, SIKISTI_MPS, SIKISTI_S, KURTULDU_MPS = 0.25, 0.12, 0.6, 0.5      # (T) gaz verildiği hâlde yürümeyen araç: güç araya girmez


def _sayi(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _oran(x, yoksa):
    return max(0.0, min(1.0, float(x))) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else yoksa


class Guc:
    """Bu araçta süren yarış güçleri. Sunucu yalnız başlatır ve erken bitirir; uzatamaz, büyütemez, bitmiş olanı yeniden başlatamaz."""

    def __init__(self):
        self.son_no = -1                                     # bundan küçük ya da eşit numara bir daha başlamaz: tekrar edilen ileti etkisizdir
        self.sifirla()

    def sifirla(self):
        self.etki, self.pay = {}, 0.0                        # ad → [no, başlangıç, bitiş]
        self.vurus_bas = self.vurus_son = self.dinlen = None
        self.gaz_t, self.sikisti = None, False

    def komut(self, g, t, baslayabilir):
        """g: denetimden geçmiş "guc" bölümü ya da None (etki yok)."""
        l = g["etki"] if isinstance(g, dict) and isinstance(g.get("etki"), list) else []
        self.pay = _oran(g.get("pay"), 0.0) if l else 0.0
        gelen = {}
        for e in l[:8]:
            if isinstance(e, dict) and type(e.get("no")) is int and e.get("ad") in gucm.SURE_S and _sayi(e.get("ms")) and e["ms"] > 0:
                gelen[e["no"]] = (e["ad"], e["ms"] / 1000)
        for ad in [ad for ad, x in self.etki.items() if x[0] not in gelen]:      # sunucu bitirdi (kalkan kırıldı, araç durdu)
            del self.etki[ad]
        for no in sorted(gelen):
            ad, kalan = gelen[no]
            x = self.etki.get(ad)
            if x and x[0] == no:
                x[2] = min(x[2], t + kalan)                  # yinelenen komut süreyi yalnız kısaltabilir
            elif no > self.son_no and baslayabilir and not (ad in gucm.CARPAN and self.dinlen is not None and t < self.dinlen):
                self.etki[ad] = [no, t, t + min(kalan, gucm.SURE_S[ad])]
        self.son_no = max([self.son_no, *gelen]) if baslayabilir else self.son_no

    def sil(self):
        """STOP, bayrak, kopma: süren bütün etkiler biter; numaraları harcandığı için geri gelmezler."""
        self.etki, self.sikisti, self.gaz_t = {}, False, None

    def adim(self, t, gaz, v):
        """Süreleri işletir. Dönüş: şu an tavana dokunan etkilerin adları."""
        self.etki = {ad: x for ad, x in self.etki.items() if t < x[2]}
        if any(ad in gucm.CARPAN for ad in self.etki):
            if self.vurus_bas is None or self.vurus_son is not None and t - self.vurus_son > 0.5:
                self.vurus_bas = t
            self.vurus_son = t
            if t - self.vurus_bas >= VURUS_EN_COK_S:
                self.etki = {ad: x for ad, x in self.etki.items() if ad not in gucm.CARPAN}
                self.vurus_bas, self.dinlen = None, t + DINLENME_S
        # Sıkışan araç: gaz var, hareket yok. Geri gaz da çıkış içindir. İkisinde de güç kısmaz
        if abs(gaz) >= SIKISTI_GAZ and abs(v) < SIKISTI_MPS:
            self.gaz_t = t if self.gaz_t is None else self.gaz_t
            self.sikisti = self.sikisti or t - self.gaz_t >= SIKISTI_S
        else:
            self.gaz_t = None
            if abs(v) > KURTULDU_MPS:
                self.sikisti = False
        cikiyor = self.sikisti or gaz < 0 and v < SIKISTI_MPS
        return [ad for ad in self.etki if not (cikiyor and ad in gucm.CARPAN)]

    def isik(self):
        """Işık, ses ve ekran için tek söz: vuruldu, it, kalkan ya da boş."""
        return "vuruldu" if any(ad in gucm.CARPAN for ad in self.etki) else "it" if "it" in self.etki else "kalkan" if "kalkan" in self.etki else ""

    def ozet(self, t):
        return [{"ad": ad, "kalan": round(max(0.0, x[2] - t), 1), "sure": round(x[2] - x[1], 1)} for ad, x in sorted(self.etki.items(), key=lambda q: q[1][2]) if t < x[2]]


class Sinir:
    def __init__(self):
        self.acik = False                                    # yarış kipi: sürücü katılınca açılır
        self.tavan = self.hedef = self.taban = 1.0
        self.fren_istek, self.acil, self.evre, self.bayrak = 0.0, False, "serbest", ""
        self.guc, self.guc_yol = Guc(), False                # guc_yol: tavan güç yüzünden yolda, yumuşak iner çıkar
        self.son = self.t = None                             # son geçerli komutun anı, son adımın anı
        self.gecerli = 1.0
        self.fren_bas = self.fren_son = None
        self.basla = None                                    # kalkış anı (aracın saatiyle): sunucu geri sayımda bildirir
        self.dusuk_mod = False                               # yarış en düşük hız modunda: araç, tavanı seçili modun değil en düşük modun sınırından hesaplar

    def komut(self, d, t):
        """Sunucudan gelen ileti. Bozuk alan en güvenli değere düşer."""
        if not isinstance(d, dict) or d.get("tip") != "komut":
            return
        self.acik = True
        self.dusuk_mod = d.get("dusuk_mod") is True
        self.taban = _oran(d.get("taban"), 0.0)
        self.hedef = _oran(d.get("tavan"), 0.0)
        self.fren_istek = min(FREN_EN_COK, _oran(d.get("fren"), 0.0)) if d.get("acil") is True else 0.0      # fren yalnız kırmızı bayrakta: güç freni yoktur
        self.acil, self.evre = d.get("acil") is True, str(d.get("evre", ""))[:16]
        self.bayrak = str(d.get("bayrak", ""))[:8]
        if self.evre not in ("yaris", "bitis"):              # yarış dışında güç yoktur
            self.guc.sifirla()
        elif self.acil or self.bayrak in ("sari", "kirmizi"):
            self.guc.komut(d.get("guc"), t, True)            # bayrakta gelen güç harcanır: bayrak kalkınca başlamaz
            self.guc.sil()
        else:
            self.guc.komut(d.get("guc"), t, self.evre == "yaris")
        g = d.get("gecerli_ms")
        self.gecerli = min(GECERLI_EN_COK_S, max(0.2, g / 1000)) if isinstance(g, (int, float)) and not isinstance(g, bool) and math.isfinite(g) else 1.0
        b = d.get("basla_yerel")
        self.basla = float(b) if self.evre == "gerisayim" and isinstance(b, (int, float)) and not isinstance(b, bool) and math.isfinite(b) else None
        self.son = t
        if self.acil or self.hedef == 0.0 and self.evre == "gerisayim":
            self.tavan = min(self.tavan, self.hedef)         # kırmızı bayrak ve kalkış beklemesi yumuşatılmaz

    @property
    def isik(self):
        return self.guc.isik() if self.acik else ""

    def cik(self):
        """Sürücü yarıştan çıktı: sınır kalkar."""
        no = self.guc.son_no
        self.__init__()
        self.guc.son_no = no

    def baglandi(self):
        """Yeni bağlantı: sunucu yeniden açıldıysa numaraları baştan başlamış olabilir. Eski iletiyi imzadaki zaman eler (sunucu/guc.py)."""
        self.guc.son_no = -1 if not self.guc.etki else self.guc.son_no

    def durdu(self):
        """STOP, kilit, arıza: süren güç biter, kilit açılınca geri gelmez."""
        self.guc.sil()

    def bayat(self, t):
        return self.acik and (self.son is None or t - self.son > self.gecerli)

    def uygula(self, t, gaz, v):
        """Sürüş döngüsünden, her adımda. gaz −1…1 (sürücünün isteği), v m/sn (ileri artı) → (gaz, ek fren 0…0,25)."""
        dt = 0.0 if self.t is None else max(0.0, min(0.1, t - self.t))
        self.t = t
        if not self.acik:
            return gaz, 0.0
        hedef, fren = self.hedef, self.fren_istek
        if self.bayat(t):
            hedef, fren = min(self.hedef, self.taban), 0.0
            self.guc.sil()                                   # sunucu sustu: güç kendiliğinden biter
        elif self.basla is not None and t >= self.basla:     # kalkış anı geldi: bir sonraki iletiyi beklemeden, herkes aynı anda
            hedef = self.taban
        guclu = gucm.tavan(hedef, self.taban, self.guc.pay, self.guc.adim(t, gaz, v))
        yumusak = not self.acil and self.bayrak not in ("sari", "kirmizi") and not self.bayat(t)
        self.guc_yol = yumusak and (guclu != hedef or self.guc_yol and self.tavan != hedef)
        hedef = guclu
        if self.guc_yol:
            self.tavan = max(hedef, self.tavan - GUC_INIS * dt) if hedef < self.tavan else min(hedef, self.tavan + (CIKIS if self.guc.sikisti else GUC_CIKIS) * dt)
        elif hedef < self.tavan:
            self.tavan = max(hedef, self.tavan - (SARI_INIS if self.bayrak == "sari" and self.tavan <= self.taban and hedef >= 0.45 * self.taban else INIS) * dt)
        else:
            self.tavan = min(hedef, self.tavan + CIKIS * dt)
        gaz = math.copysign(min(abs(gaz), self.tavan), gaz) if gaz else 0.0
        if fren > 0 and v >= FREN_EN_AZ_MPS:
            if self.fren_bas is None and (self.fren_son is None or t - self.fren_son >= FREN_ARA_S):
                self.fren_bas = t
            if self.fren_bas is not None and t - self.fren_bas <= FREN_SURE_S:      # süresi dolan fren, istek bırakılmadan yeniden başlamaz
                self.fren_son = t
                return min(gaz, 0.0), fren
        else:
            self.fren_bas = None
        return gaz, 0.0
