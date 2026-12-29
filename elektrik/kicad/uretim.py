#!/usr/bin/env python3
"""guc.kicad_pcb → uretim/: gerber, delik, malzeme listesi, dizgi yerleri, üretim notu.   python3 kicad/uretim.py /yol/KiCad.app/Contents/MacOS/kicad-cli
KiCad denetiminde tek hata varsa dosya üretmez. Çıktı elle düzenlenmez, betik yeniden koşulur."""
import csv, json, math, os, shutil, subprocess, sys, tempfile, zipfile
BU = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BU)
import guc_devre as G
import yerlestir as T
from bakir import DELIK
C = os.path.join(BU, 'uretim'); KART = os.path.join(BU, 'guc.kicad_pcb')
KAT = 'F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts'
ELLE = {'W1': 'elle lehim: 12 AWG silikon tel, ≈ 60 mm', 'W2': 'W1 ile aynı tel'}
DIZILMEZ = {'R116': 'boş yer', 'C162': 'boş yer: gerekirse 10 nF, düşük gerilim kesmesini süzer', 'K1': 'ESC düğmesi rölesi: yalnız ESC kendiliğinden açılmıyorsa dizilir', 'R182': 'K1 ile birlikte'}
# değer → (üretici parça no, LCSC no, not). LCSC numaraları guc-karti-sema.md bölüm 6'dan.
PARCA = {'10m 1% 0805': ('WSLP0805R0100FEA', '', 'direksiyon şöntü; metal, 0,5 W, ± 75 ppm/°C'), 'INA226AIDGSR': ('INA226AIDGSR', 'C49851'), 'LTC2954ITS8-2': ('LTC2954ITS8-2#TRPBF', 'C580656'), 'LM74800QDRRRQ1': ('LM74800QDRRRQ1', 'C3215600'), 'LM74502DDFR': ('LM74502DDFR', 'C3236215'), 'LM62460RPHR': ('LM62460RPHR', 'C3188408'),
         'BQ294700DSGR': ('BQ294700DSGR', 'C414622'), 'TLV7042DGKR': ('TLV7042DGKR', 'C2760466'), 'TPS70933DBVR': ('TPS70933DBVR', 'C89347'), 'ADS1115IDGS': ('ADS1115IDGST', 'C468683'), 'TCA9534PWR': ('TCA9534PWR', 'C783615'),
         'CSD18510Q5B': ('CSD18510Q5B', 'C2876544'), 'DMP4015SPS-13': ('DMP4015SPS-13', 'C155290'), 'DMP4065S-7': ('DMP4065S-7', 'C182476'), 'DMG2305UX-7': ('DMG2305UX-7', 'C150470'), 'BSS138': ('BSS138', 'C52895'), 'BSS8402DW-7-F': ('BSS8402DW-7-F', ''),
         'CSS4J-4026R-L500F': ('CSS4J-4026R-L500F', 'C2076423'), '0498060.M 60 A': ('0498060.M', 'C411795', 'altına 2 × Würth 7461383 saplama preslenir; sigorta M5 somunla'), '0287020 20 A': ('0287020', '', 'yuvası 2 × Keystone 3550'), '0297005 5 A': ('0297005.WXNV', 'C151093', 'yuvası 2 × Keystone 3549 (3549-2 değil)'),
         '0451004.MRL 4 A': ('0451004.MRL', 'C27515'), '0451001.MRL 1 A': ('0451001.MRL', 'C3099'), 'XAL7070-472': ('XAL7070-472MEC', 'C3911513'), 'SMCJ16A': ('SMCJ16A-E3/57T', 'C1976569'), 'SMBJ16A': ('SMBJ16A', 'C151254'), '1812L020PR': ('1812L020PR', 'C151167'),
         'BAT54': ('BAT54-7-F', 'C106920'), 'BAS116': ('BAS116-7-F', 'C151331', 'az sızdıran silisyum; yerine Schottky konmaz'), '10u 50V': ('GRM32ER71H106KA12L', 'C77102'), '47u 16V': ('GRM32ER61C476KE15L', 'C77101'), 'BAV99': ('BAV99,215', '', 'çift silisyum anahtarlama diyodu; yerine Schottky konmaz'), 'TPS22945DCKR': ('TPS22945DCKR', ''), 'PESD5V0S2BT': ('PESD5V0S2BT,215', '', 'I2C ucu ESD koruması'), 'B140-13-F': ('B140-13-F', 'C15759'), 'PESD15VL1BA': ('PESD15VL1BA', 'C85378'), 'PESD5V0S1BA': ('PESD5V0S1BA', ''),
         '47 2W': ('RC2512FK-7W47RL', '', 'Yageo 2 W; 5 sn 2,5 × anma gerilimi (24 V) dayanır'), '470u 25V': ('PH25V470M8X11', 'C49232874', 'polimer, Ø 8 × en çok 11,5 mm; stok siparişte bakılacak'), 'AQY212S': ('AQY212S', ''), 'XT60PW-M': ('XT60PW-M', 'C98732'), 'XT60PW-F': ('XT60PW-F', 'C428722'), '15-24-7240': ('15-24-7240', 'C586540'),
         'SM08B-GHS-TB': ('SM08B-GHS-TB(LF)(SN)', ''), 'SM03B-GHS-TB': ('SM03B-GHS-TB(LF)(SN)', ''), 'SM02B-GHS-TB': ('SM02B-GHS-TB(LF)(SN)', '')}
