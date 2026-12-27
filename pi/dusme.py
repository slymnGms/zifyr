# -*- coding: utf-8 -*-
"""Düşme algılama: öne ve arkaya aşağı bakan birer mesafe sensörü, merdiven ya da masa kenarında o yöne gazı keser (../dusme-algilama.md).

config.json → opsiyon.dusme kapalıyken hiçbir şey yapmaz. Kurallar:
  * Yalnız azaltır: o yöndeki gazı keser, ileri giderken fren verir. Hiçbir durumda ters yöne sürmez; sürücü kendisi geri çekilir.
  * Yankı yok = boşluk sayılır (koyu ve parlak zeminde gereksiz durabilir, kenarda durmamasından iyidir).
  * Takılı ama ölçmüyorsa: en düşük hız modu sınırı ve güvenli hız, nedeni panelde yazar.
  * Kesilen yön, zemin yeniden görülüp gaz bırakılınca açılır.
  * Tam gaz hızı yüksek araçta geri gaz kesik kesik verilir (GeriDarbe): araç geri gidebilir, hızı yine güvenli hızı geçmez.
  * Kenardan önce durabilme sözü yalnız Garaj / Park hızında geçerlidir (guvenli_hiz). Daha hızlı modda yine keser ama geç kalabilir.

zifyr.py yalnız şunları çağırır: adim(now, pilot), sinir(...), uygula(...), kodlar(), eksik(), ozet()."""
import math

NOTR = 0.02                                 # Pilot'un nötr eşiği: bundan küçük gaz çıkışa gaz olarak gitmez, geri vitese hiç geçilmez
EN_AZ_GAZ = 0.0205                          # nötr eşiğinin hemen üstü: kesik gazın gücü
HIZLANMA_S = 0.15                           # en çabuk araç bu sürede hızlanır sayılır (benzetimde 0,45 sn); küçük olan daha temkinli
YONLER = {1: ("on", "F", "Ön"), -1: ("arka", "R", "Arka")}
KANAL = 4                                   # PARK_DIST'in boş 5. yuvası
KOD = {1: "C-081", -1: "C-082"}
VARSAYILAN = {
    # Yerleşim (takınca ölç): sensörün yerden yüksekliği ve düşeyden dışa eğimi; yakın aksın ne kadar dışında durduğu
    "yukseklik_m": 0.060, "egim_deg": 30.0, "on_aks_m": 0.100, "arka_aks_m": 0.070,
    "koni_yari_deg": 12.5,                  # sensörün yarı görüş açısı: kenarı ancak koninin YAKIN yanı geçince görür sayılır
    "esik_m": 0.050,                        # zemin bu kadar alçalırsa boşluk
    # Aks kenara bu kadar kala durmuş olmalı. Önde fren beklenenin dörtte biri çıksa bile benzetimde 4,8 cm kalır; arkada fren yoktur,
    # daha büyük pay hızlı aracın geri vitesini kapatır (../dusme-algilama.md)
    "on_pay_m": 0.050, "arka_pay_m": 0.020,
    "birak_s": 0.3,                         # zemin bu süre kesintisiz görülünce engel kalkar
}


def ayarla(cfg):
    c = {**VARSAYILAN, **{k: v for k, v in (cfg.get("dusme") or {}).items() if not k.startswith("_")}}
    if set(c) != set(VARSAYILAN) or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 for v in c.values()):
        raise ValueError("config.json → dusme: yalnız " + ", ".join(VARSAYILAN) + " (sıfırdan büyük sayı)")
    if c["egim_deg"] - c["koni_yari_deg"] < 0 or c["egim_deg"] + c["koni_yari_deg"] > 60:
        raise ValueError("config.json → dusme: egim_deg koniyle birlikte 0 ile 60 derece arasında kalmalı")
    return c


def gorus_m(c, yon):
    """Kenar algılandığında yakın aksın kenara en kısa uzaklığı (m), pay düşülmüş."""
    ileri = c["yukseklik_m"] * math.tan(math.radians(c["egim_deg"] - c["koni_yari_deg"]))
    return max(0.0, c["on_aks_m" if yon > 0 else "arka_aks_m"] + ileri - c["on_pay_m" if yon > 0 else "arka_pay_m"])


