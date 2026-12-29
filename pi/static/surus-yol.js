/* Zifyr sürüş uygulaması: kamera görüntüsünde aracın gideceği yol. Direksiyonun verdiği yay, kameranın yüksekliği ve eğimiyle
   görüntüye düşürülür. Araçta ölçüler hello mesajından (config.json → geometry, konfor.cizgi), tanıtım sayfasında buradan gelir.
   Arka görüntü ekranda ayna gibidir: direksiyon sağa, çizgi sağa. */
export const KAM = { on: { y: 0.135, z: 0.27, egim: 7, fov: 92 }, arka: { y: 0.15, z: -0.235, egim: 13, fov: 100 } };
export const YANKAM = { y: 0.0892, z: 0.0475, x: 0.1348, yon: 64, egim: 8, fov: 102 };      // pi/yan_kamera.py → yer (tests/test_ayna.py karşılaştırır)
export const OLCU = { wheelbase_m: 0.329, front_m: 0.455, rear_m: 0.121, body_half_m: 0.163, max_steer_deg: 24 };
/* Odak uzaklığı, görüntü alanının yüksekliği 1 iken. oran: alanın en/boyu; kare: kamera karesinin en/boyu (alanı doldurur, taşan kırpılır) */
export const odak = (C, oran, kare = 16 / 9) => Math.max(oran, kare) / 2 / Math.tan(C.fov * Math.PI / 360);
export const aci = (d, expo) => (1 - expo) * d + expo * d ** 3;                                  // zifyr.py expo()

/* Kamera karesinin ekrandaki yeri. Yanlar ve alt kenar hiç kırpılmaz: köşeye denk gelen engel görünmeden çarpılıyordu.
   Yalnız üstten, ufkun üstündeki gökyüzünden en çok beşte biri kırpılır; yatayda bu yetmezse kare küçülür, yanlarda boşluk kalır.
   Dikeyde göstergeler karenin altındadır; kısa telefonda sığmaz, kare onların arkasında kalır. */
export function kareYeri(yatay, W, H, kare = 16 / 9) {
  let h = W / kare;
  if (!yatay) { const y = Math.min(52, H - 190 - h); return { x: 0, w: W, y: y < -h / 5 ? 0 : y, h }; }
  h = Math.min(h, H / 0.8);
  return { x: (W - h * kare) / 2, w: h * kare, y: h > H ? H - h : (H - h) / 2, h };
}

/* Yerdeki noktanın görüntüdeki yeri (alanın yüzdesi). x: sağa, z: aksların ortasından ileri, h: yerden yükseklik (m) */
const dusur = (yon, oran, K, kare) => {
  const C = K[yon], f = odak(C, oran, kare), q = C.egim * Math.PI / 180, ca = Math.cos(q), sa = Math.sin(q), isr = yon === 'on' ? 1 : -1;
  return (x, z, h = 0) => { const ile = (z - C.z) * isr, der = ile * ca + (C.y - h) * sa, asa = (C.y - h) * ca - ile * sa; return der < 0.05 ? null : [50 + 100 * f * x / der / oran, 50 + 100 * f * asa / der]; };
};
/* Engelin yanından geçerken aracın seçtiği yol: gövde ortasının izi. P: telemetri asistan.engelGec.yol, arka akstan [ileri, sağ] cm */
export function kacisIzi(P, oran, { K = KAM, G = OLCU, kare = 16 / 9 } = {}) {
  const yere = dusur('on', oran, K, kare), y = (p) => p[0].toFixed(2) + ' ' + p[1].toFixed(2);
  const N = P.filter(([a]) => a > G.front_m * 100).map(([a, b]) => yere(b / 100, a / 100 - G.wheelbase_m / 2)).filter(Boolean);      // gövdenin altındaki parça çizilmez
  const s = N.length > 2 ? `M${y(N[0])}` + N.slice(1, -1).map((p, i) => `Q${y(p)} ${y([(p[0] + N[i + 2][0]) / 2, (p[1] + N[i + 2][1]) / 2])}`).join('') : '';
  return ['M0 0', s || 'M0 0', 'M0 0'];
}

/* Araç hızlandıkça direksiyonu kısar, çizgi de aynı kadar düzleşir. kis: aracın o an uyguladığı çarpan (telemetri steerScale);
   yoksa (tanıtım sayfası) azalt × gaz ile hesaplanır. */
/* Yolun yerdeki noktası: nokta(arka akstan metre, yanda metre, yükseklik) → görüntünün yüzdesi; b0: çizginin başladığı yer, isr: ön 1, arka −1 */
export function yerde(yon, d, oran, { K = KAM, G = OLCU, expo = 0.35, kare = 16 / 9, azalt = 0, gaz = 0, kis = null } = {}) {
  const D = Math.PI / 180, yere = dusur(yon, oran, K, kare), isr = yon === 'on' ? 1 : -1;
  const kp = Math.tan(aci(d, expo) * (kis ?? 1 - azalt * Math.abs(gaz)) * G.max_steer_deg * D) / G.wheelbase_m, duz = Math.abs(kp) < 1e-4;
  const nokta = (m, y, h = 0) => {                                      // arka akstan m metre, yanda y (+ sağ)
    const a = m * kp, x = (duz ? 0 : (1 - Math.cos(a)) / kp) + y * Math.cos(a), z = (duz ? m : Math.sin(a) / kp) - y * Math.sin(a) - G.wheelbase_m / 2;
    return yere(x, z, h);
  };
  const b0 = yon === 'on' ? G.front_m + 0.13 : -(G.rear_m + 0.2);      // burnun ve yüzgeç ucunun biraz ötesi: kamera daha yakını görmez
  return { nokta, b0, isr, G };
}
/* Üç parça (yakın, orta, uzak), her biri iki tekerlek izi; birim: alanın yüzdesi */
export function izler(yon, d, oran, ayar) {
  const { nokta, b0, isr, G } = yerde(yon, d, oran, ayar);
  return [[0, 0.22], [0.27, 0.62], [0.7, 1.35]].map(([a, b]) => [-G.body_half_m, G.body_half_m].map((y) => { let s = ''; for (let i = 0; i <= 6; i++) { const p = nokta(b0 + isr * (a + (b - a) * i / 6), y); if (p) s += (s ? 'L' : 'M') + p[0].toFixed(2) + ' ' + p[1].toFixed(2); } return s; }).join('') || 'M0 0');
}
