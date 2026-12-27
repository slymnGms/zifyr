/* Zifyr belgede arama sayfası. Metin aracın belgelerinden aynen gelir (belge.json ← tools/belge_uret.py), bulma işi belge-ara.js'tedir.
   Soru telefondan çıkmaz: adresin # bölümünde durur, araca bile gitmez. */
import { Arama, kodBul } from './belge-ara.js';
const $ = (id) => document.getElementById(id);
function e(ad, oz = {}, ...cocuk) {
  const [t, ...s] = ad.split('.'), n = document.createElement(t); if (s.length) n.classList.add(...s);
  for (const [k, v] of Object.entries(oz)) { if (v == null || v === false) continue; if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v === true ? '' : v); }
  n.append(...cocuk.flat(9).filter((x) => x != null && x !== false)); return n;
}

/* ---------- Belge metni → sayfa. HTML yorumlanmaz: yalnız metin düğümü kurulur. ---------- */
const satirIci = (m) => m.split(/(`[^`]+`|\*\*[^*]+\*\*)/).filter(Boolean).map((p) => (p[0] === '`' && p.length > 2 ? e('code', {}, p.slice(1, -1)) : p.startsWith('**') && p.length > 4 ? e('b', {}, satirIci(p.slice(2, -2))) : p.replace(/(^|\s)\*([^*\s][^*]*)\*/g, '$1$2')));
const hucre = (s) => s.trim().replace(/^\||\|$/g, '').split(/(?<!\\)\|/).map((x) => x.trim().replace(/\\\|/g, '|'));
export function kur(metin) {
  const l = metin.split('\n'), out = []; let i = 0;
  while (i < l.length) {
    const s = l[i];
    if (!s.trim()) { i++; continue; }
    if (s.startsWith('```')) { const b = []; for (i++; i < l.length && !l[i].startsWith('```'); i++) b.push(l[i]); i++; out.push(e('pre', { tabindex: 0 }, b.join('\n'))); continue; }
    if (s.trim().startsWith('|')) {
      const r = []; for (; i < l.length && l[i].trim().startsWith('|'); i++) if (!/^[\s|:-]+$/.test(l[i])) r.push(hucre(l[i]));
      const [b, ...g] = r; if (b) out.push(e('div.tablo', { tabindex: 0 }, e('table', {}, b.some(Boolean) && e('thead', {}, e('tr', {}, b.map((x) => e('th', { scope: 'col' }, satirIci(x))))), e('tbody', {}, g.map((x) => e('tr', {}, x.map((y) => e('td', {}, satirIci(y)))))))));
      continue;
    }
    const m = /^(\s*)([-*]|\d+\.)\s+(.*)/.exec(s);
    if (m) {
      const n = e(/\d/.test(m[2]) ? 'ol' : 'ul', /\d/.test(m[2]) && { start: parseInt(m[2], 10) });
      for (; i < l.length; i++) {
        const k = /^(\s*)(?:[-*]|\d+\.)\s+(.*)/.exec(l[i]);
        if (k) n.append(e(k[1].length > 1 ? 'li.ic2' : 'li', {}, satirIci(k[2]))); else if (/^\s+\S/.test(l[i]) && n.lastChild) n.lastChild.append(' ', ...satirIci(l[i].trim())); else break;
      }
      out.push(n); continue;
    }
    const p = [s.replace(/^>\s?/, '')]; for (i++; i < l.length && l[i].trim() && !/^\s*([-*]\s|\d+\.\s|\||```)/.test(l[i]); i++) p.push(l[i].replace(/^>\s?/, ''));
    out.push(e('p', {}, satirIci(p.join(' '))));
  }
  return out;
}

/* ---------- Veri ---------- */
let A = null, KOD = {}, COZUM = {};
async function yukle() {
  $('kopuk').hidden = true; $('bekle').hidden = !!A;
  const al = async (u) => { const y = await fetch(u); if (y.status === 401 || y.status === 403) throw new Error('yetki'); if (!y.ok) throw new Error(y.status); return y.json(); };
  try {
    const [b, k, c] = await Promise.all([al('/s/belge.json'), al('/api/belge/kod'), al('/s/ariza-cozum.json')]);
    A = new Arama(b); KOD = k.kodlar; COZUM = { ...c.kodlar, ...c[k.kart] }; $('bekle').hidden = true; ciz();
  } catch (h) {
    $('bekle').hidden = true; $('kopuk').hidden = false;
    $('kopuk').replaceChildren(h.message === 'yetki' ? 'Bu sayfa yalnız araç sahibine açık.' : 'Belgeler okunamadı. Araç açık mı, telefon aynı Wi-Fi’de mi?', h.message === 'yetki' ? '' : e('div.sira', {}, e('button.ikincil', { type: 'button', onclick: yukle }, 'Yeniden dene')));
  }
}

/* ---------- Ekran: #q=soru ya da #b=bölüm numarası (bütün belge) ---------- */
const ORNEK = ['U-037 ne demek', 'Pili nasıl çıkarırım', 'Kamera camı nasıl temizlenir', 'Nöbet modu nasıl çalışır'];
const git = (h) => { location.hash = h; };
const sor = (q) => git('q=' + encodeURIComponent(q));
const PIL = /LiPo|XT90|[Pp]il bağlı/;                          // güvenlik bölümünün pile ve güce değen maddeleri; tamamı "Belgenin tamamı"nda
const suz = (m, r) => { const l = m.split('\n').filter((s) => r.test(s)); return l.length > 1 ? l.join('\n') : m; };
const metin = (i, r) => e('div.metinler', { translate: 'no', lang: 'tr' }, kur(r ? suz(A.d.bolum[i][3], r) : A.d.bolum[i][3]));
const yer = (i) => { const [ad, bas] = A.d.belge[A.d.bolum[i][0]]; return e('p.soluk.yer', { translate: 'no', lang: 'tr' }, bas === A.d.bolum[i][2] ? ad : `${bas}, ${ad}`); };
function bolum(i, acik) {
  const m = metin(i), b = e('section.bol', {}, e('h2', { translate: 'no', lang: 'tr' }, A.d.bolum[i][2]), yer(i), m), d = e('div.dugmeler');
  if (!acik && A.d.bolum[i][3].length > 420) {
    m.classList.add('kirp'); m.inert = true;
    d.append(e('button.metin', { type: 'button', onclick: (ev) => { m.classList.remove('kirp'); m.inert = false; ev.currentTarget.remove(); m.tabIndex = -1; m.focus({ preventScroll: true }); } }, 'Devamını göster'));
  }
  d.append(e('button.metin', { type: 'button', onclick: () => git('b=' + i) }, 'Belgenin tamamı')); b.append(d); return b;
}
const DUZEY = { K: 'Sürüşü durdurur ya da kısıtlar', U: 'Uyarı', B: 'Bilgi' };
function kodKart(k) {
  const [ad, d] = KOD[k];
  return e('section.kod', {}, e('code', {}, k), e('h2', {}, ad), e('p.soluk', {}, DUZEY[d]), COZUM[k] && e('ol', {}, COZUM[k].adim.map((x) => e('li', {}, x))));
}
function sonuc(q) {
  const kod = kodBul(q), kodlar = kod ? (KOD[kod] ? [kod] : []) : A.kodAra(q, KOD);
  let l = kod ? A.kodda(kod, 3) : A.ara(q);
  const uy = A.d.uyari, guc = uy != null && !kod && (kodlar.length || l.length) && A.guc(q, l); if (guc) l = l.filter((i) => i !== uy);
  if (!kodlar.length && !l.length && !guc) {
    $('say').textContent = '';
    return [e('h2', {}, kod ? `${kod} diye bir kod yok` : 'Bilmiyorum'), e('p.soluk', {}, kod ? 'Kodu Tanılama’daki Arızalar listesinden bir daha oku.' : 'Aracın belgelerinde bunun yanıtını bulamadım. Daha kısa yaz ya da başka bir sözcük dene.')];
  }
  $('say').textContent = kodlar.length && !l.length && !guc ? 'Aracın arıza tablosundan' : 'Aracın belgelerinden, olduğu gibi';
  return [kodlar.map(kodKart), guc && e('section.guv', { 'aria-label': 'Güç ve pil uyarıları' }, e('h2', { translate: 'no', lang: 'tr' }, A.d.bolum[uy][2]), yer(uy), metin(uy, PIL), e('div.dugmeler', {}, e('button.metin', { type: 'button', onclick: () => git('b=' + uy) }, 'Belgenin tamamı'))), l.map((i, n) => bolum(i, !n && !kodlar.length))];
}
function belge(i) {
  const bi = A.d.bolum[i][0]; let hedef;
  const ic = A.d.bolum.flatMap((b, n) => (b[0] !== bi ? [] : [((x) => { if (n === i) hedef = x; return x; })(e('section.bol', { tabindex: n === i && -1 }, e(`h2.k${b[1]}`, { translate: 'no', lang: 'tr' }, b[2]), metin(n)))]));
  $('yer').replaceChildren(e('p.soluk.yer', { translate: 'no' }, A.d.belge[bi][0]), ...ic); hedef.focus({ preventScroll: true }); hedef.scrollIntoView();
}
function ciz() {
  if (!A) return;
  const h = new URLSearchParams(location.hash.slice(1)), q = (h.get('q') || '').trim(), i = Number(h.get('b')), tam = h.has('b') && !!A.d.bolum[i];
  $('form').hidden = tam; $('say').textContent = ''; $('bas').textContent = tam ? 'Belge' : 'Belgede ara';
  if (tam) return belge(i);
  $('soru').value = q; scrollTo(0, 0);
  $('yer').replaceChildren(...(q ? sonuc(q) : [e('p.soluk', {}, 'Yanıtlar aracın kendi belgelerinden gelir. İnternet gerekmez.'), e('div.ornek', { translate: 'no', lang: 'tr' }, ORNEK.map((o) => e('button', { type: 'button', onclick: (ev) => sor(ev.currentTarget.textContent) }, o)))]).flat(9).filter(Boolean));
}
$('form').onsubmit = (ev) => { ev.preventDefault(); const q = $('soru').value.trim(); $('soru').blur(); if (q === (new URLSearchParams(location.hash.slice(1)).get('q') || '')) ciz(); else sor(q); };
$('geri').onclick = (ev) => { if (location.hash.length > 1 && history.length > 1) { ev.preventDefault(); history.back(); } };
addEventListener('hashchange', ciz);
$('soru').addEventListener('search', () => { if (!$('soru').value) git(''); });      // kutu silinince örnekler döner
yukle();
