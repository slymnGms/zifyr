# -*- coding: utf-8 -*-
"""Güvenli kurulum denetimi: zayıf Wi-Fi parolası, http, açık SSH parolası, eski yazılım, herkesin okuyabildiği gizli dosya.
Belge: ../teshis.md § 5.

YALNIZ OKUR. Hiçbir ayarı değiştirmez, ağa çıkmaz, dosya yazmaz; her bulguda tek çözüm önerir, onu sahibi uygular. Wi-Fi parolası
okunabiliyorsa bellekte ölçülür ve atılır: sonuçta, günlükte ya da hatada geçmez. Okunamayan şey "iyi" sayılmaz, "bilinmiyor" denir."""
import gzip
import re
import subprocess
import time
from pathlib import Path

DUZEY = ("kotu", "bilinmiyor", "iyi")
ESKI_GUN = 60


def _calistir(*k):
    try:
        r = subprocess.run(k, capture_output=True, text=True, timeout=5)
        return r.stdout if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def _oku(yol):
    """Metin, dosya yoksa "", okunamıyorsa None."""
    try:
        return yol.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return ""
    except OSError:
        return None


def parola_guclu(p):
    """WPA parolası çevrimdışı denenebilir: kısa ya da tek tür karakterli olan güçsüzdür."""
    tur = sum(bool(re.search(k, p)) for k in (r"[a-zçğıöşü]", r"[A-ZÇĞİÖŞÜ]", r"\d", r"[^\w]"))
    if len(set(p)) < 6 or re.search(r"(?i)1234|qwer|password|parola|sifre|şifre|zifyr|zifyr?|raspberry", p):
        return False
    return len(p) >= 16 or len(p) >= 12 and tur >= 2


def ssh_deger(kok, ad, varsayilan):
    """sshd_config'te geçerli değer: ilk yazılan kazanır, Include yerinde açılır, Match bloğu genel değer sayılmaz. None: okunamadı."""
    def tara(yol, derin):
        m = _oku(yol)
        if m is None:
            raise PermissionError
        for s in m.splitlines():
            p = s.split("#", 1)[0].replace("=", " ", 1).split()
            if len(p) < 2:
                continue
            k = p[0].lower()
            if k == "match":
                return None
            if k == "include" and derin < 4:
                for d in p[1:]:
                    d = d.lstrip("/") if d.startswith("/") else "etc/ssh/" + d
                    for f in sorted(kok.glob(d)):
                        if (v := tara(f, derin + 1)) is not None:
                            return v
            elif k == ad.lower():
                return p[1].strip('"').lower()
        return None
    try:
        return tara(kok / "etc/ssh/sshd_config", 0) or varsayilan
    except OSError:
        return None


