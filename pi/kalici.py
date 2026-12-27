# -*- coding: utf-8 -*-
"""Zifyr kalıcı kayıt: elektrik yazarken kesilse de eldeki son sağlam kayıt okunur. Yalnız standart kitaplık.

İki yuva (ad.a.json, ad.b.json) sırayla yazılır: geçici dosya → fsync → yerine koy → klasör fsync. Yazma hangi anda kesilirse
kesilsin öbür yuva dokunulmamış durur. Her yuvada sıra numarası ve içeriğin SHA-256 özeti vardır; özeti tutmayan yuva okunmaz.
Yazma ayrı iş parçacığındadır: SD kartta fsync 100 ms'yi geçebilir, sürüş çevrimi (50 Hz) beklememeli."""
import hashlib
import json
import logging
import os
import threading
from pathlib import Path

log = logging.getLogger("zifyr")


def _metin(veri):
    return json.dumps(veri, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _ozet(metin):
    return hashlib.sha256(metin.encode("utf-8")).hexdigest()


class Kalici:
    """durum: yeni (kayıt yok) | tamam | yedekten (bir yuva bozuktu, öbürü okundu) | bozuk (hiçbiri okunamadı, .bozuk olarak saklandı)"""

    def __init__(self, dizin, ad, denetle=lambda veri: veri):
        """denetle(veri): içeriği doğrular, gerekirse düzeltip döndürür; ValueError / TypeError / KeyError → yuva bozuk sayılır."""
        self.dizin, self.ad = Path(dizin), ad
        self.yuva = [self.dizin / f"{ad}.{k}.json" for k in "ab"]
        self.sira, self.durum, self.hata = 0, "yeni", None
        self._bekleyen, self._mesgul, self._kapali = None, False, False
        self._kosul = threading.Condition()
        self._is = None
        self.veri = self._oku(denetle)

    # ---- okuma ----
    def _oku(self, denetle):
        saglam, bozuk = [], []
        for y in self.yuva:
            try:
                ham = y.read_bytes()
            except FileNotFoundError:
                continue
            except OSError as exc:
                log.error("%s okunamadı: %s", y.name, exc)
                bozuk.append(y)
                continue
            try:
                d = json.loads(ham.decode("utf-8"))
                if d["ozet"] != _ozet(_metin(d["veri"])):
                    raise ValueError("özet tutmuyor")
                saglam.append((int(d["sira"]), denetle(d["veri"])))
            except (ValueError, TypeError, KeyError, AttributeError, RecursionError) as exc:
                log.error("%s bozuk (%s)", y.name, exc)
                bozuk.append(y)
        for y in bozuk:                                      # incelemek için sakla; bir sonraki yazma temiz yuvaya gider
            try:
                os.replace(y, y.with_suffix(".bozuk"))
            except OSError:
                pass
        if not saglam:
            self.durum = "bozuk" if bozuk else "yeni"
            return None
        self.durum = "yedekten" if bozuk else "tamam"
        self.sira, veri = max(saglam, key=lambda x: x[0])
        return veri

    # ---- yazma ----
    def yaz(self, veri):
        """Kaydı sıraya koyar, hemen döner. Yetişemezse aradakiler atlanır, en yenisi yazılır."""
        metin = _metin(veri)
        with self._kosul:
            self._bekleyen = metin
            if self._is is None:
                self._is = threading.Thread(target=self._calis, daemon=True, name=f"kayit-{self.ad}")
                self._is.start()
            self._kosul.notify_all()

    def _calis(self):
        while True:
            with self._kosul:
                self._mesgul = False
                self._kosul.notify_all()
                self._kosul.wait_for(lambda: self._bekleyen is not None or self._kapali)
                if self._bekleyen is None:
                    return
                metin, self._bekleyen, self._mesgul = self._bekleyen, None, True
            try:
                self._diske(metin)
                self.hata = None
            except OSError as exc:
                if self.hata is None:
                    log.error("%s yazılamadı: %s", self.ad, exc)
                self.hata = str(exc)

    def _diske(self, metin):
        sira = self.sira + 1
        self.dizin.mkdir(parents=True, exist_ok=True)
        hedef = self.yuva[sira % 2]
        gecici = hedef.with_suffix(".yeni")
        with open(gecici, "w", encoding="utf-8") as f:
            f.write(f'{{"sira":{sira},"ozet":"{_ozet(metin)}","veri":{metin}}}\n')
            f.flush()
            os.fsync(f.fileno())
        os.replace(gecici, hedef)
        fd = os.open(self.dizin, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        self.sira = sira

    def bosalt(self, sn=3.0):
        """Sıradaki yazma bitene kadar bekler (kapanış, testler). Dönüş: hepsi yazıldı mı."""
        with self._kosul:
            return self._kosul.wait_for(lambda: self._bekleyen is None and not self._mesgul, sn) and self.hata is None

    def kapat(self, sn=3.0):
        tamam = self.bosalt(sn)
        with self._kosul:
            self._kapali = True
            self._kosul.notify_all()
        return tamam
