/* Zifyr Tanı: ölçülen parçalar (../../tani.md). Her parçanın adı, kartı, soketi, 3B yeri, ölçümleri, normal aralığı ve arıza kodları burada, tek yerdedir.
   Ölçüm anahtarı pi/tani.py'nin yolladığıdır. nor: normal aralık · kr: bunun dışı kritik (null: o yönde sınır yok). Sınırlar koruma.py ve DTC_TABLE ile aynıdır,
   tests/test_tani_urun.py karşılaştırır. Ekrana ya da 3B'ye dokunmaz; node ile de çalışır. */
const S = { F: 'Ön kart', M: 'Ana kart', R: 'Arka kart', YL: 'Sol yan kart', YR: 'Sağ yan kart', G: 'Güç kartı', PI: 'Raspberry Pi 5', K: 'Kamera modülü', B: 'Motor kartı' };
export const YANKI = { clear: 'engel yok', near: 'çok yakın', skip: 'ölçülmedi', fault: 'yanıt vermiyor', absent: 'takılı değil', lost: 'veri yok', kit: 'kitin paneli önünde' };
const ZEMIN = { zemin: 'zemin var', bosluk: 'boşluk', yok: 'ölçmüyor', takili_degil: 'takılı değil' };

/* ---------- Katmanlar ---------- */
export const GRUPLAR = [['Algılama', ['park', 'zemin', 'kamera']], ['Hareket', ['teker', 'ivme']], ['Güç', ['guc', 'isi']], ['Elektronik', ['can', 'ag', 'islemci', 'isik']], ['Durum', ['ariza']]];
export const KATMAN = { park: 'Park sensörleri', zemin: 'Zemin sensörleri', kamera: 'Kameralar', teker: 'Teker ve direksiyon', ivme: 'İvme ve dönme', guc: 'Pil ve akım', isi: 'Sıcaklık',
  can: 'CAN hattı', ag: 'Bağlantı', islemci: 'İşlemci', isik: 'Işıklar', ariza: 'Arızalar' };

const o = (k, ad, b, n, ek) => ({ k, ad, b, n, ...ek });
const C = (k, ad, nor, kr) => o(k, ad, '°C', 0, { nor: [null, nor], kr: [null, kr] });
const park = (id, ad, kart, soket, kod, coz) => ({ id: 'park.' + id, ad, katman: ['park'], kart: S[kart], soket, nokta: 'park_' + id, dugum: ['park_' + id], coz,
  kod: [kod, id[0] === 'S' ? 'C-074' : 'C-073'], olcum: [o('park.' + id, 'Engel', 'cm', 0, { carp: 100, nor: [0.3, null], kr: [0.15, null], aralik: 'Engel 30 cm’den uzakta. Sensör 3–150 cm arasını ölçer', st: 'park_st.' + id })] });
const kart = (z, id, ad, soket, dugum, kodlar, coz) => ({ id, ad, katman: ['can', 'isi'], kart: ad, soket, dugum: [dugum], coz, kod: kodlar, olcum: [
  C(`kart.${z}.c`, 'Kart sıcaklığı', 60, 75), o(`kart.${z}.kayip`, 'Kayıp mesaj', '%', 1, { nor: [null, 1], kr: [null, 5], acik: 'CAN dinlenirken ölçülür' }),
  o(`kart.${z}.yas`, 'Son ses', 'ms', 0, { nor: [null, 400], kr: [null, 1000] }), o(`kart.${z}.hata`, 'Hat hatası', '', 0, { nor: [null, 0], acik: 'CAN dinlenirken ölçülür' }),
  o(`kart.${z}.durum`, 'Kartın hâli', '', 0, { yazi: true }), o(`kart.${z}.surum`, 'Yazılım', '', 0, { yazi: true, kimlik: true })] });

