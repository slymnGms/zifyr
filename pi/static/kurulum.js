/* Zifyr araç kurulumu. Kurallar ve kayıt sunucudadır (pi/kurulum.py): burası gösterir, basılı tutar, sorulanı sorar. */
import { dokum } from '/s/surus-ozellik.js';

const $ = (id) => document.getElementById(id);
const tr = (n) => n.toLocaleString('tr-TR', { maximumFractionDigits: 1 });
function e(ad, oz = {}, ...cocuk) {
  const [t, ...s] = ad.split('.'), n = document.createElement(t); if (s.length) n.className = s.join(' ');
  for (const [k, v] of Object.entries(oz)) { if (v == null || v === false) continue; if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else if (k in n && k !== 'translate') n[k] = v; else n.setAttribute(k, v); }
  n.append(...cocuk.flat(9).filter((x) => x != null && x !== false)); return n;
}
const dugme = (ad, tikla, sinif = 'ikincil', oz = {}) => e(`button.${sinif}`, { type: 'button', onclick: tikla, ...oz }, ad);
const bas = (ad) => e('h1', { tabIndex: -1 }, ad);
const DIREKSIYON = ['orta', 'donus', 'sol', 'sag'], DURMA = ['stop', 'telefon', 'rst', 'usb', 'sinyal'];

let D = null, imza = '', zaman = null, kapali = false, geriSoru = false;

/* ---------- Sunucu ---------- */
class Ret extends Error { constructor(d) { super(d.metin || 'İşlem yapılamadı. Yeniden dene.'); this.alanlar = d.alanlar; } }
let istekNo = 0, sonNo = 0;
async function iste(yol, govde, sure = 8000) {
  const no = ++istekNo; let y;
  try { y = await fetch('/api/kurulum' + yol, { method: govde ? 'POST' : 'GET', cache: 'no-store', headers: { 'X-Zifyr-Saat': String(Date.now() / 1000), ...(govde ? { 'Content-Type': 'application/json' } : {}) }, body: govde ? JSON.stringify(govde) : undefined, signal: AbortSignal.timeout(sure) }); }
  catch { kopuk('Zifyr’e ulaşılamıyor. Bağlantı gelince bu sayfa kaldığı yerden sürer.'); throw new Error('Zifyr’e ulaşılamadı. Bağlantı gelince yeniden dene.'); }
  const d = await y.json().catch(() => ({}));
  if (y.status === 401 || d.hata === 'yetki') { kapali = true; tut.birak(); kopuk(d.metin || 'Araç kurulumu yalnız araç sahibine açık.'); $('bekle').hidden = true; throw new Error(d.metin); }
  $('kopuk').hidden = true;
  if (!y.ok) throw new Ret(d);
  if (no > sonNo) { sonNo = no; D = d; }
  return d;
}
function kopuk(m) { $('kopuk').textContent = m; $('kopuk').hidden = false; }
/* Düğmeye bağlı istek: sürerken ikinci basış sayılmaz; hata ekranın durum satırına yazılır */
const yap = (f) => async (ev) => {
  ev?.preventDefault?.(); const b = ev?.submitter || ev?.currentTarget; if (b?.dataset?.surer) return; if (b?.dataset) { b.dataset.surer = 1; b.setAttribute('aria-busy', 'true'); }
  try { await f(ev); } catch (h) { if (h.alanlar) alanHata(h.alanlar); else soyle(h.message, true); } finally { if (b?.dataset) { delete b.dataset.surer; b.removeAttribute('aria-busy'); } }
};
function soyle(m, hata) { const d = $('durum'); if (d) { d.textContent = m || ''; d.classList.toggle('hata', !!hata); } }
function alanHata(L) {
  let ilk = null;
  for (const [a, m] of Object.entries(L)) { const g = document.querySelector(`[name="${a}"]`), n = $('h-' + a); if (n) { n.textContent = m; n.classList.add('hata'); } if (g) { g.setAttribute('aria-invalid', 'true'); ilk ||= g; } }
  ilk?.focus();
}
function alanTemiz(a) { const g = document.querySelector(`[name="${a}"]`), n = $('h-' + a); g?.removeAttribute('aria-invalid'); if (n) { n.textContent = n.dataset.ipucu || ''; n.classList.remove('hata'); } }

/* ---------- Basılı tut ----------
   İstek 120 ms'de bir gider. Parmak kalkınca, sayfa gizlenince ya da istek gitmeyince sunucu gazı nötre alır; biten deneme sürdürülemez. */
