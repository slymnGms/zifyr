/* Zifyr sürüş uygulaması, kara kutu: Tanılama içindeki Kayıtlar sekmesi ve kayıt izleme ekranı.
   Sunucu: pi/kara_kutu_bag.py (/kayit/…). surus.js yalnız kur(), yer(), veri ve kodunKaydi() kullanır. */
import { gorulen } from './surus-tani.js';
import { renkDeger, renkle } from './surus-tema.js';
import { yakin as yakinI, yolHesapla, yaziAn, kareAn, ara, bindir, pedal, olculer } from './surus-hesap.js';
import { TUR_AD } from './surus-ongoz.js';
import { videoTuru } from './surus-video.js';
import { videoPenceresi, Aktarma } from './surus-aktar.js';
export const tr = (n, k = 1) => (n == null ? '—' : n.toFixed(k).replace('.', ',').replace(/^-(0(,0+)?)$/, '$1'));
const kis = (x, a, b) => Math.max(a, Math.min(b, x));
export const h = (ad, oz = {}, ...ic) => {
  const e = document.createElement(ad);
  for (const [k, v] of Object.entries(oz)) { if (v == null || v === false) continue; if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k === 'class') e.className = v; else e.setAttribute(k, v === true ? '' : v); }
  e.append(...ic.flat().filter((x) => x != null && x !== false)); return e;
};
export const SVG = (yol, w = 22) => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); for (const [k, v] of Object.entries({ viewBox: '0 0 24 24', width: w, height: w, fill: 'none', stroke: 'currentColor', 'stroke-width': 1.7, 'stroke-linejoin': 'round', 'stroke-linecap': 'round', 'aria-hidden': 'true' })) s.setAttribute(k, v); const p = document.createElementNS('http://www.w3.org/2000/svg', 'path'); p.setAttribute('d', yol); s.append(p); return s; };
export const YOL = { geri: 'M15 4L7 12L15 20', yildiz: 'M12 3L14.6 9.2L21 9.8L16.2 14.1L17.7 20.6L12 17.1L6.3 20.6L7.8 14.1L3 9.8L9.4 9.2Z', oynat: 'M7 4L19 12L7 20Z', dur: 'M8 5V19M16 5V19', ileri: 'M9 5L16 12L9 19', onceki: 'M18 5L8 12L18 19ZM5 5V19', sonraki: 'M6 5L16 12L6 19ZM19 5V19' };
const yildizli = () => { const s = SVG(YOL.yildiz, 18); s.classList.add('yl'); s.removeAttribute('aria-hidden'); s.setAttribute('role', 'img'); s.setAttribute('aria-label', 'Korunuyor, silinmez'); return s; };
export const boyut = (b) => (b >= 1e9 ? `${tr(b / 1e9)} GB` : `${Math.max(0.1, b / 1e6).toFixed(b >= 1e7 ? 0 : 1).replace('.', ',')} MB`);
const alan = (mb) => (mb >= 1000 ? `${tr(mb / 1000)} GB` : `${Math.round(mb)} MB`);
const tarih = (ms) => (ms == null ? 'Tarih bilinmiyor' : new Intl.DateTimeFormat('tr', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' }).format(ms));
const an = (t) => `${t < -0.049 ? '−' : t > 0.049 ? '+' : ''}${tr(Math.abs(t))} sn`;
const YER = { usb: 'USB bellek', sd: 'SD kart' };
const SORUN = { dolu: 'Yer kalmadı, yeni kayıt tutulamıyor. Yıldızlı kayıtları indirip sil.', yazilamadi: 'Belleğe yazılamıyor, yeni kayıt tutulamıyor.', takildi: 'Bellek yanıt vermiyor. Sürüş etkilenmez, kayıt eksik kalabilir.', yavas: 'Bellek yavaş, kayıtlarda boşluk olabilir.' };

const CSS = `
.kyt{font-size:16px;line-height:20px}
.kyt button,.kyi button,.kyi a{-webkit-tap-highlight-color:transparent}
.kyt p{margin:0}.kyt small,.kyi small{display:block;font-size:14px;line-height:18px;color:#a0a7b1}
.kyt .ust{display:flex;align-items:center;gap:12px;padding:8px 0;min-height:44px}.kyt .ust>span{flex:1;min-width:0}
.kyt .uyr,.kyi .uyr{color:#ff8a80}
.kyd{min-height:44px;padding:0 20px;background:#20242a;color:#fff;font-size:15px;font-weight:600;clip-path:polygon(9px 0,100% 0,calc(100% - 9px) 100%,0 100%)}
.kyd:disabled{color:#8b939e;cursor:default}.kyd.ana{background:#c4231a;color:var(--ust)}
.kyt .suz{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;padding:8px 0;border-top:1px solid #22262c}.kyt .suz span{flex-basis:100%;font-size:14px;line-height:18px;color:#a0a7b1}.kyt .suz button{min-height:44px;padding:0 16px;background:#20242a;color:#d5d9df;font-size:15px;font-weight:600}.kyt .suz button[aria-pressed=true]{background:#c4231a;color:#fff}
.kyt li{list-style:none}.kyt ul{margin:0;padding:0}
.kyt .str{display:flex;align-items:center;gap:12px;width:100%;min-height:54px;padding:6px 0;text-align:left;border-top:1px solid #22262c;box-sizing:border-box}
.kyt .str>span{flex:1;min-width:0}.kyt .str small{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.kyt .str>svg{flex:none;color:#7d8590}.kyt .str svg.yl{color:#eef1f5;fill:currentColor}
.kyt .isk{height:54px;border-top:1px solid #22262c;display:grid;align-content:center;gap:8px}.kyt .isk i{display:block;height:12px;background:#1b1f24;animation:kyn 1.2s ease-in-out infinite}.kyt .isk i+i{width:60%}
.kyt .geri{position:sticky;bottom:0;display:flex;align-items:center;gap:12px;margin:0 -12px;padding:6px 12px;background:#20242a}.kyt .geri span{flex:1}
.kyt .geri button{min-height:44px;padding:0 8px;font-weight:600;text-decoration:underline;text-underline-offset:.2em}
@keyframes kyn{50%{opacity:.45}}
dialog.kyi{border:0;margin:0;padding:0;width:100%;height:100%;max-width:none;max-height:none;background:#0a0b0d;color:#eef1f5;font-size:16px;line-height:22px;user-select:none;-webkit-user-select:none;overflow:hidden}
dialog.kyi [hidden]{display:none!important}dialog.kyi::backdrop{background:#060708}
.kyi .cer{height:100%;box-sizing:border-box;display:flex;flex-direction:column;padding:env(safe-area-inset-top) max(16px,env(safe-area-inset-right)) env(safe-area-inset-bottom) max(16px,env(safe-area-inset-left));max-width:1180px;margin:0 auto}
.kyi header{display:flex;align-items:center;gap:8px;min-height:60px;margin-left:-12px}.kyi header>button{width:44px;height:44px;display:grid;place-items:center;flex:none}
.kyi h1{margin:0;font-size:22px;line-height:26px;font-weight:600}.kyi header>div{flex:1;min-width:0}
.kyi .yl[aria-pressed=true] svg{fill:currentColor}
.kyi .ic{flex:1;min-height:0;overflow:hidden auto;overscroll-behavior:contain;touch-action:pan-y;display:grid;gap:20px;align-content:start;padding-bottom:20px;scrollbar-width:thin;scrollbar-color:#3a4049 transparent}
.kyi .med{display:grid;gap:4px;min-width:0}.kyi .resim{position:relative;aspect-ratio:4/3;max-height:42vh;width:100%;background:#0a0b0d;overflow:hidden}.kyi .resim>img,.kyi .resim>canvas{position:absolute;inset:0;width:100%;height:100%;object-fit:contain}.kyi .resim>.uc{position:absolute;inset:0}.kyi .resim>canvas{pointer-events:none}
.kyi .resim .dur{position:absolute;inset:0;display:grid;place-content:center;justify-items:center;gap:14px;text-align:center;background:#0a0b0d;font-size:16px}.kyi .resim progress{width:180px;height:4px;accent-color:#ff3b2f}
.kyi .sec{display:flex;align-items:center;gap:4px;min-height:44px}.kyi .sec button{min-width:44px;height:44px;padding:0 10px;font-size:15px;color:#a0a7b1;display:flex;align-items:center;gap:8px;white-space:nowrap}.kyi .sec .gor button{border-bottom:2px solid #2a2f36;height:44px}.kyi footer button{min-width:44px}.kyi .sec .gor{display:flex}.kyi .sec .gor button[aria-pressed=true]{color:#fff;border-color:#ff3b2f}.kyi .sec>button{margin-left:auto;color:#d5d9df}
.kyi .sec>button i{width:18px;height:18px;box-sizing:border-box;border:1.6px solid #7d8590;display:grid;place-items:center}.kyi .sec>button[aria-pressed=true] i{background:#c4231a;border-color:#c4231a}.kyi .sec>button i svg{display:none}.kyi .sec>button[aria-pressed=true] i svg{display:block}
.kyi .zmn{position:sticky;top:0;z-index:2;background:#0a0b0d;padding:4px 0 6px;touch-action:pan-y}
.kyi .grf{position:relative;height:104px}.kyi canvas{position:absolute;inset:0;width:100%;height:100%}
.kyi .grf input{position:absolute;inset:0;width:100%;height:100%;margin:0;opacity:0;cursor:ew-resize;touch-action:pan-y}
.kyi .grf:has(input:focus-visible){outline:2px solid #fff;outline-offset:2px}
.kyi .oyn{display:flex;align-items:center;gap:6px}.kyi .oyn button{width:44px;height:44px;display:grid;place-items:center;margin-left:-11px}.kyi .oyn b{font-size:20px;font-weight:600;margin-left:4px;min-width:92px;font-variant-numeric:tabular-nums}.kyi .oyn small{margin-left:auto}
.kyi .oly{display:grid}.kyi .oly button{display:flex;align-items:center;gap:12px;min-height:46px;padding:5px 0;text-align:left;border-top:1px solid #22262c}.kyi .oly button>span:first-child{flex:none;width:74px;color:#a0a7b1}.kyi .oly button>span:last-child{flex:1;min-width:0}
.kyi .oly [aria-current=true]>span:first-child{color:#fff;font-weight:600}.kyi code{font:14px/20px ui-monospace,Menlo,monospace}
.kyi h2{margin:0 0 6px;font-size:16px;line-height:22px;font-weight:600}
.kyi dl{margin:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(76px,1fr));gap:10px 12px}.kyi dt{font-size:14px;line-height:18px;color:#a0a7b1}.kyi dd{margin:0;font-size:18px;line-height:24px;font-weight:600}
.kyi .deg{display:grid;gap:20px}
.kyi footer{display:flex;align-items:center;gap:20px;padding:10px 0 12px;border-top:1px solid #22262c}.kyi footer .kyd{flex:1;min-height:52px;display:grid;place-items:center;font-size:17px;text-decoration:none}.kyi footer button:not(.kyd){min-height:44px;padding:0 10px;color:#ff8a80}
.kyi .bos{flex:1;display:grid;place-content:center;justify-items:center;gap:16px;text-align:center}
@media (min-width:820px),(orientation:landscape) and (min-width:600px){.kyi .ic{grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);gap:20px 32px;overflow:hidden;grid-template-rows:minmax(0,1fr)}.kyi .sol,.kyi .sag{min-height:0;overflow:hidden auto;scrollbar-width:thin;scrollbar-color:#3a4049 transparent;align-content:start}.kyi .resim{max-height:52vh}.kyi footer .kyd{flex:0 0 240px}}
@media (orientation:landscape) and (max-height:520px) and (min-width:600px){.kyi .cer{display:grid;grid-template:auto minmax(0,1fr)/minmax(0,1fr) auto;column-gap:16px}.kyi header{min-height:52px}.kyi h1{font-size:18px;line-height:22px}.kyi footer{grid-area:1/2;border:0;padding:0;gap:8px}.kyi footer .kyd{flex:none;min-height:44px;font-size:15px;padding:0 20px}.kyi .ic,.kyi .bos{grid-column:1/-1}.kyi .ic{padding-bottom:6px}
.kyi .sol{grid-template-rows:minmax(0,1fr) auto;gap:4px;overflow:hidden;align-content:stretch}.kyi .med{position:relative;min-height:0;grid-template-rows:minmax(0,1fr)}.kyi .resim{aspect-ratio:auto;height:100%;max-height:none}.kyi .sec{position:absolute;left:0;right:0;top:0;z-index:1;background:linear-gradient(rgb(10 11 13/.85),transparent)}.kyi .zmn{display:grid;grid-template-columns:auto minmax(0,1fr);align-items:center;gap:12px;padding:0}.kyi .grf{height:56px;order:2}.kyi .oyn small{display:none}.kyi .not{display:none}}
.kyi .sol,.kyi .sag{display:grid;gap:16px;align-content:start;min-width:0}`;

export async function getir(yol, emir) {
  const r = await fetch(yol, emir ? { method: 'POST', headers: { 'X-Zifyr': '1' } } : {});
  if (!r.ok) throw Object.assign(new Error(r.status === 409 ? 'Şu an yapılamadı' : await r.text()), { kod: r.status });
  return r.json();
}

export class Kayitlar {
  constructor(uyg, demo) { this.uyg = uyg; this.demo = demo; this.liste = null; this.durum = null; this.kodlar = {}; this.bindirme = localStorage.getItem('zifyr-bindirme') !== '0'; this.aktar = new Aktarma(this); document.head.append(h('style', {}, renkle(CSS))); }

  /* Telemetriden gelen kısa durum. Yeni kayıt bitince liste tazelenir. */
  telemetri(d) {
    const once = this.durum; this.durum = d; if (!d) return; this.aktar.telemetri(d.aktarma);
    if (once && once.kaydediyor && !d.kaydediyor) this.yenile();
    else if (this.el && once && (once.usb !== d.usb || once.sorun !== d.sorun || once.kaydediyor !== d.kaydediyor || once.yer !== d.yer)) this.yenile();
    if (!once) this.yenile();
  }
  kodunKaydi(kod) { return this.kodlar[kod]; }
  yer(el) { this.el = el; if (el) { this.ciz(); this.yenile(); } }
  async yenile() {
    if (this.demo) return;
    const no = this.istek = (this.istek || 0) + 1;
    try { const d = await getir('/kayit/liste'); if (no !== this.istek) return; this.liste = d.kayitlar; this.hata = false; this.sureler = [d.once, d.sonra]; this.kodlar = {}; for (const k of d.kayitlar) for (const x of k.kodlar) this.kodlar[x] ??= k.id; if (d.durum) this.durum = d.durum; }
    catch { if (no !== this.istek) return; this.hata = true; }
    this.ciz(); this.uyg.setState({});
  }

  ciz() {
    const el = this.el; if (!el) return;
    const odak = document.activeElement?.closest?.('.kyt') ? document.activeElement.dataset.k : null;
    el.replaceChildren(h('div', { class: 'kyt' }, this.govde()));
    if (odak) el.querySelector(`[data-k="${odak}"]`)?.focus();
  }
  govde() {
    const d = this.durum, L = this.liste;
    if (this.demo) return [h('p', { style: 'padding:14px 0' }, 'Deneme aracında kayıt tutulmaz', h('small', {}, 'Çarpma, devrilme, acil durdurma ve yeni hata kodu kayıtları araçtaki panelde izlenir.'))];
    if (this.hata && !L) return [h('p', { style: 'padding:14px 0 12px', role: 'alert' }, 'Kayıtlar okunamadı', h('small', {}, 'Bağlantıyı ve belleği kontrol et.')), h('button', { class: 'kyd', 'data-k': 'yeniden', onclick: () => { this.hata = false; this.ciz(); this.yenile(); } }, 'Yeniden dene')];
    if (!L) return [h('div', { role: 'status', 'aria-label': 'Kayıtlar yükleniyor' }, [0, 1, 2, 3].map(() => h('div', { class: 'isk' }, h('i'), h('i'))))];
    const o = [this.bellek(d)];
    if (d?.sorun && SORUN[d.sorun]) o.push(h('p', { class: 'uyr', role: 'alert', style: 'padding:0 0 10px' }, SORUN[d.sorun]));
    if (L.length) o.push(this.aktar.satir());
    const G = Object.keys(TUR_AD).filter((t) => L.some((k) => k.gor?.includes(t))); if (!G.includes(this.suz)) this.suz = null;
    if (G.length) o.push(h('div', { class: 'suz', role: 'group', 'aria-label': 'Önde görülene göre süz' }, h('span', {}, 'Önde görülen'), G.map((t) => h('button', { 'data-k': `suz-${t}`, 'aria-pressed': String(this.suz === t), onclick: () => { this.suz = this.suz === t ? null : t; this.ciz(); } }, TUR_AD[t]))));
    const S = this.suz ? L.filter((k) => k.gor?.includes(this.suz)) : L;
    if (!L.length) o.push(h('p', { style: 'padding:14px 0 18px;border-top:1px solid #22262c' }, 'Henüz kayıt yok', h('small', {}, `Çarpma, devrilme, acil durdurma ya da yeni hata kodunda son ${this.sureler[0]} saniye kendiliğinden saklanır. Sürerken Sakla’ya basarak sen de saklayabilirsin.`)));
    else o.push(h('ul', {}, S.map((k) => h('li', {}, h('button', { class: 'str', 'data-k': k.id, onclick: () => this.ac(k.id) },
      h('span', {}, k.ad, k.kodlar.length ? ` ${k.kodlar[0]}${k.kodlar.length > 1 ? ` +${k.kodlar.length - 1}` : ''}` : '', h('small', {}, k.bozuk ? 'Dosya okunamıyor' : `${tarih(k.zaman)}, ${Math.round(k.sure)} sn${k.yer === 'sd' ? ', SD kart' : ''}`)),
      k.yildiz ? yildizli() : null, SVG(YOL.ileri, 16))))));
    if (L.length) o.push(h('p', { style: 'padding:14px 0 4px;border-top:1px solid #22262c' }, 'Kayıtlara bilgisayarda soru sor', h('small', {}, 'Kayıtları bilgisayara aktar, sonra tools/kayit_sor.py ile “Hangi sürüşte pil en çok ısındı?” gibi sor. Yanıt kayıtlardan okunur, bilgisayarından çıkmaz.')));
    if (this.silinen) o.push(h('div', { class: 'geri', role: 'status' }, h('span', {}, 'Kayıt silindi'), h('button', { 'data-k': 'gerial', onclick: () => this.geriAl() }, 'Geri al')));
    return o;
  }
  bellek(d) {
    const u = d?.usb, dp = d?.depo || {}, y = dp[u === 'hazir' ? 'usb' : 'sd'];
    const ad = u === 'hazir' ? 'USB bellek' : u === 'cikarildi' ? 'Belleği çekebilirsin' : u === 'hata' ? 'USB bellek okunamıyor' : 'SD kart';
    const alt = this.cikiyor ? 'Kayıt tamamlanıyor, belleği çekme' : u === 'cikarildi' ? 'Yeni kayıtlar SD karta yazılır' : u === 'hata' ? 'exFAT mı, adı ZIFYR mi, kontrol et. Kayıtlar SD karta yazılır' : y ? `${alan(Math.max(0, Math.min(y.kota_mb - y.dolu_mb, y.bos_mb)))} yer var` : 'Hazırlanıyor';
    return h('div', { class: 'ust' }, h('span', { role: 'status' }, d?.kaydediyor ? `${ad}, kaydediyor` : ad, h('small', {}, alt)),
      u === 'hazir' ? h('button', { class: 'kyd', 'data-k': 'cikar', disabled: this.cikiyor, onclick: () => this.cikar() }, this.cikiyor ? 'Çıkarılıyor' : 'Güvenle çıkar') : null);
  }
  async cikar() {
    if (this.cikiyor) return; this.cikiyor = true; this.ciz();
    try { const r = await getir('/kayit/bellek/cikar', true); this.durum = r.durum; }
    catch (e) { this.uyg.soyle(e.kod === 409 ? 'Bellek kullanımda, indirme bitince yeniden dene' : 'Bellek çıkarılamadı, henüz çekme', 4000); }
    this.cikiyor = false; this.yenile();
  }
  async sakla() {
    if (this.durum?.kaydediyor && this.son && performance.now() - this.son < 1500) return; this.son = performance.now();
    try { await getir('/kayit/sakla', true); const [a, b] = this.sureler || []; this.uyg.soyle(a ? `Son ${a} sn ve sonraki ${b} sn saklanıyor` : 'Saklanıyor'); if (this.durum) this.durum = { ...this.durum, kaydediyor: true }; }
    catch { this.uyg.soyle('Saklanamadı, yeniden dene'); }
    this.uyg.setState({});
  }
  async sil(k) {
    try { await getir(`/kayit/${k.id}/sil`, true); } catch { return false; }
    this.silinen = k.id; clearTimeout(this.st); this.st = setTimeout(() => { this.silinen = null; this.ciz(); }, 10000);
    this.liste = this.liste.filter((x) => x.id !== k.id); this.ciz(); this.yenile(); return true;
  }
  async geriAl() {
    const id = this.silinen; this.silinen = null; clearTimeout(this.st);
    try { await getir(`/kayit/${id}/geri`, true); } catch { this.uyg.soyle('Geri alınamadı'); }
    this.yenile();
  }

  /* ---------- İzleme ekranı ---------- */
  async ac(id) {
    const k = this.liste?.find((x) => x.id === id); if (!k) return;
    const d = h('dialog', { class: 'kyi', 'aria-label': `${k.ad} kaydı` }); this.pencere = d;
    d.addEventListener('keydown', (e) => e.stopPropagation()); d.addEventListener('close', () => { cancelAnimationFrame(this.oynar); this.oynar = null; if (this.sahne) { this.sahne.degisti = null; this.sahne.tuval.remove(); } d.remove(); if (this.pencere === d) this.pencere = null; });
    this.uyg.birak();                                          // izlerken araç sürülmez (surus.js giris)
    document.body.append(d); d.showModal(); this.yukle(k, d);
  }
  async yukle(k, d) {
    const kapat = () => d.close();
    const yildiz = h('button', { class: 'yl', 'aria-label': 'Silinmeye karşı koru', 'aria-pressed': String(k.yildiz), onclick: async () => {
      const y = !k.yildiz; k.yildiz = y; yildiz.setAttribute('aria-pressed', String(y)); not.textContent = '';
      try { await getir(`/kayit/${k.id}/yildiz?acik=${y ? 1 : 0}`, true); not.textContent = y ? 'Korunuyor, yer açmak için silinmez' : 'Koruma kaldırıldı'; } catch { k.yildiz = !y; yildiz.setAttribute('aria-pressed', String(!y)); not.textContent = 'İşaretlenemedi, yeniden dene'; }
      this.ciz(); } }, SVG(YOL.yildiz));
    const not = h('small', { role: 'status' }, `${tarih(k.zaman)}, ${YER[k.yer]}, ${boyut(k.boyut)}`);
    const bas = h('header', {}, h('button', { 'aria-label': 'Kayıtlara dön', onclick: kapat, autofocus: true }, SVG(YOL.geri, 24)), h('div', {}, h('h1', {}, k.ad), not), yildiz);
    const cer = h('div', { class: 'cer' }, bas), silDug = h('button', { onclick: async () => { silDug.disabled = true; if (await this.sil(k)) { kapat(); this.el?.querySelector('[data-k=gerial]')?.focus(); } else { silDug.disabled = false; not.textContent = 'Silinemedi, yeniden dene'; } } }, 'Sil');
    const indir = (ana) => h('a', { class: `kyd${ana ? ' ana' : ''}`, href: `/kayit/${k.id}/indir`, download: true, onclick: () => { not.textContent = 'İndirme başladı, belleği çekme'; } }, ana ? 'Telefona indir' : 'Ham veri');
    d.replaceChildren(cer);
    const bekle = h('div', { class: 'bos', role: 'status' }, 'Kayıt açılıyor'); cer.append(bekle);
    let V; try { V = await getir(`/kayit/${k.id}/veri`); if (!V.t.length) throw 0; }
    catch { bekle.replaceChildren(h('div', { role: 'alert' }, 'Kayıt okunamadı', h('small', {}, 'Bellek çekilmiş ya da dosya bozulmuş olabilir.')), h('button', { class: 'kyd', onclick: () => this.yukle(k, d) }, 'Yeniden dene')); cer.append(h('footer', {}, silDug)); return; }
    if (!d.open) return; bekle.remove();
    const izle = this.izle(k, V, cer), video = (V.kare.length || izle.uc) && videoTuru();
    cer.append(h('footer', {}, video ? [h('button', { class: 'kyd ana', onclick: () => { izle.dur(); const S = izle.sahne(); if (!S && !izle.kareler()) { not.textContent = '3D araç yükleniyor, bitince yeniden dokun'; return; } videoPenceresi(this, k, V, izle.kareler(), S); } }, 'Videoyu indir'), indir(false)] : indir(true), silDug)); this.boyutla?.();
  }
  izle(k, V, cer) {
    const g = this.uyg.arka.g, oz = g.oz, olcu = olculer(this.uyg.arka.olcu);
    const { t, s, kare } = V, t0 = t[0], t1 = t.at(-1), yazi = (x) => gorulen[x] || '';
    // Zaman çizgisindeki işaretler: olaylar ve kayıt içinde değişen hata kodları (olayın kendisi tekrar yazılmaz)
    const isr = V.olaylar.map((o) => ({ t: o.t, ad: o.ad, kod: o.kod, alt: o.metin, ana: true }));
    V.kodlar.forEach(([a, ac, ka], i) => { for (const x of ac) if (!isr.some((q) => q.kod === x && Math.abs(q.t - a) < 1)) isr.push({ t: a, ad: i ? 'Kod açıldı' : 'Baştan beri etkin', kod: x, alt: yazi(x) }); for (const x of ka) isr.push({ t: a, ad: 'Kod kapandı', kod: x, alt: yazi(x) }); });
    // Önde yeni görülen tür: 3 saniyeden uzun ara verince yeniden yazılır (../nesne-tanima.md)
    const sonG = {}; s.gor?.forEach((e, i) => { for (const q of e ? e.split(',') : []) { const [tur, yer] = q.split(':'); if (TUR_AD[tur] && !(t[i] - sonG[tur] < 3)) isr.push({ t: t[i], ad: `${TUR_AD[tur]} görüldü`, alt: yer === 'yol' ? 'Yolda' : 'Kenarda' }); sonG[tur] = t[i]; } });
    isr.sort((a, b) => a.t - b.t);
    const yakin = (x) => yakinI(t, x);
    const tuval = h('canvas', { 'aria-hidden': 'true' });
    const kay = h('input', { type: 'range', min: t0, max: t1, step: 0.05, 'aria-label': 'Kayıttaki an', oninput: () => { oynat(false); git(+kay.value); } });
    const saat = h('b', {}), oyn = h('button', { 'aria-label': 'Oynat', onclick: () => oynat(!this.oynar) }, SVG(YOL.oynat));
    const atla = (yon) => { const o = yon < 0 ? isr.filter((q) => q.t < simdi - 0.3).at(-1) : isr.find((q) => q.t > simdi + 0.05); oynat(false); git(o ? o.t : yon < 0 ? t0 : t1); };
    const oncD = h('button', { 'aria-label': 'Önceki olaya git', onclick: () => atla(-1) }, SVG(YOL.onceki, 20)), sonD = h('button', { 'aria-label': 'Sonraki olaya git', onclick: () => atla(1) }, SVG(YOL.sonraki, 20));
    // Görüntü alanı: kameralar ve 3D tekrar aynı zaman çizgisini paylaşır
    const kam = { on: kare.filter((q) => q[1] === 'on'), arka: kare.filter((q) => q[1] === 'arka') }, AILE = getComputedStyle(document.body).fontFamily;
    const SEC = [kam.on.length && ['on', 'Ön'], kam.arka.length && ['arka', 'Arka'], (g.tam || !kare.length) && ['uc', '3D']].filter(Boolean); let gor = SEC[0][0], S3 = null;
    const img = h('img', { alt: '', draggable: 'false' }), ust = h('canvas', { 'aria-hidden': 'true' }), uc = h('div', { class: 'uc' }), dur = h('div', { class: 'dur' }), resim = h('div', { class: 'resim koyu' }, uc, img, ust, dur);
    const gorD = SEC.map(([ad, yazi]) => h('button', { 'aria-pressed': 'false', 'aria-label': ad === 'uc' ? '3D tekrar' : `${yazi} kamera`, onclick: () => goster(ad) }, yazi));
    const bind = oz.surus || oz.egim;                          // duran, ivmesi ölçülmeyen araçta hız ve g yazısı yok
    const onay = h('button', { 'aria-pressed': String(this.bindirme), onclick: () => { this.bindirme = !this.bindirme; try { localStorage.setItem('zifyr-bindirme', this.bindirme ? '1' : '0'); } catch { /* özel pencere */ } onay.setAttribute('aria-pressed', String(this.bindirme)); usteCiz(); } }, h('i', {}, SVG('M5 12L10 17L19 7', 14)), 'Hız ve g');
    const bakis = h('button', { hidden: true, onclick: () => { bakisYaz(S3.bakisDegis()); S3.kam = null; S3.an(simdi, 0); } }), bakisYaz = (x) => { bakis.textContent = `Görünüş: ${x}`; };
    const secici = h('div', { class: 'sec' }, SEC.length > 1 && h('div', { class: 'gor', role: 'group', 'aria-label': 'Görüntü' }, gorD), bind && onay, bakis);
    const oly = isr.map((o) => h('button', { onclick: () => { oynat(false); git(o.t); resim.scrollIntoView({ block: 'nearest' }); } }, h('span', {}, an(o.t)), h('span', {}, o.ad, o.kod ? [' ', h('code', {}, o.kod)] : null, o.alt ? h('small', {}, o.alt) : null)));
    const var_ = (x) => s[x] != null, D = {}, sayi = (x, b, n = 1, f = (v) => v) => (i) => (s[x]?.[i] == null ? '—' : `${tr(f(s[x][i]), n)}${b}`);
    const en = (a, b) => (i) => { const q = s.u?.[i]?.slice(a, b); if (!q || q.every((v) => v === -1)) return '—'; const m = q.filter((v) => v != null && v >= 0); return m.length ? (Math.min(...m) === 0 ? 'Çok yakın' : `${Math.round(Math.min(...m) * 100)} cm`) : 'Boş'; };
    const G = [
      oz.surus && ['Sürüş', oz.hiz_olcumu && ['Hız', () => { const q = yaziAn(V.t, s, simdi).hiz; return q === '—' ? q : `${q} km/sa`; }], ['Gaz', (i) => { const g = s.g?.[i]; return g == null ? '—' : g < 0 ? `%${Math.round(-g * 100)} geri` : `%${Math.round(g * 100)}`; }], ['Fren', (i) => (s.fr?.[i] == null ? '—' : `%${Math.round(s.fr[i] * 100)}`)], ['Direksiyon', (i) => { const x = s.d?.[i]; return x == null ? '—' : Math.abs(x) < 0.5 ? 'Düz' : `${tr(Math.abs(x), 0)}° ${x < 0 ? 'sol' : 'sağ'}`; }]],
      ['Güç ve sıcaklık', oz.pil && ['Akım', sayi('i', ' A')], oz.pil && ['Gerilim', sayi('e', ' V', 2)], oz.pil && ['Pil', (i) => (s.pc?.[i] == null ? '—' : `%${s.pc[i]}`)], var_('hc') && ['En zayıf hücre', (i) => { const q = s.hc[i]?.filter((x) => x != null); return q?.length ? `${tr(Math.min(...q), 2)} V` : '—'; }], oz.pil && ['Pil sıcaklığı', sayi('sb', ' °C', 0)], ['Pi sıcaklığı', sayi('sp', ' °C', 0)], var_('sk') && ['En sıcak kart', (i) => { const q = s.sk[i]?.filter((x) => x != null); return q?.length ? `${Math.round(Math.max(...q))} °C` : '—'; }]],
      oz.park_sensorleri && ['En yakın engel', ['Önde', en(0, 4)], ['Yanda', en(4, 8)], ['Arkada', en(8, 12)]],
      (oz.egim || oz.konum) && ['Hareket ve konum', oz.egim && ['Eğim', sayi('pitch', '°')], oz.egim && ['Yana yatma', sayi('roll', '°')], oz.egim && ['İvme', (i) => (s.ax?.[i] == null ? '—' : `${tr(Math.hypot(s.ax[i], s.ay?.[i] ?? 0), 2)} g`)], oz.egim && ['Dönme', sayi('gz', ' °/sn', 0)], oz.konum && ['Uydu', (i) => s.sat?.[i] ?? '—'], oz.konum && ['Konum', (i) => (s.lat?.[i] == null ? '—' : `${tr(s.lat[i], 5)} ${tr(s.lon[i], 5)}`)]],
    ].filter(Boolean);
    const deg = h('div', { class: 'deg' }, G.map(([ad, ...q]) => h('section', {}, h('h2', {}, ad), h('dl', {}, q.filter(Boolean).map(([a, f]) => { const dd = h('dd', {}); D[a] = [dd, f]; return h('div', {}, h('dt', {}, a), dd); })))));
    cer.append(h('div', { class: 'ic' }, h('div', { class: 'sol' }, h('div', { class: 'med' }, secici, resim), h('div', { class: 'zmn' }, h('div', { class: 'grf' }, tuval, kay), h('div', { class: 'oyn' }, oncD, oyn, sonD, saat, oz.surus || oz.pil ? h('small', {}, oz.surus && oz.pil ? 'Düz çizgi hız, kesik akım' : oz.surus ? 'Çizgi, tahmin edilen hız' : 'Kesik çizgi akım') : null))),
      h('div', { class: 'sag' }, k.yarim || k.kayip ? h('small', {}, k.yarim ? 'Güç kesildiği için kaydın sonu eksik.' : 'Bellek yetişemedi, arada boşluk olabilir.') : null, h('div', { class: 'oly' }, oly), deg, SEC.some(([x]) => x === 'uc') && h('small', { class: 'acik' }, '3D’deki yol hızdan ve dönüşten hesaplanır; aracın haritadaki yeri değildir.'))));
    let simdi = 0;
    const ciz = () => {
      const w = tuval.clientWidth, b = tuval.clientHeight, r = devicePixelRatio || 1; if (!w) return; tuval.width = w * r; tuval.height = b * r;
      const c = tuval.getContext('2d'), R = (x) => renkDeger(tuval, x); c.scale(r, r); const X = (q) => (q - t0) / Math.max(0.01, t1 - t0) * w, tab = b - 18;
      const cizgi = (dizi, renk, kal, ust, dolgu) => { if (!dizi) return; const en = Math.max(ust, ...dizi.map((q) => q ?? 0)); let acik = false; c.beginPath(); dizi.forEach((q, i) => { if (q == null || (i && t[i] - t[i - 1] > 0.6)) acik = false; if (q == null) return; const y = tab - Math.max(0, q) / en * (tab - 16); if (acik) c.lineTo(X(t[i]), y); else c.moveTo(X(t[i]), y); acik = true; }); c.strokeStyle = renk; c.lineWidth = kal; c.setLineDash(dolgu || []); c.stroke(); c.setLineDash([]); };
      c.strokeStyle = R('#2a2f36'); c.lineWidth = 1; c.beginPath(); c.moveTo(0, tab + 0.5); c.lineTo(w, tab + 0.5); c.stroke();
      cizgi(s.i, R('#8b939e'), 1.3, 5, [4, 3]); cizgi(s.v?.map((q) => (q == null ? null : Math.abs(q) * 3.6)), R('#fff'), 2, 5);
      for (const o of isr) if (o.ana) { const x = kis(X(o.t), 4, w - 4); c.strokeStyle = 'rgb(255 59 47 / .7)'; c.lineWidth = 1.2; c.beginPath(); c.moveTo(x, 8); c.lineTo(x, tab); c.stroke(); c.fillStyle = R('#ff3b2f'); c.beginPath(); c.moveTo(x - 5, 0); c.lineTo(x + 5, 0); c.lineTo(x, 9); c.fill(); }
      const x = X(simdi); c.fillStyle = R('#fff'); c.fillRect(kis(x - 1, 0, w - 2), 4, 2, tab - 4); c.beginPath(); c.arc(kis(x, 7, w - 7), tab, 7, 0, 7); c.fill();
      c.font = '13px ' + getComputedStyle(document.body).fontFamily; c.fillStyle = R('#a0a7b1'); c.textAlign = 'left'; c.fillText(an(t0), 0, b - 1); c.textAlign = 'right'; c.fillText(an(t1), w, b - 1);
    };
    let bekleyen = null, yukleniyor = false;
    const resimle = () => { if (gor === 'uc') return; const q = kareAn(kam[gor], simdi), yol = `/kayit/${k.id}/kare/${q[2]}`; img.alt = `${gor === 'on' ? 'Ön' : 'Arka'} kamera, ${an(q[0])}`;
      if (img.dataset.y === yol) return; bekleyen = yol; if (yukleniyor) return; yukleniyor = true; const son = () => { yukleniyor = false; usteCiz(); if (bekleyen !== img.dataset.y) resimle(); }; img.dataset.y = yol; img.onload = img.onerror = son; img.src = yol; };
    // Görüntünün üstündeki yazılar. Kamerada tuval, resmin kendi boyundadır: indirilen videoyla aynı görünür
    const usteCiz = () => {
      const c = ust.getContext('2d'), y = yaziAn(t, s, simdi);
      if (gor === 'uc') { const w = resim.clientWidth, b = resim.clientHeight, r = devicePixelRatio || 1; if (!w) return; if (ust.width !== Math.round(w * r) || ust.height !== Math.round(b * r)) { ust.width = Math.round(w * r); ust.height = Math.round(b * r); } c.setTransform(r, 0, 0, r, 0, 0); c.clearRect(0, 0, w, b); if (!dur.hidden) return; const i = yakin(simdi), kw = Math.min(w, 300); c.save(); c.translate(0, b - kw * 0.75); bindir(c, kw, kw * 0.75, y, AILE, w); c.restore(); pedal(c, w, b, { g: s.g?.[i], fr: s.fr?.[i], d: ara(t, s.d, simdi) }, AILE, olcu.azami); return; }
      const w = img.naturalWidth || 640, b = img.naturalHeight || 480; if (ust.width !== w || ust.height !== b) { ust.width = w; ust.height = b; } c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, w, b); if (bind && this.bindirme && img.naturalWidth) bindir(c, w, b, y, AILE);
    };
    const olc3 = () => { if (S3 && gor === 'uc' && uc.clientWidth) { S3.boyut(uc.clientWidth, uc.clientHeight, 1, null); S3.an(simdi, 0); } usteCiz(); };
    const goster = (ad) => {
      gor = ad; gorD.forEach((e, n) => e.setAttribute('aria-pressed', String(SEC[n][0] === ad))); const u = ad === 'uc'; img.hidden = onay.hidden = u; uc.hidden = !u; bakis.hidden = !u || !S3; dur.hidden = true;
      img.style.display = u ? 'none' : ''; uc.style.display = u ? '' : 'none'; if (u) ucAc(); else { resimle(); usteCiz(); }
    };
    const ucAc = async () => {
      if (S3) { olc3(); return; }
      const cub = h('progress', { max: 1, value: 0.02, 'aria-label': '3D araç yükleniyor' }); dur.hidden = false; dur.replaceChildren(h('span', { role: 'status' }, '3D araç yükleniyor'), cub); usteCiz();
      let S = this.sahne;
      try {
        if (!S) { const { Tekrar } = await import('./surus-tekrar.js'); S = new Tekrar({ model: '/s/uc/model/', draco: '/s/uc/draco/', olcu }); await S.yukle((p) => { cub.value = p; }); this.sahne = S; }
        if (!cer.isConnected) return; S.kaydiAc(V, yolHesapla(t, s, olcu), V.olaylar); S3 = S; S.degisti = () => { if (!this.oynar) S.an(simdi, 0); }; uc.append(S.tuval); S.bakis = S.donus = S.kalkis = 0; bakisYaz('Arkadan');
        dur.hidden = true; if (gor === 'uc') { bakis.hidden = false; olc3(); }
      } catch (e) {
        console.error(e); if (S && !this.sahne) { S.r.dispose(); S.r.forceContextLoss(); }
        dur.replaceChildren(h('div', { role: 'alert' }, '3D araç açılamadı', h('small', {}, 'Zaman çizgisi ve değerler yine çalışır.')), h('button', { class: 'kyd', onclick: () => ucAc() }, 'Yeniden dene')); if (gor !== 'uc') dur.hidden = true;
      }
    };
    const git = (x) => {
      simdi = kis(x, t0, t1); const i = yakin(simdi); kay.value = simdi; kay.setAttribute('aria-valuetext', D['Hız'] ? `${an(simdi)}, hız ${D['Hız'][1](i)}` : an(simdi)); saat.textContent = an(simdi);
      for (const [dd, f] of Object.values(D)) { const y = String(f(i)); if (dd.textContent !== y) dd.textContent = y; }
      let son = -1; isr.forEach((o, n) => { if (o.t <= simdi + 0.03) son = n; }); oly.forEach((e, n) => e.setAttribute('aria-current', String(n === son))); ciz(); resimle(); if (!this.oynar && gor === 'uc') S3?.an(simdi, 0); usteCiz();
    };
    // Oynarken 3D her ekran karesinde, yazılar ve çizgi saniyede 10 kez yenilenir
    const oynat = (v) => {
      cancelAnimationFrame(this.oynar); this.oynar = null;
      if (v) {
        if (simdi >= t1 - 0.05) git(t0); let son = performance.now(), yaz = son;
        const adim = (a) => { const dt = Math.min(0.25, Math.max(0, (a - son) / 1000)); son = a; simdi = Math.min(t1, simdi + dt); if (gor === 'uc') S3?.an(simdi, dt); if (a - yaz > 95 || simdi >= t1) { yaz = a; git(simdi); } if (simdi >= t1) oynat(false); else this.oynar = requestAnimationFrame(adim); };
        this.oynar = requestAnimationFrame(adim);
      }
      oyn.replaceChildren(SVG(v ? YOL.dur : YOL.oynat)); oyn.setAttribute('aria-label', v ? 'Duraklat' : 'Oynat');
    };
    this.boyutla = () => { ciz(); olc3(); }; const ro = new ResizeObserver(this.boyutla); ro.observe(tuval); ro.observe(resim); git(0); goster(gor);
    return { dur: () => oynat(false), uc: SEC.some(([x]) => x === 'uc'), sahne: () => (gor === 'uc' ? S3 : null), kareler: () => (gor === 'uc' ? kam[SEC[0][0]] : kam[gor]) };
  }
}
