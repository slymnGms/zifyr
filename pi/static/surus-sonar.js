/* Zifyr sürüş uygulaması, sonar görüşünün çizimi: arkadan üç boyutlu bakış ve 360° yankı dalgası. iPhone'daki eşi SonarCizimi.swift; sayılar aynıdır.
   Veri araçtan gelir (pi/sonar_gorus.py): nokta [ileri m, sağ m, yaş sn, kesin mi], bos 72 yönde görülen boş yer (cm).
   Kurallar: bakılmayan yer karanlık kalır, boş gibi görünmez. Yüzeyin üst ucu solar, çünkü sensör yükseklik ölçmez. Yoldaki engel dalgayı beklemez, hep görünür.
   Dalga görsel ritimdir: sensörler ondan bağımsız, sürekli ölçer. */
export const M0 = 0.17;                                                     // dalganın çıktığı yer: gövde ortası
const GER = 1.02, YUK = 1.12, EG = 0.7, CE = Math.cos(EG), SE = Math.sin(EG), YAKIN = 0.15, DUVAR = 0.26, ACI = 120, TUR = 1.9, HIZ = 1.5;
const AK = '#eef1f5', KIR = '#ff3b2f', KOYU = '#060708';

/* Veri gelince bir kez: noktalar yumuşatılır, komşular yüzey olur, yoldaki en yakın engel seçilir */
export function sonarHazirla(s, g, kappa = 0, yon = 1) {
  const N = s.nokta || [], P = [], L = [], var_ = new Set(), yan = g.body_half_m ?? g.half_width_m - 0.05;
  N.map((p) => {
    let a = 0, b = 0, w = 0, z = 99;
    for (const q of N) { const e = Math.hypot(p[0] - q[0], p[1] - q[1]); if (e < 0.17) { const k = (1 - e / 0.17) * (q[3] ? 1 : 0.45); a += q[0] * k; b += q[1] * k; w += k; z = Math.min(z, q[2]); } }
    return [a / w, b / w, z];
  }).sort((a, b) => a[2] - b[2]).forEach((p) => { if (!P.some((q) => Math.hypot(p[0] - q[0], p[1] - q[1]) < 0.075)) P.push(p); });
  P.forEach((p, i) => P.map((q, j) => [Math.hypot(p[0] - q[0], p[1] - q[1]), j]).filter(([d, j]) => j !== i && d < 0.27).sort((a, b) => a[0] - b[0]).slice(0, 2).forEach(([, j]) => {
    const k = i < j ? `${i}-${j}` : `${j}-${i}`; if (!var_.has(k)) { var_.add(k); L.push([p, P[j]]); }
  }));
  for (const p of P) if (!L.some(([a, b]) => a === p || b === p)) L.push([[p[0], p[1] - 0.03, p[2]], [p[0], p[1] + 0.03, p[2]], p]);      // tek başına duran ince engel
  let en = null; const uc = yon > 0 ? g.front_m : -g.rear_m, k = Math.abs(kappa) < 0.02 ? 0 : kappa;
  for (const p of P) {
    if (p[2] > 1.2 || (p[0] - uc) * yon < -0.05 || (k && Math.abs(p[0]) > 0.85 / Math.abs(k))) continue;
    const kay = k ? p[1] - Math.sign(k) * (1 / Math.abs(k) - Math.sqrt(1 / (k * k) - p[0] * p[0])) : p[1], d = Math.max(0, (p[0] - uc) * yon);
    if (Math.abs(kay) < yan + 0.06 && (!en || d < en.d)) en = { d, p };
  }
  return { L, en, bos: s.bos || [], k, yon, uc, yan, g };
}

/* Yüzeyin dalgayı kestiği uzaklık, 120 yönde; yüzey yoksa görülen boş yerin ucu */
export function sonarOnu({ L, bos }, tasi) {
  const Q = L.map(([a, b]) => [tasi(a), tasi(b)]), o = [];
  for (let i = 0; i < ACI; i++) {
    const a = i / ACI * 2 * Math.PI, c = Math.cos(a), n = Math.sin(a); let b = 9;
    for (const [p, q] of Q) {
      const ex = q[0] - p[0], ey = q[1] - p[1], k = c * ey - n * ex; if (Math.abs(k) < 1e-9) continue;
      const x = p[0] - M0, y = p[1], t = (x * ey - y * ex) / k, w = (x * n - y * c) / k; if (t > 0 && w >= -0.05 && w <= 1.05 && t < b) b = t;
    }
    o.push([b < 9 ? b : (bos[Math.round(i / ACI * bos.length) % (bos.length || 1)] ?? 0) / 100, b < 9]);
  }
  return o;
}

