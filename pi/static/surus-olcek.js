/* Zifyr: kamera görüntüsündeki bir noktanın yerdeki uzaklığı ve oradaki ölçek. Yalnız hesap; tests/test_alt_bakis.py node ile sınar.
   K: { y: kameranın yerden yüksekliği (m), egim: aşağı bakış (°), fov: yatay görüş (°), burun: kameradan aracın burnuna (m) }.
   Zemin düz sayılır: yerden yüksekte duran şeyler olduğundan yakın ve büyük görünür. */
const D = Math.PI / 180;

/* u, v: karedeki yer (0–1, sol üstten); oran: karenin en / boyu. Dönüş: { burundan (m), metre (1 metre, kare eninin kaç katı) } ya da null */
export function yer(K, u, v, oran) {
  const f = 0.5 / Math.tan(K.fov / 2 * D), asa = (v - 0.5) / oran, q = K.egim * D, alt = f * Math.sin(q) + asa * Math.cos(q);
  if (alt <= 0.004) return null;                                  // ufuk ve üstü
  const ileri = K.y * (f * Math.cos(q) - asa * Math.sin(q)) / alt; if (ileri > 5) return null;
  return { burundan: ileri - K.burun, metre: f / (ileri * Math.cos(q) + K.y * Math.sin(q)) };
}

/* Görünen genişliğe sığan yuvarlak uzunluk. metre: 1 metrenin ekrandaki piksel karşılığı, en: ekran eni (piksel) */
export function cubuk(metre, en) { let s = null; for (const cm of [1, 2, 5, 10, 20, 50, 100]) if (cm / 100 * metre <= en * 0.5) s = cm; return s; }
