# -*- coding: utf-8 -*-
"""Kamera karesinden küçük gri görüntü. JPEG çözme Pillow ile (python3-picamera2 onu da kurar); kare 1/4 ölçekte çözülür, Pi yorulmaz.
Hesaplar saf Python: Pillow yoksa gri() None verir, görüntüye dayanan özellikler kapalı kalır, sürüş etkilenmez."""
import io

GEN, YUK = 160, 120
BLOK = 10                                # 16 × 12 blok
SUTUN, SATIR = GEN // BLOK, YUK // BLOK


def var_mi():
    try:
        import PIL.Image  # noqa: F401
        return True
    except ImportError:
        return False


def gri(jpeg):
    """JPEG baytları → 160 × 120 gri (bytes) ya da None (bozuk kare, Pillow yok)."""
    try:
        from PIL import Image
        with Image.open(io.BytesIO(jpeg)) as im:
            im.draft("L", (GEN, YUK))
            im = im.convert("L")
            return (im if im.size == (GEN, YUK) else im.resize((GEN, YUK))).tobytes()
    except Exception:                    # bozuk JPEG'de Pillow türlü türlü hata verir; bir kare atlanır
        return None


def blok_ort(g):
    """Her bloğun ortalama parlaklığı (192 sayı)."""
    top = [0] * (SUTUN * SATIR)
    for y in range(0, YUK, 2):
        s, b = y * GEN, (y // BLOK) * SUTUN
        for x in range(SUTUN):
            top[b + x] += sum(g[s + x * BLOK:s + x * BLOK + BLOK])
    return [t / (BLOK * BLOK / 2) for t in top]


def degisen(a, b, esik=14.0):
    """İki kare arasında (blok ortalamaları) değişen blokların oranı. Genel ışık değişimi (lamba, bulut) düşülür."""
    kay = sorted(y - x for x, y in zip(a, b))[len(a) // 2]
    return sum(abs(y - x - kay) > esik for x, y in zip(a, b)) / len(a)