/* Katman açılınca parlayan kablolar: kod netlist.json'daki fişin adıdır, yolu modelin kendisindedir (zifyr_v3.json → kablo). Bir kablo iki katmanda olabilir */
export const KABLO = {
  park: ['F_EK', 'F_P1', 'F_P4', 'F_PL', 'F_PR', 'R_EK', 'R_P1', 'R_P4', 'R_PL', 'R_PR', 'X3L', 'X3R', 'YL_P1', 'YL_P2', 'YR_P1', 'YR_P2'], zemin: ['F_EK', 'R_EK'], kamera: ['K_ON', 'K_ARKA', 'K_SOL', 'K_SAG', 'K_KAM', 'K_ETH', 'K_PI'],
  teker: ['J_HALL', 'J_STEER', 'K_MOTOR', 'J_ESCS'], ivme: [], guc: ['J_BAT', 'J_BAL', 'J_ESC', 'M_A', 'M_B', 'M_C', 'K_BEYIN', 'K_PI', 'X5'], isi: ['J_NTC', 'J_ISIE', 'J_ISIM'], can: ['X1', 'X2'], ag: ['K_GPS'], islemci: ['K_BEYIN', 'K_ETH', 'X6'],
  isik: ['F_L1', 'X7', 'X3L', 'X3R', 'YL_LED', 'YR_LED', 'X4L', 'X4R', 'R_L4', 'R_HALKA'], ariza: [] };
/* Akımın ve verinin izlediği kablolar, sırayla. '-': kablo ters yönde okunur */
export const HAT = { akim: ['J_BAT', '-J_ESC', 'M_B'], sarj: ['-X5', '-J_BAT'], olcusuz: [['K_BEYIN'], ['K_PI']], canF: ['X1'], canR: ['X2'] };

