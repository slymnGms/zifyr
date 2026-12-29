# -*- coding: utf-8 -*-
"""Dikiz aynasının gözü (../dikiz-ayna.md): arkada ne var, yaklaşıyor mu. YALNIZ BİLGİ VERİR: gaza, frene, direksiyona, asistana dokunmaz.

Kaynaklar takılıp çıkarılır; olmayanı ötekiler tamamlar:
  model    sinir ağı (araç, kişi, bisiklet, hayvan). Depoda model dosyası YOKTUR; dosya yoksa bu kaynak kapalıdır (nesne.py).
  isaret   arkadaki aracın üstündeki AprilTag (isaret.py, görevi "arac"). Aynı kimlik havadan haber veriyorsa hızı da bilinir.
  hareket  duran araçta kare farkı: "bir şey kımıldıyor", ne olduğunu bilmez.
  sensor   arka park sensörleri; yan aynası olan araçta yan sensörler de. Uzaklığı metre olarak yalnız bu kaynak söyler.
  dis      başka bir yazılımın verdiği kutular (benzetimde dünyanın kendisi).
Görüntüden metre çıkarılmaz: yaklaşma, kutunun büyüme hızından bulunur (1 / büyüme = varış süresi, uzaklık bilinmeden de doğrudur).

Tanıma ayrı süreçtedir (nesne.py, ön kamerayla ortak): takılır ya da çökerse öldürülüp açılır, sürüş döngüsü hiç beklemez. Kutular aynada göründüğü gibidir:
x soldan, y üstten, 0…1; ayna sağı aracın sağıdır.
Yan kameralar (yan_kamera.py) aynaların payını sırayla paylaşır: toplam kare sayısı artmaz. "ayna": kutunun hangi aynada olduğu (arka | sol | sag)."""
import logging
import math
import threading
import time

from nesne import HAREKET, ISARET, MODEL, TURLER, Ortak, ortusme

log = logging.getLogger("zifyr")
EN_COK = 3                               # aynada aynı anda en çok bu kadar kutu
UNUT_S, ESLES = 0.6, 0.25                # görünmeyen iz bu kadar yaşar; bu kadar örtüşen iki kutu aynı şeydir
YAK_ORAN, YAK_S = 0.10, 0.35             # kutu saniyede %10'dan çok büyüyor ve bu kadar sürdü: yaklaşıyor
HIZLI_VARIS_S = 2.0                      # bu süreden önce varacaksa hızlı
SENSOR_M, SENSOR_S = 0.06, 0.4           # sensörde bu sürede bu kadar kısalma yaklaşmadır
SENSOR_HIZLI = 0.8                       # m/sn
DURUYOR, DONUS = 0.03, 0.5               # m/sn, rad/sn
YAN = ("sol", "sag")
YAN_UNUT_S, YAN_YAK_S = 1.2, 0.9         # yan kameraya daha az kare düşer: iz daha uzun yaşar, büyüme iki kareden çok sürmeli
UNUT_EN = 2.8                            # kareler seyrekse iz en çok bu kadar yaşar
YAN_BOSTA_S = 10.0                       # araç bu kadardır duruyorsa yan kameralar tanıma için açık tutulmaz
YAN_DUVAR = 0.6                          # yan sensör: kendi hızımızın bu katından yavaş kısalma, yanına açıyla gidilen duvardır


# --- İz: aynı şeyin kareler boyunca kutusu ---------------------------------------
class Izler:
    def __init__(self, unut=UNUT_S, ilk=0):
        self.iz, self.no, self.unut = [], ilk, unut

    def ver(self, t, bul):
        """bul: [(tür, x, y, w, h, işaret no | None)]"""
        self.iz = [z for z in self.iz if t - z["t"] <= self.unut]
        bos = list(self.iz)
        kutular = []
        for q in sorted(bul, key=lambda q: (q[0] == "cisim", -q[3] * q[4])):      # ne olduğu bilinen kutu, aynı yerdeki "bir şey"in yerini alır
            if q[0] not in TURLER or not (q[3] > 0 and q[4] > 0):
                continue
            ayni = next((z for z in kutular if ortusme(q[1:5], z[1:5]) >= 0.4 or q[0] in (z[0], "cisim") and self._icinde(q, z)), None)
            if ayni is None:
                kutular.append(list(q))
            else:                                                    # işaret, onu taşıyan aracın kutusundadır: numarası o araca geçer
                ayni[5] = ayni[5] or q[5]
        for tur, x, y, w, h, isr in kutular:
            z = max(bos, key=lambda z: (isr is not None and isr == z["isaret"], ortusme((x, y, w, h), z["k"])), default=None)
            if z is None or not (isr is not None and isr == z["isaret"]) and ortusme((x, y, w, h), z["k"]) < ESLES:
                self.no += 1
                z = {"no": self.no, "k": (x, y, w, h), "t": t, "tur": tur, "b": 0.0, "yak": None, "isaret": isr, "ln": math.log(h)}
                self.iz.append(z)
                continue
            bos.remove(z)
            dt = t - z["t"]
            if dt <= 0:
                continue
            ln = z["ln"] + (math.log(h) - z["ln"]) * min(1.0, dt / 0.15)
            z["b"] += ((ln - z["ln"]) / dt - z["b"]) * min(1.0, dt / 0.35)      # büyüme hızı, 1/sn
            z.update(t=t, ln=ln, k=tuple(a + (b - a) * min(1.0, dt / 0.12) for a, b in zip(z["k"], (x, y, w, h))), isaret=isr or z["isaret"])
            if tur != "cisim":
                z["tur"] = tur
            z["yak"] = (z["yak"] or t) if z["b"] > YAK_ORAN else None

    @staticmethod
    def _icinde(q, z):
        p = 0.02
        return z[1] - p <= q[1] and z[2] - p <= q[2] and q[1] + q[3] <= z[1] + z[3] + p and q[2] + q[4] <= z[2] + z[4] + p


