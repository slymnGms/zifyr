/* Zifyr dikiz aynası (dikiz-ayna.md): üst kenara gömülü cam, dönüşte dönülen yana büyür, arkadan yaklaşanı gösterir.
   Ağa ve sayfaya dokunmaz (tests/test_ayna.py node ile sınar). Aynı kural telefonda DikizAynasi.swift, benzetimde Ayna.cs.
   Yalnız bilgi verir: buradan araca hiçbir komut gitmez. */
export const SECIM = [['kapali', 'Kapalı', 'Ayna çizilmez'], ['acik', 'Açık', 'Hep aynı boyda durur'], ['buyur', 'Dönüşte büyür', 'Direksiyonu kırınca dönülen yana büyür']];
export const YAN_NOT = { kapali: 'Hiçbir ayna çizilmez', acik: 'Hep aynı boyda durur', buyur: 'Direksiyonu kırınca o yanın aynası büyür' };      // yan kamera takılıysa
const AD = 'zifyr-ayna';
export const AC = 0.35, KAPAT = 0.2, TUT = 0.12, EN_AZ = 0.7;      // direksiyon −1…1; sn. Aç ve kapat eşikleri ayrı: sınırda titremez
/* Camın ölçüsü ve en çok büyümesi (ekran birimi). sol: geri düğmesinin bittiği, sag: pil yazısının başladığı yer; cam ikisini de örtmez (844 ve 390 enine göre). Ayna en üsttedir, yanında başka düğme yoktur */
export const CAM = { yatay: { w: 152, h: 44, ust: 0, sol: 174, sag: 670, enCok: 1.6 }, dikey: { w: 200, h: 48, ust: 0, sol: 64, sag: 326, enCok: 1.6 } };

/* Yan aynalar: ekranın yan kenarına gömülü, görüntünün tamamı (16:9). Yan kamera varken ortadaki ayna o yana büyümez: göz tek yere bakar.
   Düz giderken yarısı ekrandadır (yarim); direksiyon kırıldıkça dönülen yandaki kayıp açılır ve büyür: bas'ta başlar, tam'da biter. O yandan yaklaşan varsa düz giderken de tam açılır.
   Boyu esik'ten kısa ekranda (yatay telefon) ve dikeyde buyuk, geniş ekranda genis kat olur. kal: ayna kapanınca yayın bu kadar sürer (sn) */
export const YANC = { w: 112, h: 63, yatay: 76, dikey: 128, buyuk: 1.25, genis: 1.6, esik: 460, kal: 3, yarim: 0.5, bas: 0.08, tam: 0.7 };
/* Direksiyon (−1…1) → o yandaki aynanın açılması, 0…1 */
export const acilma = (d, y) => Math.max(0, Math.min(1, ((y === 'sol' ? -d : d) - YANC.bas) / (YANC.tam - YANC.bas)));
/* buyume, acik: 0…1. X, Y, W, H camın tamamıdır; gor kadarı ekrandadır, kalanı kenarın dışında */
export function yanYeri(yatay, W, H, y, buyume, acik = buyume) {
  const s = 1 + ((yatay && H >= YANC.esik ? YANC.genis : YANC.buyuk) - 1) * buyume, w = YANC.w * s, gor = YANC.yarim + (1 - YANC.yarim) * acik;
  return { s, gor, X: y === 'sol' ? (gor - 1) * w : W - gor * w, Y: yatay ? YANC.yatay : Math.max(104, Math.min(YANC.dikey, H - 649)),      // dikeyde ortadaki aynayla (100) yandaki Ön düğmesi (H − 566) arasında
    W: w, H: YANC.h * s };
}

/* Görüntünün düşey kesimi (object-position, 0…1): kameranın eğimi ne olursa olsun ufuk camın %42'sinde durur; cam: en / boy */
export const KARE = 16 / 9, UFUK = 0.42;
export function kesim(M, kare, cam) { const b = cam / kare, u = 0.5 - 0.5 / Math.tan(M.fov * Math.PI / 360) * Math.tan(M.egim * Math.PI / 180) * kare; return Math.max(0, Math.min(1, (u * b - UFUK) / (b - 1))); }