/* ---------- Parçalar ---------- */
export const PARCALAR = [
  park('F1', 'Ön park sensörü F1', 'F', 'F_EK', 'C-061', 'sF1'), park('F2', 'Ön park sensörü F2', 'F', 'F_EK', 'C-062', 'sF2'),
  park('F3', 'Ön park sensörü F3', 'F', 'F_EK', 'C-063', 'sF3'), park('F4', 'Ön park sensörü F4', 'F', 'F_EK', 'C-064', 'sF4'),
  park('SFR', 'Sağ ön yan sensör', 'YR', 'YR_P1', 'C-068', 'sSFR'), park('SRR', 'Sağ arka yan sensör', 'YR', 'YR_P1', 'C-067', 'sSRR'),
  park('R4', 'Arka park sensörü R4', 'R', 'R_EK', 'C-072', 'sR4'), park('R3', 'Arka park sensörü R3', 'R', 'R_EK', 'C-071', 'sR3'),
  park('R2', 'Arka park sensörü R2', 'R', 'R_EK', 'C-070', 'sR2'), park('R1', 'Arka park sensörü R1', 'R', 'R_EK', 'C-069', 'sR1'),
  park('SRL', 'Sol arka yan sensör', 'YL', 'YL_P1', 'C-066', 'sSRL'), park('SFL', 'Sol ön yan sensör', 'YL', 'YL_P1', 'C-065', 'sSFL'),
  ...[['on', 'Ön zemin sensörü', S.F, 'F_EK', 'C-081', 'dusme_on'], ['arka', 'Arka zemin sensörü', S.R, 'R_EK', 'C-082', 'dusme_arka']].map(([k, ad, kt, sk, kod, coz]) => (
    { id: 'zemin.' + k, ad, katman: ['zemin'], kart: kt, soket: sk, dugum: ['zemin_' + k], coz, kod: [kod], olcum: [o('zemin.' + k, 'Zemine uzaklık', 'cm', 1, { carp: 100, st: 'zemin_st.' + k, soz: ZEMIN, aralik: 'Zemin görülüyor' })] })),
  { id: 'kamera.on', ad: 'Ön kamera', katman: ['kamera'], kart: S.K, soket: 'K_ON', nokta: 'cam_front', dugum: ['camera_front'], coz: 'kamera_on', kod: ['C-051', 'C-055'], kamera: 'on',
    olcum: [o('kamera.on', 'Görüntü', '', 0, { yazi: true, yok: 'görüntü gelmiyor' }), o('fov.on', 'Görüş açısı', '°', 0)] },
  { id: 'kamera.arka', ad: 'Park kamerası', katman: ['kamera'], kart: S.K, soket: 'K_ARKA', nokta: 'cam_rear', dugum: ['camera_rear'], coz: 'kamera_arka', kod: ['C-052', 'C-056'], kamera: 'arka',
    olcum: [o('kamera.arka', 'Görüntü', '', 0, { yazi: true, yok: 'görüntü gelmiyor' }), o('fov.arka', 'Görüş açısı', '°', 0)] },
  ...[['sol', 'Sol yan kamera', 'L'], ['sag', 'Sağ yan kamera', 'R']].map(([k, ad, y]) => ({ id: 'kamera.' + k, ad, katman: ['kamera'], kart: S.K, soket: k === 'sol' ? 'K_SOL' : 'K_SAG', dugum: ['yan_kamera_' + y], coz: 'pi', kod: [],
    olcum: [o('kamera.' + k, 'Görüntü', '', 0, { yazi: true, yok: 'bu kayıtta yok' })] })),
  { id: 'teker', ad: 'Teker sensörü', katman: ['teker'], kart: S.B, soket: 'J_HALL', dugum: ['hall_sensor'], coz: 'teker_sensoru', kod: ['P-031'],
    olcum: [o('hiz', 'Hız', 'km/sa', 1), o('yol', 'Gidilen yol', 'm', 1)] },
  { id: 'direksiyon', ad: 'Direksiyon servosu', katman: ['teker'], kart: S.G, soket: 'J_STEER', dugum: ['steering'], coz: 'direksiyon', kod: ['P-052', 'C-010', 'C-011', 'U-010'],
    olcum: [o('dir', 'Direksiyon komutu', '°', 1, { nor: [-24, 24], isaret: true }), o('dir_istek', 'Sürücünün isteği', '%', 0, { isaret: true }), o('servo_a', 'Servo akımı', 'A', 1, { yok: 'Bu araçta ölçülmüyor' }),
      o('dir_geri', 'Gerçek açı', '°', 1, { olcumsuz: 'Servoda konum geri bildirimi yok' })] },
  { id: 'ivme', ad: 'İvme ve dönme sensörü', katman: ['ivme'], kart: S.M, soket: 'kart üstünde', yer: [3, 9.4, 0.6], dugum: [], coz: 'ana_kart', kod: ['U-001'],
    olcum: [o('imu.ax', 'İleri ivme', 'g', 2, { isaret: true }), o('imu.ay', 'Yanal ivme', 'g', 2, { isaret: true }), o('imu.az', 'Dikey ivme', 'g', 2, { nor: [0.5, 1.6] }), o('imu.gz', 'Dönme hızı', '°/sn', 0, { isaret: true }),
      o('imu.pitch', 'Eğim', '°', 1, { isaret: true, nor: [-25, 25] }), o('imu.roll', 'Yatma', '°', 1, { isaret: true, nor: [-25, 25] }), o('imu.gt', 'Darbe', 'g', 1, { kr: [null, 2.5] })] },
  { id: 'pil', ad: 'Pil', katman: ['guc', 'isi'], kart: S.G, soket: 'J_BAT, J_BAL, J_NTC', dugum: ['battery_lipo'], coz: 'pil', kod: ['P-010', 'P-011', 'P-012', 'P-013'], olcum: [
    o('pil.v', 'Gerilim', 'V', 1, { nor: [10.5, 12.65], kr: [9.9, null] }), o('pil.pct', 'Doluluk', '%', 0, { nor: [20, null], kr: [10, null] }), C('pil.c', 'Sıcaklık', 55, 60),
    ...[1, 2, 3].map((i) => o('pil.h' + i, i + '. hücre', 'V', 2, { nor: [3.5, 4.25], kr: [3.3, null] })), o('pil.mah', 'Harcanan', 'mAh', 0)] },
  { id: 'guc', ad: 'Güç kartı', katman: ['guc'], kart: S.G, soket: 'X0', dugum: ['guc_karti'], coz: 'guc_karti', kod: ['P-021', 'P-053', 'P-054', 'P-055', 'U-011'],
    olcum: [o('pil.a', 'Çekilen akım', 'A', 1, { nor: [null, 30], kr: [null, 50] }), o('pil.w', 'Güç', 'W', 0)] },
  { id: 'hat5v', ad: '5 V hatları', katman: ['guc'], kart: S.PI, soket: 'J_PI', dugum: ['pi_serit'], coz: 'pi_guc', kod: ['P-040', 'P-050', 'P-051'],
    olcum: [o('hat5v.v', '5 V gerilimi', 'V', 2, { olcumsuz: 'Bu hatta gerilim ölçen devre yok' }), o('isik.hatA', 'Işık hattı A', 'A', 1, { nor: [null, 8], hesap: true }), o('isik.hatB', 'Işık hattı B', 'A', 1, { nor: [null, 12], hesap: true })] },
  { id: 'esc', ad: 'Motor sürücüsü', katman: ['guc', 'isi'], kart: 'Güç ve motor kartı', soket: 'J_ESC, J_ESCS', dugum: ['esc', 'ntc_esc'], coz: 'esc', kod: ['P-030'], olcum: [C('isi.esc', 'Sıcaklık', 70, 85), o('esc', 'Hâli', '', 0, { yazi: true })] },
  { id: 'motor', ad: 'Motor', katman: ['guc', 'isi'], kart: 'Motor sürücüsü', soket: 'M_A, M_B, M_C, J_HALL', dugum: ['motor_4074', 'ntc_motor'], coz: 'motor', kod: ['P-031'],
    olcum: [C('isi.motor', 'Sıcaklık', 80, 95), o('gaz', 'Uygulanan gaz', '%', 0), o('gaz_istek', 'Sürücünün isteği', '%', 0)] },
  kart('F', 'kart.F', 'Ön kart', 'X1', 'zone_F', ['U-031', 'P-061', 'P-064', 'P-080'], 'on_kart'),
  kart('M', 'kart.M', 'Ana kart', 'X0, X1, X2', 'ana_kart', ['U-032', 'U-037', 'P-062', 'P-065', 'P-081'], 'ana_kart'),
  kart('R', 'kart.R', 'Arka kart', 'X2', 'zone_R', ['U-033', 'P-063', 'P-066', 'P-082'], 'arka_kart'),
  { id: 'hat', ad: 'CAN hattı', katman: ['can'], kart: S.M, soket: 'X1, X2', yer: [2.4, 6.6, 11], dugum: ['kb_kat_X1', 'kb_kat_X2'], coz: 'hat_on', kod: ['U-034', 'U-035'],
    olcum: [o('can.yuk', 'Hattın doluluğu', '%', 0, { nor: [null, 70], kr: [null, 90] }), o('can.atlanan', 'Atlanan ışık karesi', '', 0), o('kopru.dusen', 'Pi’ye ulaşmayan', '', 0, { nor: [null, 0] }), o('kopru.bozuk', 'Bozuk paket', '', 0, { nor: [null, 0] }),
      o('kopru.tur', 'Kartın en uzun turu', 'ms', 0, { nor: [null, 110], kr: [null, 200] })] },
  { id: 'wifi', ad: 'Wi-Fi', katman: ['ag'], kart: S.PI, soket: 'kart üstünde', yer: [-3.4, 9.6, -9.4], dugum: [], coz: 'pi', kod: ['U-030'], olcum: [
    o('ag.gecikme', 'Gecikme', 'ms', 0, { nor: [null, 150], kr: [null, 400], yok: 'Sürüş ekranı bağlıyken ölçülür' }), o('ag.kayip', 'Kayıp', '%', 0, { nor: [null, 5], kr: [null, 30], yok: 'Sürüş ekranı bağlıyken ölçülür' }),
    o('ag.sinyal', 'Sinyal', 'dBm', 0, { nor: [-75, null], isaret: true })] },
  { id: 'gps', ad: 'GPS alıcısı', katman: ['ag'], kart: S.M, soket: 'K_GPS', dugum: ['gnss_modul'], coz: 'ana_kart', kod: [], olcum: [o('gps.uydu', 'Uydu', '', 0, { nor: [5, null] }), o('gps.hdop', 'Yatay hata çarpanı', '', 1, { nor: [null, 2.5] })] },
  { id: 'pi', ad: 'Raspberry Pi 5', katman: ['islemci', 'isi'], kart: S.PI, soket: 'J_PI, K_BEYIN', dugum: ['pi5'], coz: 'pi', kod: ['P-040', 'P-041', 'U-020', 'U-022'], olcum: [
    C('pi.c', 'Sıcaklık', 80, 85), o('pi.cpu', 'İşlemci yükü', '%', 0, { nor: [null, 85] }), o('pi.bellek', 'Dolu bellek', '%', 0, { nor: [null, 85], kr: [null, 95] }), o('pi.fan', 'Pi fanı', 'dev/dk', 0)] },
  { id: 'fan', ad: 'Emiş fanı', katman: ['islemci'], kart: S.M, soket: 'X6', dugum: ['fan_emis'], coz: 'fan', kod: ['P-068'], olcum: [o('kart.M.devir', 'Devir', 'dev/dk', 0), o('kart.M.fan', 'Fan komutu', '%', 0)] },
  { id: 'isik.on', ad: 'Ön ve kaput ışıkları', katman: ['isik'], kart: 'Ön ve ana kart', soket: 'F_L1, X7', dugum: ['led_v', 'led_hood', 'led_intake'], yer: [0, 7.4, 25.4], coz: 'isik_on', kod: ['P-050'], olcum: [o('isik.hatA', 'Hat A akımı', 'A', 1, { nor: [null, 8], hesap: true })] },
  { id: 'isik.arka', ad: 'Yan ve arka ışıklar', katman: ['isik'], kart: 'Ana ve arka kart', soket: 'YL_LED, YR_LED, R_L4', dugum: ['led_tail', 'led_sill_L', 'led_sill_R', 'led_gill_L', 'led_gill_R', 'led_fin_L', 'led_fin_R'], yer: [0, 10, -24.2], coz: 'isik_yan_arka', kod: ['P-051'],
    olcum: [o('isik.hatB', 'Hat B akımı', 'A', 1, { nor: [null, 12], hesap: true })] },
];
/* 3B etiketindeki kısa ad; park sensörününki kendi numarasıdır */
const KISA = { 'zemin.on': 'Ön zemin', 'zemin.arka': 'Arka zemin', direksiyon: 'Direksiyon', ivme: 'İvme', hat5v: '5 V hatları', gps: 'GPS', pi: 'Pi 5', 'isik.on': 'Ön ışıklar', 'isik.arka': 'Yan, arka ışık' };
for (const p of PARCALAR) p.kisa = KISA[p.id] || (p.id.startsWith('park.') ? p.id.slice(5) : p.ad);
export const PARCA = Object.fromEntries(PARCALAR.map((p) => [p.id, p]));

