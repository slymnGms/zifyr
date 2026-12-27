/* Zifyr sürüş uygulaması, yarış günü: pit durağı, rakip tur, kamerada sanal pist (araç tarafı: pi/yaris_gunu.py). Giriş "Tur ve oyunlar"
   sayfasındadır. Sanal pist kamera karesinin içine, bütün uyarıların altına çizilir ve sürüşe hiç dokunmaz. */
import { el } from './surus-konfor.js';
const uyg = window.__zifyr, kok = document.getElementById('uyg');
const tr = (n, k = 1) => n.toFixed(k).replace('.', ','), sn = (ms) => { const s = ms / 1000, d = Math.floor(s / 60); return d ? `${d}:${tr(s - d * 60, 2).padStart(5, '0')}` : `${tr(s, 2)} sn`; };
const G = () => uyg.arka.hello && uyg.arka.son?.gun, oz = () => uyg.arka.g.oz;
const farkYazi = (f) => (Math.abs(f) < 0.05 ? 'Başa baş' : f < 0 ? `${tr(-f)} sn öndesin` : `${tr(f)} sn geridesin`);
const KOPUK = 'Araca ulaşılamadı. Bağlantıyı kontrol et.';

document.head.append(Object.assign(document.createElement('style'), { textContent: `
.yg-cip{position:absolute;min-height:52px;display:flex;align-items:center;gap:12px;padding:4px 4px 4px 16px;box-sizing:border-box;background:#14171b;box-shadow:0 0 0 1px rgb(255 255 255 / .1),0 8px 24px rgb(4 6 10 / .6);animation:yg-gir .2s ease-out}
.yg-cip[hidden]{display:none}
.yg-cip span{flex:1;min-width:0}
.yg-cip b{display:block;font-size:18px;line-height:22px;font-weight:600;font-variant-numeric:tabular-nums}
.yg-cip small{display:block;font-size:14px;line-height:18px;color:#b4bac3;font-variant-numeric:tabular-nums}
.yg-cip button{flex:none;height:44px;padding:0 14px;background:#2a2f36;color:#eef1f5;font-size:16px;font-weight:600}
.yg-pist{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;transition:opacity .2s ease-out}
.yg-pist.soluk{opacity:.3}
.yg-pist path{fill:none;stroke-linejoin:round;stroke-linecap:round;vector-effect:non-scaling-stroke}
.yg-pist .alt{stroke:#000;stroke-width:8;opacity:.45}.yg-pist .kapi{stroke:#eef1f5;stroke-width:4}.yg-pist .sirada{stroke:#ff3b2f}.yg-pist .ok{stroke:#eef1f5;stroke-width:5}.yg-pist .engel{stroke:#ff8a80;stroke-width:3;stroke-dasharray:8 6}
.yg-dosya{position:absolute;width:1px;height:1px;opacity:0}
@keyframes yg-gir{from{opacity:0;transform:scale(.97)}}
@media (prefers-reduced-motion:reduce){.yg-cip{animation:none}.yg-pist{transition:none}}` }));

async function iste(yol, govde) {
  let r; try { r = await fetch(yol, { signal: AbortSignal.timeout?.(8000), ...(govde ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(govde) } : {}) }); } catch { throw new Error(KOPUK); }
  const d = await r.json().catch(() => null); if (!r.ok || !d || d.hata) throw new Error(typeof d?.metin === 'string' ? d.metin : typeof d?.hata === 'string' ? d.hata : 'Araç yanıt veremedi. Biraz sonra yeniden dene.'); return d;
}
const emir = (yol, d = {}) => iste(`/api/yaris-gunu/${yol}`, d);
async function yap(yol) { try { await emir(yol); } catch (e) { uyg.soyle(e.message, 3200); } }

