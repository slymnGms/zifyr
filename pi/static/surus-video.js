/* Zifyr kayıt videosu: kareleri telefonda ya da bilgisayarda tek videoya çevirir, istenirse hız ve g yazar.
   Pi yalnız kareleri verir (izlerken verdiği gibi); çizim ve sıkıştırma tarayıcıda. Araç yürürken kare istenmez. */
import { yaziAn, kareAn, bindir } from './surus-hesap.js';
const TUR = ['video/mp4;codecs=avc1.42E01E', 'video/mp4', 'video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm'];
export const videoTuru = () => (typeof MediaRecorder === 'function' && HTMLCanvasElement.prototype.captureStream ? TUR.find((x) => MediaRecorder.isTypeSupported(x)) : null) || null;
const bekle = (ms) => new Promise((r) => setTimeout(r, ms));
const resimYap = (b) => new Promise((tamam, hata) => { const i = new Image(), u = URL.createObjectURL(b); i.onload = () => { URL.revokeObjectURL(u); tamam(i); }; i.onerror = () => { URL.revokeObjectURL(u); hata(new Error('kare')); }; i.src = u; });

/* id: kayıt, V: kayıt verisi, kare: tek kameranın kareleri. durum(oran, evre) ilerlemeyi yazar; yuruyor() araç hareketliyse true; sinyal: AbortSignal */
export async function videoYap({ id, V, kare, yazi, durum, yuruyor, sinyal, ad = '' }) {
  const { t, s } = V, dur = () => { if (sinyal.aborted) throw new DOMException('iptal', 'AbortError'); }, blob = [];
  for (let i = 0; i < kare.length; i++) {
    dur(); while (yuruyor()) { durum(i / kare.length * 0.3, 'bekle'); await bekle(500); dur(); }
    const r = await fetch(`/kayit/${id}/kare/${kare[i][2]}`, { signal: sinyal }); if (!r.ok) throw new Error('kare'); blob.push(await r.blob()); durum((i + 1) / kare.length * 0.3, 'al');
  }
  const ilk = await resimYap(blob[0]), T = document.createElement('canvas'); T.width = ilk.naturalWidth & ~1; T.height = ilk.naturalHeight & ~1;
  const c = T.getContext('2d'), aile = getComputedStyle(document.body).fontFamily, t0 = Math.max(t[0], kare[0][0]), son = t.at(-1), sure = Math.max(0.5, son - t0);
  const ciz = (img, x) => { c.drawImage(img, 0, 0, T.width, T.height); if (yazi) bindir(c, T.width, T.height, yaziAn(t, s, x), aile, T.width, ad); };
  ciz(ilk, t0);
  let no = 0, hazir = ilk;
  return kaydet(T, 20, sure, sinyal, (o, e) => durum(0.3 + 0.7 * o, e), async (gecen) => {
    const x = Math.min(son, t0 + gecen), q = kare.indexOf(kareAn(kare, x)); if (q !== no) { no = q; hazir = await resimYap(blob[q]).catch(() => hazir); } ciz(hazir, x);
  });
}

/* 3D tekrarın videosu: S (surus-tekrar.js Tekrar) seçili görünüşten çizer. Araçtan hiçbir şey istenmez. */
export async function videoYap3({ S, V, yazi, durum, sinyal }) {
  const { t, s } = V, T = document.createElement('canvas'), geri = S.cekimAc(T.width = 1280, T.height = 720), c = T.getContext('2d'), aile = getComputedStyle(document.body).fontFamily, sure = Math.max(0.5, t.at(-1) - t[0]); let once = 0;
  const ciz = (g) => { const x = Math.min(t.at(-1), t[0] + g); S.an(x, g - once); once = g; c.drawImage(S.tuval, 0, 0, T.width, T.height); if (yazi) { c.save(); c.translate(0, T.height - 480); bindir(c, 640, 480, yaziAn(t, s, x), aile, T.width); c.restore(); } };
  try { ciz(0); return await kaydet(T, 30, sure, sinyal, durum, ciz); } finally { geri(); S.degisti?.(); }
}

/* T tuvalini gerçek zamanda videoya yazar. ciz(gecen sn) her karede çağrılır */
export async function kaydet(T, fps, sure, sinyal, durum, ciz) {
  const tur = videoTuru(), akis = T.captureStream(fps), K = new MediaRecorder(akis, { mimeType: tur, videoBitsPerSecond: 5e6 }), parca = [];
  K.ondataavailable = (e) => { if (e.data.size) parca.push(e.data); }; const bitti = new Promise((r, h) => { K.onstop = r; K.onerror = () => h(new Error('kayıt')); });
  try {
    K.start(1000); let gecen = 0, once = performance.now();
    while (gecen < sure) {
      await bekle(1000 / fps); if (sinyal.aborted) throw new DOMException('iptal', 'AbortError');
      if (document.hidden) { if (K.state === 'recording') K.pause(); durum(gecen / sure, 'gizli'); once = performance.now(); continue; }      // arka sekmede tarayıcı yavaşlar: video bozulmasın
      if (K.state === 'paused') K.resume();
      const a = performance.now(); gecen += (a - once) / 1000; once = a; await ciz(Math.min(sure, gecen)); durum(Math.min(1, gecen / sure), 'yap');
    }
    K.stop(); await bitti;
  } finally { if (K.state !== 'inactive') K.stop(); akis.getTracks().forEach((q) => q.stop()); }
  const b = new Blob(parca, { type: tur.split(';')[0] }); if (!b.size) throw new Error('boş'); return b;
}
