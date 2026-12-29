/* Zifyr sürüş göstergesinin dört görünümü: Sakin, Yarış, Gece, Neon (karakter-ve-defter.md § 3).
   Yalnız araç, hız ve onun altı değişir. STOP, kumandalar, uyarı şeritleri, pil ve sensör çizimi dördünde de aynı yerdedir
   (tests/test_gosterge.py denetler). Çizim pi/panel/gosterge_parca.py'de, renkler yalnız pi/panel/renk.py tablosundan. */
export const GORUNUMLER = [['sakin', 'Sakin', 'Hız ve vites, araç ortada'], ['yaris', 'Yarış', 'Kalın hız, dolan çubuk, en iyi tur ve fark'], ['gece', 'Gece', 'Kısık ve sade. Sürüş ekranı açık temada da koyu kalır'], ['neon', 'Neon', 'Yalnız kamera ekranında: ışık çizgili yol ve araç']];
const AD = 'zifyr-gosterge', DILIM = 24, SINIR = 0.85;         // dilimlerin son bölümü kırmızıdır
const oku = () => { try { const v = localStorage.getItem(AD); return GORUNUMLER.some(([k]) => k === v) ? v : 'sakin'; } catch { return 'sakin'; } };
const tr = (n, k) => n.toFixed(k).replace('.', ',');
/* 19,52 ya da 1:04,30 */
export const turSure = (ms) => { if (ms == null) return '—'; const s = Math.round(ms / 10) / 100, d = Math.floor(s / 60); return d ? `${d}:${tr(s - 60 * d, 2).padStart(5, '0')}` : tr(s, 2); };
export const farkYaz = (ms) => (ms == null ? '—' : `${ms > 0 ? '+' : ms < 0 ? '−' : ''}${tr(Math.abs(ms) / 1000, 2)}`);

export class Gosterge {
  constructor() { this.secim = oku(); this.tepe = 0; this.acik = false; }
  /* Biten ayın kartı: açılışta bir kez haber verir, kart açılınca araç hatırlar */
  ayKarti(k, soyle) { if (!k || k === this.kart) return; this.kart = k; soyle('Ay kartı hazır: Tanılama, Bakım, Sınama, Hayat defteri'); }
  sec(v) { this.secim = v; try { localStorage.setItem(AD, v); return true; } catch { return false; } }
  /* Bu sürüşün en yüksek hızı: kilit açılınca sıfırdan başlar */
  hiz(v, surus) { if (surus && !this.acik) this.tepe = 0; this.acik = surus; if (surus && v > this.tepe) this.tepe = v; }
  /* Şablonun değerleri (go.*). oran: 0…1 hız, geri: geri gidiyor, tur: tur sayacının telemetrisi */
  deger({ oran = 0, geri = false, vites = 'N', tur = null, sec, cizer = false }) {
    const s = this.secim, yaris = s === 'yaris', gece = s === 'gece', neon = s === 'neon' && cizer;      // çizer yüklenene kadar Sakin gibi görünür
    const h = tur?.acik ? [['En iyi', turSure(tur.en_iyi)], ['Fark', farkYaz(tur.fark)]] : [['En yüksek', tr(this.tepe, 1)], ['Tur', '—']];
    return { yaris, kalin: !yaris, birim: yaris ? 410 : 390, birimYazi: yaris ? `${vites} · km/sa` : 'km/sa', egri: s === 'sakin' || s === 'neon', gece, neon, govde: neon ? 0 : 1, hale: neon ? 0.16 : 0, c: gece ? '#a0a7b1' : '#eef1f5', w: yaris ? 600 : 300, not: GORUNUMLER.find(([k]) => k === s)[2],
      d: yaris ? Array.from({ length: DILIM }, (_, i) => { const dolu = oran * DILIM > i + 0.02; return !dolu ? '#2a2f36' : geri || i >= SINIR * DILIM ? '#ff3b2f' : '#fff'; }) : [],
      h: h.map(([ad, de]) => ({ ad, de })), iki: !!tur?.acik, s: GORUNUMLER.map(([k]) => sec(s === k, k)) };
  }
}

/* Sürüş ekranındaki şerit: çarpma sonrası kontrol bekliyor (pi/carpma_kontrol.py). Motor zaten kilitlidir, sayfadan çıkmak güvenlidir. */
export const carpmaSerit = (c) => (c ? { v: true, yazi: 'Çarpma sonrası kontrol', alt: `Sürüş kilitli. Sıradaki adım: ${c.ad}`, dugme: 'Kontrol et', tap: () => location.assign('/carpma') } : null);
