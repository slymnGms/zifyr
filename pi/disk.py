# -*- coding: utf-8 -*-
"""Zifyr küçük dosya yazma: elektrik hangi anda kesilirse kesilsin dosyanın ya eskisi ya yenisi durur, yarımı kalmaz. Belge: ../koruma.md § 12.

Yol: geçici dosya → fsync → yerine koy → klasör fsync. fsync'siz "yerine koyma" yetmez: ad değişir ama içerik diske inmemiş olabilir, güç gidince
dosya boş açılır. SD kartta fsync 100 ms'yi geçebilir: sürüş çevrimini (50 Hz) çalıştıran iş parçacığından arkada() çağrılır, yaz() değil.
Bozulmayı da fark etmesi gereken kayıtlar için kalici.py (iki yuva, özet)."""
import atexit
import logging
import os
import threading

log = logging.getLogger("zifyr")
_kosul = threading.Condition()
_sira, _surec, _mesgul = {}, None, False


def yaz(yol, metin):
    """Bütün ya da hiç; bitene kadar bekler. OSError çağırana gider."""
    yol = os.fspath(yol)
    klasor = os.path.dirname(yol) or "."
    os.makedirs(klasor, exist_ok=True)
    gecici = yol + ".yeni"
    with open(gecici, "wb") as f:
        f.write(metin if isinstance(metin, bytes) else metin.encode("utf-8"))
        f.flush()
        os.fsync(f.fileno())
    os.replace(gecici, yol)
    fd = os.open(klasor, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def arkada(yol, metin, hata):
    """Sıraya koyar, hemen döner. Aynı dosyanın bekleyen eskisi atlanır, en yenisi yazılır. hata(exc): yazılamazsa, yazan iş parçacığında çağrılır."""
    global _surec
    with _kosul:
        _sira[os.fspath(yol)] = (metin, hata)
        if _surec is None or not _surec.is_alive():
            _surec = threading.Thread(target=_calis, daemon=True, name="disk")
            _surec.start()
        _kosul.notify_all()


def _calis():
    global _mesgul
    while True:
        with _kosul:
            _mesgul = False
            _kosul.notify_all()
            _kosul.wait_for(lambda: _sira)
            yol = next(iter(_sira))
            metin, hata = _sira.pop(yol)
            _mesgul = True
        try:
            yaz(yol, metin)
        except OSError as exc:
            hata(exc)
        except Exception:                                    # biri bozuk diye öbür dosyalar yazılmadan kalmasın
            log.exception("%s yazılamadı", yol)


def bosalt(sn=3.0):
    """Sıradakiler yazılana kadar bekler (kapanış, testler). Dönüş: bitti mi."""
    with _kosul:
        return _kosul.wait_for(lambda: not _sira and not _mesgul, sn)


atexit.register(bosalt)
