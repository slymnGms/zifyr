# -*- coding: utf-8 -*-
"""Viraj farı, karşılama dalgası ve uğurlama ışığı (../karakter-ve-defter.md § 1–2). Yalnız çizim ve zamanlama; hiçbir çıkışı sürmez.

Üçü de yardımcı ışıktır: fren, sinyal, dörtlü, engel ve arıza ışığının yandığı yere dokunmaz. Viraj farı ve karşılama yalnız parlatır,
uğurlama yalnız kapalı aracın kilit nabzının üstünde durur."""

BEYAZ, KIRMIZI = (1.0, 0.9, 0.8), (1.0, 0.03, 0.01)   # zifyr.WHITE, RED

# ---- viraj farı ----
VIRAJ_BAS, VIRAJ_TAM = 0.08, 0.35        # direksiyon payı: küçük düzeltmede yanmaz; tam parlaklık sinyalin açıldığı yerde (isik_ek.Sinyal.AC)
VIRAJ_SN = 0.25                          # sıfırdan tama en kısa geçiş: titreyen direksiyonda ışık titremesin


class Viraj:
    """Dönülen taraf ve parlaklık: −1 (sol) … 1 (sağ), yumuşatılmış."""

    def __init__(self):
        self.duzey, self._t = 0.0, None

    def adim(self, now, s, yanar):
        dt = 0.0 if self._t is None else min(0.1, max(0.0, now - self._t))
        self._t = now
        hedef = 0.0
        if yanar and abs(s) > VIRAJ_BAS:
            hedef = min(1.0, (abs(s) - VIRAJ_BAS) / (VIRAJ_TAM - VIRAJ_BAS)) * (1 if s > 0 else -1)
        adim = dt / VIRAJ_SN
        self.duzey += max(-adim, min(adim, hedef - self.duzey))
        return self.duzey


def viraj(out, px, duzey, parlak, bolgeler, v_pah):
    """Dönülen yanın V kolu (sinyalin dış ucu dışında) ve solungacı. bolgeler: açık olan bölgeler."""
    yan, e = (1 if duzey > 0 else -1), abs(duzey) * parlak
    if e < 0.01:
        return out
    yeni = list(out)
    for i, (zone, side, _i, t, _u) in enumerate(px):
        if side == yan and zone in bolgeler and (zone == "gill" or zone == "v" and t <= v_pah):
            yeni[i] = tuple(max(a, b * e) for a, b in zip(out[i], BEYAZ))
    return yeni


# ---- karşılama: önden arkaya ----
SELAM_SN = 1.6
_DALGA, _SONUS = 1.0, 0.6                # dalganın arkaya varması; hepsinin birlikte sönmesi (sn)


def konum(zone, i, t, u):
    """Pikselin araç boyunca yeri: 0 burun … 1 arka."""
    return {"v": 0.10 * min(1.0, abs(u)), "hood": 0.15 + 0.25 * ((4 - i) + t) / 5, "gill": 0.42 + 0.08 * (i + t) / 3,
            "sill": 0.5 + 0.3 * t, "fin": 0.75 + 0.15 * t, "tail": 0.9 + 0.1 * min(1.0, abs(u))}.get(zone)


def renk(zone):
    return BEYAZ if zone in ("v", "hood", "gill") else KIRMIZI


def selam(x, zone, i, t, u):
    """0…1: x saniyesinde pikselin parlaklığı. Burun altı (engel ve pil uyarısı) hiç katılmaz."""
    k = konum(zone, i, t, u)
    if k is None:
        return 0.0
    ac = min(1.0, max(0.0, (x / _DALGA - k) * 5))
    son = min(1.0, max(0.0, (SELAM_SN - x) / _SONUS))
    return ac * son * (0.45 if zone == "tail" else 0.9)      # arka, fren ışığı kadar parlamaz


# ---- uğurlama ----
VEDA_DUR, VEDA_SON = 1.5, 2.5            # yanık kalma ve sönüş (sn)


class Veda:
    """Araç kapatılınca başlar. Gücün sırasını (PowerState) okumaz bile: kapanma hiçbir koşulda bunu beklemez."""

    def __init__(self):
        self._t0, self._acikti = None, None

    def adim(self, now, durum, engel):
        """durum: PowerState.state. Dönüş: uğurlamanın kaçıncı saniyesi ya da None."""
        kapali = durum in ("shut", "off")
        if kapali and self._acikti and not engel:
            self._t0 = now
        self._acikti = not kapali
        if self._t0 is not None and (engel or not kapali or now - self._t0 >= VEDA_DUR + VEDA_SON):
            self._t0 = None
        return None if self._t0 is None else now - self._t0


def veda(out, px, x, parlak, bolgeler):
    """Ön bant beyaz, yan çizgi ve arka bant kırmızı yanar; sönerken yerini kapalı aracın kendi ışığına bırakır."""
    e = 1.0 if x < VEDA_DUR else max(0.0, 1 - (x - VEDA_DUR) / VEDA_SON)
    e *= e                                                   # göz parlaklığı üstel algılar: doğrusal sönüş ani görünür
    yeni = list(out)
    for i, (zone, *_r) in enumerate(px):
        if zone in bolgeler and zone in ("v", "gill", "sill", "tail"):
            g = parlak * {"v": 0.7, "gill": 0.4, "sill": 0.35, "tail": 0.35}[zone]
            yeni[i] = tuple(a * (1 - e) + b * g * e for a, b in zip(out[i], renk(zone)))
    return yeni
