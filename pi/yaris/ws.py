# Üretilmiş dosya: yaris/sunucu/ws.py değişince python3 -B yaris/arac/pi_kopya.py. Elle düzenleme.
"""Küçük WebSocket (RFC 6455) sunucusu ve istemcisi. Yalnız standart kütüphane: sunucu Mac'te, mini bilgisayarda ve aracın Pi'sinde
ek paket kurmadan çalışır. Yalnız metin iletisi taşır; ileti en çok 1 MB.

    sunucu = await sun("127.0.0.1", 8200, isleyici, http)       isleyici(bag, yol, basliklar): her websocket bağlantısı için bir görev
    bag = await baglan("ws://127.0.0.1:8200/ws")
    await bag.yaz("…");  metin = await bag.oku()                None: bağlantı kapandı"""
import asyncio
import base64
import hashlib
import os
import struct

EN_COK = 1 << 20
GUID = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


class Bag:
    def __init__(self, r, w, maskeli):
        self.r, self.w, self.maskeli, self.kapali = r, w, maskeli, False
        es = w.get_extra_info("peername")
        self.uzak = es[0] if es else ""

    async def oku(self):
        """Sıradaki metin iletisi; bağlantı kapandıysa ya da bozulduysa None."""
        parcalar = []
        try:
            while True:
                b = await self.r.readexactly(2)
                son, kod, n = b[0] & 0x80, b[0] & 0x0F, b[1] & 0x7F
                if b[0] & 0x70:
                    raise ValueError("uzantı yok")
                if n == 126:
                    n = struct.unpack(">H", await self.r.readexactly(2))[0]
                elif n == 127:
                    n = struct.unpack(">Q", await self.r.readexactly(8))[0]
                if n > EN_COK or sum(map(len, parcalar)) + n > EN_COK:
                    raise ValueError("ileti büyük")
                maske = await self.r.readexactly(4) if b[1] & 0x80 else None
                veri = await self.r.readexactly(n)
                if maske:
                    veri = bytes(x ^ maske[i & 3] for i, x in enumerate(veri)) if n < 256 else _maske(veri, maske)
                if kod == 8:
                    await self.kapat()
                    return None
                if kod == 9:
                    await self._cerceve(10, veri)
                    continue
                if kod == 10:
                    continue
                if kod not in (0, 1):
                    raise ValueError("yalnız metin")
                parcalar.append(veri)
                if son:
                    return b"".join(parcalar).decode("utf-8")
        except (asyncio.IncompleteReadError, ConnectionError, ValueError, UnicodeDecodeError, OSError):
            await self.kapat()
            return None

    async def _cerceve(self, kod, veri):
        n = len(veri)
        bas = bytes([0x80 | kod]) + (bytes([n | (0x80 if self.maskeli else 0)]) if n < 126 else bytes([126 | (0x80 if self.maskeli else 0)]) + struct.pack(">H", n) if n < 65536
                                    else bytes([127 | (0x80 if self.maskeli else 0)]) + struct.pack(">Q", n))
        if self.maskeli:
            maske = os.urandom(4)
            bas, veri = bas + maske, _maske(veri, maske)
        self.w.write(bas + veri)

    async def yaz(self, metin):
        if self.kapali:
            return False
        try:
            await self._cerceve(1, metin.encode("utf-8"))
            if self.w.transport.get_write_buffer_size() > 4 * EN_COK:      # okumayan uç: bellek dolmasın
                raise ConnectionError
            return True
        except (ConnectionError, OSError, RuntimeError):
            await self.kapat()
            return False

    async def bosalt(self):
        try:
            await self.w.drain()
        except (ConnectionError, OSError):
            await self.kapat()

    async def kapat(self):
        if self.kapali:
            return
        self.kapali = True
        try:
            self.w.write(bytes([0x88, 0x80 if self.maskeli else 0]) + (os.urandom(4) if self.maskeli else b""))
            self.w.close()
        except (ConnectionError, OSError, RuntimeError):
            pass


