# -*- coding: utf-8 -*-
"""Ön karttaki kısa menzilli radyo (ESP-NOW) ile Pi'nin arası: anahtarlar, kart ayarı, kutu eşleme (../kapisma.md § 2).

Kimlik doğrulamayı ve STOP kararını KART yapar (bolge/src/radyo.h): Pi çökse de düğme çalışır. Pi yalnız ayarı yollar ve olayları okur.
İki anahtar vardır: araç anahtarı (yalnız bu araç ve STOP düğmesi) ve saha anahtarı (aynı yerde oynayan araçlar ve kutular; hiçbir
paketi aracı durduramaz). SimKart, kartın Python eşidir: --sim ve testler kullanır; test_radyo.py onu C++ çekirdekle karşılaştırır."""
import collections
import hashlib
import json
import logging
import os
import re
import secrets
import socket
import time
from pathlib import Path

log = logging.getLogger("zifyr")

IM, SURUM, YUK, BOY = 0x5A, 1, 5, 25
RT_ARAC, RT_DAVET, RT_STOP, RT_HEDEF, RT_KAPI, RT_KUTU, RT_ISIK, RT_VURUS = range(1, 9)
RA_FREN, RA_SERT, RA_STOP, RA_GERI = 1, 2, 4, 8
KT_HEDEF, KT_KAPI, KT_ISIK, KT_STOP = 1, 2, 3, 4
KB_PIL, KB_ENGEL = 1, 2
IR_KIRMIZI, IR_SARI, IR_YESIL = 1, 2, 3
SK_KAPALI, SK_DUGME, SK_SINYAL = 0, 1, 2
RB_AYARLI, RB_DUGME, RB_BASILI, RB_KESIK, RB_PIL = 1, 2, 4, 8, 16
ESTOP_RADYO, ESTOP_KESIK = 0x52, 0x53
KESIK_S, BASILI_S, DAVET_S, YAY_S, PI_S, TAZE = 1.0, 0.5, 0.2, 0.1, 0.6, 6
FT_RADYO, FT_IR_ALICI = 256, 512                             # CAPS özellik bitleri (bolge/src/harita.h)
TUR_AD = {"hedef": KT_HEDEF, "kapi": KT_KAPI, "isik": KT_ISIK, "stop": KT_STOP}
KANAL = 6
M64 = (1 << 64) - 1
_ALFABE = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"                 # I, O, 0, 1 yok: yanlış okunmasın


def siphash(k, p):
    """SipHash-2-4 (radyo.h sipHash ile aynı)."""
    k0, k1 = int.from_bytes(k[:8], "little"), int.from_bytes(k[8:16], "little")
    a, b, c, d = k0 ^ 0x736f6d6570736575, k1 ^ 0x646f72616e646f6d, k0 ^ 0x6c7967656e657261, k1 ^ 0x7465646279746573

    def rol(x, n):
        return (x << n | x >> (64 - n)) & M64

    def tur(a, b, c, d, n):
        for _ in range(n):
            a = (a + b) & M64; b = rol(b, 13) ^ a; a = rol(a, 32)                            # noqa: E702
            c = (c + d) & M64; d = rol(d, 16) ^ c                                            # noqa: E702
            a = (a + d) & M64; d = rol(d, 21) ^ a                                            # noqa: E702
            c = (c + b) & M64; b = rol(b, 17) ^ c; c = rol(c, 32)                            # noqa: E702
        return a, b, c, d
    son = len(p) // 8 * 8
    for m in [int.from_bytes(p[i:i + 8], "little") for i in range(0, son, 8)] + [int.from_bytes(p[son:].ljust(7, b"\0") + bytes([len(p) & 255]), "little")]:
        a, b, c, d = tur(a, b, c, d ^ m, 2)
        a ^= m
    a, b, c, d = tur(a, b, c ^ 0xFF, d, 4)
    return a ^ b ^ c ^ d


def paket(anahtar, tip, kimlik, acilis, sira, yuk):
    g = bytes([IM, SURUM << 4 | tip]) + kimlik.to_bytes(2, "little") + acilis.to_bytes(4, "little") + sira.to_bytes(4, "little") + bytes(yuk).ljust(YUK, b"\0")
    return g + siphash(anahtar, g).to_bytes(8, "little")


