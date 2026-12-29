#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zifyr masa bilgisayarının tam ekran denetim paneli (laptop/README.md). Yalnız klavye, UEFI düzeninde: üstte sekmeler, solda ayarlar, sağda canlı durum.

  python3 laptop/masaustu.py            açılış denetimiyle
  python3 laptop/masaustu.py --hizli    denetim beklemeden

Yazılan her satır ölçülen bir şeydir: bilinmeyen değer "–" görünür, uydurulmaz. Panel aracı sürmez; yalnız işleri başlatır, durumu okur ve STOP yollar.
STOP yazılımdır ve ağdan gider: gerçek kartlarla çalışırken asıl kesme USB ve besleme kablosudur."""
import asyncio
import collections
import curses
import glob
import importlib.util
import json
import locale
import os
import platform
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.append(str(KOK / "pi"))
import usb_kart                                              # noqa: E402
BETIK = KOK / "laptop" / "zifyr.sh"
KAPI = int(os.environ.get("ZIFYR_KAPI", "8080"))
GARAJ_KAPI = 8220
AYAR = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "zifyr"
ISTEK = AYAR / "eslesme-istegi"
ACILIS = AYAR.parent / "autostart" / "zifyr.desktop"
ALANLAR = [("duz", "Düz zemin"), ("park", "Park yeri"), ("rampa", "Rampa"), ("kaygan", "Kaygan zemin"), ("hali", "Halı"), ("merdiven", "Merdiven başı"),
           ("engel", "Engel parkuru"), ("kacis", "Engelden geçme"), ("otopark", "Otopark")]
YAZILIM = [("zone_m_ilk", "Orta kart"), ("zone_f_ilk", "Ön kart"), ("zone_r_ilk", "Arka kart")]
LOGO = ["███████ ██ ███████ ██    ██ ██████ ",
        "    ██  ██ ██       ██  ██  ██   ██",
        "  ██    ██ █████     ████   ██████ ",
        " ██     ██ ██         ██    ██  ██ ",
        "███████ ██ ██         ██    ██   ██"]
ISLER = {"Ekrandaki aracı sür": ("Benzetim",), "Mac’teki oyunu sür": ("Mac’teki oyun",), "Garajı yönet": ("Garaj",), "Gerçek kartlarla sür": ("Gerçek kartlar",), "Kartları tanı": ("Kart tanıma",), "Köprü": ("Köprü ölçümü",), "Hattı izle": ("Hat izleme",),
         "Işık rengi": ("Işık denemesi",), "Hat yükü": ("Hat yükü",), "Masa denemesi": ("Masa denemesi",), "Karta yükle": tuple("Yükleme: " + a for _, a in YAZILIM)}
YANLAR = (("SFL", 2, 5), ("SRL", 5, 5), ("SFR", 2, 20), ("SRR", 5, 20))
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


# ---- hesap (ekransız sınanır: laptop/test_masaustu.py) ----
def en(s):
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def kisalt(s, n):
    s = "".join(c if c.isprintable() else " " for c in str(s))
    return s if en(s) <= n else s[:max(0, n - 1)] + "…"


def sar(s, n):
    """Sözcükten böler; satır listesi."""
    out = [""]
    for w in s.split():
        if out[-1] and en(out[-1]) + 1 + en(w) > n:
            out.append("")
        out[-1] += (" " if out[-1] else "") + w
    return [kisalt(x, n) for x in out]


def ev_adresi():
    """Telefonun göreceği adres. UDP bağlama paket yollamaz, yalnız hangi ağ kartının kullanılacağını sorar."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))
            ip = s.getsockname()[0]
        except OSError:
            return None
    return None if ip.startswith("127.") or ip == "0.0.0.0" else ip


