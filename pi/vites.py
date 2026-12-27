# -*- coding: utf-8 -*-
"""Motor sesi paketlerinin sayıları ve yapay vites (../arac-sesi.md). Yalnız standart kitaplık.

V8'lerin devri devir.py'dedir; Vites onları oraya yollar. Araçta vites kutusu yoktur: Vites öbür paketlerde hızdan bir vites ve devir uydurur, yukarı geçerken gazı kısacık azaltır. carpan hiçbir zaman 1'i geçmez."""
from devir import Devir

# rolanti / sinir: dev/dk. cevrim: bir ateşleme çevrimindeki dönüş (dört zamanlı 2). kesinti: yukarı geçişte gazın azaldığı süre (sn)
# ornek_alt: en yavaş döngünün deviri. durus: dururken kalan ses. guc: paketler eşit yükseklikte duyulsun
PAKET = {
    "turbin": {"ad": "Türbin", "alt": "Hızlandıkça incelir", "silindir": 0, "cevrim": 1, "rolanti": 0, "sinir": 1000, "ornek_alt": 100, "vites": 0, "kesinti": 0.0, "durus": 0.35, "guc": 0.75},
    # Üç V8: devir modeli devir.py, sesi v8_ses.py. oranlar: viteslerin hız tavanı (sonuncusu 1). kalkis: debriyaj kayarken tam gazdaki devir (sınıra oran).
    # yukselme / dusme: boşta saniyede sınırın kaç katı. ara: iki yukarı geçiş arası sn. duz: düz krank (iki sıra dönüşümlü ateşler).
    "v8": {"ad": "V8 Klasik", "alt": "Derin homurtu, düzensiz rölanti", "silindir": 8, "cevrim": 2, "rolanti": 750, "sinir": 6500, "ornek_alt": 750, "vites": 5, "kesinti": 0.15, "durus": 1.0, "guc": 1.0,
           "oranlar": (0.25, 0.40, 0.58, 0.79, 1.0), "kalkis": 0.46, "yukselme": 1.7, "dusme": 0.75, "gezinme": 0.035, "ara": 0.45, "duz": False},
    "v8_sokak": {"ad": "V8 Sokak", "alt": "Susturuculu, yumuşak ve kalın", "silindir": 8, "cevrim": 2, "rolanti": 680, "sinir": 6000, "ornek_alt": 680, "vites": 5, "kesinti": 0.20, "durus": 1.0, "guc": 1.0,
                 "oranlar": (0.25, 0.40, 0.58, 0.79, 1.0), "kalkis": 0.38, "yukselme": 1.3, "dusme": 0.6, "gezinme": 0.02, "ara": 0.55, "duz": False},
    "v8_yaris": {"ad": "V8 Yarış", "alt": "Düz krank, tiz ve sert", "silindir": 8, "cevrim": 2, "rolanti": 1150, "sinir": 8800, "ornek_alt": 1150, "vites": 6, "kesinti": 0.08, "durus": 1.0, "guc": 1.0,
                 "oranlar": (0.24, 0.36, 0.49, 0.64, 0.81, 1.0), "kalkis": 0.55, "yukselme": 2.6, "dusme": 1.2, "gezinme": 0.03, "ara": 0.38, "duz": True},
    # Öbür performans motorları: aynı devir modeli ve sentez, başka silindir dizisi (tools/motor_tablo.py). Adlar motor türüdür, marka ya da model değil.
    "s6_turbo": {"ad": "Sıralı 6 Turbo", "alt": "Pürüzsüz, gaz kesince tu tu tu", "silindir": 6, "cevrim": 2, "rolanti": 800, "sinir": 7000, "ornek_alt": 800, "vites": 6, "kesinti": 0.16, "durus": 1.0, "guc": 1.0,
                 "oranlar": (0.24, 0.36, 0.49, 0.64, 0.81, 1.0), "kalkis": 0.50, "yukselme": 1.8, "dusme": 0.7, "gezinme": 0.012, "ara": 0.50, "duz": True},
    "s6_cift": {"ad": "Sıralı 6 Çift Turbo", "alt": "Yüksek devirde çığlık, gaz kesince pışt", "silindir": 6, "cevrim": 2, "rolanti": 950, "sinir": 8200, "ornek_alt": 950, "vites": 6, "kesinti": 0.12, "durus": 1.0, "guc": 1.0,
                "oranlar": (0.24, 0.36, 0.49, 0.64, 0.81, 1.0), "kalkis": 0.55, "yukselme": 2.3, "dusme": 1.0, "gezinme": 0.02, "ara": 0.42, "duz": True},
    "v8_kompresor": {"ad": "Kompresörlü V8", "alt": "Kaba homurtu, üstünde tiz vınlama", "silindir": 8, "cevrim": 2, "rolanti": 720, "sinir": 6300, "ornek_alt": 720, "vites": 5, "kesinti": 0.11, "durus": 1.0, "guc": 1.0,
                     "oranlar": (0.25, 0.40, 0.58, 0.79, 1.0), "kalkis": 0.42, "yukselme": 1.6, "dusme": 0.8, "gezinme": 0.045, "ara": 0.45, "duz": False},
    "v10": {"ad": "V10", "alt": "Aralıkları eşit değil, tok ve sert", "silindir": 10, "cevrim": 2, "rolanti": 780, "sinir": 6400, "ornek_alt": 780, "vites": 6, "kesinti": 0.17, "durus": 1.0, "guc": 1.0,
            "oranlar": (0.24, 0.36, 0.49, 0.64, 0.81, 1.0), "kalkis": 0.42, "yukselme": 1.5, "dusme": 0.65, "gezinme": 0.03, "ara": 0.50, "duz": True},
    "b4_turbo": {"ad": "Boksör 4 Turbo", "alt": "Kesik kesik, tok gurultu", "silindir": 4, "cevrim": 2, "rolanti": 850, "sinir": 7000, "ornek_alt": 850, "vites": 5, "kesinti": 0.14, "durus": 1.0, "guc": 1.0,
                 "oranlar": (0.25, 0.40, 0.58, 0.79, 1.0), "kalkis": 0.50, "yukselme": 1.9, "dusme": 0.85, "gezinme": 0.03, "ara": 0.45, "duz": False},
    "dizel": {"ad": "Dizel", "alt": "Vuruntulu, ağır", "silindir": 4, "cevrim": 2, "rolanti": 750, "sinir": 4200, "ornek_alt": 750, "vites": 6, "kesinti": 0.22, "durus": 1.0, "guc": 1.0},
    "elektrik": {"ad": "Elektrikli", "alt": "Dururken sessiz", "silindir": 0, "cevrim": 1, "rolanti": 0, "sinir": 14000, "ornek_alt": 900, "vites": 4, "kesinti": 0.10, "durus": 0.0, "guc": 0.8},
}
UST, YUKARI, ASAGI = 1.1, 0.93, 0.70                         # son vitesin tavanı kip hızının üstünde; geçiş eşikleri (o vitesin tavanına oranla)
ARA_S, EN_AZ_MPS, EN_AZ_YUK = 0.35, 0.4, 0.15                # iki geçiş arası; bu hız ve gazın altında kesinti yok
KISIK = 0.35                                                 # kesintinin dibinde kalan gaz