const tut = {
  on: false, token: null, n: 0, ucan: 0, b: null, t: null,
  async bas(b, ad, yon) {
    if (this.on || b.disabled) return;
    this.on = true; this.b = b; this.ad = ad; this.token = null; this.n = 0; b.classList.add('tutuluyor'); soyle(''); const kim = this.kim = {};
    try {
      const d = await iste('/bas', { ad, yon }, 1500), token = d.sinama?.aktif;
      if (this.kim !== kim || !this.on) { if (token) this.yolla(token); return; }
      if (!token) return this.bitti();
      this.token = token; this.t = setInterval(() => this.vur(), 120); canli();
    } catch (h) { if (this.kim === kim) { this.birak(); soyle(h.message, true); yokla(); } }
  },
  async vur() {
    if (!this.token || this.ucan > 3) return;
    const token = this.token; this.ucan++;
    try { const d = await iste('/bas', { token, n: ++this.n }, 1500); if (token === this.token) { if (d.sinama?.aktif !== token) this.bitti(); else canli(); } } catch { /* sunucu yarım saniyede kendi keser */ } finally { this.ucan--; }
  },
  yolla(token) { return fetch('/api/kurulum/birak', { method: 'POST', keepalive: true, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token }) }).catch(() => {}); },
  bitti() { clearInterval(this.t); this.b?.classList.remove('tutuluyor'); this.on = false; this.token = this.b = null; yokla(); },
  /* Telefon sınamasında sayfa kaybolunca bırakma yollanmaz: istek zaten kesilir, sunucu sessizliği yarım saniyede görür ve keser */
  async birak(kayip) { if (!this.on) return; const sus = kayip && this.ad === 'telefon'; const token = this.token; clearInterval(this.t); this.b?.classList.remove('tutuluyor'); this.on = false; this.token = this.b = null; if (token && !sus) await this.yolla(token); yokla(); },
};
function basili(yazi, ad, yon = 0, sinif = '', oz = {}) {
  const b = e('button.basili' + sinif, { type: 'button', 'data-basma': 'yok', 'data-od': `t${yon}`, disabled: !!D.sinama.engel, ...oz }, yazi);
  b.addEventListener('pointerdown', (ev) => { if (ev.button) return; ev.preventDefault(); b.focus({ preventScroll: true }); try { b.setPointerCapture(ev.pointerId); } catch { /* yoksa da olur */ } tut.bas(b, ad, yon); });
  for (const t of ['pointerup', 'pointercancel', 'lostpointercapture', 'blur']) b.addEventListener(t, () => { if (tut.b === b) tut.birak(t !== 'pointerup'); });
  b.addEventListener('keydown', (ev) => { if (ev.key === ' ' || ev.key === 'Enter') { ev.preventDefault(); if (!ev.repeat) tut.bas(b, ad, yon); } });
  b.addEventListener('keyup', (ev) => { if (ev.key === ' ' || ev.key === 'Enter') { ev.preventDefault(); if (tut.b === b) tut.birak(); } });
  b.addEventListener('contextmenu', (ev) => ev.preventDefault());
  return b;
}
document.addEventListener('visibilitychange', () => { if (document.hidden) tut.birak(true); else yokla(); });
addEventListener('pagehide', () => tut.birak(true));
function dur() { $('stop').classList.add('basildi'); setTimeout(() => $('stop').classList.remove('basildi'), 250); fetch('/api/dur', { method: 'POST', keepalive: true }).then(yokla, () => soyle('STOP araca ulaşmadı. Pil fişini çek.', true)); }
$('stop').addEventListener('pointerdown', (ev) => { ev.preventDefault(); dur(); });      // odak öbür parmağın düğmesinde kalsın
$('stop').addEventListener('click', (ev) => { if (!ev.detail) dur(); });      // klavye
addEventListener('keydown', (ev) => { if (ev.key === 'Escape' && !$('stop').hidden) dur(); });

/* ---------- Nerede kaldık ---------- */
const yer = () => { const [ad, id] = decodeURIComponent(location.hash.slice(1)).split(':'); return { ad, id }; };
const git = (ad, id) => { geriSoru = false; const h = '#' + ad + (id ? ':' + id : ''); if (location.hash === h) ciz(true); else location.hash = h; };
addEventListener('hashchange', () => { tut.birak(); geriSoru = false; ciz(true); scrollTo(0, 0); });
const arac = (id) => D.araclar.find((a) => a.id === id);
const SIRA = { arac: 1, parca: 2, olcu: 3, gec: 3 };
function ilerleme(no, ad, surus) {
  const n = surus ? 7 : 4, i = !surus && no > 3 ? 4 : no, k = $('ilerle'); k.hidden = !no; if (!no) return;
  $('ilerleYazi').textContent = `Adım ${i}/${n}: ${ad}`; $('ilerleCizgi').style.transform = `scaleX(${i / n})`;
  k.setAttribute('aria-valuemax', n); k.setAttribute('aria-valuenow', i); k.setAttribute('aria-valuetext', $('ilerleYazi').textContent);
}

function ciz(zorla) {
  if (!D || kapali) return;
  $('bekle').hidden = true; $('sim').hidden = !D.sim;
  let { ad, id } = yer(); const S = D.sinama;
  if (['parca', 'olcu', 'gec'].includes(ad) && !arac(id)?.girdi) ad = '';
  if (ad === 'sinama' && !S) ad = '';
  if (!ad && S && !S.bitti && S.siradaki !== 'olcu' && !sessionStorage.getItem('kurulum-liste')) { history.replaceState(null, '', '#sinama'); ad = 'sinama'; }
  if (['', undefined, 'sinama'].includes(ad) && D.degisti && arac(D.arac)?.adim === 'sinama' && !sessionStorage.getItem('kurulum-liste')) { ad = 'gec'; id = D.arac; history.replaceState(null, '', `#gec:${id}`); }
  const f = { arac: aracEkrani, parca: parcaEkrani, olcu: olcuEkrani, gec: gecEkrani, sinama: sinamaEkrani }[ad] || listeEkrani;
  const i = JSON.stringify([ad, id, geriSoru, f === listeEkrani ? [D.araclar, D.arac] : f === sinamaEkrani ? { ...S, degerler: 0, aktif: 0 } : f === gecEkrani ? [D.arac, D.secili, D.degisti, D.bekliyor] : 0]);
  document.body.classList.toggle('sinaniyor', !($('stop').hidden = !(f === sinamaEkrani && !S.bitti)));
  $('geri').href = { parca: `#arac:${id}`, olcu: `#parca:${id}`, gec: `#olcu:${id}` }[ad] || (f === listeEkrani ? '/bakim' : '#liste');
  if (!zorla && i === imza || tut.on) return canli();
  const yeni = (imza ? JSON.parse(imza) : [])[0] !== ad || zorla, once = document.activeElement?.dataset?.od, eskiBas = $('ekran').querySelector('h1')?.textContent; imza = i;
  $('ekran').replaceChildren(...[f(id)].flat(9).filter(Boolean)); canli();
  const h = $('ekran').querySelector('h1');
  if (yeni || h?.textContent !== eskiBas) { $('ekran').classList.remove('gel'); void $('ekran').offsetWidth; $('ekran').classList.add('gel'); h?.focus({ preventScroll: true }); if (!yeni) scrollTo(0, 0); } else if (once) (($('ekran').querySelector(`[data-od="${once}"]:not(:disabled)`)) || h)?.focus({ preventScroll: true });
}
/* Basılı tutarken yalnız sayılar değişir: düğmenin kendisi yeniden çizilmez */
function canli() {
  const S = D?.sinama, k = $('kayma'); if (!S?.degerler || !k) return;
  const ad = k.dataset.ad, v = S.degerler[ad]; k.textContent = ad === 'orta' ? (v === 1500 ? '0' : `${v > 1500 ? '+' : '−'}${Math.abs(v - 1500)}`) : `%${Math.round(v / 4)}`;
  const o = $('onayla'); if (o) o.disabled = !S.gosterildi.includes(ad);
  const u = $('kaymaNot'); if (u) u.textContent = ad === 'orta' && Math.abs(v - 1500) > 60 ? 'Çok kaydı. Servo kolunu söküp bir diş çevirerek takmak daha iyi olur.' : ad !== 'orta' && v >= 400 ? 'Yazılımın açabildiği en geniş uç bu.' : '';
}

