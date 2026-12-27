# -*- coding: utf-8 -*-
"""Araç kurulumu sayfasının uçları ve profil dosyaları. Kurallar kurulum.py'de, yetki sorusu bakim_web.sahip_mi'dedir.

Yalnız kendi açtığı profili (içinde "kurulum" bölümü olan) değiştirir. Yeni dosya, aynı adda dosya varsa hiç yazılmaz."""
import asyncio
import json
import logging
import os
import re
import signal
import tempfile
import time
from pathlib import Path

from aiohttp import web

import arac
import kurulum as K
import ozellik
from ayar import AyarHatasi
from bakim import Hata
from bakim_web import BASLIK, _json, _kaynak, sahip_mi

HERE = Path(__file__).resolve().parent
log = logging.getLogger("zifyr")


def _metin(d):
    return json.dumps(d, ensure_ascii=False, indent=2) + "\n"


def _gecici(yol, metin):
    fd, ad = tempfile.mkstemp(prefix=".yeni-", dir=yol.parent)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(metin)
        f.flush()
        os.fsync(f.fileno())
    os.chmod(ad, 0o644)
    return ad


def yeni_dosya(yol, d):
    """Dosya zaten varsa FileExistsError: link aynı anda gelen iki istekte de birine izin verir."""
    yol.parent.mkdir(parents=True, exist_ok=True)
    g = _gecici(yol, _metin(d))
    try:
        os.link(g, yol)
    finally:
        os.unlink(g)


def yerine_yaz(yol, metin):
    g = _gecici(yol, metin)
    try:
        os.replace(g, yol)
    except OSError:
        os.unlink(g)
        raise


