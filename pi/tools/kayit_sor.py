#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Araçtan aktarılan kayıtlara bilgisayarda soru sorma. Belge: ../../saglik-gecmisi.md § 7.
  python3 tools/kayit_sor.py zifyr-kayitlar.zip "hangi sürüşte pil en çok ısındı?"
  python3 tools/kayit_sor.py zifyr-kayitlar.zip "which drive had the hottest battery?"
  python3 tools/kayit_sor.py kayitlar/ --model qwen2.5-coder "80 metreden uzun sürüşlerde ortalama akım?"
  python3 tools/kayit_sor.py kayitlar/ --sorgu "SELECT ad, en_hiz_mps FROM kayit"

Sayı her zaman kayıtlardan, bir veritabanı sorgusuyla okunur; sorgu cevapla birlikte yazılır. Sık sorulanların sorgusu hazırdır; İngilizce sorulursa İngilizce yanıtlanır.
Kalan soruların sorgusunu, istenirse, bu bilgisayarda ZATEN çalışan bir dil modeli (Ollama) yazar. Modele yalnız soru ile sütun adları gider,
kayıtların kendisi gitmez. Araç model indirmez, bu bilgisayarın dışına bağlanmaz. Konum sütunları hiç okunmaz. Yalnız standart kitaplık."""
import argparse
import csv
import io
import json
import re
import sqlite3
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import olcum_kaydi as ok                                     # noqa: E402
from olcumler import CSV_AD                                  # noqa: E402

ADRES = "http://127.0.0.1:11434"
SURE_SN, EN_COK_SATIR, MODEL_SN = 5.0, 50, 120
# Okunan sütunlar. Enlem ve boylam bilerek yok: burada adı geçmeyen sütun atlanır
SUTUN = {"saniye": "sn", "tur": "", "hiz_mps": "m/sn", "yol_m": "m", "gerilim_v": "V", "akim_a": "A", "pil_yuzde": "%", "pil_c": "°C", "pi_c": "°C", "on_kart_c": "°C",
         "ana_kart_c": "°C", "arka_kart_c": "°C", "gaz": "", "fren": "", "direksiyon_derece": "°", "donme_dps": "°/sn", "egim_derece": "°", "yatma_derece": "°", "darbe_g": "g",
         "hucre_1_v": "V", "hucre_2_v": "V", "hucre_3_v": "V"}
METIN = {"gorulen": "ön kameranın gördükleri, örneği 'kisi:yol,arac:kenar'"}      # tür:yer, virgüllü; metin sütunu
GORULEN = (("kisi", "kişi", r"\b(kisi|insan|adam|cocuk)", "a person"), ("hayvan", "hayvan", r"\b(hayvan|kedi|kopek)", "an animal"), ("arac", "araç", r"\b(arac|araba)", "a vehicle"),
           ("bisiklet", "bisiklet", r"\bbisiklet", "a bicycle"), ("top", "top", r"\btop(u|lar\w*)?\b", "a ball"))
OZET = {"sure_sn": ("sn", "max(saniye) - min(saniye)"), "yol_m": ("m", None), "en_hiz_mps": ("m/sn", "max(abs(hiz_mps))"), "en_pil_c": ("°C", "max(pil_c)"),
        "en_pi_c": ("°C", "max(pi_c)"), "en_akim_a": ("A", "max(akim_a)"), "en_dusuk_gerilim_v": ("V", "min(gerilim_v)"), "en_darbe_g": ("g", "max(darbe_g)")}
ISLEV = {"max", "min", "avg", "sum", "count", "abs", "round", "total", "coalesce", "ifnull", "nullif", "like", "lower", "upper", "length", "substr", "cast", "group_concat", "sqrt",
         "row_number", "rank", "lag", "lead", "first_value", "last_value"}


class Olmaz(Exception):
    """Kullanıcıya söylenecek neden."""


# --- Kayıtları okuma ---------------------------------------------------------------
def sayi(x):
    try:
        return float(x.replace(",", ".")) if isinstance(x, str) else None if x is None or isinstance(x, bool) else float(x)
    except (ValueError, AttributeError, TypeError):
        return None


def csv_satir(f):
    """olcum.csv → (sütunlar, satırlar)."""
    r = csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""), delimiter=";")
    bas = next(r, [])
    if "saniye" not in bas:
        raise ValueError("ölçüm tablosu değil")
    return bas, r


def olay_satir(metin):
    """olaylar.txt → [(saniye, ad)]; olayın serbest metni alınmaz."""
    return [(sayi(m[1]), m[2].strip()) for m in re.finditer(r"^([+-][\d,]+) sn  (.+?)(?:  |$)", metin, re.M)]


def kaynaklar(yollar):
    """Verilen dosya ve klasörlerdeki her kayıt: (ad, tür, okuyucu, olaylar)."""
    for y in yollar:
        y = Path(y)
        if not y.exists():
            raise Olmaz(f"{y} bulunamadı.")
        for d in sorted(q for q in y.rglob("*") if q.is_file()) if y.is_dir() else [y]:
            if d.name.endswith(ok.UZANTI):
                yield d.name[:-len(ok.UZANTI)], "olcum", lambda d=d: (lambda b, s: ([CSV_AD.get(a, a) for a in b["alan"]], s))(*ok.oku(d)), []
            elif d.suffix.lower() == ".csv":
                yield (d.parent.name if d.name == "olcum.csv" else d.stem), None, lambda d=d: csv_satir(open(d, "rb")), \
                    olay_satir(d.with_name("olaylar.txt").read_text(encoding="utf-8-sig")) if d.name == "olcum.csv" and d.with_name("olaylar.txt").is_file() else []
            elif d.suffix.lower() == ".zip":
                with zipfile.ZipFile(d) as z:                # diske açılmaz, içinden okunur
                    adlar = set(z.namelist())
                    for n in sorted(a for a in adlar if a.lower().endswith(".csv")):
                        kl, o = n.rpartition("/")[0], n.rpartition("/")[0] + "/olaylar.txt" if "/" in n else "olaylar.txt"
                        yield kl or d.stem, None, lambda n=n: csv_satir(z.open(n)), olay_satir(z.read(o).decode("utf-8-sig")) if o in adlar else []


def yukle(yollar):
    """Bellekte veritabanı. Dönüş: (bağlantı, okunamayan dosyalar)."""
    db = sqlite3.connect(":memory:")
    db.execute(f"CREATE TABLE kayit(no INTEGER PRIMARY KEY, ad TEXT, tur TEXT, {', '.join(f'{k} REAL' for k in OZET)})")
    db.execute(f"CREATE TABLE olcum(kayit INTEGER, {', '.join(f'{k} REAL' for k in SUTUN)}, {', '.join(f'{k} TEXT' for k in METIN)})")
    db.execute("CREATE TABLE olay(kayit INTEGER, saniye REAL, ad TEXT)")
    bozuk, no = [], 0
    for ad, tur, oku, olaylar in kaynaklar(yollar):
        try:
            bas, satirlar = oku()
            yer = [(k, bas.index(k)) for k in (*SUTUN, *METIN) if k in bas]
            deger = [(no + 1, *(None if i >= len(s) else (s[i] or None) if k in METIN else sayi(s[i]) for k, i in yer)) for s in satirlar]
        except (ValueError, OSError, csv.Error, UnicodeDecodeError, zipfile.BadZipFile):
            bozuk.append(ad)
            continue
        no += 1
        tur = tur or ("kara_kutu" if "pil_c" in bas else "olcum")
        db.executemany(f"INSERT INTO olcum(kayit, {', '.join(k for k, _ in yer)}) VALUES ({', '.join('?' * (len(yer) + 1))})", deger)
        db.executemany("INSERT INTO olay VALUES (?, ?, ?)", [(no, *o) for o in olaylar])
        yol = db.execute("SELECT max(yol_m) FROM olcum WHERE kayit = ?", (no,)).fetchone()[0]
        if yol is None:                                      # kara kutuda yol sütunu yok: hızdan toplanır
            yol = db.execute("SELECT sum(v * min(d, 0.5)) FROM (SELECT abs(hiz_mps) v, saniye - lag(saniye) OVER (ORDER BY saniye) d FROM olcum WHERE kayit = ?)", (no,)).fetchone()[0]
        db.execute(f"INSERT INTO kayit(no, ad, tur, yol_m, {', '.join(k for k, (_, f) in OZET.items() if f)}) SELECT ?, ?, ?, ?, "
                   f"{', '.join(f for _, f in OZET.values() if f)} FROM olcum WHERE kayit = ?", (no, ad, tur, yol, no))
    db.commit()
    if not no:
        raise Olmaz("Bu dosyalarda okunabilen kayıt yok. Panelde Tanılama → Kayıtlar’dan bilgisayara aktarılan zip dosyasını ver.")
    kilitle(db)
    return db, bozuk


def kilitle(db):
    """Bundan sonra yalnız okuma: tablo değiştirme, dosya açma, eklenti yükleme yok."""
    db.execute("PRAGMA query_only = ON")

    def izin(ne, a, b, _db, _kim):
        if ne == sqlite3.SQLITE_SELECT or (ne == sqlite3.SQLITE_READ and a in ("kayit", "olcum", "olay", "")) or (ne == sqlite3.SQLITE_FUNCTION and (b or "").lower() in ISLEV):
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    db.set_authorizer(izin)


def calistir(db, sorgu):
    """Dönüş: (sütun adları, satırlar). Uzun süren sorgu kesilir."""
    son = time.monotonic() + SURE_SN
    db.set_progress_handler(lambda: time.monotonic() > son, 10000)
    try:
        c = db.execute(sorgu)
        if c.description is None:
            raise Olmaz("Sorgu bir sonuç istemiyor. SELECT ile başlamalı.")
        return [d[0] for d in c.description], c.fetchmany(EN_COK_SATIR)
    except (sqlite3.Error, sqlite3.Warning) as exc:
        raise Olmaz("Sorgu çok uzun sürdü, kesildi." if "interrupt" in str(exc) else f"Sorgu çalışmadı: {exc}") from None
    finally:
        db.set_progress_handler(None, 0)


# --- Hazır sorular --------------------------------------------------------------------
def sade(s):
    s = unicodedata.normalize("NFD", s.replace("I", "ı").lower().replace("ı", "i"))
    return re.sub(r"[^a-z0-9 ]", " ", "".join(c for c in s if not unicodedata.combining(c)))


# (sözcükler, kayit sütunu, olcum ifadesi, birim, ad, İngilizce adı). Sıra önemli: "pil sıcaklığı" "pil"den önce
OLCU = [
    (r"\bpil\w* .*(isin|sicak|derece)|(isin|sicak)\w* .*\bpil", "en_pil_c", "pil_c", "°C", "pil sıcaklığı", "battery temperature"),
    (r"(raspberry|\bpi\b|bilgisayar).*(isin|sicak)", "en_pi_c", "pi_c", "°C", "Raspberry Pi sıcaklığı", "Raspberry Pi temperature"),
    (r"darbe|carpma siddet", "en_darbe_g", "darbe_g", "g", "darbe", "impact"),
    (r"akim|amper", "en_akim_a", "akim_a", "A", "akım", "current"),
    (r"gerilim|voltaj|\bvolt", "en_dusuk_gerilim_v", "gerilim_v", "V", "gerilim", "voltage"),
    (r"\bhiz|surat", "en_hiz_mps", "abs(hiz_mps)", "m/sn", "hız", "speed"),
    (r"\byol\b|mesafe|metre|kilometre|\bkm\b", "yol_m", None, "m", "yol", "distance"),
    (r"uzun|kisa|sure|dakika|saat", "sure_sn", None, "sn", "süre", "duration"),
]


def hazir_sorgu(soru):
    """Bilinen kalıp: (sorgu, cümle kalıbı, İngilizce cümle kalıbı) ya da None. Emin olmadığını yanıtlamaz: yanlış soruya doğru sayı vermekten iyidir."""
    q = " ".join(sade(soru).split())
    if re.search(r"\d|\b(once|sonra|haric|olmayan|iken|dun|bugun|hafta|ay\b|fark|arasi|ustunde|altinda|gectigi|basina)", q):
        return None                                          # koşullu soru: kalıp koşulu görmezden gelirdi
    if re.search(r"en (hizli|iyi) tur", q):
        return ("SELECT k.ad, round(t.sure, 2) FROM (SELECT kayit, tur, max(saniye) - min(saniye) sure, max(tur) OVER (PARTITION BY kayit) son FROM olcum WHERE tur IS NOT NULL GROUP BY kayit, tur) t "
                "JOIN kayit k ON k.no = t.kayit WHERE t.tur < t.son ORDER BY t.sure LIMIT 1", "En hızlı tur {1} sn, kayıt {0}.", "Fastest lap {1} s, recording {0}.")
    if re.search(r"carp(ma|ti)", q) and re.search(r"hangi|kac", q) and "siddet" not in q:
        return ("SELECT k.ad, count(*) FROM olay o JOIN kayit k ON k.no = o.kayit WHERE o.ad LIKE '%arpma%' GROUP BY k.no ORDER BY k.no", "{0}: {1} çarpma.", "{0}: collisions {1}.")
    if re.search(r"gor(du|un|ul|mus)", q) and (g := next((x for x in GORULEN if re.search(x[2], q)), None)):
        return (f"SELECT k.ad, round(min(o.saniye), 1) FROM olcum o JOIN kayit k ON k.no = o.kayit WHERE o.gorulen LIKE '%{g[0]}:%' GROUP BY k.no ORDER BY k.no", "{0}: ilk kez {1}. saniyede " + g[1] + " görüldü.",
                "{0}: " + g[3] + " first seen at {1} s.")
    if re.search(r"kac (kayit|surus)", q) and len(q.split()) <= 4:
        return "SELECT count(*) FROM kayit", "{0} kayıt var.", "Recordings: {0}."
    m = next((x for x in OLCU if re.search(x[0], q)), None)
    if m is None:
        return None
    _, ozet, ham, birim, ad, ing = m
    unit = birim.replace("sn", "s")
    az = bool(re.search(r"en (az|dusuk|kisa|yavas|soguk)", q))
    if re.search(r"toplam", q) and ozet in ("yol_m", "sure_sn"):      # aynı sürüş iki türde de bulunabilir: tek tür toplanır
        return (f"SELECT round(sum({ozet}), 1) FROM kayit WHERE tur = (SELECT CASE WHEN count(*) > 0 THEN 'olcum' ELSE 'kara_kutu' END FROM kayit WHERE tur = 'olcum')", f"Toplam {ad} {{0}} {birim}.", f"Total {ing} {{0}} {unit}.")
    if re.search(r"ortalama", q) and ham:
        if "hangi" in q:
            return None
        return f"SELECT round(avg({ham}), 2) FROM olcum WHERE {ham} IS NOT NULL", f"Ortalama {ad} {{0}} {birim}.", f"Average {ing} {{0}} {unit}."
    if not re.search(r"\ben\b|hangi|maksimum|minimum", q):
        return None
    if ozet == "en_dusuk_gerilim_v" and not az:
        return ("SELECT k.ad, round(max(o.gerilim_v), 2) FROM olcum o JOIN kayit k ON k.no = o.kayit GROUP BY k.no HAVING max(o.gerilim_v) IS NOT NULL ORDER BY 2 DESC LIMIT 1", "En yüksek gerilim {1} V, kayıt {0}.",
                "Highest voltage {1} V, recording {0}.")
    if az and ham and ozet not in ("en_dusuk_gerilim_v",) and "hangi" not in q:
        return None                                          # "en düşük hız" çoğu zaman 0'dır; ne sorulduğu belli değil
    return (f"SELECT ad, round({ozet}, 2) FROM kayit WHERE {ozet} IS NOT NULL ORDER BY {ozet} {'ASC' if az else 'DESC'} LIMIT 1",
            f"{'En düşük' if az else 'En yüksek'} {ad} {{1}} {birim}, kayıt {{0}}.", f"{'Lowest' if az else 'Highest'} {ing} {{1}} {unit}, recording {{0}}.")


# İngilizce soru aynı kalıpların Türkçe adıyla sorulmuş gibi işlenir: (İngilizce, Türkçe karşılığı). Sıra önemli, ilk uyan alınır
EN_KOSUL = r"\d|\b(before|after|without|except|yesterday|today|week\w*|month\w*|difference|between|above|below|over|under|per|while|when|during|not|no|than|if|last|first)\b"
EN_OLCU = [
    (r"\bbatter\w*.*(hot|warm|heat|temperature|cold|cool)|(hot|warm|heat|cold|cool)\w*.*\bbatter|temperature.*\bbatter", "pil sıcaklığı"),
    (r"(raspberry|\bpi\b|computer).*(hot|warm|heat|temperature)|(hot|warm|heat|temperature)\w*.*(raspberry|\bpi\b|computer)", "pi sıcaklığı"),
    (r"\b(impact|shock|bump)", "darbe"), (r"\b(current|amps?|amperage)\b", "akım"), (r"\bvolt", "gerilim"), (r"\b(speed|fast|velocity)", "hız"),
    (r"\b(distance|far|metres?|meters?|kilomet\w+|km)", "yol"), (r"\b(long|short|duration|time|minutes?|hours?)", "süre"),
]
EN_GORULEN = (("kişi", r"\b(person|people|human|man|woman|child|kid)"), ("hayvan", r"\b(animal|cat|dog)s?\b"), ("araç", r"\b(car|vehicle)s?\b"), ("bisiklet", r"\b(bicycle|bike)s?\b"), ("top", r"\bballs?\b"))


def ingilizceden(soru):
    """Bilinen İngilizce soru → aynı anlama gelen Türkçe hazır soru ya da None."""
    q = " ".join(sade(soru).split())
    if re.search(EN_KOSUL, q):
        return None
    if re.search(r"\b(fastest|best|quickest) lap", q):
        return "en hızlı tur"
    if re.search(r"\b(which|how many)\b", q) and re.search(r"\b(collision|crash|collided)", q):
        return "hangi kayıtta çarpma var"
    if re.search(r"\b(see|seen|saw|spotted)\b", q):
        return next((f"{ad} görüldü" for ad, k in EN_GORULEN if re.search(k, q)), None)
    if re.search(r"^how many (recordings?|drives?|runs?)( (are there|do i have))?$", q):
        return "kaç kayıt var"
    if re.search(r"\blap", q):
        return None
    ad = next((ad for k, ad in EN_OLCU if re.search(k, q)), None)
    if ad is None:
        return None
    if re.search(r"\btotal\b", q):
        return f"toplam {ad}"
    if re.search(r"\b(average|mean)\b", q):
        return f"ortalama {ad}" + (" hangi" if re.search(r"\bwhich\b", q) else "")
    hangi = "hangi " if re.search(r"\bwhich\b", q) else ""
    if re.search(r"\b(lowest|minimum|min|least|shortest|slowest|coldest|coolest)\b", q):
        return f"{hangi}en düşük {ad}"
    if re.search(r"\b(highest|maximum|max|most|top|fastest|longest|furthest|farthest|hottest|warmest|hardest|biggest|strongest|peak)\b", q):
        return f"{hangi}en yüksek {ad}"
    return None


# --- Yerel model -------------------------------------------------------------------------
class _Yonlenme(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None                                          # yerel sunucu başka yere yollayamaz


def yerel_adres(adres):
    """Yalnız bu bilgisayar: döngü adresi, düz http, yol ve kullanıcı adı yok."""
    u = urllib.parse.urlsplit(adres)
    if u.scheme != "http" or u.hostname not in ("127.0.0.1", "localhost", "::1") or u.username or u.path not in ("", "/") or u.query:
        raise Olmaz("Model yalnız bu bilgisayarda çalışabilir. Adres http://127.0.0.1:… olmalı.")
    return f"http://{'[::1]' if u.hostname == '::1' else '127.0.0.1'}:{u.port or 11434}"


def _istek(adres, yol, govde=None):
    ac = urllib.request.build_opener(urllib.request.ProxyHandler({}), _Yonlenme)       # vekil sunucu ayarı kullanılmaz
    r = urllib.request.Request(adres + yol, None if govde is None else json.dumps(govde).encode(), {"Content-Type": "application/json"})
    try:
        with ac.open(r, timeout=MODEL_SN) as y:
            return json.loads(y.read(1 << 20))
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise Olmaz(f"Bu bilgisayardaki modele ulaşılamadı ({getattr(exc, 'reason', exc)}). Ollama açık mı?") from None


def model_bul(adres, ad):
    """Model bu bilgisayarda yüklü mü? Yoksa indirilmez. Ollama'nın buluta yollayan modelleri kabul edilmez."""
    l = _istek(adres, "/api/tags").get("models") or []
    m = next((x for x in l if x.get("name") in (ad, ad + ":latest")), None)
    if m is None:
        raise Olmaz(f"“{ad}” bu bilgisayarda yüklü değil. Yüklü olanlar: {', '.join(x.get('name', '?') for x in l) or 'yok'}. Bu araç model indirmez.")
    if "cloud" in m["name"].lower() or m.get("remote_host") or m.get("remote_model"):
        raise Olmaz(f"“{ad}” bulutta çalışır, soruyu dışarı yollar. Bu bilgisayarda çalışan bir model seç.")
    return m["name"]


