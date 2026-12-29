/* Telefona bağlı oyun kolunun saf kuralları. Eşlik: simulasyon/tests/test_kol_kurali.py */
/* Gerçek sürüşte omuz tuşları sinyaldir; oradaki işler boş çubuk tuşlarına geçer (pi/kol_atama.py → etkin, KolKurali.swift) */
export function etkin(t, gercek) {
  if (!gercek || Object.values(t).some((x) => x === 'sinyal_sol' || x === 'sinyal_sag') || t.lb === 'stop' || t.rb === 'stop') return t;
  const y = { ...t, lb: 'sinyal_sol', rb: 'sinyal_sag' }; for (const [omuz, cubuk] of [['lb', 'l3'], ['rb', 'r3']]) if (t[cubuk] === 'bos') y[cubuk] = t[omuz]; return y;
}
/* "Kol tuşları" penceresindeki bütün liste: [tuş, iş]. Aynısı KolKurali.swift → satirlar */
const TUS_AD = { start: 'Start', b: 'B', a: 'A', x: 'X', y: 'Y', lb: 'LB', rb: 'RB', select: 'Select', l3: 'L3', r3: 'R3', yukari: '↑', asagi: '↓', sol: '←', sag: '→' };
const KISA = { stop: 'STOP', turbo: 'Turbo', far: 'Far', asistan: 'Asistan', sabitle: 'Hız sabitle', park: 'Park', kamera: 'Kamera', baslat: 'Başlat', mod_ust: 'Üst mod', mod_alt: 'Alt mod', karakter_sonraki: 'Karakter +', karakter_onceki: 'Karakter −', sakla: 'Kaydı sakla', ses: 'Motor sesi', korna: 'Korna', dortlu: 'Dörtlü', sinyal_sol: 'Sol sinyal', sinyal_sag: 'Sağ sinyal' };
export function satirlar(t, varMi) {
  const l = [['RT', 'Gaz'], ['LT', 'Fren, geri'], ['L', 'Direksiyon']], cift = { yukari: ['asagi', 'mod_ust', 'mod_alt', '↑↓', 'Hız modu'], sol: ['sag', 'karakter_onceki', 'karakter_sonraki', '←→', 'Karakter'] }, atla = new Set();
  for (const k of Object.keys(TUS_AD)) {
    const is = t[k], c = cift[k]; if (atla.has(k) || !KISA[is] || !varMi(is)) continue;
    if (c && is === c[1] && t[c[0]] === c[2]) { atla.add(c[0]); l.push([c[3], c[4]]); } else l.push([TUS_AD[k], KISA[is]]);
  }
  return l;
}
/* Sürüş ekranında yalnız temeller: gaz, fren ve direksiyon herkesin bildiği yerde, gerisi pencerede (KolKurali.swift → temel) */
export function temel(t, varMi) {
  const y = (i) => { const k = Object.keys(TUS_AD).find((x) => t[x] === i); return k && varMi(i) ? TUS_AD[k] : ''; };
  const cift = (a, b) => (y(a) && y(b) ? (y(a) + y(b) === '↑↓' ? '↑↓' : `${y(a)} ${y(b)}`) : '');
  return [[y('baslat'), 'Başlat'], [y('stop'), 'STOP'], [cift('mod_ust', 'mod_alt'), 'Hız modu'], [cift('sinyal_sol', 'sinyal_sag'), 'Sinyal'], [y('kamera'), 'Kamera']].filter(([k]) => k);
}
