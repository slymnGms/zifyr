# -*- coding: utf-8 -*-
"""Kayıtları ev Wi-Fi'sinde bilgisayara aktarma. Belge: kayit-tekrar.md.

Yol: bilgisayarın tarayıcısı sahip olarak eşleşir, kayıtlar tek zip olarak akar. Araç hiçbir yere bağlanmaz, parola saklamaz, dosya silmez.
  * POST /kayit/aktar {"idler": [...]} → tek kullanımlık bilet (1 dk, isteyen oturuma bağlı); GET /kayit/aktar/<bilet> → zip
  * Yalnız sahip (yetki.py: yeni uç kendiliğinden kapalıdır; burada ayrıca sorulur), yalnız yerel ağ, yalnız araç dururken.
  * Araç yürürse aktarma kesilir: sürüş aktarmayı beklemez, aktarma sürüşü engellemez."""
import asyncio
import io
import ipaddress
import logging
import secrets
import time
import zipfile

log = logging.getLogger("zifyr")
BILET_SN, EN_COK, PARCA = 60.0, 5000, 1 << 18
TAKILMA_SN = 30.0                        # bilgisayar uyursa: bu kadar hiç veri almazsa aktarma biter
NEDEN = {"suruldu": "Araç yürüdü, aktarma durdu", "iptal": "Aktarma iptal edildi", "koptu": "Bağlantı koptu, aktarma yarım kaldı", "hata": "Kayıtlar okunamadı, aktarma yarım kaldı"}


def yerel_mi(uzak, bura=None):
    """Aynı ev ağı mı? Özel adresler; genel IPv6'da yalnız aracın kendi /64 ağı."""
    try:
        a = ipaddress.ip_address(str(uzak).split("%")[0])
        a = getattr(a, "ipv4_mapped", None) or a
        if a.is_private or a.is_loopback or a.is_link_local:
            return True
        return a.version == 6 and bura is not None and a in ipaddress.ip_network(str(bura).split("%")[0] + "/64", strict=False)
    except ValueError:
        return False


class _Kova(io.RawIOBase):
    """Zip'in yazdığı, web'in boşalttığı ara bellek: dosyanın tamamı ne diskte ne RAM'de durur."""

    def __init__(self):
        super().__init__()
        self.p, self.n = [], 0

    def writable(self):
        return True

    def write(self, b):
        self.p.append(bytes(b))
        self.n += len(self.p[-1])
        return len(self.p[-1])

    def al(self):
        b, self.p, self.n = b"".join(self.p), [], 0
        return b


def paket(dosyalar, doldur, ilerle=lambda n: None):
    """Kayıtları tek zip olarak parça parça üretir. dosyalar: [(klasör adı, yol)], doldur: kara_kutu_bag.zip_doldur."""
    k, okunmayan = _Kova(), []
    with zipfile.ZipFile(k, "w", zipfile.ZIP_STORED) as zp:
        for i, (ad, yol) in enumerate(dosyalar):
            try:
                for _ in doldur(zp, yol, ad + "/"):
                    if k.n >= PARCA:
                        yield k.al()
            except (OSError, ValueError, KeyError, TypeError) as exc:      # biri bozuksa ötekiler yine aktarılır
                log.warning("Kayıt aktarılamadı: %s (%s)", ad, exc)
                okunmayan.append(ad)
            ilerle(i + 1)
        yaz = [f"Zifyr kayıtları: {len(dosyalar) - len(okunmayan)} kayıt aktarıldı.", "Araçtaki kayıtlar silinmedi."]
        yaz += ["", "Okunamayan ya da eksik kalan kayıtlar:", *okunmayan] if okunmayan else []
        zp.writestr("oku.txt", "\ufeff" + "\r\n".join(yaz), zipfile.ZIP_DEFLATED)
    yield k.al()


class Aktar:
    def __init__(self, kutu, pilot, saat=time.monotonic):
        self.kutu, self.pilot, self.saat = kutu, pilot, saat
        self.bilet, self.no, self.dur = None, 0, None

    def duruyor(self):
        p = self.pilot
        return abs(p.v) < 0.05 and abs(p.out_t) <= 0.02 and abs(p.inp["t"]) <= 0.02

    @property
    def suruyor(self):
        return bool(self.kutu.aktarma) and self.kutu.aktarma["durum"] == "suruyor"

    def bilet_ac(self, kim, dosyalar):
        self.bilet = {"ad": secrets.token_urlsafe(18), "kim": kim, "bitis": self.saat() + BILET_SN, "dosyalar": dosyalar}
        return self.bilet["ad"]

    def bilet_al(self, ad, kim):
        """Bilet bir kez kullanılır."""
        b = self.bilet
        if not b or self.saat() >= b["bitis"] or b["kim"] is not kim or not secrets.compare_digest(b["ad"].encode(), ad.encode()):
            return None
        self.bilet = None
        return b["dosyalar"]

    def basla(self, adet):
        self.no, self.dur = self.no + 1, None
        self.kutu.aktarma = {"no": self.no, "durum": "suruyor", "n": 0, "adet": adet, "mb": 0.0}

    def bitir(self, neden=None):
        self.kutu.aktarma = {**self.kutu.aktarma, "durum": neden or "bitti", **({"metin": NEDEN[neden]} if neden else {})}
        log.info("Kayıt aktarma: %s", NEDEN[neden] if neden else "bitti")