class Denetim:
    def __init__(self, https, gizli=(), kartlar=lambda: [], kart_en_az="0.0.0", surum=None, kok="/", calistir=_calistir, simdi=time.time, pi=True):
        """gizli: yalnız sahibinin okuması gereken dosyalar. kartlar() → [{"ad", "surum"}]. pi=False: benzetim, sistem dosyaları bu araca ait değil."""
        self.https, self.gizli, self.kartlar, self.kart_en_az, self.surum = https, [Path(x) for x in gizli if x], kartlar, kart_en_az, surum
        self.kok, self.calistir, self.simdi, self.pi = Path(kok), calistir, simdi, pi

    def calis(self):
        """Dönüş: [{"id", "duzey", "bulgu", "cozum", "komut"}], önce kötüler."""
        L = []
        for ad, f in (("wifi", self._wifi), ("https", self._https), ("ssh", self._ssh), ("sistem", self._sistem), ("kart", self._kart), ("dosya", self._dosya)):
            try:
                s = f()
            except Exception:                                # ayrıntı yazılmaz: hata metni dosya içeriği taşıyabilir
                s = ("bilinmiyor", "Bakılırken hata oldu", None)
            if s is not None:
                L.append({"id": ad, "duzey": s[0], "bulgu": s[1], "cozum": s[2], "komut": s[3] if len(s) > 3 else None})
        return sorted(L, key=lambda x: DUZEY.index(x["duzey"]))

    def _https(self):
        if self.https:
            return "iyi", "Bağlantı şifreli", None
        return "kotu", "Bağlantı şifresiz: aynı ağdaki biri trafiği okuyup sürüş yetkisini çalabilir", "Araçta sertifikalı kurulumu bir kez çalıştır.", "./install.sh --https"

    def _wifi(self):
        if not self.pi:
            return "bilinmiyor", "Benzetimde Wi-Fi’ye bakılmaz", None
        l = self.calistir("nmcli", "-t", "-f", "UUID,TYPE", "connection", "show", "--active")
        if l is None:
            return "bilinmiyor", "Wi-Fi ayarı okunamadı", "Ağ yöneticisi çalışmıyor olabilir, araçta bak.", "nmcli connection show"
        idler = [s.split(":")[0] for s in l.splitlines() if s.endswith("wireless")]
        if not idler:
            return "bilinmiyor", "Araç şu an Wi-Fi’de değil", "Araç Wi-Fi’deyken yeniden denetle."
        kotu = bilinmeyen = None
        for u in idler:
            o = self.calistir("nmcli", "-t", "-s", "-g", "802-11-wireless-security.key-mgmt,802-11-wireless-security.psk", "connection", "show", u)
            if o is None:
                bilinmeyen = "Wi-Fi ayarı okunamadı"
                continue
            tur, psk = (o.splitlines() + ["", ""])[:2]
            psk = psk.replace("\\:", ":").replace("\\\\", "\\")
            if tur in ("", "none", "ieee8021x"):
                kotu = "Wi-Fi ağı parolasız ya da eski WEP şifreli"
            elif tur == "sae":
                continue                                     # WPA3: parola çevrimdışı denenemez
            elif not psk:
                bilinmeyen = bilinmeyen or "Wi-Fi parolasının gücü okunamadı"
            elif not re.fullmatch(r"[0-9a-fA-F]{64}", psk) and not parola_guclu(psk):
                kotu = kotu or "Wi-Fi parolası zayıf"
        if kotu:
            return "kotu", kotu, "Ağın parolasını en az 16 karakter yap, sonra aracı yeni parolayla bağla."
        if bilinmeyen:
            return "bilinmiyor", bilinmeyen, "Parolan en az 16 karakter değilse değiştir."
        return "iyi", "Wi-Fi parolası güçlü", None

    def _ssh(self):
        if not self.pi:
            return "bilinmiyor", "Benzetimde SSH ayarına bakılmaz", None
        if not (self.kok / "etc/ssh/sshd_config").exists():
            return "iyi", "SSH kurulu değil", None
        acik = self.calistir("systemctl", "is-enabled", "ssh")
        if acik is None and self.calistir("systemctl", "is-active", "ssh") is None and self.calistir("systemctl", "is-active", "ssh.socket") is None:
            return "iyi", "SSH kapalı", None
        v = ssh_deger(self.kok, "PasswordAuthentication", "yes")
        if v is None:
            return "bilinmiyor", "SSH ayarı okunamadı", "Geçerli ayara araçta bak.", "sudo sshd -T | grep passwordauthentication"
        if v == "no" and ssh_deger(self.kok, "KbdInteractiveAuthentication", "yes") == "no":
            return "iyi", "SSH yalnız anahtarla giriyor", None
        return ("kotu", "SSH parolayla girişe açık", "Önce bilgisayarının anahtarını araca ekle, sonra parolayla girişi kapat.",
                "printf 'PasswordAuthentication no\\nKbdInteractiveAuthentication no\\n' | sudo tee /etc/ssh/sshd_config.d/00-zifyr.conf && sudo systemctl reload ssh")

    def _sistem(self):
        if not self.pi:
            return "bilinmiyor", "Benzetimde sistem güncellemesine bakılmaz", None
        komut = "sudo apt update && sudo apt full-upgrade"
        t = self._son_yukseltme()
        if t is None:
            return "bilinmiyor", "Kayıtlarda sistem güncellemesi bulunamadı", "Sistemi araçta güncelle.", komut
        gun = int((self.simdi() - t) / 86400)
        if gun < 0:
            return "bilinmiyor", "Aracın saati yanlış, güncelleme yaşı hesaplanamadı", "Aracı internete bağlayıp yeniden denetle."
        if gun >= ESKI_GUN:
            return "kotu", f"Sistem {gun} gündür güncellenmedi", "Sistemi araçta güncelle.", komut
        return "iyi", f"Sistem {gun} gün önce güncellendi" if gun else "Sistem bugün güncellendi", None

    def _son_yukseltme(self):
        """apt geçmişindeki son "upgrade". Yalnız liste indirmek (apt update) ya da tek paket kurmak güncelleme sayılmaz."""
        for f in [self.kok / "var/log/apt/history.log", *(self.kok / f"var/log/apt/history.log.{i}.gz" for i in range(1, 7))]:
            try:
                m = gzip.decompress(f.read_bytes()).decode("utf-8", "replace") if f.suffix == ".gz" else f.read_text(encoding="utf-8", errors="replace")
            except (OSError, EOFError):
                continue
            t = [b for b in re.split(r"\n\s*\n", m) if re.search(r"^Commandline: .*(upgrade)", b, re.M) and re.search(r"^End-Date: ", b, re.M)]
            if t:
                return time.mktime(time.strptime(re.search(r"^Start-Date: (\S+)\s+(\S+)", t[-1], re.M).expand(r"\1 \2"), "%Y-%m-%d %H:%M:%S"))
        return None

    def _kart(self):
        k = self.kartlar()
        if not k:
            return None
        no = lambda s: tuple(int(x) for x in s.split("."))      # noqa: E731
        eski = [x["ad"] for x in k if x["surum"] and no(x["surum"]) < no(self.kart_en_az)]
        if eski:
            return "kotu", f"Eski yazılımlı kart: {', '.join(eski)}", "Kartı bilgisayardan USB ile güncelle."
        if any(not x["surum"] for x in k):
            return "bilinmiyor", "Yanıt vermeyen kart var, yazılımı okunamadı", "Kart bağlanınca yeniden denetle."
        return "iyi", f"Araç ve kart yazılımları uyumlu ({self.surum})" if self.surum else "Kart yazılımları uyumlu", None

    def _dosya(self):
        acik = []
        for f in self.gizli:
            try:
                if f.stat().st_mode & 0o077:
                    acik.append(f)
            except FileNotFoundError:
                pass
            except OSError:
                return "bilinmiyor", "Gizli dosyaların izinleri okunamadı", None
        if acik:
            return ("kotu", "Gizli dosyaları bu bilgisayardaki başka kullanıcılar okuyabiliyor", "İzinleri yalnız sana aç.",
                    "chmod 600 " + " ".join("'" + str(f).replace("'", "'\\''") + "'" for f in acik))
        return "iyi", "Gizli dosyaları yalnız araç okuyabiliyor", None
