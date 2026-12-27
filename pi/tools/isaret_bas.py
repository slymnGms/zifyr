#!/usr/bin/env python3
"""Basılabilir işaret sayfaları: isaretler/*.svg ve *.pdf (A4, vektör, gerçek ölçü).

    python3 pi/tools/isaret_bas.py

Ölçü milimetredir: siyah karenin kenarı 160 mm (No 2'de 100, bahçe levhalarında 80 mm). Yazdırırken "Gerçek boyut / %100" seç, "Sayfaya sığdır"ı kapat; sonra
sayfadaki 100 mm çizgisini cetvelle ölç. Desen OpenCV'den okunur, elle çizilmez."""
import sys
import zlib
from pathlib import Path

PI = Path(__file__).resolve().parents[1]
CIKTI = PI.parent / "isaretler"
sys.path.insert(0, str(PI))
A4 = (210.0, 297.0)
KENAR = 160.0
PARK, PARK_KENAR = 2, 100.0                                  # sayfanın altı yere değer, işaretin ortası yerden tam 100 mm: kamera ayarı buna dayanır
# (no, dosya adı, başlık, açıklama satırları, ok)
SAYFALAR = [
    (1, "takip-1", "Beni takip et · No 1", ["Sırtı araca dönük kişinin arkasına as. Ortası yerden 30–35 cm.",
                                            "Sert kartona yapıştır; kırışırsa okunmaz. Mat kâğıda bas."], False),
    (2, "park-2", "Park · No 2", ["Duvara ya da dik bir kartona yapıştır, sayfanın alt kenarı yere değsin.",
                                  "Araç bu sayfanın tam karşısında durur. Kamera ayarı da bu sayfayla yapılır."], False),
    (10, "baslangic-10", "Başlangıç, ön yüz · No 10", ["Pistin kenarına dik koy. Bu yüz, doğru yönden gelen araca baksın.",
                                                    "Arkasına No 11’i yapıştır. Çizgi, levhanın durduğu yerdir."], False),
    (11, "baslangic-ters-11", "Başlangıç, arka yüz · No 11", ["No 10’un arkasına yapıştır.",
                                                             "Ters yönden gelen araç bu yüzü görür, tur sayılmaz."], False),
    (12, "zemin-12", "Başlangıç, yer · No 12", ["Yere yapıştır, ok doğru sürüş yönünü göstersin.",
                                             "Yalnız yavaş sürüşte okunur. Hızlı turda No 10’u kullan."], True),
    *((13 + i, f"bolum-{13 + i}", f"Bölüm {i + 1} · No {13 + i}", ["Pistin kenarına dik koy, yüzü gelen araca baksın.",
                                                                  "Bölüm levhaları sürüş sırasıyla 13, 14, 15 … gider."], False) for i in range(5)),
    *((21 + i, f"av-{i + 1}", f"İşaret avı {i + 1} · No {21 + i}", [f"Ekranda “{i + 1}” diye geçer. Yüzü açıkta kalsın, ortası yerden 10–35 cm.",
                                                                   "Aracın 1,5 metreye kadar yaklaşabileceği bir yere koy."], False) for i in range(10)),
    *((31 + i, f"bahce-{31 + i}", f"Bahçe {i + 1} · No {31 + i}", ["Saksının ya da sıranın önüne, yüzü yola dönük dik koy.",
                                                                  "Yağmurda ıslanmasın: mat şeffaf kılıf kullan, parlak olmasın."], False) for i in range(12)),
    *((no, f"guc-{no}", f"{ad} · No {no}", ["Yarış pistinin kenarına dik koy, yüzü gelen araca baksın. Ortası yerden 10–35 cm.", ne], False) for no, ad, ne in (
        (43, "Yavaşlat", "Gören araç Yavaşlat gücünü alır: önündeki aracı kısa süre yavaşlatır."), (44, "İtki", "Gören araç İtki gücünü alır: kendi yarış payını kısa süre açar."),
        (45, "Kalkan", "Gören araç Kalkan alır: bir sonraki gücü durdurur."), (46, "Tuzak", "Gören araç Tuzak alır: arkasına bırakır, üstünden geçen yavaşlar."),
        (47, "Dalga", "Gören araç Dalga alır: birinciyi kısa süre yavaşlatır."), (48, "Sürpriz 1", "Gören araç beş güçten birini alır."), (49, "Sürpriz 2", "Gören araç beş güçten birini alır."))),
    *((no, f"levha-{no}", f"{ad} · No {no}", ["Pistin kenarına dik koy, yüzü gelen araca baksın. Ortası yerden 10–35 cm.", ne], False) for no, ad, ne in (
        (50, "Dur", "Araç, levhanın durduğu çizgiden önce durur."), (51, "Yavaş, 3 km/sa", "Levhadan sonra hız 3 km/sa’i geçmez."),
        (52, "Orta, 6 km/sa", "Levhadan sonra hız 6 km/sa’i geçmez."), (53, "Sınır bitti", "Levhayla gelen hız sınırı burada kalkar."))),
    (80, "pit-80", "Pit çizgisi · No 80", ["Pit çizgisine dik koy, yüzü gelen araca baksın. Ortası yerden 10–35 cm.", "Araç yalnız “Pite gir” denmişse burada durur."], False),
    *((81 + i, f"kapi-{i + 1}-{81 + i}", f"Kapı {i + 1} · No {81 + i}", ["Kapının sağ direği budur. Yüzü gelen araca baksın, ortası yerden 10–35 cm.",
                                                                       "Kapı levhanın solunda 1,2 metre açıktır."], False) for i in range(4)),
    *((60 + i, f"oda-{i + 1}", f"Oda {i + 1} · No {60 + i}", ["Duvara, ortası yerden 10–35 cm olacak yüksekliğe dümdüz yapıştır.",
                                                            "Odayı öğrettikten sonra yerini değiştirme. Değişirse odayı yeniden öğret."], False) for i in range(12)),
    *((no, f"kart-{no}", f"{ad} · No {no}", ["Komut kartı: yolun kenarına dik koy, yüzü gelen araca baksın. Yere yatırma.", ne], False) for no, ad, ne in (
        (90, "Sağa dön", "Araç kartın yanına gelince sağa döner."), (91, "Sola dön", "Araç kartın yanına gelince sola döner."),
        (92, "3 saniye bekle", "Araç durur, üç saniye sonra devam eder."), (93, "Işığı yak", "Araç ön ışıklarını yakar."), (94, "Işığı söndür", "Kartla yanan ışık söner."),
        (95, "Yavaş git", "Araç bundan sonra yavaş gider."), (96, "Orta hızda git", "Araç bundan sonra biraz daha hızlı gider."), (97, "Bitir", "Araç durur, program biter."))),
]
KUCUK = {PARK: PARK_KENAR, **{31 + i: 80.0 for i in range(12)}}      # kenarı 160 mm olmayanlar