def coz(anahtar, p):
    """(tip, kimlik, (açılış, sıra), yük) ya da None: bizim değil, bozuk ya da başka anahtarla."""
    if len(p) != BOY or p[0] != IM or p[1] >> 4 != SURUM or not secrets.compare_digest(siphash(anahtar, p[:-8]).to_bytes(8, "little"), bytes(p[-8:])):
        return None
    i = int.from_bytes
    return p[1] & 15, i(p[2:4], "little"), (i(p[4:8], "little"), i(p[8:12], "little")), bytes(p[12:17])


class Verici:
    def __init__(self, kimlik, acilis):
        self.kimlik, self.acilis, self.sira = kimlik, acilis, 0

    def __call__(self, anahtar, tip, yuk):
        self.sira += 1
        return paket(anahtar, tip, self.kimlik, self.acilis, self.sira, yuk)


# ---- anahtarlar -------------------------------------------------------------
def saha_kodu(uret=secrets.choice):
    return "".join(uret(_ALFABE) for _ in range(16))


def kod_duzelt(k):
    """Elle yazılan saha kodu: küçük harf, boşluk ve tire kabul. Dönüş: 16 harf ya da None."""
    k = re.sub(r"[\s-]", "", str(k)).translate(str.maketrans({"ı": "I", "i": "I", "İ": "I"})).upper()
    return k if len(k) == 16 and all(c in _ALFABE for c in k) else None


def saha_anahtari(kod):
    return hashlib.sha256(b"zifyr-saha:" + kod.encode()).digest()[:16]


