# -*- coding: utf-8 -*-
"""Sesli komut ve serbest cümle (../erisim.md): kapalı komut listesi ve cümleyi listedeki komuta çeviren yerel kural.

Ses araca hiç gelmez; telefon kendi tanımasıyla yazıya döker, buraya yalnız cümle gelir. Cümle saklanmaz, günlüğe yazılmaz.
Listede sürüş, kilit açma, hızı ya da sınırı artırma YOKTUR ve olamaz: liste kapalıdır, çıktı yalnız bu listeden seçilir. Hareketle ilgili
tek komut "dur"dur. Listedeki söz aynen söylenirse iş hemen yapılır; başka bir cümleden çıkarılan iş onay ister (erisim.py).
Her iş, ekrandaki düğmenin gönderdiği iletinin kuralından geçer (ILETI, ozellik.ISTEK): araçta yoksa uygulanmaz."""
import asyncio
import json
import re
import time
from pathlib import Path

SOZLUK = json.loads((Path(__file__).resolve().parent / "komut_sozluk.json").read_text(encoding="utf-8"))
UZUN = 120
SADE = {0xE7: "c", 0x11F: "g", 0x131: "i", 0xF6: "o", 0x15F: "s", 0xFC: "u", 0xE2: "a", 0xEE: "i", 0xFB: "u"}      # ç ğ ı ö ş ü â î û
DUR = frozenset({"dur", "durdur", "stop"})
DOLGU = frozenset({"zifyr", "lutfen", "hadi", "please", "bana", "simdi"})
# Bunlardan biri geçen cümle (listede aynen yoksa) hiçbir komuta çevrilmez
SURUS = frozenset(SOZLUK.pop("_surus"))
SURUS_BAS = ("kilid", "kilit")
OLUMSUZ = re.compile(r"^(ac|kapat|yak|sondur|cek|sakla|kaydet|goster|dusur|azalt|birak|kis|et|gec|tut|yap|bul)(ma|me)(yin|yiniz|sin)?$|^(dont|not|never)$")
RET_SURUS = "Sesle araç yürütülmez, kilit açılmaz, hız artırılmaz"
ANLAMADIM = "Anlayamadım. Listedeki sözlerden birini dene"


def sade(metin):
    """Karşılaştırma biçimi: küçük harf, Türkçe harfler sadeleşir, noktalama düşer."""
    m = metin[:UZUN].replace("İ", "i").replace("I", "i").lower().replace("’", "").replace("'", "")
    m = m.translate(SADE)
    return " ".join(w for w in re.sub(r"[^a-z0-9]+", " ", m).split() if w not in DOLGU)


TAM = {sade(s): k for k, d in SOZLUK.items() for s in d["tr"] + d["en"]}


def _gecer(kok, m):
    """kok cümlede bir sözün başında mı? İki harfliler (aç, on) sözün tamamı olmalı: "açık" aç değildir."""
    return re.search(rf"\b{kok}{'' if len(kok) > 2 else chr(92) + 'b'}", m) is not None


def coz(metin):
    """Dönüş: ("dur", None) | ("tam", komut) | ("oner", [komut, …]) | ("ret", cümle)."""
    if not isinstance(metin, str):
        return "ret", ANLAMADIM
    m = sade(metin)
    soz = m.split()
    if DUR & set(soz):
        return "dur", None
    if m in TAM:
        return "tam", TAM[m]
    if SURUS & set(soz) or any(w.startswith(SURUS_BAS) for w in soz):
        return "ret", RET_SURUS
    if any(OLUMSUZ.match(w) for w in soz):
        return "ret", ANLAMADIM
    puan = {}
    for k, d in SOZLUK.items():
        if any(_gecer(h, m) for h in d["haric"]):
            continue
        for kural in d["kural"]:
            if all(any(_gecer(sade(kok), m) for kok in grup) for grup in kural):
                puan[k] = max(puan.get(k, 0), len(kural))
    if not puan:
        return "ret", ANLAMADIM
    en = max(puan.values())
    return "oner", [k for k in SOZLUK if puan.get(k) == en][:3]


# ---- işler: her biri neden yapılamadığını (cümle) ya da None döndürür ----
def _far(acik):
    def f(p):
        if not acik and _yuruyor(p):
            return "Önce aracı durdur"
        p.konfor.far_elle()
        p.head = acik
        return p.apply()
    return f


def _yuruyor(p):
    return abs(p.v) > 0.05 or abs(p.out_t) > 0.02 or abs(p.inp["t"]) > 0.02


def _far_oto(p):
    if p.konfor.olcer.neden:
        return p.konfor.olcer.neden
    if not p.konfor.far.acik:
        p.konfor._far_oto(True)


def _park(p):
    """Geri viteste kendiliğinden açılan hâliyle aynı: ileri hızlanınca kapanır, elle açılan park modu gibi hızı kısmayı sürdürmez."""
    if not p.park:
        p.park, p._park_auto = True, True
        p.apply()


def _sakla(p):
    if p.kayit is None:
        return "Bu araçta sürüş kaydı kapalı"
    p.kayit.sakla()


