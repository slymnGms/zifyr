/* Zifyr, kayıt izleme hesapları: aracın yolu, ara değerler, hız ve g yazısı. Ekrana ve ağa dokunmaz (tests/test_kayit_tekrar.py node ile sınar).
   Eksenler surus-alan.js ile aynı: metre, x sol, z ileri; yön 0 iken burun +z, sola dönüş artı. */
import { ARAC, SENSOR } from './surus-demo.js';
import { OLCU } from './surus-yol.js';
const RAD = Math.PI / 180, BOSLUK = 0.6;
const tr = (n, k = 1) => n.toFixed(k).replace('.', ',');

/* Aracın ölçüleri karşılama mesajından (arac profili); bağlantı yoksa ve tanıtım sayfasında Zifyr'inki.
   sensor: [ileri, sağ, açı], arka akstan, kayıttaki u sütunuyla aynı sırada. */
export function olculer(hello) {
  const G = { ...OLCU, ...hello?.geometry }, S = hello?.sonars;
  return { dingil: hello?.geometry ? G.wheelbase_m : ARAC.dingil, aks: hello?.geometry ? G.wheelbase_m / 2 : ARAC.aks, teker: (hello?.arac?.tekerCap ?? 0.1) / 2, azami: G.max_steer_deg, sensor: S ? S.map((q) => [q.f, q.r, q.a]) : SENSOR };
}

/* Son örneğin sırası: t[i] <= x */
export function yakin(t, x) { let a = 0, b = t.length - 1; while (a < b) { const m = (a + b + 1) >> 1; if (t[m] <= x) a = m; else b = m - 1; } return a; }

/* Hızdan ve dönüşten yol. Dönüş jiroskoptan; yoksa direksiyon açısından. Kayıtta boşluk varsa araç orada durur, uydurma yol çizilmez. */
export function yolHesapla(t, s, { dingil, teker } = olculer()) {
  const n = t.length, Y = { x: new Float32Array(n), z: new Float32Array(n), yon: new Float32Array(n), teker: new Float32Array(n), uzun: 0 };
  for (let i = 1; i < n; i++) {
    const dt = t[i] - t[i - 1], v0 = s.v?.[i - 1], v1 = s.v?.[i], bos = dt > BOSLUK || dt <= 0 || v0 == null || v1 == null;
    const v = bos ? 0 : (v0 + v1) / 2, gz = s.gz?.[i], d = s.d?.[i];
    const w = bos ? 0 : gz != null ? gz * RAD : d != null ? -v * Math.tan(d * RAD) / dingil : 0;
    const a = Y.yon[i - 1] + w * dt / 2;
    Y.yon[i] = Y.yon[i - 1] + w * dt; Y.x[i] = Y.x[i - 1] + Math.sin(a) * v * dt; Y.z[i] = Y.z[i - 1] + Math.cos(a) * v * dt;
    Y.teker[i] = Y.teker[i - 1] + v * dt / teker; Y.uzun += Math.abs(v) * dt;
  }
  return Y;
}

/* İki örnek arasında x anındaki değer. Boşlukta ve ölçüm yokken ara değer üretilmez. */
export function ara(t, dizi, x) {
  if (!dizi) return null;
  const i = yakin(t, x), a = dizi[i], b = dizi[i + 1], dt = t[i + 1] - t[i];
  if (a == null) return null;
  return b == null || !(dt > 0 && dt <= BOSLUK) ? a : a + (b - a) * Math.max(0, Math.min(1, (x - t[i]) / dt));
}

/* Yatay ivme (g): son 0,2 saniyenin en büyüğü. gt, kartın iki örnek arasında yakaladığı tepedir. Ortalama almak çarpmayı saklardı. İvme ölçülmemişse null. */
export function gDegeri(t, s, x) {
  let en = null;
  for (let i = yakin(t, x); i >= 0 && t[i] > x - 0.2 && t[i] <= x + 0.001; i--) { const ax = s.ax?.[i], ay = s.ay?.[i]; if (ax != null && ay != null) en = Math.max(en ?? 0, Math.hypot(ax, ay), s.gt?.[i] ?? 0); }
  return en;
}

/* Görüntünün üstündeki yazı; izlerken ve videoda aynı. */
export function yaziAn(t, s, x) { const v = ara(t, s.v, x), g = gDegeri(t, s, x); return { hiz: v == null ? '—' : tr(Math.abs(v) * 3.6), g: g == null ? '—' : tr(g), v, gd: g }; }

