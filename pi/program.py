# -*- coding: utf-8 -*-
"""Python kumandası: bilgisayardaki bir program araca bağlanır (../program/README.md). Kod bilgisayarda koşar, burada çalışmaz.

Program kısıtlı bir misafirdir (yetki.Oturum, program=True); misafirin bütün kuralları olduğu gibi geçer: tek sürücü, 0,5 sn susunca yumuşak duruş,
sahibin geri alması, yalnız kendi STOP'unu kaldırma, tek misafir yeri. Misafirden farkı üç şeydir:
  * hız tavanı en düşük kiptir (Hız 1); sahip hangi kipi seçerse seçsin aşılmaz. Turbo, kip, asistan, güç, ayar yoktur.
  * park sensörlerini tek tek, dönüşü ve gidilen yolu okur. Konum (GPS), kayıtlar ve arızalar verilmez;
    kamera yalnız sahip Eğitim sayfasında açarsa verilir, araç kapanınca yeniden kapalıdır.
  * ışık bölgelerini boyar: yalnız bellekte. Sahibin ayarı değişmez, kapattığı ışık yanmaz, parlaklığı aşılmaz; fren, sinyal ve uyarılar üsttedir.
Giriş, araçtaki ekranda düğmeyle açılan eşleştirme kodudur: araca dokunabilen kişi zaten sahip olabilir, burada daha azını alır."""
import asyncio
import json
import logging
import math
import time

from yetki import MISAFIR, Hata, Oturum

log = logging.getLogger("zifyr")

SURE_SN = 3600                           # giriş bu kadar sonra biter; yeni kod gerekir
ARALIK_SN = 0.05                         # ölçümler 20 Hz: 0,3 m/sn'de iki ölçüm arası 1,5 cm
BOLGE = {"on": "v", "hava": "intake", "kaput": "hood", "solungac": "gill", "esik": "sill", "yuzgec": "fin", "arka": "tail"}
EFEKT = {"sabit": "solid", "nefes": "breath", "akis": "chase", "yanson": "blink", "tarama": "scan"}


class Isik:
    """Programın geçici ışığı. LightShow._user_color çağrılırken sahibin ayarının kopyası araya girer; show.user'a hiç yazılmaz."""

    def __init__(self, show):
        self.show, self.renk = show, {}
        asil = show._user_color

        def boya(idx, zone, col, urgent, now):
            z = self.renk.get(zone)
            u = show.user
            if z is None or urgent or not u["power"] or not u["zones"][zone]["on"]:
                return asil(idx, zone, col, urgent, now)
            show.user = {**u, "zones": {**u["zones"], zone: z}, "px": {}}
            try:
                return asil(idx, zone, col, urgent, now)
            finally:
                show.user = u
        show._user_color = boya

    def yaz(self, d):
        """d: {bölge: {"renk": "#rrggbb", "efekt": ad, "parlaklik": 0…1} ya da null}. Dönüş: None ya da neden olmadığı."""
        if not isinstance(d, dict):
            return "Işık isteği {bölge: renk} biçiminde olmalı."
        yeni = {}
        for ad, x in d.items():
            if ad not in BOLGE:
                return "Işık bölgesi yok: " + str(ad)[:20] + ". Olanlar: " + ", ".join(BOLGE)
            if x is None:
                yeni[BOLGE[ad]] = None
                continue
            z = renk_oku(x)
            if z is None:
                return "Renk #rrggbb, efekt " + ", ".join(EFEKT) + ", parlaklık 0 ile 1 arasında olmalı."
            yeni[BOLGE[ad]] = z
        self.renk = {k: v for k, v in {**self.renk, **yeni}.items() if v is not None}
        return None

    def birak(self):
        self.renk = {}


def renk_oku(x):
    if not isinstance(x, dict):
        return None
    r, e, p = x.get("renk"), x.get("efekt", "sabit"), x.get("parlaklik", 1.0)
    if not (isinstance(r, str) and len(r) == 7 and r[0] == "#" and all(c in "0123456789abcdefABCDEF" for c in r[1:])):
        return None
    if not isinstance(e, str) or e not in EFEKT or isinstance(p, bool) or not isinstance(p, (int, float)) or not 0 <= p <= 1:
        return None
    return {"on": True, "fx": EFEKT[e], "color": r.lower(), "level": float(p)}