TEK = {'delikli': {'XT60PW', 'XH-4', 'Pin1x3', 'MiniFitBMI-24', 'ATO-yatık-3550', 'MINI-yatık-3549', 'MIDI', 'D8x11.5-dik', 'TelDelik'}}


def pad_delikleri():
    """SMD pad içine düşen geçiş delikleri: dolgulu ve kapaklı istenecekler."""
    y = json.load(open(os.path.join(BU, 'yerles.json')))['yer']; D = json.load(open(os.path.join(BU, 'yollar.json')))['delik'] + [list(q) for q in DELIK]; o = {}
    for r, (x, z, a, alt) in y.items():
        for ag, px, py, w, h, dl in T.geo(r, a, alt)[1]:
            if dl or not ag: continue
            n = sum(abs(q[1] - x - px) < w / 2 + .3 and abs(q[2] - z - py) < h / 2 + .3 for q in D)
            if n and G.P[r]['kilif'] not in ('NetTie', 'TestPad'): o[r] = o.get(r, 0) + n
    return o, len(D)


def bom():
    g = {}
    for r, q in G.P.items():
        if q['kilif'] in ('NetTie', 'TestPad') or r in DIZILMEZ or r in ELLE: continue
        g.setdefault((q['deger'], q['kilif']), []).append(r)
    for (d, k), rs in sorted(g.items(), key=lambda q: q[1][0]):
        p = PARCA.get(d, ('', '', '')); yield d, k, len(rs), ' '.join(rs), p[0], p[1], 'delikli' if k in TEK['delikli'] else 'SMD', p[2] if len(p) > 2 else ''