/* ---------- 0: araçlar ---------- */
const DURUM = { taslak: 'Kurulumu yarım', sinama: 'Sınamaları bekliyor', tamam: 'Kuruldu', bozuk: 'Dosyası okunamıyor' };
function listeEkrani() {
  ilerleme(0);
  const yarim = D.araclar.find((a) => a.durum === 'taslak' && a.girdi) || (D.sinama && !D.sinama.bitti ? arac(D.arac) : null);
  const surdur = (a) => { sessionStorage.removeItem('kurulum-liste'); git(a.durum === 'taslak' ? a.adim : a.id === D.arac ? 'sinama' : 'gec', a.durum !== 'taslak' && a.id === D.arac ? '' : a.id); };
  return [bas('Araç kurulumu'), e('p.acikla', {}, 'Zifyr’i başka bir model araca takınca önce burada tanıt. Yarım bırakırsan kaldığın yerden sürer.'),
    e('div.liste', {}, D.araclar.map((a) => e('div.arac', {}, e('span', {}, e('b', { translate: 'no' }, a.ad), e('small', {}, [a.id === D.arac ? 'Şu an kullanılan araç' : null, DURUM[a.durum]].filter(Boolean).join(', ') || 'Hazır')),
      a === yarim || a.durum === 'bozuk' ? null : a.durum === 'taslak' ? dugme('Sürdür', () => surdur(a), 'ikincil', { 'aria-label': `${a.ad}: sürdür` }) : a.id !== D.arac ? dugme('Bu araca geç', () => git('gec', a.id), 'ikincil', { 'aria-label': `${a.ad}: bu araca geç` })
        : a.durum ? dugme('Özeti aç', () => surdur(a), 'ikincil') : null))),
    e('div.eylem', {}, yarim ? [dugme('Kuruluma devam et', () => surdur(yarim), 'ana'), dugme('Yeni araç ekle', () => git('arac'))] : dugme('Yeni araç ekle', () => git('arac'), 'ana'))];
}

/* ---------- 1: araç ---------- */
const ipucu = (a, m = '') => e('small', { id: 'h-' + a, 'data-ipucu': m, role: 'status' }, m);
function aracEkrani(id) {
  const g = arac(id)?.girdi || {}; ilerleme(1, 'Araç', g.sinif !== 'B');
  const tur = (v, ad, not_) => e('label', {}, e('input', { type: 'radio', name: 'sinif', value: v, checked: g.sinif === v, onchange: () => { alanTemiz('sinif'); ilerleme(1, 'Araç', v !== 'B'); } }), e('span', {}, ad, e('small', {}, not_)));
  const f = e('form', { noValidate: true, onsubmit: yap(async () => {
    const v = Object.fromEntries(new FormData(f)), d = await iste('/arac', { ad: v.ad, sinif: v.sinif, olcek: v.olcek, ...(id ? { arac: id } : {}) });
    if (!id) history.replaceState(null, '', '#arac:' + d.id); git('parca', d.id);
  }) },
    e('div.alan', {}, e('label', { htmlFor: 'ad' }, 'Aracın adı'), e('input.kutu', { id: 'ad', name: 'ad', value: g.ad || '', maxLength: 40, autocomplete: 'off', enterKeyHint: 'next', 'aria-describedby': 'h-ad', oninput: () => alanTemiz('ad') }), ipucu('ad', 'Örneğin Kırmızı Kamyon')),
    e('fieldset.alan', { 'aria-describedby': 'h-sinif' }, e('legend', {}, 'Ne takılacak?'), e('div.secim', {},
      tur('A', 'Kamera ve sürüş', 'Direksiyon servosu ile motor sürücüsü ayrı fişli olmalı. Alıcının yerine bizim kart girer.'),
      tur('B', 'Yalnız kamera', 'Araç kendi kumandasıyla sürülür, Zifyr motora hiç komut vermez.')), ipucu('sinif')),
    e('div.alan', {}, e('label', { htmlFor: 'olcek' }, 'Ölçek'), e('select.kutu', { id: 'olcek', name: 'olcek', 'aria-describedby': 'h-olcek' }, D.olcekler.map((o) => e('option', { value: o, selected: o === (g.olcek || '1:10') }, o))), ipucu('olcek', 'Kutuda ya da kılavuzda yazar.')),
    e('p.durum', { id: 'durum', role: 'status' }), e('div.eylem', {}, e('button.ana', { type: 'submit' }, 'Devam')));
  return [bas(id ? 'Aracı düzelt' : 'Aracı tanıt'), f];
}