/* ---------- Değer → yazı ve durum ---------- */
const VAR = (v) => v !== null && v !== undefined && !(Array.isArray(v) && !v.length);
export const deger = (m, o) => { const v = o?.[m.k]; return Array.isArray(v) ? v[0] : v; };
export const sayiYaz = (v, n = 0, isaret = false) => { const y = Math.abs(v).toFixed(n), s = Number(y) === 0 ? '' : v < 0 ? '−' : isaret ? '+' : ''; return s + y.replace('.', ','); };
/* Ölçülmeyen değerin nedeni: boş kutu ya da sıfır yerine bu yazılır */
export function neden(m, o, selam) {
  if (m.olcumsuz) return m.olcumsuz;
  const st = m.st && o?.[m.st]; if (st && st !== 'ok' && st !== 'zemin') return (m.soz || YANKI)[st] || st;
  if (/^isi\./.test(m.k) && o && o[m.k.replace('isi.', 'isi_takili.')] === false) return 'sıcaklık sensörü takılı değil';
  if (/^pi\./.test(m.k) && selam?.sim) return 'benzetimde yok';
  return m.yok || m.acik || 'veri yok';
}
export function yaz(m, o, selam) {
  const v = deger(m, o); if (!VAR(v)) return { yok: neden(m, o, selam) };
  if (m.yazi || typeof v !== 'number') return { v: String(v), b: '' };
  return { v: sayiYaz(v * (m.carp || 1), m.n, m.isaret), b: m.b };
}
/* 'iyi' | 'uyari' | 'kritik' | 'bilgi' (sınırı yok) | 'yok' */
export function durum(m, o) {
  const v = deger(m, o), st = m.st && o?.[m.st];
  if (st === 'fault') return 'uyari'; if (st === 'near' || st === 'bosluk') return 'kritik'; if (st === 'clear') return 'iyi';
  if (!VAR(v)) return 'yok'; if (typeof v !== 'number') return 'bilgi';
  const dis = (r) => r && ((r[0] !== null && r[0] !== undefined && v < r[0]) || (r[1] !== null && r[1] !== undefined && v > r[1]));
  return dis(m.kr) ? 'kritik' : dis(m.nor) ? 'uyari' : m.nor || m.kr ? 'iyi' : 'bilgi';
}
const SIRA = { yok: 0, bilgi: 1, iyi: 2, uyari: 3, kritik: 4 };
export const enKotu = (l) => l.reduce((a, b) => (SIRA[b] > SIRA[a] ? b : a), 'yok');
export function parcaDurumu(p, o, kodlar = []) { const k = kodlar.filter((d) => p.kod.includes(d.code)); return enKotu([...p.olcum.map((m) => durum(m, o)), ...k.map((d) => (d.sev === 'K' ? 'kritik' : d.sev === 'U' ? 'uyari' : 'iyi'))]); }
export const DURUM_YAZI = { iyi: 'Normal', bilgi: 'Ölçülüyor', uyari: 'Sınırın dışında', kritik: 'Kritik', yok: 'Veri yok' };
export function aralikYaz(m) {
  if (m.aralik) return m.aralik; if (!m.nor && !m.kr) return null;
  const [a, b] = m.nor || m.kr, y = (x) => sayiYaz(x * (m.carp || 1), Number.isInteger(x * (m.carp || 1)) ? 0 : m.n || 1), bir = m.b ? ' ' + m.b : '', yuz = m.b === '%';
  const br = (x) => (yuz ? '%' + y(x) : y(x) + bir);
  return a !== null && b !== null ? (a === -b ? `±${br(b)}` : `${yuz ? '%' : ''}${y(a)}–${y(b)}${yuz ? '' : bir}`) : a !== null ? `en az ${br(a)}` : `en çok ${br(b)}`;
}
export const birim = (y) => (y.b === '%' ? y.v.replace(/^([−+]?)/, '$1%') : y.v + (y.b && y.b !== '°' ? ' ' + y.b : y.b));

