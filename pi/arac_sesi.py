# -*- coding: utf-8 -*-
"""Aracın sesi (../arac-sesi.md): motor paketleri, gaz verip dinleme, yapay vites, yavaş gidiş sesi, korna, nöbet alarmı ve bas-konuş.

Burada yalnız karar verilir: ne zaman, hangi ses. Sesin kendisi ses_uretim.py'dedir (numpy). zifyr.py yalnız Turbine'i kurar ve
kur()'u çağırır. Gaza dokunan tek şey yapay vitestir, o da yalnız azaltır; asistan, STOP ve korumalar üsttedir.
Hata verirse ses susar ya da olduğu gibi kalır, sürüş sürer."""
import asyncio
import base64
import binascii
import functools
import json
import logging
import math
import time
from pathlib import Path

import kalici
import yerler
from vites import PAKET, Vites
from yetki import SAHIP

log = logging.getLogger("zifyr")

KISA = {"selam": "Selam", "nese": "Neşeli", "saskin": "Şaşkın", "hayir": "Olmaz", "hazir": "Hazır"}
ALARM_SN = (5, 10, 20, 30)
ALARM_DUZEY = (30, 100)                                      # %: kısık alarm işe yaramaz, üst sınırı yine ses_uretim.TAVAN tutar
YAVAS_TAM, YAVAS_SON = 2.0, 3.0                              # m/sn: buraya kadar tam, buradan sonra yok
KORNA_TAZE_S, KORNA_EN_UZUN_S, KORNA_ARA_S = 0.6, 3.0, 1.0   # basılı tutan telefon bu sıklıkta yineler; en uzun çalma; sonraki dinlenme
MISAFIR_UZUN_S, MISAFIR_ARA_S = 1.0, 5.0
KISA_ARA_S, ENGEL_ARA_S = 0.8, 2.0
KONUS_SUS_S, KONUS_EN_UZUN_S, KONUS_BOY = 0.6, 30.0, 6400    # ses gelmezse biter; tek basış; bir iletideki en çok bayt (0,2 sn)
DINLE_TAZE_S, DINLE_EN_UZUN_S, DINLE_SON_S = 0.6, 10.0, 2.5      # "gaz ver": basılı tutan telefon yineler; en uzun; bıraktıktan sonra duyulan
# vitesSes: ses vites geçer gibi duyulur, gaza dokunmaz. vites: yukarı geçerken gaz da kısacık azalır (vitesSes ister). yol: lastik ve rüzgâr düzeyi, araçta gerçeği olduğu için kapalı başlar
VARSAYILAN = {"motor": True, "duzey": 35, "paket": "v8", "vitesSes": True, "vites": False, "yol": 0, "yavas": True, "misafir": True, "alarm": {"acik": False, "sn": 10, "duzey": 70}}


def _tam(x, a, b):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and a <= x <= b


def denetle(v, taban=VARSAYILAN):
    """Kayıttaki her alan ayrı denetlenir: bozuk olan varsayılana döner."""
    v = v if isinstance(v, dict) else {}
    al = v.get("alarm") if isinstance(v.get("alarm"), dict) else {}
    a = taban["alarm"]
    d = {k: v[k] if isinstance(v.get(k), bool) else taban[k] for k in ("motor", "vitesSes", "vites", "yavas", "misafir")}
    return {**d, "vites": d["vites"] and d["vitesSes"],
            **{k: int(v[k]) if _tam(v.get(k), 0, 100) else taban[k] for k in ("duzey", "yol")},
            "paket": v["paket"] if isinstance(v.get("paket"), str) and v["paket"] in PAKET else taban["paket"],
            "alarm": {"acik": al["acik"] if isinstance(al.get("acik"), bool) else a["acik"], "sn": al["sn"] if al.get("sn") in ALARM_SN else a["sn"],
                      "duzey": int(al["duzey"]) if _tam(al.get("duzey"), *ALARM_DUZEY) else a["duzey"]}}


