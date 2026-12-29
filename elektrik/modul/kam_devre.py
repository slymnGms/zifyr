"""Kamera modülünün üç küçük kartı: KAM_FIS (fiş ve besleme), KAM_YUVA (ön ve sol kameranın tabanı) ve KAM_UST (tabanın üstünde, kat levhasının öbür yanında duran iki yuva). Belge: ../kam-kartlari-sema.md
Denetim ve --yaz modul_devre.py'dedir. Düşürücü ../kamera/kamera_devre.py'dekinin aynısıdır; hesabı da oradan alınır. Hiçbiri üretilmedi, uzman gözü bekliyor."""
import importlib.util, os, sys
BU = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(BU, '..', 'bolge'), os.path.join(BU, '..', 'kamera')]
import bolge_devre as BD
from kamera_parca import PARCA as KP
from parcalar import KILIF, PARCA, e
KILIF.update({'MF 1x2Y': (10.8, 11, 1), 'NF 2x4Y dar': (11.6, 14.4, 1), 'SRP6060FA': (7, 7.2, 0), 'SO-8EP': (7.5, 5.5, 0), 'tel 2x4': (8, 4, 1), 'tel 2x4 üst': (8, 4, 0), 'tel 1x11': (27.4, 2, 1)})
for d in ('AP64350', '5.6uH', 'AP2171W', '1u 0402', '47p 0402', '3n3 0402', '118k 1% 0402', '21k5 1% 0402', '200k 1% 0402', '15k 1% 0402', '2k2 0402', '100k 0402', 'SMBJ18A', 'SMBJ5.0A'):
    if d not in PARCA: n, kl, usd, kay = KP[d]; e(d, n, {'R0402': '0402', 'C0402': '0402'}.get(kl, kl), usd, kay)
e('43650-0200', '43650-0200', 'MF 1x2Y', None, 'Molex Micro-Fit 3.0, yatık, kilitli; netlistteki dik 43650-0215’in yatığı, modeldeki ağız öne bakar. Karşısı 43645-0200; stok bakılmadı [?]', fis='vh')
e('tel sırası 1x11', '(delik) 2,54 mm', 'tel 1x11', 0, 'modüle giden kısa teller lehimlenir', fis='baslik'); e('tel 2x4', '(delik) 2,0 mm', 'tel 2x4', 0, 'taban ile üst kart arası 15 mm tel'); e('tel 2x4 üst', '(ped) 2,0 mm', 'tel 2x4 üst', 0, 'üst kartın alt yüzü')
NOT_K = '1 A akım sınırı; EN girişe bağlı, arıza geçince kendini toparlar'


def anahtar(k, ref, giris, cikis):
    k.p(ref, 'AP2171W', {1: cikis, 2: 'GND', 3: 'NC', 4: giris, 5: giris}, NOT_K); k.C('1u 0402', giris, not_=ref + ' girişinin dibinde'); k.C('22u 10V', cikis)


def esd(k, ref, ad, a='DN', b='DP'): k.p(ref, 'USBLC6-2SC6', {1: ad + '_' + a, 2: 'GND', 3: ad + '_' + b, 4: ad + '_' + b, 5: 'V5_' + ad, 6: ad + '_' + a}, 'ESD; hatlar içinden düz geçer')


def kam_fis():
    k = BD.Kart('KAM_FIS', 34, 36); R, C, p = k.R, k.C, k.p
    k.fis('K_PI', '43650-0200', 'VBAT_PI GND', not_='ANA KART’tan 12 V; sigortası F8'); p('D1', 'SMBJ18A', {1: 'VBAT_PI', 2: 'GND'}, '1 katot; ters bağlantıda iletir, F8 atar')
    p('U1', 'AP64350', {1: 'BOOT', 2: 'VBAT_PI', 3: 'NC', 4: 'RT', 5: 'FB', 6: 'COMP', 7: 'GND', 8: 'SW', 9: 'GND'}, '3 (EN) boş = açık; 9 = alt pad')
    C('10u 50V', 'VBAT_PI'); C('10u 50V', 'VBAT_PI'); C('100n 50V', 'VBAT_PI', not_='2. bacağın dibinde'); C('100n 50V', 'BOOT', 'SW'); p('L1', '5.6uH', {1: 'SW', 2: 'V5_KAM'})
    for _ in range(3): C('22u 10V', 'V5_KAM')
    R('118k 1% 0402', 'V5_KAM', 'FB'); R('21k5 1% 0402', 'FB', 'GND', not_='5,19 V'); R('15k 1% 0402', 'COMP', 'COMP_R'); C('3n3 0402', 'COMP_R'); C('47p 0402', 'COMP'); R('200k 1% 0402', 'RT', 'GND', not_='500 kHz')
    p('D2', 'SMBJ5.0A', {1: 'V5_KAM', 2: 'GND'}, '1 katot; düşürücü kısa devre olursa modülü ve kameraları korur'); p('LD1', 'LED yeşil', {1: 'LD1_A', 2: 'GND'}, '5 V var'); R('2k2 0402', 'V5_KAM', 'LD1_A')
    for a, q, d in (('SAG', 'Q1', 'D3'), ('ARKA', 'Q2', 'D4')): anahtar(k, q, 'V5_KAM', 'V5_' + a); esd(k, d, a, *(('DP', 'DN') if a == 'ARKA' else ())); k.fis('K_' + a, 'NF 1x4 yatık', '{0}_DP {0}_DN GND V5_{0}'.format(a), not_=a + ' kamera')
    k.fis('K_KAM', 'NF 2x4 R yatık', 'ON_DN GND V5_KAM SOL_DP ON_DP GND V5_KAM SOL_DN', not_='yuva kartına. Netlistte V5_KY: yuva kartının 5 V’u bu kartta V5_KAM bakırıdır')
    k.fis('J_KAMB', 'tel sırası 1x11', 'V5_KAM GND GND ON_DP ON_DN SOL_DP SOL_DN SAG_DP SAG_DN ARKA_DN ARKA_DP', not_='modüle kısa tellerle; 12 ve 13 boş, delinmedi. Modülün pinleri ölçülmeden bağlanmaz')
    return k


