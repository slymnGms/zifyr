# -*- coding: utf-8 -*-
"""gercek - gercekci elektronik katmani. Tek cagri: gercek.uygula(). Sahnedeki elektronik nesnelerin AGINI degistirir; ad, yer, ebeveyn, malzeme disi her sey ayni kalir."""


def uygula(yaz=print, atla=()):
    from . import takma as u
    return u.hepsi(yaz, atla)
