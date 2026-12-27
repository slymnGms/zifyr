/* Zifyr sürüş uygulaması, deneme aracı: test alanındaki engeller, sürüş fiziği, 12 park sensörü ve yol asistanı.
   Ekran çizmez (çizim: surus-alan.js). Birim metre ve saniye; x sol, z ileri; yön 0 iken burun +z. */
import { aci, KAM, OLCU, YANKAM } from './surus-yol.js';
/* Ölçü tek yerde: surus-yol.js OLCU (config.json → geometry). burun ve aks aracın ortasından; kuyruk yüzgeç uçlarını saymaz */
export const ARAC = { dingil: OLCU.wheelbase_m, burun: OLCU.front_m - OLCU.wheelbase_m / 2, kuyruk: 0.2485, en: OLCU.body_half_m, aks: OLCU.wheelbase_m / 2 };
export const SENSOR = [   // sıra: F1–F4, SFL, SRL, SRR, SFR, R1–R4 (f ileri, r sağ, arka akstan; a derece, + sağa)
  [0.408, -0.126, -35], [0.449, -0.049, -15], [0.449, 0.049, 15], [0.408, 0.126, 35], [0.233, -0.134, -82], [0.12, -0.133, -105],
  [0.12, 0.133, 105], [0.233, 0.134, 82], [-0.072, -0.132, -152.3], [-0.077, -0.07, -170], [-0.077, 0.07, 170], [-0.072, 0.132, 152.3]];
const MENZIL = 1.5, D = Math.PI / 180;

/* --- Alan: 24 × 40 m otopark --- */
export const ALAN = { x: 12, z: 20, engel: [], koni: [] };
const kutu = (tur, x, z, w, d, h, rot = 0, y = 0) => ALAN.engel.push({ tur, x, z, hx: w / 2, hz: d / 2, h, y, c: Math.cos(rot), s: Math.sin(rot), rot });
for (let i = 0; i < 7; i++) for (const x of [-8.1, -2.7, 2.7, 8.1]) kutu('sutun', x, -17.1 + i * 5.7, 0.38, 0.38, 3);
kutu('duvar', 0, 20.1, 24.4, 0.2, 3); kutu('duvar', 0, -20.1, 24.4, 0.2, 3); kutu('duvar', 12.1, 0, 0.2, 40.4, 3); kutu('duvar', -12.1, 0, 0.2, 40.4, 3);
for (const [x, z, r] of [[-10.4, -14.2, 0], [-10.4, -8.5, 0], [-10.4, 8.6, 0], [10.4, -2.8, Math.PI], [10.4, 2.9, Math.PI], [10.4, 14.3, Math.PI], [-5.4, 17.6, Math.PI / 2]]) kutu('araba', x, z, 1.8, 4.2, 1.35, r);
for (const [x, z, w, d, h, r, y] of [[1.35, -11.6, 0.5, 0.4, 0.44, 0.2], [1.38, -11.6, 0.36, 0.32, 0.28, -0.15, 0.44], [1.75, -10.9, 0.42, 0.36, 0.34, 0.6], [-5.6, -3.4, 0.6, 0.5, 0.5, 0.4], [-5.1, -2.7, 0.44, 0.4, 0.36, 1.1],
  [5.2, 6.4, 0.5, 0.5, 0.46, 0.3], [5.7, 6.9, 0.4, 0.5, 0.4, 0.9], [0.4, 16.2, 0.6, 0.5, 0.5, 0.1], [-0.3, 16.4, 0.5, 0.4, 0.42, 0.5]]) kutu('koli', x, z, w, d, h, r, y || 0);
