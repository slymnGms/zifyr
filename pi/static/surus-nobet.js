/* Zifyr sürüş uygulaması, Nöbet: park hâlindeki araca dokunulursa çekilen fotoğraflar. Sunucu: pi/nobet.py (/nobet/…).
   surus.js yalnız ac(), telemetri() ve dugme() kullanır. Fotoğraflar araçta durur, buradan başka yere gitmez. */
import { renkle } from './surus-tema.js';
const h = (ad, oz = {}, ...ic) => {
  const e = document.createElement(ad);
  for (const [k, v] of Object.entries(oz)) { if (v == null || v === false) continue; if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k === 'class') e.className = v; else e.setAttribute(k, v === true ? '' : v); }
  e.append(...ic.flat().filter((x) => x != null && x !== false)); return e;
};
const SVG = (yol) => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); for (const [k, v] of Object.entries({ viewBox: '0 0 24 24', width: 24, height: 24, fill: 'none', stroke: 'currentColor', 'stroke-width': 1.7, 'stroke-linejoin': 'round', 'stroke-linecap': 'round', 'aria-hidden': 'true' })) s.setAttribute(k, v); const p = document.createElementNS('http://www.w3.org/2000/svg', 'path'); p.setAttribute('d', yol); s.append(p); return s; };
const GERI = 'M15 4L7 12L15 20';
const tarih = (s) => (s == null ? 'Saat bilinmiyor' : new Intl.DateTimeFormat('tr', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' }).format(s * 1000));
const buyuk = (x) => x.charAt(0).toLocaleUpperCase('tr') + x.slice(1);
const fotoAd = (a) => (a.startsWith('on') ? 'Ön kamera' : 'Arka kamera');

const CSS = `
dialog.nbt{border:0;margin:0;padding:0;width:100%;height:100%;max-width:none;max-height:none;background:#0a0b0d;color:#eef1f5;font-size:17px;line-height:24px;overflow:hidden}
dialog.nbt::backdrop{background:#060708}
.nbt button{-webkit-tap-highlight-color:transparent}.nbt :focus-visible{outline:2px solid #fff;outline-offset:2px}
.nbt .cer{height:100%;box-sizing:border-box;display:flex;flex-direction:column;max-width:1100px;margin:0 auto;padding:env(safe-area-inset-top) max(20px,env(safe-area-inset-right)) env(safe-area-inset-bottom) max(20px,env(safe-area-inset-left))}
.nbt header{display:flex;align-items:center;gap:4px;min-height:60px;margin-left:-14px;flex:none}.nbt header>button{width:44px;height:44px;display:grid;place-items:center}
.nbt h1{margin:0;font-size:22px;line-height:28px;font-weight:600}.nbt h2{margin:0;font-size:17px;line-height:24px;font-weight:600}.nbt p{margin:0;text-wrap:pretty}
.nbt small{display:block;font-size:15px;line-height:20px;color:#a0a7b1}.nbt .uy{color:#ff8a80}
.nbt .ic{flex:1;min-height:0;overflow:hidden auto;overscroll-behavior:contain;scrollbar-width:thin;scrollbar-color:#3a4049 transparent}
.nbt .hal{padding:8px 0 28px;display:grid;gap:16px;align-content:start}.nbt .hal b{display:block;font-size:34px;line-height:40px;font-weight:400;font-variant-numeric:tabular-nums}.nbt .hal b+p{margin-top:6px;color:#c9ced6}
.nbt .dug{min-height:52px;padding:0 28px;background:#20242a;color:#fff;font-size:17px;font-weight:600;clip-path:polygon(10px 0,100% 0,calc(100% - 10px) 100%,0 100%)}.nbt .dug.ana{background:#c4231a;color:var(--ust)}.nbt .dug:disabled{background:#1b1f24;color:#8b939e;cursor:default}
.nbt .met{min-height:44px;padding:0;color:#d5d9df;font-size:16px;text-decoration:underline;text-underline-offset:.2em}.nbt .met.uy{color:#ff8a80}
.nbt .bas{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:44px}
.nbt ul{list-style:none;margin:0;padding:0 0 20px}.nbt li button{width:100%;min-height:76px;display:flex;align-items:center;gap:14px;padding:8px 0;text-align:left;border-top:1px solid #22262c}
.nbt li img,.nbt li i{flex:none;width:80px;height:60px;object-fit:cover;background:#14171b}.nbt li button>span{flex:1;min-width:0}.nbt li .yen{font-weight:600}
.nbt .buy{display:grid;gap:12px;padding-bottom:20px;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr))}.nbt figure{margin:0}.nbt figure img{display:block;width:100%;aspect-ratio:4/3;object-fit:cover;background:#14171b}.nbt figcaption{padding-top:4px;font-size:15px;line-height:20px;color:#a0a7b1}
.nbt .son{flex:none;display:flex;align-items:center;gap:20px;min-height:60px;border-top:1px solid #22262c}
.nbt .bek{height:76px;border-top:1px solid #22262c;display:flex;align-items:center;gap:14px}.nbt .bek i{width:80px;height:60px;background:#1b1f24}.nbt .bek i+i{flex:1;height:14px;max-width:180px}
@media (min-width:640px) and (orientation:landscape){.nbt .ic.iki{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.2fr);gap:40px;overflow:hidden;grid-template-rows:minmax(0,1fr)}.nbt .iki>section{overflow:hidden auto;scrollbar-width:thin;scrollbar-color:#3a4049 transparent}.nbt header{min-height:52px}}
@media (prefers-reduced-motion:no-preference){dialog.nbt[open]{animation:nbg .2s cubic-bezier(.2,.8,.2,1)}@keyframes nbg{from{opacity:0;transform:scale(.98)}}}`;

async function iste(yol, emir) {
  const r = await fetch(`/nobet/${yol}`, emir ? { method: 'POST', headers: { 'X-Zifyr': '1' } } : {});
  if (!r.ok) throw Object.assign(new Error(await r.text()), { kod: r.status });
  return r.json();
}

export class Nobet {
  constructor(uyg) { this.uyg = uyg; this.durum = null; document.head.append(h('style', {}, renkle(CSS))); }

  telemetri(d) {
    const o = this.durum; this.durum = d; if (!d || !this.pencere) return;
    if (!o || o.acik !== d.acik || o.son !== d.son || o.sayi !== d.sayi || o.hata !== d.hata) { if (!this.mesgul) this.yenile(); }
    else if (o.kalan !== d.kalan || o.cekiyor !== d.cekiyor || o.isik.join() !== d.isik.join()) this.halCiz();
  }
  /* Ana sayfadaki düğme: açıkken ve görülmemiş olay varken kırmızı; yazıda da söylenir */
  dugme() {
    const d = this.durum, y = d?.yeni || 0;
    return { on: !!d?.acik, n: y ? String(y) : '', l: d?.acik ? '#ff3b2f' : '#2a2f36', tap: () => this.ac(), c: y ? '#ff8a80' : d?.acik ? '#fff' : '#d5d9df', ad: y ? `Nöbet, ${y} yeni olay` : d?.acik ? 'Nöbette' : 'Nöbet' };
  }

  ac() {
    if (this.pencere) return; const d = this.pencere = h('dialog', { class: 'nbt', 'aria-labelledby': 'nbt-ad' });
    d.addEventListener('keydown', (e) => e.stopPropagation()); d.addEventListener('close', () => { d.remove(); this.pencere = this.hal = this.liste = this.veri = null; this.uyg.setState({}); });
    d.addEventListener('cancel', (e) => { if (this.secili != null) { e.preventDefault(); this.listeAc(); } });
    this.secili = null; this.hata = null; this.cer = h('div', { class: 'cer' }); d.append(this.cer); this.listeAc(); document.body.append(d); d.showModal(); this.yenile();
  }
  basla(ad, geri, etiket) { return h('header', {}, h('button', { 'aria-label': etiket, onclick: geri, autofocus: true }, SVG(GERI)), h('h1', { id: 'nbt-ad' }, ad)); }
  listeAc() {
    const once = this.secili; this.secili = null; this.hal = h('section', { class: 'hal' }); this.liste = h('section', { 'aria-label': 'Olaylar' });
    this.cer.replaceChildren(this.basla('Nöbet', () => this.pencere.close(), 'Araç sayfasına dön'), h('div', { class: 'ic iki' }, this.hal, this.liste)); this.halCiz(); this.listeCiz();
    if (once != null) this.liste.querySelector(`[data-no="${once}"]`)?.focus();
  }
  async yenile(yol, soz) {
    if (this.mesgul && yol) return; if (yol) { this.mesgul = true; this.halCiz(); }
    try {
      const v = await iste(yol || 'liste', !!yol); if (!this.pencere) return; this.veri = v; this.durum = v.durum; this.hata = null; if (soz) this.uyg.soyle(soz);
      const son = v.olaylar[0]?.no; this.yeniler = new Set([...(this.yeniler || []), ...v.olaylar.slice(0, v.durum.yeni).map((o) => o.no)]);
      if (son && v.durum.yeni) iste(`${son}/goruldu`, true).then((x) => { this.durum = x.durum; }).catch(() => {});       // görüldü bilgisi yitse de olay kaybolmaz
    } catch (e) { this.hata = e.kod === 409 ? e.message : yol ? 'Yapılamadı. Bağlantıyı kontrol edip yeniden dene' : 'Olaylar okunamadı'; }
    finally { if (yol) this.mesgul = false; }
    if (this.pencere && this.secili == null) { this.halCiz(); this.listeCiz(); }
  }

  halCiz() {
    if (!this.hal) return; const d = this.durum, v = this.veri; if (!d) { this.hal.replaceChildren(h('p', { role: 'status' }, 'Araçtan bilgi bekleniyor')); return; }
    const s = v?.sinir, engel = !d.acik && v?.engel, odak = this.hal.contains(document.activeElement);
    const isik = d.kam.length ? (d.isik.length === d.kam.length ? `Kamera açık, ${d.kam.length > 1 ? 'önde ve arkada' : d.kam[0] === 'on' ? 'önde' : 'arkada'} kırmızı ışık yanıyor.` : 'Kamera ışığı yanmayan uçta fotoğraf çekilmez.') : 'Kamera takılı değil, yalnız haber verir.';
    const [bas, alt] = d.acik ? (d.kalan ? [`${d.kalan} sn`, 'Aracı bırak ve uzaklaş. Süre bitince nöbet başlar.'] : d.cekiyor ? ['Olay var', d.isik.length ? 'Fotoğraf çekiliyor.' : 'Kaydediliyor.'] : ['Nöbette', `${isik} Motor kapalı.`])
      : ['Kapalı', `Araca dokunulursa ${d.kam.length ? 'fotoğraf çeker, ' : ''}burada haber verir. Kayıtlar yalnız araçta durur.${s ? ` Pil %${s.pil} altına inince kapanır.` : ''}`];
    const dug = h('button', { class: `dug${d.acik ? '' : ' ana'}`, disabled: !!(this.mesgul || engel || !v), onclick: () => this.yenile(d.acik ? 'kapat' : 'ac') }, this.mesgul ? 'Bekle' : d.acik ? 'Nöbeti kapat' : 'Nöbeti aç');
    this.hal.replaceChildren(h('div', {}, h('b', { role: 'status' }, bas), h('p', {}, alt)), h('div', {}, dug),
      ...[engel && h('small', {}, engel), !d.acik && d.kapanis && h('small', {}, `Son nöbet kendiliğinden kapandı: ${d.kapanis}`), this.hata && v && h('small', { class: 'uy', role: 'alert' }, this.hata), d.hata && h('small', { class: 'uy', role: 'alert' }, d.hata)].filter(Boolean));
    if (odak) dug.focus();
  }
  listeCiz() {
    if (!this.liste) return; const v = this.veri;
    if (!v) { this.liste.replaceChildren(...(this.hata ? [h('p', { role: 'alert' }, this.hata, h('small', {}, 'Araçla bağlantıyı kontrol et.')), h('button', { class: 'met', onclick: () => this.yenile() }, 'Yeniden dene')] : [h('div', { role: 'status', 'aria-label': 'Olaylar yükleniyor' }, [0, 1, 2].map(() => h('div', { class: 'bek' }, h('i'), h('i'))))])); return; }
    if (!v.olaylar.length) { this.liste.replaceChildren(h('h2', {}, 'Henüz olay yok'), h('small', {}, `Son ${v.sinir.olay} olay saklanır, dolunca en eskisi silinir.`)); return; }
    this.liste.replaceChildren(h('div', { class: 'bas' }, h('h2', {}, `${v.olaylar.length} olay`), this.silDug('Hepsini sil', `${v.olaylar.length} olayı sil`, () => this.yenile('sil', 'Olaylar silindi'))),
      h('ul', {}, v.olaylar.map((o) => { const yeni = this.yeniler?.has(o.no); return h('li', {}, h('button', { 'data-no': o.no, onclick: () => this.goster(o) },
        o.foto.length ? h('img', { src: `/nobet/${o.no}/${o.foto[0]}`, alt: '', loading: 'lazy' }) : h('i'),
        h('span', {}, h('span', { class: yeni ? 'yen' : null }, o.neden), h('small', { class: yeni ? 'uy' : null }, `${yeni ? 'Yeni, ' : ''}${tarih(o.zaman)}`)))); })));
  }
  /* Geri alınamaz: ilk dokunuş ne silineceğini söyler, ikincisi siler */
  silDug(ad, soru, f) { const b = h('button', { class: 'met', onclick: () => { if (b.dataset.s) { f(); return; } b.dataset.s = 1; b.textContent = soru; b.classList.add('uy'); setTimeout(() => { delete b.dataset.s; b.textContent = ad; b.classList.remove('uy'); }, 4000); } }, ad); return b; }
  goster(o) {
    this.secili = o.no; this.hal = this.liste = null;
    this.cer.replaceChildren(this.basla(o.neden, () => this.listeAc(), 'Olaylara dön'), h('div', { class: 'ic' }, h('small', { style: 'padding-bottom:12px' }, tarih(o.zaman)),
      o.foto.length ? h('div', { class: 'buy' }, o.foto.map((a) => h('figure', {}, h('img', { src: `/nobet/${o.no}/${a}`, alt: `${fotoAd(a)} fotoğrafı`, loading: 'lazy' }), h('figcaption', {}, fotoAd(a))))) : h('p', {}, 'Fotoğraf yok', h('small', {}, `${buyuk(o.fotosuz || 'çekilemedi')}.`))),
    h('div', { class: 'son' }, this.silDug('Olayı sil', 'Silmek için yeniden dokun', async () => { await this.yenile(`${o.no}/sil`); if (this.hata) this.uyg.soyle(this.hata); if (this.pencere) this.listeAc(); })));
    this.cer.querySelector('header button').focus();
  }
}