class Program:
    def __init__(self, kapi):
        self.kapi, self.y, self.pilot = kapi, kapi.y, kapi.pilot
        self.isik = None
        self.kamera = False                                  # sahip açarsa programa ön kamera da verilir (ROS 2 köprüsü); yalnız bellekte, açılışta kapalı

    def kamera_ayar(self, acik):
        self.kamera = bool(acik)
        o = self.y.misafir()
        if o and o.program:
            o.kamera = self.kamera
            if not self.kamera:
                for g in self.kapi.akislar.get(o, ()):       # açık görüntü de kesilsin
                    g.cancel()

    # ---- giriş ----
    def esles(self, kod, ip, ad=""):
        y, p = self.y, self.pilot
        if neden := p.yok("davet"):                          # sürüşü olmayan araçta misafir de program da yoktur
            raise Hata("yok", neden, 409)
        if self.kapi.cocuk and self.kapi.cocuk.mod:
            raise Hata("cocuk", "Çocuk modu açıkken program bağlanamaz.", 409)
        if y.misafir():                                      # koddan önce: yer yoksa kod harcanmaz
            raise Hata("dolu", "Araçta zaten bir misafir ya da program var. Sahibi önce onu çıkarmalı.", 409)
        y.kod_dogrula(kod, ip)
        ad = "".join(c for c in str(ad) if c.isprintable())[:40] or "Program"
        o = Oturum(MISAFIR, y.arac, ad=ad, tavan=self.tavan(), sinir_ad="Program", kamera=self.kamera, bitis=y.saat() + SURE_SN, program=True)
        p.notice = ("Bir Python programı bağlandı", time.monotonic())
        log.warning("Program bağlandı: %s (%s)", ad, ip)
        return y._ekle(o), o

    def tavan(self):
        return min(m["limit"] for m in self.pilot.cfg["modes"])

    async def http(self, request):
        kapi = self.kapi
        d = await kapi._json(request)
        kapi._istek_oku()
        if request["oturum"]:
            raise Hata("zaten", "Bu bağlantı zaten giriş yapmış.", 403)
        anahtar, o = self.esles(d.get("kod", ""), request.remote or "?", d.get("ad", ""))
        yanit = kapi._tamam(sure=SURE_SN)
        kapi._cerez(request, yanit, anahtar, SURE_SN + 60)
        return yanit

    # ---- ölçümler ----
    def selam(self):
        p, g = self.pilot, self.pilot.cfg["geometry"]
        return {"type": "selam", "surum": 1, "sim": bool(self.kapi.app["sim"]), "ad": p.cfg["kimlik"]["ad"], "aks_m": g["wheelbase_m"], "direksiyon_derece": g["max_steer_deg"],
                "tavan_mps": round(self.tavan() * g["v_full_mps"], 2), "sensorler": [{k: u[k] for k in ("id", "f", "r", "a")} for u in p.sonar.layout()], "menzil_m": p.cfg["park_sensors"]["range_m"],
                "bolgeler": list(BOLGE), "efektler": list(EFEKT), "kalan_sn": 0}

    def veri(self, bag):
        kapi, p, o = self.kapi, self.pilot, bag.oturum
        m = kapi._misafir_veri(bag)
        esp = p.esp if p.esp is not None and p.esp.fresh else None
        r = lambda x, n=2: round(x, n) if isinstance(x, (int, float)) else None      # noqa: E731
        d = esp.d if esp else {}
        return {"type": "olcum", "t": round(time.monotonic(), 3), "durum": m["durum"], "kalan_sn": m["kalan"], "engel": p.engel, "gazi_birak": bool(p.birak and not p.engel and p.source == "ws"),
                "hiz": r(p.v) if p.oz["hiz_olcumu"]["acik"] else None, "yol": r(yol_oku(esp), 3), "yon": r(bag.yon.oku(), 1) if esp and p.oz["egim"]["acik"] else None,
                "egim": r(d.get("pitch"), 1), "yatis": r(d.get("roll"), 1), "on": r(p.clearance("front")), "arka": r(p.clearance("rear")),
                "sensor": {u["id"]: [u["st"], u["d"]] for u in p.sonar.list()}, "asistan": p._shown, "asistan_acik": bool(p.assist), "gaz": r(p.out_t, 3), "direksiyon": r(p.out_s, 3), "pil": m["pil"]}

    # ---- iletiler ----
    def isle(self, bag, d):
        """Programın tek kapısı: bilgisayardaki program (ws) ve araçta yorumlanan blok programı (kosu.py) aynı iletiyi buradan yollar.
        Dönüş: (uyarı metni ya da None, yanıt iletisi ya da None)."""
        from misafir import sayi
        o, y = bag.oturum, self.y
        tur = d.get("type") if isinstance(d, dict) else None
        if tur == "stop":                                    # sınırlardan önce: her zaman çalışır
            y.dur(o)
            return None, None
        if not y.mesaj_izinli(o, tur):
            return ("Program bunu yapamaz: " + str(tur)[:20] if y.gecerli(o) else None), None
        now = time.monotonic()
        bas, adet = getattr(bag, "pencere", (float("-inf"), 0))
        bag.pencere = (now, 1) if now - bas > 1 else (bas, adet + 1)
        if bag.pencere[1] > 60:                              # fazlası atılır; komut kesilmiş sayılırsa araç durur
            return "Çok sık ileti: saniyede en çok 60.", None
        if tur == "drive":
            t = sayi(d.get("t"))
            ret = y.sur(bag, t, sayi(d.get("s")))
            return (RET.get(ret, ret) if ret and abs(t) > 0.02 else None), None
        if tur == "start":
            return (None if y.basla(o) else "Aracı yalnız sahibi yeniden başlatabilir."), None
        if tur == "isik":
            return None, {"type": "isik", "metin": self.pilot.yok("leds") or self.isik_al().yaz(d.get("bolge"))}
        return None, {"type": "pong", "id": d.get("id")} if tur == "ping" else None

    def isik_al(self):
        if self.isik is None:
            self.isik = Isik(self.pilot.show)
        return self.isik

    # ---- bağlantı ----
    async def ws(self, request):
        from aiohttp import WSMsgType, web
        kapi, o = self.kapi, request["oturum"]
        if any(b.oturum is o for b in kapi.baglar):
            raise Hata("cok", "Bu program zaten bağlı.", 429)
        ws = web.WebSocketResponse(heartbeat=5, max_msg_size=2048)
        await ws.prepare(request)
        bag = kapi.baglandi(request, ws)
        bag.yon = Yon(self.pilot)
        self.isik_al()
        son = float("-inf")

        async def yolla():
            while not ws.closed:
                await ws.send_json(self.veri(bag))
                await asyncio.sleep(ARALIK_SN)

        g = None
        try:
            await ws.send_json({**self.selam(), "kalan_sn": kapi._kalan(o)})
            g = asyncio.ensure_future(yolla())
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    continue
                try:
                    d = json.loads(msg.data)
                except (ValueError, RecursionError):
                    continue
                uyari, yanit = self.isle(bag, d)
                if uyari and time.monotonic() - son > 1.0:
                    son = time.monotonic()
                    await ws.send_json({"type": "uyari", "metin": uyari})
                if yanit:
                    await ws.send_json(yanit)
        finally:
            if g:
                g.cancel()
            self.isik.birak()
            kapi.ayrildi(bag)
        return ws


