#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dışarıdan nöbet izlemenin tünel yardımcısı (../ev.md). Araçta YÖNETİCİ olarak çalışan tek küçük parça budur.

install.sh --disari bu dosyayı /usr/local/sbin/zifyr-tunel olarak kopyalar (sahibi root, sunucu değiştiremez) ve sunucuya yalnız onu
parolasız çalıştırma izni verir. Dört iş yapar:  kur (ayar standart girdiden)  ·  ac  ·  kapat  ·  sil

  * Tünelin gizli anahtarı burada üretilir, /etc/zifyr/tunel.key içinde durur (yalnız root okur) ve hiçbir zaman yazdırılmaz.
  * Tünelden içeri yalnız izleme sayfasının kapısı açıktır. Sürüş sunucusu, SSH ve ev ağının geri kalanı çekirdekte (nftables) düşürülür;
    bu kural kurulamazsa tünel de açılmaz.
Yalnız standart kitaplık; öbür Zifyr dosyalarından bağımsızdır. Gerçek araçta denenmedi."""
import base64
import ipaddress
import json
import os
import re
import subprocess
import sys
from pathlib import Path

AD, KAPI = "zifyr", 8181
OZEL = tuple(map(ipaddress.ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fd00::/8")))


class Hata(Exception):
    pass


def denetle(d):
    """Girdinin her alanı burada baştan yazılır: ayar dosyasına satır (PostUp gibi) sokulamaz."""
    if not isinstance(d, dict):
        raise Hata("İstek anlaşılmadı")
    an, uc, adres, izin = d.get("sunucu"), d.get("uc"), d.get("adres"), d.get("izin")
    try:
        if not isinstance(an, str) or len(base64.b64decode(an, validate=True)) != 32:
            raise ValueError
    except ValueError:
        raise Hata("Sunucunun açık anahtarı 44 karakterlik WireGuard anahtarı olmalı") from None
    m = re.fullmatch(r"([A-Za-z0-9.\-]{1,253}|\[[0-9A-Fa-f:]{2,45}\]):([0-9]{1,5})", uc if isinstance(uc, str) else "")
    if not m or not 1 <= int(m[2]) <= 65535:
        raise Hata("Sunucu adresini kapısıyla yaz, örneğin ev.ornek.com:51820")
    try:
        ip = ipaddress.ip_address(adres if isinstance(adres, str) else "")
    except ValueError:
        raise Hata("Aracın tüneldeki adresini yaz, örneğin 10.9.0.5") from None
    if not isinstance(izin, list) or not 1 <= len(izin) <= 4:
        raise Hata("İzleyecek telefonun tüneldeki adresini yaz, örneğin 10.9.0.2")
    aglar = []
    for x in izin:
        try:
            aglar.append(ipaddress.ip_network(x if isinstance(x, str) else "", strict=False))
        except ValueError:
            raise Hata("İzleyecek telefonun tüneldeki adresini yaz, örneğin 10.9.0.2") from None
    for n in [ipaddress.ip_network(ip), *aglar]:
        if not any(n.version == o.version and n.subnet_of(o) for o in OZEL):
            raise Hata("Tünel adresleri özel ağdan olmalı (10. ile başlayanlar gibi)")
    if any(n.prefixlen < (24 if n.version == 4 else 64) for n in aglar):
        raise Hata("İzin verilen adres aralığı çok geniş, telefonun kendi adresini yaz")
    return {"sunucu": an, "uc": uc, "adres": str(ip), "izin": [str(n) for n in aglar]}


def ayar_metni(c, anahtar_yolu):
    ip = ipaddress.ip_address(c["adres"])
    t = f"inet {AD}_tunel"
    return "\n".join([
        "# Zifyr: tunel.py yazar, elle değiştirme", "[Interface]", f"Address = {ip}/{ip.max_prefixlen}",
        f"PreUp = nft add table {t}; nft flush table {t}",
        f"PreUp = nft add chain {t} giris '{{ type filter hook input priority -10; policy accept; }}'",
        f"PreUp = nft add chain {t} gecis '{{ type filter hook forward priority -10; policy accept; }}'",
        f"PreUp = nft add rule {t} giris iifname %i ip daddr {ip} tcp dport {KAPI} accept" if ip.version == 4 else
        f"PreUp = nft add rule {t} giris iifname %i ip6 daddr {ip} tcp dport {KAPI} accept",
        f"PreUp = nft add rule {t} giris iifname %i drop",
        f"PreUp = nft add rule {t} gecis iifname %i drop",
        f"PostUp = wg set %i private-key {anahtar_yolu}",
        f"PostDown = nft delete table {t}",
        "[Peer]", f"PublicKey = {c['sunucu']}", f"Endpoint = {c['uc']}", f"AllowedIPs = {', '.join(c['izin'])}", "PersistentKeepalive = 25", ""])


class Tunel:
    def __init__(self, kok="/etc", kos=None):
        self.key, self.conf = Path(kok) / "zifyr" / "tunel.key", Path(kok) / "wireguard" / f"{AD}.conf"
        self.kos = kos or self._kos

    @staticmethod
    def _kos(k, girdi=None):
        r = subprocess.run(k, input=girdi, capture_output=True, text=True, timeout=30)
        if r.returncode:
            raise Hata("Tünel açılamadı" if k[0] == "wg-quick" else "Tünel aracı hata verdi")
        return r.stdout.strip()

    @staticmethod
    def _yaz(yol, metin):
        yol.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        g = yol.with_name(yol.name + ".yeni")
        g.unlink(missing_ok=True)
        with os.fdopen(os.open(g, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
            f.write(metin)
            f.flush()
            os.fsync(f.fileno())
        os.replace(g, yol)

    def kur(self, d):
        """Dönüş: aracın açık anahtarı (sunucuya eklenecek)."""
        c = denetle(d)
        if not self.key.exists():
            self._yaz(self.key, self.kos(["wg", "genkey"]) + "\n")
        self._yaz(self.conf, ayar_metni(c, self.key))
        return self.kos(["wg", "pubkey"], self.key.read_text())

    def kapat(self):
        if self.conf.exists():
            try:
                self.kos(["wg-quick", "down", AD])
            except Hata:                                     # zaten kapalı olabilir; kapandığına arayüzden bakılır
                if AD in self.kos(["wg", "show", "interfaces"]).split():
                    raise

    def ac(self):
        if not self.conf.exists() or not self.key.exists():
            raise Hata("Tünel henüz kurulmadı")
        self.kapat()
        self.kos(["wg-quick", "up", AD])

    def sil(self):
        """Önce anahtar: tünel kapanmasa bile araç yeniden açılınca bağlanamaz."""
        for y in (self.key, self.key.with_name(self.key.name + ".yeni")):
            y.unlink(missing_ok=True)
        try:
            self.kapat()
        finally:
            self.conf.unlink(missing_ok=True)


def main(argv=None, tunel=None, girdi=None):
    a = sys.argv[1:] if argv is None else argv
    t = tunel or Tunel()
    os.environ["PATH"] = "/usr/sbin:/usr/bin:/sbin:/bin" if tunel is None else os.environ.get("PATH", "")
    try:
        if a == ["kur"]:
            print(t.kur(json.loads((girdi or sys.stdin).read(4096))))
        elif a in (["ac"], ["kapat"], ["sil"]):
            getattr(t, a[0])()
        else:
            raise Hata("kullanım: zifyr-tunel kur | ac | kapat | sil")
    except Hata as h:
        print(h, file=sys.stderr)
        return 2
    except (OSError, ValueError, subprocess.SubprocessError):
        print("Tünel aracı hata verdi", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
