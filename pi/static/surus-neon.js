/* Zifyr sürüş ekranı, Neon görünümü (karakter-ve-defter.md § 3): ışık çizgili yol ve köşedeki araç simgesinin üç boyutlu hâli.
   Yalnız çizer: araca komut göndermez, STOP'un, kumandaların, sensör yaylarının ve uyarıların yerine dokunmaz. Seçilince yüklenir (surus.js).
   Kamera görüntüsünün üstünde yalnız ince çizgi vardır; görüntüyü örten, kaydıran ya da bozan bir şey eklenmez. */
import { yerde } from './surus-yol.js';

const BEYAZ = '238,241,245', AMBER = '255,160,31', KIRMIZI = '255,59,47', SONUK = '74,81,90';
const { sin, cos, PI, max, min } = Math, kis = (x, a, b) => max(a, min(b, x));
/* Gövde: simgedeki hatlar (panel/parca.py SIL) gerçek yükseklikleriyle, sağ yarı; sol yarı aynasıdır. cm: x sağ, y arka, z yukarı */
const N = { b0: [4, -28.6, 7.5], b1: [10.5, -25.1, 7.7], b2: [16.1, -22, 8], c: [16.3, -9.5, 10.6], w1: [14.3, -7.5, 9.4], w2: [14.3, 7, 9.6], r1: [16.2, 10.1, 11.2], r2: [16.3, 23.1, 10.6], t: [13.2, 25.7, 9.8], o: [0, -13, 12.4], k1: [7.9, -12.7, 12.3], k2: [7.9, 5.5, 13.2], d: [7.9, 23, 11] };
const alt = (n, z = 3) => [N[n][0], N[n][1], z], ayna = (p) => [-p[0], p[1], p[2]];
const YARIM = [['b0', 'b1', 'k1', 'o'], ['b1', 'b2', 'c', 'k1'], ['k1', 'c', 'w1'], ['k1', 'w1', 'w2', 'k2'], ['k2', 'w2', 'r1'], ['k2', 'r1', 'r2', 'd'], ['d', 'r2', 't']].map((L) => L.map((n) => N[n]))
  .concat([['b0', 'b1'], ['b1', 'b2'], ['b2', 'c'], ['c', 'w1'], ['w1', 'w2'], ['w2', 'r1'], ['r1', 'r2'], ['r2', 't']].map(([a, b]) => [N[a], N[b], alt(b), alt(a)]));
const ORTA = [['b0', 'o'], ['o', 'k1', 'k2'], ['k2', 'd'], ['d', 't']].map((L) => { const s = L.map((n) => N[n]); return [...s, ...s.filter((p) => p[0]).reverse().map(ayna)]; }).concat([[N.b0, alt('b0'), ayna(alt('b0')), ayna(N.b0)], [N.t, alt('t'), ayna(alt('t')), ayna(N.t)]]);
const KOYU = [[N.k1, N.w1, N.w2, N.k2], [N.k2, N.d]].map((L, i) => (i ? [...L, L[0]] : L));      // yan cam ve arka panel daha koyu
const G = [...ORTA, ...YARIM, ...YARIM.map((q) => q.map(ayna))].map((p) => {      // normal: köşelerden, gövdenin dışına bakar
  const m = [0, 1, 2].map((e) => p.reduce((t, q) => t + q[e], 0) / p.length), n = [0, 0, 0];
  p.forEach((a, i) => { const b = p[(i + 1) % p.length]; n[0] += (a[1] - b[1]) * (a[2] + b[2]); n[1] += (a[2] - b[2]) * (a[0] + b[0]); n[2] += (a[0] - b[0]) * (a[1] + b[1]); });
  const u = Math.hypot(...n) * (n[0] * m[0] + n[1] * m[1] * 0.4 + n[2] * (m[2] - 6) < 0 ? -1 : 1); return { n: n.map((x) => x / u), p, koyu: KOYU.some((k) => k.every((v) => p.some((q) => Math.abs(q[0]) === v[0] && q[1] === v[1] && q[2] === v[2]))) ? 0.45 : 1 };
});
const KANAT = [-1, 1].map((y) => [[y * 12.9, 13, 11.6], [y * 12.9, 25, 10.2], [y * 13.6, 30, 17.4], [y * 13.6, 26.4, 17.4]]);
const TEKER = [[-1, -16.2], [1, -16.2], [-1, 16.7], [1, 16.7]], CEMBER = Array.from({ length: 12 }, (_, i) => [cos(i * PI / 6) * 5, 5 + sin(i * PI / 6) * 5]);
/* Işıklar gövdenin üstünde, cm */
const ON = [ayna(N.b2), ayna(N.b1), ayna(N.b0), N.b0, N.b1, N.b2], ARKA = [ayna(N.r2), ayna(N.t), N.t, N.r2];
const KOSE = [ON.slice(0, 2), ON.slice(4), ARKA.slice(0, 2), ARKA.slice(2)];      // dörtlünün yandığı dört köşe
const YUZGEC = KANAT.map((k) => [k[0], k[3]]), OKLAR = [0, 1, 2, 3, 4].map((i) => { const y = 0.4 - i * 2.35, w = 3.7 - i * 0.34; return [[-w, y, 13], [0, y - 1.6, 13], [w, y, 13]]; });

