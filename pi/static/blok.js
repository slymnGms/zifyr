/* Zifyr blok düzenleyicisi: Eğitim sayfası (egitim.js) ve sınıftaki öğrenci sayfası (ogrenci.js) kullanır. Dış kitaplık yoktur.
   Program yalnız veridir; kurallar araçtadır (pi/blok.py). Sürükleyemeyen ok düğmeleriyle taşır. */
export const R_DON = 0.74, KEZ = [2, 10], EN_COK = 100, DERIN = 4;
const TUR = {
  ileri: { ad: 'İleri git', d: { cm: 100 }, simge: 'M12 20V5M6 11l6-6 6 6' }, geri: { ad: 'Geri git', d: { cm: 50 }, simge: 'M12 4v15M6 13l6 6 6-6' },
  sag: { ad: 'Sağa dön', b: 'don', d: { yon: 'sag', derece: 90 }, simge: 'M6 20v-7a5 5 0 0 1 5-5h8M15 4l4 4-4 4' }, sol: { ad: 'Sola dön', b: 'don', d: { yon: 'sol', derece: 90 }, simge: 'M18 20v-7a5 5 0 0 0-5-5H5M9 4L5 8l4 4' },
  engele: { ad: 'Engele kadar git', d: { cm: 50 }, simge: 'M10 20V8M5 12l5-5 5 5M4 3h16' }, bekle: { ad: 'Bekle', d: { sn: 2 }, simge: 'M12 7v5l3 3M12 3a9 9 0 1 0 .01 0' },
  isik: { ad: 'Işığı yak', d: { renk: 'beyaz' }, simge: 'M9 18h6M10 21h4M12 3a6 6 0 0 0-3.6 10.8c.6.5.6 1.2.6 1.7h6c0-.5 0-1.2.6-1.7A6 6 0 0 0 12 3' }, sondur: { ad: 'Işığı söndür', d: {}, simge: 'M9 18h6M4 4l16 16M8 6a6 6 0 0 1 9.4 6.6M7 10a6 6 0 0 0 2 4' },
  hiz: { ad: 'Hızı seç', d: { hiz: 'orta' }, simge: 'M4 17a8 8 0 1 1 16 0M12 17l4-6' }, tekrar: { ad: 'Tekrarla', d: { kez: 4, ic: [] }, simge: 'M5 11a7 7 0 0 1 12-4l2 2M19 4v5h-5M19 13a7 7 0 0 1-12 4l-2-2M5 20v-5h5' },
  eger: { ad: 'Önde engel varsa', d: { cm: 60, ic: [], degilse: [] }, simge: 'M12 21v-6M12 15L6 9V4M12 15l6-6V4' }, dur: { ad: 'Programı bitir', d: {}, simge: 'M7 7h10v10H7z' },
};
const SAYI = { cm: { ileri: [10, 500, 10], geri: [10, 500, 10], engele: [40, 140, 10], eger: [40, 140, 10] }, derece: { don: [15, 360, 15] }, sn: { bekle: [1, 30, 1] }, kez: { tekrar: [...KEZ, 1] } };
const RENK = { beyaz: 'Beyaz', kirmizi: 'Kırmızı', yesil: 'Yeşil', mavi: 'Mavi', sari: 'Sarı' }, HIZ = { yavas: 'Yavaş', orta: 'Orta' };
export const turu = (b) => TUR[b.b === 'don' ? b.yon : b.b];
export const deger = (b) => ('derece' in b ? `${b.derece}°` : 'kez' in b ? `${b.kez} kez` : 'sn' in b ? `${b.sn} sn` : b.renk ? RENK[b.renk] : b.hiz ? HIZ[b.hiz] : 'cm' in b ? (b.cm >= 100 && b.b !== 'eger' && b.b !== 'engele' ? `${(b.cm / 100).toLocaleString('tr-TR')} m` : `${b.cm} cm`) : '');

export function e(ad, oz = {}, ...cocuk) {
  const [t, ...s] = ad.split('.'), n = document.createElement(t); if (s.length) n.className = s.join(' ');
  for (const [k, v] of Object.entries(oz)) { if (v == null || v === false) continue; if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else if (k in n && k !== 'list' && k !== 'translate') n[k] = v; else n.setAttribute(k, v); }
  n.append(...cocuk.flat(9).filter((x) => x != null && x !== false)); return n;
}
const SVG = 'http://www.w3.org/2000/svg';
export function svg(ad, oz = {}, ...cocuk) { const n = document.createElementNS(SVG, ad); for (const [k, v] of Object.entries(oz)) n.setAttribute(k, v); n.append(...cocuk.flat().filter(Boolean)); return n; }
export const simge = (d, boy = 22) => svg('svg', { width: boy, height: boy, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': 1.7, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true' }, svg('path', { d }));