class Anahtarlar:
    """Diskte 0600 dosya. Araç anahtarı ekrana hiç çıkmaz: düğmeye USB kablosundan yazılır. Bozuk dosya: STOP kipi bilinemez, sürüş kilitlenir."""

    def __init__(self, yol):
        self.yol, self.bozuk = Path(yol), False
        self.v = {"kimlik": 0, "saha": "", "arac": "", "kip": SK_KAPALI}
        try:
            d = json.loads(self.yol.read_text(encoding="utf-8"))
            if not (isinstance(d["kimlik"], int) and 0 < d["kimlik"] < 65536 and kod_duzelt(d["saha"]) == d["saha"] and d["kip"] in (0, 1, 2)
                    and (d["arac"] == "" and d["kip"] == 0 or re.fullmatch("[0-9a-f]{32}", d["arac"]))):
                raise ValueError("alan")
            self.v = {k: d[k] for k in self.v}
        except FileNotFoundError:
            self.v.update(kimlik=1 + secrets.randbelow(65535), saha=saha_kodu())
            self.yaz()
        except (OSError, ValueError, KeyError, TypeError) as exc:
            log.error("Radyo anahtarları okunamadı (%s)", exc)
            self.bozuk = True
            self.v.update(kimlik=1 + secrets.randbelow(65535), saha=saha_kodu())

    def yaz(self, **k):
        yeni = {**self.v, **k}
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        g = self.yol.with_suffix(".yeni")
        fd = os.open(g, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(yeni, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(g, self.yol)
        self.v, self.bozuk = yeni, False

    @property
    def arac(self):
        return bytes.fromhex(self.v["arac"]) if self.v["arac"] else bytes(16)

    @property
    def saha(self):
        return saha_anahtari(self.v["saha"])


# ---- kart ayarı ----------------------------------------------------------------
def ayar_kareleri(a, crc16, kanal=KANAL):
    """RADYO_CFG yükleri ve özetleri (radyo.h RadyoKart::ayar)."""
    ham = a.v["kimlik"].to_bytes(2, "little") + bytes([kanal, a.v["kip"]]) + a.arac + a.saha
    oz = crc16(ham)
    return [bytes([0]) + ham[:4]] + [bytes([1 + i]) + ham[4 + 7 * i:11 + 7 * i] for i in range(5)] + [bytes([15]) + oz.to_bytes(2, "little")], oz


class SimKart:
    """Ön karttaki RadyoKart'ın eşi. hava: f(paket) → yayımla. Zamanlar saniye."""

    def __init__(self, acilis=1, hava=None):
        self.acilis, self.hava_ = acilis, hava or (lambda p: None)
        self.ham, self.ozet, self.ayarli, self.kip = bytearray(36), 0, False, 0
        self.now = self.kuruldu = 0.0
        self.gorulen, self.olay, self.bildir = {}, [], False
        self.al = self.ret = 0
        self.haber = self.haber_at = None
        self.vurus, self.vurus_kac = None, 0
        self.t_haber = self.t_davet = self.t_vurus = -1.0
        self.davet = 0
        self.oku, self.ir = (lambda: ()), (lambda kod: None)      # benzetim havası (HavaUdp): gelen paketler ve kızılötesi atışlar
        self._dugme_sil()

    def _dugme_sil(self):
        self.dugme, self.duyuldu, self.basili, self.pil = None, None, None, False

    def ayar(self, d, crc16):
        if d[0] == 0 and len(d) >= 5:
            self.ham[:4] = d[1:5]
        elif 1 <= d[0] <= 5:
            for i, b in enumerate(d[1:8]):
                if (k := (d[0] - 1) * 7 + i) < 32:
                    self.ham[4 + k] = b
        elif d[0] == 15 and len(d) >= 3:
            oz = crc16(bytes(self.ham))
            if oz != int.from_bytes(d[1:3], "little") or self.ayarli and oz == self.ozet:
                return
            if not self.ayarli or bytes(self.ham[4:20]) != self.arac:
                self._dugme_sil()
            self.verici = Verici(int.from_bytes(self.ham[:2], "little"), self.acilis)
            self.kip, self.arac, self.saha = min(self.ham[3], SK_SINYAL), bytes(self.ham[4:20]), bytes(self.ham[20:36])
            self.ozet, self.ayarli, self.bildir, self.kuruldu = oz, True, True, self.now

    def yay(self, d):
        if not self.ayarli or len(d) < 6:
            return
        if d[0] == RT_ARAC:
            self.haber, self.haber_at = bytes(d[1:6]), self.now
        elif d[0] == RT_VURUS:
            self.vurus, self.vurus_kac = bytes(d[1:6]), 5

    def havadan(self, p):
        if not self.ayarli or len(p) != BOY or p[0] != IM or p[1] >> 4 != SURUM:
            return
        tip = p[1] & 15
        q = coz(self.arac if tip == RT_STOP else self.saha, p)
        if tip == RT_STOP:
            if self.kip == SK_KAPALI or q is None or self.dugme is not None and q[2] <= self.dugme:
                self.ret += 1
                return
            taze = 0 <= self.davet - int.from_bytes(q[3][:4], "little") < TAZE
            if q[3][4] & 1:
                self.basili = self.now
            elif not taze:
                self.ret += 1
                return
            else:
                self.basili = None
            self.dugme, self.bildir, self.al = q[2], True, self.al + 1
            if taze:
                self.duyuldu, self.pil = self.now, bool(q[3][4] & 2)
            return
        if tip == RT_DAVET or q is None or q[1] == self.verici.kimlik or q[2] <= self.gorulen.get(q[1], (0, 0)):
            self.ret += 1
            return
        self.gorulen[q[1]] = q[2]
        self.al += 1
        if len(self.olay) < 15:
            self.olay.append(bytes([tip]) + q[1].to_bytes(2, "little") + q[3])

    def adim(self, now):
        self.now = now
        for p in self.oku():
            self.ir(p[1]) if len(p) == 2 and p[0] == 0x49 else self.havadan(p)
        if not self.ayarli:
            return
        if self.duyuldu is not None and now - self.duyuldu > KESIK_S:
            self.duyuldu, self.bildir = None, True
        if self.basili is not None and now - self.basili > BASILI_S:
            self.basili, self.bildir = None, True
        if self.kip != SK_KAPALI and now >= self.t_davet:
            self.t_davet = now + DAVET_S
            self.davet = self.davet + 1 if self.davet else ((self.acilis << 16) + 1) & 0xFFFFFFFF
            self.hava_(self.verici(self.arac, RT_DAVET, self.davet.to_bytes(4, "little") + bytes([self.basili is not None])))
        if self.haber_at is not None and now - self.haber_at > PI_S:
            self.haber_at = None
        if self.haber_at is not None and now >= self.t_haber:
            self.t_haber = now + YAY_S
            self.hava_(self.verici(self.saha, RT_ARAC, self.haber))
        if self.vurus_kac and now >= self.t_vurus:
            self.t_vurus, self.vurus_kac = now + 0.04, self.vurus_kac - 1
            self.hava_(self.verici(self.saha, RT_VURUS, self.vurus))

    def dur(self):
        if not self.ayarli or self.kip == SK_KAPALI:
            return 0
        if self.basili is not None:
            return ESTOP_RADYO
        return ESTOP_KESIK if self.kip == SK_SINYAL and self.duyuldu is None and self.now - self.kuruldu > KESIK_S else 0

    def durum(self):
        yas = 255 if self.duyuldu is None else min(255, int((self.now - self.duyuldu) * 100))
        b = (RB_AYARLI * self.ayarli | RB_DUGME * (self.duyuldu is not None) | RB_BASILI * (self.basili is not None) | RB_KESIK * (self.dur() == ESTOP_KESIK) | RB_PIL * self.pil)
        return bytes([b, self.kip, yas]) + (self.ozet if self.ayarli else 0).to_bytes(2, "little") + bytes([self.al & 255, self.ret & 255])


# ---- benzetim havası ------------------------------------------------------------
class Hava:
    """Aynı süreçteki kartlar ve kutular (testler). kayip: 0…1 paket kaybı."""

    def __init__(self, kayip=0.0, zar=None):
        self.dinleyen, self.kayip, self.zar = [], kayip, zar

    def bagla(self, al):
        self.dinleyen.append(al)

        def yay(p):
            for f in list(self.dinleyen):
                if f is not al and not (self.kayip and self.zar.random() < self.kayip):
                    f(p)
        return yay


class HavaUdp:
    """Aynı bilgisayardaki ayrı süreçler (iki --sim araç): 127.0.0.1'de 16 kapı, her paket hepsine. Dışarı çıkmaz."""
    ILK, KAC = 47800, 16

    def __init__(self, ilk=None):
        self.ilk = ilk or int(os.environ.get("ZIFYR_HAVA", self.ILK))
        for k in range(self.ilk, self.ilk + self.KAC):
            self.s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                self.s.bind(("127.0.0.1", k))
                break
            except OSError:
                self.s.close()
        else:
            raise OSError("Benzetim havası dolu: en çok 16 araç ve kutu")
        self.kapi = k
        self.s.setblocking(False)

    def yay(self, p):
        for k in range(self.ilk, self.ilk + self.KAC):
            if k != self.kapi:
                try:
                    self.s.sendto(p, ("127.0.0.1", k))
                except OSError:
                    pass

    def oku(self):
        o = []
        while len(o) < 64:
            try:
                o.append(self.s.recv(64))
            except ConnectionError:                          # kapısı kapanan komşu
                continue
            except OSError:
                break
        return o

    def kapat(self):
        self.s.close()


# ---- kutu eşleme (USB kablosu) ------------------------------------------------------
class KutuYok(Exception):
    pass


def esle_satiri(anahtar, kanal=KANAL):
    return f"ESLE {anahtar.hex()} {kanal}\n".encode()


def kutu_esle(kapilar, ac, a, stop_anahtari, bekle=1.5, saat=time.monotonic):
    """Araca USB ile takılan kutuyu bulur ve anahtarını yazar. ac(yol) → seri kapı (readline, write, close). Dönüş: (tür, kimlik).
    Kutu olduğunu söylemeyen aygıta anahtar yazılmaz; STOP düğmesine saha anahtarı, kutuya araç anahtarı gitmez."""
    for yol in kapilar:
        try:
            s = ac(yol)
        except (OSError, ValueError):
            continue
        try:
            def sor(satir, desen):
                s.write(satir)
                son = saat() + bekle
                while saat() < son:
                    if m := re.fullmatch(desen, s.readline().decode("ascii", "replace").strip()):
                        return m
                return None
            m = sor(b"\n?\n", r"ZIFYR-KUTU (hedef|kapi|isik|stop) (\d{1,5}) (radyo-yok|esli|bos)")
            if not m:
                continue
            if m[3] == "radyo-yok":
                raise KutuYok("Kutunun radyosu çalışmıyor")
            if not sor(esle_satiri(stop_anahtari if m[1] == "stop" else a.saha), "TAMAM"):
                raise KutuYok("Kutu anahtarı kaydedemedi. Kabloyu çıkarıp yeniden tak")
            return m[1], int(m[2])
        except (OSError, ValueError):
            continue
        finally:
            s.close()
    raise KutuYok("USB’de kutu bulunamadı. Kutuyu veri taşıyan bir kabloyla araca tak")


SAHTE_KAPI = range(47820, 47836)                             # benzetim: "USB'ye takılı" sahte kutuların kapıları; onları açan program henüz yok


class SahteKutu:
    """Benzetim: seri kapı yerine localhost bağlantısı."""

    def __init__(self, yol):
        self.s = socket.create_connection(("127.0.0.1", int(yol)), 0.3)
        self.s.settimeout(1.0)
        self.f = self.s.makefile("rb")

    def write(self, b):
        self.s.sendall(b)

    def readline(self):
        return self.f.readline()

    def close(self):
        self.f.close()
        self.s.close()


# ---- ZoneLink'e bağ -----------------------------------------------------------------
class Baglanti:
    """ZoneLink'in tuttuğu taraf (kopru iş parçacığında çağrılır): kart ayarını kurar, gelenleri kuyruğa koyar, STOP kilidini söyler."""
    BAYAT_S = 1.5
    KIMLIK = {"RADYO": 0x210, "IR": 0x218, "DURUM": 0x440}

    def __init__(self, anahtarlar, crc16, ir=True):
        self.a, self.crc16, self.ir_var = anahtarlar, crc16, ir
        self.durum, self.durum_at, self.ozellik = None, -1e9, 0
        self.olay = collections.deque(maxlen=200)            # (an, tip, gönderen, yük) | (an, "ir", bölge, kod)
        self.giden = collections.deque(maxlen=20)
        self._cfg_at, self._ir_say = -1e9, {}

    @property
    def ozet(self):
        return ayar_kareleri(self.a, self.crc16)[1]

    def kurulu(self, now):
        d = self.durum
        return bool(d and d[0] & RB_AYARLI and now - self.durum_at <= self.BAYAT_S and int.from_bytes(d[3:5], "little") == self.ozet)

    def yay(self, tip, yuk):
        self.giden.append(bytes([tip]) + bytes(yuk).ljust(YUK, b"\0"))

    def adim(self, now, ozellik):
        """ozellik: eşleşmiş ön kartın CAPS bitleri ya da None (kart yok). Dönüş: [("cfg" | "yay", veri)]."""
        self.ozellik = ozellik or 0
        if ozellik is None or not ozellik & FT_RADYO:
            self.giden.clear()
            return []
        out = []
        if not self.kurulu(now) and now - self._cfg_at >= 0.5:
            self._cfg_at = now
            out += [("cfg", k) for k in ayar_kareleri(self.a, self.crc16)[0]]
        while self.giden:
            out.append(("yay", self.giden.popleft()))
        return out

    def kare(self, taban, bolge, d, now):
        if taban == self.KIMLIK["DURUM"] and len(d) >= 7:
            self.durum, self.durum_at = bytes(d), now
        elif taban == self.KIMLIK["RADYO"] and len(d) >= 8:
            self.olay.append((now, d[0], int.from_bytes(d[1:3], "little"), bytes(d[3:8])))
        elif taban == self.KIMLIK["IR"] and len(d) >= 2 and self.ir_var:
            if self._ir_say.get(bolge) != d[1]:
                self._ir_say[bolge] = d[1]
                self.olay.append((now, "ir", bolge, d[0]))

    def kilit(self, now):
        """Sürüşü kilitleyen neden ya da None. Düğme isteniyor ama kart onu dinlemiyorsa araç yürümez: çalışmayan STOP'a güvenilmesin."""
        if self.a.bozuk:
            return "kablosuz STOP ayarı okunamadı, düğmeyi yeniden eşleştir"
        if self.a.v["kip"] == SK_KAPALI:
            return None
        if not self.kurulu(now):
            return "kablosuz STOP çalışmıyor (ön kart yanıt vermiyor)"
        if self.durum[0] & RB_BASILI:
            return "cepteki STOP düğmesi basılı"
        if self.durum[0] & RB_KESIK:
            return "cepteki STOP düğmesi duyulmuyor"
        return None

    def dugme(self, now):
        """Ekrana: STOP düğmesinin hâli."""
        d, kip = self.durum, self.a.v["kip"]
        canli = self.kurulu(now)
        return {"kip": kip, "esli": bool(self.a.v["arac"]), "kart": canli, "duyuluyor": canli and bool(d[0] & RB_DUGME), "basili": canli and bool(d[0] & RB_BASILI),
                "kesik": canli and bool(d[0] & RB_KESIK), "pil": canli and bool(d[0] & RB_PIL)}
