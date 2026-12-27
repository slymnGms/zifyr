# -*- coding: utf-8 -*-
"""Parça fotoğrafları: ayda bir lastik, dişli ve amortisör; eskisiyle yan yana bakılır. Belge: ../saglik-gecmisi.md § 6.

Fotoğrafı yorumlamaz, "aşınmış" demez: karşılaştırmayı kullanıcı yapar. Dosyalar araçta kalır, hiçbir yere gönderilmez; arıza raporuna ve ayar
yedeğine girmez. Telefonun fotoğrafa yazdığı konum, saat ve cihaz bilgisi (EXIF) diske yazılmadan atılır."""
import os
import re
import shutil
import threading
from pathlib import Path

PARCA = {"on_lastik": "Ön lastik", "arka_lastik": "Arka lastik", "disli": "Dişli", "amortisor": "Amortisör"}
EN_BUYUK, EN_KENAR = 1_500_000, 4096                         # telefon sayfası 1280 piksele küçültüp yollar
EN_COK = 13                                                  # parça başına: ilk fotoğraf + son bir yıl
AY_S = 30 * 86400
BOS_EN_AZ = 200e6                                            # kartta bu kadar yer kalmadan fotoğraf alınmaz
AD = re.compile(r"(%s)-(\d{6})-(\d{1,11})\.jpg" % "|".join(PARCA))


def temizle(b):
    """Geçerli bir JPEG'i yan bilgileri (EXIF, XMP, yorum) atılmış olarak döndürür; değilse ValueError."""
    if b[:2] != b"\xff\xd8" or b[-2:] != b"\xff\xd9":
        raise ValueError("JPEG değil")
    out, i, olcu = bytearray(b[:2]), 2, None
    while True:
        if i + 4 > len(b) or b[i] != 0xFF:
            raise ValueError("JPEG bozuk")
        m = b[i + 1]
        if m == 0xFF:                                        # dolgu
            i += 1
            continue
        n = int.from_bytes(b[i + 2:i + 4], "big")
        if m in (0x00, 0x01, 0xD8, 0xD9) or 0xD0 <= m <= 0xD7 or n < 2 or i + 2 + n > len(b):
            raise ValueError("JPEG bozuk")
        if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
            if n < 8:
                raise ValueError("JPEG bozuk")
            olcu = int.from_bytes(b[i + 7:i + 9], "big"), int.from_bytes(b[i + 5:i + 7], "big")
        if not (0xE1 <= m <= 0xEF or m == 0xFE):
            out += b[i:i + 2 + n]
        i += 2 + n
        if m == 0xDA:
            break
    if olcu is None or not all(1 <= x <= EN_KENAR for x in olcu):
        raise ValueError("JPEG ölçüsü uygun değil")
    # Görüntü verisi. İlk "görüntü bitti" işaretinden sonrası atılır: oraya ikinci bir fotoğraf ya da metin eklenmiş olabilir.
    # Aşamalı JPEG'de taramalar arasında yeni bölüm gelir; onların yan bilgileri de aynı kurala uyar.
    while True:
        j = b.find(b"\xff", i)
        if j < 0 or j + 1 >= len(b):
            raise ValueError("JPEG bozuk")
        m = b[j + 1]
        if m == 0x00 or 0xD0 <= m <= 0xD7:
            out += b[i:j + 2]
            i = j + 2
        elif m == 0xFF:
            out += b[i:j + 1]
            i = j + 1
        elif m == 0xD9:
            return bytes(out + b[i:j + 2])
        else:
            n = int.from_bytes(b[j + 2:j + 4], "big")
            if m in (0x01, 0xD8) or n < 2 or j + 2 + n > len(b):
                raise ValueError("JPEG bozuk")
            out += b[i:j]
            if not (0xE1 <= m <= 0xEF or m == 0xFE):
                out += b[j:j + 2 + n]
            i = j + 2 + n


class ParcaFoto:
    """Dizin işleri web iş parçacığındadır, sürüş döngüsü hiç dokunmaz."""

    def __init__(self, dizin, saat=lambda: None):
        self.k, self.saat, self.kilit = Path(dizin) / "parca_foto", saat, threading.Lock()

    def _dosyalar(self, parca=None):
        try:
            l = [(int(m[2]), m[1], int(m[3]) or None, y) for y in self.k.iterdir() if (m := AD.fullmatch(y.name))]
        except FileNotFoundError:
            return []
        return sorted((x for x in l if parca in (None, x[1])), key=lambda x: x[0])

    def liste(self):
        """[{"id", "ad", "fotolar": [{"no", "saat"}] eskiden yeniye, "geldi": bir ay doldu mu (saat bilinmiyorsa None)}]"""
        s, d, out = self.saat(), self._dosyalar(), []
        for p, ad in PARCA.items():
            f = [{"no": no, "saat": t} for no, q, t, _ in d if q == p]
            son = f[-1]["saat"] if f else None
            out.append({"id": p, "ad": ad, "fotolar": f, "geldi": None if not s or not son else s - son >= AY_S})
        return out

    def ekle(self, parca, veri):
        """Dönüş: None ya da ekranda gösterilecek ret."""
        if parca not in PARCA:
            return "Bu parça listede yok"
        try:
            veri = temizle(veri)
        except ValueError:
            return "Fotoğraf okunamadı. Yeniden çek"
        with self.kilit:
            self.k.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(self.k).free < BOS_EN_AZ:
                return "Hafıza kartında yer kalmadı. Eski kayıtları sil"
            no = max((x[0] for x in self._dosyalar()), default=0) + 1
            y = self.k / f"{parca}-{no:06d}-{int(self.saat() or 0)}.jpg"
            g = y.with_suffix(".yaz")
            with open(g, "wb") as f:
                f.write(veri)
                f.flush()
                os.fsync(f.fileno())
            os.replace(g, y)
            d = self._dosyalar(parca)
            for x in d[1:max(1, len(d) - EN_COK + 1)]:       # ilk fotoğraf hep durur: karşılaştırmanın başlangıcıdır
                x[3].unlink(missing_ok=True)
        return None

    def yol(self, no):
        return next((y for n, _, _, y in self._dosyalar() if n == no), None)

    def sil(self, no):
        with self.kilit:
            y = self.yol(no) if type(no) is int else None
            if y is None:
                return "Bu fotoğraf bulunamadı"
            y.unlink(missing_ok=True)
        return None