/* ---------- Pencere ---------- */
const SAYFA = {
  pit: ['pit_duragi', 'Pit durağı', 'Levhada dur, süreyi bekle, sürücüyü değiştir', (d) => (d.evre === 'kapali' ? '' : 'Çağrıldı')],
  rakip: ['tur_rakibi', 'Rakip tur', 'Kayıtlı bir tura karşı yarış', (d) => d?.ad || ''],
  sanal: ['sanal_pist', 'Kamerada sanal pist', 'Kapılar görüntünün üstüne çizilir', (d) => (d.acik ? 'Açık' : '')],
};
class Pencere {
  constructor() {
    document.head.append(el('link', { rel: 'stylesheet', href: `${(window.ZIFYR || {}).taban ?? '/s/'}konfor.css` }));
    this.ad = el('h1', { id: 'yg-ad', tabindex: '-1' }); this.geri = el('button', { type: 'button', class: 'dn-geri', 'aria-label': 'Listeye dön', onclick: () => this.git(null) }); this.geri.innerHTML = '<svg aria-hidden="true" width="12" height="20" viewBox="0 0 12 20" fill="none" stroke="currentColor" stroke-width="2"><path d="M10 2L2 10L10 18"/></svg>';
    this.govde = el('div', { class: 'kf-govde' });
    this.d = el('dialog', { class: 'kf dn', 'aria-labelledby': 'yg-ad', onclose: () => clearInterval(this.z) }, el('header', {}, el('div', { class: 'dn-bas' }, this.geri, this.ad), el('button', { type: 'button', class: 'kf-duz', onclick: () => this.d.close() }, 'Kapat')), this.govde);
    this.d.addEventListener('keydown', (e) => { if (e.code === 'Space' && !e.target.closest('button, a, input')) return; e.stopPropagation(); });      // boşluk yine STOP
    this.d.addEventListener('cancel', (e) => { if (this.sekme) { e.preventDefault(); this.git(null); } });
    document.body.append(this.d);
  }
  ac() { if (!this.d.open) this.d.showModal(); clearInterval(this.z); this.z = setInterval(() => this.ciz(), 300); this.git(null); }
  git(id) { const once = this.sekme; this.sekme = id; this.hata = null; this.imza = ''; this.geri.hidden = !id; this.ad.textContent = id ? SAYFA[id][1] : 'Yarış günü'; if (id === 'rakip') this.turlariAl(); this.ciz(); this.govde.scrollTop = 0; (id ? this.ad : this.govde.querySelector(`[data-o="${once}"]`) || this.ad).focus(); }
  async is(f) { if (this.mesgul) return; this.mesgul = true; this.hata = null; this.ciz(true); try { await f(); } catch (e) { this.hata = e.message; } this.mesgul = false; this.ciz(true); }
  ciz(zorla) {
    const g = G(), d = this.sekme ? g?.[this.sekme] : g, imza = JSON.stringify([this.sekme, d, this.hata, this.mesgul, this.turlar, this.turHata, !g]);
    if (!zorla && imza === this.imza) return; this.imza = imza;
    const o = this.govde.contains(document.activeElement) ? document.activeElement.dataset.o : null, y = this.govde.scrollTop;
    const ic = !g ? el('div', { class: 'kf-bos', role: 'status' }, el('span', { class: 'kf-iskelet' }), el('span', { class: 'kf-iskelet' }), el('p', {}, 'Araçtan okunuyor')) : [this.hata && el('p', { class: 'kf-not', role: 'alert' }, this.hata),
      !this.sekme ? this.liste(g) : d?.bozuk ? el('div', { class: 'kf-bos', role: 'alert' }, el('h2', {}, 'Bu özellik kapandı'), el('p', {}, 'Araçta bir hata oldu. Sürüş bundan etkilenmez, aracı yeniden başlatınca yeniden dener.')) : this[this.sekme](d)];
    this.govde.replaceChildren(...[ic].flat(4).filter(Boolean)); this.govde.scrollTop = y;
    if (o) (this.govde.querySelector(`[data-o="${o}"]:not(:disabled)`) || this.ad).focus({ preventScroll: true });
  }
  dugme(o, yazi, f, tur = 'ikinci', kapali = false) { return el('button', { type: 'button', class: `kf-${tur}`, 'data-o': o, disabled: kapali || !!this.mesgul, onclick: f }, yazi); }
  surus() { this.d.close(); if (uyg.state.ekran !== 'kamera') uyg.git('kamera'); }