class Vites:
    def __init__(self):
        self.no, self.devir, self.carpan, self.gecti = 1, 0.0, 1.0, 0       # gecti: +1 / −1 yalnız geçiş turunda
        self._son, self._kes, self._t = -1e9, -1e9, 0.0
        self.sinirda = False
        self.v8, self._v8ad, self.ates, self.yuk, self._bos = None, None, 1, 0.0, 0.0

    def adim(self, dt, v, yuk, vmax, paket, vitesli, kesebilir, calis=True, fren=False, bosta=False):
        """v: hız (m/sn, işaretsiz). yuk: çekiş 0…1 (fren 0). vmax: seçili hız kipinin tavanı. kesebilir: bu an gaza karışılabilir mi.
        bosta: vites boşta, gaz yalnız sesi yükseltir (dinleme). calis: motor çalışıyor mu (yalnız V8: kapanınca devir sıfırlanır, açılınca marş basar)."""
        p = PAKET[paket]
        if "oranlar" in p:
            if self._v8ad != paket:
                self.v8, self._v8ad = Devir(p), paket
            d = self.v8
            d.adim(dt, yuk, v, vmax, calis, vitesli, fren, bosta, kesebilir)
            self.no, self.devir, self.carpan, self.gecti, self.sinirda, self.ates, self.yuk = d.no, d.devir, d.carpan, d.gecti, d.kes, d.ates, d.yuk
            return
        self.ates, self.yuk = 1, yuk
        self._bos = self._bos + (vmax * yuk - self._bos) * min(1.0, dt / 0.5) if bosta else v
        if bosta:
            v, vitesli = self._bos, False
        self._t += dt
        t, self.gecti = self._t, 0
        n = p["vites"] if vitesli else 0
        if n:
            tavan = [UST * vmax * (i + 1) / n for i in range(n)]
            self.no = min(self.no, n)
            if t - self._son >= ARA_S:
                if self.no < n and v >= YUKARI * tavan[self.no - 1]:
                    self._gec(1, t)
                    if kesebilir and v > EN_AZ_MPS and yuk > EN_AZ_YUK:
                        self._kes = t
                elif self.no > 1 and v < ASAGI * tavan[self.no - 2]:
                    self._gec(-1, t)
            oran = v / tavan[self.no - 1]
        else:
            self.no, self._kes = 1, -1e9
            oran = 0.9 * (v / max(0.1, vmax)) ** 0.8
        self.sinirda = bool(n) and oran > 1.0
        if self.sinirda and int(t * 14) % 2:                 # devir sınırı: ses kesik kesik gelir
            oran = 0.94
        hedef = p["rolanti"] + (p["sinir"] - p["rolanti"]) * min(1.0, oran + 0.1 * yuk * (1 - min(1.0, oran)))
        self.devir += (hedef - self.devir) * min(1.0, dt / 0.07)
        s, gecen = p["kesinti"], t - self._kes
        if not kesebilir or gecen >= s:
            self.carpan, self._kes = 1.0, -1e9 if not kesebilir else self._kes
        else:
            self.carpan = KISIK if gecen < 0.6 * s else KISIK + (1 - KISIK) * (gecen - 0.6 * s) / (0.4 * s)      # birden düşer, rampayla döner

    def _gec(self, yon, t):
        self.no, self._son, self.gecti = self.no + yon, t, yon