/* ---------- 2: parçalar ---------- */
function parcaEkrani(id) {
  const a = arac(id), P = { ...D.bos, ...(a.girdi.parca || {}) }, surus = a.girdi.sinif === 'A'; ilerleme(2, 'Parçalar', surus);
  const oz = e('div.acilan', { 'aria-busy': 'true' }, e('h2', {}, 'Bu parçalarla açılanlar'), e('div.iskelet', {}, e('i'), e('i')));
  let t, son = 0;
  const goster = (gecik = 220) => { clearTimeout(t); t = setTimeout(async () => { const no = ++son; let d; try { d = await iste('/onizle', { arac: id, parca: { ...P, miknatis: D.bos.miknatis, mah: D.bos.mah } }); } catch (h) { if (no === son) soyle(h.message, true); return; } if (no !== son) return; soyle('');
    const o = dokum(d); oz.removeAttribute('aria-busy');
    const ac = oz.querySelector('details')?.open;
    oz.replaceChildren(...[e('h2', { 'aria-live': 'polite' }, `Bu parçalarla ${o.sayi} özellik açılır`), e('dl', {}, o.acik.map(([ad, L]) => e('div', {}, e('dt', {}, ad), e('dd', {}, L.join(', '))))),
      surus && o.kapali.some(([k]) => TAKILIR.test(k)) && e('details', { open: ac }, e('summary', {}, e('span', {}, 'Başka parça neyi açar?')), e('dl', {}, o.kapali.filter(([k]) => TAKILIR.test(k)).map(([k, L]) => e('div', {}, e('dt', {}, k), e('dd', {}, L.join(', '))))))].filter(Boolean)); }, gecik); };
  const anahtar = (k, ad, not_, ek) => { const kutu = ek && e('div.ekalan', { hidden: !P[k] }, ek); return [e('label.parca', {}, e('span', {}, ad, e('small', {}, not_)), e('input.anahtar', { type: 'checkbox', role: 'switch', name: k, checked: P[k], onchange: (ev) => { P[k] = ev.target.checked; if (kutu) kutu.hidden = !P[k]; goster(); } })), kutu]; };
  const uc = (k, ad, not_) => e('fieldset.parca', { 'aria-label': ad }, e('span', {}, ad, e('small', {}, not_)), e('span.uc3', {}, [0, 1, 2].map((n) => e('label', {}, e('input', { type: 'radio', name: k, value: n, checked: P[k] === n, 'aria-label': `${ad}: ${n}`, onchange: () => { P[k] = n; goster(); } }), String(n)))));
  const say = (k, ad, not_) => e('div.alan', {}, e('label', { htmlFor: k }, ad), e('input.kutu', { id: k, name: k, inputMode: 'decimal', autocomplete: 'off', value: String(P[k]).replace('.', ','), 'aria-describedby': 'h-' + k, oninput: (ev) => { P[k] = ev.target.value; alanTemiz(k); } }), ipucu(k, not_));
  const f = e('form', { noValidate: true, onsubmit: yap(async () => { await iste('/parca', { arac: id, parca: P }); git('olcu', id); }) },
    e('div.liste', {}, surus ? [
      anahtar('kamera', 'Ön kamera', 'Pi’nin kendi kamerası ya da USB kamera'),
      uc('on', 'Ön mesafe sensörü', 'PARK0’dan başlayarak ana karta bağlanır'), uc('arka', 'Arka mesafe sensörü', 'Öndekilerden sonraki PARK girişine bağlanır'),
      anahtar('teker', 'Teker hızı sensörü', 'Mıknatıs sayan sensör, ana karta bağlanır', say('miknatis', 'Teker bir tur dönünce kaç darbe gelir?', 'Mıknatıs tekerdeyse mıknatıs sayısı, şafttaysa dişli oranıyla çarpımı')),
      anahtar('imu', 'Hareket sensörü', 'MPU-6050, ana karta bağlanır'),
      anahtar('pil', 'Pil ölçümü', 'Yalnız bizim güç kartıyla ve üç hücreli pille çalışır', say('mah', 'Pil kapasitesi (mAh)', 'Pilin üstünde yazar.')),
      anahtar('far', 'Far', 'Ana karta sürücü devresiyle bağlanır'), anahtar('fren', 'Stop lambası', 'Far açıkken park lambası da olur'),
      anahtar('sinyal', 'Sinyal lambaları', 'Sol ve sağ, iki ayrı çıkış'), anahtar('geri', 'Geri lambası', 'Geri giderken yanar'),
      anahtar('beyin', 'Beyin kartı', 'Pi’nin pinlerine oturur, USB kablosu yoktur. Yazılımı zone_m_beyin, mesafe sensörü okumaz')]
      : e('div.parca', {}, e('span', {}, 'Ön kamera', e('small', {}, 'Bu araca yalnız kamera takılır, başka seçim yok.')))),
    surus && e('p.soluk', {}, 'Lambalar zone_m_tek yazılımını ister. Lambayı karta doğrudan bağlama, arada sürücü devresi olmalı.'),
    surus && e('p.soluk', {}, 'Mesafe sensörünü yalnız asıl ana kart yazılımı (zone_m) okur, ilk deneme yazılımı okumaz.'),
    oz, e('p.durum', { id: 'durum', role: 'status' }), e('div.eylem', {}, e('button.ana', { type: 'submit' }, 'Devam')));
  goster(0); return [bas('Hangi parçalar takılı?'), e('p.acikla', {}, 'Yalnız gerçekten takılı olanı seç. Seçilen parça susarsa araç bunu arıza sayar ve durur.'), f];
}
const TAKILIR = /^(ön mesafe sensörü|arka mesafe sensörü|teker hızı sensörü|hareket sensörü|pil ölçümü|ön kamera|far|fren ışığı|sinyal ışığı|geri lambası)$/;