def sema():
    b = lambda d: ", ".join(f"{k} ({v})" if v else k for k, v in d.items())      # noqa: E731
    return (f"kayit(no, ad, tur, {b({k: v[0] for k, v in OZET.items()})}): kayıt başına bir satır; tur 'kara_kutu' ya da 'olcum'\n"
            f"olcum(kayit → kayit.no, {b(SUTUN)}, {b(METIN)}): zaman sırasıyla ölçümler; ölçülmeyen değer NULL, geri gidişte hiz_mps eksi\nolay(kayit → kayit.no, saniye, ad): ad örneği 'Çarpma', 'Acil durdurma'")


def model_sorgu(adres, model, soru, hata=None):
    istem = (f"SQLite tabloları:\n{sema()}\n\nSoru: {soru}\n\nBu soruyu yanıtlayan tek bir SELECT sorgusu yaz. Açıklama yazma, sayı uydurma. "
             "Bir kayıt soruluyorsa kayit.ad sütununu da seç.")
    if hata:
        istem += f"\n\nÖnceki sorgun çalışmadı:\n{hata[0]}\n{hata[1]}\nDüzelt."
    y = str(_istek(adres, "/api/generate", {"model": model, "prompt": istem, "stream": False, "options": {"temperature": 0}}).get("response") or "")
    m = re.search(r"```(?:sql|sqlite)?\s*(.+?)```", y, re.S | re.I)
    m = re.search(r"\b(?:SELECT|WITH)\b.+", re.sub(r"<think>.*?</think>", "", y, flags=re.S) if m is None else m[1], re.S | re.I)
    if m is None:
        raise Olmaz("Model bir sorgu yazmadı. Soruyu başka sözle sor ya da --sorgu kullan.")
    return m[0].split(";")[0].strip()