for (const [x, z, r] of [[5.4, -8.6, 0], [5.4, -6.6, 0], [-6.4, 5.2, 0.5], [-4.6, 8.4, 0.5]]) kutu('bariyer', x, z, 1.6, 0.14, 0.42, r);
for (const [x, z] of [[-0.62, -13.2], [0.7, -11.9], [-0.5, -9.6], [0.55, -7.4], [-0.55, -5.2], [0.55, -3], [-0.55, -0.8], [0.55, 1.4], [-0.55, 3.6], [0.55, 5.8], [4.2, 11.4], [5.4, 12.6], [6.6, 11.4], [5.4, 10.2], [-5.4, -12], [-4.6, -10.4], [-6.2, -8.8]])
  ALAN.koni.push({ x, z, x0: x, z0: z, r: 0.13, dus: 0, yon: 0, vx: 0, vz: 0, t: 0 });

const yerel = (e, x, z) => { const px = x - e.x, pz = z - e.z; return [px * e.c - pz * e.s, px * e.s + pz * e.c]; };
const icinde = (x, z, pay) => {
  for (const e of ALAN.engel) { if (e.y > 0.2) continue; const [a, b] = yerel(e, x, z); if (Math.abs(a) < e.hx + pay && Math.abs(b) < e.hz + pay) return e; }
  return null;
};
const koniVar = (x, z, pay) => ALAN.koni.find((k) => !k.dus && Math.hypot(x - k.x, z - k.z) < k.r + pay);
function isin(ox, oz, dx, dz) {
  let en = MENZIL;
  for (const e of ALAN.engel) {
    if (e.y > 0.2 || Math.hypot(e.x - ox, e.z - oz) > MENZIL + Math.hypot(e.hx, e.hz)) continue;
    const [px, pz] = yerel(e, ox, oz), ux = dx * e.c - dz * e.s, uz = dx * e.s + dz * e.c;
    let t0 = 0, t1 = en;
    for (const [o, d, h] of [[px, ux, e.hx], [pz, uz, e.hz]]) {
      if (Math.abs(d) < 1e-6) { if (Math.abs(o) > h) t1 = -1; continue; }
      const a = (-h - o) / d, b = (h - o) / d;
      t0 = Math.max(t0, Math.min(a, b)); t1 = Math.min(t1, Math.max(a, b));
    }
    if (t0 <= t1) en = Math.min(en, t0);
  }
  for (const k of ALAN.koni) {
    if (k.dus) continue;
    const px = k.x - ox, pz = k.z - oz, c = px * dx + pz * dz, q = k.r * k.r - (px * px + pz * pz - c * c);
    if (c > 0 && q > 0) en = Math.min(en, Math.max(0, c - Math.sqrt(q)));
  }
  return en;
}

/* Arkadan gelen araç (dikiz-ayna.md): aracın geçtiği izi sürer, bu yüzden hiçbir engele girmez. Ara sıra yaklaşır, bekler, geride kalır.
   Hiç değmez: araç durursa en az 0,9 m geride durur, geri gelirse o da izinden geri çekilir. */