class Web:
    def __init__(self, app, pilot, cfg, args, load_config):
        self.app, self.p, self.cfg, self.load = app, pilot, cfg, load_config
        self.config = Path(getattr(args, "config", None) or HERE / "config.json").resolve()
        self.bayrak = getattr(args, "arac", None)            # --arac ile başlatıldıysa config.json'daki seçim geçmez
        self.k = pilot.kurulum
        self.bekliyor = False                                # yeniden açılma istendi
        self.yuklu = self._girdi()
        if self.k:
            self.k.yaz, self.k.kaydet = self._sinama_yaz, self._ayar_yaz
            self.k.tarih = self._tarih

    # ---- dosya ----
    def _oku(self, ad):
        """Sihirbazın açtığı profil. Başkasının dosyasına (Zifyr dahil) buradan dokunulmaz."""
        try:
            yol = arac.profil_yolu(ad, self.config) if isinstance(ad, str) and ad != arac.ZIFYR else None
            d = arac.oku(yol) if yol else None
        except (ValueError, OSError):
            d = None
        k = d.get("kurulum") if d else None
        if not isinstance(k, dict) or not isinstance(k.get("girdi"), dict):
            raise Hata("Bu araç buradan değiştirilemez.", 404)
        return yol, d

    def _dene(self, ad, d):
        """Yazmadan önce sunucunun kendi yükleyicisinden geçir (arac.py denetimi)."""
        with tempfile.TemporaryDirectory(prefix="zifyr-kurulum-") as t:
            (Path(t) / arac.KLASOR).mkdir()
            (Path(t) / arac.KLASOR / f"{ad}.json").write_text(_metin(d), encoding="utf-8")
            try:
                return self.load(Path(t) / "config.json", ad)
            except ValueError as exc:
                log.error("kurulum profili denetimden geçmedi: %s", exc)
                raise Hata("Bu seçimle araç dosyası oluşmuyor. Seçimleri gözden geçir.", 400) from None

    def _girdi(self):
        try:
            return self._oku(self.cfg["arac"])[1]["kurulum"]["girdi"] if self.k else None
        except Hata:
            return None

    def degisti(self):
        """Kullanılan aracın dosyası sunucu açıldıktan sonra değişti: çalışan ayar hâlâ eskisi."""
        return self.k is not None and self._girdi() != self.yuklu

    def _tarih(self):
        t = self.app["bakim"].saat.simdi()
        return time.strftime("%Y-%m-%d", time.localtime(t)) if t else None

    def _sinama_yaz(self, adimlar, ek):
        try:
            yol, d = self._oku(self.cfg["arac"])
        except Hata as h:
            raise ValueError(h.metin) from None
        d["kurulum"]["adimlar"] = adimlar
        d.update(ek)
        yerine_yaz(yol, _metin(d))

    def _ayar_yaz(self, degerler):
        """Direksiyon değerinin tek yeri Bakım'daki ayardır: orada da aynı değer görünür ve değişir."""
        a = self.app["bakim"].ayar
        try:
            if any(a.deger(k) != v for k, v in degerler.items()):
                a.uygula(a.goster(degerler)["onay"])
            else:
                a._cfgye()
        except AyarHatasi as h:
            raise Hata(str(h)) from None

    def _config(self):
        try:
            return arac.oku(self.config) if self.config.is_file() else {}
        except (ValueError, OSError):
            raise Hata("config.json okunamadı. Dosyayı bilgisayarda düzelt.") from None

    # ---- görünüm ----
    def araclar(self):
        out = []
        for ad in arac.liste(self.config):
            if ad.startswith("ornek-"):
                continue
            try:
                d = arac.oku(arac.profil_yolu(ad, self.config))
                k = d.get("kurulum") if ad != arac.ZIFYR else None
                kim = d.get("kimlik") or {}
                durum = None
                if "kurulum" in d and ad != arac.ZIFYR:
                    a = k.get("adimlar") if isinstance(k, dict) and isinstance(k.get("adimlar"), dict) else {}
                    durum = ("taslak" if not isinstance(k, dict) or k.get("adim") != "sinama" else
                             "tamam" if d.get("drive") != "car" or all(isinstance(a.get(x), dict) and a[x].get("kez", 0) >= K.KEZ.get(x, 1) for x in K.ADIMLAR) else "sinama")
                if ad == self.cfg["arac"] and self.k and not self.degisti():
                    durum = "taslak" if self.k.taslak else "sinama" if self.k.eksik() else "tamam"
                out.append({"id": ad, "ad": str(kim.get("ad", ad)), "olcek": str(kim.get("olcek", "")), "durum": durum,
                            "girdi": k.get("girdi") if isinstance(k, dict) else None, "adim": k.get("adim") if isinstance(k, dict) else None})
            except (ValueError, OSError, AttributeError, TypeError):
                out.append({"id": ad, "ad": ad, "olcek": "", "durum": "bozuk", "girdi": None, "adim": None})
        return out

    def ozet(self, oturum):
        try:
            secili = self._config().get("arac", arac.ZIFYR)
        except Hata:
            secili = None
        c, now = self.cfg, time.monotonic()
        d = {"sim": bool(self.app["sim"]), "arac": c["arac"], "secili": self.bayrak or secili, "bayrak": bool(self.bayrak), "degisti": self.degisti(), "bekliyor": self.bekliyor, "servis": "INVOCATION_ID" in os.environ,
             "araclar": self.araclar(), "olcekler": K.OLCEKLER, "bos": K.BOS_PARCA, "sinama": self.k.ozet(self.p, oturum, now) if self.k else None}
        if self.k:
            olculdu = {}
            try:
                olculdu = self._oku(c["arac"])[1].get("olculdu") or {}
            except Hata:
                pass
            d["sonuc"] = {"surus": c["drive"] == "car", "tavan": self.p.gaz_tavani(), "ozellik": ozellik.ozellikler(c), "kamera": c["donanim"]["kamera"]["on"],
                          "sonar": len(c["sonars"]), "olculecek": [x for x in ("v_full_mps", "coast_mps2", "esc_brake_mps2") if x not in olculdu] if c["drive"] == "car" else []}
        return d

    # ---- 1–3: profil ----
    def arac_yaz(self, d):
        kod, yeni = K.girdi_oku(d)
        if d.get("arac") is not None:                        # başlanmış aracın adı, türü ya da ölçeği düzeltiliyor; dosya adı değişmez
            yol, eski = self._oku(d["arac"])
            g = K.birlestir(eski["kurulum"]["girdi"], yeni)
            if g["sinif"] != eski["kurulum"]["girdi"].get("sinif"):
                g.pop("parca", None), g.pop("olcu", None)
                eski = {**eski, "kurulum": {}}
            self._kaydet(d["arac"], yol, g, eski)
            return {"id": d["arac"]}
        if arac.profil_yolu(kod, self.config) is not None:
            raise K.AlanHatasi({"ad": "Bu adda bir araç var. Başka bir ad yaz."})
        p = K.profil(yeni)
        self._dene(kod, p)
        try:
            yeni_dosya(arac.klasorler(self.config)[0] / f"{kod}.json", p)
        except FileExistsError:
            raise K.AlanHatasi({"ad": "Bu adda bir araç var. Başka bir ad yaz."}) from None
        except OSError as exc:
            log.error("araç dosyası yazılamadı: %s", exc)
            raise Hata("Araç dosyası yazılamadı. Kartta yer var mı bak.") from None
        log.warning("Yeni araç: %s", kod)
        return {"id": kod}

    def _kaydet(self, ad, yol, girdi, eski):
        p = K.profil(girdi, eski)
        self._dene(ad, p)
        try:
            yerine_yaz(yol, _metin(p))
        except OSError as exc:
            log.error("araç dosyası yazılamadı: %s", exc)
            raise Hata("Araç dosyası yazılamadı. Kartta yer var mı bak.") from None

    def parca_yaz(self, d):
        yol, eski = self._oku(d.get("arac"))
        g = eski["kurulum"]["girdi"]
        self._kaydet(d["arac"], yol, K.birlestir(g, {"parca": K.parca_oku(d.get("parca"), g["sinif"] == "A")}), eski)

    def onizle(self, d):
        """Seçilen parçalarla hangi özellik açılır. Dosyaya dokunmaz."""
        _, eski = self._oku(d.get("arac"))
        g = eski["kurulum"]["girdi"]
        c = self._dene(d["arac"], K.profil(K.birlestir(g, {"parca": K.parca_oku(d.get("parca"), g["sinif"] == "A")}), eski))
        return {"ozellik": ozellik.ozellikler(c)}

    def olcu_yaz(self, d):
        yol, eski = self._oku(d.get("arac"))
        g = eski["kurulum"]["girdi"]
        if "parca" not in g:
            raise Hata("Önce takılı parçaları seç.")
        o = K.olcu_oku(d.get("olcu"), d.get("birim"), g["sinif"] == "A")
        self._kaydet(d["arac"], yol, K.birlestir(g, {"olcu": o, "birim": d["birim"]}), eski)

    # ---- araca geç ----
    def gec(self, d):
        ad, p = d.get("arac"), self.p
        if not isinstance(ad, str) or ad not in [a["id"] for a in self.araclar() if a["durum"] not in ("bozuk", "taslak")]:
            raise Hata("Bu araca geçilemez: önce ölçülerini gir.")
        if self.bayrak:
            raise Hata("Sunucu --arac ile başlatılmış, seçim buradan değişmez. Sunucuyu o bayrak olmadan başlat.")
        if abs(p.v) > 0.05 or abs(p.out_t) > 0.02 or abs(p.inp["t"]) > 0.02 or self.k and self.k.is_:
            raise Hata("Araç hareket ediyor. Durunca yeniden dene.")
        if p.koruma and p.koruma.kilitler:
            raise Hata("Yazılım güncellemesi sürüyor. Bitince yeniden dene.")
        user = self._config()
        if ad != arac.ZIFYR and (k := arac.araca_ozel(user)):
            raise Hata(f"config.json içinde Zifyr’e ait bölümler var: {', '.join(k)}. Bilgisayarda araclar/zifyr.json dosyasına taşı, sonra yeniden dene.")
        try:
            self.load(self.config, ad)
        except ValueError as exc:
            log.error("araca geçilemedi: %s", exc)
            raise Hata("Bu aracın dosyasında yanlış var. Ayrıntısı sunucu günlüğünde.") from None
        if user.get("arac", arac.ZIFYR) != ad:
            text = self.config.read_text(encoding="utf-8") if self.config.is_file() else "{}\n"
            yeni, n = re.subn(r'(?m)^(\s*"arac"\s*:\s*)"[^"\n]*"', lambda m: m.group(1) + json.dumps(ad), text, count=1)
            if not n:
                yeni = text.replace("{", '{\n  "arac": ' + json.dumps(ad) + ("," if user else ""), 1)
            try:
                if json.loads(yeni) != {**user, "arac": ad}:
                    raise ValueError(self.config.name)
                yerine_yaz(self.config, yeni)
            except (ValueError, OSError) as exc:
                log.error("config.json yazılamadı: %s", exc)
                raise Hata("config.json değiştirilemedi. Bilgisayarda \"arac\" satırını elle yaz.") from None
        servis = "INVOCATION_ID" in os.environ
        if servis and not self.bekliyor and (ad != self.cfg["arac"] or self.degisti()):
            self.bekliyor = True
            log.warning("Araç değişiyor: %s", ad)
            asyncio.get_running_loop().call_later(0.6, self._yeniden)
        return {"yeniden": servis}

    @staticmethod
    def _yeniden():
        """Güncellemedeki yol (koruma_web._yeniden): düzgün kapanış, gaz nötr; systemd sunucuyu yeniden açar."""
        os.kill(os.getpid(), signal.SIGTERM)

    # ---- sınama ----
    def _k(self):
        if not self.k or not self.k.gerekli:
            raise Hata("Bu araçta yapılacak sınama yok.")
        return self.k

    def kart_sim(self, d):
        """Yalnız benzetim: ana kartı sustur ya da geri getir."""
        if not self.app["sim"] or self.p.zones is None:
            raise Hata("Yalnız benzetimde.", 404)
        z = self.p.zones.bus.zones
        if d.get("var") is False:
            self._saklanan = getattr(self, "_saklanan", None) or list(z)
            z.clear()
        elif not z:
            z.extend(self._saklanan)


