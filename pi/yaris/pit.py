# Üretilmiş dosya: yaris/sunucu/pit.py değişince python3 -B yaris/arac/pi_kopya.py. Elle düzenleme.
"""Pit durağı ve sürücü değişimi (../pit-duragi.md).

Durak: ağ ve araç bilmeyen durak sayacı; yarış sunucusu ve tek araçlı pit (pi/pit.py) aynı sayacı kullanır.
PitIsi: Etkinlik'e karışır. Pit cebi pistin dışında, düz bir yerde sunucunun seçtiği dikdörtgendir. Sunucu yalnız tavanı indirir: cepte yavaş, durakta sıfır.
Kumanda yalnız araç cepte dururken, eski sürücünün önerisi, yeni sürücünün kabulü ve aracın sahibinin izniyle geçer."""
import math

DURUYOR_MPS, DURUS_S = 0.05, 0.4         # (T) "durdu": bu hızın altında, bu kadar süre
KIPIRDADI_MPS = 0.2                      # (T) durakta itilen araç: sayım baştan
PIT_TAVAN = 0.35                         # cepte tavan, yarış tavanının payı
CEP_BOY_M, CEP_EN_M, CEP_PAY_M = 4.0, 1.4, 0.3       # (T) konum kestirimi 0,3–0,6 m şaşar: cep araçtan geniş
DEVIR_S = 60.0


class Durak:
    """evre: disarida → giris (cepte, yürüyor) → dolum (durdu, süre işliyor) → tamam (çıkabilir) → disarida.
    t dışarıdan gelir; saat durursa (kırmızı bayrak) sayım da durur."""

    def __init__(self, sure_s):
        self.sure, self.sayi = float(sure_s), 0
        self.disari()

    def disari(self):
        self.evre, self.kalan, self._t, self._sakin = "disarida", self.sure, None, 0.0

    def adim(self, t, icinde, v):
        """Dönüş: bu adımda durak tamamlandı mı."""
        dt = 0.0 if self._t is None else max(0.0, min(0.5, t - self._t))
        self._t = t
        if not icinde:
            self.disari()
            return False
        if self.evre == "disarida":
            self.evre = "giris"
        if self.evre == "giris":
            self._sakin = self._sakin + dt if abs(v) < DURUYOR_MPS else 0.0
            if self._sakin >= DURUS_S:
                self.evre, self.kalan = "dolum", self.sure
        elif self.evre == "dolum":
            if abs(v) > KIPIRDADI_MPS:
                self.evre, self._sakin = "giris", 0.0
                return False
            self.kalan = max(0.0, self.kalan - dt)
            if self.kalan <= 1e-6:
                self.evre, self.sayi = "tamam", self.sayi + 1
                return True
        return False


def cep_yeri(p):
    """Pist nesnesinden cebin (s, yan) ortası: pistin dış yanında, başlangıca yakın, düz, kapısız ve pistin başka kolundan uzak. Yoksa None."""
    alan = sum(p.x[i] * p.y[(i + 1) % p.n] - p.x[(i + 1) % p.n] * p.y[i] for i in range(p.n))
    dis = -1 if alan > 0 else 1                              # saatin tersine dönen pistte dış yan sağdır
    uzak = p.en / 2 + CEP_EN_M / 2
    for yan in (dis * uzak, -dis * uzak):
        for i in range(int((p.boy / 2 - 4.0) / 0.5) + 1):
            s = p.boy - 4.0 - 0.5 * i
            if any(abs(p.fark(s, c)) < CEP_BOY_M / 2 + 1.0 for c in p.cizgiler):
                continue
            if any(abs(p.egri[int((s + d) % p.boy / p.adim) % p.n]) > 0.25 for d in (-2.0, -1.0, 0.0, 1.0, 2.0)):      # yarıçap 4 m'den dar
                continue
            uc = [p.nokta(s + d, yan * k) for d in (-CEP_BOY_M / 2, 0.0, CEP_BOY_M / 2) for k in (1.0, (uzak + CEP_EN_M / 2) / uzak)]
            if all(min(math.hypot(p.x[j] - x, p.y[j] - y) for j in range(p.n)) > p.en / 2 for x, y, _ in uc):
                return s, yan
    return None