# --- Yanıt -----------------------------------------------------------------------------------
def yaz_deger(x):
    return "yok" if x is None else f"{x:.2f}".rstrip("0").rstrip(".").replace(".", ",") if isinstance(x, float) else str(x)


def sor(db, soru, model=None, adres=ADRES):
    """Dönüş: {"cevap": [satır], "sorgu", "yazan": hazir|model, "dil": en (yalnız İngilizce hazır soruda)}."""
    h, en = hazir_sorgu(soru), False
    if h is None and (tr := ingilizceden(soru)):
        h, en = hazir_sorgu(tr), True
    if h:
        _, s = calistir(db, h[0])
        s = [x for x in s if x[-1] is not None]
        if en:
            return {"cevap": [h[2].format(*(yaz_deger(v).replace(",", ".") if isinstance(v, float) else v for v in x)) for x in s] or ["These recordings have no measurement of that."],
                    "sorgu": h[0], "yazan": "hazir", "dil": "en"}
        return {"cevap": [h[1].format(*map(yaz_deger, x)) for x in s] or ["Bu kayıtlarda bunun ölçümü yok."], "sorgu": h[0], "yazan": "hazir"}
    if not model:
        raise Olmaz("Bu sorunun hazır sorgusu yok. Bu bilgisayarda yüklü bir model varsa --model ile adını ver ya da sorguyu --sorgu ile kendin yaz.\n"
                    "Hazır sorular: hangi sürüşte pil en çok ısındı, en yüksek hız kaç, toplam yol ne kadar, ortalama akım kaç, en hızlı tur, hangi kayıtta çarpma var.\n"
                    "Ready questions in English: which drive had the hottest battery, what was the top speed, total distance, average current, fastest lap, which recordings have a collision.")
    adres = yerel_adres(adres)
    ad = model_bul(adres, model)
    sorgu = model_sorgu(adres, ad, soru)
    try:
        sutun, s = calistir(db, sorgu)
    except Olmaz as exc:
        sorgu = model_sorgu(adres, ad, soru, (sorgu, str(exc)))
        sutun, s = calistir(db, sorgu)
    return {"cevap": tablo(sutun, s), "sorgu": sorgu, "yazan": "model"}