const yolu = (g, p, kapa) => { g.beginPath(); p.forEach((q, i) => g[i ? 'lineTo' : 'moveTo'](q[0], q[1])); if (kapa) g.closePath(); };
/* Işık: geniş ve soluk iki çizgi, üstünde ince parlak olan */
export function isik(g, p, renk, a = 1, k = 1.6) {
  if (a <= 0.01 || p.length < 2) return;
  yolu(g, p); for (const [w, o] of [[k * 7, 0.07], [k * 3.4, 0.17], [k, 1]]) { g.lineWidth = w; g.strokeStyle = `rgba(${renk},${(a * o).toFixed(3)})`; g.stroke(); }
}

/* Gövde. yaw: tepeden dönüş; pit: π/2 tam tepe, 0 tam yan; s: 1 cm kaç nokta. Döner: gövdedeki noktayı ekrana düşüren işlev */
export function govde(g, X, Y, s, yaw, pit, kal = 1, isi = 1) {
  const cy = cos(yaw), sy = sin(yaw), cp = cos(pit), sp = sin(pit), L = [], hep = new Path2D();
  const P = ([x, y, z]) => { const a = x * cy - y * sy, b = x * sy + y * cy; return [X + a * s, Y + (b * sp - (z - 7) * cp) * s, b * cp + z * sp]; };
  const ton = (n, m) => { const a = n[0] * cy - n[1] * sy, b = n[0] * sy + n[1] * cy, i = kis(0.16 - a * 0.42 - b * 0.2 + n[2] * 0.62, 0, 1), v = (17 + i * i * 62) * isi * m; return `rgb(${v | 0},${v * 1.06 | 0},${v * 1.16 | 0})`; };
  const teker = (yn, y) => { const c = CEMBER.map(([a, z]) => P([yn * 16.4, y + a, z])); yolu(g, c, true); g.fillStyle = 'rgb(5,6,7)'; g.fill(); if (yn * sy * cp > 0.05) { yolu(g, CEMBER.map(([a, z]) => P([yn * 16.4, y + a * 0.6, 5 + (z - 5) * 0.6])), true); g.strokeStyle = `rgba(${BEYAZ},.3)`; g.lineWidth = kal * 0.9; g.stroke(); } };
  g.lineJoin = 'round'; if (cp > 0.05) for (const [yn, y] of TEKER) if (yn * sy <= 0) teker(yn, y);      // uzaktaki tekerler gövdenin arkasında
  for (const f of G) { if ((f.n[0] * sy + f.n[1] * cy) * cp + f.n[2] * sp < 0.015) continue; const q = f.p.map(P); L.push([q.reduce((t, v) => t + v[2], 0) / q.length, q, ton(f.n, f.koyu)]); }
  L.sort((a, b) => a[0] - b[0]);
  for (const [, q] of L) { q.forEach((p, i) => hep[i ? 'lineTo' : 'moveTo'](p[0], p[1])); hep.closePath(); }
  for (const [w, r] of [[kal * 7, `rgba(${BEYAZ},.1)`], [kal * 2.6, 'rgb(170,173,177)']]) { g.strokeStyle = r; g.lineWidth = w; g.stroke(hep); }      // dış hat; içeride kalanı yüzeyler kapatır
  for (const [, q, r] of L) { yolu(g, q, true); g.fillStyle = r; g.fill(); g.strokeStyle = 'rgb(112,118,127)'; g.lineWidth = kal * 0.7; g.stroke(); }
  if (cp > 0.05) { for (const [yn, y] of TEKER) if (yn * sy > 0) teker(yn, y); for (const k of KANAT) { yolu(g, k.map(P), true); g.fillStyle = 'rgb(17,19,22)'; g.fill(); g.strokeStyle = 'rgb(112,118,127)'; g.lineWidth = kal * 0.7; g.stroke(); } }
  return P;
}
/* O yanın köşeleri yanıp sönüyor mu: dörtlüde iki yan, dönüşte yalnız dönülen */
const amber = (V, y) => V.dortlu || V.sinyal === y;
/* Aracın ışıkları gerçekte ne yanıyorsa odur; sırttaki oklar hız kadar dolar (eski çizimle aynı anlam) */
function isiklar(g, P, V, kal, tepeden) {
  const c = (p, acik, r, k) => isik(g, p.map(P), acik ? r : SONUK, acik ? 1 : 0.6, k * kal);
  if (tepeden) c(ON, V.far, BEYAZ, 1.5); c(ARKA, true, KIRMIZI, V.stop ? 2.6 : 1.4); for (const y of YUZGEC) c(y, V.kirmizi, KIRMIZI, 1.1);
  KOSE.forEach((p, i) => { if (amber(V, i % 2 ? 1 : -1)) isik(g, p.map(P), V.yanik ? AMBER : '74,50,18', 1, 2.8 * kal); });
  OKLAR.forEach((o, i) => { const v = V.oran * 5 > i + 0.05; isik(g, o.map(P), v ? (V.geri ? KIRMIZI : BEYAZ) : SONUK, v ? 1 : 0.75, 1.2 * kal); });
}