def desen(no):
    """İşaretin 8 × 8 birimi (True: siyah), en dış halka siyah."""
    import cv2
    ar = cv2.aruco
    s = ar.getPredefinedDictionary(ar.DICT_APRILTAG_36h11)
    g = (getattr(ar, "generateImageMarker", None) or ar.drawMarker)(s, no, 80)
    return [[bool(g[r * 10 + 5, c * 10 + 5] < 128) for c in range(8)] for r in range(8)]


def cizim(no, baslik, satirlar, ok):
    """Sayfadaki şekiller: ("d", x, y, en, boy) dolu dikdörtgen, ("c", noktalar) dolu çokgen, ("y", x, y, mm, metin). Birim mm, y aşağı."""
    park = no == PARK
    kenar = KUCUK.get(no, KENAR)
    b, x0, y0 = kenar / 8, (A4[0] - kenar) / 2, A4[1] - 100.0 - kenar / 2 if park else 45.0
    s = []
    D = desen(no)
    # Yan yana ve alt alta siyahlar tek dikdörtgen: iki yönde de çizilir ki aralarında ince beyaz çizgi kalmasın
    for i, dizi in [(r, D[r]) for r in range(8)] + [(8 + c, [D[r][c] for r in range(8)]) for c in range(8)]:
        c = 0
        while c < 8:
            n = c
            while n < 8 and dizi[n]:
                n += 1
            if n > c:
                s.append(("d", x0 + c * b, y0 + i * b, (n - c) * b, b) if i < 8 else ("d", x0 + (i - 8) * b, y0 + c * b, b, (n - c) * b))
            c = n + 1
    if ok:
        m = A4[0] / 2
        s.append(("c", [(m, 8), (m + 9, 20), (m + 3, 20), (m + 3, 24), (m - 3, 24), (m - 3, 20), (m - 9, 20)]))
    alt = 20.0 if park else y0 + kenar + b                   # beyaz kenar (1 birim) burada biter; park sayfasında yazı üsttedir
    x0 = (A4[0] - KENAR) / 2
    s.append(("y", x0, alt + 11, 7.0, baslik))
    for i, t in enumerate(satirlar):
        s.append(("y", x0, alt + 20 + i * 6.5, 4.2, t))
    y = alt + 46
    s += [("d", x0, y, 100, 0.4), ("d", x0, y - 2, 0.4, 4.4), ("d", x0 + 99.6, y - 2, 0.4, 4.4)]
    s.append(("y", x0 + 104, y + 1.6, 4.2, "Bu çizgi 100 mm olmalı"))
    return s


