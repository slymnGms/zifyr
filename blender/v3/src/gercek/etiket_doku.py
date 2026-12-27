#!/usr/bin/env python3
"""etiket_doku.py - basilacak etiket sayfalarini (zifyr/etiket/etiketler.pdf) 600 dpi doku yapar ve her etiketin sayfadaki kesim dikdortgenini yazar.
    python3 -B src/gercek/etiket_doku.py       (macOS; PDF CoreGraphics ile cizilir)
Etiket yeniden cizilmez: doku baski sayfasinin kendisidir. etiket/ klasorune yazmaz.
-> doku/etiket/sayfa-N.png, doku/etiket/etiketler.json
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image

V3 = Path(__file__).resolve().parents[2]
ETIKET = V3.parents[1] / 'etiket'
YER = V3 / 'doku' / 'etiket'
DPI = 600
SWIFT = '''import CoreGraphics
import Foundation
import ImageIO
let a = CommandLine.arguments, pdf = CGPDFDocument(URL(fileURLWithPath: a[1]) as CFURL)!, o = Double(a[3])! / 72
for n in 1...pdf.numberOfPages {
  let s = pdf.page(at: n)!, k = s.getBoxRect(.mediaBox), w = Int((k.width * o).rounded()), h = Int((k.height * o).rounded())
  let c = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue)!
  c.setFillColor(gray: 1, alpha: 1); c.fill(CGRect(x: 0, y: 0, width: w, height: h)); c.scaleBy(x: o, y: o); c.drawPDFPage(s)
  let d = CGImageDestinationCreateWithURL(URL(fileURLWithPath: "\\(a[2])/sayfa-\\(n).png") as CFURL, "public.png" as CFString, 1, nil)!
  CGImageDestinationAddImage(d, c.makeImage()!, nil); CGImageDestinationFinalize(d)
}
'''


def main():
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ETIKET))
    import uret
    YER.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as g:
        f = Path(g) / 'ciz.swift'
        f.write_text(SWIFT)
        subprocess.run(['swift', str(f), str(ETIKET / 'etiketler.pdf'), str(YER), str(DPI)], check=True)
    for p in YER.glob('sayfa-*.png'):
        Image.open(p).convert('L').save(p, optimize=True)
    par, _b = uret.parcalar()
    kod = json.loads((ETIKET / 'kodlar.json').read_text(encoding='utf-8'))
    hep = [k for k in uret.hazirla(kod, par) if k['basilir']]
    ks = [k for k in hep if k['bas']]
    kab = [k for k in ks if k['tur'] == 'kablo']
    # uret.dosyalar ile ayni dizilis: kablo a, kablo b, kart, modul, yalniz kare kod; kesim cizgileri sayfada ayni sirada
    sira = [(k, 'a') for k in kab] + [(k, 'b') for k in kab] + [(k, '') for t in ('kart', 'modul') for k in ks if k['tur'] == t and k['boy'] == 'tam'] + [(k, '') for k in ks if k['boy'] == 'kucuk']
    kes = []
    for n in range(1, 1 + len(list(ETIKET.glob('etiketler-*.svg')))):
        s = (ETIKET / f'etiketler-{n}.svg').read_text(encoding='utf-8')
        kes += [(n, *map(float, m)) for m in re.findall(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)" fill="none"', s)]
    assert len(kes) == len(sira), (len(kes), len(sira))
    dugum = lambda k: uret.DUGUM.get(k['ad']) if k['tur'] == 'kart' else None      # noqa: E731
    # etiketi basilmayan parcalar: yerlestirici her kosuda yeniden bakar, yer acildiysa soyler
    yersiz = [{'kod': k['kod'], 'tur': k['tur'], 'ad': k['ad'], 'uc': '', 'boy': 'yok', 'dugum': dugum(k), 'w': uret.QR_MM + 25, 'h': uret.YUK} for k in hep if not k['bas']]
    out = []
    for (k, uc), (n, x, y, w, h) in zip(sira, kes):
        assert abs(w - (k['w2'] if uc == 'b' else k['w'])) < .02, k['kod']
        out.append({'kod': k['kod'], 'tur': k['tur'], 'ad': k['ad'], 'uc': uc, 'boy': k['boy'], 'dugum': dugum(k), 'url': k['url'] if uc != 'b' else None,
                    'sarma': round(uret.sarma(k), 2) if uc else None, 'sayfa': n, 'x': x, 'y': y, 'w': w, 'h': h})
    # web icin tek kucuk doku: 6 piksel/mm (kare kodun bir karesi 2,4 piksel), 4 gri ton
    pk, en, x, y, yuk, yerler = 6, 2048, 0, 0, 0, []
    for e in sorted(out, key=lambda e: -e['h']):
        w, h = round(e['w'] * pk) + 2, round(e['h'] * pk) + 2
        if x + w > en:
            x, y, yuk = 0, y + yuk, 0
        yerler.append((e, x, y, w - 2, h - 2))
        x, yuk = x + w, max(yuk, h)
    boy, sayfa, at = y + yuk, {}, None
    at = Image.new('L', (en, boy), 255)
    for e, x, y, w, h in yerler:
        im = sayfa.setdefault(e['sayfa'], Image.open(YER / f"sayfa-{e['sayfa']}.png"))
        k = DPI / 25.4
        at.paste(im.crop(tuple(round(q * k) for q in (e['x'], e['y'], e['x'] + e['w'], e['y'] + e['h']))).resize((w, h), Image.LANCZOS), (x, y))
        e['web'] = [round(x / en, 5), round(1 - (y + h) / boy, 5), round(w / en, 5), round(h / boy, 5)]
    (V3 / 'doku' / 'hafif').mkdir(exist_ok=True)
    at.quantize(4).save(V3 / 'doku' / 'hafif' / 'etiketler.png', optimize=True)
    (YER / 'etiketler.json').write_text(json.dumps({'sayfa_mm': [210, 297], 'dpi': DPI, 'kare_mm': uret.QR_MM, 'kucuk_mm': uret.KUCUK_MM, 'etiket': out, 'yersiz': yersiz}, ensure_ascii=False, indent=0) + '\n', encoding='utf-8')
    print(len(out), 'etiket', {t: sum(e['tur'] == t for e in out) for t in ('kablo', 'kart', 'modul')}, [(p.name, p.stat().st_size // 1024) for p in sorted(YER.glob('*'))])
    print([e['ad'] for e in out if e['tur'] == 'kart'])


main()