/* Kameranın üstündeki yol: iki kenar çizgisi, içinde yolla akan oklar. Sensör bir engel ölçtüyse çizgi orada kesilir. */
function yolCiz(g, W, H, V) {
  const { nokta, b0, isr, G: O } = yerde(V.kam, V.d, V.oranKare, V.cizgi), N = 18, UZ = 2.2, bos = V.kam === 'on' ? 0.13 : 0.2;
  const engel = V.engel == null ? UZ : kis(V.engel / 100 - bos, 0.06, UZ), var_ = engel < UZ, yakin = var_ && V.engel < 40, renk = V.kam === 'arka' || yakin ? KIRMIZI : BEYAZ;
  const Q = (a, y) => { const p = nokta(b0 + isr * a, y); return p && [p[0] * W / 100, p[1] * H / 100]; }, ara = (a, y) => [Q(a, y)].filter(Boolean), k = max(1.5, W / 330);
  for (const y of [-O.body_half_m, O.body_half_m]) for (let i = 0; i < N; i++) { const a = engel * (i / N) ** 1.5, b = engel * ((i + 1) / N) ** 1.5; isik(g, [...ara(a, y), ...ara(b, y)], renk, var_ ? 0.95 : 0.95 * (1 - (i / N) ** 2), k * (1.5 - i / N)); }
  for (let i = 0; i < 5; i++) {      // tünel duygusu: yolun iki yanında ve üstünde ince ışık çerçeveleri; görüntüyü örtmez
    const a = ((i * 0.5 - V.akis * isr) % 2.5 + 2.5) % 2.5, s = kis(a * 4 - 0.6, 0, 1) * (1 - a / 2.5) * 0.4; if (a > engel) continue;
    isik(g, [[-0.42, 0], [-0.42, 0.42], [0.42, 0.42], [0.42, 0]].map(([y, h]) => nokta(b0 + isr * a, y, h)).filter(Boolean).map((p) => [p[0] * W / 100, p[1] * H / 100]), renk, s, k * 0.6);
  }
  for (let i = 0; i < 6; i++) {
    const a = ((i * 0.4 - V.akis * isr) % 2.4 + 2.4) % 2.4, s = kis(a * 5, 0, 1) * (1 - a / 2.4) * 0.5; if (a + 0.1 > engel) continue;
    isik(g, [...ara(a, -0.055), ...ara(a + 0.075, 0), ...ara(a, 0.055)], renk, s, k * 0.8);
  }
  if (var_) isik(g, [...ara(engel, -O.body_half_m), ...ara(engel, O.body_half_m)], yakin ? KIRMIZI : BEYAZ, 1, k * 1.8);
  if (V.kilit) for (let i = 0; i < 3; i++) isik(g, [...ara(0.12 + i * 0.16, -O.body_half_m), ...ara(0.12 + i * 0.16, O.body_half_m)], KIRMIZI, 1 - i * 0.28, k * 1.8);      // kilitliyken yol üç kırmızı çizgiyle kesik
}
/* Tünelin duvarı, tabanı ve ışıkları. P: (yana, aşağı, ileri) → ekran; k: çizgi kalınlığı */
const E = 2.7, U = -1.75, AD = 3.2, doldur = (g, p, r) => { yolu(g, p, true); g.fillStyle = r; g.fill(); };
function koridor(g, P, kay, V, k = 1) {
  const dolu = (p, r) => doldur(g, p, r);
  for (let i = 9; i >= 0; i--) {
    const z1 = 0.7 + i * AD - kay % AD, z2 = z1 + AD; if (z2 < 0.35) continue;
    const a = max(0.3, z1), s = 1 - kis(z1 / 30, 0, 1), no = i + Math.floor(kay / AD), r = no % 4 ? BEYAZ : KIRMIZI, b = max(0.3, z1 + 0.4), c = max(0.31, z2 - 0.4);
    for (const y of [-1, 1]) {
      const L = 7 + s * 9 + (no % 2) * 4; dolu([P(y * E, 1, a), P(y * E, 1, z2), P(y * E, U, z2), P(y * E, U, a)], `rgb(${L},${L + 2},${L + 6})`);
      const am = V.yanik && amber(V, y) && z1 < 9;      // yanan amber köşe yakın duvara vurur
      isik(g, [P(y * E, 0.25, b), P(y * E, 0.25, c)], am ? AMBER : r, s * (am || no % 4 === 0 ? 1 : 0.75), (1 + s * (am ? 2.2 : 1.3)) * k);
    }
    dolu([P(-E, U, a), P(E, U, a), P(E, U, z2), P(-E, U, z2)], `rgb(${6 + s * 5},${7 + s * 5},${9 + s * 6})`); dolu([P(-E, 1, a), P(E, 1, a), P(E, 1, z2), P(-E, 1, z2)], `rgb(${8 + s * 7},${9 + s * 7},${11 + s * 9})`);
    for (const y of [-1, 1]) isik(g, [P(y * 1.9, 1, b), P(y * 1.9, 1, c)], r, s * s * (no % 4 ? 0.16 : 0.3), 5 * k);      // duvar ışığının zemindeki yansıması
    if (z1 > 0.4) isik(g, [P(-E, 1, z1), P(-E, U, z1), P(E, U, z1), P(E, 1, z1)], BEYAZ, s * s * 0.26, k);
  }
}
/* Tünelin aynaları: bakılan yönün tersi, aynadaki gibi (sol solda kalır). yan: 0 dikiz, −1 sol, 1 sağ. Dikizde o yöndeki sensörün ölçtüğü engel, yanlarda aracın kendi yanı görünür. */
function aynaCiz(yan) {
  return (g, W, H, V) => {
    const F = yan ? W * 0.6 : W * 0.44, hy = H * 0.42, x0 = W * (0.5 - yan * 0.16), geri = V.kam === 'arka' ? 1 : -1, P = (a, b, z) => [x0 + F * (a + V.d * 1.4 * z * z * 0.016) / z, hy + F * b / z];
    const T = AD * 4, kay = ((V.akis * 4 * geri) % T + T) % T;
    g.fillStyle = 'rgb(8,9,11)'; g.fillRect(0, 0, W, H); koridor(g, P, kay, V, 0.6);
    if (!yan) {
      if (V.ters == null) return;
      const uz = 3 + V.ters / 100 * 5, r = V.ters < 40 ? KIRMIZI : BEYAZ, D = [P(-1.1, 1, uz), P(-1.1, 0.1, uz), P(1.1, 0.1, uz), P(1.1, 1, uz)];
      doldur(g, D, V.ters < 40 ? 'rgba(150,20,12,.55)' : 'rgba(28,31,36,.9)'); isik(g, [...D, D[0]], r, 1, 1.5); return;
    }
    const X = (u) => (yan < 0 ? u : 1 - u) * W, Q = [[X(1), H], [X(1), H * 0.36], [X(0.86), H * 0.46], [X(0.8), H * 0.6], [X(0.76), H]];      // kendi gövdesi, iç kenarda
    doldur(g, Q, 'rgb(27,30,35)'); isik(g, Q.slice(1), '112,118,127', 0.9, 0.8); isik(g, [[X(0.93), H * 0.5], [X(0.9), H * 0.82]], V.kirmizi ? KIRMIZI : SONUK, 1, 1.4);
    if (amber(V, yan)) isik(g, [Q[2], Q[3]], V.yanik ? AMBER : '74,50,18', 1, 2.2);
  };
}
/* Benzetimde kamera yoksa onun yerine: ışık çizgili tünel. Yol direksiyonla kıvrılır, hızla akar; sensörün ölçtüğü engel ve kilit yolu keser. */
function tunelCiz(g, W, H, V) {
  const dik = W < 620, F = H * (dik ? 0.72 : 0.56), hy = H * (dik ? 0.34 : 0.32), kiv = V.kam === 'arka' ? -V.d * 2.2 : V.d * 2.2, P = (a, b, z) => [W / 2 + F * (a + kiv * z * z * 0.016) / z, hy + F * b / z];
  const yol = V.akis * 4 * (V.kam === 'arka' ? -1 : 1), kay = ((yol % (AD * 4)) + AD * 4) % (AD * 4);
  const dolu = (p, r) => doldur(g, p, r);
  g.fillStyle = 'rgb(8,9,11)'; g.fillRect(0, 0, W, H);
  koridor(g, P, kay, V);
  const z0 = 1.15, uz = V.kilit ? 2.6 : V.engel == null ? 11 : kis(1.7 + V.engel / 100 * 4, 1.8, 11), kes = uz < 11, renk = V.kilit || (kes && V.engel < 40) || V.kam === 'arka' ? KIRMIZI : BEYAZ, N = 22;
  for (const y of [-1, 1]) for (let i = 0; i < N; i++) isik(g, [P(y * 0.62, 1, z0 * (uz / z0) ** (i / N)), P(y * 0.62, 1, z0 * (uz / z0) ** ((i + 1) / N))], renk, kes ? 0.85 : 0.85 * (1 - (i / N) ** 2), 2.6 * (1 - i / N * 0.6));
  for (let i = 0; i < 5; i++) { const z = 1.3 + (((i * 2 - yol) % 10) + 10) % 10; if (z < uz - 0.4) isik(g, [P(-0.2, 1, z), P(0, 1, z * 1.16), P(0.2, 1, z)], renk, (1 - z / 12) * 0.42 * kis((z - 1.3) * 3, 0, 1), 1.4); }
  if (V.kilit) { const D = [P(-1.25, 1, uz), P(-1.2, 0, uz), P(1.2, 0, uz), P(1.25, 1, uz)]; dolu(D, 'rgba(150,20,12,.5)'); isik(g, [...D, D[0]], KIRMIZI, 1, 2.2); }      // kilit: yolu kesen ışık duvarı
  else if (kes) {      // ölçülen engel: yolu kapatan duvar ve üstünde uzaklığı
    const D = [P(-0.95, 1, uz), P(-0.95, 0.3, uz), P(0.95, 0.3, uz), P(0.95, 1, uz)], yak = renk === KIRMIZI, [x, y] = P(0, 0.3, uz);
    dolu(D, yak ? 'rgba(150,20,12,.5)' : 'rgba(28,31,36,.85)'); isik(g, [...D, D[0]], renk, 1, 2.2);
    g.fillStyle = '#fff'; g.font = `600 ${dik ? 17 : 15}px ${getComputedStyle(g.canvas).fontFamily}`; g.textAlign = 'center'; g.textBaseline = 'alphabetic'; g.fillText(`${Math.round(V.engel)} cm`, x, y - 9);
  }
}
/* Köşedeki küçük araç, tam tepeden: çevresindeki sensör yaylarıyla aynı ölçekte (parca.py mini) */
function kucukCiz(g, W, H, V) { isiklar(g, govde(g, W / 2, H * 679 / 1320, 20 * W / 815, 0, PI / 2, 0.8, 0.8), V, 0.9, true); }