def kur(app, pilot, cfg, args, load_config):
    w = app["kurulum"] = Web(app, pilot, cfg, args, load_config)

    def uc(f, govde=True):
        async def isle(request):
            if not sahip_mi(request):
                return _json({"hata": "yetki", "metin": "Araç kurulumu yalnız araç sahibine açık."}, 403)
            o, d = request.get("oturum"), None
            if govde:
                if not _kaynak(request) or request.content_type != "application/json":
                    return _json({"hata": "kaynak", "metin": "İstek başka bir sayfadan geldi ya da biçimi yanlış."}, 403)
                if request.content_length is None or request.content_length > 8192:
                    return _json({"hata": "istek", "metin": "İstek çok büyük."}, 413)
                try:
                    d = json.loads(await request.text())
                except (ValueError, RecursionError):
                    d = None
                if not isinstance(d, dict):
                    return _json({"hata": "istek", "metin": "İstek biçimi yanlış."}, 400)
            try:
                app["bakim"].saat.telefon(float(request.headers["X-Zifyr-Saat"]))
            except (KeyError, ValueError):
                pass
            if pilot.koruma:                                 # kurulum yapan biri var: araç "unutuldu" sayılmasın
                pilot.koruma.unutma.etkin(pilot.koruma.saat())
            try:
                ek = f(o, d)
            except K.AlanHatasi as h:
                return _json({"hata": "alan", "metin": h.metin, "alanlar": h.alanlar}, 400)
            except Hata as h:
                return _json({"hata": "ret", "metin": h.metin}, h.kod)
            return _json({**w.ozet(o), **(ek or {})})
        return isle

    async def sayfa(request):
        if not sahip_mi(request):
            return web.FileResponse(HERE / "static" / "bakim-kapali.html", status=403, headers=BASLIK)
        return web.FileResponse(HERE / "static" / "kurulum.html", headers=BASLIK)
    simdi = time.monotonic
    r = app.router
    r.add_get("/kurulum", sayfa)
    r.add_get("/api/kurulum", uc(lambda o, d: None, govde=False))
    for yol, f in {"arac": lambda o, d: w.arac_yaz(d), "parca": lambda o, d: w.parca_yaz(d), "onizle": lambda o, d: w.onizle(d),
                   "olcu": lambda o, d: w.olcu_yaz(d), "gec": lambda o, d: w.gec(d), "sifirla": lambda o, d: w._k().sifirla(),
                   "hazir": lambda o, d: w._k().hazirla(pilot, o, d.get("ne"), simdi()), "bas": lambda o, d: w._k().bas(pilot, o, d, simdi()),
                   "birak": lambda o, d: w._k().birak(d.get("token"), simdi()), "cevap": lambda o, d: w._k().cevap(d, simdi()),
                   "sim": lambda o, d: w.kart_sim(d)}.items():
        r.add_post("/api/kurulum/" + yol, uc(f))