def korumali(yoksa=None):
    """Ses kodu hata verirse sürüş çevrimine ulaşmaz; ilk hata günlüğe yazılır."""
    def sar(f):
        @functools.wraps(f)
        def g(self, *a, **k):
            try:
                return f(self, *a, **k)
            except Exception:
                if f.__name__ not in self._hata:
                    self._hata.add(f.__name__)
                    log.exception("aracın sesi: %s", f.__name__)
                return a[0] if yoksa == "ilk" else yoksa
        return g
    return sar


class Turbine:
    """Pilot'un gördüğü yüz: motor sesinin düzeyi ve park bipi buraya yazılır, AracSesi okur."""

    def __init__(self, cfg, enabled):
        self.volume, self.takili = cfg["volume"], bool(enabled)
        self.level, self.boost, self.on = 0.0, False, cfg["sound"]
        self.beep = None                                     # park: bip aralığı (sn); 0 = sürekli ton; None = sessiz
        self.available = False                               # AracSesi çıkışı açınca True

    def set(self, level, boost):
        self.level, self.boost = max(0.0, min(1.0, level)), bool(boost)


class AracSesi:
    def __init__(self, pilot, komut=None, dizin=None, saat=time.monotonic):
        """komut: ses_uretim.Komut ya da (sınamada, numpy yokken) aynı alanları taşıyan nesne; None ise ses çalınamıyor."""
        self.p, self.k, self.saat, self._hata = pilot, komut, saat, set()
        self.neden = None if komut else "Ses çıkışı açılamadı"
        taban = {**VARSAYILAN, "motor": pilot.sound.on, "duzey": round(100 * pilot.sound.volume)}
        self.kayit = kalici.Kalici(Path(dizin or yerler.yol("~/.config/zifyr")), "ses", functools.partial(denetle, taban=taban))
        self.v = self.kayit.veri or denetle({}, taban)
        pilot.sound.on = self.v["motor"]
        self.ekranlar, self._isler, self.cikis = None, set(), None
        self.vites, self._kes_izin = Vites(), False
        self._t, self._calisti, self._asama, self._engel_t = None, False, "off", -1e9
        self._korna = None                                   # [kim, ne zamandır, son yineleme]
        self._korna_bitis, self._kisa_t = {}, -1e9           # rol → yeniden çalabileceği an
        self.alarm_bitis = None
        self._konusan = None                                 # [kim, ne zamandır, son ses]
        self._dinle = None                                   # "gaz ver": [kim, ne zamandır, son yineleme, basılı mı]
        self._tut = {}                                       # STOP ya da süre kesti, parmak hâlâ düğmede: (ne, kim) → son yineleme
        self._tak()

    # ---- araca bağlanma ----
    def _tak(self):
        p, yr = self.p, self.p.yardim
        gaz, adim, kilit = yr.gaz, yr.adim, p.set_lock
        yr.gaz = lambda out, q: self.gaz(gaz(out, q))

        def a(now, dt, q):
            adim(now, dt, q)
            self.adim(now, dt)
        yr.adim = a

        def k(on):
            if on:
                self.sus()                                   # STOP: kilit zaten kapalı olsa da bütün sesler o anda kesilir
            return kilit(on)
        p.set_lock = k
        if p.nobet:
            bildir = p.nobet._bildir

            def b(now, q, neden):
                bildir(now, q, neden)
                self.alarm_cal(now)
            p.nobet._bildir = b

    def _sakla(self):
        self.kayit.yaz(self.v)
        self.yay(self.durum())

    # ---- koşullar ----
    def suruste(self):
        """Motor sesi yalnız araç sürülebilirken vardır."""
        p = self.p
        return bool(p.power.drive_ok and not p.locked and not p.ariza and not p.service and not (p.nobet and p.nobet.acik) and not (p.kurulum and p.kurulum.eksik()))

    def konuk(self):
        d = getattr(self.p, "dinamik", None)
        return bool(d and d.konuk())

    def kayma(self):
        """Lastik sesi için 0…1: kayma puanının açısı, yoksa patinaj ve savrulma algısı."""
        p, k = self.p, 0.0
        q = getattr(getattr(p, "dinamik", None), "parca", {}).get("kaymapuani")
        if q is not None and q.kayiyor:
            k = min(1.0, max(0.3, q.aci / 30))
        m = p.yardim.h.m
        return max(k, 0.8 if m["savrulma"].on else 0.0, 0.6 if m["patinaj"].on else 0.0)

    def _yaris(self):
        m = self.p.isaret
        return bool(m and (m.tur.acik or m.ek.kalkis.acik))

    def kesebilir(self):
        """Yapay vites bu an gaza karışabilir mi: araç kendi gidiyorken, frenlerken, ölçüm ya da misafir sürerken karışmaz."""
        p, d = self.p, getattr(self.p, "dinamik", None)
        return bool(self.v["vites"] and p.sound.on and self.k and self.suruste() and p.esc_fwd and p._shown not in ("brake", "stop") and not p.park and not p.konfor.sabit.acik
                    and not (p.isaret and p.isaret.aktif) and not (p.geri_iz and p.geri_iz.acik) and not self.konuk() and not self._yaris() and not (d and d.olcum_suruyor()))

    # ---- sürüş döngüsü ----
    @korumali("ilk")
    def gaz(self, out):
        """Yalnız azalır: ileri gaz kısa süre düşer, fren ve geri vites olduğu gibi geçer."""
        c = self.vites.carpan
        if out <= 0.021 or c >= 1 or not self._kes_izin:
            return out
        return min(out, max(0.021, out * max(0.0, c)))       # 0,02 altı nötr sayılır: ESC sırası bozulmasın

    @korumali()
    def adim(self, now, dt):
        p, k, v = self.p, self.k, self.v
        if p.sound.on != v["motor"]:                         # koldaki ya da paneldeki "Ses" düğmesi
            v["motor"] = p.sound.on
            self._sakla()
        suruste = self.suruste()
        self._kes_izin = self.kesebilir()
        tavan = max(0.05, p._limit(p.inp["boost"]))
        yuk = max(0.0, min(1.0, p.out_t / tavan))
        calissin, dinle = suruste and p.sound.on, self._dinle_adim(now)
        if dinle is not None:
            yuk = dinle                                      # yalnız ses: aracın gazına yazılmaz
        self.vites.adim(dt, abs(p.v), yuk, max(1.0, tavan * p.cfg["geometry"]["v_full_mps"]), v["paket"], v["vitesSes"] and p.v >= -0.05, self._kes_izin,
                        calissin or dinle is not None, p.out_t < -0.02 and p.esc_fwd, dinle is not None)
        asama, once = p._shown, self._asama
        self._asama = asama
        if not k:
            return
        calissin = calissin or dinle is not None
        if "oranlar" not in PAKET[v["paket"]]:               # V8'in marşı ve vites geçişi kendi devir modelindedir
            if calissin and not self._calisti:
                k.motor_tek.append("kontak:" + v["paket"])
            elif calissin and self.vites.gecti > 0:
                k.motor_tek.append("vites:" + v["paket"])
        self._calisti = calissin
        k.duzey, k.paket, k.motor = v["duzey"] / 100, v["paket"], calissin
        k.devir, k.yuk, k.ates, k.turbo = self.vites.devir, 0.0 if self.vites.sinirda and self.vites.devir < 0.97 * PAKET[v["paket"]]["sinir"] else self.vites.yuk, self.vites.ates, p.sound.boost
        k.yol = (v["yol"] / 100 if suruste else 0.0, min(1.0, abs(p.v) / p.cfg["geometry"]["v_full_mps"]), self.kayma() if suruste and v["yol"] else 0.0)
        k.bip = p.sound.beep
        if asama in ("brake", "stop") and once not in ("brake", "stop") and suruste and now - self._engel_t > ENGEL_ARA_S:
            self._engel_t = now
            k.uyari.append("engel")
        k.yavas = self._yavas(suruste)
        self._korna_adim(now)
        if self.alarm_bitis is not None and (now >= self.alarm_bitis or not (p.nobet and p.nobet.acik)):
            self.alarm_sus()
        k.alarm = 0.0 if self.alarm_bitis is None else v["alarm"]["duzey"] / 100
        if self._konusan and (now - self._konusan[2] > KONUS_SUS_S or now - self._konusan[1] > KONUS_EN_UZUN_S):
            self._konus_bit()

    def _yavas(self, suruste):
        v = self.p.v
        if not (self.v["yavas"] and suruste) or abs(v) < 0.05:
            return None
        geri = v < 0
        g = 1.0 if geri else min(1.0, (YAVAS_SON - v) / (YAVAS_SON - YAVAS_TAM))
        return (abs(v), geri, g) if g > 0 else None

    def sus(self):
        """STOP: motor, korna, kısa ses, konuşma ve alarm kesilir; kısa bir "durdu" sesi çalar."""
        now = self.saat()
        for ne, q in (("korna", self._korna), ("konus", self._konusan)):
            if q:
                self._tut[ne, q[0]] = now                    # düğme bırakılmadan yeniden başlamaz
        if self._dinle:
            self._tut["dinle", self._dinle[0]] = now
        self._korna, self._konusan, self.alarm_bitis, self._dinle = None, None, None, None
        if self.k:
            self.k.korna, self.k.alarm, self.k.motor, self.k.yavas, self.k.yol = False, 0.0, False, None, (0.0, 0.0, 0.0)
            self.k.kes += 1
            self.k.konusma.temizle()
            if not self.p.locked:
                self.k.uyari.append("dur")
        self._calisti = False

    def _tutuk(self, ne, kim, now):
        son = self._tut.get((ne, kim))
        if son is None or now - son > KORNA_TAZE_S:
            self._tut.pop((ne, kim), None)
            return False
        self._tut[ne, kim] = now
        return True

    # ---- gaz ver: duran araçta motoru dinleme ----
    def gaz_ver(self, kim, basili, now):
        """Yalnız sesi yükseltir. Araç yürürken ya da gaz istenirken çalışmaz; STOP keser ve parmak kalkmadan yeniden başlamaz."""
        if not basili:
            self._tut.pop(("dinle", kim), None)
            if self._dinle and self._dinle[0] == kim:
                self._dinle[2:] = [now, False]
            return None
        if not self.k:
            return self.neden
        if not self._duruyor():
            return "Önce dur, sonra dinle"
        if self._tutuk("dinle", kim, now):
            return None
        d = self._dinle
        if d and d[3] and d[0] != kim:
            return "Başka bir telefon dinliyor"
        self._dinle = [kim, d[1] if d and d[3] else now, now, True]
        return None

    def _duruyor(self):
        return abs(self.p.v) < 0.05 and abs(self.p.out_t) <= 0.02

    def _dinle_adim(self, now):
        """Dönüş: dinlenen motorun gazı 0…1; dinlenmiyorsa None."""
        d = self._dinle
        if not d:
            return None
        if not self._duruyor() or not d[3] and now - d[2] > DINLE_SON_S:
            self._dinle = None
            return None
        if d[3] and (now - d[2] > DINLE_TAZE_S or now - d[1] > DINLE_EN_UZUN_S):
            self._tut["dinle", d[0]] = d[2]
            d[2:] = [now, False]
        return 1.0 if d[3] else 0.0

    # ---- korna ve kısa sesler ----
    def korna(self, kim, rol, basili, now):
        """basili: telefon tuşu bırakana kadar yineler. Dönüş: None ya da neden çalmadığı."""
        if not basili:
            self._tut.pop(("korna", kim), None)
            if self._korna and self._korna[0] == kim:
                self._korna_sus(now)
            return None
        if self._korna:
            if self._korna[0] == kim:
                self._korna[2] = now
            return None
        if not self.k:
            return self.neden
        if rol != SAHIP and not self.v["misafir"]:
            return "Araç sahibi kornayı kapattı"
        if self._tutuk("korna", kim, now) or now < self._korna_bitis.get(rol, -1e9):
            return None                                      # dinlenme arası: sessizce beklenir
        self._korna = [kim, now, now, rol]
        self.k.korna = True
        return None

    def _korna_adim(self, now):
        if (q := self._korna) and (now - q[2] > KORNA_TAZE_S or now - q[1] > (KORNA_EN_UZUN_S if q[3] == SAHIP else MISAFIR_UZUN_S)):
            self._korna_sus(now)

    def _korna_sus(self, now):
        rol = self._korna[3]
        uzun = now - self._korna[1] > (KORNA_EN_UZUN_S if rol == SAHIP else MISAFIR_UZUN_S)
        if uzun:
            self._tut["korna", self._korna[0]] = now
        self._korna_bitis[rol] = now + (MISAFIR_ARA_S if rol != SAHIP else KORNA_ARA_S if uzun else 0.0)
        self._korna = None
        self.k.korna = False

    def cal(self, ad, now):
        if ad not in KISA:
            return "Bu ses araçta yok"
        if not self.k:
            return self.neden
        if now - self._kisa_t >= KISA_ARA_S:
            self._kisa_t = now
            self.k.kisa.append(ad)
        return None

    # ---- nöbet alarmı ----
    @korumali()
    def alarm_cal(self, now):
        a = self.v["alarm"]
        if self.k and a["acik"]:
            self.alarm_bitis = now + a["sn"]
            self.yay(self.durum())

    def alarm_sus(self):
        self.alarm_bitis = None
        if self.k:
            self.k.alarm = 0.0
        self.yay(self.durum())

    # ---- bas konuş: yalnız telefondan araca, yalnız bellekte ----
    def konus(self, kim, d, now):
        if d.get("bit"):
            self._tut.pop(("konus", kim), None)
            if self._konusan and self._konusan[0] == kim:
                self._konusan = None                         # kuyrukta kalan son yarım saniye çalınır, sonra silinir
                self.yay(self.durum())
            return None
        if not self.k:
            return self.neden
        try:
            ham = base64.b64decode(d.get("pcm") or "", validate=True)
        except (ValueError, TypeError, binascii.Error):
            return "Ses anlaşılmadı"
        if not ham or len(ham) % 2 or len(ham) > KONUS_BOY:
            return "Ses anlaşılmadı"
        if self._tutuk("konus", kim, now):
            return None
        if self._konusan is None:
            self._konusan = [kim, now, now]
            self.yay(self.durum())
        elif self._konusan[0] != kim:
            return "Başka bir telefon konuşuyor"
        self._konusan[2] = now
        self.k.konusma.ekle(ham)
        return None

    def _konus_bit(self):
        self._tut["konus", self._konusan[0]] = self._konusan[2]      # 30 saniye dolduysa parmak kalkmadan sürmez
        self._konusan = None
        self.k.konusma.temizle()
        self.yay(self.durum())

    # ---- telefon ----
    def durum(self):
        return {"type": "sesDurum", **self.v, "neden": self.neden or (self.cikis.hata if self.cikis else None), "paketler": [{"id": a, "ad": x["ad"], "alt": x["alt"], "vites": bool(x["vites"]), "v8": "oranlar" in x} for a, x in PAKET.items()],
                "kisa": [{"id": a, "ad": x} for a, x in KISA.items()], "alarmSn": list(ALARM_SN), "caliyor": self.alarm_bitis is not None, "konusan": bool(self._konusan)}

    def telemetri(self):
        return {"arabaSesi": {"devir": round(self.vites.devir / 50) * 50 if self._calisti and "oranlar" in PAKET[self.v["paket"]] else None, "vites": self.vites.no if self.v["vitesSes"] and PAKET[self.v["paket"]]["vites"] and self.suruste() else None, "alarm": self.alarm_bitis is not None, "konusan": bool(self._konusan), "kayma": round(self.kayma(), 2)}}

    def mesaj(self, d, kim, now=None):
        """Sahibin iletisi (type: ses). Dönüş: isteyen telefona gidecek yanıt ya da None."""
        is_, x, now, hata = d.get("is"), d.get("deger"), self.saat() if now is None else now, None
        if is_ == "oku":
            return self.durum()
        if is_ == "konus":
            hata = self.konus(kim, d, now)
            return {"type": "sesYanit", "is": is_, "tamam": False, "yazi": hata} if hata else None
        if is_ == "cal":
            hata = self.cal(d.get("ad"), now)
        elif is_ == "gazVer":
            hata = self.gaz_ver(kim, d.get("on") is True, now)
            return {"type": "sesYanit", "is": is_, "tamam": False, "yazi": hata} if hata else None
        elif is_ == "alarmSus":
            self.alarm_sus()
        elif is_ == "alarmDene":
            hata = self._alarm_dene()
        elif is_ == "alarm" and isinstance(x, dict):
            self.v = denetle({**self.v, "alarm": {**self.v["alarm"], **x}}, self.v)
            self._sakla()
        elif is_ == "vites" and isinstance(x, bool) and not self.p.kumanda.hareketsiz():
            hata = "Önce dur ve kumandayı bırak, sonra yeniden dene"
        elif is_ in ("motor", "duzey", "paket", "vitesSes", "vites", "yol", "yavas", "misafir"):
            ek = {"vitesSes": True} if is_ == "vites" and x is True else {}      # gazı da kesen vites, vites sesi olmadan anlamsızdır
            yeni = denetle({**self.v, **ek, is_: x}, self.v)
            if yeni[is_] != x:
                return None
            if is_ == "paket" and x != self.v["paket"] and self.k and self._calisti and "oranlar" not in PAKET[x]:
                self.k.motor_tek.append("kontak:" + x)
            self.v = yeni
            self.p.sound.on = yeni["motor"]
            self._sakla()
        else:
            return None
        return {"type": "sesYanit", "is": is_, "tamam": hata is None, "yazi": hata}

    def _alarm_dene(self):
        """Alarmın bir turu, genel ses düzeyinde: nöbet açık olmasa da duyulur."""
        if not self.k:
            return self.neden
        self.k.uyari.append("alarm")
        return None

    def yay(self, d):
        try:
            dongu = asyncio.get_running_loop()
        except RuntimeError:
            return                                           # sunucusuz sınama
        g = dongu.create_task(self._gonder(json.dumps(d)))
        self._isler.add(g)
        g.add_done_callback(self._isler.discard)

    async def _gonder(self, m):
        for ws in list(self.ekranlar or ()):
            try:
                await asyncio.wait_for(ws.send_str(m), 0.5)
            except (ConnectionResetError, RuntimeError, asyncio.TimeoutError):
                pass