def kam_yuva():
    k = BD.Kart('KAM_YUVA', 28.7, 27); k.fis('K_KAM', 'NF 2x4 R yatık', 'ON_DN GND V5_KY SOL_DP ON_DP GND V5_KY SOL_DN', not_='alt yüzde, ağzı arkaya'); anahtar(k, 'Q1', 'V5_KY', 'V5_ON'); anahtar(k, 'Q2', 'V5_KY', 'V5_SOL')
    k.fis('J_UST', 'tel 2x4', LINK, not_='üst karta 15 mm tel'); return k


def kam_ust():
    k = BD.Kart('KAM_UST', 14.8, 11.8); k.fis('J_ALT', 'tel 2x4 üst', LINK, not_='alt yüzde; tabandaki aynı numaralı deliğin tam üstünde')
    for a, d in (('ON', 'D1'), ('SOL', 'D2')): k.fis('K_' + a, 'NF 1x4', '{0}_DP {0}_DN GND V5_{0}'.format(a), not_=a + ' kamera'); esd(k, d, a)
    return k


LINK = 'SOL_DN SOL_DP ON_DN ON_DP V5_SOL GND GND V5_ON'
KAM = {'KAM_FIS': kam_fis, 'KAM_YUVA': kam_yuva, 'KAM_UST': kam_ust}
AYNI = {'V5_KY': 'V5_KAM'}                                                    # netlistteki R_KY bakırdır: KAM_FIS'te iki ad tek ağ


def guc(i_kam=.5, i_modul=.8, vin=(9.9, 11.1, 12.6), verim=.92, tja=(45., 67.5), ta=45.):
    """kamera_devre.guc ile aynı hesap; yük = dört kamera + modül. A, W, °C. verim ve tja'nın 1,5 katı (T)."""
    v = .8 * (1 + 118 / 21.5); I = 4 * i_kam + i_modul; dal = (max(vin) - v) * v / (max(vin) * 450e3 * 5.6e-6 * .8); kayip = v * I * (1 / verim - 1); ic = kayip - I * I * .0158
    return dict(v=v, vmin=.792 * (1 + 116.82 / 21.715), vmax=.808 * (1 + 119.18 / 21.285), I=I, giris_A={x: v * I / verim / x for x in vin}, tepe=I + dal / 2, kayip_W=kayip, yonga_W=ic, yonga_C=[ta + ic * t for t in tja])


def denetle(n):
    h = []; F = {f['ad']: f for f in n['fisler']}; U = {(f['ad'], u): {str(p['no']): 'NC' if p['hat'] == 'BOS' else p['hat'] for p in f[u]['pimler']} for f in n['fisler'] for u in 'ab'}
    es = lambda ad, b: {k: AYNI.get(v, v) for k, v in b.items()} if ad == 'KAM_FIS' else b
    for ad, L in (('KAM_FIS', ('K_PI', 'K_SAG', 'K_ARKA', 'K_KAM', 'J_KAMB')), ('KAM_YUVA', ('K_KAM',)), ('KAM_UST', ('K_ON', 'K_SOL'))):
        P = KAM[ad]().P
        for r in L:
            nk = 'KAM_YUVA' if ad == 'KAM_UST' else ad; u = [u for u in 'ab' if F[r][u]['kart'] == nk]
            if len(u) != 1: h.append('UC %s %s' % (ad, r)); continue
            bek = es(ad, U[r, u[0]]); var = {**P[r]['bacak'], **({'12': 'NC', '13': 'NC'} if r == 'J_KAMB' else {})}
            if bek != var: h.append('FARK %s %s: %s, kartta %s' % (ad, r, bek, var))
            if PARCA[P[r]['deger']]['fis'] != F[r]['aile']: h.append('AILE %s %s' % (ad, r))
    for ad, f in KAM.items():
        P = f().P
        for r, q in P.items():
            s = set(q['bacak'].values())
            if 'VBAT_PI' in s and s - {'VBAT_PI', 'GND'} and r != 'U1': h.append('12 V başka hatta değiyor: ' + r)
            if q['deger'] == 'AP2171W' and (q['bacak']['4'] != q['bacak']['5'] or q['bacak']['1'] == q['bacak']['5']): h.append('anahtar: ' + r)
            if q['deger'] == 'USBLC6-2SC6' and (q['bacak']['1'] != q['bacak']['6'] or q['bacak']['3'] != q['bacak']['4'] or q['bacak']['2'] != 'GND'): h.append('ESD: ' + r)
        for ag, d in (('VBAT_PI', 'SMBJ18A'), ('V5_KAM', 'SMBJ5.0A')):
            if ad == 'KAM_FIS' and not any(v['deger'] == d and v['bacak'] == {'1': ag, '2': 'GND'} for v in P.values()): h.append('darbe emici: ' + ag)
    if kam_yuva().P['J_UST']['bacak'] != kam_ust().P['J_ALT']['bacak']: h.append('taban – üst kart telleri')
    g = guc(); sin = [p['i_max'] for p in F['K_PI']['b']['pimler'] if p['hat'] == 'VBAT_PI'][0]
    if g['giris_A'][9.9] > sin or g['I'] > 3.5 or g['tepe'] > 4.25: h.append('AKIM düşürücü: %s' % g)
    return h
