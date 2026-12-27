/* Zifyr iki turu karşılaştırma (araç tarafı: pi/tur_kiyas.py). Yatay eksen zaman değil yoldur, her tur kendi uzunluğuna ölçeklenir.
   Sürüşten sonra bakılır; araç yürürse kapanır. */
import { h, SVG, YOL, tr } from './surus-kayit.js';
import { renkle } from './surus-tema.js';
const sn = (ms) => { const c = Math.round(ms / 10), d = Math.floor(c / 6000), s = (c % 6000) / 100; return d ? `${d}:${tr(s, 2).padStart(5, '0')}` : tr(s, 2); };
const isaretli = (x, k = 2) => `${x > 0.004 ? '+' : x < -0.004 ? '−' : ''}${tr(Math.abs(x), k)}`;
const zaman = (z) => (z == null ? 'Tarih bilinmiyor' : new Date(z).toLocaleString('tr-TR', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' }));
const NS = 'http://www.w3.org/2000/svg', s = (ad, oz) => { const e = document.createElementNS(NS, ad); for (const k in oz) e.setAttribute(k, oz[k]); return e; };
const CSS = `
.kys .ic{display:flex;flex-direction:column;gap:18px;margin-right:-12px;padding-right:12px}
.kys .secim{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:4px 24px}
.kys .secim label{display:flex;align-items:center;gap:10px;min-height:52px}
.kys select{flex:1;min-width:0;height:44px;padding:0 10px;border:0;border-radius:0;background:#14171b;box-shadow:inset 0 0 0 1px #59616c;color:#eef1f5;font:inherit;font-size:16px;text-overflow:ellipsis}
.kys .cz{flex:none;width:30px;height:0;border-top:3px solid #eef1f5}.kys .cz.b{border-top:3px dashed #ff3b2f}
.kys .soz h2{font-size:24px;line-height:30px;margin:0 0 4px;text-wrap:balance}.kys p{margin:0;color:#b4bac3}
.kys .grfk{position:relative;display:grid;gap:14px}
.kys .grfk>div>span{display:flex;justify-content:space-between;font-size:14px;line-height:18px;color:#a0a7b1;padding-bottom:4px}
.kys .grfk svg{display:block;width:100%;height:92px;background:#0c0e10;overflow:hidden}
.kys .grfk input{position:absolute;inset:0;width:100%;height:100%;margin:0;opacity:0;cursor:ew-resize;touch-action:pan-y}
.kys .grfk:has(input:focus-visible){outline:2px solid #fff;outline-offset:4px}
.kys .oku{position:sticky;top:0;z-index:2;background:#0a0b0d;display:grid;grid-template-columns:repeat(4,auto);justify-content:space-between;gap:8px;padding:6px 0;margin:0}
.kys .oku dd{white-space:nowrap}
.kys .iz{display:block;width:100%;height:min(300px,60vw);background:#0c0e10}
.kys table{width:100%;border-collapse:collapse;font-size:17px;line-height:22px}.kys th{font-size:14px;line-height:18px;font-weight:400;color:#a0a7b1;text-align:right;padding:0 0 6px}.kys td{height:40px;border-top:1px solid #22262c;text-align:right}.kys :is(th,td):first-child{text-align:left}
.kys td.kotu{font-weight:600;color:#ff8a80}
.kys .isk{height:92px;background:#14171b;animation:kyn 1.2s ease-in-out infinite}
@media (min-width:820px),(orientation:landscape) and (min-width:600px){.kys .ic{display:flex;overflow:hidden auto}.kys .govde{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);gap:20px 32px;align-items:start}}
.kys .govde>div{display:grid;gap:18px;min-width:0}.kys .govde{gap:18px}.kys .govde:not([hidden]){display:grid}
@media (prefers-reduced-motion:reduce){.kys .isk{animation:none}}`;

async function getir(yol) {
  let r; try { r = await fetch(yol); } catch { throw new Error('Araca ulaşılamıyor, bağlantını kontrol et'); }
  let d = null; try { d = await r.json(); } catch { /* gövde yok */ }
  if (!r.ok || !d) throw new Error(d?.hata || 'Turlar okunamadı');
  return d;
}
/* Ölçülmeyen yerde çizgi kesilir */
export const cizgi = (Y, W, H, a, b) => { let d = '', kal = true; Y.forEach((y, i) => { if (y == null) { kal = true; return; } d += `${kal ? 'M' : 'L'}${(i / (Y.length - 1) * W).toFixed(1)} ${(H - (y - a) / (b - a) * H).toFixed(1)}`; kal = false; }); return d; };
/* Turun hangi bölümünde en çok zaman yitti */
export const enCok = (B) => B.reduce((m, x, i) => (x.b - x.a > (m?.f ?? 0) ? { i, f: x.b - x.a } : m), null);

export class Kiyas {
  constructor(uyg) { this.uyg = uyg; this.a = this.b = null; }
  ac() {
    if (!this.stil) { this.stil = h('style', {}, renkle(CSS)); document.head.append(this.stil); }
    this.uyg.birak(); const d = this.pencere = h('dialog', { class: 'kyi kys', 'aria-label': 'İki turu karşılaştır' }), kapat = h('button', { 'aria-label': 'Geri', 'data-baglam': 'sayfa', onclick: () => d.close() }, SVG(YOL.geri, 24));
    this.ic = h('div', { class: 'ic' }); d.append(h('div', { class: 'cer' }, h('header', {}, kapat, h('div', {}, h('h1', {}, 'İki turu karşılaştır'))), this.ic));
    d.addEventListener('close', () => { clearInterval(this.bak); d.remove(); this.pencere = null; this.istek = null; });
    document.body.append(d); d.showModal();
    this.bak = setInterval(() => { if (!this.uyg.arka.hello || Math.abs(this.uyg.arka.son?.speed || 0) > 0.3) d.close(); }, 300);
    this.listele();
  }
  bekliyor() { return h('div', { role: 'status', 'aria-label': 'Turlar okunuyor', style: 'display:grid;gap:14px' }, [0, 1, 2].map(() => h('div', { class: 'isk' }))); }
  bos(ad, alt, f) { return h('div', { class: 'bos', style: 'padding:48px 0' }, h('h2', { style: 'margin:0' }, ad), h('p', { style: 'max-width:44ch' }, alt), f && h('button', { class: 'kyd ana', onclick: f }, 'Yeniden dene')); }
  async listele() {
    const no = this.istek = {}; this.ic.replaceChildren(this.bekliyor()); let d;
    try { d = await getir('/tur/liste'); } catch (e) { if (this.istek === no) this.ic.replaceChildren(this.bos('Turlar açılamadı', e.message, () => this.listele())); return; }
    if (this.istek !== no) return;
    const T = this.T = d.surusler.flatMap((x) => x.turlar.map((y) => ({ ...y, id: `${x.kimlik}:${y.sira}`, zaman: x.zaman, kimlik: x.kimlik }))), iyi = T.filter((x) => !x.bosluk);
    const bozuk = d.bozuk ? h('p', {}, `${d.bozuk} kayıt okunamadı ve listeye girmedi.`) : null;
    if (iyi.length < 2) { this.ic.replaceChildren(...[this.bos(iyi.length ? 'Bir tur daha gerek' : 'Henüz tamamlanmış tur yok', 'Tur oturumunu başlat ve başlangıç işaretinden geçerek en az iki tur at. Turlar burada kendiliğinden görünür.'), bozuk].filter(Boolean)); return; }
    // Önce en son sürüşün en iyi turu ile son turu; tek turu varsa önceki sürüşten bir tur
    const son = iyi.filter((x) => x.kimlik === iyi[0].kimlik), enIyi = (l) => l.reduce((m, x) => (x.sure_ms < m.sure_ms ? x : m)), var_ = (id) => iyi.some((x) => x.id === id);
    if (!var_(this.a) || !var_(this.b)) { this.a = enIyi(son).id; this.b = (son.filter((x) => x.id !== this.a).at(-1) || iyi.find((x) => x.id !== this.a)).id; }
    const secim = (k, ad) => { const e = h('select', { 'aria-label': ad, onchange: () => { this[k] = e.value; this.yukle(); } }, d.surusler.map((x) => { const en = Math.min(...x.turlar.map((y) => y.sure_ms)); return h('optgroup', { label: zaman(x.zaman) }, x.turlar.map((y) => h('option', { value: `${x.kimlik}:${y.sira}`, disabled: y.bosluk }, `Tur ${y.no}, ${sn(y.sure_ms)}${y.bosluk ? ', kayıt eksik' : y.sure_ms === en ? ', en iyi' : ''}`))); })); e.value = this[k]; return h('label', {}, h('i', { class: `cz ${k}` }), e); };
    this.govde = h('div', { class: 'govde' }); this.ic.replaceChildren(...[h('div', { class: 'secim' }, secim('a', 'Birinci tur, düz çizgi'), secim('b', 'İkinci tur, kesikli çizgi')), this.govde, bozuk].filter(Boolean)); this.yukle();
  }
  async yukle() {
    const no = this.istek = {}; this.govde.replaceChildren(this.bekliyor());
    if (this.a === this.b) { this.govde.replaceChildren(this.bos('Aynı turu iki kez seçtin', 'Üstteki listelerden başka bir tur seç.')); return; }
    let d; try { d = await getir(`/tur/kiyas?a=${encodeURIComponent(this.a)}&b=${encodeURIComponent(this.b)}`); } catch (e) { if (this.istek === no) this.govde.replaceChildren(this.bos('Bu iki tur karşılaştırılamadı', e.message, () => this.yukle())); return; }
    if (this.istek === no) this.goster(d);
  }
  goster(d) {
    const n = d.fark.length - 1, f = (d.b.sure_ms - d.a.sure_ms) / 1000, W = 1000, H = 100, M = [];
    // Söz geride kalan tur üstünden kurulur
    const geri = f >= 0 ? d.bolum : d.bolum.map((x) => ({ a: x.b, b: x.a })), k = enCok(geri), kim = f >= 0 ? 'İkinci' : 'Birinci';
    const soz = h('div', { class: 'soz' }, h('h2', {}, Math.abs(f) < 0.005 ? 'İki tur aynı sürede bitti' : `${kim} tur ${tr(Math.abs(f), 2)} sn yavaş`), k && Math.abs(f) >= 0.005 ? h('p', {}, `En çok ${k.i + 1}. bölümde yitirdi: ${tr(k.f / 1000, 2)} sn.`) : null,
      d.boyFarki > 5 ? h('p', {}, `Turların ölçülen uzunluğu %${d.boyFarki} farklı: teker kaymış ya da başka bir çizgi izlenmiş olabilir.`) : null, d.a.kesin && d.b.kesin ? null : h('p', {}, 'Çizgiden geçiş anı kesin bilinmiyor, fark 0,2 saniyeye kadar yanılabilir.'));
    const grafik = (ad, uc, a, b, yollar, sifir) => {
      const g = s('svg', { viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: 'none', 'aria-hidden': 'true' }), c = (d_, oz) => { const e = s('path', { d: d_, fill: 'none', 'vector-effect': 'non-scaling-stroke', ...oz }); g.append(e); return e; };
      for (const i of [1, 2]) c(`M${W * i / 3} 0V${H}`, { style: renkle('stroke:#22262c'), 'stroke-width': 1 });
      if (sifir) c(`M0 ${H - (0 - a) / (b - a) * H}H${W}`, { style: renkle('stroke:#59616c'), 'stroke-width': 1 });
      for (const [Y, r, kes] of yollar) if (Y) c(cizgi(Y, W, H, a, b), { style: renkle(`stroke:${r}`), 'stroke-width': 2, 'stroke-linejoin': 'round', ...(kes ? { 'stroke-dasharray': '6 4' } : {}) });
      M.push(c('M0 0V100', { style: renkle('stroke:#a0a7b1'), 'stroke-width': 1 })); return h('div', {}, h('span', {}, h('b', { style: 'font-weight:600' }, ad), h('span', {}, uc)), g);
    };
    const AR = '#eef1f5', BR = '#ff3b2f', kmh = (Y) => Y && Y.map((x) => (x == null ? null : x * 3.6)), va = kmh(d.a.v), vb = kmh(d.b.v), ust = Math.max(5, ...(va || []), ...(vb || [])) * 1.08, fu = Math.max(0.1, ...d.fark.map(Math.abs)) * 1.15;
    const input = h('input', { type: 'range', min: 0, max: n, value: 0, 'aria-label': 'Turun yeri', oninput: () => imle(+input.value) });
    const gr = h('div', { class: 'grfk' }, grafik('Fark', 'çizgi yukarıdaysa ikinci tur geride', -fu, fu, [[d.fark, AR]], true), va || vb ? grafik('Hız', `en üst ${tr(ust, 0)} km/sa`, 0, ust, [[va, AR], [vb, BR, 1]]) : h('p', {}, 'Hız ölçülmemiş.'), d.a.gaz || d.b.gaz ? grafik('Gaz ve fren', 'orta çizginin altı fren', -1.05, 1.05, [[d.a.gaz, AR], [d.b.gaz, BR, 1]], true) : h('p', {}, 'Gaz kaydı yok.'), input);
    const kutu = (ad) => { const e = h('dd', {}); return [e, h('div', {}, h('dt', {}, ad), e)]; }, [yE, yK] = kutu('Yol'), [aE, aK] = kutu('Birinci'), [bE, bK] = kutu('İkinci'), [fE, fK] = kutu('Fark');
    const iz = this.iz(d), hiz = (Y, i) => (Y?.[i] == null ? '—' : `${tr(Y[i])} km/sa`);
    const imle = (i) => { for (const e of M) e.setAttribute('d', `M${i / n * W} 0V${H}`); yE.textContent = `${tr(d.a.yol_m * i / n)} m`; aE.textContent = hiz(va, i); bE.textContent = hiz(vb, i); fE.textContent = `${isaretli(d.fark[i])} sn`; input.setAttribute('aria-valuetext', `${yE.textContent}, fark ${fE.textContent}`); iz?.imle(i); };
    const tablo = h('table', {}, h('thead', {}, h('tr', {}, ['Bölüm', 'Birinci', 'İkinci', 'Fark'].map((x) => h('th', { scope: 'col' }, x)))), h('tbody', {}, d.bolum.map((x, i) => h('tr', {}, h('td', {}, `${i + 1}`), h('td', {}, sn(x.a)), h('td', {}, sn(x.b)), h('td', { class: k?.i === i ? 'kotu' : null }, isaretli((x.b - x.a) / 1000))))));
    this.govde.replaceChildren(h('div', {}, soz, h('dl', { class: 'oku' }, yK, aK, bK, fK), gr), h('div', {}, tablo, iz ? h('div', {}, iz.el, h('p', { style: 'padding-top:6px;font-size:14px;line-height:18px' }, 'Yol izi hız ve dönüşten hesaplandı, gerçek çizgiden kayabilir.')) : h('p', {}, 'Yol izi çizilemedi: hız ve dönüş ölçülmemiş.')));
    imle(0);
  }
  /* Kuşbakışı: başlangıç aşağıda, ilk yön yukarı. İki eksen aynı ölçekte. */
  iz(d) {
    const L = [[d.a.iz, '#eef1f5'], [d.b.iz, '#ff3b2f', 1]].filter(([p]) => p); if (!L.length) return null;
    const P = L.flatMap(([p]) => p), x = P.map((p) => p[1]), y = P.map((p) => -p[0]), x0 = Math.min(...x), y0 = Math.min(...y), w = Math.max(1, Math.max(...x) - x0), b = Math.max(1, Math.max(...y) - y0), m = Math.max(w, b) * 0.07;
    const g = s('svg', { class: 'iz', role: 'img', 'aria-label': 'İki turun yol izi', viewBox: `${x0 - m} ${y0 - m} ${w + 2 * m} ${b + 2 * m}` }), nk = [];
    for (const [p, r, kes] of L) g.append(s('path', { d: `M${p.map((q) => `${q[1]} ${-q[0]}`).join('L')}`, fill: 'none', style: renkle(`stroke:${r}`), 'stroke-width': 2, 'stroke-linejoin': 'round', 'vector-effect': 'non-scaling-stroke', ...(kes ? { 'stroke-dasharray': '6 4' } : {}) }));
    for (const [p, r] of L) { const e = s('circle', { r: m * 0.32, style: renkle(`fill:${r}`) }); g.append(e); nk.push([e, p]); }
    return { el: g, imle: (i) => { for (const [e, p] of nk) { e.setAttribute('cx', p[i][1]); e.setAttribute('cy', -p[i][0]); } } };
  }
}