/* Seçilen kameranın x anındaki karesi: [t, yön, yer] ya da ilk kare */
export function kareAn(kare, x) { let q = kare[0]; for (const k of kare) { if (k[0] <= x + 0.001) q = k; else break; } return q; }

export function mesafeYaz(km) { return km < 1 ? [String(Math.round(km * 1000)), 'm'] : [tr(km, km < 10 ? 2 : 1), 'km']; }
export function sureYaz(sn) { sn = Math.round(sn); const d = Math.floor(sn / 60), sa = Math.floor(d / 60); return sa ? `${sa} sa ${d % 60} dk` : d ? `${d} dk ${sn % 60} sn` : `${sn} sn`; }

/* w × h piksellik görüntünün üstüne hız ve g. Yazı boyu genişliğe göre; koyu ve açık görüntüde okunur. */
export function bindir(c, w, h, y, aile, gen = w, ad = '') {
  const b = Math.max(20, w * 0.085), k = b * 0.42, p = w * 0.04, z = c.createLinearGradient(0, h - b * 2.2, 0, h);
  z.addColorStop(0, 'rgb(6 7 8 / 0)'); z.addColorStop(1, 'rgb(6 7 8 / .78)'); c.fillStyle = z; c.fillRect(0, h - b * 2.2, gen, b * 2.2);
  c.textBaseline = 'alphabetic'; c.textAlign = 'left'; const alt = h - p;
  const yaz = (deger, birim, x) => { c.fillStyle = '#eef1f5'; c.font = `600 ${b}px ${aile}`; c.fillText(deger, x, alt); const g = c.measureText(deger).width; c.fillStyle = '#c9ced6'; c.font = `400 ${k}px ${aile}`; c.fillText(birim, x + g + b * 0.16, alt); return x + g + b * 0.16 + c.measureText(birim).width; };
  c.font = `600 ${b}px ${aile}`; const hizEn = c.measureText('88,8').width;      // sabit sütun: hane sayısı değişince g yazısı kaymaz
  c.font = `400 ${k}px ${aile}`; const birimEn = c.measureText('km/sa').width;
  const gX = p + hizEn + b * 0.16 + birimEn + b * 0.7; yaz(y.hiz, 'km/sa', p); yaz(y.g, 'g', gX);
  /* Araç adı sağ altta; hız ve g yazısına değmez, sığmazsa daralır */
  if (ad) { const son = gX + hizEn + k * 1.6; c.font = `600 ${k * 1.15}px ${aile}`; c.fillStyle = '#eef1f5'; c.textAlign = 'right'; if (gen - p - son > b) c.fillText(ad, gen - p, alt, gen - p - son); c.textAlign = 'left'; }
}

/* 3D tekrarın sağ altı: gaz, fren ve direksiyon. Değerlerin yazısı ekranda ayrıca var. */
export function pedal(c, w, h, { g, fr, d }, aile, azami = OLCU.max_steer_deg) {
  const p = 16, y = h - p, B = 64, yaz = (m, x, hiza) => { c.font = `400 14px ${aile}`; c.fillStyle = '#c9ced6'; c.textAlign = hiza; c.fillText(m, x, y); };
  const cubuk = (x, k, renk) => { c.fillStyle = 'rgb(255 255 255 / .16)'; c.fillRect(x, y - 20 - B, 10, B); c.fillStyle = renk; const u = Math.min(1, Math.max(0, k)) * B; c.fillRect(x, y - 20 - u, 10, u); };
  c.textBaseline = 'alphabetic'; const X = w - p;
  cubuk(X - 22, fr ?? 0, '#ff3b2f'); yaz('Fren', X, 'right'); cubuk(X - 64, Math.abs(g ?? 0), '#eef1f5'); yaz((g ?? 0) < -0.02 ? 'Geri' : 'Gaz', X - 59, 'center');
  const m = X - 130, e = 36, dx = Math.max(-1, Math.min(1, (d ?? 0) / azami)) * e; yaz('Direksiyon', m, 'center');
  c.fillStyle = 'rgb(255 255 255 / .16)'; c.fillRect(m - e, y - 34, e * 2, 4); c.fillStyle = '#eef1f5'; c.fillRect(Math.min(m, m + dx), y - 34, Math.abs(dx), 4); c.beginPath(); c.arc(m + dx, y - 32, 7, 0, 7); c.fill();
}