def tablo(sutun, satir):
    if not satir or all(x is None for s in satir for x in s):
        return ["Sorgu bir şey bulmadı."]
    h = [sutun, *([yaz_deger(x) for x in s] for s in satir)]
    en = [max(len(s[i]) for s in h) for i in range(len(sutun))]
    return ["  ".join(x.ljust(n) for x, n in zip(s, en)).rstrip() for s in h] + ([f"Yalnız ilk {EN_COK_SATIR} satır."] if len(satir) == EN_COK_SATIR else [])


def main(argv=None):
    a = argparse.ArgumentParser(description="Araçtan aktarılan kayıtlara soru sorar. Her şey bu bilgisayarda kalır.")
    a.add_argument("yol", nargs="+", help="zip, klasör, .csv ya da .jsonl.gz; en sonda soru")
    a.add_argument("--model", help="bu bilgisayarda yüklü Ollama modelinin adı; yalnız hazır sorgusu olmayan soruda kullanılır")
    a.add_argument("--adres", default=ADRES, help="yerel modelin adresi (yalnız bu bilgisayar)")
    a.add_argument("--sorgu", help="soru yerine kendi SELECT sorgun")
    a = a.parse_args(argv)
    try:
        if not a.sorgu and len(a.yol) < 2:
            raise Olmaz("Önce kayıtların yolunu, sonra tırnak içinde soruyu yaz.")
        yollar, soru = (a.yol, None) if a.sorgu else (a.yol[:-1], a.yol[-1])
        db, bozuk = yukle(yollar)
        if bozuk:
            print(f"Okunamayan {len(bozuk)} dosya atlandı: {', '.join(bozuk[:5])}", file=sys.stderr)
        r = {"cevap": tablo(*calistir(db, a.sorgu)), "sorgu": a.sorgu, "yazan": "sen"} if a.sorgu else sor(db, soru, a.model, a.adres)
    except Olmaz as exc:
        print(exc, file=sys.stderr)
        return 1
    print("\n".join(r["cevap"]))
    print(f"\n{'Query' if r.get('dil') == 'en' else 'Sorgu'}{' (modelin yazdığı, soruyla uyuştuğuna bak)' if r['yazan'] == 'model' else ''}: {r['sorgu']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