/* ---------- 3: ölçüler ---------- */
const NS = 'http://www.w3.org/2000/svg';
function s(ad, oz, ...c) { const n = document.createElementNS(NS, ad); for (const [k, v] of Object.entries(oz)) n.setAttribute(k, v); n.append(...c); return n; }
function cizim() {
  const yol = (d, c = '') => s('path', { d, class: c }), yazi = (x, y, m, a = 'middle') => s('text', { x, y, 'text-anchor': a }, m);
  const g = (a, ...c) => s('g', { 'data-olcu': a }, ...c);
  const yan = s('g', { 'data-yan': '' }, yol('M82 98L84 76L128 68L166 46H214L246 70L312 78L318 98H290M240 98H150M100 98H82'), s('circle', { cx: 125, cy: 100, r: 22 }), s('circle', { cx: 265, cy: 100, r: 22 }), yol('M60 122H340'),
    yol('M125 100V30M265 100V30M82 76V30M318 78V30M125 122V146M265 122V146', 'y'),
    g('aks', yol('M125 140H265M131 136L125 140L131 144M259 136L265 140L259 144', 'o'), yazi(195, 158, 'Aks arası')),
    g('arka', yol('M82 34H125M88 30L82 34L88 38M119 30L125 34L119 38', 'o'), yazi(100, 22, 'Arka çıkıntı')),
    g('on', yol('M265 34H318M271 30L265 34L271 38M312 30L318 34L312 38', 'o'), yazi(292, 22, 'Ön çıkıntı')),
    g('teker', yol('M48 78V122M44 84L48 78L52 84M44 116L48 122L52 116M56 78H112', 'o'), yazi(40, 98, 'Teker', 'end'), yazi(40, 114, 'çapı', 'end')));
  const on = s('g', { 'data-on': '' }, yol('M130 100V80L150 72L164 46H236L250 72L270 80V100H130'), yol('M118 78H142V122H118ZM258 78H282V122H258Z'), yol('M90 122H310M118 122V146M282 122V146', 'y'),
    g('genislik', yol('M118 140H282M124 136L118 140L124 144M276 136L282 140L276 144', 'o'), yazi(200, 158, 'Genişlik, tekerler dahil')));
  on.setAttribute('visibility', 'hidden');
  return e('div.cizim', { 'aria-hidden': 'true' }, s('svg', { viewBox: '0 0 360 166' }, yan, on));
}
function cizimSec(a) {
  for (const g of document.querySelectorAll('[data-olcu]')) g.classList.toggle('sec', g.dataset.olcu === a);
  document.querySelector('[data-yan]')?.setAttribute('visibility', a === 'genislik' ? 'hidden' : 'visible'); document.querySelector('[data-on]')?.setAttribute('visibility', a === 'genislik' ? 'visible' : 'hidden');
}
const OLCU = { aks: ['Aks arası', 'Ön ve arka tekerin ortası arası'], on: ['Ön çıkıntı', 'Ön tekerin ortasından burun ucuna'], arka: ['Arka çıkıntı', 'Arka tekerin ortasından kuyruk ucuna'], genislik: ['Genişlik', 'En geniş yeri, tekerler dahil'], teker: ['Teker çapı', 'Lastik dahil'] };
const SINIR = { aks: [5, 100], on: [0, 50], arka: [0, 50], genislik: [6, 100], teker: [2, 30] };
/* Sunucudaki sayi() ile aynı kural (kurulum.py). Son söz sunucununki; buradaki yalnız alandan çıkınca erken uyarır */
function cm(v, birim) {
  const m = /^(\d*(?:[.,]\d+)?|\d+[.,])(cm|mm)?$/.exec(v.replace(/\s/g, '').toLowerCase()); if (!m || !/\d/.test(m[1])) return null;
  const b = m[2] || birim, h = b === 'mm' && /^\d[.,]\d{3}$/.test(m[1]) ? m[1].replace(/[.,]/, '') : m[1].replace(',', '.'); return b === 'mm' ? h / 10 : +h;
}
function olcuEkrani(id) {
  const a = arac(id), surus = a.girdi.sinif === 'A', O = a.girdi.olcu || {}; let birim = a.girdi.birim || 'cm'; ilerleme(3, 'Ölçüler', surus);
  const yaz = (x) => (x == null ? '' : String(+(birim === 'mm' ? x * 10 : x).toFixed(2)).replace('.', ','));
  const bak = (k, g) => {
    if (!g.value.trim()) return; const x = cm(g.value, birim), [lo, hi] = SINIR[k], c = birim === 'mm' ? 10 : 1;
    if (x == null) alanHata1(k, 'Bir sayı yaz, örneğin 25,7.');
    else if (x < lo || x > hi) alanHata1(k, `${tr(lo * c)} ile ${tr(hi * c)} ${birim} arasında olmalı.` + (birim === 'cm' && x / 10 >= lo && x / 10 <= hi ? ' Milimetre ölçtüysen üstten mm’yi seç.' : birim === 'mm' && x * 10 >= lo && x * 10 <= hi ? ' Santimetre ölçtüysen üstten cm’yi seç.' : ''));
  };
  const alanHata1 = (k, m) => { $('h-' + k).textContent = m; $('h-' + k).classList.add('hata'); document.querySelector(`[name="${k}"]`).setAttribute('aria-invalid', 'true'); };
  const alan = (k) => e('div.alan', {}, e('label', { htmlFor: 'o-' + k }, OLCU[k][0]), e('input.kutu', { id: 'o-' + k, name: k, inputMode: 'decimal', autocomplete: 'off', enterKeyHint: 'next', value: yaz(O[k]), 'aria-describedby': 'h-' + k, onfocus: () => cizimSec(k), onblur: (ev) => bak(k, ev.target), oninput: () => alanTemiz(k) }), ipucu(k, OLCU[k][1]));
  const L = Object.keys(OLCU).filter((k) => surus || k !== 'teker');
  const f = e('form', { noValidate: true, onsubmit: yap(async () => { const v = Object.fromEntries(new FormData(f)); await iste('/olcu', { arac: id, birim, olcu: Object.fromEntries(L.map((k) => [k, v[k]])) }); git('gec', id); }) },
    e('fieldset.alan', {}, e('legend', {}, 'Birim'), e('div.uc3.birim', {}, ['cm', 'mm'].map((b) => e('label', {}, e('input', { type: 'radio', name: 'birim', value: b, checked: b === birim, onchange: () => { birim = b; for (const k of L) { alanTemiz(k); bak(k, document.querySelector(`[name="${k}"]`)); } } }), b)))),
    e('div.olculer', {}, L.map(alan)), e('p.durum', { id: 'durum', role: 'status' }), e('div.eylem', {}, e('button.ana', { type: 'submit' }, 'Kaydet')));
  setTimeout(() => cizimSec('aks'));
  return [bas('Aracı ölç'), e('p.acikla', {}, 'Cetvelle ölç, yarım santim yeter. Virgül de nokta da olur.'), e('div.iki', {}, cizim(), f)];
}

