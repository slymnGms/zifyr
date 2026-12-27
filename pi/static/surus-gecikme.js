/* Zifyr gecikme ölçümü. Komut: ping yollanır, araçtaki yazılımın pong'u gelene kadar geçen süre (gidiş dönüş). Yanıt gelmeden geçen süre de
   sayılır: bağlantı takılınca sayı donup kalmaz. Görüntü: pong ile gelir, araçta ölçülür (pi/gecikme.py). */
export const SINIR = { komut: [120, 250], goruntu: [200, 400] };   // ms: üstü orta, üstü yüksek
const AD = ['İyi', 'Orta', 'Yüksek'], ORNEK = 60;
const orta = (d) => { const s = [...d].sort((a, b) => a - b); return s.length ? s[s.length >> 1] : null; };
/* Kademe hemen kötüleşir, iyileşmesi için sınırın %80'inin altı gerekir: gösterge sınırda titremez */
export const kademe = (ms, [a, b], once = 0) => { if (ms == null) return 0; const k = (x, i) => x * (once >= i ? 0.8 : 1); return ms >= k(b, 2) ? 2 : ms >= k(a, 1) ? 1 : 0; };
export const sureYaz = (ms) => (ms == null ? '—' : ms < 1000 ? `${Math.max(1, Math.round(ms))} ms` : `${(ms / 1000).toFixed(1).replace('.', ',')} sn`);
const saniye = (ms) => `${(Math.max(100, ms) / 1000).toFixed(1).replace('.', ',')} sn`;

export class Gecikme {
  /* izle: araç sürülmüyor, "yavaşla" denmez */
  constructor(gonder, saat = () => performance.now()) { this.izle = false; this.gonder = gonder; this.saat = saat; this.no = 0; this.sifirla(); }
  sifirla() { this.bekleyen = new Map(); this.d = []; this.goruntu = {}; this.k = { komut: 0, on: 0, arka: 0 }; this.son = -1e9; }
  /* Sık çağrılır (sürüş döngüsü); yoklamayı kendi aralığında yollar: sürerken 0,5 sn, öbür ekranlarda 2 sn */
  adim(suruste) {
    const t = this.saat(); if (t - this.son < (suruste ? 500 : 2000)) return; this.son = t;
    if (this.bekleyen.size > 20) this.bekleyen.delete(this.bekleyen.keys().next().value);
    this.bekleyen.set(++this.no, t); this.gonder({ type: 'ping', id: this.no });
  }
  pong(m) {
    const t = this.bekleyen.get(m.id); if (t == null) return;
    for (const i of [...this.bekleyen.keys()]) if (i <= m.id) this.bekleyen.delete(i);
    this.d.push(this.saat() - t); if (this.d.length > ORNEK) this.d.shift();
    this.goruntu = m.goruntu || {}; this.hesapla();
  }
  get komut() { const o = orta(this.d.slice(-3)), ilk = this.bekleyen.values().next().value, yas = ilk == null ? 0 : this.saat() - ilk; return o == null ? (yas > 1000 ? yas : null) : Math.max(o, yas > 2 * o + 100 ? yas : 0); }
  hesapla() { this.k.komut = kademe(this.komut, SINIR.komut, this.k.komut); for (const y of ['on', 'arka']) this.k[y] = kademe(this.goruntu[y]?.ms, SINIR.goruntu, this.k[y]); }
  /* Sürüş ekranındaki küçük gösterge ve uyarı (gazı koruma.py kısar, burası yalnız gösterir). yon: kamera ekranında görünen kamera, yoksa null */
  gosterge(yon) {
    this.hesapla(); const g = yon && this.goruntu[yon], ms = this.komut, c = (k) => ['#a0a7b1', '#eef1f5', '#ff8a80'][k], kk = this.k.komut, gk = g ? this.k[yon] : 0;
    return { var: ms != null, komut: sureYaz(ms), c: c(kk), b: [0, 1, 2].map((i) => (i < 3 - kk ? 1 : 0.25)), gVar: !!g, goruntu: g ? sureYaz(g.ms) : '', gc: c(gk),
      ad: `Komut gecikmesi ${sureYaz(ms)}, ${AD[kk].toLocaleLowerCase('tr')}${g ? `. Görüntü gecikmesi ${sureYaz(g.ms)}, ${AD[gk].toLocaleLowerCase('tr')}` : ''}`,
      uyari: kk === 2 ? this.izle ? `Bağlantı gecikiyor (${sureYaz(ms)})` : `Bağlantı gecikiyor (${sureYaz(ms)}), yavaşla` : gk === 2 ? this.izle ? `Görüntü ${saniye(g.ms)} geriden geliyor` : `Görüntü ${saniye(g.ms)} geriden geliyor, yavaşla` : '' };
  }
  /* Tanılama satırı ve ayrıntısı (surus-tani.js kart biçimi) */
  kart() {
    this.hesapla(); const d = this.d, ms = this.komut, kk = this.k.komut, max = d.length ? Math.max(...d) : null, uy = Math.max(kk, this.k.on, this.k.arka) === 2;
    const g = (y, ad) => { const x = this.goruntu[y]; return { ad, de: x ? sureYaz(x.ms) : 'Açık değil', alt: x ? `${AD[this.k[y]]}, saniyede ${x.kare} kare` : 'Kamera ekranı açıkken ölçülür', uy: this.k[y] === 2 }; };
    return { ad: 'Gecikme', de: ms == null ? 'Ölçülüyor' : sureYaz(ms), alt: ms == null ? 'Yanıt bekleniyor' : `Komut gidiş dönüş, ${AD[kk].toLocaleLowerCase('tr')}`, uy, satir: [
      { ad: 'Komut gidiş dönüş', de: sureYaz(ms), alt: `${AD[kk]}: telefon, araçtaki yazılım, telefon`, uy: kk === 2 },
      { ad: 'En uzunu', de: sureYaz(max), alt: d.length ? `Son ${d.length} ölçüm içinde` : '', uy: max >= SINIR.komut[1] },
      this.kam?.on !== false && g('on', 'Ön kamera görüntüsü'), this.kam?.arka !== false && g('arka', 'Arka kamera görüntüsü'),
      !this.izle && { ad: 'Kart, servo ve motor sürücüsü', de: 'Ölçülmez', alt: 'Bu sürelere girmez', uy: false },
      { ad: 'Kameranın çekmesi, telefonun çizmesi', de: 'Ölçülmez', alt: 'Görüntü süresine eklenir', uy: false }].filter(Boolean) };
  }
}