def kur(app, pilot, cfg, sim=False):
    """build_app'ten, dinamik.kur'dan önce (gaza en son o bakar)."""
    if not pilot.oz["ses"]["acik"]:
        return
    komut = cikis = neden = None
    if pilot.sound.takili:
        try:
            import ses_uretim
            komut = ses_uretim.Komut()
            cikis = ses_uretim.Cikis(komut, sim)
        except (ImportError, OSError) as exc:                # numpy, aplay ya da ses kartı yok: sürüşe engel değil
            log.warning("Aracın sesi açılamadı: %s", exc)
            komut, neden = None, "Ses çıkışı açılamadı"
    s = pilot.arac_sesi = AracSesi(pilot, komut)
    s.cikis, s.ekranlar, s.neden = cikis, app["clients"], None if komut else neden or "Ses kapalı başlatıldı"
    pilot.sound.available = komut is not None
    oku = pilot.telemetry
    pilot.telemetry = lambda: {**oku(), **s.telemetri()}

    if sim and cikis:
        from aiohttp import web

        async def akis(request):
            """Yalnız benzetimde: aracın hoparlöründen çıkacak ses, telefona ham örnek olarak gider."""
            r = web.StreamResponse(headers={"Content-Type": "application/octet-stream", "Cache-Control": "no-store", "X-Hz": str(ses_uretim.HZ)})
            await r.prepare(request)
            q = cikis.dinle()
            try:
                while not pilot.kapaniyor and cikis.acik:
                    while q:
                        await r.write(q.popleft())
                    await asyncio.sleep(0.02)
            except (ConnectionResetError, asyncio.CancelledError):
                pass
            finally:
                cikis.birak(q)
            return r
        app.router.add_get("/ses/akis", akis)

    async def kapat(app):
        if cikis:
            cikis.kapat()
        await asyncio.get_running_loop().run_in_executor(None, s.kayit.kapat)
    app.on_cleanup.append(kapat)