/* ---------- Araca geç ---------- */
function gecEkrani(id) {
  const a = arac(id), surus = a.girdi ? a.girdi.sinif === 'A' : true; if (a.girdi) ilerleme(3, 'Ölçüler', surus); else ilerleme(0);
  if (D.arac === id && !D.degisti) { setTimeout(() => git(a.durum ? 'sinama' : 'liste')); return bas('Araç hazırlanıyor'); }
  if (D.secili === id && (D.bekliyor || !D.servis)) return [e('div', { translate: 'no', hidden: true }, a.ad), bas(D.servis ? 'Sunucu yeniden açılıyor' : 'Şimdi sunucuyu yeniden başlat'), e('p.acikla', {}, D.servis ? 'Yarım dakika kadar sürer. Bu sayfayı kapatma, kendiliğinden sürer.' : 'Seçim kaydedildi ama sunucu elle başlatılmış, buradan yeniden açılamaz. Çalıştığı terminalde Ctrl+C’ye bas, aynı komutu yeniden ver. Bu sayfa kendiliğinden sürer.'),
    e('div.iskelet', { role: 'status', 'aria-label': 'Sunucu bekleniyor' }, e('i')), e('p.durum', { id: 'durum', role: 'status' })];
  return [bas(D.arac === id ? 'Değişiklik uygulansın' : `Araç değişsin: ${a.ad}`), e('p.acikla', {}, D.arac === id ? 'Yeni ölçü ve parçalar sunucu yeniden açılınca geçerli olur.' : 'Ölçüler, parçalar ve ayarlar bu aracınkiyle değişir. Öbür aracın ayarları yerinde kalır, istediğin zaman geri dönersin.'),
    e('p.acikla', {}, D.servis ? 'Sunucu bir kez yeniden açılır, yarım dakika kadar sürer.' : 'Sunucu elle başlatılmış. Seçim kaydedilince onu senin yeniden başlatman gerekecek.'),
    e('p.durum', { id: 'durum', role: 'status' }), e('div.eylem', {}, dugme(D.arac === id ? 'Uygula' : 'Bu araca geç', yap(async () => { sessionStorage.removeItem('kurulum-liste'); await iste('/gec', { arac: id }); ciz(true); }), 'ana'))];
}