/* Parçanın o katmandaki ana ölçümü: ısıda sıcaklık, ötekilerde ilk ölçüm */
export const anaOlcum = (p, k) => (k === 'isi' ? p.olcum.find((m) => m.b === '°C') : k === 'can' && p.id !== 'hat' ? p.olcum[1] : k === 'guc' && (p.id === 'esc' || p.id === 'motor') ? p.olcum[1] : p.olcum[0]);
/* Raylı listede katmanın tek satırlık özeti: yazı ve durum */
export function katmanOzeti(k, o, kodlar, selam) {
  const P = PARCALAR.filter((p) => p.katman.includes(k)), ilk = (key, m = P.flatMap((p) => p.olcum).find((x) => x.k === key)) => { const y = yaz(m, o, selam); return y.yok ? null : birim(y); };
  if (k === 'ariza') { const n = kodlar.length; return { y: n ? `${n} kod` : 'kod yok', d: n ? (kodlar.some((d) => d.sev === 'K') ? 'kritik' : 'uyari') : 'iyi' }; }
  const d = k === 'park' || k === 'zemin' ? enKotu(P.flatMap((p) => p.olcum.map((m) => (durum(m, o) === 'kritik' || durum(m, o) === 'uyari' || durum(m, o) === 'yok' ? durum(m, o) : 'iyi')))) : enKotu(P.map((p) => parcaDurumu(p, o)));
  if (k === 'park') { const n = P.filter((p) => ['ok', 'clear', 'near'].includes(o['park_st.' + p.id.slice(5)])).length, y = P.map((p) => o[p.id]).filter((x) => typeof x === 'number'); const sus = P.filter((p) => o['park_st.' + p.id.slice(5)] === 'fault').length; return { y: !n && !sus ? 'veri yok' : sus ? `${sus} sensör yanıt vermiyor` : y.length ? `en yakın ${sayiYaz(Math.min(...y) * 100)} cm` : 'engel yok', d }; }
  if (k === 'zemin') return { y: o['zemin_st.on'] ? ZEMIN[o['zemin_st.on']] || o['zemin_st.on'] : 'veri yok', d };
  if (k === 'kamera') return { y: ['on', 'arka'].some((a) => o['kamera.' + a] === 'var') ? 'görüntü var' : ['on', 'arka'].every((a) => o['kamera.' + a] === 'takılı değil') ? 'takılı değil' : 'görüntü yok', d: 'bilgi' };
  if (k === 'isi') { const L = P.map((p) => [p, p.olcum.find((m) => m.b === '°C')]).filter(([, m]) => typeof deger(m, o) === 'number').sort((a, b) => deger(b[1], o) - deger(a[1], o))[0]; return { y: L ? `en çok ${birim(yaz(L[1], o))}` : 'ölçülmüyor', d: enKotu(P.map((p) => durum(p.olcum.find((m) => m.b === '°C'), o))) }; }
  if (k === 'ivme') { const x = o['imu.ax'], y = o['imu.ay']; return { y: typeof x === 'number' && typeof y === 'number' ? sayiYaz(Math.hypot(x, y), 2) + ' g' : 'veri yok', d }; }
  if (k === 'isik') return { y: typeof o['isik.a'] === 'number' ? sayiYaz(o['isik.a'], 1) + ' A' : 'veri yok', d };
  const y = { teker: 'hiz', guc: 'pil.v', can: 'can.yuk', ag: 'ag.gecikme', islemci: 'pi.cpu' }[k]; return { y: ilk(y) || (k === 'islemci' && selam?.sim ? 'benzetimde yok' : 'veri yok'), d };
}