const YAKIN = 0.9, UZAK = 5.5;
export class Izleyen {
  constructor() { this.basla(); }
  basla() { Object.assign(this, { iz: [], ara: 0, hiz: 0, v: 0, var_: false, faz: 0, t: 6, x: 0, z: 0, yon: 0 }); }
  adim(dt, A) {
    const L = this.iz, s = L.at(-1);
    if (!s || Math.hypot(A.x - s.x, A.z - s.z) > 0.05) {
      if (s && A.v < 0) { while (L.length && (L.at(-1).x - A.x) * Math.sin(A.yon) + (L.at(-1).z - A.z) * Math.cos(A.yon) > -0.05) L.pop(); if (!L.length) this.var_ = false; } else { L.push({ x: A.x, z: A.z, yon: A.yon, m: (s?.m || 0) + (s ? Math.hypot(A.x - s.x, A.z - s.z) : 0) }); if (L.length > 160) L.shift(); }
    }
    const uc = L.at(-1), boy = uc ? uc.m - L[0].m : 0; if (!uc) return;
    if (!this.var_) { this.t -= A.v > 0.3 ? dt : 0; if (this.t <= 0 && boy > UZAK + 0.3) Object.assign(this, { var_: true, faz: 0, ara: UZAK, hiz: 0, tur: (this.tur || 0) + 1 }); else return; }
    const kapa = this.faz === 0 ? (this.tur % 2 ? 0.8 : 1.9) : this.faz === 1 ? 0 : -1.1;      // önce sakin, ikinci gelişinde hızlı
    const onceki = this.ara; let v = Math.max(0, A.v) + kapa;
    if (A.v < 0.1 && this.faz === 2) v = 0;
    if (this.ara < YAKIN + 0.5 && kapa > 0) v = Math.min(v, Math.max(0, A.v) + kapa * Math.max(0, (this.ara - YAKIN) / 0.5));
    this.v += Math.max(-4 * dt, Math.min(3 * dt, Math.max(0, v) - this.v));
    this.ara = Math.max(YAKIN, this.ara + (A.v - this.v) * dt); if (A.v < 0) this.ara = Math.max(YAKIN, onceki);
    this.hiz = this.hiz + ((onceki - this.ara) / dt - this.hiz) * Math.min(1, dt / 0.2);
    if (this.faz === 0 && this.ara < YAKIN + 0.06) { this.faz = 1; this.t = 4; } else if (this.faz === 1 && (this.t -= dt) <= 0) this.faz = 2;
    if (this.ara > boy || (this.faz === 2 && this.ara > UZAK)) { this.var_ = false; this.t = 9; return; }
    let i = L.length - 1; while (i > 0 && uc.m - L[i].m < this.ara) i--;
    const q = L[i], fark = Math.atan2(Math.sin(q.yon - this.yon), Math.cos(q.yon - this.yon)); if (!this.x && !this.z) Object.assign(this, { x: q.x, z: q.z, yon: q.yon });
    const n = Math.hypot(q.x - this.x, q.z - this.z) > 1 ? 1 : 1 - Math.exp(-14 * dt); this.x += (q.x - this.x) * n; this.z += (q.z - this.z) * n; this.yon += fark * n;
  }
  /* pi/arka_goz.py ozet() biçiminde: aynada göründüğü yer (0…1), yaklaşma, sensör menzilindeyse uzaklık */
  gor(A) {
    for (const ayna of this.var_ ? ['arka', 'sol', 'sag'] : []) { const q = this.bak(A, ayna); if (q) return { n: [q] }; }      // önce ortadaki ayna; onun göremediği köşede yan ayna
    return { n: [] };
  }
  bak(A, ayna) {
    const yanda = { sol: 1, sag: -1 }[ayna] || 0, K = yanda ? YANKAM : KAM.arka, f = 0.5 / Math.tan(K.fov * Math.PI / 360), e = K.egim * Math.PI / 180, a = A.yon - (K.yon || 0) * yanda * Math.PI / 180, s = Math.sin(a), c = Math.cos(a), S = Math.sin(A.yon), C = Math.cos(A.yon), kx = A.x + S * K.z + C * (K.x || 0) * yanda, kz = A.z + C * K.z - S * (K.x || 0) * yanda;
    let x0 = 9, x1 = -9, y0 = 9, y1 = -9;
    for (const [u, y, h] of [-1, 1].flatMap((y) => [[ARAC.burun, y, 0], [ARAC.burun, y, 0.13], [-ARAC.kuyruk, y, 0.17]])) {
      const px = this.x + Math.sin(this.yon) * u + Math.cos(this.yon) * y * ARAC.en - kx, pz = this.z + Math.cos(this.yon) * u - Math.sin(this.yon) * y * ARAC.en - kz;
      const ile = -(px * s + pz * c), sag = -(px * c - pz * s), der = ile * Math.cos(e) + (K.y - h) * Math.sin(e), asa = (K.y - h) * Math.cos(e) - ile * Math.sin(e); if (der < 0.05) return null;
      const X = 0.5 + f * sag / der, Y = 0.5 + f * asa / der * 16 / 9; x0 = Math.min(x0, X); x1 = Math.max(x1, X); y0 = Math.min(y0, Y); y1 = Math.max(y1, Y);
    }
    if (x1 < 0.02 || x0 > 0.98) return null;
    x0 = Math.max(0, x0); x1 = Math.min(1, x1); const o = (x0 + x1) / 2, bos = Math.max(0.05, this.ara - ARAC.burun - ARAC.kuyruk), yak = this.hiz > 0.25;
    return { no: this.tur, tur: 'arac', ayna, yer: yanda ? ayna : o < 0.38 ? 'sol' : o > 0.62 ? 'sag' : 'arka', k: [x0, y0, x1 - x0, y1 - y0], yak, hizli: yak && bos / this.hiz < 2, d: bos < MENZIL ? Math.round(bos * 10) / 10 : null };
  }
}

