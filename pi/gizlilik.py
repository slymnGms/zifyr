# -*- coding: utf-8 -*-
"""Gizlilik düğmesi (../cekimler.md): açıkken hiçbir kamera karesi diske ya da ağa çıkmaz.

Kameraya bakan her modül aracın kamerasını buradaki Perde'nin arkasından görür. Perde inikken kare yoktur: canlı görüntü, kayıt,
fotoğraf, nöbet, işaret tanıma ve takip aynı anda görmez olur. Bellekte dönen eski kareler de silinir. Kamera işlemi çalışmayı
sürdürür, gelen kare atılır; bu yüzden kameranın kendi ışığı yanık kalabilir. Seçim kalıcıdır: araç yeniden açılınca da kapalı kalır,
kaydı okunamazsa perde inik başlar.

Işık: ön ve arkada ortası karanlık iki mor nokta çifti. Kayıt ışığı bunun tersidir: ortada iki kırmızı nokta (nobet.ISIK)."""
import base64
import logging
import threading
import time

import kalici
import yerler

log = logging.getLogger("zifyr")
ISIK = (0.30, 0.0, 0.42)
KAYIT_ISIK = (0.55, 0.0, 0.0)            # nobet.ISIK ile aynı: ortada iki sabit kırmızı = kamera kaydediyor
KAPALI = "Gizlilik açık, kameralar kapalı"
# Canlı görüntünün yerine giden tek kare (üstü çizili kamera): eski telefon ekranında son görüntü donup kalmasın
YER_TUTUCU = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDABsSFBcUERsXFhceHBsgKEIrKCUlKFE6PTBCYFVlZF9VXVtqeJmBanGQc1tdhbWGkJ6jq62rZ4C8ybqmx5moq6T/wAALCADwAU"
    "ABAREA/8QAGgABAQEBAQEBAAAAAAAAAAAAAAQFAwIBBv/EADkQAQABAgMCCQsEAwEBAAAAAAABAgMEBREh0RIVMTRBUmGRsRMiUVNjcXKBosHhMkOC8BSh8SNi/9oACAEB"
    "AAA/APzwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAqwOX3sb"
    "X5kaW4nSqueSN7hftV2L1dq5GlVE6S8AAAAAAAAAAAANTLMorxHAvX/Nsztinpq3R/e1oYzMMPltuMPZoiblNPm0RyU+/xfn8Rfu4m55S9XNdWmmrmAAAAAAAAow2BvYin"
    "hURFNPWqnZLvxTiOvb753HFOI69vvnccU4jr2++dxxTiOvb753HFOI69vvnccU4jr2++dxxTiOvb753HFOI69vvnc83Msu26JrruWqaY5ZmZ3JKbdVdzgW4m5V0RTEzq3s"
    "uymjC6YjFVUzXTGvBnko7delyzPOf12MLPZN2J79N//WLVVNVU1VTMzM6zM9L4AAAAAAAA7YO1F/FW7dXJM7flta2OxX+Hboi3RGtWymOiIhFxtiOpb7p3nG2I6lvunecb"
    "YjqW+6d5xtiOpb7p3nG2I6lvunecbYjqW+6d5xtiOpb7p3nG2I6lvune80/5ma3OBTETTTtmI2U09v8Ae1t2cPhMpseUrqiJmIpquTy1e6N3oY2Y5pcxmtumOBZ12R01e9"
    "Jes12Zpi5Gk1U8LTphzAAAAAAAAFWWc/t/PwlVnf7P8vsywHe1g8RdjWi1Vpy6zs1732vA4qiNZs1T8O3wTtDLcqrxseUrmbdmJ5dNtXu3tjE4rC5Vapt0UREzGsUUdPbO"
    "9+dxWKvYu5Nd6uZ27I6KfdCjJ4icXVMxE6UTMdm2H3OedU/BHjKAAAAAAAAAVZZz+38/CVWd/s/y+zLBrZdgOBpevR53LTTPR2z2vd/NbVuqabdM3JidNddI7017M71+It"
    "2aJomqdNk6zPZC3LslinS7jI86J2W9YmPn6XrMs5i1PksJNNdWm2vliPd6ZYNVU1VTVVMzMzrMz0vi/JudVfBPjBnPOqfgjxlAAAAAAAAAKss5/b+fhKrO/wBn+X2ZY74K"
    "3F3F26J0011nWNddNrSze9NuxTbpmYmuduno6Y/3DLw2HuYq9Fq1TrVPdEemX6DB4DD5bZ8vemmblMa1XJ5I7I/uvgzcxze5idbdjhW7MxpOvLVuZ1y3XamIuUzTMxrETy"
    "vIvybnVXwT4wZzzqn4I8ZQAAAAAAAACrLOf2/n4Sqzv9n+X2ZY6Ye9Ni9TdiImaddIn3LMNg8Tml6btyZoo0/XMbPdHpbFy9hcowvAp01iNYo186qfTO9gY7HXsbcmquZi"
    "jXzaInZH57XfKMPFy5VdrjWKP06xs1/vi8ZvXFWM0jXzaYifH7ohfk3OqvgnxgznnVPwR4ygAAAAAAAAFWWc/t/PwlVnf7P8vsyxs5bk01z5TGUTFOnm29dJntn0Ksfm1r"
    "CU+Rw0U13KZ4Omnm0aMS3bv4+/VVrwqp21VVckKrWUVzP/AK3aYj/526qsVibWBsxRbpjhaebR95YldU11zVVOs1TrMvgvybnVXwT4wZzzqn4I8ZQAAAAAAAACrLOf2/n4"
    "Sqzv9n+X2Ztq1XeuU27dM1V1TpEQ/RYDKrOCpm7fmmu5Ea8KY2UaejeizLOZux5LCTVRTrtr5Jn3eiGQqsZhfsUcCngTTHJE08nc915piao0jgUdtMb0dVVVdU1V1TVM9M"
    "zrL4C/JudVfBPjBnPOqfgjxlAAAAAAAAAOuEvRh8RTdmJng67I9yqzYxea3YqmdLdM6TV0U+6On/jaopweUYafO0127Z1qr/urCx2Pv4+ummY0pifNop9P3l54uxfqvqje"
    "cXYv1X1RvOLsX6r6o3nF2L9V9Ubzi7F+q+qN5xdi/VfVG84uxfqvqjecXYv1X1RvW5Zg7ti5VcuxFOscGKddfmkza5TcxelM68CmKZ9/9lGAAAAAAAANTLMorxHAvX/Nsz"
    "tinpq3R/e1oYzMMPltuMPZoiblNPm0RyU+/wAX5/EX7uJueUvVzXVppq74PGUYWmdLHCrnlq4X+uRTxx7D6/wccew+v8HHHsPr/Bxx7D6/wccew+v8HHHsPr/Bxx7D6/wc"
    "cew+v8OV/NblyiabdEW9eWddZ+SAAAAAAAAB6ooruVxRbpqqqnkimNZlvZdlNGF0xGKqpmumNeDPJR269Llmec/rsYWeybsT36b/APrFqqmqqaqpmZmdZmel8AAAAAAAAA"
    "AAB2wmJrwmIpu0TOydsa/qjphTmOaXMZrbpjgWddkdNXvQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAD/9k=")