/* Dönülen yan: 'sol', 'sag' ya da null. an: sn */
export class Donus {
  constructor() { this.yan = null; this.aday = null; this.t = 0; }
  adim(d, izin, an) {
    if (!izin) { this.yan = this.aday = null; return null; }                 // geri vites, park ekranı, arka kamera büyükken: hemen küçülür
    const y = d < 0 ? 'sol' : 'sag', b = Math.abs(d);
    if (this.yan && y === this.yan && b > KAPAT) { this.aday = null; return this.yan; }
    if (b >= AC) {
      if (this.aday !== y) { this.aday = y; this.at = an; }
      if (an - this.at >= TUT) { this.yan = y; this.t = an; this.aday = null; }
    } else { this.aday = null; if (this.yan && an - this.t >= EN_AZ) this.yan = null; }
    return this.yan;
  }
}

/* Camın yeri: x, y, w, h (küçük hâl), s ölçek, kx kayma; X, Y, W, H: ekranda görünen hâli. Yukarı kenarı hep sabittir */
export function camYeri(yatay, W, yan) {
  const C = CAM[yatay ? 'yatay' : 'dikey'], E = yatay ? 844 : 390, yari = yatay ? W / 2 - C.sol : E / 2 - C.sol, sag = yatay ? W - (E - C.sag) - W / 2 : yari, x = W / 2 - C.w / 2;
  const s = yan ? Math.min(C.enCok, (yari * 2) / C.w) : 1, w = C.w * s, bos = Math.max(0, (yan === 'sag' ? sag : yari) - w / 2);
  const kx = yan ? (yan === 'sol' ? -1 : 1) * Math.min(bos, 20) : 0;
  return { x, y: C.ust, w: C.w, h: C.h, s, kx, X: W / 2 + kx - w / 2, Y: C.ust, W: w, H: C.h * s };
}

/* Görüntüdeki kutu (0…1) → camdaki kutu (yüzde). Cam görüntünün enini doldurur, boyu kırpılır; py: object-position'ın düşeyi */
export function camKutu([x, y, w, h], cam, kare, py) {
  const b = cam / kare, ust = (1 - b) * py;                                  // b: camın en / boyuna göre görüntünün boyu (cam = 1)
  const a = (v) => Math.max(2, Math.min(98, 100 * (ust + v * b))), q = (v) => Math.max(1, Math.min(99, 100 * v));
  const [x0, x1, y0, y1] = [q(x), q(x + w), a(y), a(y + h)];
  return y1 - y0 < 4 || x1 - x0 < 1 ? null : [x0, y0, x1, y1];
}

/* Tür simgeleri, 24 × 24 */
export const SIMGE = {
  arac: 'M4 15L5.5 9.5L8.5 7H15.5L18.5 9.5L20 15V18.5H17V16.5H7V18.5H4ZM5.5 11H18.5M7 14H9M15 14H17',
  kisi: 'M12 3L14 5L12 7L10 5ZM8 11L10.5 9H13.5L16 11L17 15M8 11L7 15M10.5 9V15L9 21M13.5 9V15L15 21M10.5 15H13.5',
  bisiklet: 'M6 13L9 16L6 19L3 16ZM18 13L21 16L18 19L15 16ZM6 16L9.5 9.5H15.5L18 16M9.5 9.5L12.5 16H6M12.5 16L15.5 9.5L14.5 6.5H17M8 7.5H11',
  hayvan: 'M4 9L6 6L8 9V11H16L19 8L20.5 10L19 13V19M16 19V15H9V19M6 19V13L4 11Z',
  cisim: 'M12 3L20.5 12L12 21L3.5 12ZM12 8V13M12 15.8V16',
};
const TUR = { arac: 'araç', kisi: 'kişi', bisiklet: 'bisiklet', hayvan: 'hayvan', cisim: 'bir şey' }, YER = { sol: 'solda', sag: 'sağda', arka: 'tam arkada' };
const OK = { sol: 'M8 1L2 6L8 11', sag: 'M2 1L8 6L2 11', arka: 'M0 3L5 9L10 3' };
const buyuk = (x) => x.charAt(0).toLocaleUpperCase('tr') + x.slice(1);