/* ---------- Program ağacı (ekrana dokunmaz; tests/test_blok_js.py node ile sınar) ---------- */
export const kopya = (x) => JSON.parse(JSON.stringify(x));
export const yeni = (t) => ({ b: TUR[t].b || t, ...kopya(TUR[t].d) });
const icler = (b) => ['ic', 'degilse'].filter((k) => b[k]);
export const say = (l) => l.reduce((n, b) => n + 1 + icler(b).reduce((m, k) => m + say(b[k]), 0), 0);
export const derinlik = (l) => l.reduce((n, b) => Math.max(n, 1 + Math.max(0, ...icler(b).map((k) => derinlik(b[k])))), 0);
/* yol: [2] ya da [2, 'ic', 0]. Listeyi ve sırayı verir */
export function yer(kok, yol) { let l = kok; for (let i = 0; i < yol.length - 1; i += 2) l = l[yol[i]][yol[i + 1]]; return [l, yol[yol.length - 1]]; }
/* Bırakılabilecek bütün aralıklar, ekrandaki sırayla */
export function araliklar(kok, bas = []) {
  const r = []; kok.forEach((b, i) => { r.push([...bas, i]); for (const k of icler(b)) r.push(...araliklar(b[k], [...bas, i, k])); }); r.push([...bas, kok.length]); return r;
}
const onek = (a, b) => a.length <= b.length && a.every((x, i) => x === b[i]);
/* Bloğu kaynaktan alıp aralığa koyar. Kendi içine giremez; sığmazsa null */
export function tasi(kok, kaynak, hedef) {
  if (onek(kaynak, hedef) && hedef.length > kaynak.length) return null;
  const y = kopya(kok), [l, i] = yer(y, kaynak), [m, j0] = yer(y, hedef), [b] = l.splice(i, 1); let j = j0; if (l === m && i < j) j--;
  m.splice(j, 0, b); if (derinlik(y) > DERIN) return null;
  const bul = (k, bas) => { for (let n = 0; n < k.length; n++) { if (k[n] === b) return [...bas, n]; for (const a of icler(k[n])) { const s = bul(k[n][a], [...bas, n, a]); if (s) return s; } } return null; };
  return { kok: y, yol: bul(y, []) };
}
export function ekle(kok, hedef, b) { const y = kopya(kok), [l, i] = yer(y, hedef); l.splice(i, 0, kopya(b)); return say(y) > EN_COK || derinlik(y) > DERIN ? null : y; }
/* Ok düğmesi: bir önceki ya da sonraki farklı yer */
export function kaydir(kok, yol, yon) {
  const a = araliklar(kok).filter((x) => !(onek(yol, x) && x.length > yol.length)), ayni = JSON.stringify(yol), i = a.findIndex((x) => JSON.stringify(x) === ayni);
  for (let j = i + (yon > 0 ? 2 : -1); j >= 0 && j < a.length; j += yon) { const y = tasi(kok, yol, a[j]); if (y) return y; }
  return null;
}
/* Aracın çizeceği yol, önünde engel olmadığı varsayımıyla: [{x, y, a}] (m, rad; y sağa artı) */
export function iz(kok, en_cok = 4000) {
  let x = 0, y = 0, a = 0, bitti = false; const n = [{ x, y, a }]; let adim = 0;
  const duz = (m) => { x += m * Math.cos(a); y += m * Math.sin(a); n.push({ x, y, a }); };
  const gez = (l) => { for (const b of l) {
    if (bitti || ++adim > en_cok) { bitti = true; return; }
    if (b.b === 'ileri') duz(b.cm / 100); else if (b.b === 'geri') duz(-b.cm / 100); else if (b.b === 'engele') { duz(1); n[n.length - 1].acik = true; } else if (b.b === 'dur') bitti = true;
    else if (b.b === 'tekrar') for (let i = 0; i < b.kez && !bitti; i++) gez(b.ic); else if (b.b === 'eger') gez(b.degilse);
    else if (b.b === 'don') { const s = b.yon === 'sag' ? 1 : -1, k = Math.ceil(b.derece / 10), d = (b.derece * Math.PI) / 180 / k; for (let i = 0; i < k; i++) { a += (s * d) / 2; const u = 2 * R_DON * Math.sin(d / 2); x += u * Math.cos(a); y += u * Math.sin(a); a += (s * d) / 2; n.push({ x, y, a }); } }
  } };
  gez(kok); return n;
}
export const oku = (ad) => { try { const d = JSON.parse(localStorage.getItem(ad)); return Array.isArray(d) && d.every((b) => b && turu(b)) ? d : null; } catch { return null; } };