/* t: sn (dalganın saati) · yol: son veriden beri gidilen yol, m · az: hareketi azalt, dalga çizilmez */
export function sonarCiz(c, W, H, V, { t = 0, yol = 0, az = false } = {}) {
  const od = 325 * Math.min(W / 390, H / 360), uf = H * 0.42, { g, k, en, yon, yan } = V, aci = k * yol, ks = Math.cos(aci), sn = Math.sin(aci), dx = k ? sn / k : yol, dy = k ? (1 - ks) / k : 0;
  const tasi = (p) => { const x = p[0] - dx, y = p[1] - dy; return [x * ks + y * sn, y * ks - x * sn, p[2]]; };
  const goz = (f, r, h) => { const x = f + GER, z = YUK - h; return [r, z * CE - x * SE, x * CE + z * SE]; }, ekran = ([x, y, d]) => [W / 2 + x * od / d, uf + y * od / d];
  const Y = (f, r, h = 0) => { const q = goz(f, r, h); return q[2] < YAKIN ? null : ekran(q); };
  const cizgi = (Q) => { c.beginPath(); let b = 0; for (const q of Q) { if (!q) { b = 0; continue; } c[b ? 'lineTo' : 'moveTo'](q[0], q[1]); b = 1; } c.stroke(); };
  const kirp = (Q) => Q.flatMap((a, i) => { const b = Q[(i + 1) % Q.length], o = a[2] >= YAKIN ? [a] : []; if ((a[2] >= YAKIN) !== (b[2] >= YAKIN)) { const u = (YAKIN - a[2]) / (b[2] - a[2]); o.push(a.map((x, j) => x + (b[j] - x) * u)); } return o; }).map(ekran);
  const doldur = (Q) => { if (Q.length < 3) return; c.beginPath(); Q.forEach((q, i) => c[i ? 'lineTo' : 'moveTo'](q[0], q[1])); c.closePath(); c.fill(); };
  c.lineCap = c.lineJoin = 'round'; c.globalAlpha = 1;

  // Görülen boş yer
  const z = c.createLinearGradient(0, uf - od * 0.5, 0, H); z.addColorStop(0, '#0c0e10'); z.addColorStop(0.45, '#1b1f24'); z.addColorStop(1, '#20242a'); c.fillStyle = z;
  if (V.bos.length) doldur(kirp(V.bos.map((b, i) => { const a = i / V.bos.length * 2 * Math.PI, p = tasi([M0 + b / 100 * Math.cos(a), b / 100 * Math.sin(a)]); return goz(p[0], p[1], 0); })));

  // Dalga: her yöne yayılır, yüzeyde durur, geri döner
  const dal = az ? 0 : 0.12 + (t % TUR) * HIZ;
  if (!az) {
    const O = sonarOnu(V, tasi), halka = (R) => cizgi(Array.from({ length: ACI + 1 }, (_, i) => { const r = R(...O[i % ACI]), a = i / ACI * 2 * Math.PI; return r > 0.3 ? Y(M0 + r * Math.cos(a), r * Math.sin(a)) : null; }));
    c.strokeStyle = AK; c.lineWidth = 2.2;
    for (const [i, al] of [[0, 0.95], [0.06, 0.4], [0.12, 0.2], [0.18, 0.1]]) { const R = dal - i; if (R > 0.3 && R < 2) { c.globalAlpha = al * (1 - R / 2); halka((o) => (R < o ? R : 0)); } }
    c.lineWidth = 1.6;
    for (const [i, al] of [[0, 0.42], [0.06, 0.16]]) { c.globalAlpha = al; halka((o, yuzey) => (yuzey && o < 1.75 && dal > o ? 2 * o - dal + i : 0)); }
  }

  // Gidilecek yol
  c.globalAlpha = 1; const tehlike = en && en.d < 0.5, son = en ? en.p[0] : V.uc + yon * 1.3, U = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((i) => V.uc + (son - V.uc) * i / 12);
  c.lineWidth = 2.5; c.strokeStyle = tehlike ? KIR : AK; if (!tehlike) c.globalAlpha = 0.55;
  for (const y of [-yan - 0.03, yan + 0.03]) cizgi(U.map((q) => (k ? Y(Math.sin(k * q) / k - y * Math.sin(k * q), (1 - Math.cos(k * q)) / k + y * Math.cos(k * q)) : Y(q, y))));

  // Yüzeyler ve araç: uzaktan yakına
  const isik = (p) => { const e = az ? 0.45 : (() => { const u = dal - Math.hypot(p[0] - M0, p[1]); return u >= 0 ? 0.8 * Math.exp(-u * 2.1) : 0; })(); return Math.min(1, 0.26 * Math.max(0.1, 1 - p[2] / 20) + e) * 0.9; };
  const D = V.L.map(([a, b, tek]) => { const A = tasi(a), B = tasi(b); return { A, B, kir: tehlike && [a, b, tek].includes(en.p), d: Math.max(goz(A[0], A[1], 0)[2], goz(B[0], B[1], 0)[2]) }; }).sort((a, b) => b.d - a.d);
  let arac = false; const orta = goz(M0, 0, 0)[2];
  for (const { A, B, kir, d } of D) {
    if (!arac && d < orta) { arac = true; aracCiz(c, Y, g, yan); }
    const q = [Y(A[0], A[1]), Y(B[0], B[1]), Y(B[0], B[1], DUVAR), Y(A[0], A[1], DUVAR)]; if (q.some((x) => !x)) continue;
    const al = kir ? 1 : isik(A), renk = kir ? KIR : AK;
    for (let i = 0; i < 6; i++) {                                              // yukarı doğru solan altı şerit
      const ara = (p, r, u) => [p[0] + (r[0] - p[0]) * u, p[1] + (r[1] - p[1]) * u];
      c.globalAlpha = al * 0.6 * (1 - (i + 0.5) / 6); c.fillStyle = renk; doldur([ara(q[0], q[3], i / 6), ara(q[1], q[2], i / 6), ara(q[1], q[2], (i + 1) / 6), ara(q[0], q[3], (i + 1) / 6)]);
    }
    c.globalAlpha = al; c.strokeStyle = renk; c.lineWidth = kir ? 4 : 2.5; cizgi([q[0], q[1]]);
  }
  if (!arac) aracCiz(c, Y, g, yan);
  c.globalAlpha = 1;
  if (en) {
    const p = tasi(en.p), q = Y(p[0], p[1], DUVAR); if (!q) return;
    c.font = '600 22px "Avenir Next Condensed", "Avenir Next", system-ui, sans-serif'; c.textAlign = 'center'; c.lineWidth = 4; c.strokeStyle = KOYU; c.fillStyle = tehlike ? KIR : AK;
    const m = `${Math.round(en.d * 20) * 5} cm`, x = Math.max(44, Math.min(W - 44, q[0])), y = Math.max(24, q[1] - 6); c.strokeText(m, x, y); c.fillText(m, x, y);
  }
}