  liste(g) {
    return [Object.entries(SAYFA).filter(([id, [o]]) => oz()[o] && id in g).map(([id, [, ad, ne, deger]]) => el('button', { type: 'button', class: 'kf-satir', 'data-o': id, onclick: () => this.git(id) }, el('span', {}, ad, el('small', {}, ne)), el('b', { translate: id === 'rakip' && g.rakip ? 'no' : null }, g[id]?.bozuk ? 'Kapandı' : deger(g[id])))),
      el('a', { class: 'kf-satir', href: '/izle', 'data-o': 'izle', style: 'text-decoration:none;color:inherit' }, el('span', {}, 'Pit ekranı', el('small', {}, 'İkinci telefon ya da tablet yalnız izler')))];
  }
  pit(d) {
    const acik = d.evre !== 'kapali';
    return [acik && el('p', { class: 'kf-not', role: 'status' }, pitYazi(d)[0], el('small', {}, pitYazi(d)[1])),
      acik ? this.dugme('vazgec', 'Pitten vazgeç', () => this.is(() => emir('pit/vazgec'))) : this.dugme('cagir', 'Pite gir', () => this.is(async () => { await emir('pit/cagir'); this.surus(); }), 'ana'),
      el('h2', {}, 'Durma süresi'), el('div', { class: 'kf-sec', role: 'group', 'aria-label': 'Durma süresi' }, [3, 5, 10, 20].map((s) => el('button', { type: 'button', 'data-o': `s${s}`, 'aria-pressed': d.sure === s, disabled: acik || !!this.mesgul, onclick: () => this.is(() => emir('pit/ayar', { sure: s })) }, `${s} sn`))),
      el('p', {}, 'Pit çizgisine 80 numaralı levhayı dik koy, yüzü gelen araca baksın. Araç levhayı görünce yavaşlar ve çizgide durur. Süre bitince gazı bırakıp yeniden bas.'),
      el('p', {}, 'Araç dururken kumandayı bağlı ikinci telefona verebilirsin.'), el('p', { class: 'kf-gri' }, 'Levha gözden kaçarsa araç durmaz. Buna güvenip insanların arasında sürme.')];
  }
  async turlariAl() { this.turlar = null; this.turHata = null; try { const d = await iste('/tur/liste'); this.turlar = d.surusler.flatMap((s) => s.turlar.filter((t) => !t.bosluk).map((t) => ({ id: `${s.kimlik}:${t.sira}`, sure: t.sure_ms, zaman: s.zaman }))).sort((a, b) => a.sure - b.sure).slice(0, 10); } catch (e) { this.turHata = e.message; } this.ciz(); }
  rakip(d) {
    const T = this.turlar, dosya = el('input', { type: 'file', accept: '.json,application/json', class: 'yg-dosya', tabindex: '-1', 'aria-hidden': 'true', onchange: (e) => { const f = e.target.files[0]; if (f) this.is(() => this.yukle(f)); } });
    const tarih = new Intl.DateTimeFormat('tr', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
    return [d && [el('p', { class: 'kf-deger' }, el('b', {}, sn(d.sure)), el('small', { translate: 'no' }, d.ad)), d.baska && el('p', { class: 'kf-not', role: 'status' }, 'Bu tur başka bir pistte sürülmüş, fark gösterilmiyor.'),
        el('p', {}, 'Tur sayacını açınca sürüş ekranında ne kadar önde olduğun yazar.'), this.dugme('birak', 'Rakibi kaldır', () => this.is(() => emir('rakip/birak')))],
      !d && el('p', {}, 'Bir turunu rakip seç ya da arkadaşının gönderdiği tur dosyasını aç.'),
      this.dugme('dosya', 'Tur dosyası aç', () => dosya.click(), d ? 'ikinci' : 'ana'), dosya,
      el('h2', {}, 'Kendi turların'),
      this.turHata ? [el('p', { role: 'alert' }, this.turHata), this.dugme('yeniden', 'Yeniden dene', () => this.turlariAl())] : !T ? el('span', { class: 'kf-iskelet', role: 'status', 'aria-label': 'Yükleniyor' }) : !T.length ? el('p', { class: 'kf-gri' }, 'Kayıtlı tam tur yok. Tur sayacı açıkken en az iki tur at.')
        : el('ul', { class: 'kf-liste' }, T.map((t) => el('li', {}, el('span', {}, sn(t.sure), el('small', {}, t.zaman ? tarih.format(new Date(t.zaman)) : 'Tarih bilinmiyor')), el('div', { class: 'kf-iki' }, this.dugme(`p${t.id}`, 'Paylaş', () => this.is(() => this.paylas(t.id)), 'duz'), this.dugme(`r${t.id}`, 'Rakip yap', () => this.is(async () => { await emir('rakip/yukle', { kayit: await iste(`/api/yaris-gunu/tur?tur=${encodeURIComponent(t.id)}`) }); }), 'duz'))))),
      el('p', { class: 'kf-gri' }, 'Dosyada yalnız süre, tur boyu ve pist çizgisi vardır. Konum ve tarih gitmez.')];
  }
  async yukle(f) {
    if (f.size > 65536) throw new Error('Bu dosya bir Zifyr tur kaydı değil.');
    let k; try { k = JSON.parse(await f.text()); } catch { throw new Error('Bu dosya bir Zifyr tur kaydı değil.'); }
    await emir('rakip/yukle', { kayit: k });
  }
  async paylas(id) {
    const k = await iste(`/api/yaris-gunu/tur?tur=${encodeURIComponent(id)}`), f = new File([JSON.stringify(k)], `zifyr-tur-${(k.sure_ms / 1000).toFixed(1)}.json`, { type: 'application/json' });
    if (navigator.canShare?.({ files: [f] })) { try { await navigator.share({ files: [f] }); return; } catch (e) { if (e.name === 'AbortError') return; } }
    const a = el('a', { href: URL.createObjectURL(f), download: f.name }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  }
  sanal(d) {
    return [d.acik ? [d.son == null ? el('p', { role: 'status' }, 'Tur birinci kapıda başlar.') : el('p', { class: 'kf-deger', role: 'status' }, el('b', {}, sn(d.son)), el('small', {}, `${d.tur} tur, en iyi ${sn(d.en_iyi)}`)), d.neden && el('p', { class: 'kf-not', role: 'status' }, d.neden),
        this.dugme('sur', 'Kameraya dön', () => this.surus(), 'ana'), this.dugme('kapat', 'Sanal pisti kapat', () => this.is(() => emir('sanal/kapat')))] : this.dugme('ac', 'Sanal pisti aç', () => this.is(async () => { await emir('sanal/ac'); this.surus(); }), 'ana'),
      el('button', { type: 'button', role: 'switch', class: 'kf-satir', 'data-o': 'engel', 'aria-checked': !!d.engel, disabled: !!this.mesgul, onclick: () => this.is(() => emir('sanal/ayar', { engel: !d.engel })) }, el('span', {}, 'Sanal engeller', el('small', {}, 'Çarparsan tura 2 saniye eklenir')), el('b', {}, d.engel ? 'Açık' : 'Kapalı')),
      el('p', {}, '81, 82, 83 ve 84 numaralı levhaları sırayla koy. Her levha kapının sağ direğidir, kapı levhanın solunda 1,2 metre açıktır.'),
      el('p', { class: 'kf-gri' }, 'Önde gerçek bir engel varken sanal engel çizilmez. Kapı yalnız levhası görülürken görünür.')];
  }
}
let pencere = null;
uyg.yarisGunu = { ac: () => (pencere ||= new Pencere()).ac(), var_: () => { const o = oz(); return o.pit_duragi || o.tur_rakibi || o.sanal_pist; } };

/* ---------- Sürüş ekranındaki şerit ---------- */
const cip = el('div', { class: 'yg-cip koyu' }), cB = el('b', { role: 'status' }), cS = el('small'), cD = el('button', { type: 'button' }); cip.append(el('span', {}, cB, cS), cD); cip.hidden = true;
const kat = el('div', { class: 'is' }); kat.append(cip); kok.append(kat);
let cipIs = null, sonOlay = {}, olayT = 0, olay = '';
cD.addEventListener('click', () => cipIs?.());
function pitYazi(d) {
  if (d.devir != null) return ['Kumanda veriliyor', `Öteki telefonda gaza bas, ${d.devir} sn`, 'Vazgeç', 'pit/devirVazgec'];
  if (d.evre === 'cagrildi') return ['Pite gir', 'Pit levhası aranıyor', 'Vazgeç', 'pit/vazgec'];
  if (d.evre === 'yaklasiyor') return ['Pite giriyor', `${tr(d.uzak ?? 0)} m, araç kendi duracak`, 'Vazgeç', 'pit/vazgec'];
  const ver = d.devredilir ? ['Kumandayı ver', 'pit/devret'] : d.evre === 'dolum' ? ['Vazgeç', 'pit/vazgec'] : [];
  return d.evre === 'dolum' ? [`Pitte, ${d.kalan} sn`, 'Süre bitene kadar gaz kapalı', ...ver] : ['Çıkabilirsin', 'Gazı bırakıp yeniden bas', ...ver];
}
function serit(g) {
  const p = g.pit, s = g.sanal, r = g.rakip, now = performance.now();
  for (const [k, d] of [['pit', p], ['sanal', s]]) if (d?.sira != null) { if (sonOlay[k] != null && d.sira !== sonOlay[k] && d.olay) { olay = d.olay; olayT = now; } sonOlay[k] = d.sira; }
  if (p && !p.bozuk && p.evre !== 'kapali') return pitYazi(p);
  const o = olay && now - olayT < 2500 ? olay : '';
  if (s?.acik) return [s.sure == null ? 'Birinci kapıya sür' : `${tr(s.sure / 1000)} sn`, o || s.neden || (s.gercek ? 'Önde gerçek engel var' : s.en_iyi ? `En iyi ${sn(s.en_iyi)}` : (s.sure == null ? 'Tur orada başlar' : `Sırada ${s.beklenen ?? 1}. kapı`)), 'Bitir', 'sanal/kapat'];
  if (r && r.fark != null) return [farkYazi(r.fark), `${r.ad}: ${sn(r.sure)}`];
  return o ? [o, ''] : null;
}

/* ---------- Kamera üstü çizim: işaretin tanındığı mercekle geri düşürülür, yani kapı levhanın üstüne oturur ---------- */
const NS = 'http://www.w3.org/2000/svg', svg = document.createElementNS(NS, 'svg'); svg.setAttribute('class', 'yg-pist'); svg.setAttribute('preserveAspectRatio', 'none'); svg.setAttribute('aria-hidden', 'true');
let sonCizim = '';
export function pistYollari(d) {
  const K = d.kam, a = K.egim * Math.PI / 180, c = Math.cos(a), s = Math.sin(a), [W, H, EE, EH] = d.olcu, yol = [];
  const dus = (x, y, z) => { const f = x - K.z, u = z - K.y, der = f * c - u * s; return der < 0.08 ? null : [0.5 + K.f * y / der, K.oran / 2 + K.f * (-f * s - u * c) / der]; };
  const ekle = (sinif, P, kapa) => { const Q = P.map((p) => dus(...p)); if (Q.every(Boolean)) yol.push([sinif, Q.map((q, i) => `${i ? 'L' : 'M'}${q[0].toFixed(4)} ${q[1].toFixed(4)}`).join('') + (kapa ? 'Z' : '')]); };
  for (const [no, x, y, th] of d.kapi) {
    const t = th * Math.PI / 180, ix = Math.cos(t), iy = Math.sin(t), n = (ile, sag, z) => [x + ile * ix - sag * iy, y + ile * iy + sag * ix, z], sira = no === (d.beklenen ?? 1);
    const P = [n(0, 0, 0), n(0, 0, H), n(0, -W, H), n(0, -W, 0)]; ekle('alt', P); ekle(sira ? 'kapi sirada' : 'kapi', P);
    if (sira) { const O = [n(0.2, -W / 2 - 0.14, 0.01), n(0.5, -W / 2, 0.01), n(0.2, -W / 2 + 0.14, 0.01)]; ekle('alt', O); ekle('ok', O); }
  }
  for (const [x, y, th] of d.engeller) {
    const t = th * Math.PI / 180, n = (i, sag, z) => [x + i * Math.cos(t) - sag * Math.sin(t), y + i * Math.sin(t) + sag * Math.cos(t), z], h = EE / 2;
    ekle('engel', [n(-h, -h, 0), n(-h, h, 0), n(-h, h, EH), n(-h, -h, EH)], true); ekle('engel', [n(-h, -h, EH), n(h, -h, EH), n(h, h, EH), n(-h, h, EH)]);
  }
  return yol;
}
function pistCiz(d) {
  const goster = d?.acik && d.kam && uyg.state.ekran === 'kamera' && uyg.state.kam === 'on' && !uyg.state.pip, kare = kok.querySelector('.iris')?.firstElementChild;
  if (!goster || !kare) { if (svg.parentNode) svg.remove(); sonCizim = ''; return; }
  if (svg.parentNode !== kare) kare.append(svg);
  svg.setAttribute('viewBox', `0 0 1 ${d.kam.oran}`); svg.classList.toggle('soluk', !!d.gercek);
  const y = pistYollari(d).map(([s, p]) => `<path class="${s}" d="${p}"></path>`).join(''); if (y !== sonCizim) { sonCizim = y; svg.innerHTML = y; }
}

setInterval(() => {
  const V = uyg.V, g = G(), E = uyg.state.ekran, bak = !!g && uyg.state.on && ['kamera', 'surus'].includes(E);
  pistCiz(bak ? g.sanal : null);
  const x = bak && !document.querySelector('.is-perde:not([hidden]),.ot-sayfa:not([hidden])') ? serit(g) : null; cip.hidden = !x; if (!x || !V.ekT) return;
  kat.style.cssText = V.ekT; const W = parseFloat(kat.style.width), H = parseFloat(kat.style.height), yatay = W > H * 1.08, dolu = !!document.querySelector('.is-cubuk:not([hidden]),.ot-cip:not([hidden])');
  const ky = uyg.kamYer, alt_ = !yatay && E === 'kamera' && ky ? Math.round(ky.y + ky.h - 60) : null;      // dikeyde kapılar üstte kalsın
  cip.style.cssText = `top:${alt_ ?? (dolu || (yatay && E === 'kamera') ? 116 : 54)}px;${yatay ? (E === 'kamera' ? 'left:56px;width:270px' : `left:${W / 2 - 170}px;width:340px`) : `left:${parseFloat(V.yan) + 12}px;width:366px`}`;
  if (cB.textContent !== x[0]) cB.textContent = x[0]; if (cS.textContent !== x[1]) cS.textContent = x[1]; cB.setAttribute('aria-live', g.sanal?.sure != null || g.rakip?.fark != null ? 'off' : 'polite');      // akan süreyi ekran okuyucu okumasın
  cD.hidden = !x[2]; if (x[2]) { if (cD.textContent !== x[2]) cD.textContent = x[2]; cipIs = () => yap(x[3]); }
}, 100);
