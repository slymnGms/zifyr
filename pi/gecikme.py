# -*- coding: utf-8 -*-
"""Kamera görüntüsünün gecikmesi (kumanda-ve-ekran.md): karenin Pi'ye geldiği andan telefonun onu TAMAMEN aldığını onayladığı ana kadar.

Telefondan yardım istemez: karenin baytları, çekirdeğin gönderme kuyruğundan (gönderilmemiş + onaylanmamış) çıkınca alınmış sayılır.
Yavaş Wi-Fi'de kareler bu kuyrukta birikir; gecikmenin asıl nedeni odur. Sayıya girmeyenler: kameranın pozlaması (kare Pi'ye gelmeden
önce) ve telefonun kareyi çözüp çizmesi. Kamera takılırsa son karenin yaşı büyür, yani gecikme de büyür.
Komutun gidiş dönüşü burada değil: telefon ping yollar, pong gelene kadar geçeni ölçer (surus-gecikme.js)."""
import asyncio
import collections
import fcntl
import socket
import struct
import sys
import termios
import time

ADIM_S, PENCERE_S = 0.015, 2.0
SO_NWRITE = 0x1024                                           # macOS: gönderme kuyruğundaki bayt (benzetim bilgisayarı)


def kuyruk_bayt(tasima):
    """Yazılmış ama karşı tarafın onaylamadığı bayt; ölçülemiyorsa None."""
    s = tasima.get_extra_info("socket") if tasima else None
    if s is None or tasima.is_closing():
        return None
    try:
        if sys.platform == "darwin":
            n = s.getsockopt(socket.SOL_SOCKET, SO_NWRITE)
        else:
            n = struct.unpack("i", fcntl.ioctl(s.fileno(), termios.TIOCOUTQ, b"\0" * 4))[0]
    except (OSError, ValueError):
        return None
    return n + tasima.get_write_buffer_size()


class Akis:
    """Bir telefona giden bir kamera akışı."""

    def __init__(self, adres, yon, oku, saat=time.monotonic):
        self.adres, self.yon, self.oku, self.saat = adres, yon, oku, saat
        self.yolda = collections.deque()                     # (bayt, karenin zamanı)
        self.ornek = collections.deque()                     # (şimdi, gecikme sn)
        self.son_t = None                                    # telefonun aldığı en yeni karenin zamanı

    def yazildi(self, bayt, kare_t):
        if kare_t is not None:
            self.yolda.append((bayt, kare_t))
            while len(self.yolda) > 500:
                self.yolda.popleft()

    def adim(self):
        kalan, now = self.oku() if self.yolda else 0, self.saat()
        if kalan is None:                                    # kuyruk okunamıyor: uydurma, ölçülmedi say
            self.yolda.clear()
            return
        n, sonra = len(self.yolda), 0
        for bayt, _ in reversed(self.yolda):                 # arkasındaki baytlar kuyruğu dolduruyorsa bu kare alınmıştır
            if sonra >= kalan:
                break
            sonra, n = sonra + bayt, n - 1
        for _ in range(n):
            _, t = self.yolda.popleft()
            self.ornek.append((now, now - t))
            self.son_t = t if self.son_t is None else max(self.son_t, t)
        while self.ornek and now - self.ornek[0][0] > PENCERE_S:
            self.ornek.popleft()

    def ozet(self):
        """{"ms", "kare"} ya da None. ms: son 2 sn'nin ortancası; yolda daha uzun bekleyen kare varsa onun yaşı."""
        now, d = self.saat(), sorted(x for _, x in self.ornek)
        orta = d[len(d) // 2] if d else None
        if self.yolda:
            yas = now - self.yolda[0][1]
            orta = yas if orta is None or yas > max(2 * orta, orta + 0.1) else orta
        return None if orta is None else {"ms": round(orta * 1000), "kare": round(len(d) / PENCERE_S)}


class Gecikme:
    def __init__(self):
        self.akislar, self._is = [], None

    def ac(self, request, yon):
        a = Akis(request.remote, yon, lambda: kuyruk_bayt(request.transport))
        self.akislar.append(a)
        if self._is is None or self._is.done():
            self._is = asyncio.ensure_future(self._izle())
        return a

    def kapat(self, a):
        if a in self.akislar:
            self.akislar.remove(a)

    async def _izle(self):
        while self.akislar:
            await asyncio.sleep(ADIM_S)
            for a in list(self.akislar):
                a.adim()

    def son_kare(self, adres, yon):
        """Bu telefonun aldığı en yeni karenin zamanı; akış yoksa ya da daha kare gitmediyse None."""
        return max((a.son_t for a in self.akislar if a.adres == adres and a.yon == yon and a.son_t is not None), default=None)

    def ozet(self, adres):
        """Bu telefona giden akışlar; aynı yönde birden çoksa en yeni açılan."""
        o = {a.yon: a.ozet() for a in self.akislar if a.adres == adres}
        return {k: v for k, v in o.items() if v}