def main(cli):
    with tempfile.TemporaryDirectory() as t:
        kos = lambda *a: subprocess.run([cli, 'pcb', *a], check=True, stdout=subprocess.DEVNULL)
        kos('drc', '--format', 'json', '--severity-all', '-o', t + '/drc.json', KART); d = json.load(open(t + '/drc.json')); hata = [v for v in d['violations'] if v['severity'] == 'error'] + d['unconnected_items']
        if hata: sys.exit('KiCad denetiminde %d hata var, dosya üretilmedi' % len(hata))
        shutil.rmtree(C, ignore_errors=True); os.makedirs(C + '/gerber')
        kos('export', 'gerbers', '--layers', KAT, '--subtract-soldermask', '-o', C + '/gerber/', KART); kos('export', 'drill', '--excellon-separate-th', '-o', C + '/gerber/', KART)
        kos('export', 'pos', '--format', 'csv', '--units', 'mm', '--side', 'both', '-o', t + '/yer.csv', KART); yer = list(csv.DictReader(open(t + '/yer.csv')))
    ad = sorted(os.listdir(C + '/gerber'))
    with zipfile.ZipFile(C + '/guc-karti-gerber.zip', 'w', zipfile.ZIP_DEFLATED) as z: [z.write(C + '/gerber/' + a, a) for a in ad]
    B = list(bom()); smd = {r for b in B if b[6] == 'SMD' for r in b[3].split()}
    with open(C + '/malzeme.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['Deger', 'Kilif', 'Adet', 'Designator', 'Uretici parca no', 'LCSC', 'Montaj', 'Not']); w.writerows(B); [w.writerow([G.P[r]['deger'], G.P[r]['kilif'], 0, r, '', '', 'DİZİLMEZ', n]) for r, n in DIZILMEZ.items()]; [w.writerow([G.P[r]['deger'], '', 1 if r == 'W1' else 0, r, '', '', 'elle', n]) for r, n in ELLE.items()]
        w.writerow(['M5 saplama', 'pres geçme', 2, 'F0', '7461383', '', 'pres', 'Würth WP-SHFU']); w.writerow(['ATO klipsi', 'delikli', 2, 'F1', '3550', '', 'delikli', 'Keystone']); w.writerow(['mini klips', 'delikli', 2, 'F3', '3549', '', 'delikli', 'Keystone'])
    n = 0
    with open(C + '/dizgi.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['Designator', 'Val', 'Package', 'Mid X', 'Mid Y', 'Rotation', 'Layer'])
        for q in yer:
            if q['Ref'] in smd: w.writerow([q['Ref'], q['Val'], q['Package'], q['PosX'], q['PosY'], q['Rot'], q['Side']]); n += 1
    assert n == len(smd), (n, len(smd))
    pd, nd = pad_delikleri()
    open(C + '/URETIM.md', 'w').write('''# GÜÇ KARTI: üretim notu

`uretim.py` yazar, elle düzenlenmez. **Sipariş izni değildir:** kalan engeller [README](../README.md)'de.

| | |
|---|---|
| Ölçü | 60 × 99 mm, 1,6 mm, 4 kat |
| Bakır | **dört katın hepsi 2 oz (70 µm)**, iç katlar dahil |
| Dizilim | F.Cu 0,07 · ön emprenye 0,20 · In1 0,07 · çekirdek 0,90 · In2 0,07 · ön emprenye 0,20 · B.Cu 0,07 mm |
| Malzeme | FR4, Tg ≥ 150 °C (kart 105 °C'ye kadar hesaplandı) |
| En küçük yol / aralık | 0,20 / 0,20 mm |
| Geçiş deliği | 0,6 / 0,3 mm, %d adet; delik kaplaması ≥ 25 µm |
| Kart kenarına bakır | ≥ 0,3 mm |
| Yüzey | ENIG (0,5 mm aralıklı kılıflar) |
| Lehim maskesi | **siyah** (mat siyah varsa mat), iki yüz; pad dışındaki delikler kapalı |
| Baskı | **beyaz**, iki yüz; en ince çizgi ve ayrıntı 0,15 mm. Çıplak bakır, altın süs ya da ek maske açıklığı yok |

**Dolgulu ve kapaklı delik (IPC-4761 tip VII):** SMD pad içine ya da kenarına düşenler. %s. Üretici yalnız hepsini birden yapıyorsa bütün 0,3 mm delikler dolgulu istenir.

**Pres geçme delikler:** F0'ın 32 deliği **bitmiş 1,475 ± 0,05 mm** (Würth 7461383; matkap 1,60 mm). Dosyadaki çap bitmiş ölçüdür. Bu tolerans siparişte ayrıca yazılır; üretici kabul etmezse saplama tutmaz.

**Dizgi sırası:** alt yüz SMD → üst yüz SMD → saplamalar preslenir (iğne başına en az 40 N, altı destekli) → delikli parçalar → köprü teli W1–W2 elle. Tel takılmadan yüksek akım verilmez.

**Dizgide bak:**
- LM74800 (U3) alt padi GND **değildir**; krem lehim yine sürülür.
- XT60: J_BAT erkek, J_ESC dişi; karttaki + işaretiyle karşılaştır.
- `dizgi.csv` açıları KiCad'indir. Dizgicinin önizlemesinde her tümdevrenin 1. bacağı, D1–D3, D5, D6, D8 ve C121, C123, C137'nin yönü tek tek bakılır.
- Alt yüzdeki ağır parça RS1 (3 mm): ikinci fırında düşmemesi dizgiciye sorulur.

| Dosya | |
|---|---|
| `guc-karti-gerber.zip` | gerber + delik (kaplamalı, kaplamasız ayrı) |
| `malzeme.csv` | %d satır; parça numarası boş olanlar genel 0603 / 0805 değerleri ya da seçilecek |
| `dizgi.csv` | %d SMD parça, mm |
''' % (nd, ', '.join('%s %d' % q for q in sorted(pd.items())), len(B), n))
    print('üretim: %d gerber/delik dosyası, %d kalem, %d SMD; pad içi delikli parçalar %s' % (len(ad), len(B), n, pd))


if __name__ == '__main__': main(sys.argv[1])