/* Telemetrideki arkaGoz → bildirim. Yalnız yaklaşanlar söylenir; uzaklık yalnız sensör ölçtüyse yazılır */
export function bildirim(A) {
  const L = (A?.n || []).filter((q) => q.yak); if (!L.length) return null;
  const q = L[0];
  return { q: L, yer: q.yer, hizli: q.hizli, simge: SIMGE[q.tur] || SIMGE.cisim, ok: OK[q.yer], sira: q.yer === 'sag' ? 9 : 0, d: q.d == null ? '' : `${q.d.toFixed(1).replace('.', ',')} m`, soz: q.hizli ? 'Hızlı' : '', daha: L.length > 1 ? `+${L.length - 1}` : '',
    yanda: q.ayna === 'sol' || q.ayna === 'sag' ? q.ayna : null, ad: `${q.ayna === 'sol' || q.ayna === 'sag' ? (q.hizli ? 'Yandan hızla yaklaşıyor' : 'Yandan yaklaşıyor') : q.hizli ? 'Arkadan hızla yaklaşıyor' : 'Arkadan yaklaşıyor'}: ${TUR[q.tur] || TUR.cisim}, ${YER[q.yer]}` };
}

/* Kör nokta (pi/kor_nokta.py): sinyal verilen yanda bir şey var. Yaklaşanla aynı kutuda, o yanın aynasının altında; önceliklidir */
export function korKutusu(k) {
  const y = k.yon < 0 ? 'sol' : 'sag', ad = k.yon < 0 ? 'Solda bir şey var' : 'Sağda bir şey var';
  return { q: [], yer: y, hizli: true, simge: SIMGE.cisim, ok: OK[y], sira: y === 'sag' ? 9 : 0, d: k.d == null ? '' : `${Math.round(k.d * 100)} cm`, soz: k.yon < 0 ? 'Solda' : 'Sağda', daha: '', yanda: y, ad };
}

