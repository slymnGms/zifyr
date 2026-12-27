/* Zifyr sürüş tekrarı, yönetmen: pist kenarı, tepe ve tekerlek yanı kameraları arasında kendiliğinden geçer (cekimler.md).
   Yalnız hesap: three.js yok, araca istek yok. surus-tekrar.js çizer, tests/test_yonetmen.py node ile sınar.
   Plan kaydın tamamından bir kez çıkar: aynı an her izleyişte ve videoda aynı kameradan görünür. */
import { yakin } from './surus-hesap.js';
const kis = (x, a, b) => Math.max(a, Math.min(b, x));
const SIRA = ['kenar', 'teker', 'kenar', 'tepe'], SURE = { kenar: 6, teker: 4.5, tepe: 5 }, EN_AZ = 2.5, UZAK = 3.2, YAKIN = 0.55, DURAN = 0.15;

/* Pist kenarı kamerası [t0, t1] arasındaki yolun yanında durur: aracın geçtiği yere YAKIN'dan çok sokulmaz */
function yerBul(t, Y, t0, t1, yan) {
  const a = yakin(t, t0), b = Math.max(a, yakin(t, t1)), o = yakin(t, t0 + (t1 - t0) * 0.55); let en = null;
  for (const taraf of [yan, -yan]) for (const uz of [0.85, 1.1, 1.4, 1.8]) {
    const x = Y.x[o] + Math.cos(Y.yon[o]) * uz * taraf, z = Y.z[o] - Math.sin(Y.yon[o]) * uz * taraf; let d = 1e9;
    for (let i = a; i <= b; i++) { const q = Math.hypot(Y.x[i] - x, Y.z[i] - z); d = Math.min(d, q); }
    const puan = Math.min(d, YAKIN) * 10 - uz * 0.3 - (taraf === yan ? 0 : 0.2); if (!en || puan > en.puan) en = { x, z, d, puan };
  }
  return en;
}

/* Geçişler: [{ t0, t1, tur, yan, x, z }]. t: örnek zamanları, Y: yolHesapla, v: hız */
export function plan(t, Y, v) {
  const son = t.at(-1), P = []; let bas = t[0], n = 0, yan = 1;
  while (bas < son - 1e-6) {
    let tur = SIRA[n % SIRA.length], bit = bas + SURE[tur]; if (son - bit < EN_AZ) bit = son;
    let yer = {};
    if (tur === 'kenar') {
      // Hızlı geçişte bölüm kısalır: araç kameradan çok uzaklaşmadan kesilir
      const a = yakin(t, bas), b = yakin(t, bit); let yol = 0; for (let i = a + 1; i <= b; i++) yol += Math.hypot(Y.x[i] - Y.x[i - 1], Y.z[i] - Y.z[i - 1]);
      const kisa = bas + Math.max(EN_AZ, Math.min(SURE.kenar, 2 * UZAK * (t[b] - t[a]) / Math.max(0.01, yol))); if (son - kisa >= EN_AZ) bit = Math.min(bit, kisa);
      const q = yerBul(t, Y, bas, bit, yan); if (q.d < 0.4) tur = 'tepe'; else yer = { x: q.x, z: q.z };
    }
    // Araç bu bölümde duruyorsa yeni kamera açma: öncekini uzat
    let en = 0; for (let i = yakin(t, bas); i < t.length && t[i] <= bit; i++) en = Math.max(en, Math.abs(v?.[i] ?? 0));
    if (P.length && en < DURAN) P.at(-1).t1 = bit; else { P.push({ t0: bas, t1: bit, tur, yan, ...yer }); n++; yan = -yan; }
    bas = bit;
  }
  return P;
}

/* x anının geçişi */
export function gecis(P, x) { let i = P.length - 1; while (i > 0 && P[i].t0 > x) i--; return P[i]; }

/* Kameranın yeri, baktığı yer ve görüş açısı. A: {x, z, yon}; yumusak: gecikmeli yön; oran: en / boy */
export function kamera(p, x, A, yumusak, oran) {
  const o = kis((x - p.t0) / Math.max(0.1, p.t1 - p.t0), 0, 1), sn = Math.sin(A.yon), cs = Math.cos(A.yon), dar = oran < 1.1 ? 1.25 : 1;
  if (p.tur === 'kenar') { const u = Math.hypot(A.x - p.x, A.z - p.z); return { yer: [p.x, 0.17, p.z], bak: [A.x, 0.07, A.z], fov: kis(2 * Math.atan(0.42 * dar / Math.max(0.4, u)) * 180 / Math.PI, 14, 62) }; }      // uzaklaştıkça yakınlaştırır
  if (p.tur === 'teker') { const y = p.yan, f = -0.42 + o * 0.1; return { yer: [A.x + cs * 0.34 * y + sn * f, 0.085, A.z - sn * 0.34 * y + cs * f], bak: [A.x + cs * 0.1 * y + sn * 0.35, 0.06, A.z - sn * 0.1 * y + cs * 0.35], fov: 58 }; }
  const s2 = Math.sin(yumusak), c2 = Math.cos(yumusak), h = (1.9 + o * 0.5) * dar; return { yer: [A.x - s2 * 0.5, h, A.z - c2 * 0.5], bak: [A.x + s2 * 0.15, 0, A.z + c2 * 0.15], fov: 42 };
}