def tam_ekran_kurali():
    """bspwm açılıştaki tam ekran isteğini yok sayıp pencereyi ekranın dışına taşırıyor. Kural bir kezliktir, kullanıcının ayarına yazılmaz."""
    if y := shutil.which("bspc"):
        try:
            subprocess.run([y, "rule", "-a", "*", "-o", "state=fullscreen", "border=off"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            pass


def one_geleni_buyut(sn=12.0):
    """bspwm: birazdan öne gelecek pencereyi (yeni ya da zaten açık tarayıcı) tam ekran yapar; yoksa paneli bölüp yarım gösterir."""
    if not (y := shutil.which("bspc")):
        return

    def odak():
        return subprocess.run([y, "query", "-N", "-n", "focused"], capture_output=True, text=True, timeout=2).stdout.strip()

    def izle(ilk):
        son = time.monotonic() + sn
        while time.monotonic() < son:
            time.sleep(0.3)
            try:
                if (o := odak()) and o != ilk:
                    subprocess.run([y, "node", o, "-t", "fullscreen"], timeout=2)
                    return
            except (OSError, subprocess.TimeoutExpired):
                return
    try:
        threading.Thread(target=izle, args=(odak(),), daemon=True).start()
    except (OSError, subprocess.TimeoutExpired):
        pass


def bekleten(t):
    """Araç kilitli değilken de gazı geçirmeyen ilk neden (araç yazılımının kendi sözü), yoksa None."""
    return next(iter((t.get("zones") or {}).get("lock") or []), None)


def kartlar():
    return usb_kart.kartlar()                                # laptopun dahili modemi kart sayılmaz


def kart_adi(yol):
    return re.sub(r"^usb-|-if\d+.*$", "", Path(yol).name).replace("_", " ")


def oku(yol):
    try:
        return Path(yol).read_text(errors="replace")
    except OSError:
        return ""


def bellek():
    """(boş, toplam) MB ya da None"""
    d = dict(re.findall(r"^(MemTotal|MemAvailable):\s+(\d+)", oku("/proc/meminfo"), re.M))
    return (int(d["MemAvailable"]) // 1024, int(d["MemTotal"]) // 1024) if len(d) == 2 else None


def sicaklik():
    v = [int(x) / 1000 for y in glob.glob("/sys/class/thermal/thermal_zone*/temp") if re.fullmatch(r"-?\d+", x := oku(y).strip())]
    v = [x for x in v if 5 < x < 120]
    return max(v) if v else None


def pil():
    for k in glob.glob("/sys/class/power_supply/BAT*"):
        y = oku(k + "/capacity").strip()
        if y.isdigit():
            return int(y), oku(k + "/status").strip() == "Charging"
    return None


def denetim():
    """Açılış satırları: (ad, sonuç, durum). durum: iyi, uyari, kotu"""
    cpu = re.search(r"^model name\s*:\s*(.+)$", oku("/proc/cpuinfo"), re.M)
    yield "İşlemci", f"{' '.join(cpu[1].split()) if cpu else platform.machine()}, {os.cpu_count()} çekirdek", "iyi"
    b = bellek()
    yield "Bellek", f"{b[1]} MB, {b[0]} MB boş" if b else "okunamadı", "uyari" if not b or b[0] < 600 else "iyi"
    bos = shutil.disk_usage(KOK).free // 10 ** 6
    yield "Disk", f"{bos / 1000:.1f} GB boş".replace(".", ","), "iyi" if bos > 2000 else "uyari"
    eksik = [m for m in ("aiohttp", "serial", "numpy", "cv2") if importlib.util.find_spec(m) is None]
    yield "Python paketleri", "eksik: " + ", ".join(eksik) + " (kur.sh)" if eksik else "tamam", "kotu" if eksik else "iyi"
    pio = (Path.home() / ".venvs/pio/bin/pio").exists()
    yield "ESP32 yükleme aracı", "kurulu" if pio else "yok: karta yazılım yüklenemez (kur.sh)", "iyi" if pio else "uyari"
    k = kartlar()
    yield "USB kartları", f"{len(k)} kart" if k else "takılı kart yok", "iyi" if k else "uyari"
    v = glob.glob("/dev/video*")
    yield "Kamera", f"{len(v)} aygıt" if v else "yok", "iyi" if v else "uyari"
    ip = ev_adresi()
    yield "Ağ", ip or "bağlı değil: telefon bağlanamaz", "iyi" if ip else "uyari"
    t = sicaklik()
    yield "Sıcaklık", f"{t:.0f} °C" if t else "ölçülmüyor", "iyi" if t and t < 80 else "uyari"


def cubuk(oran, n):
    """0–1 → dolu ve boş hücreler"""
    k = round(max(0.0, min(1.0, oran)) * n)
    return "█" * k + "░" * (n - k)


def iz(degerler, n, tavan):
    """Son n değerin tek satırlık çizgisi."""
    b = " ▁▂▃▄▅▆▇█"
    return "".join(b[min(8, max(1 if v > 0 else 0, round(v / tavan * 8)))] for v in list(degerler)[-n:]).rjust(n)


def garaj_stop():
    """Garajın STOP ucu giriş istemez (garaj/sunucu.py). Dönüş: ulaştı mı."""
    kok = f"http://127.0.0.1:{GARAJ_KAPI}"
    try:
        with urllib.request.urlopen(urllib.request.Request(kok + "/api/dur", b"{}", {"Origin": kok, "Content-Type": "application/json"}), timeout=2) as r:
            return r.status == 200
    except (OSError, ValueError):
        return False


# ---- iş: aynı anda tek süreç ----
class Is:
    def __init__(self):
        self.p, self.ad, self.kod, self.bas = None, None, None, 0
        self.satir, self.karsi, self.garaj = collections.deque(maxlen=400), None, None      # karsi: öteki bilgisayarda yazılacak komut; garaj: giriş kodu ve Mac komutu

    @property
    def surer(self):
        return self.p is not None and self.p.poll() is None

    def basla(self, ad, komut):
        self.satir.clear()
        self.karsi = self.garaj = None
        self.bilgi = {}
        self.ad, self.kod, self.bas = ad, None, time.monotonic()
        try:
            self.p = subprocess.Popen(komut, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True,
                                      preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL),      # arka plandan başlatılan panel "yok say"ı miras bırakır, iş durdurulamazdı
                                      env={**os.environ, "PYTHONUNBUFFERED": "1"})
        except OSError as h:
            self.p, self.kod = None, 1
            self.satir.append(str(h))
            return
        threading.Thread(target=self._oku, args=(self.p,), daemon=True).start()

    def _oku(self, p):
        for ham in iter(p.stdout.readline, b""):
            s = ANSI.sub("", ham.decode("utf-8", "replace")).rstrip().split("\r")[-1]
            if s and '"GET ' not in s and '"POST ' not in s:
                self.satir.append(s)
                if k := re.search(r"Mac'te: (\./linux-arac\.sh [\d.:]+ \d{6})$", s):
                    self.karsi = k[1]
                if k := re.search(r"^\s*(Aynı ağdan|Giriş kodu|Mac’te aç|Bağlantı kodu):\s+(.+?)(?:\s{2,}.*)?$", s):      # garaj/baslat.py --uzak
                    self.bilgi[k[1]] = k[2]
                    self.garaj = ". ".join(f"{a}: {b}" for a, b in self.bilgi.items()) + "."
        p.stdout.close()
        kod = p.wait()
        if self.p is p:
            self.kod = kod

    def dur(self, bekle=0.0):
        """Ctrl + C gibi durdurur; 5 saniyede bitmeyeni kapatır."""
        if not self.surer:
            return
        p = self.p

        def yolla(s):
            try:
                os.killpg(p.pid, s)
            except (ProcessLookupError, PermissionError):
                pass

        def bitir():
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                yolla(signal.SIGKILL)
        yolla(signal.SIGINT)
        t = threading.Thread(target=bitir, daemon=True)
        t.start()
        if bekle:
            t.join(bekle)


# ---- araç yazılımıyla konuşma: yalnız okur, STOP ve eşleşme kodu yollar ----
class Baglanti:
    def __init__(self):
        self.tel, self.t, self.cerez, self.son = None, 0.0, None, ""
        self.kok = f"http://127.0.0.1:{KAPI}"
        self.kapan, self.giden = False, collections.deque(maxlen=8)
        threading.Thread(target=lambda: asyncio.run(self._dongu()), daemon=True).start()

    @property
    def canli(self):
        return self.tel if time.monotonic() - self.t < 1.5 else None

    def _iste(self, yol, govde=None, cerez=None):
        r = urllib.request.Request(self.kok + yol, data=None if govde is None else json.dumps(govde).encode(),
                                   headers={"Content-Type": "application/json", "Origin": self.kok, "User-Agent": "Zifyr masa bilgisayari", **({"Cookie": cerez} if cerez else {})})
        with urllib.request.urlopen(r, timeout=2) as y:
            return json.loads(y.read() or b"{}"), y.headers

    def acik(self):
        try:
            self._iste("/api/oturum")
            return True
        except (OSError, ValueError):
            return False

    def stop(self):
        """Kod istemez. Dönüş: ulaştı mı."""
        try:
            return bool(self._iste("/api/dur", {})[0].get("tamam"))
        except (OSError, ValueError):
            return False

    def kod_ac(self):
        """Çalışan sunucuya tek kullanımlık kod bırakır (pi/misafir.py → kod_iste ile aynı yol: dosyayı yalnız bu kullanıcı okur)."""
        kod = f"{secrets.randbelow(10 ** 6):06d}"
        AYAR.mkdir(parents=True, exist_ok=True)
        ISTEK.unlink(missing_ok=True)
        with os.fdopen(os.open(ISTEK, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
            json.dump({"kod": kod}, f)
        self._iste("/api/oturum")                            # sunucu dosyayı bu istekte okur ve siler
        return kod

    def _esles(self):
        saklanan = AYAR / "oturum"
        c = self.cerez or oku(saklanan).strip()
        if c and self._iste("/api/oturum", cerez=c)[0].get("rol") == "sahip":
            self.cerez = c
            return
        _, b = self._iste("/api/esles", {"kod": self.kod_ac()})
        self.cerez = "; ".join(x.split(";")[0] for x in b.get_all("Set-Cookie") or [])
        with os.fdopen(os.open(saklanan, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            f.write(self.cerez)

    def yolla(self, d):
        """Yalnız grafik panelin sürüş kipi kullanır. Eski komut beklemez: bağlantı yoksa atılır."""
        if self.canli is not None:
            self.giden.append((time.monotonic(), d))

    async def _gonder(self, ws):
        while not ws.closed:
            while self.giden:
                t, d = self.giden.popleft()
                if time.monotonic() - t < 0.2:
                    await ws.send_json(d)
            await asyncio.sleep(0.02)

    async def _dongu(self):
        try:
            import aiohttp
        except ImportError:
            self.son = "canlı durum için python3-aiohttp gerekir"
            return
        while not self.kapan:
            try:
                await asyncio.to_thread(self._esles)
                async with aiohttp.ClientSession(headers={"Cookie": self.cerez, "Origin": self.kok}) as s, s.ws_connect(self.kok + "/ws", max_msg_size=0) as ws:
                    self.giden.clear()
                    asyncio.ensure_future(self._gonder(ws))
                    async for m in ws:
                        if self.kapan:
                            return
                        if m.type == aiohttp.WSMsgType.TEXT:
                            d = json.loads(m.data)
                            if d.get("type") == "telemetry":
                                self.tel, self.t, self.son = d, time.monotonic(), ""
            except (OSError, ValueError, aiohttp.ClientError, asyncio.TimeoutError) as h:
                self.son = "" if isinstance(h, urllib.error.URLError) and not isinstance(h, urllib.error.HTTPError) else str(h)
            await asyncio.sleep(1)


# ---- ekran ----
class Panel:
    def __init__(self, scr, hizli=False):
        self.s, self.hizli = scr, hizli
        self.isi, self.bag = Is(), Baglanti()
        self.sekme, self.sira = 0, [0, 0, 0, 0]
        self.alan = self.yazilim = 0
        self.mesaj, self.mesaj_t, self.mesaj_r = "", 0, "k"
        self.hizlar, self.hiz_t = collections.deque(maxlen=60), 0.0
        self.pencere = None                                  # ("sor", metin, iş) | ("tel", adres, kod)
        self.cik = False
        self.renkler()

    def renkler(self):
        curses.curs_set(0)
        curses.start_color()
        curses.use_default_colors()
        if curses.COLORS >= 256:                             # hazır tonlar: özel rengi (init_color) her terminal uygulamaz
            zemin, kutu, yazi, soluk, kirmizi, ak, cizgi = 233, 235, 252, 246, 196, 255, 240
        else:
            zemin, kutu, yazi, soluk, kirmizi, ak, cizgi = 0, 0, 7, 7, 1, 7, 7
        self.r = {}
        for i, (ad, on, arka) in enumerate((("y", yazi, zemin), ("s", soluk, zemin), ("k", kirmizi, zemin), ("ak", ak, zemin), ("sec", ak, 160 if curses.COLORS >= 256 else kirmizi), ("ust", yazi, kutu),
                                            ("ust_s", soluk, kutu), ("c", cizgi, zemin), ("qr", 0 if curses.COLORS < 256 else 16, 7 if curses.COLORS < 256 else 231), ("ust_k", kirmizi, kutu)), 1):
            curses.init_pair(i, on, arka)
            self.r[ad] = curses.color_pair(i)
        for a in ("ak", "sec"):
            self.r[a] |= curses.A_BOLD
        self.s.bkgd(" ", self.r["y"])

    def yaz(self, y, x, s, r="y", n=None):
        h, w = self.s.getmaxyx()
        if 0 <= y < h and 0 <= x < w:
            s = kisalt(s, min(w - x, n if n is not None else w))
            try:
                self.s.addstr(y, x, s, self.r[r])
            except curses.error:                             # sağ alt köşe: curses imleci ilerletemez
                pass

    def bildir(self, s, r="k"):
        self.mesaj, self.mesaj_t, self.mesaj_r = s, time.monotonic(), r

    # -- açılış
    def acilis(self):
        self.s.erase()
        h, w = self.s.getmaxyx()
        x = max(2, (w - 64) // 2)
        y = max(1, (h - 22) // 2)
        for i, l in enumerate(LOGO):
            self.yaz(y + i, x, l, "ak")
        self.yaz(y, x + 8, "██", "k")                        # i'nin noktası: tek kırmızı vurgu
        self.yaz(y + 6, x, "Masa bilgisayarı. Araçta Raspberry Pi 5 vardır.", "s")
        self.s.refresh()
        satir, kotu = y + 8, False
        self.s.timeout(0 if self.hizli else 45)
        for ad, sonuc, d in denetim():
            self.yaz(satir, x, ad, "y", 22)
            self.yaz(satir, x + 22, sonuc, "k" if d == "kotu" else "s" if d == "uyari" else "ak")
            kotu |= d == "kotu"
            satir += 1
            self.s.refresh()
            self.s.getch()                                   # satırlar göz izleyebilsin; tuş beklemeyi kısaltır
        self.yaz(satir + 1, x, "Eksik var. Devam etmek için bir tuşa bas." if kotu else "Hazır", "k" if kotu else "ak")
        self.s.refresh()
        self.s.timeout(-1 if kotu else 0 if self.hizli else 900)
        self.s.getch()

    # -- menü: (ad, değer, açıklama, iş, neden kapalı)
    def menu(self):
        i, k = self.isi, kartlar()
        mesgul = f"“{i.ad}” sürüyor. Yeni iş için D ile durdur." if i.surer else None
        acik = self.bag.canli is not None
        tek = "Yalnız o kart takılı olmalı; şu an " + (f"{len(k)} kart var." if k else "takılı kart yok.")
        pio = None if (Path.home() / ".venvs/pio/bin/pio").exists() else "ESP32 yükleme aracı kurulu değil: laptop/kur.sh"
        kartsiz = None if k else "Takılı USB kartı yok."
        a = ALANLAR[self.alan]
        y = YAZILIM[self.yazilim]
        surus = ["--port", str(KAPI), "--eslestir-dosyasi", str(ISTEK)]
        return [
            ("Sürüş", [
                ("Ekrandaki aracı sür", "Başlat", "Kart gerekmez. Araç, sensörler ve kartlar benzetimdir; sürüş ekranı araçtakiyle aynıdır.", lambda: self.basla("Benzetim", "sur", "--alan", a[0], *surus), mesgul),
                ("Alan", f"‹ {a[1]} ›", "Benzetimdeki zemin. Sol ve sağ okla değiştir; bir sonraki başlatmada geçerli olur.", ("alan", len(ALANLAR)), None),
                ("Mac’teki oyunu sür", "Başlat", f"Mac’te oyun klasöründe yaz: {i.karsi}" if i.surer and i.karsi else "Bu bilgisayar araç olur: kolu buraya tak, telefonu buraya bağla. Başlayınca Mac’te yazılacak komut burada çıkar. İkisi aynı ağda olmalı.",
                 lambda: self.basla("Mac’teki oyun", "oyun", *surus), mesgul),
                ("Gerçek kartlarla sür", "Başlat", "Masadaki kartlar ekrandaki aracı sürer. Motor, ESC, servo ve pil takılmaz; besleme yalnız USB’dendir.", lambda: self.basla("Gerçek kartlar", "masa", *surus), mesgul or kartsiz),
                ("Garajı yönet", "Başlat", i.garaj if i.surer and i.garaj else "Garajın yöneticisi, web ekranı ve yarış burada; Unity ve araçlar Mac’te. Tarayıcı kendisi açılır, giriş kodu ve Mac’te yazılacak komut aşağıda yazar.",
                 lambda: self.basla("Garaj", "garaj"), mesgul),
                ("Telefon bağla", "Karekod", "Telefonun kamerasıyla okut, açılan sayfaya kodu yaz. Telefon ve bu bilgisayar aynı Wi-Fi’da olmalı.", self.telefon, None if acik else "Önce sürüşü başlat."),
                ("Bu bilgisayarda sür", "Tarayıcı", "Sürüş ekranını tarayıcıda açar. İlk seferde kod ister, panelde gösterilir.", self.tarayici, None if acik else "Önce sürüşü başlat."),
            ]),
            ("Kartlar", [
                ("Yazılım", f"‹ {y[1]} ›", f"Yüklenecek ilk yazılım: {y[0]}. Sol ve sağ okla değiştir.", ("yazilim", len(YAZILIM)), None),
                ("Karta yükle", "Yükle", "Takılı tek karta yazılımı yükler. İlk seferde yaklaşık 1,2 GB iner.",
                 lambda: self.sor(f"{y[1]} yazılımı ({y[0]}) şu karta yüklensin mi: {kart_adi(k[0])}?", lambda: self.basla("Yükleme: " + y[1], "yukle", y[0])), mesgul or pio or (None if len(k) == 1 else tek)),
                ("Kartları tanı", "Bul", "Dört bağlantının hangi karta gittiğini bulur ve çıkar.", lambda: self.basla("Kart tanıma", "masa", "--bul"), mesgul or kartsiz),
            ]),
            ("Ölçüm", [
                ("Köprü", "Ölç", "Bilgisayar ile orta kart arasındaki gidiş dönüş süresi ve kayıp.", lambda: self.basla("Köprü ölçümü", "olc", "kopru"), mesgul or kartsiz),
                ("Hattı izle", "İzle", "Kartlardan gelen iletileri canlı döker. D ile durdur.", lambda: self.basla("Hat izleme", "olc", "izle"), mesgul or kartsiz),
                ("Işık rengi", "Dene", "Şeridin renk sırasını dener.", lambda: self.basla("Işık denemesi", "olc", "renk"), mesgul or kartsiz),
                ("Hat yükü", "Ölç", "20 saniye boyunca hattı doldurur, kaybı sayar.", lambda: self.basla("Hat yükü", "olc", "yuk"), mesgul or kartsiz),
                ("Masa denemesi", "Dene", "Kartlarla bütün zinciri kendi kendine dener ve sonucu yazar.", lambda: self.basla("Masa denemesi", "masa", "--dene"), mesgul or kartsiz),
                ("Gaz gecikmesi", "Pi 5 ister", "Atlanmaz: gaz darbesi Pi 5’in pininden okunur. Bu ölçüm Pi’de yapılır.", None, "Bu ölçüm burada olmaz, Pi 5 şart."),
            ]),
            ("Sistem", [
                ("Açılışta bu ekran", "Açık" if ACILIS.exists() else "Kapalı", "Oturum açılınca panel kendiliğinden tam ekran gelsin.", self.acilista, None),
                ("Denetimi yinele", "Çalıştır", "Açılış denetimini baştan yapar.", self.acilis, None),
                ("Masaüstüne dön", "Çık", "Paneli kapatır. Süren iş varsa önce araç durdurulur.", self.cikis, None),
            ]),
        ]

    def basla(self, ad, *k):
        self.isi.basla(ad, ["bash", str(BETIK), *k])

    def sor(self, metin, is_):
        self.pencere = ("sor", metin, is_)

    def _kod(self):
        try:
            return self.bag.kod_ac()
        except (OSError, ValueError):
            self.bildir("Kod açılamadı: araç yazılımı yanıt vermiyor.")

    def telefon(self):
        ip = ev_adresi()
        if not ip:
            return self.bildir("Ağ yok. Wi-Fi’a bağlan, yeniden dene.")
        if kod := self._kod():
            self.pencere = ("tel", f"http://{ip}:{KAPI}/", kod)

    def tarayici(self):
        ac = shutil.which("xdg-open") or shutil.which("open")
        if not ac or (kod := self._kod()) is None:
            return self.bildir("Tarayıcı bulunamadı.") if not ac else None
        one_geleni_buyut()
        subprocess.Popen([ac, self.bag.kok + "/"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        self.bildir(f"Tarayıcı açılıyor. Kod: {kod[:3]} {kod[3:]}", "ak")
        if y := shutil.which("notify-send"):                 # tam ekran tarayıcı paneldeki kodu örter
            subprocess.Popen([y, "-a", "Zifyr", "-t", "60000", "Zifyr eşleştirme kodu", f"{kod[:3]} {kod[3:]}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.mesaj_t += 60

    def acilista(self):
        if ACILIS.exists():
            ACILIS.unlink()
            return self.bildir("Açılışta kendiliğinden gelmeyecek.", "ak")
        ACILIS.parent.mkdir(parents=True, exist_ok=True)
        ACILIS.write_text(f"[Desktop Entry]\nType=Application\nName=Zifyr\nExec=bash \"{BETIK}\" masaustu\n", encoding="utf-8")
        self.bildir("Bir sonraki oturumda kendiliğinden gelecek.", "ak")

    def cikis(self):
        if self.isi.surer:
            return self.sor(f"“{self.isi.ad}” sürüyor. Araç durdurulup iş kapatılsın mı?", self._kapat)
        self.cik = True

    def _kapat(self):
        self.bag.stop()
        self.isi.dur(6)
        self.cik = True

    def stop(self):
        if self.isi.surer and self.isi.ad == "Garaj":
            return self.bildir("STOP yollandı: garaj bütün araçları durdurdu." if garaj_stop() else "STOP ULAŞMADI: garaj yanıt vermiyor. Aracın kendi STOP’una bas.")
        self.bildir("STOP yollandı: araç kilitli." if self.bag.stop() else "STOP ULAŞMADI: araç yazılımı yanıt vermiyor. Beslemeyi kes.")

    # -- çizim
    def ciz(self):
        self.s.erase()
        h, w = self.s.getmaxyx()
        if h < 24 or w < 80:
            self.yaz(0, 0, f"Pencere küçük: {w}×{h}. En az 80×24 gerekir.", "k")
            self.yaz(1, 0, "Boşluk: STOP")
            return self.s.refresh()
        m = self.menu()
        for y in (0, 1):
            self.yaz(y, 0, " " * w, "ust")
        self.yaz(0, 2, "ZIFYR", "ust")
        self.yaz(0, 9, "Masa denetimi", "ust_s")
        saat = time.strftime("%H:%M:%S")
        p, t = pil(), sicaklik()
        sag = "   ".join(x for x in (f"{t:.0f} °C" if t else "", (f"Pil %{p[0]}" + (" şarjda" if p[1] else "")) if p else "", saat) if x)
        self.yaz(0, w - 2 - en(sag), sag, "ust_s")
        x = 2
        for i, (ad, _) in enumerate(m):
            self.yaz(1, x, f" {i + 1} {ad} ", "sec" if i == self.sekme else "ust_s")
            x += en(ad) + 6
        sol = max(46, w * 58 // 100)
        for y in range(3, h - 2):
            self.yaz(y, sol, "│", "c")
        ogeler = m[self.sekme][1]
        sec = self.sira[self.sekme] = min(self.sira[self.sekme], len(ogeler) - 1)
        for i, (ad, deger, _, is_, kapali) in enumerate(ogeler):
            y, r = 3 + i, "s" if kapali else "y"
            surer = self.isi.surer and callable(is_) and self.isi.ad in ISLER.get(ad, ())
            d = "[Sürüyor]" if surer else f"[{deger}]"
            if i == sec:
                self.yaz(y, 1, " " * (sol - 2), "sec")
                r = "sec"
            self.yaz(y, 3, ad, r)
            self.yaz(y, sol - 3 - en(d), d, r)
        # günlük
        gy = 3 + max(7, len(ogeler) + 1)
        i = self.isi
        if i.ad:
            g = int(time.monotonic() - i.bas)
            durum = f"{i.ad}: sürüyor, {g // 60}:{g % 60:02d}" if i.surer else f"{i.ad}: " + ("bitti" if i.kod == 0 else "durduruldu" if i.kod in (-2, -9, 130) else f"hata ({i.kod})" if i.kod is not None else "kapanıyor")
            self.yaz(gy, 3, durum, "ak" if i.surer or i.kod in (0, -2, -9, 130, None) else "k")
            n = h - 3 - gy - 1
            for j, l in enumerate(list(i.satir)[-n:] if n > 0 else []):
                self.yaz(gy + 1 + j, 3, l, "s", sol - 5)
        else:
            self.yaz(gy, 3, "Süren iş yok.", "s")
        # sağ: açıklama ve canlı durum
        rx, rw = sol + 3, w - sol - 5
        y = 3
        for l in sar(ogeler[sec][2], rw):
            self.yaz(y, rx, l, "y")
            y += 1
        if ogeler[sec][4]:
            for l in sar(ogeler[sec][4], rw):
                self.yaz(y, rx, l, "k")
                y += 1
        y = max(y + 1, 9)
        self.yaz(y, rx, "Canlı durum", "ak")
        for ad, d, r in self.canli(rw - 12):
            y += 1
            if y < h - 2:
                self.yaz(y, rx, ad, "s", 12)
                self.yaz(y, rx + 12, d, r, rw - 12)
        if self.bag.canli and h - 3 - y >= 9 and rw >= 34:
            self.sema(y + 2, rx, self.bag.canli)
        # alt satır
        self.yaz(h - 1, 0, " " * w, "ust")
        self.yaz(h - 1, 2, "Boşluk STOP", "ust_k")
        self.yaz(h - 1, 16, kisalt("↑↓ seç   ←→ değiştir   Enter çalıştır   Tab sekme" + ("   D işi durdur" if i.surer else "") + "   Q çık", w - 18), "ust_s")
        if self.mesaj and time.monotonic() - self.mesaj_t < 6:
            self.yaz(h - 2, 3, self.mesaj, self.mesaj_r, w - 6)
        if self.pencere:
            self.pencere_ciz(h, w)
        self.s.refresh()

    def canli(self, n=24):
        t = self.bag.canli
        if t is None:
            return [("Araç", self.bag.son or ("açılıyor" if self.isi.surer and self.isi.ad in ("Benzetim", "Mac’teki oyun", "Gerçek kartlar") else "çalışmıyor"), "s"), ("Kartlar", f"{len(kartlar())} USB kartı", "s")]
        b, o = t.get("battery") or {}, [s.get("d") for s in t.get("sonars") or [] if isinstance(s.get("d"), (int, float))]
        s = lambda v, bicim: "–" if not isinstance(v, (int, float)) else bicim.format(v).replace(".", ",")      # noqa: E731
        hiz, pct = abs(t.get("speed") or 0) * 3.6, b.get("pct")
        if time.monotonic() - self.hiz_t > 0.5:
            self.hizlar.append(hiz)
            self.hiz_t = time.monotonic()
        gaz, c = abs(t.get("throttle") or 0), max(4, min(14, n - 6))
        return [("Araç", "kilitli" if t.get("locked") else bekleten(t) or "sürüşe açık", "s" if t.get("locked") or bekleten(t) else "k"),
                ("Hız", s(hiz, "{:.1f} km/sa"), "ak"),
                ("Son 30 sn", iz(self.hizlar, min(60, n), max([10.0, *self.hizlar])), "k"),
                ("Gaz", f"{cubuk(gaz, c)} %{gaz * 100:.0f}", "y"),
                ("Direksiyon", s(t.get("steerDeg"), "{:.0f}°"), "y"),
                ("Pil", f"{cubuk(pct / 100, c)} %{pct:.0f}" if isinstance(pct, (int, float)) else "–", "k" if b.get("state") not in (None, "ok") else "y"),
                ("En yakın", s(min(o) if o else None, "{:.2f} m"), "y"),
                ("Hat", "benzetim" if self.isi.surer and self.isi.ad in ("Benzetim", "Mac’teki oyun") else (t.get("zones") or {}).get("bus") or "–", "y")]

    def sema(self, y, x, t):
        """Kuş bakışı araç, çevresinde 12 park sensörü (cm). Kırmızı: 30 cm’den yakın; “–”: engel yok ya da ölçüm yok."""
        d = {o.get("id"): o.get("d") for o in t.get("sonars") or []}

        def koy(ad, yy, xx):
            v = d.get(ad)
            olcum = isinstance(v, (int, float))
            self.yaz(yy, xx, f"{v * 100:3.0f}" if olcum else "  –", "k" if olcum and v < 0.3 else "y" if olcum else "s")
        for i, l in enumerate(("  ▄██████▄  ", "  ████████  ", "  ██▀▀▀▀██  ", "  ██    ██  ", "  ██▄▄▄▄██  ", "  ▀██████▀  ")):
            self.yaz(y + 1 + i, x + 8, l, "c")
        for i in range(4):
            koy(f"F{i + 1}", y, x + 6 + 4 * i)
            koy(f"R{i + 1}", y + 7, x + 6 + 4 * i)
        for ad, yy, xx in YANLAR:
            koy(ad, y + yy, x + xx)
        self.yaz(y, x + 25, "Park, cm", "s")

    def pencere_ciz(self, h, w):
        def kutu(bw, bh):
            y, x = (h - bh) // 2, (w - bw) // 2
            for i in range(bh):
                self.yaz(y + i, x, " " * bw, "ust")
            return y, x
        if self.pencere[0] == "sor":
            l = sar(self.pencere[1], 52)
            y, x = kutu(58, len(l) + 4)
            for i, s in enumerate(l):
                self.yaz(y + 1 + i, x + 3, s, "ust")
            self.yaz(y + len(l) + 2, x + 3, "E evet     Esc vazgeç", "ust_k")
            return
        _, adres, kod = self.pencere
        sys.path.insert(0, str(KOK / "pi"))
        import karekod
        m = karekod.kare(adres)
        n, b = len(m), 2
        k = lambda y, x: 0 <= y < n and 0 <= x < n and bool(m[y][x])      # noqa: E731
        qh, qw = (n + 2 * b + 1) // 2, n + 2 * b
        y, x = kutu(max(qw + 34, 66), qh + 2)
        for i in range(qh):
            self.yaz(y + 1 + i, x + 2, "".join({(0, 0): " ", (1, 0): "▀", (0, 1): "▄", (1, 1): "█"}[k(2 * i - b, j - b), k(2 * i + 1 - b, j - b)] for j in range(qw)), "qr")
        tx = x + qw + 5
        for i, (s, r) in enumerate((("Telefonu bağla", "ust"), ("", "ust"), ("1 Karekodu okut", "ust_s"), ("2 Bu kodu yaz:", "ust_s"), ("", "ust"), (f"{kod[:3]} {kod[3:]}", "ust_k"), ("", "ust"),
                                    (adres, "ust_s"), ("Kod bir kez kullanılır.", "ust_s"), ("", "ust"), ("Esc kapat", "ust"))):
            self.yaz(y + 1 + i, tx, s, r, 28)

    # -- tuş
    def tus(self, c):
        if c == " ":
            return self.stop()
        if self.pencere:
            tur, p = self.pencere[0], self.pencere
            if c in ("\x1b", "q", "Q") or (tur == "tel" and c in ("\n", "\r")):
                self.pencere = None
            elif tur == "sor" and c in ("e", "E"):
                self.pencere = None
                p[2]()
            return
        m = self.menu()
        ogeler = m[self.sekme][1]
        i = self.sira[self.sekme]
        _, _, _, is_, kapali = ogeler[i]
        if c in ("1", "2", "3", "4"):
            self.sekme = int(c) - 1
        elif c in ("\t", curses.KEY_BTAB):
            self.sekme = (self.sekme + (1 if c == "\t" else -1)) % len(m)
        elif c == curses.KEY_UP:
            self.sira[self.sekme] = (i - 1) % len(ogeler)
        elif c == curses.KEY_DOWN:
            self.sira[self.sekme] = (i + 1) % len(ogeler)
        elif c in (curses.KEY_LEFT, curses.KEY_RIGHT):
            if isinstance(is_, tuple):
                setattr(self, is_[0], (getattr(self, is_[0]) + (1 if c == curses.KEY_RIGHT else -1)) % is_[1])
        elif c in ("\n", "\r", curses.KEY_ENTER):
            if kapali:
                self.bildir(kapali)
            elif callable(is_):
                is_()
        elif c in ("d", "D"):
            if self.isi.surer:
                self.bag.stop()
                self.isi.dur()
        elif c in ("q", "Q"):
            self.cikis()

    def calis(self):
        self.acilis()
        self.s.timeout(200)
        while not self.cik:
            self.ciz()
            try:
                self.tus(self.s.get_wch())
            except curses.error:
                pass
            except KeyboardInterrupt:
                self.cikis()


def main():
    locale.setlocale(locale.LC_ALL, "")
    os.environ.setdefault("ESCDELAY", "25")
    p = None

    def kur(scr):
        nonlocal p
        scr.keypad(True)
        p = Panel(scr, "--hizli" in sys.argv)
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
        signal.signal(signal.SIGHUP, lambda *_: sys.exit(0))
        p.calis()
    try:
        curses.wrapper(kur)
    finally:                                                 # pencere kapatılsa da süren iş ve araç ortada kalmaz
        if p:
            if p.isi.surer:
                p.bag.stop()
                p.isi.dur(6)
            p.bag.kapan = True


if __name__ == "__main__":
    main()