RET = {"beklemede": "Aracın sahibi kontrolü geri aldı.", "kilitli": "Araç kilitli ya da kapalı.", "notr": "Önce gazı bırak (0 yolla), sonra yeniden ver.",
       "mesgul": "Aracı başka biri sürüyor.", "bitti": "Programın süresi doldu."}


class Yon:
    """Toplam dönüş (derece, + sağa). hareket.py jiroskobun sıfırını araç dururken öğrenir ama teker hızı ilk iki darbeye kadar sıfır okunduğundan
    dönerek kalkışın başını da "duruyor" sayar; benzetimde sıfır ≈ 1 °/sn kayıyor, 67°'lik dönüş 59° okunuyordu. Burada yalnız gaz kesik ve araç
    dururken öğrenilen sıfır kullanılır (geri_iz.py de aynı nedenle ham dönüşü geri toplar)."""

    def __init__(self, p):
        h = p.yardim.h
        self.p, self.h, self.aci, self.son, self.sifir, self.t = p, h, 0.0, h.donus_top, h.bz, time.monotonic()

    def oku(self):
        now, h, p = time.monotonic(), self.h, self.p
        dt, self.t = now - self.t, now
        if abs(p.out_t) < 0.02 and abs(p.v) < 0.02:
            self.sifir = h.bz
        self.aci += h.donus_top - self.son + (h.bz - self.sifir) * dt
        self.son = h.donus_top
        return -math.degrees(self.aci)


def yol_oku(esp):
    """Toplam yol (m), teker darbesi çözünürlüğünde (4,7 cm). Panelin sayısı (d["odo"]) 10 cm'ye yuvarlıdır: "20 cm git" denemez."""
    n, adim = getattr(esp, "n_total", None), getattr(esp, "step", None)
    if isinstance(n, int) and isinstance(adim, float):
        return n * adim
    hall = getattr(getattr(esp, "hall", None), "odo", None)
    return hall if isinstance(hall, (int, float)) else esp.d.get("odo") if esp is not None else None


def kur(kapi):
    """misafir.Kapi'dan. Uç herkese açıktır (yetki.py → HERKES_UC): araçtaki kodu bilmeyen giremez."""
    p = Program(kapi)
    kapi.app.router.add_post("/api/program/esles", p.http)
    return p