function aracCiz(c, Y, g, y) {
  const o = g.front_m, a = -g.rear_m, yuz = (P, renk) => { const Q = P.map((p) => Y(...p)); if (Q.some((q) => !q)) return; c.beginPath(); Q.forEach((q, i) => c[i ? 'lineTo' : 'moveTo'](q[0], q[1])); c.closePath(); c.fillStyle = renk; c.fill(); c.stroke(); };
  c.globalAlpha = 1; c.lineWidth = 1; c.strokeStyle = '#4a515a';
  for (const s of [-1, 1]) yuz([[o, 0.12 * s, 0.03], [o - 0.13, y * s, 0.04], [a, y * s, 0.04], [a, y * s, 0.1], [o - 0.13, y * s, 0.075]], '#14171b');
  yuz([[o, -0.12, 0.055], [o, 0.12, 0.055], [o - 0.13, y, 0.075], [0.16, 0.1, 0.13], [0.16, -0.1, 0.13], [o - 0.13, -y, 0.075]], '#2d3238');
  for (const s of [-1, 1]) yuz([[o - 0.13, y * s, 0.075], [0.16, 0.1 * s, 0.13], [-0.03, 0.1 * s, 0.125], [a, y * s, 0.1]], '#23282e');
  yuz([[0.16, -0.1, 0.13], [0.16, 0.1, 0.13], [-0.03, 0.1, 0.125], [-0.03, -0.1, 0.125]], '#343a42');
  yuz([[-0.03, -0.1, 0.125], [-0.03, 0.1, 0.125], [a, y, 0.1], [a, -y, 0.1]], '#1c2024');
  yuz([[a, -y, 0.1], [a, y, 0.1], [a, y, 0.03], [a, -y, 0.03]], '#0c0e10');
  const p = Y(a, 0.015 - y, 0.085), q = Y(a, y - 0.015, 0.085); if (p && q) { c.strokeStyle = KIR; c.lineWidth = 3; c.beginPath(); c.moveTo(...p); c.lineTo(...q); c.stroke(); }
}
