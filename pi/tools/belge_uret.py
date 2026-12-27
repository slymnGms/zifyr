# -*- coding: utf-8 -*-
"""Aracın belgelerini başlık başlık böler, arama sayfasının okuduğu dosyayı yazar: ../*.md + ../elektrik/*.md → static/belge.json
Belge değişince:  python3 -B tools/belge_uret.py
Güncelleme paketi .md taşımaz (guncelleme.py → kod_mu), bu yüzden metin static/ içinde araca gider. Metin değiştirilmez; yalnız resim ve bağlantı adresi atılır."""
import json
import re
from pathlib import Path

PI = Path(__file__).resolve().parent.parent
KOK = PI.parent
# Kullanım sorusuna yanıt vermeyenler: fiyat ve sipariş, günlük notlar, seçilmemiş ya da eski düzenler (yanlış yol gösterir), çeviri kuralları, henüz yapılmamış iş
DISI = {"alisveris-listesi", "fiyatlar", "sabah-notu-2026-12-22", "ingilizce", "mimari-tur3", "kablo-demeti", "kablo-ikinci-bakis", "beyin", "kapaklar", "README"}
UYARI = ("ilk-acilis.md", "Güvenlik")                        # güç ve pil sorularında en üstte aynen gösterilir


def sade(m):
    m = re.sub(r"<!--.*?-->", "", m, flags=re.S)
    m = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", m)
    return re.sub(r"\[([^\]]+)\]\([^)\s]+\)", r"\1", m)


def duz(m):
    return re.sub(r"[*`]", "", sade(m)).strip()


def bol(metin):
    """[(düzey, başlık, metin)]; kod bloğundaki # başlık sayılmaz. İlk parça belgenin girişidir."""
    out, kod = [], False
    for s in metin.splitlines():
        if s.startswith("```"):
            kod = not kod
        b = None if kod else re.match(r"(#{1,6})\s+(.*)", s)
        if b:
            out.append([len(b[1]), duz(b[2]), []])
        elif out:
            out[-1][2].append(s)
    return [(d, b, sade("\n".join(s)).strip()) for d, b, s in out]


def uret(kok=KOK):
    belge, bolum, uyari = [], [], None
    for y in sorted([*kok.glob("*.md"), *(kok / "elektrik").glob("*.md")]):
        if y.stem in DISI:
            continue
        p = bol(y.read_text(encoding="utf-8"))
        if not p:
            continue
        ad = str(y.relative_to(kok))
        for d, b, m in p:
            if (ad, b) == UYARI:
                uyari = len(bolum)
            bolum.append([len(belge), d, b, m])
        belge.append([ad, p[0][1]])
    return {"belge": belge, "bolum": bolum, "uyari": uyari}


if __name__ == "__main__":
    d = uret()
    h = PI / "static/belge.json"
    h.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{h.relative_to(KOK)}: {len(d['belge'])} belge, {len(d['bolum'])} bölüm, {h.stat().st_size // 1024} KB")