export class Ayna {
  constructor() { this.donus = new Donus(); this.yanT = { sol: -99, sag: -99 }; this.secim = 'buyur'; try { const v = localStorage.getItem(AD); if (SECIM.some(([k]) => k === v)) this.secim = v; } catch { /* saklama kapalı */ } }
  sec(v) { this.secim = v; try { localStorage.setItem(AD, v); return true; } catch { return false; } }
  get acik() { return this.secim !== 'kapali'; }
  /* Şablonun değerleri (dy.*). cam: ayna görünüyor, duz: ön görüntü büyük ve ileri gidiliyor, d: direksiyon, sinyal: −1, 0, 1, elle verilen (o yanı dönmeden açar), kare: görüntünün en / boyu, mercek: camdaki kamera.
     yanlar: { sol, sag } yan kameranın yayını (deneme sayfasında true), H: ekranın boyu */
  deger({ yatay, W, H, cam, arkada, duz, d, sinyal = 0, kor = null, A, az, kare, mercek, an, sec, yanlar }) {
    const yv = this.acik && yanlar ? yanlar : {}, yanVar = !!(yv.sol || yv.sag);
    const iste = duz && sinyal ? (sinyal < 0 ? 'sol' : 'sag') : null, izin = duz && ((cam && this.secim === 'buyur') || yanVar), yan = (this.donus.adim(d, izin, an), izin && iste) || this.donus.yan, Y = camYeri(yatay, W, cam && this.secim === 'buyur' && !yv[yan] ? yan : null), py = kesim(mercek, kare, Y.w / Y.h), b = kor ? korKutusu(kor) : this.acik ? bildirim(A) : null;
    this.yer = Y; const G = az ? 'none' : 'transform .24s cubic-bezier(.2,.8,.2,1)', yy = {}, L = A?.n || [];
    for (const y of ['sol', 'sag']) {
      const gelen = this.acik ? L.filter((q) => q.yak && q.ayna === y) : [], a = iste === y ? 1 : acilma(d, y), P = yanYeri(yatay, W, H, y, this.secim === 'buyur' ? a : 0, gelen.length ? 1 : a), v = !!yv[y], acik = v && duz;
      if (acik) this.yanT[y] = an;
      const ak = v && an - this.yanT[y] < YANC.kal;
      yy[y] = { v, acik, gizli: acik ? 'false' : 'true', ak, src: ak && typeof yv[y] === 'string' ? yv[y] : '', ust: P.Y, yer: P, G, T: `translateX(${((y === 'sol' ? -1 : 1) * (acik ? (1 - P.gor) * P.s * 100 : 102 * P.s)).toFixed(1)}%) scale(${P.s.toFixed(3)})`,
        k: [0, 1, 2].map((i) => { const q = acik && gelen[i], k = q?.k && camKutu(q.k, KARE, KARE, 0); return k ? { v: true, d: `M${k[0]} ${k[1]}H${k[2]}V${k[3]}H${k[0]}Z`, c: q.hizli ? '#ff3b2f' : '#fff', w: q.hizli ? 2 : 1.25 } : { v: false }; }) };
    }
    const yb = b && yy[b.yanda]?.acik ? yy[b.yanda].yer : null, orta = L.filter((q) => q.yak && !(q.ayna === 'sol' || q.ayna === 'sag'));
    const alt = cam ? Y.Y + Y.H + 4 : yatay ? 8 : 54, yari = cam ? Y.W / 2 : 0;
    const bx = W / 2 + (cam ? Y.kx : 0) + (b?.yer === 'sol' ? -yari : b?.yer === 'sag' ? yari : 0);
    const kutu = (i) => { const q = cam && arkada && b && orta[i], k = q?.k && camKutu(q.k, Y.w / Y.h, kare, py); return k ? { v: true, d: `M${k[0]} ${k[1]}H${k[2]}V${k[3]}H${k[0]}Z`, c: q.hizli ? '#ff3b2f' : '#fff', w: q.hizli ? 2 : 1.25 } : { v: false }; };
    return { yan, y: yy, yanVar, surer: yanVar && ['sol', 'sag'].some((y) => yy[y].ak && !yy[y].acik), py: `50% ${(py * 100).toFixed(1)}%`, T: `translateX(${Y.kx.toFixed(1)}px) scale(${Y.s.toFixed(3)})`, G,
      k: [0, 1, 2].map(kutu), b: { v: !!b, ...(b || {}), z: b?.hizli ? '#c4231a' : '#14171b', x: yb ? `translate(${b.yanda === 'sol' ? 8 : W - 8}px, ${(yb.Y + yb.H + 4).toFixed(1)}px) translateX(${b.yanda === 'sol' ? 0 : -100}%)` : `translate(${bx.toFixed(1)}px, ${alt.toFixed(1)}px) translateX(${b?.yer === 'sol' && cam ? '0' : b?.yer === 'sag' && cam ? '-100%' : '-50%'})` },
      soz: b?.ad || '', olayT: `translateY(${Math.max(0, (cam ? Y.Y + Y.H + 6 : 54) + (b && !yb ? 30 : 0) - 54).toFixed(1)}px)`, not: yanlar && (yanlar.sol || yanlar.sag) ? YAN_NOT[this.secim] : SECIM.find(([k]) => k === this.secim)[2], s: SECIM.map(([k]) => sec(this.secim === k, k)) };
  }
}