def guvenli_hiz(c, yon, tepki_s, ivme):
    """v·t + v²/2a = görüş → kenardan önce durabilen en yüksek hız (m/sn)."""
    return ivme * (-tepki_s + math.sqrt(tepki_s ** 2 + 2 * gorus_m(c, yon) / ivme))


def esik_okuma(c):
    """Sensörün eğik okumasında boşluk sınırı (m)."""
    return (c["yukseklik_m"] + c["esik_m"]) / math.cos(math.radians(c["egim_deg"]))


class GeriDarbe:
    """Tam gaz hızı yüksek araçta kenar sınırı nötr eşiğinin altında kalır (13,2 m/sn'de 0,018) ve araç geri hiç gidemezdi. Burada en
    küçük gaz kesik kesik verilir. Aç-kapa kararı aracın olabilecek EN YÜKSEK hızına bakar: gaz varken HIZLANMA_S ile en küçük gazın
    son hızına koşar, gaz yokken yalnız ölçülen (ya da güvenli varsayılan) yavaşlamayla düşer. Bu üst sınır güvenli hızı geçmeyeceği
    için gerçek hız da geçmez; sınırın kendisi değişmez. Teker sayacı daha yüksek hız görürse o geçerlidir."""

    def __init__(self):
        self.v, self.gaz, self._t = 0.0, False, None

    def _ilerlet(self, v, gaz, son_hiz, ivme, dt):
        if gaz:
            return max(v, son_hiz + (v - son_hiz) * math.exp(-dt / HIZLANMA_S))
        return max(0.0, v - ivme * dt)

    def adim(self, now, istek, olculen, guvenli, vf, ivme):
        """istek: sürücü ve öbür sınırlar geri gaz istiyor mu. Dönüş: bu turda gaz verilsin mi."""
        dt = 0.0 if self._t is None else max(0.0, now - self._t)
        self._t, son = now, EN_AZ_GAZ * vf
        self.v = max(self._ilerlet(self.v, self.gaz, son, ivme, dt), olculen)
        # Karar en az bir çevrim (20 ms) geçerli kalır; çevrim aksarsa diye iki çevrim ileriye bakılır
        self.gaz = bool(istek) and self._ilerlet(self.v, True, son, ivme, 0.04) <= guvenli
        return self.gaz


