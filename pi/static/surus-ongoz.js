/* Zifyr ön göz (nesne-tanima.md): ön kamerada görülen kişi, hayvan, araç, bisiklet ve top. Ne olduğuna, yolda mı kenarda mı olduğuna araç karar verir
   (pi/on_goz.py, telemetride onGoz); burası çizer. Ağa ve sayfaya dokunmaz (tests/test_on_goz_ekran.py node ile sınar). Aynı kural telefonda OnGoz.swift, benzetimde OnGoz.cs.
   Yoldaki: dolu çerçeve, koyu etiket; yoldaki canlının etiketi kırmızı. Kenardaki: yalnız ince köşeler. Uzaklık yalnız araç yazdıysa (sensör ölçtüyse) çıkar. */
const TUR = { kisi: 'Kişi', hayvan: 'Hayvan', arac: 'Araç', bisiklet: 'Bisiklet', top: 'Top' }, CANLI = ['kisi', 'hayvan'];
export const TUR_AD = TUR;
const kis = (x, a, b) => Math.max(a, Math.min(b, x)), f1 = (x) => +x.toFixed(1);

/* Telemetrideki nesne → çizim (kare 100 × 100 birim). null: çizilmez */
export function cerceve(q) {
  if (!q?.k || !TUR[q.tur]) return null;
  const [x, y, w, h] = q.k, x0 = kis(x * 100, 0.5, 99.5), x1 = kis((x + w) * 100, 0.5, 99.5), y0 = kis(y * 100, 0.5, 99.5), y1 = kis((y + h) * 100, 0.5, 99.5);
  if (x1 - x0 < 0.8 || y1 - y0 < 0.8) return null;
  const a = (x1 - x0) * 0.26, b = (y1 - y0) * 0.26, canli = q.yol && CANLI.includes(q.tur), N = (...p) => p.map(f1).join(' ');
  const d = q.yol ? `M${N(x0, y0)}H${f1(x1)}V${f1(y1)}H${f1(x0)}Z`
    : `M${N(x0, y0 + b)}V${f1(y0)}H${f1(x0 + a)}M${N(x1 - a, y0)}H${f1(x1)}V${f1(y0 + b)}M${N(x1, y1 - b)}V${f1(y1)}H${f1(x1 - a)}M${N(x0 + a, y1)}H${f1(x0)}V${f1(y1 - b)}`;
  const sagda = x0 > 70, icte = y1 > 90;                                        // etiket ayağın altında: tepede ayna ve düğmeler var. Sağda sağ kenara, en altta çerçevenin içine
  return { v: true, d, c: canli ? '#ff3b2f' : q.yol ? '#fff' : '#c9ced6', w: q.yol ? 2 : 1.5, yazi: TUR[q.tur], m: q.d == null ? '' : `${q.d.toFixed(1).replace('.', ',')} m`,
    z: canli ? '#c4231a' : q.yol ? 'rgb(6 7 8 / .78)' : 'rgb(6 7 8 / .5)', x: `${f1(sagda ? x1 : x0)}%`, y: `${f1(y1)}%`, t: `translate(${sagda ? '-100%' : '0'}, ${icte ? 'calc(-100% - 4px)' : '3px'})` };
}

/* Ekran okuyucu ve sesli özet: önce yoldakiler */
export const soz = (L) => L.map((q) => `${TUR[q.tur]} ${q.yol ? 'yolda' : 'kenarda'}`).join(', ');

export class OnGoz {
  constructor(soyle = () => {}) { this.soyle = soyle; this.bozuk = false; }
  /* Telemetriden. Tavan açıkken tanıma durursa bir kez söylenir: sürücü çalışmayan bir şeye güvenmesin */
  oku(G) {
    this.G = G || null; const bozuk = !!(G?.tavan && G.neden && G.neden !== 'Ön kameradan tanıma bekleniyor');
    if (bozuk && !this.bozuk) this.soyle(`Canlı görünce yavaşlama şu an çalışmıyor. ${G.neden}`, 4200);
    this.bozuk = bozuk;
  }
  /* Dikeyde şerit: gaz canlı yüzünden kısılıyken neden. Yatayda orta üstte uyarı kartları var: neden, hızın üstünde tek satır (og.kisYatay) */
  serit(yatay) { return this.G?.kisti && !yatay ? { v: true, yazi: 'Sakin: insan ya da hayvan görüldü', alt: 'Birkaç saniye görünmeyince gaz yumuşakça açılır' } : null; }
  /* Şablonun değerleri (og.*). bak: ön görüntü büyük ve akıyor; gonder(ileti); dug: anahtar biçimi (surus.js) */
  deger(bak, dug, gonder, yatay = false) {
    const G = this.G, L = bak && G?.tanima ? G.n.map(cerceve) : [], ist = (is, on) => () => gonder({ type: 'goz', is, on: !on });
    return { kisYatay: !!(yatay && G?.kisti), v: L.some(Boolean), k: [0, 1, 2].map((i) => L[i] || { v: false }), soz: L.length ? soz(G.n) : '', var: !!G,
      t: dug('nesne', !!G?.tanima, ist('tanima', G?.tanima)), c: dug('canli', !!G?.tavan, ist('tavan', G?.tavan)),
      not: (G?.tanima && G.neden) || 'Öndeki kişi, hayvan, araç, bisiklet ve topu çerçeveler', cNot: 'Kişi ya da hayvan görünce gaz Sakin modun sınırına iner. Fren yapmaz; güvenlik sensörü değildir, göremeyebilir.' };
  }
}
