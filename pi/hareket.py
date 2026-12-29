# -*- coding: utf-8 -*-
"""Zifyr hareket algılama: jiroskop + ivmeölçer + teker hızından devrilme, çarpma, patinaj, savrulma, eğim, park alarmı.

Eksenler (IMU, elektrik/kartlar.md): x burna, y sola, z yukarı. ax…az g (dururken z = +1), gx…gz °/sn; gz + = sola dönüş.
Direksiyonda ve delta'da + = sağ (zifyr.py ile aynı).

Güvenlik kuralı: bu modül gazı yalnız AZALTIR (gaz() çıkışı girişten büyük olamaz, işareti değişmez). Motoru kesen iki karar
vardır, ikisi de süre + histerezis ister ve gaz kolu bırakılmadan açılmaz:
  devrilme  eğim > ac_derece, sure_s boyunca  → araç düzelip (< kapa_derece) duz_s durunca + kol ortada
  çarpma    hız değişimi ≥ kes_mps            → en az bekle_s sonra + kol ortada
Direksiyona karışan tek özellik düz gitme desteğidir: varsayılan kapalı, en çok ± GUC_TAVAN."""
import collections
import math

G = 9.81
GUC_TAVAN = 0.20                 # düz gitme desteğinin direksiyondaki kesin üst sınırı (config bunu aşamaz)

VARSAYILAN = {
    # ac / kapa: devrilme histerezisi. 1:8 GT'nin durağan devrilme açısı ≈ 60–70° (iz 265 mm, ağırlık merkezi tahmini 5–7 cm)
    "devrilme": {"ac_derece": 60.0, "kapa_derece": 35.0, "sure_s": 0.25, "duz_s": 1.0},
    # 80 ms içinde yatay hız değişimi ≥ dv_mps VE tepe ≥ tepe_g: çarpma. Tam fren 80 ms'de ≈ 0,7 m/sn, tepe ≈ 1 g: geçmez.
    "carpma": {"dv_mps": 1.1, "tepe_g": 2.0, "kes_mps": 1.4, "bekle_s": 0.8},
    "patinaj": {"fark_mps": 0.8, "oran": 0.3, "sure_s": 0.15},
    "savrulma": {"fark_dps": 60.0, "oran": 0.35, "sure_s": 0.15, "en_az_mps": 1.0},
    "egim": {"yokus_ac": 20.0, "yokus_kapa": 16.0, "yan_ac": 25.0, "yan_kapa": 20.0, "sure_s": 0.4, "kayma_derece": 4.0},
    # kazanc: çevrim kazancı (hıza göre ölçeklenir; 1,5 beklenmeyen dönüşün ≈ %60'ını giderir); suzgec_s ile birlikte gecikmeye
    # payı belirler (0,12 sn servo gecikmesinde ≈ 2,5 kat pay). guc: en çok düzeltme (tam direksiyon = 1); hiz: saniyede en çok değişim
    "duz_gitme": {"acik": False, "kazanc": 1.5, "suzgec_s": 0.25, "guc": 0.12, "hiz": 1.5, "en_az_mps": 0.8},
    "park_alarmi": {"acik": False, "kur_s": 5.0, "egim_derece": 8.0, "egim_s": 0.4, "donus_dps": 15.0, "donus_s": 0.3, "ara_s": 10.0},
}


class Sure:
    """Koşul kesintisiz `s` saniye doğruysa True: tek örneklik gürültü karar verdiremez."""

    def __init__(self):
        self.t = 0.0

    def __call__(self, kosul, dt, s):
        self.t = self.t + dt if kosul else 0.0
        return self.t >= s - 1e-9


class Mandal:
    """Aç / kapa eşikleri ayrı, süreli anahtar."""

    def __init__(self):
        self.on, self._ac, self._kapa = False, Sure(), Sure()

    def adim(self, ac, kapa, dt, ac_s, kapa_s):
        """Dönüş: değiştiyse yeni durum, değişmediyse None."""
        if not self.on and self._ac(ac, dt, ac_s):
            self.on, self._ac.t = True, 0.0
            return True
        if self.on and self._kapa(kapa, dt, kapa_s):
            self.on, self._kapa.t = False, 0.0
            return False
        return None


