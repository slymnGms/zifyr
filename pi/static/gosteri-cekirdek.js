/* Işık gösterisinin hesap kısmı (ekran yok): çakma sınırı, parçadan dizi çıkarma, örnek parça. Kurallar pi/isik_gosteri.py ile aynıdır.
   Olay: [başlangıç ms, süre ms, bölge no, tür, parlaklık %] */
export const BOLGE = 5, TIP = { vur: 250, sabit: 800, akis: 600, nefes: 1500 };
export const EN_COK = 5000, EN_UZUN = 600000, EN_KISA = 120, ARA = 360, BIRLIK = 80;

/* Çakma sınırına ve üst üste binmeye uymayanı atar; sıralı yeni dizi döner */
export function sinirla(olay) {
  const biter = Array(BOLGE).fill(0), out = []; let grup = -10000;
  for (const x of [...olay].sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2])) {
    const d = x[0] - grup;
    if (x[1] < EN_KISA || x[0] < biter[x[2]] || (d > BIRLIK && d < ARA)) continue;
    if (d >= ARA) grup = x[0];
    biter[x[2]] = x[0] + x[1]; out.push(x);
    if (out.length === EN_COK) break;
  }
  return out;
}

/* Bir olay ekler; yakındaki çakmaya hizalar, sonrakine değmesin diye kısaltır. Dönüş: {olay, i} ya da {hata: 'dolu' | 'sik' | 'cok'} */
export function ekle(olay, yeni, sure) {
  if (olay.length >= EN_COK) return { hata: 'cok' };
  let [t, uz, b, tip, g] = yeni; t = Math.max(0, Math.min(sure - EN_KISA, Math.round(t)));
  const yakin = olay.filter((x) => Math.abs(x[0] - t) <= BIRLIK).sort((x, y) => Math.abs(x[0] - t) - Math.abs(y[0] - t))[0];
  if (yakin) t = yakin[0];
  if (olay.some((x) => x[2] === b && x[0] <= t && t < x[0] + x[1])) return { hata: 'dolu' };
  const son = Math.min(sure, ...olay.filter((x) => x[2] === b && x[0] > t).map((x) => x[0]));
  uz = Math.min(uz, son - t); if (uz < EN_KISA) return { hata: 'dolu' };
  const x = [t, uz, b, tip, g], out = sinirla([...olay, x]);
  return out.length === olay.length + 1 ? { olay: out, i: out.indexOf(x) } : { hata: 'sik' };
}

/* Ses örneklerinden (tek kanal) dizi. Vuruşlar bas ve tiz enerjisinin ani artışından bulunur; en güçlüler sınıra sığana kadar alınır */
export function hazirla(ses, hz) {
  const adim = Math.round(hz / 100), n = Math.floor(ses.length / adim), sure = Math.min(EN_UZUN, Math.round(ses.length / hz * 1000));
  const bas = new Float32Array(n), tiz = new Float32Array(n), a = 1 - Math.exp(-2 * Math.PI * 150 / hz), c = 1 - Math.exp(-2 * Math.PI * 2500 / hz);
  let l1 = 0, l2 = 0, h = 0;
  for (let i = 0, k = 0; i < n; i++) { let p = 0, q = 0; for (let j = 0; j < adim; j++, k++) { const x = ses[k]; l1 += a * (x - l1); l2 += a * (l1 - l2); h += c * (x - h); p += Math.abs(l2); q += Math.abs(x - h); } bas[i] = p / adim; tiz[i] = q / adim; }
  const vurus = (e) => {
    const f = new Float32Array(n); let tepe = 0; for (let i = 4; i < n; i++) { f[i] = Math.max(0, e[i] - e[i - 4]); if (f[i] > tepe) tepe = f[i]; }
    if (tepe < 1e-4) return [];
    const top = new Float64Array(n + 1); for (let i = 0; i < n; i++) top[i + 1] = top[i] + f[i];
    const L = []; for (let i = 1; i < n - 1; i++) { if (f[i] < f[i - 1] || f[i] <= f[i + 1]) continue; const x = Math.max(0, i - 60), y = Math.min(n, i + 60), ort = (top[y] - top[x]) / (y - x); if (f[i] > ort * 1.8 + tepe * 0.05) L.push([Math.max(0, i - 2) * 10, f[i] / tepe]); }
    return L;
  };
  const sec = (L, var_) => { const out = [...var_]; for (const x of L.sort((p, q) => q[1] - p[1])) if (out.every((y) => Math.abs(y[0] - x[0]) >= ARA + 10)) out.push(x); return out.sort((p, q) => p[0] - q[0]); };
  const T = vurus(tiz), B = sec(vurus(bas), []), hep = sec(T.map((x) => [...x]), B), basMi = new Set(B.map((x) => x[0]));
  if (hep.length < sure / 8000) { const out = []; for (let t = 0, i = 0; t + 2000 <= sure; t += 2000, i++) for (const b of i % 2 ? [1, 3] : [0, 2, 4]) out.push([t, 1900, b, 'nefes', 70]); return { sure, olay: sinirla(out) }; }      // vuruşu belirsiz parça: yavaş nefes
  const out = [];
  hep.forEach(([t, g], i) => {
    const ara = (hep[i + 1]?.[0] ?? sure) - t, uz = Math.max(EN_KISA, Math.min(320, ara - 20)), p = Math.round(55 + 45 * Math.sqrt(g));
    if (t + uz > sure) return;
    if (basMi.has(t)) { out.push([t, uz, 2, 'vur', p]); out.push([t, uz, 4, 'vur', p]); }
    if (!basMi.has(t) || T.some((x) => Math.abs(x[0] - t) <= BIRLIK && x[1] > 0.4)) out.push([t, uz, 0, 'vur', p]);
    if (i % 4 === 0) { const son = (hep[i + 4]?.[0] ?? sure) - t; if (son > 700) { out.push([t, Math.min(700, son), 3, 'akis', 90]); out.push([t, Math.min(1800, son), 1, 'nefes', 60]); } }
  });
  return { sure, olay: sinirla(out) };
}

