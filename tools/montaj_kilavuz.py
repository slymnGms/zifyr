#!/usr/bin/env python3
"""Montaj kılavuzunun tek kaynağı: assets/montaj.json (şema sürüm 2) ve montaj.html dosyalarını yazar.

    python3 tools/montaj_kilavuz.py

Girdi (model üretir, mimari-tur3.md § 7):
  blender/v3/out/anchors.json → baglanti   modüller, tutucular (vida / pim / menteşe), fişler, kablolar
  (yoksa) blender/v3/moduller.json          aynı şema, derlemeden önceki taslak
  assets/model/zifyr_v3.glb             düğüm adları ve kutuları (yalnız JSON başlığı okunur)
Elle yazılan: bu dosyadaki Türkçe metinler, tezgâh sırası (hangi parça hangisinden önce), takılış yönleri, kamera açıları.
Vida sayıları, ölçüleri, fiş adları ve hangi ucun ne zaman takılabildiği veriden hesaplanır.

Çıktıyı üç yer okur:
  montaj.html                               basılı kılavuz
  3d.html → Montaj                          animasyon (tezgâh, modül taşıma, vida, fiş)
  blender/v3/tools/montaj_adimlari.py       adım çizimleri;  montaj_test.py  kabul ölçütleri (§ 8)

Şema 2 (kısaca):
  moduller  {id: {ad, taban, ust, dugum[], altlik}}          modül ağacı; 'ust' takıldığı modül
  kablolar  {ad: {sinif, dugum[], a: {parca, p, dugum[]}, b: {…}}}
  adimlar[] {id, bolum, yer: tezgah|arac, sahne: [modül], altlik, yerlesim?, baslik, eylem, alet[], parcalar[], dikkat, kontrol, kamera, alt[]}
  alt[].tur kur   parça tezgâhtaki modüle / araca takılır (yon = geldiği yer); 'tutucular' varsa vidaları ardından girer
            tasi  bitmiş modül tek parça taşınır, takılış yolundan (yon) oturur; 'hedef' takıldığı modül; 'kor' kör geçme fiş
            vida  tutucular[] tek tek girer (p = nokta, e = tornavidanın geldiği yön, olcu, dugum = modeldeki vida)
            kablo kablolar[] yoluna yatar; uclar.a/b.durum = takili | park (park klipsinde bekler)
            fis   uclar[] parkta bekleyen uçlar soketine takılır
            dene  elle / tezgâh güç kaynağıyla deneme: isik[] bölgeleri yanar, hareket[] oynar
            ac    kapak açılır (yerinde kalır);  ters: true → söküm (vida çıkar, fiş çekilir, parça ayrılır)
Koordinat: model çerçevesi, cm: x sol (+), s burundan kuyruğa (0 … 57,6), z yukarı. Yön vektörleri (dx, ds, dz).
Kamera: az (0 = burundan, 90 = soldan, 180 = arkadan, −90 = sağdan), el (yükseklik açısı); odak ve mesafe sahneden hesaplanır.
"""
import html as _h
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.join(HERE, '..')
V3 = os.path.join(KOK, 'blender', 'v3')
HL = 28.8                        # glb_oku modelden düzeltir: rig bütün aracı dingil ortasına kaydırır (şimdi 2,5 mm)
P_OUT = os.environ.get('BAT_OUT') or os.path.join(V3, 'out')
P_GLB = os.environ.get('BAT_GLB') or os.path.join(KOK, 'assets', 'model', 'zifyr_v3.glb')
P_JSON = os.environ.get('BAT_MONTAJ_JSON') or os.path.join(KOK, 'assets', 'montaj.json')
P_HTML = os.environ.get('BAT_MONTAJ_HTML') or os.path.join(KOK, 'montaj.html')
UYARI = []


def kucuk(s):
    """Türkçe küçük harf: İ → i, I → ı."""
    return s.replace('İ', 'i').replace('I', 'ı').lower()


def uyar(*a):
    UYARI.append(' '.join(str(x) for x in a))