/* ---------- Ekran ---------- */
export class Duzenleyici {
  constructor(kok, { kayit, ornek = [], degisti = () => {}, soyle = () => {} }) {
    this.kok = kok; this.kayit = kayit; this.degisti = degisti; this.soyle = soyle;
    this.p = oku(kayit) || kopya(ornek); this.gecmis = []; this.secili = null; this.calisan = null; this.arac = null; this.kilit = false;
    this.liste = e('div.bl-liste', { role: 'list', 'aria-label': 'Program' }); this.harita = e('div.bl-harita');
    this.geri = e('button.metin', { type: 'button', onclick: () => this.geriAl() }, 'Geri al'); this.sil = e('button.metin', { type: 'button', onclick: () => { this.yaz([]); this.secili = null; this.ciz(); } }, 'Hepsini sil');
    this.palet = e('div.bl-palet', { role: 'group', 'aria-label': 'Eklenecek bloklar' }, Object.keys(TUR).map((t) => {
      const d = e('button.bl-ekle', { type: 'button', onclick: () => { if (!this.surdu) this.koy(yeni(t)); } }, simge(TUR[t].simge), e('span', {}, TUR[t].ad)); this.tut(d, () => ({ b: yeni(t) }), true); return d; }));
    kok.append(e('div.bl', { 'data-baglam': 'egitim' }, e('div.bl-sol', {}, e('div.bl-ust', {}, e('h2', {}, 'Programın'), this.geri, this.sil), this.liste), e('div.bl-sag', {}, e('h2', {}, 'Blok ekle'), this.palet, this.harita)));
    this.ciz();
  }
  program() { return { bloklar: kopya(this.p) }; }
  yaz(p) { this.gecmis.push(this.p); if (this.gecmis.length > 50) this.gecmis.shift(); this.p = p; try { localStorage.setItem(this.kayit, JSON.stringify(p)); } catch { /* gizli sekme */ } this.degisti(); }
  geriAl() { if (!this.gecmis.length || this.kilit) return; this.p = this.gecmis.pop(); this.secili = null; try { localStorage.setItem(this.kayit, JSON.stringify(this.p)); } catch { /* */ } this.degisti(); this.ciz(); }
  koy(b, hedef) {
    if (this.kilit) return;
    const s = this.secili, y0 = hedef || (s ? (yer(this.p, s)[0][s[s.length - 1]].ic ? [...s, 'ic', yer(this.p, s)[0][s[s.length - 1]].ic.length] : [...s.slice(0, -1), s[s.length - 1] + 1]) : [this.p.length]), y = ekle(this.p, y0, b);
    if (!y) { this.soyle(say(this.p) >= EN_COK ? `Program en çok ${EN_COK} blok olabilir` : `Bloklar en çok ${DERIN} kat iç içe olabilir`); return; }
    this.yaz(y); this.secili = y0; this.ciz(); this.liste.querySelector('.secili')?.scrollIntoView({ block: 'nearest' });
  }
  degis(yol, f) { const y = kopya(this.p), [l, i] = yer(y, yol); f(l[i], l, i); this.yaz(y); this.ciz(); }
  /* Sürükleme: parmak 8 px oynayınca başlar; dokunma tıklama olarak kalır */
  tut(d, ne, paletten) {
    d.addEventListener('pointerdown', (ev) => {
      if (this.kilit || ev.button > 0) return; const x0 = ev.clientX, y0 = ev.clientY, no = ev.pointerId; let golge = null, hedef = null; this.surdu = false;
      const git = (m) => {
        if (m.pointerId !== no) return;
        if (!golge) { const dx = m.clientX - x0, dy = m.clientY - y0; if (Math.hypot(dx, dy) < 8) return; const n = ne(); golge = e('div.bl-golge', {}, simge(turu(n.b).simge), e('span', {}, turu(n.b).ad)); document.body.append(golge); this.surdu = true; this.kok.classList.add('suruyor'); d.setPointerCapture?.(no); }
        golge.style.transform = `translate(${m.clientX + 12}px,${m.clientY - 22}px)`;
        const L = this.liste.getBoundingClientRect(); let en = 1e9; hedef = null;
        if (m.clientX > L.left - 60 && m.clientX < L.right + 60 && m.clientY > L.top - 60 && m.clientY < L.bottom + 80) for (const a of this.liste.querySelectorAll('.bl-ara')) { const r = a.getBoundingClientRect(), u = Math.abs(r.top + r.height / 2 - m.clientY) + Math.max(0, r.left - m.clientX) * 0.6; if (u < en) { en = u; hedef = a; } }
        for (const a of this.liste.querySelectorAll('.bl-ara.hedef')) if (a !== hedef) a.classList.remove('hedef'); hedef?.classList.add('hedef');
        if (m.clientY > innerHeight - 90) scrollBy(0, 12); else if (m.clientY < 70) scrollBy(0, -12);
      };
      const son = (m) => {
        if (m.pointerId !== no) return; removeEventListener('pointermove', git); removeEventListener('pointerup', son); removeEventListener('pointercancel', son); this.kok.classList.remove('suruyor');
        if (!golge) return; golge.remove(); setTimeout(() => { this.surdu = false; }, 0); const n = ne(), h = hedef && JSON.parse(hedef.dataset.yol); hedef?.classList.remove('hedef');
        if (!h || m.type === 'pointercancel') return;
        if (paletten) { this.koy(n.b, h); return; }
        const y = tasi(this.p, n.yol, h); if (y) { this.yaz(y.kok); this.secili = y.yol; this.ciz(); }
      };
      addEventListener('pointermove', git); addEventListener('pointerup', son); addEventListener('pointercancel', son);
    });
  }
  ara(yol) { return e('div.bl-ara', { 'data-yol': JSON.stringify(yol) }); }
  satir(b, yol) {
    const no = this.no++, s = JSON.stringify(yol) === JSON.stringify(this.secili), t = turu(b), sec = () => { if (this.surdu) return; this.secili = s ? null : yol; this.ciz(); this.liste.querySelector(`[data-no="${no}"] .bl-bas`)?.focus(); };
    const tutamac = e('span.bl-tut', { 'aria-hidden': 'true' }, simge('M9 6h.01M15 6h.01M9 12h.01M15 12h.01M9 18h.01M15 18h.01', 20)); this.tut(tutamac, () => ({ b, yol }));
    const n = e('div.bl-blok' + (s ? '.secili' : '') + (b.ic ? '.kap' : ''), { role: 'listitem', 'data-no': no }, e('div.bl-satir', {}, tutamac, e('button.bl-bas', { type: 'button', onclick: sec, 'aria-expanded': String(s) }, simge(t.simge), e('span', {}, t.ad), e('b', {}, deger(b)))), s && !this.kilit && this.ayar(b, yol));
    for (const k of icler(b)) n.append(k === 'degilse' ? e('p.bl-yoksa', {}, 'Engel yoksa') : '', this.dizi(b[k], [...yol, k]));
    return n;
  }
  ayar(b, yol) {
    const alan = ['cm', 'derece', 'sn', 'kez'].find((k) => k in b), r = alan && SAYI[alan][b.b], oyna = (d) => this.degis(yol, (x) => { x[alan] = Math.max(r[0], Math.min(r[1], x[alan] + d * r[2])); }), odak = (ad) => this.kok.querySelector(`[data-ad="${ad}"]`)?.focus();
    const kucuk = (ad, d, f, kapali) => e('button.bl-dug', { type: 'button', 'data-ad': ad, 'aria-label': ad, disabled: kapali, onclick: () => { f(); odak(ad); } }, simge(d, 20)), gotur = (y) => () => { const s = kaydir(this.p, yol, y); if (s) { this.yaz(s.kok); this.secili = s.yol; this.ciz(); } };
    const secim = (ad, tablo, f) => e('div.bl-secim', { role: 'radiogroup', 'aria-label': ad }, Object.entries(tablo).map(([k, v]) => e('button', { type: 'button', role: 'radio', 'aria-checked': String(f(b) === k), 'data-ad': k, onclick: () => { this.degis(yol, (x) => f(x, k)); odak(k); } }, v)));
    return e('div.bl-ayar', {}, r && e('div.bl-sayi', {}, kucuk('Azalt', 'M6 12h12', () => oyna(-1), b[alan] <= r[0]), e('output', {}, deger(b)), kucuk('Artır', 'M6 12h12M12 6v12', () => oyna(1), b[alan] >= r[1])),
      'renk' in b && secim('Işık rengi', RENK, (x, k) => (k ? (x.renk = k) : x.renk)), 'hiz' in b && secim('Hız', HIZ, (x, k) => (k ? (x.hiz = k) : x.hiz)),
      e('div.bl-is', {}, kucuk('Yukarı taşı', 'M12 19V5M6 11l6-6 6 6', gotur(-1), !kaydir(this.p, yol, -1)), kucuk('Aşağı taşı', 'M12 5v14M6 13l6 6 6-6', gotur(1), !kaydir(this.p, yol, 1)),
        kucuk('Bloğu sil', 'M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13', () => { this.secili = null; this.degis(yol, (_, l, i) => l.splice(i, 1)); this.geri.focus(); })));
  }
  dizi(l, bas) {
    const n = e('div.bl-dizi'); l.forEach((b, i) => n.append(this.ara([...bas, i]), this.satir(b, [...bas, i]))); n.append(this.ara([...bas, l.length]));
    if (!l.length) n.append(e('p.bl-bos', {}, bas.length ? 'Buraya blok bırak ya da üstteki bloğu seçip ekle' : 'Bir bloğa dokun ya da buraya sürükle')); return n;
  }
  ciz() { this.no = 0; this.liste.replaceChildren(this.dizi(this.p, [])); this.geri.disabled = !this.gecmis.length || this.kilit; this.sil.disabled = !this.p.length || this.kilit; this.isle(); this.haritaCiz(); }
  /* Koşu: çalışan bloğu ve aracın yerini gösterir; program bu sırada değiştirilemez */
  kosu(no, yerler, kilit) { if (kilit !== this.kilit) { this.kilit = kilit; if (kilit) this.secili = null; this.ciz(); } if (no !== this.calisan) { this.calisan = no; this.isle(); } const a = yerler && yerler.join(); if (a !== this.arac?.join()) { this.arac = yerler; this.haritaCiz(); } }
  isle() { for (const n of this.liste.querySelectorAll('.bl-blok')) { const c = this.calisan != null && +n.dataset.no === this.calisan; n.classList.toggle('calisan', c); if (c) n.setAttribute('aria-current', 'step'); else n.removeAttribute('aria-current'); } }
  haritaCiz() {
    const n = iz(this.p), X = n.map((q) => q.y), Y = n.map((q) => -q.x); if (this.arac) { X.push(this.arac[1]); Y.push(-this.arac[0]); }
    const x0 = Math.min(...X), x1 = Math.max(...X), y0 = Math.min(...Y), y1 = Math.max(...Y), b = Math.max(x1 - x0, y1 - y0, 1.5) + 0.8, mx = (x0 + x1) / 2, my = (y0 + y1) / 2, k = b / 200, son = this.arac ? { x: this.arac[0], y: this.arac[1], a: this.arac[2] } : n[n.length - 1];
    const ok = `M0 ${-9 * k}L${6 * k} ${8 * k}L0 ${4 * k}L${-6 * k} ${8 * k}Z`;
    this.harita.replaceChildren(e('h2', {}, 'Aracın yolu'), n.length > 1 || this.arac ? svg('svg', { viewBox: `${mx - b / 2} ${my - b / 2} ${b} ${b}`, role: 'img', 'aria-label': 'Aracın çizeceği yol' },
      svg('path', { class: 'bl-yol', d: 'M' + n.map((q) => `${q.y.toFixed(3)} ${(-q.x).toFixed(3)}`).join('L'), 'stroke-width': 2.2 * k }), svg('circle', { class: 'bl-basla', cx: 0, cy: 0, r: 4 * k }), svg('path', { class: 'bl-arac', d: ok, transform: `translate(${son.y} ${-son.x}) rotate(${(son.a * 180) / Math.PI})` })) : e('p.soluk', {}, 'Hareket bloğu ekleyince yol burada çizilir.'),
      n.length > 1 && e('p.soluk', {}, 'Önünde engel yokmuş gibi çizilir. Araç gerçekte birkaç santim şaşabilir.'));
  }
}