export class DenemeAraci {
  constructor() { this.basla(); }
  basla() { Object.assign(this, { x: 0, z: -16.4, yon: 0, v: 0, direk: 0, teker: 0, uz: Array(12).fill(null), dilim: 0, yol: null, sarsinti: 0, frende: false, olay: null }); this.olc(); this.olc(); this.olc(); }
  soyle(m) { this.olay = { m, t: performance.now() }; }
  /* üç dilimde dörder sensör, ±35° koni */
  olc() {
    const ax = this.x - Math.sin(this.yon) * ARAC.aks, az = this.z - Math.cos(this.yon) * ARAC.aks, s = Math.sin(this.yon), c = Math.cos(this.yon);
    for (let i = this.dilim++ % 3; i < 12; i += 3) {
      const [f, r, a] = SENSOR[i], ox = ax + s * f - c * r, oz = az + c * f + s * r;
      let en = MENZIL;
      for (let k = -10; k <= 10; k++) { const q = (a + k * 3.5) * D, i2 = Math.cos(q), sg = Math.sin(q); en = Math.min(en, isin(ox, oz, s * i2 - c * sg, c * i2 + s * sg)); }
      this.uz[i] = en >= MENZIL ? null : Math.max(2, Math.round(en * 100));
    }
  }
  /* gidilen yay boyunca ilk engele kaç metre (gövde genişliği + 5 cm) */
  yolda(yon) {
    let x = this.x, z = this.z, a = this.yon;
    const kp = Math.tan(this.direk) / ARAC.dingil, uc = yon > 0 ? ARAC.burun : -ARAC.kuyruk;
    for (let m = 0; m <= MENZIL; m += 0.05) {
      const s = Math.sin(a), c = Math.cos(a);
      for (const y of [-1, -0.5, 0, 0.5, 1]) { const px = x + s * uc - c * y * (ARAC.en + 0.04), pz = z + c * uc + s * y * (ARAC.en + 0.04); if (icinde(px, pz, 0) || koniVar(px, pz, 0)) return m; }
      x += s * 0.05 * yon; z += c * 0.05 * yon; a -= kp * 0.05 * yon;
    }
    return null;
  }
  /* kr: sürüş karakteri (pi/karakter.py tablosu); burada da yalnız azaltır */
  adim(dt, g, d, ust, asistan, kr = {}) {
    dt = Math.min(dt, 0.05);
    const tam = Math.abs(g) >= 0.9 && g * this.v < 0, yumusak = Math.min(2.2, 2.2 * (kr.soft ?? 1.5) / 1.5), pay = Math.max(0.18, 0.18 + (kr.stop ?? 0.25) - 0.25);
    if (!tam) g = Math.sign(g) * Math.abs(g) ** (kr.egri ?? 1);
    const krUst = kr.ust ? kr.ust / 3.6 : 99; this.krUst = ust ? Math.max(krUst, Math.min(this.krUst ?? 99, Math.max(ust, Math.abs(this.v))) - 2 * dt) : krUst; ust = Math.min(ust, this.krUst);
    let hedef = g >= 0 ? g * ust : g * Math.min(ust, 3.42);
    const yon = this.v > 0.05 ? 1 : this.v < -0.05 ? -1 : hedef < 0 ? -1 : 1;
    this.yol = this.yolda(yon); this.frende = false;
    if (asistan && this.yol !== null) {
      const izin = Math.sqrt(2 * yumusak * Math.max(0, this.yol - pay));
      if (Math.abs(hedef) > izin && Math.sign(hedef) === yon) { hedef = yon * izin; this.frende = true; if (izin < 0.05 && Math.abs(this.v) > 0.03) this.soyle('Asistan durdurdu'); }
    }
    const fark = hedef - this.v, frenle = Math.abs(hedef) < Math.abs(this.v) || hedef * this.v < 0, iv = (frenle ? (Math.abs(g) > 0.05 || this.frende ? 7 : 2.4) : Math.min(2.6, kr.kalkis ?? 99)) * dt;
    this.v += Math.max(-iv, Math.min(iv, fark)); if (Math.abs(this.v) < 0.02 && !hedef) this.v = 0;
    const dh = aci(d, 0.35) * 24 * D * (1 - 0.35 * Math.min(1, Math.abs(this.v) / 5));
    const dr = (Math.abs(dh) > Math.abs(this.direk) ? Math.min(3.2, (kr.direk ?? 99) * 24 * D) : 3.2) * dt;
    this.direk += Math.max(-dr, Math.min(dr, dh - this.direk));
    let kp = Math.tan(this.direk) / ARAC.dingil; const tut = 8.5 / Math.max(0.01, this.v * this.v); kp = Math.max(-tut, Math.min(tut, kp));
    const ny = this.yon - kp * this.v * dt, nx = this.x + Math.sin(ny) * this.v * dt, nz = this.z + Math.cos(ny) * this.v * dt;
    const s = Math.sin(ny), c = Math.cos(ny), uc = this.v >= 0 ? ARAC.burun : -ARAC.kuyruk;
    let carp = false;
    for (const [f, y] of [[uc, -1], [uc, -0.4], [uc, 0.4], [uc, 1], [0, -1], [0, 1], [-uc * 0.8, -1], [-uc * 0.8, 1]]) if (icinde(nx + s * f - c * y * ARAC.en, nz + c * f + s * y * ARAC.en, 0)) { carp = true; break; }
    if (carp) { if (Math.abs(this.v) > 0.4) { this.sarsinti = Math.min(1, Math.abs(this.v) / 3); this.soyle('Çarptın'); } this.v = 0; } else { this.x = nx; this.z = nz; this.yon = ny; }
    this.teker += this.v * dt / 0.05; this.sarsinti = Math.max(0, this.sarsinti - dt * 3);
    for (const k of ALAN.koni) {
      const px = k.x - this.x, pz = k.z - this.z, ileri = px * s + pz * c, sol = px * c - pz * s;
      if (!k.dus && ileri < ARAC.burun + k.r && ileri > -ARAC.kuyruk - k.r && Math.abs(sol) < ARAC.en + k.r * 0.8) {
        k.dus = 0.01; k.yon = Math.atan2(px, pz); const h = Math.max(0.5, Math.abs(this.v)) * 1.05; k.vx = Math.sin(k.yon) * h; k.vz = Math.cos(k.yon) * h; k.t = 0; this.v *= 0.92; this.soyle('Koni devrildi');
      }
      if (k.dus) {
        k.dus = Math.min(1, k.dus + dt * 5); k.t += dt; const f = Math.exp(-3.4 * dt);
        if (!icinde(k.x + k.vx * dt, k.z + k.vz * dt, 0.12)) { k.x += k.vx * dt; k.z += k.vz * dt; }
        k.vx *= f; k.vz *= f;
        if (k.t > 8 && Math.hypot(k.x0 - this.x, k.z0 - this.z) > 3 && Math.hypot(k.x - this.x, k.z - this.z) > 3) Object.assign(k, { x: k.x0, z: k.z0, dus: 0 });
      }
    }
    this.olc();
  }
}