# ============================================================ girdi ============================================================
def glb_oku(path):
    """GLB başlığından düğüm adı → (alt köşe, üst köşe), model çerçevesinde. Draco'lu ağlarda da POSITION min/max yazılıdır."""
    with open(path, 'rb') as f:
        f.read(12)
        n, _ = struct.unpack('<I4s', f.read(8))
        j = json.loads(f.read(n))
    nodes, acc, meshes = j['nodes'], j.get('accessors', []), j.get('meshes', [])

    def mat(nd):
        if 'matrix' in nd:
            m = nd['matrix']
            return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
        t, q, s = nd.get('translation', [0, 0, 0]), nd.get('rotation', [0, 0, 0, 1]), nd.get('scale', [1, 1, 1])
        x, y, z, w = q
        R = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
             [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
             [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
        return [[R[r][0] * s[0], R[r][1] * s[1], R[r][2] * s[2], t[r]] for r in range(3)] + [[0, 0, 0, 1]]

    def mul(a, b):
        return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]

    ust = {c: i for i, nd in enumerate(nodes) for c in nd.get('children', [])}
    W = {}

    def world(i):
        if i not in W:
            W[i] = mul(world(ust[i]), mat(nodes[i])) if i in ust else mat(nodes[i])
        return W[i]

    def kutu(i, pts):
        nd = nodes[i]
        if 'mesh' in nd:
            m = world(i)
            for pr in meshes[nd['mesh']]['primitives']:
                a = acc[pr['attributes']['POSITION']]
                if 'min' not in a:
                    continue
                for cx in (a['min'][0], a['max'][0]):
                    for cy in (a['min'][1], a['max'][1]):
                        for cz in (a['min'][2], a['max'][2]):
                            g = [m[r][0] * cx + m[r][1] * cy + m[r][2] * cz + m[r][3] for r in range(3)]
                            pts.append((g[0], HL - g[2], g[1]))
        for c in nd.get('children', []):
            kutu(c, pts)

    global HL
    cp = next((i for i, nd in enumerate(nodes) if nd.get('name') == 'chassis_plate'), None)
    if cp is not None:
        HL = 28.8 + world(cp)[2][3]                 # glTF z = −Blender y; şasi plakasının orijini model orijinidir
    out = {}
    for i, nd in enumerate(nodes):
        p = ust.get(i)
        if p is None or not re.match(r'^\d+_', nodes[p].get('name', '')):
            continue
        pts = []
        kutu(i, pts)
        if pts:
            out[nd['name']] = ([min(q[k] for q in pts) for k in range(3)], [max(q[k] for q in pts) for k in range(3)])
    return out


def baglanti_oku():
    yol = os.environ.get('BAT_BAGLANTI')
    d = None
    if yol:
        with open(yol, encoding='utf-8') as f:
            d = json.load(f)
    else:
        anc = os.path.join(P_OUT, 'anchors.json')
        if os.path.exists(anc):
            with open(anc, encoding='utf-8') as f:
                _a = json.load(f)
            d = _a.get('baglanti')
            if d is not None and _a.get('pil_cikis_yolu') and not d.get('pil_cikis_yolu'):
                d['pil_cikis_yolu'] = _a['pil_cikis_yolu']          # model yolu anchors.json'un kökünde verir
            yol = anc + ' → baglanti'
        if not d:
            yol = os.path.join(V3, 'moduller.json')
            if os.path.exists(yol):
                with open(yol, encoding='utf-8') as f:
                    d = json.load(f)
    if not d:
        sys.exit('HATA: bağlantı verisi yok (out/anchors.json → baglanti ya da blender/v3/moduller.json). Önce modeli derle.')
    if 'moduller' not in d:
        d = {'moduller': d}
    for k in ('tutucular', 'fisler', 'kablolar'):
        d.setdefault(k, [])
    return d, yol


KUTU = glb_oku(P_GLB)
BAG, BAG_YOL = baglanti_oku()
DUGUM = sorted(KUTU)
TASLAK = 'TAHMIN' in str(BAG.get('_durum', '')).upper()
if TASLAK:
    uyar('bağlantı verisi TASLAK (%s): nokta / eksen değerleri kaba tahmin; derlemeden sonra yeniden üret' % os.path.basename(BAG_YOL.split(' ')[0]))


def orta(n):
    lo, hi = KUTU[n]
    return [(lo[i] + hi[i]) / 2 for i in range(3)]


def kutu_of(ns):
    ns = [n for n in ns if n in KUTU]
    return ([min(KUTU[n][0][i] for n in ns) for i in range(3)], [max(KUTU[n][1][i] for n in ns) for i in range(3)]) if ns else None


def r3(v):
    return [round(float(x), 2) for x in v]


def coz(pats, havuz):
    """Ad ya da düzenli ifade listesi → havuzdaki düğüm adları (sıralı)."""
    pats = [pats] if isinstance(pats, str) else list(pats)
    hs = set(havuz)
    out = set()
    for p in pats:
        if p in hs:
            out.add(p)
        else:
            r = re.compile(p)
            out.update(n for n in havuz if r.search(n))
    return sorted(out)


# ---- modüller: düğüm kalıpları kesin adlara çevrilir; her düğüm tek modülde ----
MOD = {}
MOD_OF = {}
for mid, m in BAG['moduller'].items():
    ns = [n for n in coz(m.get('dugum', []), DUGUM) if n not in MOD_OF]
    for n in ns:
        MOD_OF[n] = mid
    MOD[mid] = dict(ad=m.get('ad', mid), taban=m.get('taban'), ust=m.get('baglandigi'), dugum=ns)
    if m.get('taban') and m['taban'] not in ns:
        uyar('modül %s: taban “%s” modelde yok' % (mid, m['taban']))


def _govde_tarafi(mid):
    """Modül gövde (iskelet) tarafında mı? Bağlandığı zincirde iskelet varsa evet; yoksa şasi tarafı."""
    gor = set()
    while mid and mid not in gor:
        gor.add(mid)
        if re.search('ISKELET', mid):
            return True
        mid = (MOD.get(mid) or {}).get('ust')
    return False


# Tezgâhta yapılan birleşim (asama 'tezgah') ancak karşı parçanın tezgâhında yapılabilir: başka modülün parçasına geçen
# parça (ör. kat kablosunun, arka taşıyıcıya basılan eyeri) o modülle birlikte kurulur. Şasi ile gövde arasında bu
# yapılmaz: öyle bir kayıt olduğu yerde kalır ve test onu "tabana bağlı değil" diye gösterir.
# Bütünleşik parça (tutucu 'butunlesik': true; ör. kablo eyeri = taşıyıcının kendi baskı direği): ayrı parça değildir.
# Karşı parçasının modülüne aittir, onunla aynı alt adımda, aynı yoldan, ona göre hareketsiz gelir; kendi alt adımı olmaz.
BUT_UST = {}
for _t in BAG['tutucular']:
    _p, _k = _t.get('parca'), _t.get('karsi')
    if _t.get('butunlesik') and _p in KUTU and _k in MOD_OF:
        BUT_UST[_p] = _k
        if MOD_OF.get(_p) != MOD_OF[_k]:
            if MOD_OF.get(_p):
                MOD[MOD_OF[_p]]['dugum'].remove(_p)
            MOD[MOD_OF[_k]]['dugum'].append(_p)
            MOD_OF[_p] = MOD_OF[_k]
for _p in list(BUT_UST):                                 # zincir: eyer → kulak → düğüm hep birlikte gelir
    while BUT_UST[_p] in BUT_UST:
        BUT_UST[_p] = BUT_UST[BUT_UST[_p]]
BUT_ALT = {}
for _p, _k in BUT_UST.items():
    BUT_ALT.setdefault(_k, []).append(_p)
_MOD0 = dict(MOD_OF)
_ev = {}                                               # parça → kendi modülünün başka bir parçasıyla tutucusu var mı
for _t in BAG['tutucular']:
    _p, _k = _t.get('parca'), _t.get('karsi')
    if _MOD0.get(_p) and _MOD0.get(_p) == _MOD0.get(_k):
        _ev[_p] = _ev[_k] = True
_TABAN = {m['taban'] for m in MOD.values()}
for _t in BAG['tutucular']:
    _p, _k = _t.get('parca'), _t.get('karsi')
    if _t.get('asama') != 'tezgah' or _p not in KUTU or _k not in _MOD0 or _MOD0.get(_p) == _MOD0[_k] or _ev.get(_p) or _p in _TABAN or MOD_OF.get(_p) != _MOD0.get(_p):
        continue
    _eski, _yeni = _MOD0.get(_p), _MOD0[_k]
    if _eski and _govde_tarafi(_eski) != _govde_tarafi(_yeni):
        uyar('%s (%s) şasi ile gövde arasında köprü: %s parçasına (%s) geçiyor; iki taraf ayrı kurulur, kayıt modelde düzeltilmeli' % (_p, _eski, _k, _yeni))
        continue
    if _eski:
        MOD[_eski]['dugum'].remove(_p)
    MOD[_yeni]['dugum'].append(_p)
    MOD_OF[_p] = _yeni
SAHIPSIZ = [n for n in DUGUM if n not in MOD_OF]
if SAHIPSIZ:
    uyar('hiçbir modülde olmayan %d düğüm:' % len(SAHIPSIZ), ' '.join(SAHIPSIZ))


def mod(anahtar, zorunlu=False):
    """'ON' → ['M-ON'];  'YAN' → ['M-YAN_L', 'M-YAN_R']."""
    r = re.compile(r'(^|[-_ ])%s([-_ ][LR])?$' % anahtar, re.I)
    ids = [m for m in MOD if r.search(m)]
    if not ids and zorunlu:
        sys.exit('HATA: “%s” modülü bağlantı verisinde yok. Var olanlar: %s' % (anahtar, ', '.join(MOD)))
    return ids


def sifir(p):
    return not p or all(abs(c) < 1e-9 for c in p)


# ---- tutucular. Veride eksen = takma yönü (vidanın ilerlediği yön); burada e = tornavidanın GELDİĞİ yön = −eksen ----
NOT_TR = {'ayar yarigi 2 mm': 'ayar yarıklı (± 2 mm)', 'havsa': 'havşa başlı'}


def olcu_coz(tur, olcu):
    """'M3x8, ayar yarigi 2 mm' → ('M3 × 8', 'ayar yarıklı (± 2 mm)')"""
    s = (olcu or '').strip()
    m = re.search(r'M(\d+(?:[.,]\d+)?)\s*x\s*(\d+)', s)
    if tur == 'vida' and m:
        ek = s[m.end():].strip(' ,')
        return 'M%s × %s' % (m.group(1).replace('.', ','), m.group(2)), NOT_TR.get(ek, ek)
    if tur == 'pim':
        m = re.search(r'D(\d+)', s)
        return 'Ø%s' % (m.group(1) if m else '3'), ''
    if tur == 'miknatis':
        m = re.search(r'(\d+)\s*x\s*(\d+)', s)
        return ('Ø%s × %s' % m.groups()) if m else s, ''
    if tur == 'mentese':
        m = re.search(r'M(\d+)', s)
        return 'Ø%s' % (m.group(1) if m else '2'), ''
    return s, ''


TUT = []
TUT_DUGUM = {}
for t in BAG['tutucular']:
    if t.get('parca') not in KUTU or t.get('karsi') not in KUTU:
        uyar('tutucu %s: parça ya da karşı parça modelde yok (%s ↔ %s)' % (t.get('id'), t.get('parca'), t.get('karsi')))
        continue
    olcu, ek = olcu_coz(t.get('tur', 'vida'), t.get('olcu'))
    dn = t.get('vida') or t.get('dugum') or ('vida_' + t['id'][2:] if t['id'].startswith('v_') else None)
    d = dict(id=t['id'], tur=t.get('tur', 'vida'), parca=t['parca'], karsi=t['karsi'], p=r3(t['nokta']), e=r3([-c for c in (t.get('eksen') or [0, 0, -1])]),
             olcu=olcu, asama=t.get('asama'))
    if ek:
        d['ek'] = ek
    if t.get('eksen_nokta'):                             # menteşe: dönme ekseni (nokta = dil–yanak en yakın nokta, eksen değil)
        d['pivot'] = dict(p=r3(t['eksen_nokta']), eksen=r3(t.get('eksen_yon') or t.get('eksen') or [1, 0, 0]), aci=t.get('aci_derece'))
    if dn in KUTU:
        d['dugum'] = dn
        TUT_DUGUM[dn] = t['id']
    TUT.append(d)

EKSEN_OF = {}                                           # düğüm → takma ekseni (ilk vida olmayan tutucusu, yoksa vidası)
for _t in sorted(TUT, key=lambda t: t['tur'] == 'vida'):
    EKSEN_OF.setdefault(_t['parca'], [-c for c in _t['e']])


def yol_coz(v):
    """Modelin verdiği dönmeli çıkış yolu (ör. pil_cikis_yolu) → [{d, eksen, aci, merkez}], dıştan oturmuş hâle doğru.
    Her poz oturmuş hâle göredir: parça 'merkez' çevresinde 'eksen' ekseninde 'aci' derece döner, sonra 'd' kadar ötelenir."""
    if isinstance(v, dict):
        v = v.get('pozlar') or v.get('yol') or []
    out = []
    for q in v or []:
        d = q.get('d') or q.get('konum') or q.get('ofset') or [0, 0, 0]
        out.append(dict(d=r3(d), eksen=r3(q.get('eksen') or [1, 0, 0]), aci=round(float(q.get('aci', q.get('aci_derece', 0))), 2), merkez=r3(q.get('merkez') or q.get('pivot') or [0, 0, 0])))
    if out and not (sifir(out[0]['d']) and out[0]['aci'] == 0) and sifir(out[-1]['d']) and out[-1]['aci'] == 0:
        out.reverse()                                   # veri çıkış sırasıyla (oturmuş → dış) yazılmış
    if out and sifir(out[0]['d']) and out[0]['aci'] == 0:
        out.reverse()
    return out


# ---- kablolar ve fişler: fiş adı = kablo adı; a / b kablonun iki ucu. Kablosu olmayan fiş = kör geçme (X0) ----
KAB = {}
KOR = []
KUYRUK = {'X10': 'X10 kablosu (beş ucu düğmeye önceden lehimli: iki kontak ve şase): klipsle, fişini ana karta üstten tak', 'X6': 'Fanın kendi teli (X6): perdedeki delikten geçir, boş ucu perdeye bantla', 'X7': 'X7 kablosu: bir ucunu şeridin ucuna lehimle, kaputun klipslerine bastır; boş ucu kaputun içine bantla',
          'EK_J': 'EK_J (yalnız MODUL taban kartı takılıyorsa): beş teli F_EK demetinden çatalla, boş fişini ön modüle bantla'}      # bir ucu modülün parçasına sabit: tezgâhta takılır, öbür ucu araçta
# Robotla değil elle takılan fişler ve nedeni (montaj fabrikası bunları ölçer ama sorun saymaz)
ELLE = {('J_BAT', 'b'): 'Pil hattı hatta kapatılmaz: araç pil bağlı taşınmaz, XT60’ı kullanıcı en son takar. Robot için ara fiş eklemek 25 A’lik hatta yeni bir temas ve arıza noktası olurdu.',
        ('J_BAL', 'b'): 'Pille birlikte her şarjda elle takılıp çıkar; hatta takılmaz.',
        ('X7', 'b'): 'Kaputun esneyen kablosu: fişin bir yanında X8 yuvası (1 mm), öbür yanında kablo kanalı var. Aralık ancak kart ya da kanal değişirse açılır; parmak ucuyla arkadan itilir (elle erişim ölçülmedi, tahmin).'}
_fis = {f['ad']: f for f in BAG['fisler']}
_kab = {k['ad']: k for k in BAG['kablolar']}
for ad in list(dict.fromkeys(list(_kab) + list(_fis))):
    k, f = _kab.get(ad, {}), _fis.get(ad, {})
    if ad not in _kab:
        if f.get('asama') != 'dis' and (f.get('a') or {}).get('parca') and (f.get('b') or {}).get('parca'):
            KOR.append(dict(ad=ad, a=f['a'], b=f['b'], aile=f.get('aile'), pim=f.get('pim')))
        continue
    ns = coz(k['dugum'], DUGUM) if k.get('dugum') else coz([r'^(kb|fis|spiral)_(?:[a-z]+_(?:[LR]_)?)?%s(?:_[AB]|_\d+)?$' % re.escape(ad)], DUGUM)
    if not ns:
        uyar('kablo %s: modelde düğümü yok (kb_…_%s); kılavuzda geçmiyor' % (ad, ad))
        continue
    uclar = {}
    for u in 'ab':
        e = f.get(u) or {}
        fn = coz(e['dugum'], ns) if e.get('dugum') else coz([r'^fis_.*_%s$' % u.upper()], ns)
        yon = e.get('yon') or [0, 0, 1]
        parca = e.get('parca') or k.get(u)
        p = None if sifir(e.get('nokta')) else r3(e['nokta'])
        if not p and fn:
            p = r3(orta(fn[0]))
        park = r3([e['park'][i] - p[i] for i in range(3)]) if e.get('park') and p else r3([c * 1.4 for c in yon])
        uclar[u] = dict(parca=parca if parca in KUTU else None, p=p, dugum=fn, park=park, tur=e.get('tur') or 'fis')
        if parca and parca not in KUTU:
            uyar('kablo %s: %s ucunun parçası “%s” modelde yok' % (ad, u, parca))
    KAB[ad] = dict(ad=ad, sinif='kuyruk' if ad in KUYRUK else k.get('sinif', 'saha'), kanalda=bool(k.get('kanalda')), boy_cm=k.get('boy_cm'), dugum=ns,
                   aile=f.get('aile'), pim=f.get('pim'), a=uclar['a'], b=uclar['b'], sahip=MOD_OF.get(ns[0]), bolluk_cm=k.get('bolluk_cm') or 0)
KABLO_DUGUM = {n: ad for ad, k in KAB.items() for n in k['dugum']}
# modelde olup kablolar listesinde olmayan kablo düğümleri
_yetim = [n for n in DUGUM if re.match(r'^(kb|fis|spiral)_', n) and n not in KABLO_DUGUM]
if _yetim:
    uyar('kablolar listesinde olmayan %d kablo düğümü (parça gibi takılır): %s' % (len(_yetim), ' '.join(_yetim[:40])))

# ============================================================ adlar ============================================================
# Elle sıralanmamış parçalara ve fiş hedeflerine ad (ilk eşleşen). Metinlerde geçen adlarla aynı sözcükler.
NTC = ('J_ISIE', 'J_ISIM')      # sıcaklık uçlarının kendi teli: motor bölge kartında biter
AD = [(r'^chassis_plate$', 'Şasi plakası'), (r'^side_guards$', 'Yan korumalar'), (r'^diff_|^center_diff$', 'Diferansiyel'), (r'^dif_logo$', 'Orta diferansiyel çıkartması'), (r'^motor_bant$', 'Motorun kırmızı bandı'), (r'^kanal_logo$', 'Hava kanalı çıkartması'), (r'^kapak_f0$', '60 A sigorta kapağı'), (r'^pil_kilif$', 'Pil ceketi'), (r'^center_shafts$', 'Orta şaftlar'),
      (r'^shock_tower_', 'Amortisör kulesi'), (r'^arm_', 'Alt salıncak'), (r'^(upright|knuckle)_', 'Taşıyıcı ve mafsal'), (r'^dogbone_', 'Kardan mili'),
      (r'^ulink_', 'Üst bağlantı çubuğu'), (r'^(shockb|shockr|spring)_', 'Amortisör'), (r'^steering$', 'Direksiyon servosu'), (r'^tierod_', 'Rot kolu'),
      (r'^motor_', 'Motor'), (r'^bumper_front$', 'Şasi ön tamponu'), (r'^burun_dayama$', 'Burun dayaması'), (r'^body_post_', 'İskelet direği'), (r'^wheel_', 'Teker'),
      (r'^esc', 'ESC'), (r'^hall_sensor$', 'Hall sensörü'), (r'^battery_tray$', 'Pil tablası'), (r'^battery_lipo$', 'Pil'), (r'^pil_kayis$', 'Pil kemerleri'), (r'^pil_besik$', 'Pil beşiği'), (r'^pil_mandal$', 'Pil mandalı ve sarı kollar'), (r'^ceki_yuva$', 'Çeki yuvası'), (r'^kizak$', 'Alt kızak'), (r'^isik_kaput_ic$', 'Kaput içi ışığı (artan şerit)'), (r'^tutamak_', 'Kaldırma tutamağı'), (r'^pacalik_', 'Çamur paçalığı (TPU)'), (r'^kizak_somun_', 'Kızak somun plakası'),
      (r'^guc_karti$', 'Güç kartı'), (r'^guc_braket$', 'Güç kartı braketi'), (r'^x0_sasi$', 'X0 şasi yarısı'), (r'^x0_kat$', 'X0 gövde yarısı'), (r'^sasi_kanal$', 'Şasi kablo kanalı'),
      (r'^ana_kart$', 'Ana kart'), (r'^sokum_kolu$', 'X0 söküm kolu'), (r'^sokum_yatak_', 'Söküm kolu yatağı'), (r'^sokum_itici_', 'Söküm iticisi'), (r'^sokum_mil_', 'Söküm kolu mili'), (r'^pi5$', 'Raspberry Pi 5'), (r'^pi_ayak$', 'Pi aralayıcıları'), (r'^gnss_anten$', 'GNSS anteni'),
      (r'^deck_plate$', 'Kat levhası'), (r'^speaker', 'Hoparlör'), (r'^ses_modul$', 'Ses amfisi'), (r'^motor_karti$', 'Motor bölge kartı'), (r'^kamera_karti$', 'Kamera kartı'), (r'^ntc_motor$', 'Motor sıcaklık ucu'), (r'^ntc_esc$', 'ESC sıcaklık ucu'), (r'^zemin_', 'Zemin sensörü'), (r'^ir_alici_', 'Kızılötesi alıcı'),
      (r'^frame_tubes$', 'Orta karbon borular'), (r'^frame_tubes_on$', 'Ön karbon borular'), (r'^frame_tubes_arka$', 'Arka karbon borular'), (r'^frame_tubes_sira$', 'Ek yan borular'), (r'^frame_sira$', 'Ek sıra örgüsü'),
      (r'^frame_nodes$', 'T1 düğümü'), (r'^frame_nodes_T0$', 'T0 burun düğümü'), (r'^frame_nodes_T2$', 'T2 omurga düğümü'), (r'^frame_nodes_T3$', 'T3 düğümü'), (r'^frame_nodes_K$', 'Kuyruk ayakları'), (r'^frame_hoops$', 'Çemberler'), (r'^frame_sills$', 'Eşik rayları'), (r'^frame_hinges', 'Menteşe yanakları'), (r'^frame_dayama$', 'Mıknatıs dayamaları'),
      (r'^frame_nose_cradle$', 'Burun beşiği'), (r'^frame_kulak_', 'Bağlantı kulağı'), (r'^insert_', 'Pirinç insertler'), (r'^frame_', 'İskelet parçası'),
      (r'^kanal_kapak', 'Kanal kapağı'), (r'^kanal_', 'Kablo kanalı'), (r'^zone_F$', 'ZONE_F kartı'), (r'^zone_R$', 'ZONE_R kartı'),
      (r'^yan_kamera_', 'Yan kamera'), (r'^yan_yuva_', 'Yan kamera yuvası'), (r'^yan_kapak_', 'Yan kamera kapağı'), (r'^yan_kaplama_', 'Yan kamera kaplaması'), (r'^yan_karti_', 'Yan modül kartı'), (r'^yuz_karti_', 'Yüzgeç kartı'), (r'^port_karti$', 'Şarj portu kartı'), (r'^hava_tipa$', 'Fan kablosunun tıpası'),
      (r'^kaput_led_ucu$', 'Kaput LED ucu'), (r'^pi_serit$', 'Pi şeridi'), (r'^burun_karti$', 'Burun paneli kartı'),
      (r'^carrier_', 'Taşıyıcı'), (r'^cob_', 'LED şeridi'), (r'^led_v$', 'V bandı difüzörü'), (r'^led_intake$', 'Hava girişi difüzörü'),
      (r'^led_tail$', 'Stop bandı difüzörü'), (r'^led_hood$', 'Kaput yarığı difüzörü'), (r'^led_(gill|sill)_', 'Solungaç ve eşik difüzörü'), (r'^led_fin', 'Yüzgeç difüzörü'),
      (r'^led_', 'LED difüzörü'), (r'^camera_front$', 'Ön kamera'), (r'^kam_braket_', 'Kamera braketi'), (r'^camera_rear$', 'Park kamerası'), (r'^ir_gun$', 'IR tabancası'), (r'^ir_rx_', 'IR alıcı'),
      (r'^shield_servo$', 'Kalkan servosu'), (r'^shield_', 'Burun kalkanı'), (r'^park_', 'Park sensörü'), (r'^nose_panel', 'Burun paneli'), (r'^side_rail_', 'Yan ray'),
      (r'^(tof|sidecam)_', 'Boş sensör yeri'),
      (r'^fin_servo_', 'Yüzgeç servosu'), (r'^fin_(horn|rod)_', 'Servo kolu ve itme çubuğu'), (r'^(finbase|fincore)_', 'Yüzgeç kaidesi'), (r'^(finaxle|finpin)_', 'Yüzgeç mili'),
      (r'^fin_[LR]$', 'Yüzgeç bıçağı'), (r'^airbrake_servo$', 'Hava freni servosu'), (r'^airbrake_', 'Hava freni kolu'), (r'^charge_flap_arm$', 'Şarj kapağı kolu'),
      (r'^charge_port$', 'Şarj portu'), (r'^sarj_halka$', 'Şarj portu ışık çerçevesi'),
      (r'^fan_', 'Fan'), (r'^filtre_', 'Filtre kaseti'), (r'^kopru_kanali$', 'Köprü kanalı'), (r'^sensor_T_', 'Sıcaklık sensörü (SHT40)'), (r'^sensor_su_', 'Su sensörü'),
      (r'^on_bolme', 'Alt ön bölme'), (r'^(giris_labirenti|cikis_panjuru|on_perde|hava_conta|rakor_)', 'Hava yolu parçası'),
      (r'^alt_panel_', 'Alt taban paneli'), (r'^alt_conta$', 'Conta'), (r'^alt_drenaj$', 'Drenaj tapası'), (r'^alt_', 'Alt taban parçası'),
      (r'^body_bumper_F[LR]$', 'Ön tampon köşesi'), (r'^body_bumper_F$', 'Ön tampon'), (r'^body_bumper_R[LR]$', 'Arka tampon köşesi'), (r'^body_bumper_R$', 'Arka tampon'),
      (r'^body_nose_', 'Burun köşesi'), (r'^body_side_', 'Yan panel'), (r'^body_haunch_', 'Arka omuz'), (r'^body_tail_', 'Kuyruk paneli'),
      (r'^body_hood_nose$', 'Burun kaputu'), (r'^body_hood$', 'Orta kaput'), (r'^body_deck$', 'Güverte kapağı'), (r'^body_airbrake$', 'Hava freni paneli'),
      (r'^body_service', 'Arka servis kapağı'), (r'^body_charge_flap$', 'Şarj kapağı'), (r'^hinge_tongue_', 'Menteşe dili'), (r'^liner_', 'Davlumbaz'),
      (r'^estop_braket$', 'Acil durdurma braketi'), (r'^estop_dugme$', 'Acil durdurma düğmesi'), (r'^tampon_yumusak$', 'Yumuşak tampon (TPU)'),
      (r'^kit_yuva$', 'Kit anahtarı yuvası'), (r'^kit_anahtar_', 'Kit anahtarı (manyetik)'), (r'^kit_tel$', 'Kit teli'),
      (r'^etiket_yuva$', 'Takip etiketi yuvası'), (r'^etiket_kapak$', 'Etiket yuvasının kapağı'), (r'^takip_etiketi$', 'Takip etiketi'),
      (r'^cam_mandal_', 'Kamera camı mandalı'), (r'^(cam_glass|win)_', 'Sensör camı'), (r'^klips_', 'Kablo klipsi'), (r'^miknatis_', 'Mıknatıs'), (r'^vida_', 'Vida')]


def ad_of(n):
    return next((a for p, a in AD if re.search(p, n or '')), n)


def tr_liste(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ', '.join(xs[:-1]) + ' ve ' + xs[-1]


def buyuk(s):
    return s[0].upper() + s[1:] if s else s


def alet_of(olcu):
    m = re.match(r'M(\d+(?:[.,]\d+)?)', olcu or '')
    d = float(m.group(1).replace(',', '.')) if m else 3
    return '1,5 mm alyan' if d < 2.5 else '2 mm alyan' if d <= 3 else '2,5 mm alyan' if d <= 4 else '3 mm alyan'


def tut_ad(tur, olcu, ek=''):
    if tur == 'vida':
        return ('%s vida' % olcu) + (', %s' % ek if ek else '')
    return {'pim': '%s konum pimi' % olcu, 'mentese': 'Menteşe mili (%s)' % olcu, 'miknatis': 'Mıknatıs mandal (%s)' % olcu, 'gecme': 'Kör geçme: %s' % olcu}.get(tur, tur)


# ============================================================ üretici ============================================================
OPSIYON = BAG.get('opsiyon') or {}
HRK_OPS = dict(fin='yuzgec_servo', airbrake='hava_freni', shield='kalkan')


def hrk(*ks):
    """Tezgâh denemesinde oynayan mekanikler: yalnız opsiyonu açık olanlar (§ 2b)."""
    return [k for k in ks if OPSIYON.get(HRK_OPS[k])]


class Uretici:
    """Adımları sırayla kurar; hangi parçanın, tutucunun, kablo ucunun ne durumda olduğunu izler."""

    def __init__(self):
        self.adimlar = []
        self.yer = {}            # düğüm → takıldığı modül (sahne kökü buradan bulunur)
        self.ust = {}            # modül → takıldığı modül
        self.tut = set()         # takılmış tutucu kimlikleri
        self.uc = {}             # (kablo, 'a' | 'b') → 'park' | 'takili'
        self.a = None

    def kok(self, m):
        while m in self.ust:
            m = self.ust[m]
        return m

    def kok_of(self, n):
        return self.kok(self.yer[n]) if n in self.yer else None

    # ---- adım ----
    def adim(self, id_, baslik, eylem, kamera, yer, sahne, parcalar=(), alet=(), dikkat=None, kontrol=None, bolum='montaj', part=(), altlik=None):
        self.a = dict(id=id_, bolum=bolum, yer=yer, sahne=[sahne] if isinstance(sahne, str) else list(sahne), altlik=altlik or ('teker' if yer == 'arac' else 'duz'),
                      baslik=baslik, eylem=eylem, alet=list(alet), parcalar=[dict(ad=a, adet=n) for a, n in parcalar], dikkat=dikkat, kontrol=kontrol,
                      kamera=dict(az=kamera[0], el=kamera[1]), alt=[], part=list(part))
        if len(kamera) > 2:
            self.a['kamera']['zum'] = kamera[2]
        self.adimlar.append(self.a)
        return self.a

    def _ekle(self, it):
        self.a['alt'].append(it)
        return it

    def _alet(self, tutucular):
        for t in tutucular:
            if t['tur'] == 'vida':
                x = alet_of(t['olcu'])
                if x not in self.a['alet']:
                    self.a['alet'].append(x)

    def _tutucular(self, kok, sahip):
        """İki parçası da aynı kökte yerinde olan, henüz takılmamış tutucular. Vidanın modeldeki düğümü de yerine geçer."""
        out = []
        for t in TUT:
            if t['id'] in self.tut:
                continue
            if self.kok_of(t['parca']) == kok and self.kok_of(t['karsi']) == kok:
                out.append({k: v for k, v in t.items() if k != 'asama'})
                self.tut.add(t['id'])
                if t.get('dugum'):
                    self.yer[t['dugum']] = sahip
        return out

    # ---- parça: tezgâhtaki modüle ya da araca takılır ----
    def kur(self, ad, dugum, yon=(0, 0, 8), sahip=None, ayna=False, adet=None, hareket='in', eksen=None, yol=None):
        ns = [n for n in dugum if n not in self.yer and n not in TUT_DUGUM and n not in BUT_UST]
        if not ns:
            return None
        but = {c: n for n in ns for c in BUT_ALT.get(n, []) if c not in self.yer}     # bütünleşik parçalar taşıyıcısıyla gelir
        ns = ns + sorted(but)
        sahip = sahip or self.a['sahne'][0]
        for n in ns:
            self.yer[n] = MOD_OF.get(n) if MOD_OF.get(n) in self.a['sahne'] else sahip
        it = dict(ad=ad, tur='kur', dugum=ns, yon=list(yon), hareket=hareket)
        if eksen:                                        # her parça kendi tutucusunun ekseninden gelir (veri: eksen = takma yönü)
            yl = {n: r3([-c * eksen for c in EKSEN_OF[n]]) for n in ns if n in EKSEN_OF and n not in but}
            yl.update({c: yl[u] for c, u in but.items() if u in yl})
            if yl:
                it['yonler'] = yl
        if yol:                                          # dönmeli ara pozlar: dıştan oturmuş hâle doğru; düz yon yerine geçer
            it['yol'] = yol
        if ayna:
            it['ayna'] = True
        if adet and adet > 1:
            it['adet'] = adet
        self._ekle(it)
        ts = []
        for sh in dict.fromkeys(self.yer[n] for n in ns):   # L / R çifti iki ayrı kökte kurulur
            ts += self._tutucular(self.kok(sh), sh)
        if ts:
            it['tutucular'] = ts
            self._alet(ts)
        return it

    def vida(self, ts, ad=None, ters=False):
        """Tutucuları ölçüye göre gruplar: her grup bir alt adım, vidalar tek tek girer."""
        grup = {}
        for t in ts:
            grup.setdefault((t['tur'], t['olcu'], t.get('ek', '')), []).append(t)
        out = []
        for (tur, olcu, ek), g in grup.items():
            it = dict(ad=buyuk(ad or tut_ad(tur, olcu, ek)), tur='vida', tutucular=g, adet=len(g), dugum=[t['dugum'] for t in g if t.get('dugum')])
            if tur == 'vida':
                it['alet'] = alet_of(olcu)
            if ters:
                it['ters'] = True
            self._alet(g)
            out.append(self._ekle(it))
        return out

    # ---- kablo ----
    def kablo(self, adlar, ad=None, yon=(0, 0, 3), uc_park=False, tezgahta=False):
        """Kabloları yoluna yatırır. Modül içi / şasi kablosunda karşı parça aynı kökte yerindeyse uç hemen takılır.
        Saha kablosunda (ya da uc_park) uçlar önce park klipsine geçer; fisler() takar.
        tezgahta: saha kablosunun karşı parçası yerinde olan ucu şimdi takılır, öbür ucu modüle bantlanır."""
        ks = []
        for k_ad in adlar:
            k = KAB[k_ad]
            ns = [n for n in k['dugum'] if n not in self.yer]
            if not ns:
                continue
            sahip = k['sahip'] if k['sahip'] in self.a['sahne'] or k['sahip'] in self.ust else self.a['sahne'][0]
            for n in ns:
                self.yer[n] = sahip
            kok = self.kok(sahip)
            uclar = {}
            for u in 'ab':
                e = k[u]
                var = (not e['parca']) or self.kok_of(e['parca']) == kok
                kendi = (not e['parca']) or MOD_OF.get(e['parca']) == k['sahip']
                takili = var and (kendi if (uc_park or k['sinif'] == 'saha') and e['parca'] else True)
                if k['sinif'] == 'saha' and e['parca']:
                    takili = tezgahta and var
                self.uc[(k_ad, u)] = 'takili' if takili else 'park'
                uclar[u] = dict(durum=self.uc[(k_ad, u)], dugum=e['dugum'], park=e['park'], parca=e['parca'], p=e['p'], tur=e['tur'], **({'bant': True} if (tezgahta or k_ad in KUYRUK or k_ad in NTC) and not takili else {}))      # bant: boş ucu, araca takılana kadar kâğıt bant tutar
            ks.append(dict(ad=k_ad, dugum=ns, uclar=uclar))
        if not ks:
            return None
        it = dict(ad=ad or ('%s kablosu' % ks[0]['ad'] if len(ks) == 1 else '%s kabloları' % tr_liste(k['ad'] for k in ks)), tur='kablo', kablolar=ks, yon=list(yon),
                  dugum=[n for k in ks for n in k['dugum']])
        if len(ks) > 1:
            it['adet'] = len(ks)
        self._ekle(it)
        ts = self._tutucular(self.kok_of(it['dugum'][0]), self.yer[it['dugum'][0]])
        if ts:
            it['tutucular'] = ts                         # klips ve fiş geçmeleri: kabloyla birlikte oturur
        return it

    def fisler(self, kok=None, yalniz=None):
        """Parkta bekleyen, karşı parçası artık aynı kökte olan bütün uçları takar. Aynı karta giden 3+ fiş tek alt adımda, sırayla."""
        hazir = {}
        for (k_ad, u), d in list(self.uc.items()):
            if d != 'park' or (yalniz and k_ad not in yalniz):
                continue
            k = KAB[k_ad]
            e = k[u]
            kk = self.kok_of(k['dugum'][0])
            if e['parca'] in self.yer and self.kok_of(e['parca']) == kk and (kok is None or kk == kok):
                self.uc[(k_ad, u)] = 'takili'
                hazir.setdefault(e['parca'], []).append(dict(kablo=k_ad, uc=u, dugum=e['dugum'], park=e['park'], p=e['p'], tur=e['tur']))
        out = []
        for parca, us in hazir.items():
            for g in ([us] if len(us) >= 3 else [[x] for x in us]):
                ad = '%s fişi → %s' % (g[0]['kablo'], ad_of(parca)) if len(g) == 1 else '%s fişleri: %s' % (ad_of(parca), ', '.join(x['kablo'] for x in g))
                it = dict(ad=ad, tur='fis', parca=parca, uclar=g, dugum=[n for x in g for n in x['dugum']])
                if len(g) > 1:
                    it['adet'] = len(g)
                out.append(self._ekle(it))
        if out and out[-1]['dugum']:
            ts = self._tutucular(self.kok_of(out[-1]['dugum'][0]), self.yer[out[-1]['dugum'][0]])
            if ts:
                out[-1]['tutucular'] = ts
        return out

    def saha_kablolari(self, moduller):
        """Sahibi bu modüllerden biri olan, henüz yatırılmamış saha kabloları: kanaldakiler bir alt adım, kısalar bir alt adım."""
        ks = [k for k, d in KAB.items() if d['sinif'] == 'saha' and d['sahip'] in moduller and d['dugum'][0] not in self.yer]
        kan = [k for k in ks if KAB[k]['kanalda']]
        kisa = [k for k in ks if not KAB[k]['kanalda']]
        if kan:
            self.kablo(kan, ad='%s: kanala yatır, uçları park klipsine' % ', '.join(kan))
        if kisa:
            self.kablo(kisa, ad='%s: klipsle, uçları park klipsine' % ', '.join(kisa))
        return ks

    # ---- modül: tek parça taşınır, oturur; sonra vidalar, sonra kablolar ve fişler ----
    def tasi(self, m, hedef, yon, ad=None, tasima=None, yakin=None, yolda=False):
        agac = [x for x in MOD if self.kok(x) == self.kok(m)]
        ns = sorted(n for n, y in self.yer.items() if y in agac)
        self.ust[m] = hedef
        it = dict(ad=ad or '%s: yerine oturt' % MOD[m]['ad'], tur='tasi', modul=m, hedef=hedef, dugum=ns, yon=list(yon))
        if tasima:
            it['tasima'] = list(tasima)
        kok = self.kok(hedef)
        ts = self._tutucular(kok, m)
        kor = []
        for f in KOR:                                   # kör geçme fiş: iki yarısı bu oturmayla buluşuyor mu?
            pa, pb = f['a'].get('parca'), f['b'].get('parca')
            if pa in self.yer and pb in self.yer and self.kok_of(pa) == self.kok_of(pb) == kok and (pa in ns) != (pb in ns):
                p = next((c for c in (f['a'].get('nokta'), f['b'].get('nokta')) if not sifir(c)), None) or next((t['p'] for t in ts if t['tur'] == 'gecme'), None)
                kor.append(dict(ad=f['ad'], p=r3(p) if p else None, aile=f.get('aile'), pim=f.get('pim')))
        if kor:
            it['kor'] = kor
        if yakin:
            it['yakin'] = yakin
        if yolda:                                        # modül elde, yerinin hemen önündeyken takılan fişler (oturunca erişilmez); küme verilirse yalnız o kablolar
            ys = []
            for (k_ad, u), d in list(self.uc.items()):
                e = KAB[k_ad][u]
                if d == 'park' and (yolda is True or k_ad in yolda) and e['parca'] in ns and self.kok_of(KAB[k_ad]['dugum'][0]) == kok:
                    self.uc[(k_ad, u)] = 'takili'
                    ys.append(dict(kablo=k_ad, uc=u, dugum=e['dugum'], park=e['park'], p=e['p'], tur=e['tur']))
            if ys:
                it['yolda'] = ys
        self._ekle(it)
        pim = [t for t in ts if t['tur'] != 'vida']
        if pim:
            it['tutucular'] = pim                        # pim, geçme, menteşe, mıknatıs: oturmanın parçası, ayrı hareketi yok
        v = [t for t in ts if t['tur'] == 'vida']
        if v:
            self.vida(v)
        self.saha_kablolari(agac)
        self.fisler(kok)
        return it

    def dene(self, ad, isik=(), hareket=(), sure=3.2, modul=None):
        it = dict(ad=ad, tur='dene', sure=sure, modul=modul or self.a['sahne'][0])
        if isik:
            it['isik'] = list(isik)
        if hareket:
            it['hareket'] = list(hareket)
        return self._ekle(it)

    # ---- söküm ----
    def ac(self, ad, dugum, aci=None, kapat=False):
        """Menteşeli kapağı elle açar / kapatır: parça menteşe kaydının (tutucu tur 'mentese') ekseninde döner; açık pozda kalır."""
        dugum = [n for n in dugum if n in self.yer]
        m = next((t for t in TUT if t['tur'] == 'mentese' and (t['parca'] in dugum or t['karsi'] in dugum)), None)
        if not dugum or not m:
            if dugum:
                uyar('%s: menteşe kaydı yok, kapak açılamıyor' % ad)
            return None
        pv = next((t['pivot'] for t in TUT if t['tur'] == 'mentese' and t.get('pivot') and (t['parca'] in dugum or t['karsi'] in dugum)), None)
        if pv:                                           # model verir: sanal eksen, yön (+ dönüş = kapak açılır) ve açılma açısı
            it = dict(ad=ad, tur='ac', dugum=dugum, yon=[0, 0, 0], mentese=dict(p=pv['p'], eksen=pv['eksen'], aci=round(float(aci or pv['aci'] or 62), 1)))
            if kapat:
                it['kapat'] = True
            return self._ekle(it)
        aci = aci or 78
        ek = [-c for c in m['e']]
        kt = kutu_of(dugum)
        r = [(kt[0][i] + kt[1][i]) / 2 - m['p'][i] for i in range(3)]
        yukari = ek[0] * r[1] - ek[1] * r[0]              # (eksen × r).z: + ise pozitif açı kapağın ortasını kaldırır
        it = dict(ad=ad, tur='ac', dugum=dugum, yon=[0, 0, 0], mentese=dict(p=m['p'], eksen=r3(ek), aci=round(aci if yukari >= 0 else -aci, 1)))
        if kapat:
            it['kapat'] = True
        return self._ekle(it)

    def cikar(self, ad, dugum, yon, adet=None, ayna=False, grup=False):
        it = dict(ad=ad, tur='tasi' if grup else 'kur', ters=True, dugum=list(dugum), yon=list(yon))
        if adet and adet > 1:
            it['adet'] = adet
        if ayna:
            it['ayna'] = True
        return self._ekle(it)

    def fis_cek(self, k_ad, u, ad=None):
        e = KAB[k_ad][u]
        return self._ekle(dict(ad=ad or '%s fişini çek' % k_ad, tur='fis', ters=True, parca=e['parca'], dugum=e['dugum'],
                               uclar=[dict(kablo=k_ad, uc=u, dugum=e['dugum'], park=e['park'], p=e['p'])]))

    def vida_sok(self, ts, ad=None):
        return self.vida([{k: v for k, v in t.items() if k != 'asama'} for t in ts], ad=ad, ters=True)


U = Uretici()


def G(ad, pat, yon=(0, 0, 8), **kw):
    return dict(ad=ad, pat=[pat] if isinstance(pat, str) else list(pat), yon=yon, **kw)


def ozet_vida(alt):
    """Adımdaki vidaların sayımı: '4 adet M3 × 8 ve 2 adet M2,5 × 6 vida'."""
    say = {}
    for it in alt:
        for t in it.get('tutucular', []):
            if t['tur'] == 'vida':
                say[t['olcu']] = say.get(t['olcu'], 0) + 1
    return (tr_liste('%d adet %s' % (n, o) for o, n in say.items()) + ' vida') if say else ''


def gruplar_kur(gruplar, havuz, sahip=None, cift=False):
    for g in gruplar:
        ns = [n for n in coz(g['pat'], havuz) if n not in U.yer and n not in TUT_DUGUM]
        if not ns:
            continue
        kw = {k: v for k, v in g.items() if k not in ('ad', 'pat', 'yon')}
        if cift:
            kw.setdefault('ayna', True)
        U.kur(g['ad'], ns, g['yon'], sahip=sahip or g.get('sahip'), **{k: v for k, v in kw.items() if k != 'sahip'})


def kalan_kur(havuz, etiket, sahip=None, cift=False, yon=(0, 0, 6)):
    rest = [n for n in havuz if n not in U.yer and n not in TUT_DUGUM and n not in BUT_UST]      # bütünleşik parça taşıyıcısıyla gelir
    if rest:
        uyar('%s: elle sıralanmamış %d düğüm otomatik eklendi: %s' % (etiket, len(rest), ' '.join(rest)))
    byad = {}
    for n in rest:
        byad.setdefault(ad_of(n), []).append(n)
    for a2, ns in byad.items():
        U.kur(a2, ns, yon, sahip=sahip, ayna=cift, adet=len(ns) if len(ns) > 1 and not cift else None)


def ic_kablolar(ids, uc_park=False, haric=()):
    """Sahibi bu modüller olan, saha sınıfı olmayan kablolar: modülün parçası olarak, iki ucu takılı gelir."""
    ic = [k for k, d in KAB.items() if d['sahip'] in ids and d['sinif'] != 'saha' and d['dugum'][0] not in U.yer and k not in haric]
    if ic:
        U.kablo(ic, ad=KUYRUK[ic[0]] if len(ic) == 1 and ic[0] in KUYRUK else ('Modül içi kablo: %s' % ic[0]) if len(ic) == 1 else ('Modül içi kablolar: %s' % ', '.join(ic)) if len(ic) <= 5 else 'Modül içi %d kablo: karta tak, klipsle' % len(ic), uc_park=uc_park)
        U.fisler()
    return ic


def tezgah(ids, gruplar, kalan=True, kablolar=True):
    """Modülün (ya da L / R çiftinin) parçalarını tezgâhta sırayla kurar. gruplar: elle yazılmış sıra; eşleşmeyenler 'kalan' ile eklenir."""
    havuz = [n for m in ids for n in MOD[m]['dugum'] if n not in KABLO_DUGUM]
    gruplar_kur(gruplar, havuz, cift=len(ids) > 1)
    if kalan:
        kalan_kur(havuz, '/'.join(ids), cift=len(ids) > 1)
    if kablolar:
        ic_kablolar(ids)


# ============================================================ İÇERİK ============================================================
# Elle yazılan kısım: sıra (mimari-tur3.md § 6), metinler, takılış yönleri. Vida sayıları ve fiş adları veriden gelir.
SASI = mod('SASI', True)[0]
ISK = mod('ISKELET', True)[0]
KAT = mod('KAT', True)[0]
ON = mod('ON', True)[0]
ARKA = mod('ARKA', True)[0]
YAN = mod('YAN', True)
YUZ = mod('YUZGEC', True)
HAVA = (mod('HAVA') or [None])[0]
BURUN = (mod('BURUN') or [None])[0]
KAPUT = (mod('KAPUT') or [None])[0]
ALT = (mod('ALT(-TABAN)?') or [None])[0]
GUVERTE = 'K-deck' if 'K-deck' in MOD and any(n == 'etiket_yuva' for n in MOD['K-deck']['dugum']) else None      # etiket yuvası tezgâhta takılır
CAMLI = [m for m, c in (('P-bumper_F', 'cam_mandal_on_L'), ('K-service_R', 'cam_mandal_arka_L')) if m in MOD and c in MOD[m]['dugum']]      # kamera camı ve mandalları tezgâhta takılır
PIL = (mod('PIL') or [None])[0]
PANELLER = [m for m in MOD if m.startswith('P-')]
KAPAKLAR = [m for m in MOD if m.startswith('K-')]
for _m, _d in MOD.items():
    _d['altlik'] = 'teker' if _m == SASI else 'kizak' if _m == ISK else 'duz'

# ---------------- 1. M-ŞASİ (tezgâh) ----------------
U.adim('m01', 'Şasi kitini kur',
       'Şasiyi tezgâhta, sehpanın üstünde, kitin kılavuzuna göre kur: plaka, üç diferansiyel, şaftlar, amortisör kuleleri, salıncaklar, taşıyıcılar ve amortisörler. Bu adımda elektronik yok.',
       (38, 32), 'tezgah', SASI, [('1:8 GT şasi kiti', 1), ('Amortisör ve diferansiyel yağı', 1)], ['Kitin alyan seti', 'Amortisör yağı'],
       dikkat='Diferansiyel ve amortisör yağlarını kitin önerdiği gibi doldur; sonradan sökmek zor.',
       kontrol='Dört salıncak serbestçe inip kalkıyor, orta şaft elle dönünce dört göbek de dönüyor.', part=['chassis'], altlik='sehpa')
tezgah([SASI], [
    G('Şasi plakası ve yan korumalar', ['^chassis_plate$', '^side_guards$'], (0, 0, 7), adet=2),
    G('Kızak somun plakaları: plakanın üstüne yapıştır', '^kizak_somun_', (0, 0, 7), adet=2),
    G('Ön, orta ve arka diferansiyel', ['^diff_front$', '^center_diff$', '^dif_logo$', '^diff_rear$'], (0, 0, 9), adet=3),
    G('Orta şaftlar', '^center_shafts$', (0, 0, 7)),
    G('Şasi kablo yolu (tek parça) ve kablo eyerleri: plakaya ve yan korumaya epoksile (üstü sonra kapanır)', ['^sasi_kablo_yolu$', '^klips_sasi_'], (0, 0, 3), eksen=3),
    G('Amortisör kuleleri', '^shock_tower_[FR]$', (0, 0, 10), adet=2),
    G('Alt salıncaklar', '^arm_', (9, 0, 0), ayna=True, adet=4, hareket='kay'),
    G('Taşıyıcılar ve mafsallar', ['^upright_', '^knuckle_'], (11, 0, 0), ayna=True, adet=6, hareket='kay'),
    G('Kardan milleri', '^dogbone_', (7, 0, 0), ayna=True, adet=4, hareket='kay'),
    G('Üst bağlantı çubukları', '^ulink_', (6, 0, 6), ayna=True, adet=4, hareket='kay'),
    G('Amortisörler (gövde, mil, yay)', ['^shockb_', '^shockr_', '^spring_'], (5, 0, 9), ayna=True, adet=4, hareket='kay'),
], kalan=False, kablolar=False)

U.adim('m02', 'Direksiyon, motor, direkler ve tekerler',
       'Şasiyi iki 10 cm kızağa al: burun dayamasının iki vidası alttan sıkılır. Direksiyon servosunu ve motoru yuvalarına vidala, rot kollarını tak. Dört iskelet direğini şasiye vidala: iskelet bunlara oturacak. Tekerleri tak; şasi artık kızaklardan inip kendi tekerlerinde durur.',
       (32, 28), 'tezgah', SASI, [('Direksiyon servosu 20–25 kg·cm', 1), ('4074 fırçasız motor', 1), ('İskelet direği (pirinç M3 insertli)', 4), ('100 mm GT teker', 4)],
       ['2 mm alyan', '2,5 mm alyan', '17 mm bijon anahtarı'], dikkat='Servo kolunu şimdi takma: Pi hazır olunca servoyu ortalayıp kolu düz takacaksın.',
       kontrol='Tekerler serbest dönüyor; dört direğin tepesi aynı yükseklikte (cetvelle bak).', part=['servo', 'motor', 'wheels'], altlik='kizak')
tezgah([SASI], [
    G('Direksiyon servosu ve rafı', '^steering$', (0, 0, 8)),
    G('Rot kolları', '^tierod_', (6, 0, 3), ayna=True, adet=2, hareket='kay'),
    G('4074 fırçasız motor; kırmızı bant kanatsız arka ucunda, kanatların üstünde değil', '^motor_(?!karti)', (-.8, 0, 10)),
    G('Şasi ön tamponu', '^bumper_front$', (0, -8, 0), hareket='kay'),
    G('Burun dayaması: arka ucu ön diferansiyele yaslanır; iki havşa vida alttan', '^burun_dayama$', (0, 0, 8)),
    G('İskelet direkleri', '^body_post_', (0, 0, 11), adet=4),
    G('Tekerler: 17 mm bijonla sık', '^wheel_', (13, 0, 0), ayna=True, adet=4, hareket='teker'),
], kalan=False, kablolar=False)

_sk = [k for k, d in KAB.items() if d['sahip'] == SASI]
U.adim('m03', 'Güç kartı, ESC ve şasi kabloları',
       'Pil tablasını, ESC’yi ve hall sensörünü yerlerine vidala. Güç kartını braketine, braketi şasiye vidala: kart pil, ESC ve motorun arasında durur, X0’ın şasi yarısı üstünde yukarı bakar. Motor kartını braketin sol duvarına üç vidayla bağla: ESC, hız ve sıcaklık kabloları ona gelir. Şasi kanalını tak, kabloları kanala yatır ve iki ucunu da tak: bu kabloların hepsi şaside başlar, şaside biter.',
       (62, 40), 'tezgah', SASI, [('GÜÇ KARTI (XT60 giriş, MOSFET anahtar, INA226, sigortalar, X0 şasi yarısı)', 1), ('Motor kartı (ESC, hız ve sıcaklık)', 1), ('ESC 150 A', 1), ('Pil tablası', 1), ('Hall sensörü', 1), ('60 A sigorta kapağı (PC baskı)', 1), ('Şasi kablosu', len(_sk) or 8)],
       ['2 mm alyan', 'Lehim havyası'], dikkat='Pil en son takılır; şimdi pil yok. X0’ın iki kılavuz pimi dik olmalı; üstüne kablo bırakma: iskelet inerken buraya oturacak. 60 A sigortanın kapağını takmadan pil bağlama.',
       kontrol='Orta şaftı elle bir tur çevir: mıknatıslar hall sensörüne değmiyor, arada 1–2 mm var. Her şasi kablosunun iki ucu takılı; boşta bekleyen yalnız pile gidecek uçlar ve onlar klipsinde. X0 soketinin üstü açık.', part=['switch', 'esc', 'ina', 'nav'], altlik='teker')
tezgah([SASI], [
    G('Pil tablası', '^battery_tray$', (0, 0, 8)),
    G('ESC', ['^esc$', '^esc_uclar$'], (0, 0, 9)),
    G('Hall sensörü', '^hall_sensor$', (0, 0, 6)),
    G('Motor sıcaklık ucu: motorun arka kapak vidasının altına', '^ntc_motor$', (3, 2, 1), hareket='kay'),
    G('ESC sıcaklık ucu: ESC’nin üstüne', '^ntc_esc$', (0, 0, 5)),
    G('Güç kartı braketi', ['^guc_braket$', '^vida_gucb_'], (0, 0, 8)),
    G('Motor bölge kartı: braketin sol duvarındaki üç dikmeye, fişleri dışa bakar', ['^motor_karti$', '^vida_motork_'], (6, 0, 0), eksen=3),
    G('Güç kartı ve X0 şasi yarısı', ['^guc_karti$', '^x0_sasi$', '^vida_guc_'], (0, 0, 9)),
    G('60 A sigorta kapağı: arka iki tırnağı kart kenarına geçir, sol kenarı bastır', '^kapak_f0$', (0, 0, 5)),
    G('Şasi kablo kanalı', ['^sasi_kanal$', '^vida_sasikanal_'], (0, 0, 6)),
    G('Kablo klipsleri', '^klips_', (0, 0, 3), eksen=3),
], kalan=True, kablolar=False)
for k in _sk:
    U.kablo([k], ad=('%s: diferansiyelin üst plakasına epoksiyle yapıştır, iki ucunu tak' if k == 'J_HALL' else '%s: sıcaklık ucunun kendi teli, motor bölge kartına takılır' if k in NTC else '%s: kanala yatır, iki ucunu tak') % k)
U.fisler()

# ---------------- 2. M-İSKELET (tezgâh, iki kızak) ----------------
PARK_N = sum(n.startswith('park_klips_') for n in DUGUM)
U.adim('m04', 'İskeleti kızakta kur',
       'İki yüksek kızağı (≈ 10 cm) tezgâha koy: iskeletin altı boşta kalır, el buradan girer. Boyuna kiriş her yanda üç düz karbon borudur (ön 75, orta 173, arka 136 mm); kırılma T1 ve T2 düğümlerinin içindedir. Önce orta iki boruya arkadan T2’yi, önden T1’i sür. Sonra arka boruları T2’ye, ön boruları T1’e it. T3’ü ve kuyruk ayaklarını arkadan, burun beşikli T0’ı önden geçir. Çemberler, menteşe yanakları ve boru kulakları altı açık eyerle borulara üstten oturur. Hepsini önce kuru kur, sonra epoksile. M3 pirinç insertleri havyayla bas; kablo kanalının gövdesini ve park klipslerini tak. Kanalın kapağı şimdi takılmaz: kablolar yatınca kapanır.',
       (36, 30), 'tezgah', ISK, [('Ø6 × 4 mm karbon boru: 75, 173 ve 136 mm’den ikişer', 6), ('Düğüm, çember, eşik rayı, kulak (PETG baskı)', 1), ('M3 pirinç insert', 1), ('Kablo kanalı gövdesi', 1), ('Park klipsi', PARK_N), ('Kızak (10 cm)', 2)],
       ['Lehim havyası (insert ucu)', '2 mm alyan', 'Epoksi (boru kovanları)', 'Gönye'],
       dikkat='Boruları yapıştırmadan önce iskeleti şasinin dört direğine oturtup hizala, sonra kızağa geri al: epoksi iskeleti şasinin ölçüsünde dondurur.',
       kontrol='İskelet kızakta sallanmıyor; dört direk kovanı aynı düzlemde. İnsertler yüzeyle bir; her kulağın üstünde modülünün adı yazıyor.', part=['frame'], altlik='kizak')
tezgah([ISK], [
    # Kırık boyuna kiriş: tek boru kovanlardan geçemez. Her parça kendi borusunun ekseninde gelir (iskelet_olcu.LON eğimleri).
    G('Orta borular kızağa', '^frame_tubes$', (0, 0, 8)),
    G('T2 omurga düğümü: orta borulara arkadan sür', '^frame_nodes_T2$', (0, 8, 0.416), hareket='kay'),
    G('T1 düğümü: orta borulara önden sür', '^frame_nodes$', (0, -8, -0.416), hareket='kay'),
    G('Arka borular: T2’ye arkadan it', '^frame_tubes_arka$', (0, 14, -1.019), hareket='kay'),
    G('Ön borular: T1’e önden it', '^frame_tubes_on$', (0, -14, 0.093), hareket='kay'),
    G('T3 düğümü: arka borulara arkadan sür', '^frame_nodes_T3$', (0, 8, -0.582), hareket='kay'),
    G('Kuyruk ayakları: boru uçlarına sür', '^frame_nodes_K$', (0, 8, -0.582), hareket='kay'),
    G('T0 burun düğümü ve burun beşiği: ön borulara önden sür', '^frame_nodes_T0$', (0, -8, 0.053), hareket='kay'),
    G('Ek sıra örgüsü: iki yanda ana borulara üstten oturt, epoksile', '^frame_sira$', (0, 0, 8)),
    G('Çemberler ve eşik rayları: borulara üstten oturt, epoksile', '^frame_hoops$', (0, 0, 8)),
    G('Mıknatıs dayamaları ve boru kulakları: borulara üstten geçir, epoksile', ['^frame_dayama$', '^frame_kulak_'], (0, 0, 5)),
    G('Ek yan borular: arka çemberden, kat askısından ve örgüden geçirip ön çembere kadar arkadan it, epoksile', '^frame_tubes_sira$', (0, 20, 0), hareket='kay'),
    G('Pirinç insertler (havyayla)', '^insert_', (0, 0, 4)),
    G('İskelet vidaları', '^vida_iskelet_', (0, 0, 4)),
    G('Kablo kanalı gövdesi (kapağı kablolar yatınca kapanacak)', ['^kanal_govde$', '^vida_kanal_'], (0, 0, 5), eksen=5),
    G('Sağ üst kablo kanalı: üç kolu sağ karbon boruya alttan epoksile', '^kanal_sag_ust$', (0, 0, -4)),
    G('Park klipsleri: her fişin bekleyeceği yere', '^park_klips_', (0, 0, 3), eksen=3, adet=PARK_N),
    G('Kablo klipsleri', '^klips_', (0, 0, 3), eksen=3),
], kalan=False, kablolar=False)
ic_kablolar([ISK], haric=('X10',))                       # X10 acil durdurma düğmesine lehimli gelir (m16)
kalan_kur([n for n in MOD[ISK]['dugum'] if n not in KABLO_DUGUM and not re.match('^(kanal_kapak|estop_|vida_estop_)', n)], ISK)

# ---------------- 3. M-KAT ----------------
SERIT = 'pi_serit' in DUGUM                              # Pi şeridi (olağan kurulum) ya da eski üç kablo
KAMERA_ALT = 'kamera_modulu' in DUGUM                    # kamera takımı kat levhasının altında: fişleri levhadan ÖNCE takılır
U.adim('m05', 'Elektronik katı: Pi 5 ve ana kart',
       ('Kat levhasını altlığa koy. Önce altındaki kamera takımını kur ve kablolarını tak: iskelet takılınca bu fişlere ulaşmak zorlaşır. ' if KAMERA_ALT else 'Kat levhasını altlığa koy. ') + 'Pi 5’i dört aralayıcıya, ana kartı Pi’nin yanına vidala: ana kart ESP32-S3 taşıyıcısıdır (GPS, IMU, direksiyon ve ESC çıkışı, CAN). ' + ('Pi şeridini iki ara parçayla Pi’nin 40 pinli başlığına oturt, K_BEYIN kablosuyla ana karta bağla: Pi’nin 5 V’u ve seri hattı bu tek kablodan geçer.' if SERIT else 'İkisini kısa USB kablosuyla ve 5 V kablosuyla bağla.') + ' GNSS antenini tak. Kamera modülünü ve yuva kartını kat levhasının altındaki dikmelere alttan vidala, K_KAM sağdaki kanala oturunca kapağını kapat, K_ETH ağ kablosunu Pi’ye tak. Ön ve sol kameranın kablolarını (K_ON, K_SOL) penceresinden yuva kartına şimdi tak: kat iskelete girince üstlerinden boru geçer. X0’ın gövde yarısı ana kartın altındadır: aşağı bakar. Üstüne sarı söküm kolu gelir: gövdeyi ileride tek elle ayıran parça budur.',
       (150, 46), 'tezgah', KAT, [('Kat levhası', 1), ('Alt ön bölme (PETG, 3 baskı)', 1), ('Raspberry Pi 5 + soğutucu', 1), ('ANA KART (ESP32-S3 taşıyıcısı: güç dağıtımı, CAN, PWM, IMU, GNSS)', 1), ('GNSS anteni', 1), ('Kamera modülü (küçük Linux kartı, aday), fiş ve besleme kartı, yuva kartı', 1), ('K_KAM kablosu, metal uçtan metal uca 134 mm (−0/+2 mm): iki kart arasında düz gider, boşluk alacak yeri yok', 1), ('K_ETH kablosu', 1), ('Kamera kablosu: K_ON, K_SOL, K_SAG, K_ARKA', 4), *([('Pi şeridi (5 V düşürücü + seri hat)', 1), ('K_BEYIN kablosu', 1), ('M2,5 ara parça 16 mm', 2)] if SERIT else [('USB kablosu (Pi ↔ ana kart)', 1)]), ('M2,5 aralayıcı', 4), ('X0 söküm kolu, 2 yatak, 2 itici (PETG baskı)', 1), ('Çelik mil Ø4 × 12 mm', 2)],
       ['1,5 mm alyan', '2 mm alyan'], dikkat='microSD’yi Pi’yi vidalamadan önce yerleştir. ' + ('Pi’nin 5 V’u şeritten gelir: USB-C güç girişine kablo ya da adaptör takma. Seri veri için önce ESP32 modülündeki R7 sökülür ve Pi’nin yazılımı hazır olur; o güne kadar veri için eski K_USB kablosu takılabilir.' if SERIT else 'Pi’nin 5 V’u ana karttan gelir: USB-C güç girişine ayrıca adaptör takma.') + ' Söküm kolunun iki vidası M3x10’dur, kartın öbür dört vidası M3x6.',
       kontrol='Pi ve ana kart katta yan yana, vidaları sıkı; ' + ('K_BEYIN iki ucunda da çıtladı, anten kablosu takılı.' if SERIT else 'USB ve anten kabloları klipsli.') + ' Söküm kolunu kaldır: iki itici birlikte 10 mm iner. Bırakınca kol çıtçıtına oturur.', part=['deck', 'pi', 'power', 'canbus'])
if KAMERA_ALT:                                           # kamera kabloları burada, iskelet, alt ön bölme ve kanal kapağı yokken takılır: kat asılınca üstlerini boru ve kat levhası kapatır
    tezgah([KAT], [
        G('Kat levhası', '^deck_plate$', (0, 0, 6)),
        G('Kamera modülü: kat levhasının altındaki dört dikmeye, alttan vidala', ['^kamera_modulu$', '^vida_kamk_[1-4]$'], (0, 0, -6)),
        G('Kamera fiş kartı: modülün pin başlığına alttan bastır. Elle kuruyorsan üç kablosunu kart elindeyken tak', '^kamera_fis_karti$', (0, 0, -5)),
        G('Kamera yuva kartı: sağ önde, kat levhasının altındaki iki dikmeye; ön ve sol kameranın yuvaları pencereden yukarı bakar', ['^kamera_yuva_karti$', '^vida_kamk_[56]$'], (0, 0, -5)),
    ], kalan=False, kablolar=False)
    U.kablo([k for k in ('K_ARKA', 'K_SAG', 'K_KAM') if k in KAB], tezgahta=True, ad='K_ARKA, K_SAG ve K_KAM: fiş kartına tak, K_KAM’ı kanala yatırıp yuva kartına bağla; K_ARKA ve K_SAG’ın boş ucunu kata bantla')
tezgah([KAT], [
    G('Kat levhası', '^deck_plate$', (0, 0, 6)),
    G('Alt ön bölme: iki yanını epoksile, kat levhasının altına tut; iki ön askı vidası (M3x10) iskelette kulaklarından geçip sıkıştırır. Motor ve ESC sıcaklık sensörü çalışmıyorsa bölmeyi takma', '^on_bolme', (0, 0, -6)),
    G('Pi aralayıcıları', '^pi_ayak$', (0, 0, 5)),
    G('Raspberry Pi 5: kablo eyerlerinin altından, arkadan sür; sağ arka deliğin altına 2 mm M2,5 pul koy', ['^pi5$', '^vida_pi_'], (0, 8, 0), hareket='kay'),
    G('ANA KART (ESP32-S3 taşıyıcısı)', ['^ana_kart$', '^vida_ana_'], (0, 0, 9)),
    G('X0 söküm kolu: iticileri ana karttaki iki deliğe bırak, kolu millerle yataklara tak (kırmızı tutamak acil durdurma değildir, pil takılıyken çekilmez); hepsini birlikte iki M3x10 ile X0’ın iki yanındaki direklere vidala', ['^sokum_', '^vida_sokum_'], (0, 0, 9)),
    G('X0 gövde yarısı (ana kartın altında)', '^x0_kat$', (0, 0, -6)),
    G('GNSS modülü ve anteni', ['^gnss_modul$', '^gnss_anten$'], (0, 0, 6)),
    *([G('Sağ kablo kanalının kapağı: K_KAM kanala yatınca alttan geçir', '^kanal_sag_kapak$', (0, 0, -4))]
      if KAMERA_ALT else [G('Kamera kartı: Pi’nin sağ önünde dört M2 x 7 ara parçaya, fişleri yukarı bakar', ['^kamera_karti$', '^vida_kamk_'], (0, 0, 6))]),
    G('Hoparlör ve ses amfisi: hoparlörü dört M2 x 11 dikmeye koni yukarı vidala; amfinin altı telini Pi şeridinden çıkan pim uçlarına lehimle', ['^speaker_', '^ses_modul$', '^vida_hoparlor_', '^vida_ses_'], (0, 0, 6), adet=2),
    *([G('Pi şeridi: iki ara parçayla Pi’nin 40 pinli başlığına, üstten düz bastır', ['^pi_serit$', '^vida_serit_'], (0, 0, 6))] if SERIT else [G('Pi 5 V kablosu (ana karttan)', '^pi_5v$', (0, 0, 5))]),
    G('Kablo klipsleri', '^klips_', (0, 0, 3), eksen=3),
])
if KAMERA_ALT:
    U.kablo([k for k in ('K_ON', 'K_SOL') if k in KAB], tezgahta=True, ad='K_ON ve K_SOL: pencereden yuva kartına üstten tak, boş uçlarını kata bantla. Takarken kartı alttan parmakla destekle, yoksa kat levhası çatlayabilir')
U.dene('Tezgâh güç kaynağıyla (12 V, 1 A sınır) besle: Pi açılır, ana kartın (ESP32) durum LED’i yeşil yanar')

# ---------------- 4. M-ÖN ----------------
U.adim('m06', 'Ön modül: V bandı, kamera, park sensörleri',
       'Ön taşıyıcıyı altlığa koy. LED şeridini ve difüzörleri taşıyıcının oluğuna yapıştır; kamerayı braketine dört M2 ile bağlayıp arkadan perdedeki ağza sok, IR tabancasını ve dört park sensörünü yuvalarına tak. ZONE_F kartını perdenin üstündeki dört direğe vidala; kısa kabloları kartın altına, kenardan tak ve klipsle.',
       (28, 28), 'tezgah', ON, [('Ön taşıyıcı (PETG baskı)', 1), ('V bandı + hava girişi LED’i', 1), ('USB kamera (25 × 25 mm, delik 21 mm) ve braketi', 1), ('IR tabancası', 1), ('Park sensörü F1–F4', 4), ('ZONE_F kartı', 1)],
       ['1,5 mm alyan', '2 mm alyan', 'Çift taraflı bant (LED)'], dikkat='Park sensörlerinin yüzü taşıyıcının ön yüzünden 0,5 mm içeride kalmalı: panel sonra önüne gelecek.',
       kontrol='Modülü elinde çevir: hiçbir kablo 8 cm’den uzun sarkmıyor, hepsi klipsli.', part=['leds', 'cam', 'irgun', 'sonar', 'ledctl'])
tezgah([ON], [
    G('Ön taşıyıcı', '^carrier_front$', (0, 0, 6)),
    G('LED şeridi (V bandı + hava girişi)', '^cob_front$', (0, -5, 0), hareket='kay'),
    G('V bandı ve hava girişi difüzörleri', ['^led_v$', '^led_intake$'], (0, -6, 0), hareket='kay', adet=2),
    G('Ön kamera, braketiyle: arkadan', ['^camera_front$', '^kam_braket_on$', '^vida_kamon_', '^ir_alici_on$'], (0, 6, 0.55), hareket='kay'),
    G('IR tabancası: yuvasına alttan', ['^ir_gun$', '^ir_rx_F$'], (0, 0, -5)),
    G('Park sensörleri F1–F4', '^park_F', (0, -6, 0), hareket='kay', adet=4),
    G('Ön zemin sensörü: merceği aşağı ve öne baksın; önüne cam, plastik ya da bant koyma', ['^zemin_on$', '^vida_zemin_on_'], (0, 0, -5)),
    G('Burun kalkanı (opsiyon)', '^shield_', (0, 5, 3)),
    G('ZONE_F kartı (burun panelinin üç dikmesi takılı): dört direğin üstüne indir', ['^zone_F$', '^burun_dikme$', '^vida_zonef_'], (0, 0, 6)),
    G('Kablo klipsleri', '^klips_', (0, 0, 3), eksen=3),
])
U.dene('Tezgâh güç kaynağı + CAN deneme kablosu: V bandı ve hava girişi beyaz yanar', isik=['v', 'intake'], hareket=hrk('shield'))

# ---------------- 5. M-ARKA ----------------
U.adim('m07', 'Arka modül: stop bandı, park kamerası, şarj portu',
       'Arka taşıyıcıyı altlığa koy. Stop bandının LED şeridini ve difüzörünü tak; park kamerasını ve dört park sensörünü yuvalarına vidala. Manyetik şarj portunu, port kartını ve ışık çerçevesini taşıyıcının tepesine, ZONE_R kartını arkasına vidala; kısa kabloları karta tak. Port çerçevesinin üç telini stop bandına lehimle: 5 V ve GND bandın ortadaki kesim pedine, veri bandın sağ ucundaki DOUT’a; lehimleri makaronla.',
       (150, 28), 'tezgah', ARKA, [('Arka taşıyıcı (PETG baskı)', 1), ('Stop bandı LED’i', 1), ('USB kamera (25 × 25 mm, delik 21 mm) ve braketi', 1), ('Park sensörü R1–R4', 4), ('Manyetik şarj portu, port kartı, ışık çerçevesi', 1), ('ZONE_R kartı', 1), ('Kit anahtarı yuvası (PETG baskı)', 1), ('14 mm manyetik anahtar', 2), ('28 AWG tel, 3 renk, 10 cm', 3)],
       ['1,5 mm alyan', '2 mm alyan', 'Çift taraflı bant (LED)', 'Lehim havyası', 'İki bileşenli epoksi', 'Yumuşak silikon', 'Makaron'], dikkat='Kit anahtarının camı kırılgandır: bacağı pensle tutup öbür yanından bük, oluğa bastırma. Şarj portunun akım ve denge hatları port kartındaki sigortalardan geçer (şarj +, B1, B2): sigortaları şimdi tak.',
       kontrol='Şarj portunun yüzü yukarı bakıyor, temasları temiz. Kablolar klipsli.', part=['leds', 'rearcam', 'sonar', 'pdcharge', 'ledctl'])
tezgah([ARKA], [
    G('Arka taşıyıcı', '^carrier_rear$', (0, 0, 6)),
    G('Stop bandı LED şeridi', '^cob_rear$', (0, 5, 0), hareket='kay'),
    G('Stop bandı difüzörü', '^led_tail$', (0, 6, 0), hareket='kay'),
    G('Park kamerası, braketiyle', ['^camera_rear$', '^kam_braket_arka$', '^ir_rx_B$', '^ir_alici_arka$', '^vida_kamarka_'], (0, 5, -5), hareket='kay'),
    G('Park sensörleri R1–R4', '^park_R', (0, 6, 0), hareket='kay', adet=4),
    G('Arka zemin sensörü: merceği aşağı ve arkaya baksın; önünü kapatma', ['^zemin_arka$', '^vida_zemin_arka_'], (3, 0, -4)),
    G('Hava freni servosu (opsiyon)', '^airbrake_', (0, 0, 6)),
    G('Manyetik şarj portu, port kartı ve ışık çerçevesi', ['^charge_port$', '^port_karti$', '^sarj_halka$', '^vida_port_'], (0, 0, 7), adet=3),
    G('Çıkış havası sensörü (opsiyon)', '^sensor_T_cikis$', (0, 0, 5)),
    G('ZONE_R kartı', ['^zone_R$', '^vida_zoner_'], (0, -6, 0), hareket='kay'),
    G('Kit anahtarı yuvası: köprüyü üç tampon kolunun altına epoksiyle yapıştır; tırnaklar orta ve sol kola yandan dayanır, dayama pim göbeğinin önüne gelir', '^kit_yuva$', (0, 0, -5)),
    G('Kit anahtarı A (solda): oluğa dış ucundan sür, yumuşak silikonla sabitle; bacağı cama 3 mm’den yakın bükme', '^kit_anahtar_A$', (4, 0, 0)),
    G('Kit anahtarı B (sağda): oluğa dış ucundan sür, yumuşak silikonla sabitle', '^kit_anahtar_B$', (-4, 0, 0)),
    G('Kit teli: R_KIT pedlerine (toprak, A, B) lehimle, alt rayın altından köprünün ön yüzüne; toprak iki anahtarın iç ucuna, A ve B dış uçlara', '^kit_tel$', (0, -3, 0)),
    G('Kablo klipsleri', '^klips_', (0, 0, 3), eksen=3),
])
U.dene('Tezgâh güç kaynağıyla: stop bandı kırmızı yanar, port çerçevesi beyaz', isik=['tail'])

# ---------------- 6. Yüzgeç takımı L / R: tezgâhta kurulur, panellerden SONRA dıştan takılır ----------------
KANAT = mod('KANAT')
U.adim('m08', 'Yüzgeç takımları (sol ve sağ)',
       'İki yüzgeç aynı sırayla, ayna gibi kurulur ve araca en son, panellerin üstünden takılır. Kaideyi altlığa koy, çekirdeği arkasına diz. Bıçağı üstten indir: kaidenin dili bıçağın içindeki iki göbeğin arasına girer. Çelik mili bıçağın iç yanındaki delikten sür; dil ve göbekler hizalıysa elle girer, dışarıdan görünmez. Ucuna bir damla yapıştırıcı koy, dile bulaştırma. Yüzgeç sabittir: bıçağın içindeki pabuç çekirdeğin yarığına oturur; kilit vidasını (M2 × 6) takımın altından, çekirdeğin tabanındaki delikten pabuca sık. Kaide ve bıçak LED’lerini yapıştır; uçlarını çekirdeğin altındaki X4 kuyruk fişine lehimle. Ayrı kart yok: LED’ler doğrudan ZONE_R’den sürülür.',
       (120, 30), 'tezgah', KANAT or YUZ, [('Kaide', 2), ('Çekirdek', 2), ('Yüzgeç bıçağı', 2), ('Çelik mil, 1,2 mm', 2), ('Kaide ve bıçak LED’i', 4), ('X4 kuyruk fişi (6 pim)', 2)],
       ['1,5 mm alyan', 'İnce uçlu pense', 'Lehim havyası'], dikkat='Kilit vidasını sıkmadan önce iki bıçağın aynı açıda durduğuna bak. Kaidenin önündeki tek havşa deliği boş kalır: yüzgeç araca bu vidayla bağlanacak; arka uçtaki mıknatısın kutbunu yapıştırmadan önce paneldeki karşısıyla dene.',
       kontrol='Bıçak çekirdeğe kilitli, elle oynatınca boşluk yok; kuyruk fişi çekirdeğin altında, LED telleri bıçakla kaide arasında sıkışmadı.', part=['leds'])
tezgah(KANAT or YUZ, [
    G('Kaide', '^finbase_', (0, 0, 6)),
    G('Kaide LED’i', '^led_finbase_', (0, 0, 5)),
    G('Çekirdek ve X4 kuyruk fişi', ['^fincore_', '^fin_fis_'], (0, 0, 6)),
    G('Yüzgeç bıçağı, pimi ve bıçak LED’i', ['^fin_[LR]$', '^finpin_', '^led_fin_[LR]$'], (0, 0, 7)),
    G('Mil: bıçağın iç yanındaki delikten sür', '^finaxle_', (0, 0, 3), eksen=5),
    G('Yüzgeç servosu (opsiyon)', '^fin_servo_', (0, -5, 0), hareket='kay'),
    G('Servo kolu ve itme çubuğu (opsiyon)', ['^fin_horn_', '^fin_rod_'], (0, -4, 3)),
])
U.dene('Tezgâh güç kaynağı + X4 deneme kablosu: kaide ve bıçak LED’leri kırmızı yanar', isik=['fin'], hareket=hrk('fin'))

# ---------------- 7. M-YAN L / R ----------------
U.adim('m09', 'Yan modüller (sol ve sağ)',
       'İki yan modül ayna gibi kurulur. Yan rayı altlığa koy; LED taşıyıcısını ve şeridini, solungaç ve eşik difüzörlerini ve iki yan park sensörünü raya tak. Yan kartı rayın arkasına vidala, kabloları ona topla. Yan ayna isteniyorsa kamerayı taşıyıcının ön ucundaki yuvaya içeriden koy, merceği dışarı baksın; kapağını iki M2 vidayla kapat. Kamera sonradan yalnız yan panel sökülerek değişir, burada sına.',
       (70, 30), 'tezgah', YAN, [('Yan ray (PETG baskı)', 2), ('Solungaç + eşik LED’i', 4), ('Yan park sensörü', 4), ('Yan kart', 2)],
       ['1,5 mm alyan', 'Çift taraflı bant (LED)'], dikkat='Sol ve sağ rayın X3 fişi farklı anahtarlıdır (L / R): yanlış tarafa takılmaz, zorlama.',
       kontrol='Rayın arkasında tek kart var; LED ve sensör kabloları ona toplanıyor.', part=['leds', 'sonar'])
tezgah(YAN, [
    G('Yan ray', '^side_rail_', (0, 0, 6)),
    G('LED taşıyıcısı ve şeridi', ['^carrier_side_', '^yan_yuva_', '^cob_side_'], (6, 0, 0), hareket='kay'),
    G('Solungaç ve eşik difüzörleri', ['^led_gill_', '^led_sill_'], (6, 0, 0), hareket='kay'),
    G('Yan park sensörleri', '^park_S', (6, 0, 0), hareket='kay'),
    G('Yan kart', '^yan_karti_', (-5, 0, 0), hareket='kay'),
    G('Yan kamera: içeriden, merceği dışarı bakar', '^yan_kamera_', (-3, 0, 0), eksen=3),
    G('Yan kamera kapağı', '^yan_kapak_', (-3, 0, 0), eksen=3),
    G('Kablo klipsleri', '^klips_', (0, 0, 3), eksen=3),
])
U.dene('Tezgâh güç kaynağıyla: solungaçlar beyaz, eşikler kırmızı yanar', isik=['gill', 'sill'])

# ---------------- 8. M-HAVA, burun paneli, kaput ----------------
_kucuk = [m for m in (HAVA, BURUN, KAPUT, GUVERTE) if m] + CAMLI
if _kucuk:
    U.adim('m10', 'Hava modülü, burun paneli, kaput, güverte ve kamera camları',
           'Küçük modüller, tezgâhta yan yana. Hava modülü: fanı gövdesine, gövdeyi köprü kanalına vidala, filtre kasetini sür. Fanın kendi teli ana karta kadar gider, arada kart yok: hazır fişini kes, teli ön perdenin deliğinden geçir, yarıklı tıpayı telin üstüne tak ve pencereye bastır. Uçları 7’li fişe sırasıyla tak: kırmızı 1, siyah 2, sarı 4. Siyah teli toprağa bağlama. Burun paneli: ana düğmeyi, teşhis ekranını ve USB-C soketini taşıyan kartı panele arkadan vidala. Kaput: LED şeridini ve difüzörleri orta kaput kabuğunun içine yapıştır. X7 kablosunu şeridin ucuna lehimle: iki 5 V teli birlikte artıya, iki toprak teli birlikte eksiye, veri teli 330 Ω üzerinden. 220 µF ve 100 nF aynı uçta, hepsi makaron içinde. Kabloyu kaputun içindeki klipslere bastır. Güverte kapağı: takip etiketinin yuvasını iç yüze yapıştır, etiketi koy, kapağını iki vidayla kapat. Kamera camları: camı ön tamponun ve arka servis kapağının içindeki yatağa bırak (boyalı yüz içeri), iki mandalı camın üstüne çevir, vidaları yalnız mandal sıkışana kadar sık.',
           (40, 40), 'tezgah', _kucuk, [('50 mm fan + köprü kanalı', 1), ('Filtre kaseti', 1), ('Burun paneli + kartı (ana düğme, teşhis ekranı, USB-C)', 1), ('Orta kaput kabuğu + kaput LED’i + X7 kablosu', 1), ('Güverte kapağı', 1), ('Takip etiketi, yuvası ve kapağı', 1), ('Kamera koruma camı (1 mm polikarbonat)', 2), ('Kamera camı mandalı', 4)],
           ['1,5 mm alyan', '2 mm alyan', 'Çift taraflı bant (LED)'], dikkat='Fanın ok yönü kuyruğa bakar. X7’yi şeride lehimlemeden önce kablo kutusunda sına. Kablo silikon telli olmalı: PVC kablo menteşede birkaç yüz açılışta kırılır.',
           kontrol='Fan elle serbest dönüyor; burun panelinde düğme tıklıyor; kaput LED’i kabuğun yarıklarıyla hizalı.', part=['diag', 'leds', 'body'])
    if HAVA:
        _hv = [n for n in MOD[HAVA]['dugum'] if n not in KABLO_DUGUM]
        tezgah([HAVA], [G('Köprü kanalı', ['^kopru_kanali$', '^kanal_logo$'], (0, 0, 6)), G('Fan gövdesi ve fan', ['^fan_govdesi$', '^fan_emis$'], (0, 0, 7)), G('Filtre kaseti', '^filtre_', (0, -6, 0), hareket='kay'),
                        G('Ön perde, conta ve rakorlar', ['^on_perde$', '^hava_conta$', '^rakor_'], (0, -6, 0), hareket='kay'), G('Giriş havası sensörü (opsiyon)', '^sensor_T_giris$', (0, 0, 5))], kalan=False)
        gruplar_kur([G('Yarıklı tıpa: telin üstüne tak, pencereye bastır', '^hava_tipa$', (0, 5, 0), hareket='kay')], _hv)
        kalan_kur(_hv, HAVA)
    if BURUN:
        tezgah([BURUN], [G('Burun paneli', '^nose_panel$', (0, 0, 6)), G('Kart: ana düğme, teşhis ekranı, USB-C', ['^burun_karti$', '^nose_panel_port$'], (0, 0, -5))])
    if KAPUT:
        tezgah([KAPUT], [G('Orta kaput kabuğu ve menteşe dili', ['^body_hood$', '^hinge_tongue_hood$'], (0, 0, 6)), G('Kaput yarığı difüzörleri: yarıklara içten', '^led_hood$', (0, 0, -5)),
                         G('Kaput LED taşıyıcısı ve şeridi: difüzörlerin arkasına', ['^carrier_hood$', '^cob_hood$'], (0, 0, -5)), G('Kaput içi ışığı: artan 8 piksel, iç yüze yapıştır', '^isik_kaput_ic$', (0, 0, -5)), G('Şeridin ucu: 330 Ω, 220 µF ve 100 nF, makaron içinde', '^kaput_led_ucu$', (0, 0, -4))])
        U.dene('Kaput LED’ini tezgâh güç kaynağıyla yak: beş yarık beyaz', isik=['hood'], modul=KAPUT)
    if GUVERTE:
        tezgah([GUVERTE], [G('Güverte kapağı, menteşe dili ve mıknatıslar', ['^body_deck$', '^hinge_tongue_deck$', '^miknatis_deck$', '^vida_deck_'], (0, 0, 6)), G('Etiket yuvası: iç yüze yapıştır', '^etiket_yuva$', (0, 0, -5)),
                           G('Takip etiketi (eşlenmiş)', '^takip_etiketi$', (0, 0, -4)), G('Yuvanın kapağı', ['^etiket_kapak$', '^vida_etiket_'], (0, 0, -5))])

    for m in CAMLI:
        on = m == 'P-bumper_F'
        tezgah([m], [G('Ön tampon' if on else 'Arka servis kapağı', ['^body_', '^miknatis_', '^tampon_yumusak$', '^win_', '^vida_(bumper|service)_'], (0, 0, 6)),
                     G('%s kamera camı: içeriden yatağına' % ('Ön' if on else 'Arka'), '^cam_glass_', (0, 5 if on else -5, 0)),
                     G('Mandallar: camın üstüne çevir', ['^cam_mandal_', '^vida_cam_'], (0, 4 if on else -4, 0), adet=2)])

# ---------------- 9. M-KAT iskelete ----------------
U.adim('m11', 'Katı iskelete as',
       'İskelet kızakta. Katı iki elinle kızakların arasından, alttan kaldır; dört köşesini iskeletin askı kulaklarına denk getir ve {vida} ile as. Sonra kattan çıkan saha kablolarını kanala yatır; her ucu takılacağı yerin yanındaki park klipsine geçir. Ana karta giren uçları şimdi tak.' + (' Kamera kablolarının kart ucu zaten takılı: kat yükselirken dört boş ucu iskeletin içinden yukarı al, bandını sök, kendi park klipsine geçir.' if KAMERA_ALT else ''),
       (-60, 12), 'tezgah', ISK, [('Elektronik katı (kurulmuş, denenmiş)', 1)], ['Etiket kalemi'],
       dikkat='Katı tek köşesinden asılı bırakma: ilk iki vidayı çapraz tak, sonra ötekileri. Her kablo ucuna adını yaz; öbür uçlar modülleri gelene kadar klipste bekler, sarkmaz.',
       kontrol='Kat iskelete dört noktadan bağlı, oynamıyor. Kanalın dışında sarkan kablo yok; boştaki her uç bir klipste ve etiketi okunuyor.', part=['deck', 'pi', 'connectors', 'wires'], altlik='kizak')
U.tasi(KAT, ISK, (0, 0, -9), ad='Kat: alttan kaldır, askı kulaklarına oturt', tasima=(-26, 0, -2))

# ---------------- 10. modüller iskelete: her biri vidalanır, sonra fişi takılır ----------------
if HAVA:
    U.adim('m12', 'Hava modülünü tak',
           'Hava modülünü T1 kirişindeki kulaklara üstten oturt, vidala; fan kablosunun ucunu (X6) ana karta tak.',
           (30, 36), 'tezgah', ISK, [('Hava modülü', 1)], [], dikkat='Hava modülünün contası kirişle modül arasında ezilmeden oturmalı; vidaları sıkarken contaya bak.',
           kontrol='Fan kanalı iskelete boşluksuz oturdu.', part=['frame', 'connectors'], altlik='kizak')
    if HAVA:
        U.tasi(HAVA, ISK, (0, 0, 10), ad='Hava modülü: T1 kulaklarına üstten oturt', tasima=(24, 0, 4))

U.adim('m13', 'Ön modülü ve burun panelini tak',
       'Ön modülü burun kirişinin kulaklarına önden sür ve {vida} ile sabitle; delikler ayar yarıklıdır, modülü ortala. Sonra burun tarafındaki klipslerde bekleyen fişleri tak. En son burun panelini ZONE_F’nin üstüne indir: pimleri sokete girer, kablosu yoktur; üç M2,5 vidayla üç dikmeye bağla.',
       (28, 26), 'tezgah', ISK, [('Ön modül (kurulmuş, denenmiş)', 1), ('Burun paneli', 1)], [], dikkat='Vidaları şimdi yarım sık: V bandının yarıkla hizası paneller takılırken son kez ayarlanacak (yarık ± 2 mm).',
       kontrol='Modül kulaklara dört noktadan bağlı; ZONE_F’de boş soket yok, burun tarafında klipste bekleyen uç kalmadı; panelin düğmesine yukarıdan rahat basılıyor.', part=['diag', 'leds', 'cam', 'shield', 'connectors'], altlik='kizak')
U.tasi(ON, ISK, (0, -12, 0), ad='Ön modül: burun kulaklarına önden sür', tasima=(22, -4, 5))
if BURUN:
    U.tasi(BURUN, ON, (0, 0, 9), ad='Burun paneli: ZONE_F’nin üstüne indir, X9 pimleri sokete girsin', tasima=(24, 0, 4))

U.adim('m14', 'Arka modülü ve yüzgeç taşıyıcılarını tak',
       'Arka modülü kuyruk kulaklarına arkadan sür, {vida} ile sabitle; kuyruk tarafındaki klipslerde bekleyen fişleri tak: X2 ve yüzgeç fişleri ZONE_R’nin arka yüzündedir, arka servis ağzından görünür. Sonra iki yüzgeç taşıyıcısını (yalnız birer baskı braket) arka kulaklara vidala. Yüzgeçlerin X4 kabloları ZONE_R’ye takılı, öbür uçları omuz hizasındaki park klipsinde bekler: yüzgeçler paneller takıldıktan sonra dıştan gelecek.',
       (150, 26), 'tezgah', ISK, [('Arka modül (kurulmuş, denenmiş)', 1), ('Yüzgeç taşıyıcısı (PETG baskı)', 2)], [], dikkat='X5 şarj fişi pil gerilimi taşır: korumalı (dişi) taraf kablodadır. Fişi mandalı tıklayana kadar it. X4L ve X4R farklı anahtarlıdır.',
       kontrol='Şarj portu iskeletin kuyruk ağzının tam ortasında; ZONE_R’de boş soket yok; iki X4 ucu klipsinde ve etiketi okunuyor.', part=['leds', 'rearcam', 'pdcharge', 'connectors'], altlik='kizak')
U.tasi(ARKA, ISK, (0, 12, 0), ad='Arka modül: kuyruk kulaklarına arkadan sür', tasima=(22, 4, 5))
for m in YUZ:
    U.ust[m] = ISK
gruplar_kur([G('Yüzgeç taşıyıcıları: arka kulaklara üstten', ['^carrier_fin_', '^fin_(servo|horn|rod)_'], (0, 0, 8), adet=2)], [n for m in YUZ for n in MOD[m]['dugum']])

U.adim('m15', 'Yan modülleri tak',
       'Her yan rayı çemberlerdeki ve eşik rayındaki kulaklara dışarıdan yaslayıp vidala; klipsinde bekleyen X3 fişini yan karta tak. Kamera varsa kablosunu (sağda K_SAG, solda K_SOL) rayı yaslamadan tak: rayı yerinden 1–2 cm dışarıda tut, fişi kameranın arkasına geçir, sonra oturt. Oturunca fişin yolunu iskelet boruları kapatır. Kablonun 2 cm fazlasını son klipsin gerisinde kıvırıp bağla. Önce sol, sonra sağ.',
       (70, 28), 'tezgah', ISK, [('Yan modül (kurulmuş, denenmiş)', 2)], [], dikkat='Rayı vidalarken kabloyu kulakla iskelet arasına sıkıştırma.',
       kontrol='İki yan ray da eşikle aynı hizada; iskelette klipste bekleyen yalnız kaputun ve iki yüzgecin ucu kaldı.', part=['leds', 'sonar', 'connectors'], altlik='kizak')
for m in YAN:
    sag = m.endswith('R')
    U.tasi(m, ISK, (-10 if sag else 10, 0, 0), ad='%s yan modül: kamera fişini 1–2 cm dışarıdayken tak, kulaklara yasla' % ('Sağ' if sag else 'Sol'), tasima=(-14 if sag else 14, 0, 6), yolda={'K_SAG', 'K_SOL'})

# ---------------- 11. tezgâhta deneme ----------------
# Kanal kapağı boyuna sürülen geçmedir: yönü kaydın ekseninden, yolu kapağın kendi boyundan gelir.
_kk = next((t for t in TUT if t['parca'] == 'kanal_kapak' and t['tur'] == 'gecme'), None)
_kb = KUTU.get('kanal_kapak')
_KAPAK_YON = tuple(c * ((_kb[1][1] - _kb[0][1]) if _kb else 8) for c in (_kk['e'] if _kk else (0, -1, 0)))     # e: parçanın geldiği yön
U.adim('m16', 'Tezgâhta dene: ışıklar ve sensörler, panelsiz; kanalı kapat',
       'İskelet hâlâ kızakta; panel yok, şasi yok. X10’u karta takmadan ölçü aletiyle sına: düğme bırakılmışken 1–2 ve 3–4 iletir, basılıyken ikisi de açılır, beşinci uç hiçbirine değmez. Düğmeyi tak, tezgâh güç kaynağını (12 V, 5 A sınır) X0 deneme kablosuyla bağla ve burun panelindeki ana düğmeye bas. Bütün elektronik araçsız çalışır; acil durdurma düğmesi denemeden önce takılır. Işıkları, kameraları ve 12 park sensörünü tek tek dene. Hepsi çalışıyorsa kablo kanalının kapağını ağzına oturtup boyuna sürerek kapat.',
       (36, 30), 'tezgah', ISK, [('Tezgâh güç kaynağı 12 V 5 A', 1), ('X0 deneme kablosu', 1), ('Kablo kanalı kapağı (geçmeli)', 1), ('Acil durdurma düğmesi (braketinde, X10 kablosu lehimli)', 1)], ['Tezgâh güç kaynağı', 'Telefon (panel)'],
       dikkat='Akım sınırını 5 A’da tut. Bir zincir yanmıyorsa şimdi düzelt: paneller takıldıktan sonra modüle erişmek için panel sökmek gerekir. Yüzgeçler henüz takılı değil; ışıkları kendi adımında denendi.',
       kontrol='Teşhis ekranında “F M R” ve 12 sensör; V bandı ortadan açılıyor, solungaçlar ve eşikler yanıyor, stop kırmızı. Düğmeye 2 sn basıp kapat, güç kaynağını ayır. Kanal kapağı sonuna kadar sürüldü, ucu gövdeyle bir.', part=['leds', 'ledctl', 'diag'], altlik='kizak')
gruplar_kur([G('Acil durdurma düğmesi braketinde, X10 telleri lehimli: T2 kirişine üstten iki vida' + ('; düğme çeyrek tur dönük, lehim uçları K_BEYIN’in yanından geçer' if SERIT else ''), ['^estop_', '^vida_estop_'], (0, 0, 9))], MOD[ISK]['dugum'], sahip=ISK)
if 'X10' in KAB:
    U.kablo(['X10'], ad=KUYRUK['X10'])
U.dene('Ana düğmeye bas: V bandı, solungaçlar, eşikler ve stop bandı sırayla yanar', isik=['v', 'intake', 'gill', 'sill', 'tail'], sure=4.5)
U.dene('Kameralar ve 12 park sensörü: telefonda görüntü gelir, elini yaklaştırınca mesafe düşer', isik=['v', 'intake', 'gill', 'sill', 'tail'], hareket=hrk('shield'), sure=4.0)
gruplar_kur([G('Kanal kapağı: ağzına oturt, boyuna sür', '^kanal_kapak', _KAPAK_YON, hareket='kay')], MOD[ISK]['dugum'], sahip=ISK)

# ---------------- 12. evlilik ----------------
U.adim('m17', 'İskeleti şasiye indir',
       'Şasi tekerlerinin üstünde, tezgâhta. İskeleti iki eşiğinden tut, dört kovanı dört direğe denk getir ve düz indir. Son 15 mm’de X0’ın iki kılavuz pimi yuvalarını bulur. Söküm kolu yatık ve çıtçıtında olsun. Fişi oturtmak için iki başparmağınla kolun iki yatağına, X0’ın iki yanına bastır. Fiş oturduktan sonra {vida} ile sabitle.',
       (90, 10), 'arac', SASI, [('İskelet (modülleri takılı, denenmiş)', 1), ('Şasi', 1)], [], dikkat='Gövde ile şasi arasındaki tek elektrik bağlantısı X0’dır ve kablosu yoktur. Pimler yuvasını bulmadan bastırma: kaldır, araya giren kablo var mı bak. Fişi vidalarla çekerek oturtma: kat levhası kırılır.',
       kontrol='İskelet dört direğe de değiyor. Yandan bak: X0’ın iki yarısı arasında boşluk yok.', part=['frame', 'canbus', 'chassis'], altlik='teker')
if 'M-FPV' in MOD:                                       # FPV kaput modülü: yalnız kit derlemesinde (BAT_FPV, blender/v3/tools/fpv_kit.sh)
    hv = [n for n in MOD['M-FPV']['dugum']]
    gruplar_kur([G('FPV yatağı, kamerası takılı: T1 kirişinin iki vida deliğinin üstüne', ['^fpv_(yatak|kamera|verici|anten)$'], (0, 0, 8)),
                 G('FPV kablo oluğu: iki kirişin üstüne', ['^fpv_ray$'], (0, 0, 7)), G('Düşürücü ve sigorta', ['^fpv_dusurucu$', '^fpv_sigorta$'], (0, 0, 5)),
                 G('FPV kablosu: oluğa yatır, uçlarını tak', ['^fis_fpv_', '^kb_fpv_'], (0, 0, 6))], hv, sahip=ISK)
    kalan_kur(hv, 'M-FPV', sahip=ISK)
U.tasi(ISK, SASI, (0, 0, 16), ad='İskelet: dört direğe düz indir, X0’ın üstünden elle bastır', tasima=(0, 0, 10), yakin=dict(az=90, el=6, mesafe=32, t=0.55))

# ---------------- 13. alt taban ----------------
if ALT:
    U.adim('m18', 'Alt tabanı alttan tak',
           'Aracı dört tekerinden takozlara kaldır. Contayı eşik raylarının alt yüzüne yapıştır; alt panellerini alttan eşik insertlerine vidala.',
           (40, 5), 'arac', SASI, [('Alt taban paneli', 4), ('Conta', 1), ('Drenaj tapası', 1), ('Çeki yuvası + 2 kör vida', 1), ('Alt kızak + 4 × M3x8 havşa', 1), ('Kaldırma tutamağı', 2), ('M3x10 (tutamak)', 4), ('Takoz (8 cm)', 4)], [],
           dikkat='Önce burun ve kuyruk panelini tak, orta paneller onların flanşına biner. Vidaları çapraz sık; conta taşmamalı.',
           kontrol='Alttan bak: panel aralarında boşluk yok, drenaj tapası yerinde, panelle iskelet arasında sıkışan kablo yok.', part=['body', 'frame'], altlik='takoz')
    U.ust[ALT] = ISK
    hv = [n for n in MOD[ALT]['dugum'] if n not in KABLO_DUGUM]
    gruplar_kur([G('Su sensörleri (opsiyon)', '^sensor_su_', (0, 0, -5), ayna=True, adet=2)], hv)
    U.saha_kablolari([ALT])
    ic_kablolar([ALT])
    U.fisler()
    gruplar_kur([G('Çeki yuvası: arkadan sür, iki deliğin üstüne yapıştır; kör vidaları alttan', '^ceki_yuva$', (0, 8, 0)),
                 G('Kaldırma tutamakları: eşik kirişinin altına ikişer vida', '^tutamak_', (0, 0, -9), ayna=True, adet=2),
                 G('Conta', '^alt_conta$', (0, 0, -6)), G('Hava girişi labirentleri ve çıkış panjuru', ['^giris_labirenti_', '^cikis_panjuru$'], (0, 0, -6), adet=3),
                 G('Burun alt paneli', '^alt_panel_burun$', (0, 0, -9)), G('Kuyruk alt paneli', '^alt_panel_kuyruk$', (0, 0, -9)),
                 G('Orta alt paneller', '^alt_panel_orta_', (0, 0, -9), ayna=True, adet=2), G('Drenaj tapası', '^alt_drenaj$', (0, 0, -6))], hv)
    gruplar_kur([G('Alt kızak, en son: alttan dört havşa vida', '^kizak$', (0, 0, -7))], hv)
    kalan_kur(hv, ALT, yon=(0, 0, -6))

# ---------------- 14. paneller: altta kalan flanş önce ----------------
PANEL_SIRA = [
    ('m19', 'Ön paneller: tampon, köşeler, burun köşeleri', (28, 28),
     'Paneller boş kabuktur: üstlerinde kablo, LED ya da sensör yok. Önce ön tamponu tak (alt flanşı alt tabanın üstüne biner): iki pime önden sür, iki vidayla sabitle. Sonra tampon köşelerini tak: her köşe tek konum pimine çaprazdan sürülür, tek vidayla tutulur. En son burun köşeleri: ön davlumbaz her köşenin iç yüzüne tezgâhta yapıştırılır, ikisi tek parça olarak üstten iner.',
     [G('Ön tampon (camı ve mandalları takılı)', ['^body_bumper_F$', '^cam_glass_front$', '^win_(gun|ir_F)$', '^tampon_yumusak$', '^cam_mandal_on_', '^vida_cam_on_'], (0, -10, 0), hareket='kay'),
      G('Ön tampon köşeleri', '^body_bumper_F[LR]$', (8, -6, 0), ayna=True, adet=2, hareket='kay'),
      G('Burun köşeleri (davlumbazı ve paçalığı yapışık): üstten', ['^body_nose_[LR]$', '^liner_F[LR]$', '^pacalik_F[LR]$'], (0, 0, 9), adet=2)],
     'Park sensörü delikleriyle sensörler arasında çepeçevre 0,5 mm pay olmalı. V bandı yarığın ortasında değilse ön modülün dört vidasını gevşet, modülü yarığında kaydır, yeniden sık.',
     'V bandının difüzörü yarığı boydan boya dolduruyor; dört park sensörü deliklerinin ortasında, panele değmiyor.'),
    ('m20', 'Yan paneller ve arka omuzlar', (62, 28),
     'Yan paneli eşik rayındaki konum pimine alttan oturt, üst kenarını kulaklara yasla ve vidala. Yan kamera varsa panel merceğin üstünden geçer: paneli önce dışarıda tut, merceği deliğe denk getir, sonra içeri al. Alçak kaplaması panele tezgâhta yapıştırılmıştır. Sonra arka omzu tak: arka davlumbaz omzun iç yüzüne tezgâhta yapıştırılır, ikisi tek parça gelir; ön flanşı yan panelin üstüne biner. Önce sol taraf, sonra sağ.',
     [G('Yan paneller ve sensör camları', ['^body_side_[LR]$', '^yan_kaplama_[LR]$', '^win_(ir|tof|scam)_[LR]$'], (10, 0, 0), ayna=True, adet=2, hareket='kay'),
      G('Arka omuzlar (davlumbazı ve paçalığı yapışık)', ['^body_haunch_[LR]$', '^liner_R[LR]$', '^pacalik_R[LR]$'], (10, 0, 0), ayna=True, adet=2, hareket='kay')],
     'Solungaç yarıkları ile yan modülün difüzörleri hizalı olmalı; değilse yan modülün vidalarını gevşetip rayı kaydır. Paneli zorlayarak hizalama.',
     'İki yan panel eşik rayına boşluksuz oturdu; solungaçlar ve eşik çizgisi difüzörle dolu; kaput ve güverte ağızları açık.'),
    ('m21', 'Kuyruk ve arka tampon', (150, 28),
     'Arka tamponu arkadan düz sür, köşelerini arkadan çapraz it (stop bandının altı); sonra kuyruk ortasını ve iki köşesini (bandın üstü) üstten indirip kuyruk kulaklarına vidala. Stop bandı iki parçanın arasındaki yarıktan görünür.',
     [G('Arka tampon: arkadan düz sür', '^body_bumper_R$', (0, 10, 0), hareket='kay'), G('Arka tampon köşeleri: arkadan çapraz', '^body_bumper_R[LR]$', (8, 8, 0), ayna=True, adet=2, hareket='kay'),
      G('Kuyruk ortası: üstten', '^body_tail_C$', (0, 0, 9)), G('Kuyruk köşeleri: üstten', '^body_tail_[LR]$', (0, 0, 9), adet=2)],
     'Omuz panelinin üstündeki yüzgeç ağzı açık kalmalı: X4 ucu ağzın altındaki klipste görünüyor olmalı, panelin altında sıkışmamalı.',
     'Stop bandı yarığı boydan boya dolu; dört arka park sensörü deliklerinin ortasında; şarj portu kuyruk ağzının altında ortalı.'),
]
if PANELLER:
    havuz = [n for m in PANELLER for n in MOD[m]['dugum'] if n not in KABLO_DUGUM]
    for m in PANELLER:
        if m not in CAMLI:
            U.ust[m] = ISK
    for i, (pid, baslik, kam, eylem, gruplar, dikkat, kontrol) in enumerate(PANEL_SIRA):
        U.adim(pid, baslik, eylem + ' {vida}.', kam, 'arac', SASI, [], [], dikkat=dikkat, kontrol=kontrol, part=['body'])
        if i == 0 and 'P-bumper_F' in CAMLI:
            U.tasi('P-bumper_F', ISK, (0, -10, 0), ad='Ön tampon (camı takılı): iki pime önden sür')
        gruplar_kur(gruplar, havuz)
        if i == len(PANEL_SIRA) - 1:
            kalan_kur(havuz, 'paneller', yon=(0, 0, 8))

# ---------------- 15. yüzgeç takımları: panellerden sonra, dıştan ----------------
if KANAT:
    U.adim('m22', 'Yüzgeçleri dıştan tak',
           'Paneller yerinde. Omuz panelinin üstündeki ağızdan X4 ucunu klipsinden alıp dışarı çek. Yüzgeci ağzın üstünde tut, fişi çekirdeğin altındaki kuyruk fişine tak. Sonra yüzgeci üstten düz indir: kaide panel ağzındaki yuvaya 3–5 mm gömülür, arka ucunu mıknatıs çeker. Kaidenin önündeki tek havşa delikten tek vidayla iskelet kulağına vidala. Önce sol, sonra sağ. {vida}.',
           (125, 34), 'arac', SASI, [('Yüzgeç takımı (kurulmuş, denenmiş)', 2), ('Ø6 × 2 mıknatıs çifti (arka uç)', 2)], [], dikkat='Tek vida panelin içinden geçip iskelet kulağına girer: panel yüzgeci taşımaz. Dönmeyi gömülü kaidenin çevresi keser, arkayı mıknatıs tutar; kaide yuvaya tam oturmadan vidayı sıkma. Kabloyu kaide ile panel arasına sıkıştırma; fazlası ağzın içine geri girer.',
           kontrol='İki bıçak aynı açıda ve birbirinin aynası; kaide yuvasına gömülü, üstü panelle bir, vida başı yüzeyle bir. Arka ucu kaldırmayı dene: mıknatıs tutuyor. Bıçağı elle oynat: panele sürtmüyor.', part=['leds', 'connectors', 'body'])
    for m in KANAT:
        sag = m.endswith('R')
        U.tasi(m, SASI, (0, 0, 7), ad='%s yüzgeç: X4 fişini tak, üstten düz indir, tek vidayla sabitle' % ('Sağ' if sag else 'Sol'), tasima=(-16 if sag else 16, 0, 4), yolda=True)

# ---------------- 16. kapaklar, X7 ----------------
U.adim('m23', 'Kapaklar: kaput, güverte, hava freni, burun kaputu, arka servis, şarj',
       'Orta kaputun menteşe dilini T2 kirişindeki yanağa geçir, milini it; kaputun esnek X7 kablosunu menteşenin yanından geçirip tak. Güverte kapağını aynı eksene tak; hava freni panelini kapalı konumda yerine oturt ve kulağını arkadan, servis kapağının açıklığından tek M3 ile vidala (sabit, servosu sonradan eklenebilir). Burun kaputunu, arka servis kapağını ve şarj kapağını kendi menteşelerine tak. Kapaklar elle açılır, mıknatıs mandalla kapanır.',
       (36, 34), 'arac', SASI, [('Orta kaput modülü (LED’li)', 1), ('Güverte kapağı', 1), ('Hava freni paneli', 1), ('Burun kaputu', 1), ('Arka servis kapağı', 1), ('Şarj kapağı', 1), ('Ø2 menteşe mili', 6), ('Ø6 × 2 mıknatıs çifti', 6)],
       ['İnce uçlu pense', 'Siyanoakrilat (mıknatıs yuvaları)'], dikkat='X7’yi taktıktan sonra kaputu sonuna kadar aç: kablo gerilmemeli, kapatınca menteşe ile kiriş arasına sıkışmamalı. Mıknatısların kutbunu yapıştırmadan önce karşısıyla dene.',
       kontrol='Kapaklar dışarıdan vida, menteşe ya da mıknatıs göstermeden kapanıyor; derzler 1 mm’den dar. Kaput açıkken de LED’i yanıyor.', part=['body', 'leds', 'airbrake', 'connectors'])
_burun_k = G('Burun kaputu ve menteşe dili: önden, eğik yukarıdan', ['^body_hood_nose$', '^fpv_cam$', '^hinge_tongue_nose$', '^miknatis_hood_nose$', '^vida_hood_nose_'], (0, -6, 6))
if KAPAKLAR:                                             # burun kaputu orta kaputtan ÖNCE: menteşe dili kaputun ön dudağının altından geçemez
    for m in KAPAKLAR:
        if m not in (GUVERTE, *CAMLI):
            U.ust[m] = ISK
    hv = [n for m in KAPAKLAR for n in MOD[m]['dugum'] if n not in KABLO_DUGUM]
    gruplar_kur([_burun_k], hv)
if KAPUT:
    U.tasi(KAPUT, ISK, (0, 0, 9), ad='Orta kaput: menteşe dilini yanağa geçir, mili it', tasima=(20, 0, 6))
if KAPAKLAR:
    if GUVERTE:                                          # orta kaputtan SONRA: kaputun menteşe dili güverteye çarpar
        U.tasi(GUVERTE, ISK, (0, 6, 6), ad='Güverte kapağı: menteşe dilini yanağa arkadan, eğik yukarıdan sür')
    gruplar_kur([G('Güverte kapağı: menteşe dilini yanağa arkadan, eğik yukarıdan sür', ['^body_deck$', '^hinge_tongue_deck$', '^miknatis_deck$', '^vida_deck_'], (0, 6, 6), hareket='kay'),
                 G('Hava freni paneli: kapalı konumda vidala', ['^body_airbrake$', '^airbrake_hinge$', '^miknatis_airbrake$', '^vida_airbrake_'], (0, 0, 8)),
                 G('Arka servis kapağı ve camları', ['^body_service', '^cam_glass_rear$', '^cam_mandal_arka_', '^vida_cam_arka_', '^win_ir_B$', '^miknatis_service', '^vida_service_'], (0, 8, 0), hareket='kay'),
                 G('Şarj kapağı (elle açılır, mıknatıs mandallı)', ['^body_charge_flap$', '^charge_flap_arm$', '^miknatis_charge_flap$', '^vida_charge_flap_'], (0, 0, 6))], hv)
    if 'K-service_R' in CAMLI:
        U.tasi('K-service_R', ISK, (0, 8, 0), ad='Arka servis kapağı (camı takılı): arkadan sür')
    kalan_kur(hv, 'kapaklar', yon=(0, 0, 8))
    ic_kablolar(KAPAKLAR)
    U.fisler()

# ---------------- 16. pil, deneme ----------------
U.adim('m24', 'Pili tak, aracı dene',
       'Kaputu aç: pil her gün buradan, panel sökmeden girip çıkar; menteşe yerinde kalır. Film ceketi pilin üstüne geçir, pili beşiğine iki cırt kemerle tezgâhta bağla: kemerler ceketi de tutar. Pilin uyarı etiketi ceketin penceresinden okunmalı, iki ucu açık kalmalı. İki sarı koldan tut; arkası önce, eğik tutarak ağızdan sok, arka dilini tablanın penceresine sür, önünü bastır: mandal tıklar. Çıkarırken önce XT60’ı ve denge fişini ayır, sonra kolları sık ve kaldır. Pilin denge fişini, sonra XT60’ını güç kartına tak. Kaputu kapat, burun kaputunu kaldırıp ana düğmeye bas. Şarj kapağını aç: port çerçevesi beyaz yanar; manyetik fişi yaklaştır, kendiliğinden oturur.',
       (32, 36), 'arac', SASI, [('3S LiPo 5000 mAh (kendi uçlarıyla)', 1), ('Pil beşiği (mandalı ve kollarıyla tek baskı)', 1), ('Cırt kemer 20 mm', 2), ('Basılı film ceket', 1)], ['3S denge şarj cihazı + manyetik fişli kablo'],
       dikkat='XT60’ı en son tak; takınca güç kartı gerilim altındadır. Şarj takılıyken araç sürüşe geçmez. Pil şişmişse ya da 45 °C’yi geçtiyse takma.',
       kontrol='Ekranda “F M R” ve pil gerilimi; V bandı ortadan açılıyor, bütün ışık bölgeleri sırayla yanıyor, direksiyon sağa sola dönüyor. Araç hazır.', part=['battery', 'body'])
_kaput_ns = [n for n in (MOD[KAPUT]['dugum'] if KAPUT else []) if n not in KABLO_DUGUM]
PIL_YOL = yol_coz(BAG.get('pil_cikis_yolu'))             # model verir: önü kaldırılıp eğik çekilen pilin pozları. Yoksa düz yol denenir (ve test kalır).
_pt = (BAG.get('pil_cikis_yolu') or {}).get('tutma') if isinstance(BAG.get('pil_cikis_yolu'), dict) else None
PIL_TUT = dict(p=r3(_pt['kayis_ucu']), yon=r3(_pt.get('yon') or [0, 0, 1])) if _pt and _pt.get('kayis_ucu') else None     # çekme kayışının tutulan ucu
if not PIL_YOL:
    uyar('pil_cikis_yolu verisi yok: pil düz yukarı çekiliyor gibi yazıldı; kaput ağzından çıkış yolu modelden gelince dönmeli pozlarla değişecek')
if PIL:
    U.ust[PIL] = SASI
    hv = [n for n in MOD[PIL]['dugum'] if n not in KABLO_DUGUM]
    U.ac('Kaputu aç', _kaput_ns)
    gruplar_kur([G('Pil: arkası önce, eğik sok; önünü bastır, mandal tıklasın', ['^battery_lipo$', '^pil_(kayis|besik|mandal|kilif)$'], (0, 0, 13), yol=PIL_YOL or None),
                 G('Pil kablosu klipsleri', '^klips_pil', (0, 0, 3), eksen=3)], hv, sahip=SASI)
    for _i in U.adimlar[-1]['alt']:
        if _i.get('yol') and PIL_TUT:
            _i['tut'] = PIL_TUT                           # 3B: kayışın tutulan ucunda halka
    kalan_kur(hv, PIL, sahip=SASI)
    _pk = [k for k, d in KAB.items() if d['sahip'] == PIL]
    if _pk:
        U.kablo(_pk, ad='Pil uçları: %s' % ', '.join(_pk), uc_park=True)
    U.fisler()
    U.ac('Kaputu kapat', _kaput_ns, kapat=True)
U.fisler()
for (k_ad, u), d in U.uc.items():
    if d == 'park':
        uyar('montaj sonunda %s kablosunun %s ucu hâlâ parkta: karşı parçası (%s) hiçbir adımda aynı sahnede değil' % (k_ad, u, KAB[k_ad][u]['parca']))
U.dene('Ana düğmeye bas: araç uyanır, bütün ışıklar sırayla yanar', isik=['v', 'intake', 'hood', 'gill', 'sill', 'fin', 'tail'], hareket=hrk('fin', 'airbrake', 'shield'), sure=5)

# {vida} yer tutucusu, parça listesine vidalar
for a in U.adimlar:
    v = ozet_vida(a['alt'])
    a['eylem'] = a['eylem'].replace(' {vida}.', (' Toplam ' + v + '.') if v else '').replace('{vida}', v or 'vidalarla')
    if not a['parcalar']:
        a['parcalar'] = [dict(ad=it['ad'], adet=it.get('adet', 1)) for it in a['alt'] if it['tur'] in ('kur', 'tasi')]
    say = {}
    for it in a['alt']:
        for t in it.get('tutucular', []):
            ad = tut_ad(t['tur'], t['olcu'], t.get('ek', '')) if t['tur'] in ('vida', 'pim') else None
            if ad:
                say[ad] = say.get(ad, 0) + 1
    for o, n in say.items():
        a['parcalar'].append(dict(ad=o, adet=n))

# Birden çok modülün aynı tezgâhta kurulduğu adımlar (L / R çifti değilse): modüller araçtaki yerlerinde üst üste biner;
# tezgâhta yan yana dizilir. yerlesim = modül başına kaydırma (yalnız o adımda).
for a in U.adimlar:
    ms = a['sahne']
    if len(ms) < 2 or len({re.sub(r'[-_ ][LR]$', '', m) for m in ms}) == 1:
        continue
    kt = {m: kutu_of([n for n in MOD[m]['dugum'] if n not in KABLO_DUGUM]) for m in ms}
    ms2 = sorted([m for m in ms if kt[m]], key=lambda m: kt[m][0][1])
    toplam = sum(kt[m][1][1] - kt[m][0][1] for m in ms2) + 7 * (len(ms2) - 1)
    s = sum((kt[m][0][1] + kt[m][1][1]) / 2 for m in ms2) / len(ms2) - toplam / 2
    a['yerlesim'] = {}
    for m in ms2:
        lo, hi = kt[m]
        a['yerlesim'][m] = r3([-(lo[0] + hi[0]) / 2, s - lo[1], -lo[2]])
        s += hi[1] - lo[1] + 7

MONTAJ = list(U.adimlar)
EKSIK = [n for n in DUGUM if n not in U.yer]
if EKSIK:
    uyar('hiçbir montaj adımında geçmeyen %d düğüm: %s' % (len(EKSIK), ' '.join(EKSIK)))
BOS_TUT = [t['id'] for t in TUT if t['id'] not in U.tut]
if BOS_TUT:
    uyar('hiçbir adımda takılmayan %d tutucu: %s' % (len(BOS_TUT), ' '.join(BOS_TUT[:30])))

# ============================================================ SÖKÜM ============================================================
# Montajın tersi; bakım için yeten kısa yol. Araç kurulu hâlde başlar.
S = Uretici()
S.yer, S.ust, S.tut, S.uc = dict(U.yer), dict(U.ust), set(U.tut), dict(U.uc)
TUT_OF = {}
for t in TUT:
    TUT_OF.setdefault(t['parca'], []).append(t)
    TUT_OF.setdefault(t['karsi'], []).append(t)


def tut_arasi(a_ns, b_ns=None):
    """a kümesindeki parçaları (b kümesine ya da dışarıya) bağlayan tutucular."""
    a_ns = set(a_ns)
    out = {}
    for n in sorted(a_ns):                                      # sıralı: kılavuz her koşuda aynı çıksın
        for t in TUT_OF.get(n, []):
            diger = t['karsi'] if t['parca'] == n else t['parca']
            if diger not in a_ns and (b_ns is None or diger in b_ns) and t['id'] in U.tut:
                out[t['id']] = t
    return list(out.values())


_d = lambda pat: [n for n in coz(pat, DUGUM) if n in U.yer]
_pil_ns = [n for n in (MOD[PIL]['dugum'] if PIL else []) if n in U.yer]
S.adim('s01', 'Gücü kes, pili çıkar',
       'Burun kaputunu kaldır, ana düğmeye 2 saniye bas: halka söner. Kaputu aç; önce pilin fişlerini güç kartından çek (XT60, denge, sıcaklık). Sonra sarı çekme kayışından tutup pilin önünü kaldır ve eğik tutarak ağızdan çek: menteşe yerinde kalır. Kaputu kapat.',
       (32, 36), 'arac', SASI, [('Kaput (sökülmez, açılır)', 1), ('3S LiPo', 1)], [], bolum='sokum',
       dikkat='Kaputu sökme: menteşesi iskelette kalır, yalnız mıknatıs mandalı yenecek kadar çek. Pil çıkmadan hiçbir fişe dokunma.',
       kontrol='Ana kartın durum LED’i sönük; pil araçtan ayrı.', part=['battery', 'body'])
S.ac('Kaputu aç', _kaput_ns)
for k, d in KAB.items():
    for u in 'ab':
        pm = MOD_OF.get(d[u]['parca'])
        if d[u]['parca'] and d['dugum'][0] in U.yer and ((d['sahip'] == PIL) != (pm == PIL)) and PIL:
            S.fis_cek(k, u, '%s fişini çek (%s)' % (k, ad_of(d[u]['parca'])))
if _pil_ns:
    _it = S.cikar('Pili çıkar: önünü kaldır, eğik çek', _pil_ns, (0, 0, 13))
    if PIL_YOL:
        _it['yol'] = PIL_YOL
    if PIL_TUT:
        _it['tut'] = PIL_TUT
S.ac('Kaputu kapat', _kaput_ns, kapat=True)

_ornek_m = next((m for m in PANELLER if re.search(r'side_L$', m)), None)
_ornek = [n for n in (MOD[_ornek_m]['dugum'] if _ornek_m else []) if n in U.yer and n not in TUT_DUGUM]
if _ornek:
    ts = tut_arasi(_ornek)
    S.adim('s02', 'Tek panel değiştir: yalnız kendi vidaları',
           'Panellerde elektrik yoktur: çekilecek fiş, sökülecek LED ya da sensör yok. Panelin kendi vidalarını sök, konum piminden kurtulana kadar dışa doğru çek. Örnek: sol yan panel. Üstüne binen komşunun (arka omuz) en yakın vidasını gevşetmen yeter; sökmen gerekmez.',
           (62, 28), 'arac', SASI, [('Sol yan panel', 1)], [], bolum='sokum',
           dikkat='Işıklar ve park sensörleri iskeletteki modüllerde kalır; panel çıkınca hepsi yerinde ve çalışır durumdadır. Yeni paneli takarken yarık–ışık hizasına bak.',
           kontrol='Panel tek başına çıktı; komşu paneller ve modüller yerinde.', part=['body'])
    v = [t for t in ts if t['tur'] == 'vida']
    if v:
        S.vida_sok(v)
    S.cikar('Sol yan paneli dışa çek', _ornek, (10, 0, 0))

if ALT:
    ns = [n for n in MOD[ALT]['dugum'] if n in U.yer and n not in TUT_DUGUM]
    ts = [t for t in tut_arasi(ns) if t['tur'] == 'vida']
    S.adim('s03', 'Alt tabanı sök',
           'Aracı takozlara kaldır. Alt taban panellerinin vidalarını sök; önce orta panelleri, sonra burun ve kuyruk panelini indir.',
           (40, 5), 'arac', SASI, [('Alt taban paneli', 4), ('Takoz (8 cm)', 4)], [], bolum='sokum',
           dikkat='Vidalar tutsak değildir; kaba koy. Contayı yırtmadan ayır.', kontrol='Şasinin altı açık; alttan bakınca dört direk ve iskelet kovanları görünüyor.', part=['body'], altlik='takoz')
    if ts:
        S.vida_sok(ts)
    for k, d in KAB.items():
        for u in 'ab':
            if d['sahip'] == ALT and d[u]['parca'] and MOD_OF.get(d[u]['parca']) != ALT and d['dugum'][0] in U.yer:
                S.fis_cek(k, u)
    S.cikar('Alt taban panellerini indir', ns, (0, 0, -9))

_alt_ns = set(MOD[ALT]['dugum']) if ALT else set()
_gv = sorted(n for n, y in U.yer.items() if n not in MOD[SASI]['dugum'] and n not in _pil_ns and n not in _ornek and n not in _alt_ns and n not in TUT_DUGUM)
_vt = {t['dugum'] for t in TUT if t.get('dugum')}
_gt = [t for t in tut_arasi(_gv, set(MOD[SASI]['dugum'])) if t['tur'] == 'vida']
_gv += sorted(n for n in _vt if n in U.yer and n not in {t.get('dugum') for t in _gt} and TUT_DUGUM[n] not in {t['id'] for t in (tut_arasi(_ornek) if _ornek else [])}
              and not (ALT and n in _alt_ns))
S.adim('s04', 'Gövdeyi iskeletiyle kaldır',
       'Pil çıkmış, orta kaput açık olsun. Dört direk vidasını sök. Orta kaputun altındaki sarı söküm kolunu tutamağından tek elle yukarı çek (≈ 2 kg): kol şasideki güç kartını iter, X0 ayrılır. Öbür elinle sağ eşiği hafifçe destekle, gövde yana yatmasın. Kolu çıtçıtına geri yatır (gövdenin ağırlığı fişi yeniden takmaz), kapakları kapat, gövdeyi iki eşiğinden tutup kaldır. Gövdeyi kızaklarına koy; bütün elektronik gövdeyle birlikte gelir, şaside yalnız sürüş takımı ve güç kartı kalır.',
       (90, 14), 'arac', SASI, [('Gövde (iskelet, modüller, paneller)', 1), ('Kızak (10 cm)', 2)], ['2 mm alyan (uzun)'], bolum='sokum',
       dikkat='Yüzgeçlerden ve kapaklardan tutma. Gövde ile şasi arasında kablo yoktur; X0 ayrılmadan eşiklerden çekme: kat levhası kırılır. Direk vidalarının dördü de sökülmeden kolu zorlama. Kol sert gelirse dur, vidalara ve kılavuz pimlere bak.',
       kontrol='Şasi açıkta: motor, ESC, güç kartı ve direksiyon servosu. Gövde kızakta; tezgâh güç kaynağıyla tek başına çalışır.', part=['frame', 'chassis', 'canbus'])
if _gt:
    S.vida_sok(_gt, ad='Direk vidaları (%s)' % _gt[0]['olcu'])
S.cikar('Söküm kolunu çek, X0 ayrılsın; gövdeyi düz yukarı kaldır', _gv, (0, 0, 30), grup=True)
SOKUM = list(S.adimlar)

ADIMLAR = MONTAJ + SOKUM

# Başlangıç sürümünde olmayan, bağlantı yeri hazır bırakılan parçalar (mimari-tur3.md § 2b)
SONRA = [dict(ad='Hava sıcaklığı ve nem sensörü (SHT40 × 2)', yer='Hava modülü girişi ve arka modül; kartlarda boş yer'),
         dict(ad='Su sensörü (2 adet)', yer='Alt taban; ana kartta X8 yeri boş'),
         dict(ad='Kapak açık algılayıcıları (5 adet)', yer='Menteşe yanakları; kapaklar şimdilik elle açılır'),
         dict(ad='Şarj kapağı servosu', yer='Arka modül; kapak şimdilik elle açılır, mıknatıs mandallı'),
         dict(ad='Yüzgeç servoları (2 adet)', yer='Yüzgeç taşıyıcısında servo yuvası, mil ve delikler hazır; yüzgeç şimdilik pim ve vidayla sabit'),
         dict(ad='Hava freni servosu', yer='Arka modülde yuva; panel şimdilik kapalı konumda vidalı'),
         dict(ad='Burun kalkanı (servo, kızak, plaka)', yer='Ön modülde bağlantı kulağı hazır'),
         dict(ad='Ses (amfi + hoparlör)', yer='Katta: amfi Pi’nin yanında, hoparlör sağ şeritteki boş modül yerinde (dört M2,5 delik)')]

# ============================================================ montaj.json ============================================================
out = dict(surum=2, birim='cm; x sol, s burundan kuyruğa, z yukarı', kaynak=os.path.relpath(BAG_YOL.split(' ')[0], KOK),
           moduller={m: dict(ad=d['ad'], taban=d['taban'], ust=U.ust.get(m), altlik=d['altlik'], dugum=d['dugum']) for m, d in MOD.items()},
           kablolar={ad: dict(sinif=k['sinif'], kanalda=k['kanalda'], boy_cm=k['boy_cm'], bolluk_cm=k['bolluk_cm'], aile=k['aile'], pim=k['pim'], dugum=k['dugum'],
                              **{u: dict(parca=k[u]['parca'], p=k[u]['p'], dugum=k[u]['dugum'], tur=k[u]['tur'], **({'elle': ELLE[ad, u]} if (ad, u) in ELLE else {})) for u in 'ab'})
                     for ad, k in KAB.items()},
           kor=[dict(ad=f['ad'], a=f['a'].get('parca'), b=f['b'].get('parca'), p=next((r3(c) for c in (f['a'].get('nokta'), f['b'].get('nokta')) if not sifir(c)), None), aile=f['aile'], pim=f['pim']) for f in KOR],
           taslak=TASLAK, sonra=SONRA, opsiyon=BAG.get('opsiyon') or {},
           adimlar=ADIMLAR)
with open(P_JSON + '.tmp', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
os.replace(P_JSON + '.tmp', P_JSON)
print('montaj.json: %d adım (%d söküm + %d montaj), %d alt adım, %d modül, %d tutucu, %d kablo · kaynak %s' % (
    len(ADIMLAR), len(SOKUM), len(MONTAJ), sum(len(a['alt']) for a in ADIMLAR), len(MOD), len(TUT), len(KAB), BAG_YOL))
for u in UYARI:
    print('UYARI:', u)

# ============================================================ montaj.html ============================================================
# Kılavuz sayfası aynı veriden üretilir (elle düzenleme: bu dosyadaki metinler). Görseller: blender/v3/previews/montaj/adim_XX.jpg
E = _h.escape
IKON = {'dikkat': '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4 3 20h18L12 4z"/><path d="M12 10v5M12 17.6v.4"/></svg>',
        'kontrol': '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12.5l5 5L20 6.5"/></svg>',
        'alet': '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14.5 6.5a4 4 0 0 0-5.3 5.3L3.5 17.5l3 3 5.7-5.7a4 4 0 0 0 5.3-5.3l-2.7 2.7-2.6-.4-.4-2.6 2.7-2.7z"/></svg>',
        'kod': '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4h8l8 8-8 8-8-8V4z"/><path d="M8 8v.4"/></svg>'}
TUR_AD = {'kur': 'Tak', 'tasi': 'Modülü oturt', 'vida': 'Vidala', 'kablo': 'Kablo', 'fis': 'Fiş', 'dene': 'Dene', 'ac': 'Aç'}
TUR_TERS = {'kur': 'Çıkar', 'tasi': 'Kaldır', 'vida': 'Vidayı sök', 'fis': 'Fişi çek'}
ALTLIK_AD = {'duz': 'altlıkta', 'kizak': 'iki kızakta', 'takoz': 'takozlarda', 'teker': 'tekerlerinin üstünde'}


sys.path.insert(0, os.path.join(KOK, 'etiket'))
from uret import adim_kodlari          # noqa: E402  assets/montaj.json yazıldıktan sonra okunur
KOD = adim_kodlari()                   # {'m11': 'K01 K02 …'}: etiketteki kod → ilk açılacak adım


def adet(n):
    return ('%s' % n).replace('.', ',')


def no_of(a):
    grup = [x for x in ADIMLAR if x['bolum'] == a['bolum']]
    return grup.index(a) + 1


def etiket(a):
    return ('S%d' if a['bolum'] == 'sokum' else '%d') % no_of(a)


def nerede(a):
    ad = tr_liste(MOD[m]['ad'] for m in a['sahne'])
    if a['yer'] == 'tezgah':
        return 'Tezgâhta · %s, %s' % (kucuk(ad[0]) + ad[1:], ALTLIK_AD.get(a['altlik'], 'altlıkta'))
    return 'Araç üstünde · %s' % ALTLIK_AD.get(a['altlik'], '')


def adim_html(a, sira):
    n = no_of(a)
    hedef = '3d.html#%s-adim-%d' % (a['bolum'], n)
    ad = 'Söküm' if a['bolum'] == 'sokum' else 'Montaj'
    bom = ''.join('<li><b>%s ×</b><span>%s</span></li>' % (adet(p['adet']), E(p['ad'])) for p in a['parcalar'])
    alt = ''.join('<li><span class="t">%s</span> %s%s</li>' % (E((TUR_TERS if it.get('ters') else TUR_AD).get(it['tur'], TUR_AD.get(it['tur'], ''))), E(it['ad']),
                                                                ' <span class="q">× %d</span>' % it['adet'] if it.get('adet', 1) > 1 else '') for it in a['alt'])
    notlar = ''
    if a['alet']:
        notlar += '<div class="alet">%s<dt>Alet</dt><dd>%s</dd></div>' % (IKON['alet'], E(', '.join(a['alet'])))
    if a['dikkat']:
        notlar += '<div class="dikkat">%s<dt>Dikkat</dt><dd>%s</dd></div>' % (IKON['dikkat'], E(a['dikkat']))
    if a['kontrol']:
        notlar += '<div class="kontrol">%s<dt>Kontrol</dt><dd>%s</dd></div>' % (IKON['kontrol'], E(a['kontrol']))
    subs = ''
    if len(a['alt']) > 1:
        subs = '<details class="subs"%s><summary>Sırayla <span class="num">(%d)</span></summary><ol>%s</ol></details>' % (
            ' open' if len(a['alt']) <= 10 else '', len(a['alt']), alt)
    if KOD.get(a['id']):
        notlar += '<div>%s<dt>Etiket kodları</dt><dd class="num">%s</dd></div>' % (IKON['kod'], ', '.join(KOD[a['id']].split()))
    return '''
    <article class="step" id="{id}" data-kod="{kod}">
      <header><span class="no num" aria-hidden="true">{etiket}</span><div><p class="eyebrow">{ad} · adım <span class="num">{n} / {toplam}</span></p><h3>{baslik}</h3></div></header>
      <figure><a href="blender/v3/previews/montaj/adim_{sira:02d}.jpg" title="Çizimi büyüt"><img src="blender/v3/previews/montaj/adim_{sira:02d}.jpg" width="1600" height="1000" {lazy} decoding="async" alt="{ad} adım {n} çizimi: {baslik_alt}. Bu adımın parçaları sarı, oklar hareket yönünü gösterir."></a></figure>
      <div class="body">
        <p class="where">{nerede}</p><p class="do">{eylem}</p>
        <ul class="bom" aria-label="Bu adımın parçaları">{bom}</ul>
        <dl class="notes">{notlar}</dl>
        {subs}
        <a class="btn" href="{hedef}">3D’de izle</a>
      </div>
    </article>'''.format(id=a['id'], kod=KOD.get(a['id'], ''), sira=sira, lazy='fetchpriority="high"' if sira == 1 else 'loading="lazy"', ad=ad, n=n,
                         baslik_alt=E(kucuk(a['baslik'])), etiket=etiket(a), toplam=sum(x['bolum'] == a['bolum'] for x in ADIMLAR),
                         baslik=E(a['baslik']), nerede=E(nerede(a)), eylem=E(a['eylem']), bom=bom, notlar=notlar, subs=subs, hedef=hedef)


aletler = []
for a in ADIMLAR:
    for x in a['alet']:
        if x not in aletler:
            aletler.append(x)
idx = lambda L: ''.join('<a href="#%s" aria-label="%s adım %d: %s">%s</a>' % (a['id'], 'Söküm' if a['bolum'] == 'sokum' else 'Montaj', no_of(a), E(a['baslik']), etiket(a)) for a in L)
N_SAHA = len([k for k in KAB.values() if k['sinif'] == 'saha'])
N_MOD = len([m for m in MOD if m.startswith('M-')])
N_VIDA = len([t for t in TUT if t['tur'] == 'vida'])

SAYFA = '''<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Zifyr 1:8 montaj kılavuzu: {n_m} adımda montaj, {n_s} adımda söküm</title>
<meta name="description" content="Zifyr’in adım adım montaj ve söküm kılavuzu: modüller tezgâhta kurulur, iskelete vidalanır, paneller en son takılır.">
<!-- Bu dosyayı tools/montaj_kilavuz.py üretir; elle düzenleme, betikteki metinleri değiştir. -->
<link rel="stylesheet" href="assets/zifyr.css"><style>
  .crumbs {{ padding-top: var(--s5); font-size: var(--fs-s); color: var(--text-3); }}
  .crumbs a {{ color: var(--text-2); display: inline-flex; align-items: center; min-height: 44px; }}
  .hero {{ padding-block: var(--s3) var(--s6); display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--s4); }}
  .hero p {{ max-width: 65ch; color: var(--text-2); text-wrap: pretty; }}
  .hero .btn {{ justify-self: start; padding-inline: var(--s5); }}
  .facts {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: var(--s4) var(--s5); margin: var(--s2) 0; padding: 0; list-style: none; max-width: 860px; }}
  .facts li {{ display: grid; gap: 2px; align-content: start; }}
  .facts b {{ font-size: var(--fs-l); font-weight: 700; font-variant-numeric: tabular-nums; }}
  .facts span {{ font-size: var(--fs-xs); color: var(--text-3); text-wrap: pretty; }}
  .num {{ font-variant-numeric: tabular-nums; }}

  .idx {{ display: grid; gap: var(--s3); padding-block: var(--s5); border-top: 1px solid var(--border); }}
  .idx div {{ display: flex; flex-wrap: wrap; align-items: center; gap: var(--s2); }}
  .idx .lbl {{ flex: 0 0 5.5em; font-size: var(--fs-xs); color: var(--text-3); }}
  .idx a {{
    display: inline-grid; place-items: center; min-width: 44px; min-height: 44px; padding-inline: 6px;
    border-radius: var(--r-s); border: 1px solid var(--border); background: var(--surface);
    color: var(--text); text-decoration: none; font: 600 var(--fs-s) / 1 var(--font); font-variant-numeric: tabular-nums;
    transition: background-color 150ms var(--ease-out), scale 150ms var(--ease-out);
  }}
  .idx a:hover {{ background: var(--surface-3); }}
  .idx a:active {{ scale: 0.97; }}
  .bul {{ display: grid; gap: var(--s2); justify-items: start; }}
  .bul label {{ font-size: var(--fs-s); font-weight: 600; }}
  .bul div {{ display: flex; gap: var(--s2); }}
  .bul input {{
    width: 9ch; min-height: 44px; padding-inline: var(--s3); border-radius: var(--r-s); border: 1px solid var(--border-strong);
    background: var(--surface); color: var(--text); font: 600 var(--fs-m) / 1 var(--font); font-variant-numeric: tabular-nums; text-transform: uppercase;
  }}
  .bul p {{ font-size: var(--fs-s); color: var(--text-2); min-height: 1.5em; }}
  .bul p.hata {{ color: var(--danger); }}
  .step.secili .no {{ background: var(--accent); color: var(--accent-ink); border-color: transparent; }}
  .tools {{ font-size: var(--fs-s); color: var(--text-2); max-width: 90ch; }}
  .tools b {{ color: var(--text); font-weight: 600; }}

  section.block {{ padding-top: var(--s7); }}
  .later {{ display: grid; gap: var(--s3); margin: 0; padding: 0; list-style: none; max-width: 65ch; }}
  .later li {{ display: grid; gap: 2px; }}
  .later span {{ font-size: var(--fs-s, .9rem); color: var(--text-2); text-wrap: pretty; }}
  section.block > header {{ display: grid; gap: var(--s2); margin-bottom: var(--s2); }}
  section.block > header p {{ max-width: 65ch; color: var(--text-2); text-wrap: pretty; }}

  .step {{
    display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); grid-template-rows: auto 1fr; gap: var(--s4) var(--s6); align-items: start;
    padding-block: var(--s6); border-top: 1px solid var(--border); scroll-margin-top: var(--s3);
  }}
  .step figure {{ grid-column: 1; grid-row: 1 / 3; }}
  .step header, .step .body {{ grid-column: 2; }}
  .step:first-of-type {{ border-top: 0; }}
  /* Çizimler beyaz zeminde: kılavuz kâğıdı gibi açık bir kart, beyaz zemin kâğıt tonuna karışır */
  .step figure {{ margin: 0; border-radius: var(--r-l); background: oklch(0.955 0.006 260); overflow: hidden; aspect-ratio: 1600 / 1000; box-shadow: var(--shadow); }}
  .step figure a {{ display: block; height: 100%; cursor: zoom-in; }}
  .step img {{ display: block; width: 100%; height: 100%; mix-blend-mode: multiply; }}
  .step .body {{ display: grid; gap: var(--s4); align-content: start; min-width: 0; }}
  .step header {{ display: grid; grid-template-columns: 48px 1fr; gap: var(--s3); align-items: center; }}
  .step .no {{
    width: 48px; height: 48px; border-radius: 50%; display: grid; place-items: center;
    background: var(--surface-2); border: 1px solid var(--border-strong); font-weight: 700; font-size: var(--fs-m);
  }}
  .step .eyebrow {{ font-size: var(--fs-xs); color: var(--text-3); }}
  .step h3 {{ font-size: var(--fs-l); margin-top: 2px; text-wrap: balance; }}
  .step .where {{ font-size: var(--fs-s); color: var(--accent); }}
  .step .do {{ color: var(--text); max-width: 60ch; text-wrap: pretty; }}
  .bom {{ list-style: none; margin: 0; padding: 0; display: grid; gap: 4px; font-size: var(--fs-s); color: var(--text-2); }}
  .bom li {{ display: grid; grid-template-columns: 3.4em 1fr; gap: var(--s2); }}
  .bom b {{ text-align: right; color: var(--text); font-weight: 600; font-variant-numeric: tabular-nums; }}
  .notes {{ margin: 0; display: grid; gap: var(--s3); font-size: var(--fs-s); }}
  .notes div {{ display: grid; grid-template-columns: 20px 1fr; column-gap: var(--s2); }}
  .notes svg {{ width: 18px; height: 18px; margin-top: 1px; grid-row: span 2; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; color: var(--text-3); }}
  .notes dt {{ font-size: var(--fs-xs); font-weight: 600; color: var(--text-3); }}
  .notes dd {{ margin: 0; color: var(--text-2); max-width: 60ch; hyphens: auto; }}
  .notes .dikkat svg, .notes .dikkat dt {{ color: var(--danger); }}
  .notes .kontrol svg, .notes .kontrol dt {{ color: var(--ok); }}
  .subs {{ font-size: var(--fs-s); color: var(--text-2); }}
  .subs summary {{ display: inline-flex; align-items: center; gap: 6px; min-height: 44px; cursor: pointer; color: var(--text); }}
  .subs ol {{ margin: 0; padding-left: 1.8em; display: grid; gap: 4px; }}
  .subs ol li::marker {{ font-variant-numeric: tabular-nums; color: var(--text-3); }}
  .subs .t {{ color: var(--text-3); font-size: var(--fs-xs); }}
  .subs .t::after {{ content: " ·"; }}
  .subs .q {{ color: var(--text-3); font-variant-numeric: tabular-nums; }}
  .subs::details-content {{ block-size: 0; overflow: clip; transition: block-size 220ms var(--ease-out), content-visibility 220ms allow-discrete; }}
  .subs[open]::details-content {{ block-size: auto; }}
  .step .btn {{ justify-self: start; }}
  @media (max-width: 860px) {{
    .step {{ grid-template-columns: 1fr; grid-template-rows: none; gap: var(--s4); }}
    .step figure, .step header, .step .body {{ grid-column: 1; grid-row: auto; }}
  }}
  @media (prefers-reduced-motion: reduce) {{ .subs::details-content, .idx a {{ transition: none; }} }}

  .done {{ margin-top: var(--s6); padding-block: var(--s7); border-top: 1px solid var(--border); display: grid; gap: var(--s3); justify-items: start; }}
  .done p {{ max-width: 60ch; color: var(--text-2); }}
  .done .row {{ display: flex; flex-wrap: wrap; gap: var(--s3); margin-top: var(--s2); }}
  footer {{ padding-block: var(--s6) var(--s7); font-size: var(--fs-xs); color: var(--text-3); max-width: 90ch; }}
</style>
</head>
<body>
<main class="wrap">
  <nav class="crumbs" aria-label="Konum"><a href="index.html">Zifyr</a> / Montaj kılavuzu</nav>

  <div class="hero">
    <h1>Zifyr’i {n_m} adımda kur, {n_s} adımda sök</h1>
    <p>Her modül önce tezgâhta, kendi altlığında kurulur ve tek başına denenir; sonra tek parça taşınır, iskelete vidalanır, en son fişi takılır. Işıklar ve sensörler iskelettedir: gövde panelleri boş kabuktur ve en son gelir. İskelet şasiye inerken tek fiş kendiliğinden oturur.</p>
    <ul class="facts">
      <li><b>{n_mod} modül</b><span>tezgâhta kurulur, araçsız denenir</span></li>
      <li><b>1 fiş</b><span>gövde ile şasi arasında: X0, kör geçme, kablosuz</span></li>
      <li><b>{n_saha} saha kablosu</b><span>araç üstünde takılan; uçları fişine kadar park klipsinde</span></li>
      <li><b>0 kablo</b><span>panellerde: tek panel yalnız vidalarıyla çıkar</span></li>
    </ul>
    <a class="btn primary" href="3d.html#montaj-adim-1">3D’de parça parça izle</a>
  </div>

  <nav class="idx" aria-label="Adımlar">
    <form class="bul" id="bul">
      <label for="kod">Etiketteki kod</label>
      <div><input id="kod" name="k" placeholder="K03" maxlength="4" autocomplete="off" autocapitalize="characters" spellcheck="false" aria-describedby="bulunan"><button class="btn" type="submit">Adımı aç</button></div>
      <p id="bulunan" role="status">Kablo K, kart E, modül M ile başlar.</p>
    </form>
    <div><span class="lbl">Montaj</span>{idx_m}</div>
    <div><span class="lbl">Söküm</span>{idx_s}</div>
    <p class="tools"><b>Gerekenler:</b> {aletler}.</p>
  </nav>

  <section class="block" id="montaj" aria-labelledby="hMontaj">
    <header>
      <h2 id="hMontaj">Montaj: tezgâhtan araca</h2>
      <p>Sıra: şasi, iskelet, modüller (tezgâhta) → modüller iskelete → panelsiz deneme → iskelet şasiye → alt taban → paneller → kapaklar → pil. Her alt adımın başında ne yapıldığı yazar: tak, modülü oturt, vidala, kablo, fiş, dene.</p>
    </header>{montaj}
  </section>

  <section class="block" id="sokum" aria-labelledby="hSokum">
    <header>
      <h2 id="hSokum">Söküm: bakım için kısa yol</h2>
      <p>Tam söküm montajın tersidir. Bakımda çoğu zaman bu kadarı yeter: pil, tek panel, alt taban, gövde. Hiçbir kablo kesilmez.</p>
    </header>{sokum}
  </section>

  <section class="block" id="sonra" aria-labelledby="hSonra">
    <header>
      <h2 id="hSonra">Sonradan eklenebilir</h2>
      <p>Başlangıç sürümünde bu parçalar yok; bağlantı yerleri hazır, gövde sökülmeden eklenir.</p>
    </header>
    <ul class="later">{sonra}</ul>
  </section>

  <section class="done" aria-labelledby="hBitti">
    <h2 id="hBitti">Araç hazır</h2>
    <p>Son kontrolde V bandı ortadan açılıyor, bütün ışıklar yanıyor ve direksiyon dönüyorsa montaj tamam. Sıra ilk sürüşte.</p>
    <div class="row"><a class="btn primary" href="surus.html">Test alanında sürüşü dene</a><a class="btn" href="index.html">Zifyr sayfasına dön</a></div>
  </section>

  <footer>Çizimler Blender v3 modelinden üretilir (<code>blender/v3/tools/montaj_adimlari.sh</code>); adım sırası 3D sayfadaki Montaj görünümüyle aynıdır ve <code>blender/v3/tools/montaj_test.py</code> ile denetlenir (tutunma, takılış yolu, alet erişimi, kablo uçları). Mimari: <a href="mimari-tur3.md">mimari-tur3.md</a>.</footer>
</main>
<script>
  const kutu = document.getElementById('kod'), soz = document.getElementById('bulunan');
  function ac(ham) {{
    const m = /^([MEK])0*(\d{{1,2}})$/.exec(ham.toLocaleUpperCase('en').replace(/[^A-Z0-9]/g, '')), k = m && m[1] + m[2].padStart(2, '0');
    const a = k && document.querySelector('[data-kod~="' + k + '"]');
    document.querySelector('.step.secili')?.classList.remove('secili');
    soz.classList.toggle('hata', !a);
    kutu.setAttribute('aria-invalid', String(!a));
    if (!a) {{ soz.textContent = k ? k + ' bu kılavuzda yok. Etikete yeniden bak.' : 'Kod bir harf ve iki rakamdır, örneğin K03.'; return; }}
    kutu.value = k;
    soz.textContent = k + ': ' + a.querySelector('.eyebrow').textContent + ', ' + a.querySelector('h3').textContent;
    a.classList.add('secili');
    location.replace('#' + a.id);
  }}
  document.getElementById('bul').addEventListener('submit', (e) => {{ e.preventDefault(); ac(kutu.value); }});
  const ilk = new URLSearchParams(location.search).get('k');
  if (ilk) ac(ilk);
</script>
</body>
</html>
'''.format(n_m=len(MONTAJ), n_s=len(SOKUM), n_mod=N_MOD, n_saha=N_SAHA, idx_s=idx(SOKUM), idx_m=idx(MONTAJ), aletler=E(', '.join(kucuk(x[0]) + x[1:] for x in aletler)),
           sokum=''.join(adim_html(a, ADIMLAR.index(a) + 1) for a in SOKUM),
           sonra=''.join('<li><b>%s</b><span>%s</span></li>' % (E(x['ad']), E(x['yer'])) for x in SONRA),
           montaj=''.join(adim_html(a, ADIMLAR.index(a) + 1) for a in MONTAJ))
with open(P_HTML + '.tmp', 'w', encoding='utf-8') as f:
    f.write(SAYFA)
os.replace(P_HTML + '.tmp', P_HTML)
print('montaj.html: %d adım, %d KB' % (len(ADIMLAR), len(SAYFA.encode()) // 1024))