/* ---------- 4–6: sınama ---------- */
const TUT = 'Basılı tut', SINAMA = {
  orta: ['Direksiyonu ortala', 'Ön tekerler düz bakana kadar − ya da + düğmesini basılı tut. Zaten düzse ortadakine bas.', 'Tekerler düz'],
  donus: ['Direksiyon hangi yana dönüyor?', 'Düğmeyi basılı tut ve ön tekerlere arkadan bak.'],
  sol: ['Sol ucu bul', '+ düğmesini basılı tutarak tekerleri sola aç. Servo vınlamaya başlarsa − ile biraz geri al.', 'Sol uç tamam'],
  sag: ['Sağ ucu bul', '+ düğmesini basılı tutarak tekerleri sağa aç. Servo vınlamaya başlarsa − ile biraz geri al.', 'Sağ uç tamam'],
  yon: ['Tekerler hangi yöne dönüyor?', 'Motor sürücüsünü kendi düğmesinden aç. Sonra düğmeyi basılı tut, tekerler yavaşça dönmeli.'],
  stop: ['STOP motoru durduruyor mu?', 'Düğmeyi basılı tut. Tekerler dönerken, parmağını kaldırmadan sağ üstteki STOP’a bas.'],
  telefon: ['Bağlantı kopunca duruyor mu?', 'Düğmeyi basılı tut. Tekerler dönerken, parmağını kaldırmadan telefonun Wi‑Fi’ını kapat. Motor yarım saniyede durmalı. Sonra Wi‑Fi’ı aç.'],
  rst: ['Kart sıfırlanınca duruyor mu?', 'Düğmeyi basılı tut. Tekerler dönerken ana karttaki RST düğmesine bas. Motor durmalı ve kendiliğinden yeniden dönmemeli.'],
  usb: ['USB kopunca duruyor mu?', 'Düğmeyi basılı tut. Tekerler dönerken ana kart ile Pi arasındaki USB kablosunu çek. Motor durmalı.'],
  sinyal: ['Sinyal teli kopunca duruyor mu?', 'Düğmeyi basılı tut. Tekerler dönerken motor sürücüsünün sinyal telini çek. Motor durunca önce düğmeyi bırak, sonra teli tak.'],
};
/* Seri hatlı kartta (beyin kartı, Pi şeridi) çekilecek kablo yok: kopmayı Pi kendisi yapar (kurulum.py _uart_kopma) */
const SINAMA_BEYIN = {
  rst: ['Kart sıfırlanınca duruyor mu?', 'Düğmeyi basılı tut. Tekerler dönerken beyin kartındaki RST düğmesine bas. Motor durmalı ve kendiliğinden yeniden dönmemeli.'],
  usb: ['Pi susunca duruyor mu?', 'Düğmeyi basılı tut. Tekerler döndükten iki saniye sonra Pi, karta komut göndermeyi kendisi keser. Motor sen bırakmadan durmalı.'],
};
const SORU_BEYIN = { rst: 'Zifyr kartın yeniden açıldığını gördü ve gazı kesti. RST’ye basınca motorun durduğunu sen söyle.', usb: 'Kart sürüş çıkışını kendisi kapattığını bildirdi. Motorun gerçekten durduğunu sen söyle.' };
const beyin = () => D.sinama?.hat === 'uart';
const sinamaMetni = (ad) => (beyin() && !(ad === 'rst' && D.sinama.tur === 'serit') && SINAMA_BEYIN[ad]) || SINAMA[ad];      // şeritte RST ana karttadır
const NEDEN = {
  kesmedi: 'Pi sustu ama kart gazı kesmedi. Bu araç yere inmez. Kartın yazılımını yeniden yükle, sonra yeniden dene.', koptu: 'Karttan ses kesildi, sınama sayılmadı. Yeniden dene.',
  sessiz: 'Telefondan ses kesildi, gaz kapandı. Yeniden dene.', kart: 'Ana kart sustu, gaz kapandı. Kart geri gelince yeniden dene.', stop: 'STOP’a basıldı, gaz kapandı.', engel: 'Araç denemeyi kendisi durdurdu. Yeniden dene.',
  sure: 'Süre doldu, gaz kapandı. Yeniden basabilirsin.', kisa: 'Çok kısa sürdü. Tekerler iyice dönene kadar basılı tut.', birak: 'Düğme erken bırakıldı. Tekerler dönerken basılı tutmayı sürdür.',
  yazilamadi: 'Sonuç kaydedilemedi. Kartta yer var mı bak, sonra yeniden dene.', donuyor: 'Bu araç yere inmez. Motor sürücüsünün sinyal kaybı ayarına bak, düzeltip yeniden dene. Düzelmezse ayrı bir durdurma devresi gerekir (ilk-acilis.md, 8. bölüm).',
};
const NEDEN2 = {
  'donus.cevrildi': 'Yön çevrildi. Yeniden dene, bu kez sola dönmeli.', 'yon.cevrildi': 'Sinyal çevrildi. Yeniden dene, bu kez ileri dönmeli.', 'donus.yok': 'Servonun fişine ve beslemesine bak, sonra yeniden dene.',
  'yon.yok': 'Motor sürücüsü açık mı, gaz ona öğretildi mi bak, sonra yeniden dene.', 'yon.geri': 'Pili çıkar, motor sürücüsünün yön ayarını değiştir ya da motorun iki telini yer değiştir. Sonra yeniden dene.',
};
const ADIM = (ad) => (DIREKSIYON.includes(ad) ? [4, 'Direksiyon'] : ad === 'yon' ? [5, 'Gaz yönü'] : [6, 'Durma']);
const cevap = (ad, c, token) => yap(async () => { await iste('/cevap', { ad, cevap: c, token }); geriSoru = false; ciz(); });
function sinamaEkrani() {
  const S = D.sinama; if (S.bitti) return ozetEkrani();
  if (S.siradaki === 'olcu') { setTimeout(() => git(arac(D.arac)?.adim || 'liste', D.arac)); return null; }
  const b = S.bekleyen, ad = b?.ad || S.siradaki, x = S.adimlar.find((y) => y.ad === ad), grup = S.adimlar.filter((y) => ADIM(y.ad)[0] === ADIM(ad)[0]), no = grup.indexOf(x) + 1;
  ilerleme(ADIM(ad)[0], ADIM(ad)[1] + (grup.length > 1 ? `, ${no}/${grup.length}` : ''), true);
  if (!b && S.eylem === 'havada') return [bas('Tekerleri havaya al'), e('p.acikla', {}, 'Aracı sağlam bir takoza oturt, dört teker de boşta dönsün. Elini, saçını ve kabloları tekerlerden uzak tut.'), e('p.acikla', {}, `Denemelerde gaz en çok %${S.gaz}. Düğmeyi bırakınca, sayfayı kapatınca ya da bağlantı kopunca durur.`),
    e('p.durum', { id: 'durum', role: 'status' }), e('div.eylem', {}, dugme('Tekerler havada', yap(async () => { await iste('/hazir', { ne: 'havada' }); ciz(); }), 'ana'))];
  const [baslik, yazi, tamam] = sinamaMetni(ad), uc = ['orta', 'sol', 'sag'].includes(ad);
  if (b) {
    const C = ad === 'donus' ? [['Sola döndü', 'sola'], ['Sağa döndü', 'saga'], ['Kıpırdamadı', 'yok']] : ad === 'yon' ? (geriSoru ? [['Motoru çevireceğim', 'geri'], ['Yazılımdan çevir', 'cevir']] : [['İleri döndü', 'ileri'], ['Geri döndü', null], ['Dönmedi', 'yok']]) : [['Motor durdu', 'durdu'], ['Dönmeye devam etti', 'donuyor']];
    return [bas(geriSoru ? 'Yönü nasıl düzelteceksin?' : ad === 'donus' ? 'Tekerler ne yana döndü?' : ad === 'yon' ? 'Tekerler ne yöne döndü?' : 'Motor durdu mu?'),
      e('p.acikla', {}, geriSoru ? 'Doğrusu motoru çevirmek: pili çıkar, motor sürücüsünün yön ayarını değiştir ya da motorun iki telini yer değiştir. Yazılımdan yalnız sürücü ters sinyal bekliyorsa çevir.'
        : (beyin() && SORU_BEYIN[ad]) || { stop: 'Zifyr STOP’u gördü ve gazı kesti. Motorun gerçekten durduğunu sen söyle.', telefon: 'Zifyr telefonun sustuğunu gördü ve gazı kesti. Motorun gerçekten durduğunu sen söyle.', rst: 'Zifyr kartın sustuğunu gördü ve gazı kesti. RST’ye basınca motorun durduğunu sen söyle.', usb: 'Zifyr kartın sustuğunu gördü ve gazı kesti. Kablo çekilince motorun durduğunu sen söyle.', sinyal: 'Zifyr bu teli göremez: gaz açıkken tel çekilince motorun durduğunu sen söyle.', donus: 'Aracın arkasından bak.', yon: 'Aracın gideceği yöne göre söyle.' }[ad]),
      e('div.cevaplar.dene', {}, C.map(([y, c], i) => dugme(y, c ? cevap(ad, c, b.token) : () => { geriSoru = true; ciz(); }))), e('p.durum', { id: 'durum', role: 'status' })];
  }
  const d = S.son && (S.son.ad === ad || S.son.neden !== 'tamam') ? NEDEN2[`${S.son.ad}.${S.son.neden}`] || NEDEN[S.son.neden] || (S.son.neden === 'tamam' && x.kez && x.kez < x.gerek ? 'İlki tamam. Bir kez daha yap.' : '') : '';
  return [bas(baslik), e('p.acikla', {}, yazi), x.gerek > 1 && e('p.kez', {}, `${x.gerek} kez yapılır, ${x.kez} tamam`),
    e('div.dene', {}, e('div.tut' + (uc ? '.uclu' : ''), {}, uc && basili('−', ad, -1, '.yan', { 'aria-label': 'Azalt, basılı tut' }), basili(uc ? 'Göster' : TUT, ad, 0, uc ? '.goster' : '', uc ? { 'aria-label': 'Göster, basılı tut' } : {}), uc && basili('+', ad, 1, '.yan', { 'aria-label': 'Artır, basılı tut' })),
      uc && [e('p.deger', {}, e('span', {}, ad === 'orta' ? 'Ortadan kayma' : 'Uç açıklığı'), e('b', { id: 'kayma', 'data-ad': ad })), e('p.soluk', { id: 'kaymaNot' })]),
    S.engel && e('div.bildirim.uyar', {}, e('p', {}, S.engel), S.eylem && e('div.sira', {}, dugme(S.eylem === 'kilit' ? 'Kilidi aç' : 'Aracı başlat', yap(async () => { await iste('/hazir', { ne: S.eylem }); ciz(); }), 'ikincil', { 'data-od': 'hazir' }))),
    e('p.durum' + (d && ['donuyor', 'yazilamadi', 'kesmedi'].includes(S.son.neden) ? '.hata' : ''), { id: 'durum', role: 'status' }, d),
    uc && e('div.eylem', {}, dugme(tamam, cevap(ad, 'tamam'), 'ana', { id: 'onayla', disabled: true }))];
}