class Gozler:
    """Tanıma sürecinin tek kamerası gibi davranır: istek() sıradaki aynayı seçer, wait() onun karesini verir."""

    def __init__(self, kameralar):
        self.kam, self.ayna, self.i, self.eski = kameralar, "arka", 0, {}

    @property
    def gizli(self):
        return any(getattr(k, "gizli", False) for k in self.kam.values())

    def sec(self, sira):
        self.i += 1
        self.ayna = sira[self.i % len(sira)]

    @property
    def cekim_t(self):
        return getattr(self.kam.get(self.ayna), "cekim_t", None)

    def wait(self, timeout=1.0):
        ad = self.ayna
        f = self.kam[ad].wait(timeout)
        if f is self.eski.get(ad):                           # donmuş kamera son kareyi yeniden verir: araya öteki kamera girince Tanici anlayamaz
            return None
        self.eski[ad] = f
        return f


class ArkaGoz:
    def __init__(self, pilot, cfg, kamera, izleyen=lambda: True, saat=time.monotonic, komut=None, yan=None):
        """izleyen(): bağlı sürüş ekranı var mı (yoksa tanıma çalışmaz). komut: işçinin yerine geçen süreç (testler). yan: {"sol": kamera, "sag": kamera}."""
        self.p, self.saat, self.izleyen = pilot, saat, izleyen
        self.kameralar(kamera, yan)
        self.yan_tanima = True                               # benzetim kapatır: orada kutuları dünyanın kendisi verir
        self.kilit, self.dis, self.dis_t, self.gitti = threading.Lock(), None, -1e9, -1e9
        self.kare_t, self.ara = {}, {}                       # ayna başına son kare ve iki kare arası (yumuşatılmış, sn)
        self.izler = {"arka": Izler(), "sol": Izler(YAN_UNUT_S, 10000), "sag": Izler(YAN_UNUT_S, 20000)}      # numaralar aynalar arasında da tektir
        self.cevrili = bool(((cfg.get("konfor") or {}).get("cizgi") or {}).get("arka", {}).get("ayna"))      # kamera görüntüyü kendisi çeviriyor
        g = cfg["geometry"]
        self.dingil, self.aci = g["wheelbase_m"], math.radians(g["max_steer_deg"])
        self.gecmis, self.son, self.son_t = [], None, -1e9
        ortak = getattr(pilot, "nesne", None)                # aracın tek işçisi, ön kamerayla ortak; yoksa (testler) kendisininki
        self.ortak = ortak or Ortak(cfg, komut)
        self.neden, self.model = self.ortak.neden, self.ortak.model      # model yoksa işaret, hareket ve sensörler yine çalışır
        self.tanici = self.ortak.ekle(self.goz, self.istek, self.gordu, kendi=ortak is None)

    def kameralar(self, arka, yan=None):
        self.yanlar = tuple(y for y in YAN if (yan or {}).get(y))
        self.goz = Gozler({**({"arka": arka} if arka else {}), **{y: yan[y] for y in self.yanlar}})
        if hasattr(self, "tanici"):
            self.tanici.kamera = self.goz

    def _sira(self):
        """Bu karede hangi ayna: arka hep yarısını alır, dönerken öteki yarısı yalnız dönülen yanındır."""
        now, s = self.saat(), self.p.out_s
        if abs(self.p.v) >= DURUYOR:
            self.gitti = now
        yan = self.yanlar if self.yan_tanima and now - self.gitti < YAN_BOSTA_S else ()
        if abs(s) >= 0.35 and (y := "sol" if s < 0 else "sag") in yan:
            yan = (y,)
        return [a for y in yan for a in ((*(("arka",) if "arka" in self.goz.kam else ()), y))] or (["arka"] if "arka" in self.goz.kam else [])

    def istek(self):
        """Şu an ne aransın (0: hiç kare okunmaz)."""
        sira = self._sira() if self.izleyen() and not self.goz.gizli else []
        if not sira:
            return 0
        self.goz.sec(sira)
        if self.goz.ayna != "arka":
            return ISARET | (MODEL if self.model else 0)
        return ISARET | (MODEL if self.model else 0) | (HAREKET if abs(self.p.v) < DURUYOR and not self.model else 0)

    def gordu(self, t, bul):
        """İşçinin iş parçacığından. bul: ham karede kutular ya da None (kare yok)."""
        ayna = self.goz.ayna
        with self.kilit:
            if bul is not None:                              # yavaş işlemcide ve ön kamera da bakarken kare seyrekleşir: iz iki kare aralığı yaşasın
                ara = t - self.kare_t.get(ayna, -1e9)
                if 0 < ara < UNUT_EN:
                    e = self.ara.get(ayna)
                    self.ara[ayna] = ara if e is None else e + (ara - e) * 0.3
                    self.izler[ayna].unut = min(UNUT_EN, max(UNUT_S if ayna == "arka" else YAN_UNUT_S, 2.3 * self.ara[ayna]))
                self.kare_t[ayna] = t
            # duran top aynada bir şey söylemez
            self.izler[ayna].ver(t, [(q[0], q[1] if self.cevrili and ayna == "arka" else 1 - q[1] - q[3], q[2], q[3], q[4], q[5]) for q in bul or () if q[0] != "top"])

    def ver(self, bul, ayna="arka"):
        """Dış kaynak (benzetim dünyası): [[tür, x, y, w, h]], o aynada göründüğü gibi."""
        with self.kilit:
            self.dis, self.dis_t = True, self.saat()
            self.izler[ayna].ver(self.dis_t, [(*q[:5], None) for q in bul])

    # ---- sensör ----
    def _sensor(self, now, v, w):
        """Yan başına en yakın yankı: {yer: (d, yaklaşma m/sn)}. sol, sag: arka sensörler; ysol, ysag: yan sensörler (yan aynası olan yanda). Geri giderken ve dönerken yaklaşan aracın kendisidir: yaklaşma sayılmaz."""
        yan = {}
        for u in self.p.sonar.units.values():
            if u["g"] == "rear" and u["st"] == "ok" and u["d"] is not None:
                y = "sol" if u["r"] < 0 else "sag"
                yan[y] = min(yan.get(y, 9.0), u["d"])
            elif u["st"] == "ok" and u["d"] is not None and (y := {"left": "sol", "right": "sag"}.get(u["g"])) in self.yanlar:
                yan["y" + y] = min(yan.get("y" + y, 9.0), u["d"])
        if v < -DURUYOR or abs(w) > DONUS:
            self.gecmis = []
        self.gecmis = [q for q in self.gecmis if now - q[0] <= 0.8] + [(now, yan)]
        once = next((q for q in reversed(self.gecmis) if now - q[0] >= SENSOR_S - 1e-6), None)
        out = {}
        for y, d in yan.items():
            hiz = 0.0
            if once and y in once[1] and once[1][y] - d >= SENSOR_M:
                ara = [q[1].get(y) for q in self.gecmis if q[0] >= once[0]]
                if None not in ara and all(0.01 <= a - b <= 0.75 * (once[1][y] - d) for a, b in zip(ara, ara[1:])):      # köşe sıçraması değil, süren kısalma
                    hiz = (once[1][y] - d) / (now - once[0])
            out[y] = (d, hiz)
        return out

    # ---- özet ----
    def ozet(self):
        """Telemetriye girer. Hata olursa ayna sade kalır, sürüş etkilenmez."""
        now = self.saat()
        if now - self.son_t >= 0.1:
            try:
                self.son = self._ozet(now)
            except Exception:
                if self.son != {"n": []}:
                    log.warning("Arka göz hesabı durdu", exc_info=True)
                self.son = {"n": []}
            self.son_t = now
        return self.son

    def _ozet(self, now):
        v = self.p.v
        w = v * math.tan(self.p.out_s * self.aci) / self.dingil
        yan, geri = self._sensor(now, v, w), v < -DURUYOR
        haber = getattr(getattr(self.p, "saha", None), "haber", None)
        komsu = {q["isaret"]: q["v"] for q in list(haber.komsu.values())} if haber else {}
        with self.kilit:
            if self.goz.gizli:
                for q in self.izler.values():
                    q.iz = []
            iz = [{**z, "ayna": a} for a, q in self.izler.items() for z in q.iz if now - z["t"] <= q.unut]
        out, kullanilan = [], set()
        for z in iz:
            x, y, w_, h = z["k"]
            orta = x + w_ / 2
            yanda = z["ayna"] != "arka"
            yer = z["ayna"] if yanda else "sol" if orta < 0.38 else "sag" if orta > 0.62 else "arka"
            hiz = z["yak"] is not None and now - z["yak"] >= max(YAN_YAK_S if yanda else YAK_S if z["tur"] != "cisim" else 0.6, 1.4 * self.ara.get(z["ayna"], 0.0)) and not geri
            hizli = hiz and z["b"] > 1 / HIZLI_VARIS_S
            if z["isaret"] in komsu and not geri:                    # öbür araç hızını söylüyor
                fark = komsu[z["isaret"]] - max(0.0, v)
                hiz, hizli = hiz or fark > 0.3 and z["b"] > 0, hizli or fark > 1.5 and z["b"] > 0
            # Kutunun olduğu yandaki yankı onun uzaklığıdır; kutu yere yakın (görüntünün altına inmiş) olmalı, yoksa yankı öndeki başka şeydir
            bak = [s for s in (("y" + yer,) if yanda else (yer,) if yer != "arka" else ("sol", "sag")) if s in yan]
            d = min(((yan[s][0], s) for s in bak), default=None) if y + h > 0.55 else None
            if d:
                kullanilan |= set(bak)
                s = max(yan[k][1] for k in bak)
                s = 0 if yanda and s <= YAN_DUVAR * max(0.0, v) else s
                hiz, hizli = hiz or s > 0, hizli or s > SENSOR_HIZLI
            out.append({"no": z["no"], "tur": z["tur"], "yer": yer, "ayna": z["ayna"], "k": [round(q, 3) for q in (x, y, w_, h)], "yak": bool(hiz), "hizli": bool(hizli), "d": d and round(d[0], 1)})
        for s in ("ysol", "ysag", "sol", "sag"):                     # kameranın adını koyamadığı, ama sensörün yaklaştığını ölçtüğü şey
            d, hiz = yan.get(s, (0, 0.0))
            yanda, yer = s[0] == "y", s[-3:]
            if hiz > (YAN_DUVAR if yanda else 0.35) * max(0.0, v) and s not in kullanilan:      # yanından açıyla geçilen duvar da v·sin(açı) kadar yaklaşır: o söylenmez
                out.append({"no": {"sol": -1, "sag": -2, "ysol": -3, "ysag": -4}[s], "tur": "cisim", "yer": yer, "ayna": yer if yanda else "arka", "k": None, "yak": True, "hizli": hiz > SENSOR_HIZLI, "d": round(d, 1)})
        if len(out) > 1 and {q["no"] for q in out[-2:]} == {-1, -2}:      # iki yanda birden: tam arkada tek şey
            a, b = out[-2:]
            out[-2:] = [{**min(a, b, key=lambda q: q["d"]), "no": -1, "yer": "arka", "hizli": a["hizli"] or b["hizli"]}]
        for q in out:                                                # aynı şey hem ortada hem yanda görünür: bir kez, yan aynada söylenir
            if q["ayna"] == "arka" != q["yer"] and q["yak"] and (es := next((z for z in out if z["ayna"] == q["yer"] and z["yak"] and (z["tur"] == q["tur"] or "cisim" in (z["tur"], q["tur"]))), None)):
                q["yak"], es["hizli"], q["hizli"] = False, es["hizli"] or q["hizli"], False
        out.sort(key=lambda q: (not q["hizli"], not q["yak"], q["d"] is None, q["d"] or 0, -(q["k"][2] * q["k"][3] if q["k"] else 0)))
        dis = bool(self.dis and now - self.dis_t < 2)
        o = {"n": out[:EN_COK], "model": self.model or dis}
        if (self.neden or self.tanici.hata) and not dis:
            o["neden"] = self.neden or "Arka tanıma çalışmıyor"
        return o

    def kapat(self):
        self.tanici.close()


def kur(app, pilot, cfg, rear, yan=None):
    rear = rear if pilot.oz["dikiz_ayna"]["acik"] else None
    yan = yan if pilot.oz["yan_ayna"]["acik"] else None
    if rear is None and not yan:
        return None
    g = pilot.arka_goz = ArkaGoz(pilot, cfg, rear, izleyen=lambda: bool(app["clients"]), yan=yan)
    oku = pilot.telemetry
    pilot.telemetry = lambda: {**oku(), "arkaGoz": g.ozet()}

    async def kapat(app):
        g.kapat()
    app.on_cleanup.append(kapat)
    return g