class Perde:
    """Bir kameranın önü. kare, bekleme, fotoğraf ve ham akış perdeden geçer; öbür her şey (ölçüler, close, ayarlar) kameranındır."""

    def __init__(self, cam, g):
        object.__setattr__(self, "_cam", cam)
        object.__setattr__(self, "_g", g)

    @property
    def gizli(self):
        return self._g.acik

    @property
    def frame(self):
        return None if self._g.acik else self._cam.frame

    def wait(self, timeout=1.0):
        if self._g.acik:
            time.sleep(min(timeout, 0.2))
            return None
        f = self._cam.wait(timeout)
        return None if self._g.acik else f

    def _foto(self):
        if self._g.acik:
            raise OSError(KAPALI)
        j = self._cam.foto()
        if self._g.acik:                                     # çekim sürerken perde indi
            raise OSError(KAPALI)
        return j

    def __getattr__(self, ad):
        x = getattr(self._cam, ad)                           # yoksa AttributeError: hasattr(kamera, "foto") soruları doğru kalır
        return self._foto if ad == "foto" else Perde(x, self._g) if ad == "ham" and x is not None else x

    def __setattr__(self, ad, x):
        setattr(self._cam, ad, x)


class Gizlilik:
    def __init__(self, dizin=None):
        self.kayit = kalici.Kalici(dizin or yerler.yol("~/.config/zifyr"), "gizlilik", lambda v: {"acik": v["acik"] is not False})
        self.acik = self.kayit.durum == "bozuk" or bool(self.kayit.veri and self.kayit.veri["acik"])
        self.kapanirken = []                                 # perde inince çağrılır: tamponu boşalt, süren çekimi bitir
        self.kilit = threading.Lock()

    def ayarla(self, acik):
        with self.kilit:
            if self.acik == acik:
                return
            self.acik = acik
            self.kayit.yaz({"acik": acik})
        log.warning("Gizlilik %s", "AÇIK: kameralar kapalı" if acik else "kapalı")
        if acik:
            for f in self.kapanirken:
                try:
                    f()
                except Exception:                            # biri hata verse de perde iniktir, ötekiler de boşaltılsın
                    log.exception("Gizlilik: tampon boşaltılamadı")

    def isik(self, out, px, kayit=False):
        """LED karesinin en son katı. kayit: sürüş videosu yazılıyor (yalnız ön kamera)."""
        if not (self.acik or kayit):
            return out
        out = list(out)
        for bolge in ("v", "tail") if self.acik else ("v",):
            orta = sorted((i for i, q in enumerate(px) if q[0] == bolge), key=lambda i: abs(px[i][4]))[:6]
            for n, i in enumerate(orta):
                if self.acik:
                    out[i] = (0.0, 0.0, 0.0) if n < 2 else ISIK
                elif n < 2:
                    out[i] = KAYIT_ISIK
        return out