def _maske(veri, maske):
    n = len(veri)
    return (int.from_bytes(veri, "big") ^ int.from_bytes((maske * (n // 4 + 1))[:n], "big")).to_bytes(n, "big") if n else b""


async def _istek(r):
    """HTTP isteğinin başı: (yöntem, yol, başlıklar, gövde). Gövde en çok 64 KB."""
    bas = await asyncio.wait_for(r.readuntil(b"\r\n\r\n"), 10)
    if len(bas) > 16384:
        raise ValueError
    satir = bas.decode("latin-1").split("\r\n")
    yontem, yol, _ = satir[0].split(" ", 2)
    b = {}
    for s in satir[1:]:
        if ":" in s:
            k, v = s.split(":", 1)
            b[k.strip().lower()] = v.strip()
    n = int(b.get("content-length", "0") or 0)
    if not 0 <= n <= 65536:
        raise ValueError
    govde = await asyncio.wait_for(r.readexactly(n), 10) if n else b""
    return yontem, yol, b, govde


async def sun(adres, kapi, isleyici, http=None, kaynak_denet=True):
    """isleyici(bag, yol, başlıklar) websocket bağlantısını yürütür. http(yöntem, yol, başlıklar, gövde) → (durum, tür, gövde) ya da None."""
    async def bagla(r, w):
        try:
            yontem, yol, b, govde = await _istek(r)
            if b.get("upgrade", "").lower() == "websocket" and yontem == "GET":
                # Tarayıcıdaki başka bir sayfa bu sunucuya bağlanamasın: Origin varsa bizim adresimiz olmalı. Uygulama Origin yollamaz ya da kendi adresini yollar.
                o = b.get("origin")
                if kaynak_denet and o and o.split("://", 1)[-1] != b.get("host"):
                    raise PermissionError
                anahtar = base64.b64encode(hashlib.sha1(b["sec-websocket-key"].encode() + GUID).digest()).decode()
                w.write(f"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: {anahtar}\r\n\r\n".encode())
                bag = Bag(r, w, False)
                try:
                    await isleyici(bag, yol, b)
                finally:
                    await bag.kapat()
                return
            y = http(yontem, yol, b, govde) if http else None
            if asyncio.iscoroutine(y):
                y = await y
            durum, tur, govde = y or (404, "text/plain; charset=utf-8", "yok")
            govde = govde.encode("utf-8") if isinstance(govde, str) else govde
            w.write(f"HTTP/1.1 {durum} OK\r\nContent-Type: {tur}\r\nContent-Length: {len(govde)}\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n".encode() + govde)
            await w.drain()
        except PermissionError:
            w.write(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, asyncio.TimeoutError, ConnectionError, ValueError, KeyError, OSError):
            pass
        finally:
            try:
                w.close()
            except (ConnectionError, OSError, RuntimeError):
                pass
    return await asyncio.start_server(bagla, adres, kapi, limit=1 << 16)


async def baglan(url, basliklar=None, sure=5.0):
    """ws://adres:kapı/yol → Bag. Bağlanamazsa OSError."""
    if not url.startswith("ws://"):
        raise OSError("yalnız ws://")
    es, _, yol = url[5:].partition("/")
    adres, _, kapi = es.rpartition(":")
    r, w = await asyncio.wait_for(asyncio.open_connection(adres or es, int(kapi) if adres else 80), sure)
    anahtar = base64.b64encode(os.urandom(16)).decode()
    ek = "".join(f"{k}: {v}\r\n" for k, v in (basliklar or {}).items())
    w.write(f"GET /{yol} HTTP/1.1\r\nHost: {es}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {anahtar}\r\nSec-WebSocket-Version: 13\r\n{ek}\r\n".encode())
    try:
        bas = await asyncio.wait_for(r.readuntil(b"\r\n\r\n"), sure)
    except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, asyncio.TimeoutError) as h:
        w.close()
        raise OSError("sunucu yanıt vermedi") from h
    if b" 101 " not in bas.split(b"\r\n", 1)[0]:
        w.close()
        raise OSError("websocket kabul edilmedi: " + bas.split(b"\r\n", 1)[0].decode("latin-1"))
    return Bag(r, w, True)