def _foto(p):
    try:
        dongu = asyncio.get_running_loop()
    except RuntimeError:
        return "Fotoğraf çekilemedi"
    if p.konfor.foto.cam is None:
        return "Bu araçta kamera yok"

    async def yolla(d):
        if d.get("hata"):
            p.notice = (d["hata"], time.monotonic())
    dongu.create_task(p.konfor.mesaj({"ne": "foto", "is": "cek"}, None, yolla))


def _bul(p):
    if p.konfor.bul_engeli():
        return "Araç hareket ediyor"
    p.konfor.bul.baslat(time.monotonic(), False)


def _isik(d):
    def f(p):
        if p.isik_merkez is None:
            return "Bu araçta yok"
        r = p.isik_merkez.mesaj(d)
        return None if r is None or r["tamam"] else r["yazi"]
    return f


def _ses(acik):
    def f(p):
        p.sound.on = acik
    return f


def _kip(delta=0, index=None):
    def f(p):
        if p.mode_i == 0:
            return "Zaten en yavaş kipte"
        p.set_mode(delta, index)
    return f


def _karakter(ad):
    def f(p):
        k = p.karakter
        if k._ust(k.t[ad]) > k._ust(k.k):
            return "Seçili sürüş karakteri daha yavaş, o kaldı"
        k.sec(ad, time.monotonic())
    return f


def _sabit(p):
    p.konfor.sabitle(False, "komut")


def _asistan(p):
    if not p.assist:
        p.toggle("assist")


def pil(p):
    b, s = p.battery, p.pil.ozet()
    if b.pct is None:
        return "Pil ölçülmüyor"
    dk = s.get("minLeft")
    return f"Pil %{round(b.pct)} dolu" if dk is None else f"Pil %{round(b.pct)} dolu, yaklaşık {round(dk)} dakika kaldı"


# komut: (ekrandaki adı, yapılınca söylenen, eşdeğer ileti, iş). İş None: erisim.py yapar
KOMUT = {
    "far_ac": ("Farı aç", "Far açıldı", ("head", {}), _far(True)),
    "far_kapat": ("Farı kapat", "Far kapandı", ("head", {}), _far(False)),
    "far_oto": ("Otomatik farı aç", "Otomatik far açıldı", ("konfor", {"ne": "far"}), _far_oto),
    "park_ac": ("Park modunu aç", "Park modu açıldı", ("park", {}), _park),
    "kayit_sakla": ("Kaydı sakla", "Kayıt saklandı", None, _sakla),
    "foto_cek": ("Fotoğraf çek", "Fotoğraf çekiliyor", ("konfor", {"ne": "foto", "is": "cek"}), _foto),
    "bul": ("Aracı buldur", "Işıklar yanıp sönüyor", None, _bul),
    "nobet_ac": ("Nöbeti aç", "Nöbet açıldı", ("nobet", {}), lambda p: p.nobet.ac(p) if p.nobet else "Bu araçta nöbet yok"),
    "pil_goster": ("Pili ışıkla göster", "Pil ışıkla gösteriliyor", ("isik", {"is": "pil"}), _isik({"is": "pil"})),
    "pil_soyle": ("Pili söyle", None, None, None),
    "ses_kapat": ("Aracın sesini kapat", "Aracın sesi kapandı", ("sound", {}), _ses(False)),
    "ses_ac": ("Aracın sesini aç", "Aracın sesi açıldı", ("sound", {}), _ses(True)),
    "yavas_kip": ("En yavaş kipe geç", "En yavaş kipe geçildi", ("mode", {}), _kip(index=0)),
    "kip_dusur": ("Hız kipini düşür", "Hız kipi düştü", ("mode", {}), _kip(-1)),
    "eco": ("Yumuşak sürüşe geç", "Yumuşak sürüş açıldı", ("karakter", {}), _karakter("eco")),
    "kaygan": ("Kaygan zemine geç", "Kaygan zemin açıldı", ("karakter", {}), _karakter("kaygan")),
    "sabit_birak": ("Hız sabitlemeyi kapat", "Hız sabitleme kapandı", None, _sabit),
    "asistan_ac": ("Sürüş asistanını aç", "Sürüş asistanı açıldı", ("assist", {}), _asistan),
    "kamp_ac": ("Kamp lambasını aç", "Kamp lambası açıldı", ("isik", {"is": "kamp"}), _isik({"is": "kamp", "acik": True})),
    "kamp_kapat": ("Kamp lambasını kapat", "Kamp lambası kapandı", ("isik", {"is": "kamp"}), _isik({"is": "kamp", "acik": False})),
    "rutin_aksam": ("Akşam sürüşünü hazırla", None, None, None),
}


def uygula(p, ad):
    """Dönüş: (yapıldı mı, söylenecek cümle). Yalnız KOMUT'taki işi yapar."""
    _, oldu, ileti, f = KOMUT[ad]
    if ileti and (n := p.yok(*ileti)):
        return False, n
    if ad == "pil_soyle":
        return True, pil(p)
    n = f(p)
    return n is None, n or oldu


def liste(p):
    """Bu araçta yapılabilen komutlar ve örnek sözleri."""
    return [{"id": k, "ad": v[0], "soz": SOZLUK[k]["tr"][0], "sozEn": SOZLUK[k]["en"][0]} for k, v in KOMUT.items() if not (v[2] and p.yok(*v[2]))]