def kur(pilot, on, arka, dizin=None, yan=None):
    """Kameraları perdenin arkasına alır. yan: yan ayna kameraları, sözlükte yerinde değişir. Dönüş: (ön, arka). Kamerasız araçta düğme yoktur."""
    if not (on or arka or yan):
        return on, arka
    g = pilot.gizlilik = Gizlilik(dizin)
    for y, c in (yan or {}).items():
        yan[y] = Perde(c, g)
    return tuple(Perde(c, g) if c else None for c in (on, arka))


def kutuya_bagla(g, kutu):
    """Kara kutu: tampondaki kareler silinir, arada gelen ya da sırada bekleyen kare yazılmaz. Ölçümler sürer."""
    ekle = kutu.goruntu
    kutu.goruntu = lambda yon, t, jpeg: None if g.acik else ekle(yon, t, jpeg)
    kutu.gizli = lambda: g.acik

    def bosalt():
        with kutu.kilit:
            kutu.kare.clear()
            kutu.kare_boy = 0
    g.kapanirken.append(bosalt)


def web_kur(app, g):
    """POST /gizlilik {"acik": bool}: misafir listesinde yok, yalnız sahibe açık."""
    from aiohttp import web

    async def ayarla(req):
        if req.headers.get("X-Zifyr") != "1":
            raise web.HTTPForbidden(text="İzin yok")
        try:
            d = await req.json()
            acik = d["acik"]
        except (ValueError, KeyError, TypeError):
            acik = None
        if not isinstance(acik, bool):
            raise web.HTTPBadRequest(text="İstek anlaşılmadı")
        g.ayarla(acik)
        return web.json_response({"acik": g.acik})

    async def kapat(app):
        g.kayit.kapat(1.0)
    app.router.add_post("/gizlilik", ayarla)
    app.on_cleanup.append(kapat)
