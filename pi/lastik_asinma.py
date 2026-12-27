# -*- coding: utf-8 -*-
"""Lastik çapı aşınması: GPS'in ölçtüğü yolla teker dönüşü karşılaştırılır; çap küçüldükçe aynı yolda teker daha çok döner. Belge: ../saglik-gecmisi.md § 4.

GPS konumu değil GPS hızı (Doppler) toplanır: konum metrelerce kayar, hız kaymaz. Yalnız düz, sabit hızlı, uydusu bol gidiş sayılır.
Teker çevresi ayarını DEĞİŞTİRMEZ: önerir, Bakım'da kullanıcı yazar. Kayan teker ve şişen lastik çapı yanlış gösterir; o parçalar atılır."""
import math
import statistics

from egilim import GEREK, Olcer, kiyas, sayi

# Eşiklerin hepsi TAHMİN (T): gerçek araçta, yeni lastikle ilk beş sürüşten sonra yeniden bakılacak
HIZ = (2.0, 5.0)                                             # m/sn: altında GPS hızı gürültülü, üstünde lastik merkezkaçla büyür
UYDU, HDOP = 8, 1.5
DONUS_DPS, HIZ_DEGISIM = 12.0, 0.35                          # iki GPS ölçümü arasında: düz ve sabit gidiş
ARA_S = 1.2                                                  # iki GPS ölçümü arası en çok
PARCA_M, PARCA_GEREK = 50.0, 6                               # oran 50 m'lik parçalarda bulunur; bir sürüş için en az 300 m
DAGILMA = 0.03                                               # parçaların çeyrekler arası / ortanca: bundan dağınık sürüş sayılmaz
AZALDI, DEGISTIR = 0.03, 0.05                                # çapın küçülme payı


class LastikAsinma(Olcer):
    AD = "lastik"

    def __init__(self, dizin, saat, cap_m, kusur=1.0):
        """cap_m(): ayardaki teker çapı (m). kusur: yalnız benzetim, gerçek çapın ayardakine oranı."""
        self.cap_m, self.kusur = cap_m, kusur
        super().__init__(dizin, saat)

    def satir_denetle(self, s):
        if not sayi(s["cap"]) or not 10 < s["cap"] < 1000 or not sayi(s["bel"]) or not sayi(s["yol"]):
            raise ValueError("lastik")

    def sifirla(self):
        self.once, self.teker, self.parca = None, 0.0, []
        self.gps_m = self.teker_m = 0.0
        self.temiz, self._t = False, None                    # temiz: son GPS ölçümünden beri hep düz ve tutunarak gidildi

    def olc(self, now, p):
        dt, self._t = 0.0 if self._t is None else now - self._t, now
        h = p.yardim.h if p.yardim else None
        self.teker += abs(p.v) * dt
        if (h is None or p.yardim.bozuk or p.speed_src == "model" or dt > 0.1 or not HIZ[0] <= p.v <= HIZ[1]
                or abs(math.degrees(h.wz)) > DONUS_DPS or h.m["patinaj"].on or h.m["savrulma"].on):
            self.temiz = False

    def gps(self, now, d, v):
        """surucu_yardim.py, her yeni GPS ölçümünde bir kez. d: gspd (m/sn), sats, hdop; v: teker hızı."""
        g, o, yol = d.get("gspd"), self.once, self.teker
        iyi = sayi(g) and (d.get("sats") or 0) >= UYDU and (d.get("hdop") or 99) <= HDOP
        self.once = (now, g * self.kusur, v) if iyi else None
        temiz, self.temiz, self.teker = self.temiz, True, 0.0
        if not (o and self.once and temiz) or not 0 < now - o[0] <= ARA_S or abs(v - o[2]) > HIZ_DEGISIM:
            return
        self.gps_m += (o[1] + self.once[1]) / 2 * (now - o[0])
        self.teker_m += yol
        if self.teker_m >= PARCA_M:
            self.parca.append((self.gps_m / self.teker_m, self.teker_m))
            self.gps_m = self.teker_m = 0.0

    def oturum(self):
        r = [o for o, _ in self.parca]
        if len(r) < PARCA_GEREK:
            return None
        a, m, u = statistics.quantiles(r, n=4)
        if not 0.7 < m < 1.3 or (u - a) / m > DAGILMA:
            return None
        cap = 1000 * self.cap_m()
        return {"cap": round(cap * m, 1), "bel": round(max(0.1, cap * (u - a) / 2 / math.sqrt(len(r))), 1), "yol": round(sum(y for _, y in self.parca))}

    def karne(self):
        s = self.d["surus"]
        k = kiyas(s, lambda x: x["cap"])
        sonuc = kucuk = None
        if k["durum"] == "var":
            kucuk = 1 - k["oran"]
            sonuc = "degistir" if kucuk >= DEGISTIR else "azaldi" if kucuk >= AZALDI else "sabit"
        ayar = 1000 * self.cap_m()
        cap = statistics.median(x["cap"] for x in s[-GEREK:]) if len(s) >= GEREK else None
        return {**self.ortak(), "kiyas": k, "sonuc": sonuc, "yuzde": None if kucuk is None else round(100 * kucuk, 1), "cap": cap and round(cap, 1),
                "ayar": round(ayar, 1), "cevre": cap and round(math.pi * cap), "ayarKaymis": bool(cap and abs(cap / ayar - 1) >= 0.02),
                "simdi": {"m": round(sum(y for _, y in self.parca) + self.teker_m), "gerek": round(PARCA_M * PARCA_GEREK)},
                "gecmis": [{k2: x[k2] for k2 in ("saat", "cap")} for x in s[-20:]], "uyari": sonuc in ("azaldi", "degistir")}