/* ---------- 7: özet ---------- */
const DURMA_AD = { stop: 'STOP düğmesi', telefon: 'Telefon bağlantısı', rst: 'Kartın sıfırlanması', usb: 'USB kablosu', sinyal: 'Sinyal teli' };
const GORDU = { stop: 'STOP’u Zifyr gördü', telefon: 'Kopmayı Zifyr gördü', rst: 'Kartın sustuğunu Zifyr gördü', usb: 'Kartın sustuğunu Zifyr gördü', sinyal: 'Telin çekildiğini Zifyr göremez' };
const OLCULECEK = { v_full_mps: 'En yüksek hız', coast_mps2: 'Gaz bırakınca yavaşlama', esc_brake_mps2: 'Fren gücü' };
function ozetEkrani() {
  const R = D.sonuc, a = arac(D.arac), o = dokum(R), li = (L) => e('ul', {}, L.filter(Boolean).map((x) => e('li', {}, x))); ilerleme(7, 'Özet', R.surus);
  const gun = (t) => (t ? new Date(t + 'T12:00').toLocaleDateString('tr-TR', { day: 'numeric', month: 'short', year: 'numeric' }) : 'Tarih bilinmiyor');
  return [bas(R.surus ? 'Kurulum bitti, araç sürülebilir' : 'Kurulum bitti, kamera hazır'), e('p.acikla', { translate: 'no' }, `${a.ad} · ${a.olcek}`),
    D.sim && R.surus && e('p.acikla', {}, 'Sınamalar benzetimde geçti. Gerçek araçta hepsi yeniden istenir.'),
    e('div.eylem', {}, e('a.ana', { href: '/' }, R.surus ? 'Sürüş ekranını aç' : 'Kamerayı aç'), dugme('Ölçüleri ve parçaları düzelt', () => git('parca', D.arac))),
    e('div.son', {}, e('section.acilan', {}, e('h2', {}, 'Çalışanlar'), e('dl', {}, o.acik.map(([ad, L]) => e('div', {}, e('dt', {}, ad), e('dd', {}, L.join(', ')))))),
      e('section', {}, e('h2', {}, 'Sınırlar'), li(R.surus ? [R.tavan ? `Gaz ileride en çok %${R.tavan.ileri}, geride %${R.tavan.geri}` : 'Hız ve fren ölçülene kadar gaz %15’i geçmez', !R.ozellik.otomatik_fren.acik && 'Araç engel görünce kendi durmaz, durdurmak sana kalır', !R.ozellik.pil.acik && 'Pil ölçülmez, hücre alarmı tak'] : ['Zifyr motora komut vermez, aracı kendi kumandasıyla sür']),
        ),
      R.surus && e('section', {}, e('h2', {}, 'Durma sınamaları'), e('ul', {}, DURMA.map((ad) => { const x = D.sinama.adimlar.find((y) => y.ad === ad); return e('li', {}, ad === 'usb' && beyin() ? 'Pi’nin susması' : DURMA_AD[ad], e('small', {}, (ad === 'usb' && beyin() ? 'Kart çıkışı kendisi kapattı' : GORDU[ad]) + '. ', x.motor === 'olculdu' ? 'Motorun durduğunu teker sensörü ölçtü.' : 'Motorun durduğunu sen onayladın.', ' ', e('span', {}, gun(x.tarih)))); })),
        dugme('Sınamaları baştan yap', () => $('soru').showModal(), 'metin')),
      e('section', {}, e('h2', {}, 'Yerde kalan işler'), li([R.surus && 'Geri vites ve fren: ilk sürüşte düşük gazla dene', ...R.olculecek.map((k) => `${OLCULECEK[k]}: ölçülmedi`), R.kamera && 'Kameranın yeri ve açısı: yaklaşık değerle yazıldı']), R.surus && e('p.soluk', {}, 'Nasıl ölçüleceği ilk-acilis.md belgesinin 9 ve 10. bölümünde.')))];
}
$('soruYok').onclick = () => $('soru').close();
$('soruVar').onclick = yap(async () => { await iste('/sifirla', {}); $('soru').close(); ciz(true); });

/* ---------- Döngü ---------- */
async function yokla() {
  clearTimeout(zaman); if (kapali) return;
  if (!document.hidden && !tut.on) { try { await iste(''); ciz(); } catch { /* bildirildi */ } }
  const canliYer = ['sinama', 'gec'].includes(yer().ad) || !D; clearTimeout(zaman); zaman = setTimeout(yokla, canliYer ? 900 : 5000);
}
$('geri').addEventListener('click', () => { if ($('geri').getAttribute('href') === '#liste') sessionStorage.setItem('kurulum-liste', '1'); });
yokla();
