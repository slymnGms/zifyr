/* Zifyr Tanı ekranı (../../tani.md): katmanlar, 3B araç, parça ayrıntısı, zaman çizgisi. Araca giden tek komut STOP'tur; başka hiçbir düğme araca bir şey yollamaz.
   Kipler: Canlı (/ws/tani) · Kayıt (kara kutu ya da örnek kayıt) · Karşılaştır (o an açık kaynağın yanına modelin beklediği). Araç yoksa örnek kayıtla açılır. */
import { GRUPLAR, KATMAN, PARCALAR, PARCA, DURUM_YAZI, anaOlcum, aralikYaz, birim, deger, durum, enKotu, katmanOzeti, parcaDurumu, sayiYaz, yaz } from './tani-parca.js';
import { fark } from './tani-model.js';
import { Canli, Tampon, kayitAc, kayitListesi, ornekAc } from './tani-veri.js';

const $ = (id) => document.getElementById(id), kok = document.documentElement, soru = new URLSearchParams(location.search);
const DEMO = kok.hasAttribute('data-demo') || soru.has('demo'), AZ = matchMedia('(prefers-reduced-motion: reduce)');
if (soru.has('uygulama')) kok.classList.add('uygulama');
const e = (ad, oz = {}, ...ic) => { const n = document.createElement(ad); for (const [k, v] of Object.entries(oz)) { if (v == null || v === false) continue; if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else if (k === 'class') n.className = v; else if (k === 'style') n.style.cssText = v; else n.setAttribute(k, v === true ? '' : v); } n.append(...ic.flat(3).filter((x) => x != null && x !== false)); return n; };
const simge = (yol, b = 24) => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); for (const [k, v] of Object.entries({ viewBox: '0 0 24 24', width: b, height: b, fill: 'none', stroke: 'currentColor', 'stroke-width': 1.7, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': true })) s.setAttribute(k, v); const p = document.createElementNS(s.namespaceURI, 'path'); p.setAttribute('d', yol); s.append(p); return s; };
const yazi = (n, t) => { if (n.textContent !== t) n.textContent = t; }, saat = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
const RENK = { yazi: '#eef1f5', soluk: '#7d8590', cizgi: '#2f353d', bant: '#14181c', uyari: '#ff8a80', isik: '#ff3b2f' };

/* ---------- Durum ---------- */
const D = { kip: DEMO ? 'kayit' : 'canli', hal: DEMO ? 'yok' : 'baglaniyor', selam: null, kare: null, kayit: null, kayitAd: '', liste: null, an: 0, oynuyor: false, hiz: 1, secili: null, ust: null, olcum: {}, acik: new Set(['park', 'guc']), sira: ['park', 'guc'], suz: '', kodlar: null, suzgec: null };
try { const k = JSON.parse(localStorage.getItem('zifyr-tani-katman')); if (Array.isArray(k)) { D.sira = k.filter((x) => KATMAN[x]); D.acik = new Set(D.sira); } } catch { /* saklama kapalı */ }
const tampon = new Tampon(); let canli = null, sahne = null, haberZ = 0;
const kaynakKayit = () => (D.kip === 'kayit' || !canli || D.hal !== 'acik') && D.kayit, karsi = () => D.kip === 'karsi';
const kare = () => D.kare || { o: {}, dtc: [], b: null }, seri = (k) => (kaynakKayit() ? D.kayit.seri(k, D.an) : tampon.seri(k));
function haber(t) { yazi($('haber'), t); clearTimeout(haberZ); haberZ = setTimeout(() => yazi($('haber'), ''), 4500); }

/* ---------- STOP: tek komut ---------- */
$('dur').addEventListener('click', async () => {
  if (!canli) { const o = D.oynuyor; D.oynuyor = false; if (o) ciz(true); haber(o ? 'Araçta bu düğme motoru durdurur. Burada bağlı araç yok, örnek kayıt duraklatıldı.' : 'Araçta bu düğme motoru durdurur. Burada bağlı araç yok.'); return; }      // bağlantı kopuk görünse de istek gönderilir
  try { await canli.dur(); $('dur').classList.add('tamam'); setTimeout(() => $('dur').classList.remove('tamam'), 900); haber('Motor durduruldu.'); } catch { haber('STOP araca ulaşmadı. Bir daha bas ya da kumandadan durdur.'); }
});

/* ---------- Kipler ---------- */
const KIPLER = [['canli', 'Canlı'], ['kayit', 'Kayıt'], ['karsi', 'Karşılaştır']];
$('kip').append(...KIPLER.map(([id, ad]) => e('button', { type: 'button', role: 'tab', id: 'kip-' + id, 'data-text': ad, onclick: () => kipSec(id) }, e('span', {}, ad))));
$('kip').addEventListener('keydown', (x) => { const y = { ArrowRight: 1, ArrowLeft: -1 }[x.key]; if (!y) return; const i = (KIPLER.findIndex(([k]) => k === D.kip) + y + 3) % 3; kipSec(KIPLER[i][0]); $('kip-' + KIPLER[i][0]).focus(); });
async function kipSec(k) {
  D.kip = k; D.oynuyor = false; if (k === 'canli') { D.kare = D.hal === 'acik' ? tampon.L.at(-1) || null : null; }
  if (k === 'karsi') { ['teker', 'ivme'].forEach((x) => !D.acik.size && katmanAc(x, true)); }
  if ((k === 'kayit' || (k === 'karsi' && D.hal !== 'acik')) && !D.kayit) { if (DEMO || D.hal !== 'acik') await ornek(); else await listeAl(); }
  if (kaynakKayit()) git(D.an || D.kayit.bas); yenile();
}
async function ornek() { try { D.kayit = await ornekAc(); D.selam = D.selam || D.kayit.d.selam; D.kayitSelam = D.kayit.d.selam; D.kayitAd = 'Örnek kayıt'; D.an = D.kayit.bas; if (!AZ.matches) D.oynuyor = true; git(D.an); } catch { D.kayitHata = true; } }
async function listeAl() { D.liste = null; try { const r = await kayitListesi(); D.liste = r.kayitlar || []; } catch { D.liste = 'hata'; } yenile(); }
async function kayitSec(k) { D.yukleniyor = k.id; yenile(); try { D.kayit = await kayitAc(k.id, D.selam?.kodlar); D.kayitSelam = D.selam; D.kayitAd = k.ad || k.id; D.an = D.kayit.bas; git(D.an); } catch { haber('Bu kayıt açılamadı. Dosya eksik olabilir, başka bir kayıt seç.'); } D.yukleniyor = null; yenile(); }
function git(t) { const K = D.kayit; if (!K) return; D.an = Math.max(K.bas, Math.min(K.bas + K.sure, t)); D.kare = K.kare(D.an); }

function halYaz() {
  const h = $('hal'), benz = 'Veri benzetimden geliyor', k = kaynakKayit(); let t, uy = false;
  if (k) t = [e('b', {}, D.kayitAd), D.kayit.d || D.kayitSelam?.sim ? '. Benzetimde kaydedildi, gerçek ölçüm değil' : '']; else if (D.kip === 'kayit') t = ['Kayıt seçilmedi'];
  else if (D.hal === 'acik') t = D.selam?.sim ? [e('b', {}, benz), ', gerçek ölçüm değil'] : [e('b', {}, 'Araca bağlı'), D.kare ? `, sn’de ${D.selam?.hz || 10} ölçüm` : ''];
  else { uy = !DEMO && D.hal !== 'baglaniyor'; t = [{ baglaniyor: 'Araca bağlanıyor…', kopuk: 'Bağlantı koptu, yeniden deneniyor', yetki: 'Bu ekran yalnız araç sahibine açık', hata: 'Araç bu veriyi okuyamadı', yok: 'Araç bağlı değil' }[D.hal] || '']; }
  const im = t.map((x) => x.textContent ?? x).join('') + uy; if (h.dataset.im !== im) { h.dataset.im = im; h.classList.toggle('uy', uy); h.replaceChildren(...t); }
}

/* ---------- Katman listesi ---------- */
const kDugme = {};
$('katman').append(...GRUPLAR.map(([ad, L]) => e('div', { role: 'group', 'aria-label': ad }, e('h2', {}, ad), L.map((k) => (kDugme[k] = e('button', { type: 'button', 'aria-pressed': 'false', onclick: () => katmanAc(k) }, e('i'), e('span', {}, KATMAN[k], e('small'))))))));
function katmanAc(k, zorla) {
  const ac = zorla ?? !D.acik.has(k); D.sira = D.sira.filter((x) => x !== k); if (ac) { D.acik.add(k); D.sira.unshift(k); } else D.acik.delete(k);
  if (ac || (D.secili && !PARCA[D.secili].katman.some((x) => D.acik.has(x)))) D.secili = null;
  try { localStorage.setItem('zifyr-tani-katman', JSON.stringify(D.sira)); } catch { /* saklama kapalı */ } sahne?.sectir(D.secili); sahne?.katmanYaz(new Set(D.acik)); canIste(); yanKur(); ciz(); if (ac) $('yan').scrollTop = 0;
}
const canIste = () => canli?.canIste(D.acik.has('can'), D.suz === '' ? null : Number(D.suz) & 0x7f8);

/* ---------- Seçim: 3B, etiket, satır ve grafik aynı parçayı gösterir ---------- */
function sec(id) { D.secili = id && D.secili !== id ? id : null; if (D.secili && !PARCA[id].katman.some((k) => D.acik.has(k))) { D.acik.add(PARCA[id].katman[0]); D.sira.unshift(PARCA[id].katman[0]); sahne?.katmanYaz(new Set(D.acik)); canIste(); } sahne?.sectir(D.secili); yanKur(); ciz(); $('yan').scrollTop = 0; }
function ustunde(id) { if (D.ust === id) return; D.ust = id; sahne?.uste(id); document.querySelectorAll('.sat[data-p]').forEach((s) => s.classList.toggle('ust', s.dataset.p === id)); }
/* Aracın üstüne sığmayan ölçümler: listede ilk gizli satıra gider */
function listeye(id) { if (D.secili) sec(null); const s = document.querySelector(`.sat[data-p="${id}"]`) || $('yan'); s.scrollIntoView({ block: 'start', behavior: AZ.matches ? 'auto' : 'smooth' }); s.focus({ preventScroll: true }); }
document.addEventListener('keydown', (x) => { if (x.key === 'Escape' && D.secili) { sec(null); sahne?.tuval.focus(); } });

/* ---------- Grafik ---------- */
function tuval(c) { const w = c.clientWidth, h = c.clientHeight, k = Math.min(2, devicePixelRatio || 1); if (!w) return null; if (c.width !== Math.round(w * k) || c.height !== Math.round(h * k)) { c.width = Math.round(w * k); c.height = Math.round(h * k); } const x = c.getContext('2d'); x.setTransform(k, 0, 0, k, 0, 0); x.clearRect(0, 0, w, h); return [x, w, h]; }
function sinir(m, S, bek, buyuk) {
  const c = m.carp || 1, V = []; for (const [, a, b] of S) { if (a !== null) V.push(a * c); if (bek && b !== null) V.push(b * c); } if (!V.length) return null;
  let a = Math.min(...V), b = Math.max(...V); if (buyuk && m.nor) for (const x of m.nor) if (x !== null && Math.abs(x * c - (a + b) / 2) < Math.max(b - a, Math.abs(b) * 0.4, 1) * 1.5) { a = Math.min(a, x * c); b = Math.max(b, x * c); }
  const enAz = m.b === 'V' ? 0.4 : m.b === 'g' ? 0.2 : m.b === '°C' ? 4 : m.b === 'cm' ? 10 : 1; if (b - a < enAz) { const o = (a + b) / 2; a = o - enAz / 2; b = o + enAz / 2; } const p = (b - a) * 0.08; return [a - p, b + p];
}
/* Grafiğin gösterdiği süre: en çok 60 sn, veri daha kısaysa (en az 10 sn) o kadar */
const sure = (S) => (S.length ? Math.max(10, Math.min(60, S.at(-1)[0] - S[0][0])) : 60);
function grafik(cv, m, S, { buyuk = false, bek = false, im = null } = {}) {
  const T = tuval(cv); if (!T) return; const [x, w, h] = T, R = sinir(m, S, bek, buyuk), c = m.carp || 1, sag = buyuk ? 42 : 0, alt = buyuk ? 4 : 2, son = S.length ? S.at(-1)[0] : 0, pen = sure(S), X = (t) => (1 - (son - t) / pen) * (w - sag), Y = (v) => alt + (1 - (v - R[0]) / (R[1] - R[0])) * (h - 2 * alt);
  if (!R) { x.fillStyle = RENK.cizgi; x.fillRect(0, h / 2, w - sag, 1); return; }
  if (buyuk) {
    const n = m.nor; if (n) { const a = n[1] === null ? 0 : Math.max(0, Y(n[1] * c)), b = n[0] === null ? h : Math.min(h, Y(n[0] * c)); if (b > a) { x.fillStyle = RENK.bant; x.fillRect(0, a, w - sag, b - a); } for (const q of n) if (q !== null && Y(q * c) > 0 && Y(q * c) < h) { x.fillStyle = RENK.soluk; x.fillRect(0, Math.round(Y(q * c)), w - sag, 1); } }
    x.font = `13px ${getComputedStyle(document.body).fontFamily}`; x.fillStyle = '#a0a7b1'; x.textAlign = 'right'; const nn = R[1] - R[0] < 1.2 ? 2 : R[1] - R[0] < 12 ? 1 : 0; x.textBaseline = 'top'; x.fillText(sayiYaz(R[1], nn), w, 1); x.textBaseline = 'bottom'; x.fillText(sayiYaz(R[0], nn), w, h);
  }
  const hat = (j, renk, kal, kesik) => { x.beginPath(); let k = false, ot = 0; for (const s of S) { const v = s[j]; if (v === null || s[0] - ot > 1.5) k = false; if (v !== null) { const a = X(s[0]), b = Y(v * c); if (k) x.lineTo(a, b); else x.moveTo(a, b); k = true; } ot = s[0]; } x.strokeStyle = renk; x.lineWidth = kal; x.lineJoin = 'round'; x.setLineDash(kesik || []); x.stroke(); x.setLineDash([]); };
  if (bek) hat(2, RENK.soluk, 1.5, [5, 4]); hat(1, RENK.yazi, buyuk ? 2 : 1.4);
  if (im !== null && buyuk) { const t = son - (1 - im / (w - sag)) * pen, q = S.reduce((a, s) => (s[1] !== null && Math.abs(s[0] - t) < Math.abs((a?.[0] ?? 1e9) - t) ? s : a), null); if (q) { x.fillStyle = RENK.soluk; x.fillRect(X(q[0]), 0, 1, h); x.fillStyle = RENK.yazi; x.beginPath(); x.arc(X(q[0]), Y(q[1] * c), 4, 0, 7); x.fill(); return q; } }
  else if (buyuk && S.length && S.at(-1)[1] !== null) { x.fillStyle = RENK.isik; x.beginPath(); x.arc(w - sag, Y(S.at(-1)[1] * c), 4, 0, 7); x.fill(); }
  return null;
}

/* ---------- Yan sütun ---------- */
let CIZ = [];                                            // her karede tazelenen işler; panel kurulunca sıfırlanır
const ekle = (f) => { CIZ.push(f); };
function satir(p, m) {
  const c = e('canvas', { 'aria-hidden': 'true' }), ad = p.olcum.length > 1 && anaOlcum(p, p.katman[0]) !== m && m.b !== '°C' ? m.ad : null, s = e('button', { type: 'button', class: 'sat', 'data-p': p.id, onclick: () => { D.olcum[p.id] = m.k; sec(p.id); }, onfocus: () => ustunde(p.id), onblur: () => ustunde(null), onpointerenter: (x) => x.pointerType === 'mouse' && ustunde(p.id), onpointerleave: () => ustunde(null) }, e('span', {}, p.ad, ad && e('small', {}, ad)), e('b'), c);
  ekle((o, yavas) => { const y = yaz(m, o, D.selam), b = s.children[1]; b.className = y.yok ? 'yok' : ''; yazi(b, y.yok || birim(y)); s.dataset.d = durum(m, o); c.hidden = !!y.yok || m.yazi === true; if (yavas && !c.hidden) grafik(c, m, seri(m.k)); }); return s;
}
/* Kamera görüntüleri: akış değil, seyrek tek kare (/tani/kamera/<yan>.jpg). Aynı anda en çok iki istek gider, STOP’a her zaman boş bağlantı kalır */
let KAM = []; const kamSon = {}, kamYolda = {}, KAM_ARA = 1000, KAM_TEK = 500, KAM_ESKI = 4000, KAM_YAZI = { 404: 'Takılı değil', 423: 'Gizlilik açık, kameralar kapalı', 503: 'Görüntü gelmiyor' };
const kamVar = (p) => !DEMO && p.id.startsWith('kamera.'), kamCanli = () => canli && D.hal === 'acik' && !kaynakKayit() && D.kip !== 'kayit';
function kamResim(p) {
  const im = e('img', { alt: `${p.ad}: canlı görüntü`, draggable: 'false' }), y = e('span'), n = e('span', { class: 'goruntu' }, im, y), k = { id: p.id.slice(7), im, y }; KAM.push(k); kamGoster(k); return n;
}
function kamGoster(k) {
  const s = kamSon[k.id], var_ = !!s?.url && performance.now() - s.t < KAM_ESKI; if (var_ && k.im.getAttribute('src') !== s.url) k.im.src = s.url;
  k.im.hidden = !var_; yazi(k.y, var_ ? '' : s?.durum && (s.durum !== 503 || s.bos > 3) ? KAM_YAZI[s.durum] || KAM_YAZI[503] : 'Görüntü bekleniyor');
}
async function kamAl(id) {
  const s = kamSon[id] ||= {}, eski = s.url;
  try { const r = await fetch(`/tani/kamera/${id}.jpg`, { cache: 'no-store', signal: AbortSignal.timeout(4000) }); if (r.ok) { s.url = URL.createObjectURL(await r.blob()); s.t = performance.now(); s.durum = s.bos = 0; } else { s.durum = r.status; if (r.status !== 503) s.t = -1e9; } } catch { s.durum = 503; }
  if (s.durum === 503) s.bos = (s.bos || 0) + 1;      // yan kamera ilk bakışta açılır: birkaç boş yanıt arıza değildir
  for (const k of KAM) if (k.id === id) kamGoster(k); if (eski && s.url !== eski) URL.revokeObjectURL(eski);
}
setInterval(() => {
  KAM.forEach(kamGoster); if (!KAM.length || document.hidden || !kamCanli()) return; const t = performance.now(), ara = KAM.length === 1 ? KAM_TEK : KAM_ARA;
  for (const { id } of [...KAM].sort((a, b) => (kamSon[a.id]?.ist || 0) - (kamSon[b.id]?.ist || 0))) { const h = id === 'sol' || id === 'sag' ? 'yan' : 'orta', s = kamSon[id] ||= {}; if (kamYolda[h] || t - (s.ist ?? -1e9) < ara) continue; s.ist = t; kamYolda[h] = true; kamAl(id).finally(() => { kamYolda[h] = false; }); }
}, 100);
const kamKutu = (p) => e('button', { type: 'button', class: 'sat', 'data-kam': true, 'data-p': p.id, onclick: () => sec(p.id), onfocus: () => ustunde(p.id), onblur: () => ustunde(null), onpointerenter: (x) => x.pointerType === 'mouse' && ustunde(p.id), onpointerleave: () => ustunde(null) }, kamResim(p), e('span', {}, p.ad));
const arizaCiz = (d) => { const c = D.kodlar?.kodlar?.[d.code]; return e('div', { class: 'kod' }, e('p', {}, e('code', {}, d.code), d.text || D.selam?.kodlar?.[d.code]?.[0] || ''), c && e('ol', {}, c.adim.map((a) => e('li', {}, a)))); };
const bakimda = (yol, ad) => (DEMO || kok.classList.contains('uygulama') ? null : e('a', { class: 'metin', href: yol }, ad));

const BOLUM = {
  kamera: () => { const L = P('kamera'); return kamCanli() ? [e('div', { class: 'kameralar' }, L.filter(kamVar).map(kamKutu)), e('p', { class: 'soluk kucuk' }, 'Aracı yormamak için saniyede bir kare gelir. Birine dokununca yalnız o kamera, iki kat sık.'), L.filter((p) => !kamVar(p)).map((p) => satir(p, anaOlcum(p, 'kamera')))] : [e('p', { class: 'soluk kucuk' }, 'Kayıtta kamera görüntüsü yok. Görüntü, araca bağlıyken Canlı’da çıkar.'), L.map((p) => satir(p, anaOlcum(p, 'kamera')))]; },
  park: () => { const k = e('div'); import('./surus-ufuk.js').then(({ ufukKur }) => ufukKur(k, () => ['F1', 'F2', 'F3', 'F4', 'SFL', 'SRL', 'SRR', 'SFR', 'R1', 'R2', 'R3', 'R4'].map((id) => ({ ad: PARCA['park.' + id].ad, st: kare().o['park_st.' + id], uz: kare().o['park.' + id] })))); return [k, P('park').map((p) => satir(p, p.olcum[0]))]; },
  can: () => canBolumu(),
  ariza: () => { const k = e('div'); let im = null; ekle(() => { const L = kare().dtc || [], y = L.map((d) => d.code).join() + !!D.kodlar; if (y === im) return; im = y; k.replaceChildren(...(L.length ? L.map(arizaCiz) : [e('p', { class: 'soluk kucuk' }, 'Kayıtlı arıza yok. Bir sensör susar ya da bir değer sınırı aşarsa kodu ve ne yapacağın burada çıkar.')])); }); return [k, bakimda('/teshis', 'Araç sağlığını aç')]; },
};
const P = (k) => PARCALAR.filter((p) => p.katman.includes(k));
const bolum = (k) => e('section', {}, e('h2', {}, KATMAN[k]), e('div', { style: 'height:8px' }), BOLUM[k] ? BOLUM[k]() : P(k).map((p) => satir(p, anaOlcum(p, k))));

const HATLAR = { F: 'Ön kart', M: 'Ana kart', R: 'Arka kart' };
function canBolumu() {
  const dugum = e('tbody'), satirlar = e('tbody'), akis = e('div', { class: 'akis', tabindex: 0, role: 'log', 'aria-live': 'off', 'aria-label': 'Ham mesaj akışı' }), suz = e('select', { id: 'suz', onchange: () => { D.suz = suz.value; akis.textContent = ''; canIste(); } }, e('option', { value: '' }, 'Bütün mesajlar')), dn = e('button', { type: 'button', class: 'metin', 'aria-pressed': 'false', onclick: () => { don = !don; dn.setAttribute('aria-pressed', don); yazi(dn, don ? 'Akışı sürdür' : 'Akışı durdur'); } }, 'Akışı durdur');
  let don = false, sonNo = -1, ids = '', L = [];
  ekle((o, yavas) => {
    const c = kare().can; if (!c) { if (!dugum.firstChild) dugum.append(e('tr', {}, e('td', { colspan: 4, class: 'soluk' }, kaynakKayit() ? 'Bu kayıtta CAN mesajı yok' : 'Mesaj bekleniyor'))); return; }
    if (yavas) {
      dugum.replaceChildren(...c.dugum.map((d) => e('tr', {}, e('td', {}, HATLAR[d.id] || d.id), e('td', { class: 's' + (d.kayip > 1 ? ' uy' : '') }, d.takili === false ? 'takılı değil' : d.kayip == null ? 'ölçülüyor' : '%' + sayiYaz(d.kayip, 1)), e('td', { class: 's' }, d.hata == null ? '' : String(d.hata)), e('td', { class: 's' }, d.yas == null ? 'ses yok' : sayiYaz(d.yas) + ' ms'))));
      const y = c.satir.map((s) => s.id).join(); if (y !== ids && D.suz === '') { ids = y; const v = suz.value; suz.replaceChildren(e('option', { value: '' }, 'Bütün mesajlar'), ...c.satir.map((s) => e('option', { value: s.id }, `0x${s.id.toString(16).toUpperCase()} ${s.anlam}`))); suz.value = v; }
      const S = D.suz === '' ? c.satir : c.satir.filter((s) => String(s.id) === D.suz);
      satirlar.replaceChildren(...S.map((s) => e('tr', { class: s.yas > 2000 ? 'eski' : null }, e('td', {}, e('span', {}, s.anlam), e('small', {}, s.deger || (s.giden ? 'Pi yolluyor' : 'Karttan geliyor'))), e('td', { class: 's' }, e('code', {}, '0x' + s.id.toString(16).toUpperCase())), e('td', { class: 's' }, sayiYaz(s.hz, s.hz < 10 ? 1 : 0)))));
    }
    if (don || !c.ham?.length || c.no === sonNo) return; sonNo = c.no; const H = c.ham.filter((h) => D.suz === '' || h[1] === Number(D.suz)); L = [...L, ...H.map(([, id, giden, hex]) => `${giden ? '→' : '←'} ${id.toString(16).toUpperCase().padStart(3, '0')}  ${hex}`)].slice(-60);
    const dipte = akis.scrollHeight - akis.scrollTop - akis.clientHeight < 30; akis.textContent = L.join('\n'); if (dipte) akis.scrollTop = akis.scrollHeight;
  });
  if (D.suz !== '') queueMicrotask(() => { suz.append(e('option', { value: D.suz }, '0x' + Number(D.suz).toString(16).toUpperCase())); suz.value = D.suz; });
  return [e('table', { class: 'tablo' }, e('thead', {}, e('tr', {}, e('th', { scope: 'col' }, 'Kart'), e('th', { scope: 'col', class: 's' }, 'Kayıp'), e('th', { scope: 'col', class: 's' }, 'Hata'), e('th', { scope: 'col', class: 's' }, 'Son ses'))), dugum),
    satir(PARCA.hat, PARCA.hat.olcum[0]), e('h3', {}, 'Mesajlar'), e('label', { class: 'suz' }, 'Süz', suz), e('table', { class: 'tablo' }, e('thead', {}, e('tr', {}, e('th', { scope: 'col' }, 'Mesaj'), e('th', { scope: 'col', class: 's' }, 'Kimlik'), e('th', { scope: 'col', class: 's' }, 'Sn’de'))), satirlar), e('h3', {}, 'Ham akış'), akis, dn];
}

/* Parçanın ayrıntısı */
function parcaBolumu(p) {
  const M = p.olcum, m = M.find((x) => x.k === D.olcum[p.id]) || M[0], b = e('b'), bi = e('span'), hl = e('p', { class: 'kucuk' }), cv = e('canvas', { role: 'img' }), im = e('span'), once = e('span'), bek = m.k in ({ hiz: 1, 'imu.gz': 1, 'imu.ax': 1, 'imu.ay': 1, 'pil.a': 1 }) || /^(park|kart\..\.c)/.test(m.k), kt = e('div'), dl = e('dl', { class: 'ikili' }), bdd = e('dd'), fdd = e('dd'), a = aralikYaz(m); let ix = null, kIm = null;
  cv.addEventListener('pointermove', (x) => { ix = x.offsetX; ciz(true); }); cv.addEventListener('pointerleave', () => { ix = null; ciz(true); });
  cv.addEventListener('click', (x) => { if (!kaynakKayit()) return; const s = seri(m.k), t = s.at(-1)?.[0] - (1 - x.offsetX / (cv.clientWidth - 42)) * sure(s); D.oynuyor = false; git(t); yenile(); });
  dl.append(...[a && [e('dt', {}, 'Normal'), e('dd', {}, a)], karsi() && [e('dt', {}, 'Beklenen'), bdd, e('dt', {}, 'Fark'), fdd]].filter(Boolean).flat());
  const gr = e('div', { class: 'graf' }, cv, e('p', {}, once, im, e('span', {}, kaynakKayit() ? 'seçili an' : 'şimdi')));
  ekle((o, yavas) => {
    const y = yaz(m, o, D.selam), d = durum(m, o); b.className = y.yok ? 'yok' : ''; b.parentNode.dataset.d = d; yazi(b, y.yok ? y.yok.charAt(0).toLocaleUpperCase('tr') + y.yok.slice(1) : y.b === '%' ? birim(y) : y.b === '°' ? y.v + '°' : y.v); yazi(bi, y.yok || y.b === '%' || y.b === '°' ? '' : y.b);
    yazi(hl, d === 'yok' || (y.yok && d === 'iyi') ? '' : [DURUM_YAZI[d], m.hesap && 'Işık karesinden hesaplanır, ölçülmez'].filter(Boolean).join('. ')); hl.className = 'kucuk ' + (d === 'uyari' || d === 'kritik' ? 'uy' : 'soluk');
    const S = m.yazi ? [] : seri(m.k), var_ = S.some((s) => s[1] !== null); gr.hidden = !var_; if (yavas && var_) { yazi(once, `${Math.round(sure(S))} sn önce`); const q = grafik(cv, m, S, { buyuk: true, bek: karsi() && bek, im: ix }); yazi(im, q ? `${sayiYaz(q[1] * (m.carp || 1), m.n, m.isaret)} ${m.b}`.trim() : ''); cv.setAttribute('aria-label', `${m.ad}, son ${Math.round(sure(S))} saniye`); }
    if (karsi()) { const B = kare().b?.[m.k], f = fark(m.k, deger(m, o), B, (o.hiz || 0) / 3.6); yazi(bdd, typeof B === 'number' ? birim({ v: sayiYaz(B * (m.carp || 1), m.n, m.isaret), b: m.b }) : bek ? 'hesaplanmıyor' : 'modelde yok'); yazi(fdd, f ? birim({ v: sayiYaz(f.f * (m.carp || 1), m.n, true), b: m.b }) + (f.buyuk ? ', olağandan büyük' : ', olağan') : 'yok'); fdd.className = f?.buyuk ? 'uy' : ''; }
    const L = (kare().dtc || []).filter((x) => p.kod.includes(x.code)), ki = L.map((x) => x.code).join() + !!D.kodlar; if (ki !== kIm) { kIm = ki; kt.replaceChildren(e('h3', {}, 'Arıza'), ...(L.length ? L.map(arizaCiz) : [e('p', { class: 'soluk kucuk' }, 'Bu parçada arıza kodu yok.')])); }
  });
  const resim = kamVar(p) && kamCanli();
  return [e('div', { class: 'bas' }, e('div', {}, e('h2', {}, p.ad), e('p', { class: 'yer' }, e('span', {}, p.kart), e('span', {}, /^[A-Z0-9]/.test(p.soket) ? e('code', {}, p.soket) : p.soket))), e('button', { type: 'button', 'aria-label': 'Ayrıntıyı kapat', onclick: () => sec(null) }, simge('M6 6L18 18M18 6L6 18'))),
    M.length > 1 && e('div', { class: 'sec-olcum', role: 'group', 'aria-label': 'Ölçüm' }, M.map((x) => e('button', { type: 'button', 'aria-pressed': String(x === m), onclick: () => { D.olcum[p.id] = x.k; yanKur(); ciz(true); } }, x.ad))),
    e('div', { class: 'buyuk', hidden: resim }, b, bi), resim ? kamResim(p) : hl, gr, dl, kt, bakimda('/bakim', 'Bakım kaydını aç')];
}

/* Karşılaştır: ölçülen ile beklenen yan yana */
const KIYAS = [['teker', 'hiz'], ['ivme', 'imu.gz'], ['ivme', 'imu.ax'], ['ivme', 'imu.ay'], ['guc', 'pil.a']].map(([p, k]) => [PARCA[p], PARCA[p].olcum.find((m) => m.k === k)]);
function kiyasBolumu() {
  const buyukler = e('p', { class: 'kucuk', role: 'status' }), sat = KIYAS.map(([p, m]) => {
    const c = e('canvas', { 'aria-hidden': 'true', style: 'height:44px' }), b = e('b'), alt = e('small'), s = e('button', { type: 'button', class: 'sat', 'data-p': p.id, onclick: () => { D.olcum[p.id] = m.k; sec(p.id); }, onpointerenter: (x) => x.pointerType === 'mouse' && ustunde(p.id), onpointerleave: () => ustunde(null) }, e('span', {}, m.ad, alt), b, c);
    ekle((o, yavas) => { const B = kare().b?.[m.k], v = deger(m, o), f = fark(m.k, v, B), y = yaz(m, o, D.selam); b.className = y.yok ? 'yok' : ''; yazi(b, y.yok || birim(y)); yazi(alt, typeof B === 'number' ? `Beklenen ${birim({ v: sayiYaz(B, m.n, m.isaret), b: m.b })}` : 'Beklenen yok'); s.dataset.d = f?.buyuk ? 'uyari' : 'iyi'; if (yavas) grafik(c, m, seri(m.k), { bek: true }); }); return s; });
  ekle((o) => { const B = kare().b || {}, L = KIYAS.filter(([, m]) => fark(m.k, deger(m, o), B[m.k])?.buyuk).map(([, m]) => m.ad.toLocaleLowerCase('tr')), n = P('park').filter((p) => fark(p.id, o[p.id], B[p.id], (o.hiz || 0) / 3.6)?.buyuk).length; if (n) L.push(`${n} park sensörü`); yazi(buyukler, L.length ? `Modelden ayrılan: ${L.join(', ')}` : 'Ölçümler modelin beklediği gibi.'); buyukler.className = 'kucuk ' + (L.length ? 'uy' : 'soluk'); });
  return e('section', {}, e('h2', {}, 'Ölçülen ve beklenen'), buyukler, e('div', { style: 'height:10px' }), sat, e('p', { class: 'soluk kucuk', style: 'margin-top:12px' }, 'Kesik çizgi, aynı gaz ve direksiyonla benzetim modelinin beklediğidir. Modelin değerleri tahmindir; gerçek araçta ölçüldükçe düzelir.'));
}

function kayitBolumu() {
  if (D.liste === null) return e('section', { 'aria-busy': 'true' }, e('h2', {}, 'Kayıtlar'), e('p', { class: 'soluk' }, 'Kara kutu okunuyor…'));
  if (D.liste === 'hata') return e('section', {}, e('h2', {}, 'Kayıtlar okunamadı'), e('p', { class: 'soluk' }, 'Araç kara kutuyu vermedi.'), e('button', { type: 'button', class: 'dugme', style: 'margin-top:12px', onclick: listeAl }, 'Yeniden dene'));
  return e('section', {}, e('h2', {}, 'Kayıtlar'), e('p', { class: 'soluk kucuk' }, D.liste.length ? 'Birini seç; araç o andaki hâlini gösterir.' : 'Kara kutuda henüz kayıt yok. Araç sürülünce kendiliğinden kaydeder.'), e('div', { style: 'height:10px' }),
    D.liste.map((k) => e('button', { type: 'button', class: 'sat', disabled: D.yukleniyor === k.id, onclick: () => kayitSec(k) }, e('span', {}, k.ad || k.id, e('small', {}, [k.zaman && new Date(k.zaman * (k.zaman < 1e12 ? 1000 : 1)).toLocaleString('tr-TR', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' }), k.kodlar?.length ? `${k.kodlar.length} kod` : null].filter(Boolean).join(' · '))), e('b', { class: 'yok' }, D.yukleniyor === k.id ? 'Açılıyor…' : k.sure ? saat(k.sure) : ''))),
    e('button', { type: 'button', class: 'metin', onclick: async () => { await ornek(); yenile(); } }, 'Örnek kaydı aç'));
}
function yanKur() {
  CIZ = []; KAM = []; const y = $('yan'), p = D.secili && PARCA[D.secili]; let ic;
  if (D.kip === 'kayit' && !D.kayit) ic = kayitBolumu(); else if (p) ic = parcaBolumu(p);
  else ic = [karsi() && kiyasBolumu(), D.sira.filter((k) => D.acik.has(k)).map(bolum), !D.acik.size && !karsi() && e('section', {}, e('h2', {}, 'Bir katman aç'), e('p', { class: 'soluk' }, 'Listeden seçtiğin ölçümler aracın üstünde, ölçüldükleri yerde belirir. Bir parçaya dokununca ayrıntısı burada açılır.'))];
  y.replaceChildren(...[ic].flat(3).filter(Boolean));
}

/* ---------- Zaman çizgisi ---------- */
let zKur = null;
function zamanKur() {
  const z = $('zaman'), K = kaynakKayit() && D.kip !== 'canli' ? D.kayit : null; z.hidden = !K; if (!K || zKur === K) return; zKur = K;
  const oy = e('button', { type: 'button', class: 'oynat', onclick: () => { if (!D.oynuyor && D.an >= K.bas + K.sure - 0.05) git(K.bas); D.oynuyor = !D.oynuyor; ciz(true); } }), an = e('span', { class: 'an' }), cv = e('canvas', { 'aria-hidden': 'true' }), g = e('input', { type: 'range', min: 0, max: K.sure.toFixed(2), step: 0.05, 'aria-label': 'Kayıttaki an', oninput: () => { D.oynuyor = false; git(K.bas + Number(g.value)); ciz(true); } });
  const bas = DEMO || K.d ? null : e('button', { type: 'button', class: 'metin', onclick: () => { D.kayit = null; D.oynuyor = false; D.kip = 'kayit'; listeAl(); yenile(); } }, 'Başka kayıt'), olay = e('button', { type: 'button', class: 'metin olay', 'aria-label': 'Sonraki olay', onclick: () => { const o = K.olaylar.find((x) => x.t > D.an + 0.3) || K.olaylar[0]; if (o) { D.oynuyor = false; git(o.t); haber(o.ad); ciz(true); } } }, e('span', {}, 'Sonraki olay'), simge('M6 5L15 12L6 19ZM18 5V19'));
  z.replaceChildren(oy, an, e('div', { class: 'cubuk' }, cv, g), e('span', {}, K.olaylar.length ? olay : null, bas ? ' ' : null, bas)); z.ciz = () => {
    const i = D.oynuyor ? 'dur' : 'oy'; if (oy.dataset.i !== i) { oy.dataset.i = i; oy.setAttribute('aria-label', D.oynuyor ? 'Duraklat' : 'Oynat'); oy.replaceChildren(simge(D.oynuyor ? 'M8 5V19M16 5V19' : 'M7 4.5L19 12L7 19.5Z')); }
    yazi(an, `${saat(D.an - K.bas)} / ${saat(K.sure)}`); g.value = D.an - K.bas; g.setAttribute('aria-valuetext', `${saat(D.an - K.bas)} / ${saat(K.sure)}`);
    /* Çubuğun kendisi kaydın hız izidir: ilginç an gözle bulunur */
    const T = tuval(cv); if (!T) return; const [x, w, h] = T, n = Math.max(2, Math.floor(w / 2)), V = K.iz ||= (() => { const m = Math.max(1, ...K.O.map((o) => Math.abs(o.hiz || 0))); return { n: 0, m }; })(), son = ((D.an - K.bas) / K.sure) * w;
    x.beginPath(); x.moveTo(0, h - 6); for (let j = 0; j <= n; j++) { const o = K.O[K.sira(K.bas + (j / n) * K.sure)]; x.lineTo((j / n) * w, h - 6 - (Math.abs(o.hiz || 0) / V.m) * (h - 16)); } x.lineTo(w, h - 6); x.closePath(); x.fillStyle = RENK.cizgi; x.fill(); x.save(); x.clip(); x.fillStyle = '#7d8590'; x.fillRect(0, 0, son, h); x.restore();
    x.fillStyle = RENK.uyari; for (const o of K.olaylar) { const a = ((o.t - K.bas) / K.sure) * w; x.beginPath(); x.moveTo(a - 5, 1); x.lineTo(a + 5, 1); x.lineTo(a, 9); x.fill(); } x.fillStyle = RENK.isik; x.fillRect(Math.min(w - 2, son - 1), 0, 2, h);
  };
}

/* ---------- 3B düğmeleri ---------- */
let dolu = false, bakis = 'capraz'; const bakD = {}; let govdeD;
function aracDugme() {
  const B = { capraz: 'Çapraz', on: 'Ön', yan: 'Yan', arka: 'Arka', ust: 'Üst' }, d = (yol, ad, f) => e('button', { type: 'button', 'aria-label': ad, onclick: f }, simge(yol, 22));
  $('arac-dugme').replaceChildren(...Object.entries(B).map(([k, ad]) => (bakD[k] = e('button', { type: 'button', 'aria-pressed': String(k === bakis), onclick: () => { bakis = k; sahne.bak(k); bakYaz(); } }, ad))), e('span', { class: 'ara' }), d('M5 12H19M12 5V19', 'Yaklaştır', () => sahne.yakinlas(0.8)), d('M5 12H19', 'Uzaklaştır', () => sahne.yakinlas(1.25)), e('span', { class: 'ara' }),
    (govdeD = e('button', { type: 'button', 'aria-pressed': 'false', onclick: () => { dolu = !dolu; govdeD.setAttribute('aria-pressed', dolu); sahne.govde(dolu); } }, 'Gövde')));
}
const bakYaz = () => Object.entries(bakD).forEach(([k, b]) => b.setAttribute('aria-pressed', String(k === bakis)));

/* ---------- Çizim ---------- */
let yavasT = 0, istek = 0, zorla = false, isaretIm = '';
function etiketler(o) {
  const L = []; for (const p of PARCALAR) {
    const K = p.katman.filter((k) => D.acik.has(k)); if (!K.length && p.id !== D.secili) continue; const M = [...new Set((K.length ? K : [p.katman[0]]).map((k) => anaOlcum(p, k)))], Y = M.map((m) => yaz(m, o, D.selam)), var_ = Y.filter((y) => !y.yok);
    const d = enKotu(M.map((m) => durum(m, o))); L.push({ id: p.id, oncelik: Math.min(...K.map((k) => D.sira.indexOf(k)), 99), kisa: p.kisa, ad: p.ad, deger: var_.length ? var_.map((y) => (p.id.startsWith('park.') ? y.v : birim(y))).join(' · ') : p.id.startsWith('park.') ? { 'engel yok': 'boş', 'çok yakın': '<3', 'yanıt vermiyor': 'arıza' }[Y[0].yok] || 'yok' : M[0].olcumsuz ? 'ölçülmüyor' : Y[0].yok.startsWith('sıcaklık sensörü') ? 'sensör yok' : Y[0].yok.length > 18 ? 'veri yok' : Y[0].yok, durum: d === 'iyi' && !var_.length && !p.id.startsWith('park.') ? 'yok' : d, durumYazi: DURUM_YAZI[d] });
  }
  return D.kare ? L : [];
}
function isaret() {
  const n = $('isaret'), y = D.acik.has('isi') ? 'isi' : karsi() ? 'karsi' : D.acik.has('park') ? 'park' : D.acik.has('guc') ? 'guc' : D.acik.has('kamera') ? 'kamera' : ''; if (y === isaretIm) return; isaretIm = y;
  n.replaceChildren(...(y === 'isi' ? [e('span', { class: 'olcek' }, '20 °C', e('i'), '90 °C')] : y === 'karsi' ? ['Kesik çizgi: beklenen'] : y === 'park' ? ['Uzaklıklar cm. Koniler gerçek ölçekte, en çok 1,5 m'] : y === 'guc' ? ['Kesik çizgi: ölçülmeyen 5 V kolu'] : y === 'kamera' ? ['Kesik çizgi: görüntü gelmiyor'] : []));
}
function ciz(hemen) { if (hemen) zorla = true; if (!istek) istek = requestAnimationFrame(() => { istek = 0; cizGercek(); }); }
function cizGercek() {
  const k = kare(), o = k.o, t = performance.now(), yavas = zorla || t - yavasT > 240; if (yavas) yavasT = t; zorla = false; halYaz();
  for (const id in kDugme) { const b = kDugme[id], z = D.kare ? katmanOzeti(id, o, k.dtc || [], D.selam) : { y: '', d: 'yok' }, s = b.querySelector('small'), uy = z.d === 'uyari' || z.d === 'kritik'; yazi(s, z.y); s.className = uy ? 'uy' : ''; b.setAttribute('aria-pressed', String(D.acik.has(id))); }
  if (yavas) { try { CIZ.forEach((f) => f(o, true)); } catch (h) { console.error(h); } }
  if (sahne) { sahne.durgun = !!kaynakKayit() && !D.oynuyor; sahne.guncel(o, { selam: (kaynakKayit() && D.kayitSelam) || D.selam, beklenen: karsi() ? k.b : null, led: D.acik.has('isik') || k.led ? k.led : null }); if (yavas) sahne.etiketle(etiketler(o)); }
  isaret(); $('zaman').ciz?.(); bosYaz();
}
let bosIm = null, sahneHata = false, yukOran = 0, yukCiz = null;
/* Model inerken oran: boyutu sunucu söylemezse (site) tani_site.py'nin yazdığı kullanılır; ikisi de yoksa yalnız yazı kalır. Açma işi sona kaldığı için inişte en çok %99 */
function yukleniyor() {
  const y = e('b', { 'aria-hidden': 'true' }), c = e('i'), n = e('div', { class: 'yuk', role: 'progressbar', 'aria-label': 'Araç modeli yükleniyor', 'aria-valuemin': 0, 'aria-valuemax': 100 }, e('p', {}, e('span', {}, 'Araç modeli yükleniyor'), y), e('div', {}, c));
  yukCiz = () => { const k = Math.min(99, Math.floor(yukOran * 100)); if (!k) return; yazi(y, '%' + k); c.style.transform = `scaleX(${k / 100})`; n.setAttribute('aria-valuenow', k); }; yukCiz(); return n;
}
async function sahneAc() {
  sahneHata = false; yukOran = 0; $('arac-dugme').hidden = false; ciz();
  try {
    if (!sahne) { const { Sahne } = await import('./tani-sahne.js'); sahne = new Sahne($('sahne'), { sec, ustunde, listeye }); sahne.donduruldu = () => { if (bakis) { bakis = null; bakYaz(); } }; aracDugme(); }
    await sahne.yukle((o) => { const t = o.total || +kok.dataset.model; if (t) { yukOran = o.loaded / t; yukCiz?.(); } }); sahne.katmanYaz(new Set(D.acik)); ciz(true);
  } catch (h) { console.error(h); sahneHata = true; $('arac-dugme').hidden = true; ciz(); }
}
function bosYaz() {
  const y = sahneHata ? 'hata' : !sahne?.hazir ? 'yukle' : D.kare ? '' : D.kip === 'kayit' ? 'sec' : D.hal; if (y === bosIm) return; bosIm = y; const b = $('bos');
  b.replaceChildren(...(y === '' || y === 'acik' ? [] : y === 'yukle' ? [yukleniyor()] : y === 'hata' ? [e('p', {}, '3B görünüm açılamadı. Ölçümler yandaki listede çalışmaya devam ediyor.'), e('button', { type: 'button', class: 'dugme ana', onclick: () => (sahne ? sahneAc() : location.reload()) }, 'Yeniden dene')] : y === 'sec' ? [] :
    y === 'baglaniyor' ? [] : [e('p', {}, y === 'yetki' ? 'Bu ekran yalnız araç sahibine açık. Aracın ana ekranından sahip olarak eşleş.' : DEMO ? 'Bu sürümde canlı araç yok. Örnek kaydı izleyebilirsin.' : 'Araca ulaşılamıyor. Aynı Wi-Fi’da olduğundan ve aracın açık olduğundan emin ol.'), y === 'yetki' && !DEMO ? e('a', { class: 'dugme ana', href: '/' }, 'Ana ekrana git') : e('button', { type: 'button', class: 'dugme ana', onclick: () => kipSec('kayit').then(() => !D.kayit && ornek().then(yenile)) }, 'Örnek kaydı aç')]));
}
function yenile() { KIPLER.forEach(([k]) => { const b = $('kip-' + k), s = k === D.kip; b.setAttribute('aria-selected', String(s)); b.tabIndex = s ? 0 : -1; }); zamanKur(); yanKur(); ciz(true); }

/* Kaydı oynatan saat */
let onceki = 0; setInterval(() => { const t = performance.now(), dt = Math.min(0.3, (t - onceki) / 1000); onceki = t; if (!D.oynuyor || !kaynakKayit() || document.hidden) return; const K = D.kayit, s = D.an + dt * D.hiz; if (s >= K.bas + K.sure) { if (DEMO) git(K.bas); else { git(s); D.oynuyor = false; } } else git(s); ciz(); }, 66);

/* ---------- Açılış ---------- */
if (DEMO) { $('geri').hidden = $('geri').getAttribute('href').startsWith('/bakim'); }      // sitedeki kopyada bağlantı Zifyr sayfasına gider
import('./surus-cozum.js').then((m) => m.tabloOku()).then((t) => { D.kodlar = t; ciz(true); }).catch(() => { /* adımlar olmadan da kod ve metni görünür */ });
sahneAc();
if (!DEMO) canli = new Canli({ selam: (d) => { D.selam = d; D.hal = 'acik'; canIste(); if (D.acik.has('kamera') || D.secili) yanKur(); ciz(); }, kare: (k) => { tampon.ekle(k); if (!kaynakKayit() && D.kip !== 'kayit') D.kare = k; if (!kaynakKayit()) ciz(); }, hal: (h) => { D.hal = h; if (!kaynakKayit() && D.kip !== 'kayit') D.kare = null; ciz(true); } });
yenile(); if (DEMO) kipSec('kayit');
if (soru.has('katman')) { D.sira = soru.get('katman').split(',').filter((k) => KATMAN[k]); D.acik = new Set(D.sira); yanKur(); ciz(true); }