const CIZ = { neonYol: yolCiz, neonTunel: tunelCiz, neonMini: kucukCiz, neonDikiz: aynaCiz(0), neonSol: aynaCiz(-1), neonSag: aynaCiz(1) };
export class Neon {
  constructor(oku) { this.oku = oku; this.el = []; this.akis = 0; this.son = 0; }
  /* Ekran değişirken yeni tuval eskisi silinmeden eklenir: silineni burada, sayfadan çıkınca bırakırız */
  yer(ad, el) { this.el.push({ ad, el, iz: '' }); this.don ||= requestAnimationFrame((t) => this.kare(t)); }
  kare(t) {
    this.don = 0; const L = this.el = this.el.filter((q) => q.el.isConnected); if (!L.length) { this.son = 0; return; }
    const dt = this.son ? min(0.05, (t - this.son) / 1000) : 0, V = this.oku(); this.son = t; if (!V.az) this.akis = (this.akis + V.hiz / 3.6 * dt) % 4620; V.akis = this.akis; V.yanik = V.dortlu ? V.az || t * 0.0015 % 1 < 0.5 : !!V.sinyal && (V.az || (t - (V.sinT || 0)) * 0.0014 % 1 < 0.57);      // pi/dortlu.py ve zifyr.py sig ile aynı hız
    for (const q of L) {
      const ad = q.ad, W = q.el.clientWidth, H = q.el.clientHeight, b = min(2.5, (window.devicePixelRatio || 1) * V.olcek); if (!W || !H) continue;
      const iz = [W, H, b.toFixed(2), V.kam, V.oranKare, V.goster, V.kilit, V.far, V.kirmizi, V.stop, V.dortlu, V.sinyal, V.yanik, V.geri, V.d.toFixed(3), V.oran.toFixed(2), V.engel == null ? '' : Math.round(V.engel), V.ters == null ? '' : Math.round(V.ters), ad === 'neonMini' ? '' : V.akis.toFixed(3)].join(); if (iz === q.iz) continue;      // bir şey değişmediyse çizilmez
      q.iz = iz; const w = Math.round(W * b), h = Math.round(H * b); if (q.el.width !== w || q.el.height !== h) { q.el.width = w; q.el.height = h; }
      const g = q.el.getContext('2d'); g.setTransform(w / W, 0, 0, h / H, 0, 0); g.clearRect(0, 0, W, H); if (ad !== 'neonYol' || V.goster) CIZ[ad](g, W, H, V);
    }
    this.don = requestAnimationFrame((u) => this.kare(u));
  }
}