def svg(s, baslik):
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" lang="tr" width="210mm" height="297mm" viewBox="0 0 210 297"><title>{baslik}</title><rect width="210" height="297" fill="#fff"/>',
         '<g fill="#000" shape-rendering="crispEdges">']
    for q in s:
        if q[0] == "d":
            o.append(f'<rect x="{q[1]:g}" y="{q[2]:g}" width="{q[3]:g}" height="{q[4]:g}"/>')
        elif q[0] == "c":
            o.append('<polygon points="' + " ".join(f"{x:g},{y:g}" for x, y in q[1]) + '"/>')
        else:
            o.append(f'<text x="{q[1]:g}" y="{q[2]:g}" font-family="Helvetica, Arial, sans-serif" font-size="{q[3]:g}">{q[4]}</text>')
    return "\n".join(o + ["</g></svg>\n"])


TURKCE = {"ğ": ("gbreve", 1), "Ğ": ("Gbreve", 2), "ı": ("dotlessi", 3), "İ": ("Idotaccent", 4), "ş": ("scedilla", 5), "Ş": ("Scedilla", 6)}


def pdf(s, baslik):
    k, o = 72 / 25.4, ["0 g"]
    Y = lambda y: (A4[1] - y) * k                            # noqa: E731
    for q in s:
        if q[0] == "d":
            o.append(f"{q[1]*k:.4f} {Y(q[2]+q[4]):.4f} {q[3]*k:.4f} {q[4]*k:.4f} re f")
        elif q[0] == "c":
            o.append(" ".join(f"{x*k:.4f} {Y(y):.4f} {'m' if i == 0 else 'l'}" for i, (x, y) in enumerate(q[1])) + " h f")
        else:
            m = b"".join(bytes([TURKCE[c][1]]) if c in TURKCE else c.encode("cp1252") for c in q[4])
            o.append(f"BT /F1 {q[3]*k:.3f} Tf {q[1]*k:.4f} {Y(q[2]):.4f} Td <{m.hex()}> Tj ET")
    ic = zlib.compress("\n".join(o).encode())
    fark = " ".join(f"/{ad}" for ad, _ in TURKCE.values())
    nesne = [b"<< /Type /Catalog /Pages 2 0 R /ViewerPreferences << /PrintScaling /None >> /Lang (tr) >>",      # yazıcı penceresi %100 önersin
             b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
             f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {A4[0]*k:.4f} {A4[1]*k:.4f}] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>".encode(),
             b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(ic) + ic + b"\nendstream",
             f"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding << /Type /Encoding /BaseEncoding /WinAnsiEncoding /Differences [1 {fark}] >> >>".encode(),
             b"<< /Title <" + ("\ufeff" + baslik).encode("utf-16-be").hex().encode() + b"> >>"]
    cik, yer = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n", []
    for i, n in enumerate(nesne, 1):
        yer.append(len(cik))
        cik += b"%d 0 obj\n" % i + n + b"\nendobj\n"
    x = len(cik)
    cik += b"xref\n0 %d\n0000000000 65535 f \n" % (len(nesne) + 1) + b"".join(b"%010d 00000 n \n" % y for y in yer)
    return cik + b"trailer << /Size %d /Root 1 0 R /Info 6 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(nesne) + 1, x)


if __name__ == "__main__":
    CIKTI.mkdir(exist_ok=True)
    for no, ad, baslik, satirlar, ok in SAYFALAR:
        s = cizim(no, baslik, satirlar, ok)
        (CIKTI / f"{ad}.svg").write_text(svg(s, baslik), encoding="utf-8")
        (CIKTI / f"{ad}.pdf").write_bytes(pdf(s, baslik))
        print(CIKTI / ad)