class PitIsi:
    """Durum araç başına y["pit"] (Durak) ve y["devir"] ({"kim", "t", "kabul"} ya da None)."""
    _cep = (None, None)                                      # (pist_no, yer)

    def cep(self):
        if self.pist is None:
            return None
        if self._cep[0] is not self.pist:
            self._cep = (self.pist, cep_yeri(self.pist))
        return self._cep[1]

    def _pit_var(self):
        return self.ayar["tur"] == "sprint" and self.ayar["pit_durak"] > 0

    def _pit_kur(self):
        """Kalkışa geçerken."""
        if self._pit_var() and self.cep() is None:
            raise self.Hata("pist", "Bu pistte pit cebi için düz ve boş yer yok. Pit durağını kapat ya da pisti büyüt.")

    def _pitte(self, y):
        return bool(y.get("pit")) and y["pit"].evre != "disarida"

    def _cepte(self, a):
        c = self.cep()
        return bool(c) and a["s"] is not None and abs(self.pist.fark(c[0], a["s"])) <= CEP_BOY_M / 2 + CEP_PAY_M and abs(a["yan"] - c[1]) <= CEP_EN_M / 2 + CEP_PAY_M

    def _pit_saat(self, simdi):
        if self.durum not in ("yaris", "bitis") or not self._pit_var():
            return
        t = self.yaris_t(simdi)
        for kim, y in self.y.items():
            a = self.arac.get(kim)
            if not a or y["durum"] != "yarisiyor":
                self._devir_bitir(y)
                continue
            d = y.get("pit")
            if d is None:
                d = y["pit"] = Durak(self.ayar["pit_s"])
            once = d.evre
            if d.adim(t, self._cepte(a), a["v"]):
                kalan = self.ayar["pit_durak"] - d.sayi
                self._surucuye(a, "pit", "Pit durağı tamam, çıkabilirsin." if kalan <= 0 else f"Pit durağı tamam. {kalan} durağın daha var.")
            if d.evre != once:
                self.kirli = True
                if d.evre == "disarida":
                    self._devir_bitir(y)
            if y.get("devir") and simdi - y["devir"]["t"] > DEVIR_S:
                self._devir_bitir(y, "Sürücü değişimi zaman aşımına uğradı.", a)

    def _pit_bitti_mi(self, a, y):
        """Bitiş çizgisinde: zorunlu duraklar yapıldı mı. Yapılmadıysa yarış o araç için sürer."""
        eksik = self.ayar["pit_durak"] - (y["pit"].sayi if y.get("pit") else 0) if self._pit_var() else 0
        if eksik > 0:
            self._surucuye(a, "pit", f"Bitiş sayılmadı: {eksik} pit durağın eksik. Pit cebinde dur, sonra çizgiyi geç.")
        return eksik <= 0

    def _pit_tavan(self, y, taban, tavan):
        if not self._pitte(y):
            return tavan
        return 0.0 if y["pit"].evre == "dolum" or y.get("devir") else min(tavan, taban * PIT_TAVAN)

    def _pit_ozet(self, y):
        d = y.get("pit")
        if not self._pit_var() or not d:
            return None
        v = y.get("devir")
        return {"evre": d.evre, "kalan_s": round(d.kalan, 1), "yapilan": d.sayi, "gerek": self.ayar["pit_durak"], "devir": v and {"kim": v["kim"], "kabul": v["kabul"]}}

    def _pit_cizim(self):
        """Haritada cebin dört köşesi; pit durağı yoksa None."""
        c = self.cep() if self._pit_var() else None
        if not c:
            return None
        b, e = CEP_BOY_M / 2, CEP_EN_M / 2
        return [[round(q, 2) for q in self.pist.nokta(c[0] + s, c[1] + yan)[:2]] for s, yan in ((-b, -e), (b, -e), (b, e), (-b, e))]

    # ---- sürücü değişimi ----
    def _devir_bitir(self, y, metin=None, a=None):
        v, y["devir"] = y.get("devir"), None
        if v:
            self.kirli = True
            if metin and a:
                self._surucuye(a, "pit", metin)
            k = self.kisi.get(v["kim"])
            if metin and k and k["bag"] is not None:
                self._yolla(k["bag"], {"tip": "olay", "ad": "pit", "metin": metin, "sana": True})

    def i_pit_devret(self, b, d):
        """Eski sürücü: kumandayı bu kişiye vermek istiyorum."""
        k = self._kisi(b, "organizator", "surucu")
        a, y, h = self.arac.get(k["arac"]), self.y.get(k["arac"]), self.kisi.get(d.get("kim"))
        if self.durum not in ("yaris", "bitis") or not y or not self._pitte(y) or abs(a["v"]) > DURUYOR_MPS:
            raise self.Hata("evre", "Sürücü yalnız araç pit cebinde dururken değişir.")
        if not h or h is k or h["bag"] is None:
            raise self.Hata("yok", "Bu kişi şu anda bağlı değil.")
        if h["arac"]:
            raise self.Hata("dolu", f"{h['ad']} zaten bir araç sürüyor.")
        self._devir_bitir(y)
        y["devir"], self.kirli = {"kim": h["kimlik"], "t": self.saat(), "kabul": False}, True
        self._yolla(h["bag"], {"tip": "olay", "ad": "pit_devir", "metin": f"{k['ad']} kumandayı sana vermek istiyor: {a['ad']}.", "arac": a["kimlik"], "sana": True})
        self._komutlar()

    def i_pit_al(self, b, d):
        """Yeni sürücü kabul eder; aracın sahibinin izni yine sorulur (araca surucu_istegi)."""
        k = self._kisi(b)
        a = next((self.arac[kim] for kim, y in self.y.items() if y.get("devir") and y["devir"]["kim"] == k["kimlik"] and kim in self.arac), None)
        if not a or a["bag"] is None or k["arac"]:
            raise self.Hata("yok", "Bu değişim artık geçerli değil.")
        self.y[a["kimlik"]]["devir"].update(kabul=True, t=self.saat())
        self._istek_yolla(a, k, d)

    def i_pit_vazgec(self, b, d):
        """Eski ya da yeni sürücü vazgeçer."""
        k = self._kisi(b)
        for kim, y in self.y.items():
            if y.get("devir") and kim in self.arac and k["kimlik"] in (y["devir"]["kim"], self.arac[kim]["surucu"]):
                if self.arac[kim]["istek"] == y["devir"]["kim"]:
                    self.arac[kim]["istek"] = self.arac[kim]["istek_t"] = None
                self._devir_bitir(y, "Sürücü değişiminden vazgeçildi.", self.arac[kim])

    def _devir_onay(self, a, k):
        """Araç onayladı: araç hâlâ cepte duruyorsa eski sürücü iner. Dönüş: yeni sürücü binebilir mi."""
        y = self.y.get(a["kimlik"])
        if not y or not y.get("devir") or y["devir"]["kim"] != k["kimlik"]:
            return False
        if not self._pitte(y) or abs(a["v"]) > DURUYOR_MPS:
            self._devir_bitir(y, "Araç durmuyor, sürücü değişmedi.", a)
            return False
        eski = self.kisi.get(a["surucu"])
        y.setdefault("suruculer", [eski["ad"]] if eski else []).append(k["ad"])
        if eski:
            self._arac_birak(eski)
        a["surucu"], y["devir"] = None, None
        if k["rol"] == "seyirci":
            k["rol"] = "surucu"
        self._olay("pit", f"{a['ad']}: kumanda {k['ad']} kişisinde.", arac=a["kimlik"])
        return True