class Hareket:
    def __init__(self, ayar, dingil_m, yayinla, ts=0.01, araba=True, maks_rad=math.radians(24)):
        """ayar: VARSAYILAN biçiminde; yayinla(ad, siddet, evre=…, t=…, **ek); ts: IMU örnek aralığı (kart 0,01, USB kutu 0,05);
        araba: direksiyon var mı (tank yapısında savrulma ölçülemez)."""
        self.a, self.L, self.yayinla, self.ts, self.araba, self.maks = ayar, dingil_m, yayinla, ts, araba, maks_rad
        self.duz_gitme = bool(ayar["duz_gitme"]["acik"])
        self.park_alarmi = bool(ayar["park_alarmi"]["acik"])
        self.t = None                                    # son örneğin zamanı
        self.kesik = {}                                  # {"devrilme" | "carpma": kesildiği an}
        self._sifirla()
        self.v = self.vb = self.vdot = 0.0               # teker hızı, kestirilen gövde hızı (m/sn, işaretli), türevi
        self.delta = self.bek = 0.0                      # süzülmüş direksiyon açısı (rad), beklenen dönüş (rad/sn, + sol)
        self.kol = self.bz = 0.0
        self.bx = self.by = 0.0                          # yatma ve yunuslama jiroskopunun kalan sıfırı (rad/sn)
        self._sakin, self._kipirtisiz = None, 0.0        # ivme ve dönüşün hızlı, yavaş ortalaması; ne zamandır sabit
        self.motor = False                               # çıkışta gaz var: teker darbesi gelmese de araç yola çıkmış olabilir
        self.donus = 0.0                                 # tüketilmemiş dönüş (rad, + sol): konum kestirimi alır
        self.donus_top = 0.0                             # açılıştan beri toplam dönüş: yarış konumu farkını okur (yaris_bag.py)
        self.ek = self._hata = 0.0                       # düz gitme desteğinin son düzeltmesi
        self.tepe = {"yan": 0.0, "boy": 0.0}
        self.hareketli_s = 0.0
        self._duran = self._gazsiz = 0.0                 # araç ne zamandır kıpırtısız; ne zamandır üstelik gaz da yok
        self._park, self._nobet_t, self._ref, self._sus = False, 0.0, None, 0.0
        self._n = [Sure(), Sure(), Sure()]
        self.kuruldu = self.sifir_tamam = False          # sifir_tamam: jiroskop sıfırı dururken en az bir kez oturdu
        self._durus = 0.0

    def _sifirla(self):
        self.u = None                                    # gövde ekseninde "yukarı" birim vektörü
        self.alp, self.az_yav = None, 1.0
        self.wz_yav = self._pat = self._yas = 0.0
        self.pen = collections.deque()                   # çarpma penceresi: (dt, hx, hy)
        self.vurus = None
        self._sus_carpma = 0.0
        self.g_yan = self.g_boy = self.wz = 0.0
        self.wlp = [0.0, 0.0, 0.0]
        self.m = {k: Mandal() for k in ("devrilme", "patinaj", "savrulma", "dik_yokus", "yan_egim", "yokusta_kayma")}

    # ---- girişler ----
    def durum(self, dt, v, delta, kol, park, gaz=0.0):
        """Pilot'un her çevriminde: v teker hızı (m/sn, işaretli), delta direksiyon açısı (rad, + sağ), kol gaz kolu, park: araç kapalı / kilitli,
        gaz: motora giden son çıkış."""
        ham = max(-1.5 * G, min(1.5 * G, (v - self.v) / max(dt, 1e-3)))
        self.vdot += (ham - self.vdot) * min(1.0, dt / 0.2)
        self.v, self.kol, self._park, self.motor = v, kol, park, abs(gaz) > 0.02 or abs(kol) > 0.05
        self.delta += (delta - self.delta) * min(1.0, dt / 0.12)      # servo + lastik gecikmesi

    def ornek(self, t, s):
        """Bir IMU örneği. t: geldiği an; USB örnekleri toplu gelebilir, bu yüzden dt örnek aralığına yaslanır."""
        ara = None if self.t is None else t - self.t
        if ara is None or ara > 0.25 or ara < -0.25:
            self._sifirla()
            self.t, dt = t, self.ts
        else:
            dt = max(0.2 * self.ts, self.ts + 0.1 * (ara - self.ts))
            self.t += dt
        ax, ay, az = s["ax"], s["ay"], s["az"]
        wx, wy, wz = (math.radians(s.get(k) or 0.0) for k in ("gx", "gy", "gz"))
        self._jiro_sifir(dt, wz, ax, ay, az)
        wz -= self.bz
        self._egim_sifir(dt, wx, wy, ax, ay, az)
        wx, wy = wx - self.bx, wy - self.by
        self.wz = wz
        self.donus += wz * dt
        self.donus_top += wz * dt
        self._egim(dt, ax, ay, az, wx, wy, wz)
        ux, uy, uz = self.u
        hx, hy = ax - ux, ay - uy                        # yerçekimi çıkmış yatay ivme (g)
        k = min(1.0, dt / 0.08)
        self.g_boy += (hx - self.g_boy) * k
        self.g_yan += (hy - self.g_yan) * k
        if not self.kesik:                               # 1,5 g üstü lastikten gelmez (darbe): sürüş rekoru sayılmaz
            for ad, g in (("yan", self.g_yan), ("boy", self.g_boy)):
                if abs(g) < 1.5 and self.vurus is None:
                    self.tepe[ad] = max(self.tepe[ad], abs(g))
        self._devrilme(dt)
        self._carpma(dt, hx, hy, self.vdot / G, self.vb * wz / G)
        self._kayma(dt, hx, wz)
        self._yokus(dt)
        self._nobet(dt, wx, wy, wz)

    def _jiro_sifir(self, dt, wz, ax, ay, az):
        """Araç kesin dururken jiroskop sıfırı yavaşça düzeltilir (sıcaklıkla kayar). Pi'nin açılış sıfırı hareketliyken alınmış olabilir.
        Teker hızı ilk iki darbeye (≈ 9 cm) kadar 0 okunur: gaz verildiği anda öğrenme durur, yoksa yavaş dönerek kalkışın dönüşü sıfıra yazılır."""
        self.wz_yav += (wz - self.wz_yav) * min(1.0, dt / 0.3)
        sakin = abs(self.v) < 0.02 and abs(math.sqrt(ax * ax + ay * ay + az * az) - 1) < 0.15 and abs(self.wz_yav - self.bz) < math.radians(4)
        self._duran = self._duran + dt if sakin else 0.0
        self._gazsiz = self._gazsiz + dt if sakin and not self.motor else 0.0
        if self._gazsiz > 1.0:
            self.bz += (wz - self.bz) * dt / 2.0
            self.sifir_tamam = self.sifir_tamam or self._gazsiz > 5.0

    def _egim_sifir(self, dt, wx, wy, ax, ay, az):
        """Açılış sıfırı araç yere bırakılırken alınmışsa düz zemin hep yokuş görünür (2,8°/sn kalan sıfır 5,5° eder). Araç dururken, gaz yokken ve
        ivmenin yönü hiç değişmezken okunan dönüş sıfırdır. Elle yavaşça eğilen araçta ivme döner: öğrenilmez. En çok 5°/sn."""
        q = (ax, ay, az, wx, wy)
        if self._sakin is None:
            self._sakin = q, q
        h, y = self._sakin = tuple(tuple(o + (x - o) * min(1.0, dt / T) for o, x in zip(e, q)) for e, T in zip(self._sakin, (0.3, 2.0)))      # gürültü 0,3 sn'de süzülür
        sabit = self._gazsiz > 1.0 and math.dist(h[:3], y[:3]) < 0.02 and math.dist(h[3:], y[3:]) < math.radians(1) and max(abs(h[3] - self.bx), abs(h[4] - self.by)) < math.radians(6)
        self._kipirtisiz = self._kipirtisiz + dt if sabit else 0.0
        if self._kipirtisiz > 1.0:
            m, k = math.radians(5), dt / 2.0
            self.bx = max(-m, min(m, self.bx + (h[3] - self.bx) * k))
            self.by = max(-m, min(m, self.by + (h[4] - self.by) * k))

    def _egim(self, dt, ax, ay, az, wx, wy, wz):
        """Yukarı vektörü jiroskopla döner, ivmeölçerle yavaşça düzelir. İvmeden viraj (v·ω) ve hızlanma çıkarılır; kalan 1 g
        değilse (zıplama, patinaj, çarpma) o örneğe güvenilmez. Böylece 1 g'lik uzun viraj "45° yatma" sayılmaz."""
        self.az_yav += (az - self.az_yav) * min(1.0, dt / 0.15)
        c = (ax - (0.0 if self.m["patinaj"].on else self.vdot / G), ay - self.vb * wz / G, az)
        k = min(1.0, dt / 0.06)
        self.alp = c if self.alp is None else tuple(o + (y - o) * k for o, y in zip(self.alp, c))
        if self.u is None:
            n = math.sqrt(ax * ax + ay * ay + az * az) or 1.0
            self.u = (ax / n, ay / n, az / n) if n > 0.3 else (0.0, 0.0, 1.0)
        ux, uy, uz = self.u
        ux, uy, uz = ux + (uy * wz - uz * wy) * dt, uy + (uz * wx - ux * wz) * dt, uz + (ux * wy - uy * wx) * dt
        n = math.sqrt(sum(x * x for x in self.alp)) or 1.0
        guven = max(0.0, 1 - abs(n - 1) / 0.25) * (0.1 if self.m["patinaj"].on or self.m["savrulma"].on else 1.0)
        self._yas += dt                                  # ilk 1 sn hızlı otur: ilk örnek hareketliyken alınmış olabilir
        k = guven * dt / (0.3 if self._yas < 1 else 2.0)                         # hall gecikince hızlanma payı şaşar: kısa sürede jiroskopa yaslan
        ux, uy, uz = (o + (y / n - o) * k for o, y in zip((ux, uy, uz), self.alp))
        n = math.sqrt(ux * ux + uy * uy + uz * uz) or 1.0
        self.u = (ux / n, uy / n, uz / n)

    # ---- açılar (derece) ----
    @property
    def egim(self):
        """Düşeyden toplam sapma: 0 düz, 90 yan, 180 ters."""
        return 0.0 if self.u is None else math.degrees(math.acos(max(-1.0, min(1.0, self.u[2]))))

    @property
    def yokus(self):
        """+ burun yukarı."""
        return 0.0 if self.u is None else math.degrees(math.asin(max(-1.0, min(1.0, self.u[0]))))

    @property
    def yan(self):
        """+ sağa yatık (sağ taraf aşağıda)."""
        return 0.0 if self.u is None else math.degrees(math.atan2(self.u[1], self.u[2]))

    # ---- kararlar ----
    def _gecis(self, ad, ac, kapa, dt, ac_s, kapa_s, siddet, **ek):
        d = self.m[ad].adim(ac, kapa, dt, ac_s, kapa_s)
        if d is not None:
            self.yayinla(ad, siddet, evre="basladi" if d else "bitti", t=self.t, **ek)
        return d

    def _devrilme(self, dt):
        a, e = self.a["devrilme"], self.egim
        ters = self.az_yav < -0.5                        # jiroskop kestirimi şaşsa bile: yerçekimi tavandan geliyor
        d = self._gecis("devrilme", e > a["ac_derece"] or ters, e < a["kapa_derece"] and not ters, dt, a["sure_s"], a["duz_s"],
                        max(e, 120.0 if ters else 0.0) / 180, egim_derece=round(e))
        if d:
            self.kesik["devrilme"] = self.t

    def _carpma(self, dt, hx, hy, hizlanma, viraj):
        """hizlanma, viraj: tekerin ve jiroskopun açıkladığı ivme (g). Darbe sayılan, hem ham ivmede hem açıklanan kısım çıkınca kalandır:
        slalomda yan ivme 0,1 sn'de + 1 g'den − 1 g'ye geçer, sert frende boy ivme − 1 g'dir; ikisi de tek başına darbeye benzer."""
        a = self.a["carpma"]
        kalan = lambda h, c: 0.0 if h * (h - c) <= 0 else min(h, h - c, key=abs)      # noqa: E731
        self.pen.append((dt, kalan(hx, hizlanma), kalan(hy, viraj)))
        top = sum(p[0] for p in self.pen)
        while len(self.pen) > 1 and top - self.pen[0][0] >= 0.08 - 1e-9:
            top -= self.pen.popleft()[0]
        dx, dy = (G * sum(p[0] * p[i] for p in self.pen) for i in (1, 2))
        dv, tepe = math.hypot(dx, dy), max(math.hypot(p[1], p[2]) for p in self.pen)
        self._sus_carpma = max(0.0, self._sus_carpma - dt)
        if self.vurus is None:
            if dv >= a["dv_mps"] and tepe >= a["tepe_g"] and not self._sus_carpma:
                self.vurus = [0.05, dv, tepe, dx, dy]    # 50 ms daha izle: tepe değer yayınlansın
            return
        q = self.vurus
        q[0] -= dt
        if dv > q[1]:
            q[1], q[3], q[4] = dv, dx, dy
        q[2] = max(q[2], tepe)
        if q[1] >= a["kes_mps"] and "carpma" not in self.kesik:
            self.kesik["carpma"] = self.t                # kesme beklemez
        if q[0] <= 0:
            yon = ("on" if q[3] < 0 else "arka") if abs(q[3]) >= abs(q[4]) else ("sag" if q[4] > 0 else "sol")
            self.yayinla("carpma", q[1] / 3, t=self.t, yon=yon, hiz_degisimi_mps=round(q[1], 1), tepe_g=round(q[2], 1),
                         tepe_kirpik=q[2] > 3.8, gaz_kesildi="carpma" in self.kesik)
            self.vurus, self._sus_carpma = None, 1.0

    def _kayma(self, dt, hx, wz):
        v, p, s = self.v, self.a["patinaj"], self.a["savrulma"]
        # Gövde hızı: ivmeyle ilerler, tekere yaslanır; patinajda tekere güven azalır
        self.vb += hx * G * dt
        on = self.m["patinaj"].on
        self._pat = self._pat + dt if on else 0.0
        self.vb += (v - self.vb) * min(1.0, dt / (1.5 if on and self._pat < 2 else 0.4))      # 2 sn'den uzunsa tekere geri dön
        if on:                                           # patinajda gövde hızı 0 ile teker hızı arasındadır: sapma birikmesin
            self.vb = max(min(0.0, v), min(max(0.0, v), self.vb))
        if abs(v) < 0.02 and self._duran > 0.5:
            self.vb = 0.0
        fark = (v - self.vb) * (1 if v >= 0 else -1)
        esik = max(p["fark_mps"], p["oran"] * abs(self.vb))
        self._gecis("patinaj", fark > esik, fark < 0.5 * esik, dt, p["sure_s"], 0.2, fark / 3, fark_mps=round(fark, 1))
        # Beklenen dönüş: bisiklet modeli, hafif önden kayma payı, lastik sınırı ≈ 1,1 g
        vg = self.vb if self.m["patinaj"].on else v
        r = -vg * math.tan(self.delta) / self.L / (1 + (vg / 6.0) ** 2)
        if abs(vg) > 0.3:
            tavan = 1.1 * G / abs(vg)
            r = max(-tavan, min(tavan, r))
        self.bek = r
        fazla = math.degrees(abs(wz) - abs(r) if wz * r >= 0 else abs(wz - r))
        esik = s["fark_dps"] + s["oran"] * math.degrees(abs(r))
        if self.araba:
            self._gecis("savrulma", fazla > esik and abs(v) > s["en_az_mps"], fazla < 0.5 * esik, dt, s["sure_s"], 0.25,
                        fazla / 300, fazla_dps=round(fazla), yon="sol" if wz > 0 else "sag")

    def _yokus(self, dt):
        a, e, y = self.a["egim"], abs(self.yokus), abs(self.yan)
        devrik = self.m["devrilme"].on
        self._gecis("dik_yokus", e > a["yokus_ac"] and not devrik, e < a["yokus_kapa"] or devrik, dt, a["sure_s"], a["sure_s"],
                    e / 45, derece=round(self.yokus))
        self._gecis("yan_egim", y > a["yan_ac"] and not devrik, y < a["yan_kapa"] or devrik, dt, a["sure_s"], a["sure_s"],
                    y / 60, derece=round(self.yan))
        # Yokuşta kayma: araç durmuştu, gaz bırakık, teker yine de dönmeye başladı. Yalnız uyarı: ESC dururken tutamaz (konum-ve-hareket.md)
        bos, v = abs(self.kol) < 0.05, abs(self.v)
        self._durus = self._durus + dt if v < 0.02 else self._durus if self._durus >= 0.3 and bos else 0.0
        self._gecis("yokusta_kayma", bos and v > 0.03 and self._durus >= 0.3 and e > a["kayma_derece"] and not devrik,
                    not bos or v < 0.02, dt, 0.05, 0.5, e / 45, derece=round(self.yokus))

    def _nobet(self, dt, wx, wy, wz):
        """Park alarmı: araç kapalı / kilitli ve kur_s kıpırdamadıysa kurulur. Tek darbe (kapı çarpması, rüzgâr) süreyi doldurmaz."""
        a = self.a["park_alarmi"]
        k = min(1.0, dt / 0.1)
        self.wlp = [o + (math.degrees(y) - o) * k for o, y in zip(self.wlp, (wx, wy, wz))]
        if not (self.park_alarmi and self._park):
            self.kuruldu, self._nobet_t, self._ref = False, 0.0, None
            return
        don = math.sqrt(sum(x * x for x in self.wlp))
        if not self.kuruldu:
            self._nobet_t = self._nobet_t + dt if don < 5 and abs(self.v) < 0.02 else 0.0
            if self._nobet_t >= a["kur_s"]:
                self.kuruldu, self._ref, self._sus = True, self.u, 0.0
            return
        self._sus = max(0.0, self._sus - dt)
        aci = math.degrees(math.acos(max(-1.0, min(1.0, sum(p * q for p, q in zip(self.u, self._ref))))))
        e, d, t = (self._n[0](aci > a["egim_derece"], dt, a["egim_s"]), self._n[1](don > a["donus_dps"], dt, a["donus_s"]),
                   self._n[2](abs(self.v) > 0.05, dt, 0.1))
        if (e or d or t) and not self._sus:
            self.yayinla("kurcalama", 1.0 if t or aci > 20 else 0.5, t=self.t, egim_derece=round(aci), donus_dps=round(don), teker=t)
            self._sus, self._ref = a["ara_s"], self.u    # yeni duruşu esas al: yerinden oynatılmış araç durmadan çalmasın

    # ---- çıkışlar ----
    def taze(self, now):
        return self.t is not None and now - self.t < 0.5

    def coz(self, now):
        """Kesmeyi kaldırma koşulları; Pilot çevriminde. Sensör susarsa karar 5 sn daha tutulur, sonra kol ortadayken bırakılır."""
        if not self.kesik or abs(self.kol) > 0.05:
            return
        sustu = self.t is None or now - self.t > 5.0
        if "carpma" in self.kesik and (sustu or now - self.kesik["carpma"] > self.a["carpma"]["bekle_s"]):
            del self.kesik["carpma"]
        if "devrilme" in self.kesik and (sustu or not self.m["devrilme"].on):
            del self.kesik["devrilme"]

    def gaz(self, out, v, fren_mi):
        """Son çıkış süzgeci. fren_mi: eksi sinyal şu an fren mi (ileri vites) yoksa geri gaz mı."""
        if "devrilme" in self.kesik:
            return 0.0
        if "carpma" in self.kesik:
            return out if out < 0 and fren_mi and v > 0.05 else 0.0      # fren serbest, gaz kesik
        return out

    def direksiyon(self, s, dt, now):
        """Düz gitme desteği: kol ortaya yakınken beklenmeyen dönüşe küçük ters düzeltme. Yalnız ileri; geri viteste ters teper."""
        a = self.a["duz_gitme"]
        hedef = 0.0
        if self.duz_gitme and self.taze(now) and self.v > a["en_az_mps"] and not self.kesik:
            guc = max(0.0, min(GUC_TAVAN, a["guc"]))
            self._hata += (self.wz - self.bek - self._hata) * min(1.0, dt / a["suzgec_s"])
            k = a["kazanc"] * self.L / (self.v * self.maks)      # hızlandıkça aynı direksiyon daha çok döndürür
            hedef = k * self._hata * max(0.0, 1 - abs(s) / 0.5)  # + sola fazla dönüş → sağa
            hedef = max(-guc, min(guc, hedef))
        else:
            self._hata = 0.0
        adim = a["hiz"] * dt
        self.ek += max(-adim, min(adim, hedef - self.ek))
        return max(-1.0, min(1.0, s + self.ek))

    def donus_al(self):
        d, self.donus = self.donus, 0.0
        return d

    def ozet(self, now):
        if not self.taze(now) or self.u is None:
            return {"ok": False, "kesik": sorted(self.kesik)}
        r = lambda x, n=0: round(x, n) + 0.0              # noqa: E731  (−0.0 olmasın)
        return {"ok": True, "yokus": r(self.yokus), "yan": r(self.yan), "gBoy": r(self.g_boy, 2), "gYan": r(self.g_yan, 2),
                "tepeBoy": r(self.tepe["boy"], 1), "tepeYan": r(self.tepe["yan"], 1), "kesik": sorted(self.kesik),
                "patinaj": self.m["patinaj"].on, "savrulma": self.m["savrulma"].on, "destek": r(self.ek, 2),
                "yokusKayma": self.m["yokusta_kayma"].on, "devrik": self.m["devrilme"].on, "dikYokus": self.m["dik_yokus"].on, "yanEgim": self.m["yan_egim"].on}