class Dusme:
    def __init__(self, cfg):
        self.acik = bool(cfg["opsiyon"].get("dusme"))
        self.c = ayarla(cfg)
        self.esik = esik_okuma(self.c)
        self.durum = {1: "yok", -1: "yok"}       # zemin | bosluk | yok (ölçmüyor)
        self.okuma = {1: None, -1: None}
        self.kesik = {1: False, -1: False}
        self._zemin_t = {1: None, -1: None}
        self._t0 = None
        self.darbe = GeriDarbe()
        self.kesikli = False                     # geri gaz şu an kesik kesik veriliyor (kenar sınırı nötr eşiğinin altında)

    def adim(self, now, pilot):
        if not self.acik:
            return
        self._t0 = now if self._t0 is None else self._t0
        kaynak = pilot.zones.park_snapshot(now) if pilot.zones else {}
        for yon, (_ad, bolge, yazi) in YONLER.items():
            ham = (kaynak.get(bolge) or {}).get("raw")
            st, d = self._coz(None if ham is None else ham[KANAL])
            self.durum[yon], self.okuma[yon] = st, d
            if st == "bosluk":
                self._zemin_t[yon] = None
                if not self.kesik[yon]:
                    self.kesik[yon] = True
                    pilot.notice = (f"{yazi} tarafta zemin yok, araç durduruldu", now)
            elif st == "zemin":
                self._zemin_t[yon] = now if self._zemin_t[yon] is None else self._zemin_t[yon]
                t = pilot.inp["t"] * yon
                if self.kesik[yon] and t <= 0.05 and now - self._zemin_t[yon] >= self.c["birak_s"]:
                    self.kesik[yon] = False
            else:
                self._zemin_t[yon] = None        # ölçüm yok: kesikse kesik kalır, değilse hız düşer

    def _coz(self, ham):
        """PARK_DIST yuvası (2 mm adım) → (durum, okuma m)."""
        if ham is None or ham in (1019, 1020, 1023):          # veri yok, takılı değil, ölçülmedi, arıza
            return "yok", None
        if ham == 1021:                                       # çok yakın: zemin var
            return "zemin", 0.0
        if ham > 1000:                                        # yankı yok
            return "bosluk", None
        d = ham * 0.002
        return ("bosluk" if d > self.esik else "zemin"), round(d, 3)

    def hiz(self, yon, pilot):
        a = pilot.pa.a
        ivme = min(a["esc_brake_mps2"], a["firm_mps2"]) if yon > 0 else a["coast_mps2"]
        return guvenli_hiz(self.c, yon, a["react_s"], ivme)

    def _kor(self, yon):
        return self.durum[yon] == "yok"

    def sinir(self, limit, rev, pilot):
        """Gaz tavanları. En yavaş modda, Park'ta ve sensör ölçmezken hız, kenarda durabilecek kadardır. Geri her zaman öyledir."""
        if not self.acik:
            return limit, rev
        vf, garaj = pilot.cfg["geometry"]["v_full_mps"], pilot.cfg["modes"][0]["limit"]
        if self._kor(1) or pilot.mode_i == 0 or pilot.park:
            limit = min(limit, garaj, self.hiz(1, pilot) / vf)
        tavan = self.hiz(-1, pilot) / vf
        self.kesikli = tavan < EN_AZ_GAZ
        return limit, min(rev, garaj, max(tavan, EN_AZ_GAZ))     # kesikliyken hızı uygula() tutar

    def geri_tavan(self, rev, pilot):
        """Geri gidişte KESİNTİSİZ verilebilecek en yüksek gaz (geri_iz.py): kesik gaz sayılmaz."""
        if not self.acik:
            return rev
        return min(rev, pilot.cfg["modes"][0]["limit"], self.hiz(-1, pilot) / pilot.cfg["geometry"]["v_full_mps"])

    def _kesik_gaz(self, out, pilot, now):
        geri = not pilot.esc_fwd
        # Vites beklerken (0,15 sn) çıkış Pilot'ta sıfırdır; geçtiği çevrimde gaz gitmiş olur, o yüzden istek baştan gaz sayılır
        ver = self.darbe.adim(now, out < -NOTR, max(0.0, -pilot.v) if geri else 0.0, self.hiz(-1, pilot), pilot.cfg["geometry"]["v_full_mps"],
                              pilot.pa.a["coast_mps2"])
        return 0.0 if geri and out < -NOTR and not ver else out

    def uygula(self, out, pilot, now=None):
        """Son söz: kesik yöne gaz gitmez. Araç o yöne hâlâ ilerliyorsa ileri giderken ESC freni; geri giderken yalnız gaz kesilir."""
        if not self.acik:
            return out
        if self.kesik[1]:
            if pilot.v > 0.05 and pilot.esc_fwd:
                a = pilot.pa.a
                out = min(out, -min(1.0, a["firm_mps2"] / a["esc_brake_mps2"]))
            else:
                out = min(out, 0.0)
        if self.kesik[-1] and not (pilot.esc_fwd and pilot.v > 0.05):    # ileri giderken eksi gaz frendir, kesilmez
            out = max(out, 0.0)
        if self.kesikli and now is not None:
            out = self._kesik_gaz(out, pilot, now)
        return out

    # ---- panel ----
    def neden(self, pilot):
        """Gazı düşük tutan ya da kesen neden (metin) ya da None."""
        if not self.acik:
            return None
        if self.kesik[1] and self.kesik[-1]:
            return "altında zemin yok"
        if self.kesik[1]:
            return "önde zemin yok, geri çekil"
        if self.kesik[-1]:
            return "arkada zemin yok, ileri git"
        kor = [YONLER[y][2].lower() for y in (1, -1) if self._kor(y)]
        return f"{' ve '.join(kor)} düşme sensörü ölçmüyor" if kor else None

    def kodlar(self, now):
        """Kart yaşıyor ama sensör ölçmüyorsa kod. Kart hiç yoksa onun kendi kodu yeter."""
        if not self.acik or self._t0 is None or now - self._t0 < 3.0:
            return []
        return [KOD[y] for y in (1, -1) if self._kor(y)]

    def ozet(self, pilot):
        if not self.acik:
            return None
        return {**{ad: {"st": self.durum[y], "d": self.okuma[y], "kesik": self.kesik[y], "v": round(self.hiz(y, pilot), 2)}
                for y, (ad, _b, _yazi) in YONLER.items()}, "neden": self.neden(pilot), "tam": pilot.mode_i == 0 or pilot.park}