/* Kendi ürettiğimiz 16 saniyelik ritim: dosya seçmeden denemek için; telifli hiçbir şey içermez */
export function ornekParca(hz = 22050) {
  const s = new Float32Array(hz * 16), vur = (t, f) => { const b = Math.round(t * hz); for (let i = 0; i < hz * 0.45 && b + i < s.length; i++) s[b + i] += f(i / hz); };
  let r = 7; const gurultu = () => ((r = (r * 16807) % 2147483647) / 1073741823.5 - 1), nota = [55, 55, 65.41, 49];
  for (let k = 0; k < 32; k++) {
    const t = k / 2;
    if (k % 4 !== 3 || k > 16) vur(t, (x) => 0.7 * Math.sin(2 * Math.PI * (48 * x + 4 * (1 - Math.exp(-x * 30)))) * Math.exp(-x * 9));
    if (k % 2) vur(t, (x) => 0.22 * gurultu() * Math.exp(-x * 22));
    const f = nota[Math.floor(k / 4) % 4]; for (const m of [0, 0.25]) vur(t + m, (x) => 0.16 * Math.sin(2 * Math.PI * 2 * f * x) * Math.exp(-x * 6));
  }
  return { ses: s, hz };
}
export function wav({ ses, hz }) {
  const b = new DataView(new ArrayBuffer(44 + ses.length * 2)), y = (o, m) => [...m].forEach((c, i) => b.setUint8(o + i, c.charCodeAt(0)));
  y(0, 'RIFF'); b.setUint32(4, 36 + ses.length * 2, true); y(8, 'WAVEfmt '); b.setUint32(16, 16, true); b.setUint16(20, 1, true); b.setUint16(22, 1, true);
  b.setUint32(24, hz, true); b.setUint32(28, hz * 2, true); b.setUint16(32, 2, true); b.setUint16(34, 16, true); y(36, 'data'); b.setUint32(40, ses.length * 2, true);
  for (let i = 0; i < ses.length; i++) b.setInt16(44 + i * 2, Math.max(-1, Math.min(1, ses[i])) * 32767, true);
  return new Blob([b], { type: 'audio/wav' });
}

/* Aracın saati: en kısa gidiş gelişli yanıta güvenilir. ornek: [gönderilen, gelen, aracın saati] ms */
export function saatFarki(ornek) { const [a, b, c] = ornek.reduce((x, y) => (y[1] - y[0] < x[1] - x[0] ? y : x)); return { fark: c - (a + b) / 2, yol: b - a }; }