def web_kur(app, bag, doldur, coz):
    """coz(id) → (Depo, no) ya da None."""
    from aiohttp import web
    akt = app["aktar"] = Aktar(bag.kutu, app["pilot"])

    async def is_(f, *a):
        return await asyncio.get_running_loop().run_in_executor(None, f, *a)

    def ret(kod, metin):
        return web.json_response({"metin": metin}, status=kod, headers={"Cache-Control": "no-store"})

    def engel(req):
        """Ret yanıtı ya da None."""
        o = req.get("oturum")
        if getattr(o, "rol", None) != "sahip":
            return ret(403, "Kayıtları yalnız araç sahibi aktarabilir.")
        tr = req.transport
        if tr is None or not yerel_mi((tr.get_extra_info("peername") or ("",))[0], (tr.get_extra_info("sockname") or (None,))[0]):
            return ret(403, "Kayıtlar yalnız aracın bağlı olduğu ağdan aktarılır.")
        if akt.suruyor:
            return ret(409, "Bir aktarma zaten sürüyor.")
        if not akt.duruyor():
            return ret(409, "Araç yürüyor. Durunca aktarabilirsin.")
        return None

    async def iste(req):
        if req.headers.get("X-Zifyr") != "1":
            return ret(403, "İzin yok")
        e = engel(req)
        if e is not None:
            return e
        try:
            d = await req.json() if (req.content_length or 0) <= 200_000 else None
            idler = d["idler"]
            if not isinstance(idler, list) or not 0 < len(idler) <= EN_COK:
                raise ValueError
            istenen = list(dict.fromkeys(map(str, idler)))
        except (ValueError, KeyError, TypeError, RecursionError):
            return ret(400, "Aktarılacak kayıt seçilmedi.")

        def bul():
            var_, out = {}, []
            for k in istenen:
                c = coz(k)
                if not c:
                    continue
                depo, no = c
                if depo.ad not in var_:
                    var_[depo.ad] = {x[0]: x for x in depo.dosyalar()}
                x = var_[depo.ad].get(no)
                if x:
                    out.append((f"zifyr-{depo.ad}-{no:06d}-{x[1]}", x[2], x[3]))
            return out
        ds = await is_(bul)
        if not ds:
            return ret(404, "Bu kayıtlar artık araçta yok.")
        b = akt.bilet_ac(req["oturum"], [x[:2] for x in ds])
        return web.json_response({"adres": f"/kayit/aktar/{b}", "adet": len(ds), "boyut": sum(x[2] for x in ds)}, headers={"Cache-Control": "no-store"})

    async def ver(req):
        e = engel(req)
        if e is not None:
            return e
        ds = akt.bilet_al(req.match_info["bilet"], req["oturum"])
        if ds is None:
            return ret(410, "Bu indirme bağlantısı kullanılmış ya da süresi dolmuş. Aktarmayı panelden yeniden başlat.")
        akt.basla(len(ds))
        g = paket(ds, doldur, lambda n: bag.kutu.aktarma.update(n=n))
        neden, gonderilen = "koptu", 0
        ad = time.strftime("zifyr-kayitlar-%Y-%m-%d-%H%M.zip")
        r = web.StreamResponse(headers={"Content-Type": "application/zip", "Cache-Control": "no-store", "Content-Disposition": f'attachment; filename="{ad}"'})
        try:
            await r.prepare(req)
            while True:
                if akt.dur or not akt.duruyor():
                    neden = akt.dur or "suruldu"
                    break
                if req["oturum"].bitti:                       # telefon ya da bilgisayar araçtan çıkarıldı
                    break
                p = await is_(next, g, None)
                if p is None:
                    await r.write_eof()
                    neden = None
                    break
                yaz = asyncio.ensure_future(r.write(p))
                son = akt.saat() + TAKILMA_SN
                try:                                          # karşı taraf okumasa da iptal ve sürüş hemen keser
                    while not (await asyncio.wait({yaz}, timeout=0.2))[0]:
                        if akt.dur or not akt.duruyor() or akt.saat() > son:
                            break
                finally:
                    if not yaz.done():
                        yaz.cancel()
                if yaz.cancelled() or not yaz.done():
                    neden = akt.dur or ("koptu" if akt.duruyor() else "suruldu")
                    break
                yaz.result()
                gonderilen += len(p)
                bag.kutu.aktarma["mb"] = round(gonderilen / 1e6, 1)
        except (ConnectionError, asyncio.CancelledError):
            raise
        except Exception:
            log.exception("Kayıt aktarma hata verdi")
            neden = "hata"
        finally:
            akt.bitir(neden)
            try:
                g.close()
            except ValueError:                               # iş parçacığı hâlâ okuyor: bitince kendiliğinden bırakılır
                pass
            if neden and req.transport is not None:          # yarım dosya tam sanılmasın: tarayıcı "başarısız" gösterir
                req.transport.abort()
        return r

    async def iptal(req):
        if req.headers.get("X-Zifyr") != "1":
            return ret(403, "İzin yok")
        akt.bilet = None
        if akt.suruyor:
            akt.dur = "iptal"
        return web.json_response({"tamam": True})

    app.router.add_post("/kayit/aktar", iste)
    app.router.add_post("/kayit/aktar/iptal", iptal)
    app.router.add_get("/kayit/aktar/{bilet}", ver, allow_head=False)
