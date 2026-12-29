/* Zifyr masa paneli: menü, göstergeler, sürüş kipi. Ne yapılabileceğine sunucu karar verir (../panel.py); sayfa yalnız gösterir ve ister. */
import { Sahne, KARTLAR } from './sahne.js';

const $ = (s, k = document) => k.querySelector(s), $$ = (s, k = document) => [...k.querySelectorAll(s)], B = document.body, sayi = (v, n = 0) => (typeof v === 'number' ? v.toFixed(n).replace('.', ',').replace(/^-(0(,0+)?)$/, '$1') : '–');
const yap = (e, o = {}, ...c) => { const q = Object.assign(document.createElement(e), o); q.append(...c); return q; };
const BAKIS = ['surus', 'kartlar', 'olcum', 'sistem'], TAVAN = 40, D = { sekme: 0, sira: [0, 0, 0, 0], durum: null, sis: null, kullan: false, tus: new Set(), acilis: true, iletiNo: null, denNo: null, gecmis: [], sisGecmis: { yuk: [], bellek: [], isi: [] } };
let ws = null, sahne = null;
const yolla = (d) => { if (ws?.readyState === 1) ws.send(JSON.stringify(d)); };
try { sahne = new Sahne($('#sahne')); } catch (h) { console.warn('3B açılamadı', h); $('#sahne').hidden = true; $('#resim').hidden = false; }      // ekran kartı 3B vermiyorsa aynı aracın durağan resmi

/* ---------- Bağlantı ---------- */
const anahtar = new URLSearchParams(location.hash.slice(1)).get('k') || '';
function baglan() {
  ws = new WebSocket(`ws://${location.host}/ws?k=${encodeURIComponent(anahtar)}`);
  ws.onopen = () => { B.classList.remove('kopuk'); if (D.acilis) denetle(); };
  ws.onmessage = (e) => { const d = JSON.parse(e.data); ({ durum: durumGeldi, sistem: sistemGeldi, denetim: denetimGeldi, 'denetim-bitti': denetimBitti })[d.tip]?.(d); };
  ws.onclose = () => { B.classList.add('kopuk'); kullanBitir(); sahne?.veri(null); if (!D.durum?.cik) ileti('Panel sunucusu kapandı. Araç, komut kesilince kendi durur.', false, 1e9); setTimeout(baglan, 1500); };
}

/* ---------- Açılış ---------- */
const kuyruk = []; let denKotu = false, denBitti = false, denSay = 0, denTik = null;
function denetle() { D.acilis = true; denKotu = denBitti = false; denSay = 0; kuyruk.length = 0; $('#denetim ol').replaceChildren(); $('#den-son').textContent = ''; B.classList.add('acilis'); sahne?.git('acilis'); sahne?.kaydir(innerWidth * .2, 0); if (sahne) { sahne.kurOran = 0; sahne.kurulum(0); } yolla({ is: 'denetim' }); clearInterval(denTik); denTik = setInterval(denAdim, 130); }
const denetimGeldi = (d) => kuyruk.push(d);
const denetimBitti = () => { denBitti = true; };
/* Araç, satırlar geçtikçe burundan arkaya kurulur; model inmediyse satırlar onu bekler */
function denAdim() {
  const d = kuyruk.shift(); if (d) { denSay++; denKotu ||= d.hal === 'kotu'; $('#denetim ol').append(yap('li', { className: d.hal }, yap('span', { textContent: d.ad }), yap('span', { textContent: d.sonuc }), yap('i'))); sahne?.kurulum(Math.min(.9, denSay / 9)); return; }
  if (!denBitti || (sahne && !sahne.hazir && !sahne.hata)) return; clearInterval(denTik); sahne?.kurulum(1); $('#den-son').textContent = denKotu ? 'Eksik var. Devam etmek için Enter’a bas.' : 'Hazır'; if (!denKotu) setTimeout(acilisBitir, 1100);
}
function acilisBitir() { if (!D.acilis) return; D.acilis = false; clearInterval(denTik); sahne?.kurulum(1); B.classList.remove('acilis'); sekmeAc(D.sekme); }

/* ---------- Menü ---------- */
const YEREL = { ad: 'Buradan sür', deger: 'Klavye, kol', acik: 'W A S D ya da oyun koluyla sür. Tuşu bırakınca gaz kesilir; Boşluk ya da B tuşu STOP’tur, Esc menüye döner.', tur: 'yerel' };
const ogeler = () => { const m = D.durum?.menu?.[D.sekme]?.oge.map((o, i) => ({ ...o, no: i })) || []; if (D.sekme === 0 && m.length) m.splice(1, 0, { ...YEREL, kapali: D.durum.surulur ? null : 'Önce sürüşü başlat.' }); return m; };
function sekmeAc(i) {
  D.sekme = i; B.dataset.sekme = i; $$('nav button').forEach((b, k) => { b.setAttribute('aria-selected', k === i); b.tabIndex = k === i ? 0 : -1; }); $$('.yuz').forEach((y) => y.classList.toggle('on', +y.dataset.y === i)); menuCiz(true);
  if (!D.acilis) { sahne?.git(BAKIS[i]); sahne?.kaydir(innerWidth * .035, -innerHeight * .02); }
}
let menuIz = '';
function menuCiz(yeni) {
  const L = ogeler(), ad = D.durum?.menu?.[D.sekme]?.ad || ''; if (!L.length) return; const s = D.sira[D.sekme] = Math.min(D.sira[D.sekme], L.length - 1), iz = JSON.stringify([D.sekme, s, L]); if (iz === menuIz && !yeni) return; const kur = $$('#menu li').length !== L.length || $('h1').textContent !== ad; menuIz = iz; $('h1').textContent = ad;
  const ul = $('#menu ul'); if (kur) ul.replaceChildren(...L.map((_, i) => { const li = yap('li', { onclick: () => { D.sira[D.sekme] = i; menuCiz(); calistir(); } }, yap('div', { className: 'satir' }, yap('span'), yap('span', { className: 'deger' })), yap('div', { className: 'ayrinti' }, yap('div', {}, yap('p'), yap('p', { className: 'neden' })))); li.setAttribute('role', 'menuitem'); return li; }));
  $$('li', ul).forEach((li, i) => {
    const o = L[i], v = $('.deger', li); li.className = (i === s ? 'secili ' : '') + (o.kapali ? 'kapali' : ''); li.setAttribute('aria-disabled', !!o.kapali); if (i === s) li.setAttribute('aria-current', 'true'); else li.removeAttribute('aria-current'); $('.satir span', li).textContent = o.ad; const t = o.deger.replace(/[‹›]/g, '').trim();
    v.replaceChildren(...(o.surer ? [yap('i', { className: 'surer' }), 'Sürüyor'] : o.tur === 'sec' ? [yap('span', { className: 'ok', textContent: '‹' }), t, yap('span', { className: 'ok', textContent: '›' })] : [t])); const P = $$('.ayrinti p', li); P[0].textContent = o.acik; P[1].textContent = o.kapali || ''; P[1].hidden = !o.kapali;
  });
  imlecKoy(); const kart = { 'Orta kart': 'M', 'Ön kart': 'F', 'Arka kart': 'R' }; D.kart = D.sekme === 1 ? kart[(L[0].deger || '').replace(/[‹›]/g, '').trim()] : null; sahne?.kartSec(D.kart); kartCiz();
}
function imlecKoy() { const li = $('#menu li.secili'), im = $('#imlec'); if (!li) return; const p = $('.ayrinti>div', li), say = $$('#menu li').indexOf(li), sat = $('.satir', li).offsetHeight; im.style.transform = `translateY(${say * sat}px)`; im.style.height = sat + p.scrollHeight + 'px'; }
function calistir() { const o = ogeler()[D.sira[D.sekme]]; if (!o) return; if (o.tur === 'yerel') return o.kapali ? ileti(o.kapali) : kullanBasla(); if (o.tur === 'sec') return degistir(1); yolla({ is: 'calistir', sekme: D.sekme, oge: o.no }); }
const degistir = (yon) => { const o = ogeler()[D.sira[D.sekme]]; if (o?.tur === 'sec') yolla({ is: 'degistir', sekme: D.sekme, oge: o.no, yon }); };
const gez = (n) => { const u = ogeler().length; if (u) { D.sira[D.sekme] = (D.sira[D.sekme] + n + u) % u; menuCiz(); } };
const sekmeGez = (n) => sekmeAc((D.sekme + n + 4) % 4);

/* ---------- Durum ---------- */
function durumGeldi(d) {
  const once = D.durum; D.durum = d; if (!$('nav').children.length) $('nav').append(...d.menu.map((m, i) => { const b = yap('button', { onclick: () => sekmeAc(i) }, yap('span', { textContent: m.ad })); b.dataset.ad = m.ad; b.setAttribute('role', 'tab'); return b; })), sekmeAc(0);
  if (D.denNo !== null && d.denetim !== D.denNo) denetle(); D.denNo = d.denetim;
  if (D.iletiNo !== null && d.mesaj.no !== D.iletiNo) { const s = d.mesaj.metin, stop = /^STOP/.test(s); ileti(s, d.mesaj.iyi || /^STOP yollandı/.test(s), /ULAŞMADI/.test(s) ? 1e9 : /Kod:/.test(s) ? 60000 : 5000); if (stop && /yollandı/.test(s)) flas(); } D.iletiNo = d.mesaj.no;
  menuCiz(); gostergeler(d.tel); sahne?.veri(d.tel); gunluk(d.is); if (JSON.stringify(d.pencere) !== JSON.stringify(once?.pencere ?? null)) pencere(d.pencere); if (D.kullan && !d.surulur) kullanBitir(); if (d.cik) B.style.opacity = 0; tuslar();
}
function gostergeler(t) {
  const h = t && typeof t.hiz === 'number' ? Math.abs(t.hiz) * 3.6 : null; $('#hiz b').textContent = t ? sayi(h, 1) : '–'; $('#hiz').classList.toggle('yok', h === null); $('#k-hiz b').textContent = h === null ? '–' : Math.round(h); const u = Math.min(100, (h || 0) / TAVAN * 100); $('#yay .dolu').style.strokeDasharray = `${u} 200`; $('#yay').classList.toggle('hizli', u > 70);
  const hal = $('#hal'), i = D.durum?.is, ac = i?.surer && ['Benzetim', 'Mac’teki oyun', 'Gerçek kartlar'].includes(i.ad); hal.textContent = t ? (t.kilit ? 'Kilitli' : t.bekle ? buyuk(t.bekle) : 'Sürüşe açık') : D.durum?.not || (ac ? 'Açılıyor' : 'Araç çalışmıyor'); hal.className = t ? (t.kilit || t.bekle ? '' : 'acik') : 'yok';
  const cift = (id, v, yazi) => { const e = $(id); $('u', e).style.transform = `scaleX(${typeof v === 'number' ? Math.max(-1, Math.min(1, v)) * .5 : 0})`; e.parentElement.lastElementChild.textContent = yazi; };
  cift('#g-gaz', t?.gaz, t && typeof t.gaz === 'number' ? `%${sayi(t.gaz * 100)}` : '–'); cift('#g-dir', t?.direksiyon, t && typeof t.dir === 'number' ? `${sayi(t.dir)}°` : '–'); const p = t?.pil?.yuzde, g = $('#g-pil'); $('u', g).style.transform = `scaleX(${typeof p === 'number' ? p / 100 : 0})`; g.classList.toggle('az', !!t && ![null, undefined, 'ok'].includes(t.pil.durum)); g.nextElementSibling.textContent = typeof p === 'number' ? `%${sayi(p)}` : '–';
  const y = t ? Object.values(t.park).map((x) => x[0]).filter((x) => typeof x === 'number') : []; $('#g-yakin').textContent = y.length ? `${sayi(Math.min(...y) * 100)} cm` : t ? 'Engel yok' : '–'; $('#g-hat').textContent = { benzetim: 'Benzetim' }[t?.hat] || t?.hat || '–';
  D.gecmis.push(h); if (D.gecmis.length > 600) D.gecmis.shift(); if (D.gecmis.length % 2 || D.gecmis.length === 600) cizim($('#gecmis'), D.gecmis, 600, Math.max(10, ...D.gecmis.map((x) => x || 0)), '#ff4b3e');
}
/* Dolgulu çizgi: null olan yer boş kalır, sıfır çizilmez */
function cizim(c, L, n, tavan, renk) {
  const o = Math.min(2, devicePixelRatio), w = c.clientWidth, h = c.clientHeight; if (!w) return; if (c.width !== Math.round(w * o)) { c.width = w * o; c.height = h * o; } const x = c.getContext('2d'); x.setTransform(o, 0, 0, o, 0, 0); x.clearRect(0, 0, w, h); x.fillStyle = 'rgba(200,215,235,.12)'; for (let i = 0; i < 3; i++) x.fillRect(0, Math.round((h - 1) * i / 2), w, 1);
  const yer = (i) => [w - (L.length - 1 - i) / (n - 1) * w, h - 1 - L[i] / tavan * (h - 5)]; let bas = -1; const g = x.createLinearGradient(0, 0, 0, h); g.addColorStop(0, renk + '66'); g.addColorStop(1, renk + '00');
  for (let i = 0; i <= L.length; i++) { const v = i < L.length && L[i] !== null; if (v && bas < 0) bas = i; if (!v && bas >= 0) { x.beginPath(); for (let k = bas; k < i; k++) { const [a, b] = yer(k); k === bas ? x.moveTo(a, b) : x.lineTo(a, b); } x.strokeStyle = renk; x.lineWidth = 2; x.lineJoin = 'round'; x.stroke(); x.lineTo(yer(i - 1)[0], h); x.lineTo(yer(bas)[0], h); x.fillStyle = g; x.fill(); bas = -1; } }
}
function gunluk(i) {
  const h = $('#gunluk h2'), hata = i.ad && !i.surer && i.kod !== null && ![0, -2, -9, 130].includes(i.kod), hal = !i.ad ? '' : i.surer ? `${i.ad}, ${Math.floor(i.sn / 60)}:${String(i.sn % 60).padStart(2, '0')}` : `${i.ad} ${i.kod === 0 ? 'bitti' : hata ? `hata verdi (${i.kod})` : 'durduruldu'}`; h.className = hata ? 'kotu' : ''; h.replaceChildren(...(i.surer ? [yap('i', { className: 'surer' }), hal] : [hal]));
  const iz = i.satir.length + '|' + i.satir.at(-1); if (iz === D.satirIz) return; D.satirIz = iz; const L = () => i.satir.map((s) => yap('span', { textContent: s.replace(/^\d\d:\d\d:\d\d (INFO|WARNING|ERROR) /, (a) => a.slice(0, 9)) })); $('#gunluk pre').replaceChildren(...L()); $('#y-olcum pre').replaceChildren(...L());
}
function sistemGeldi(s) {
  D.sis = s; for (const k of ['yuk', 'bellek', 'isi']) { D.sisGecmis[k].push(typeof s[k] === 'number' ? s[k] : null); if (D.sisGecmis[k].length > 120) D.sisGecmis[k].shift(); } $('#ust-ag').textContent = s.ag || 'Ağ yok'; $('#ust-pil').textContent = s.pil ? `Pil %${s.pil.yuzde}${s.pil.sarj ? ', şarjda' : ''}` : '';
  const y = $('#y-sistem'); if (!y.children.length) y.append(...[['yuk', 'İşlemci'], ['bellek', 'Bellek'], ['isi', 'Sıcaklık']].map(([k, ad]) => { const q = yap('div', { className: 'olcer' }, yap('div', {}, yap('span', { textContent: ad }), yap('b')), yap('canvas')); q.dataset.k = k; return q; }));
  for (const q of y.children) { const k = q.dataset.k, v = s[k], b = $('b', q); b.className = typeof v === 'number' ? '' : 'yok'; b.textContent = typeof v !== 'number' ? 'ölçülmüyor' : k === 'isi' ? `${sayi(v)} °C` : `%${sayi(v * 100)}`; cizim($('canvas', q), D.sisGecmis[k], 120, k === 'isi' ? 100 : 1, k === 'isi' && v > 80 ? '#ff4b3e' : '#c0c6cf'); } kartCiz();
}
const KART_AD = [['M', 'Orta kart', 'Beyin, güç ve Pi bağlantısı'], ['F', 'Ön kart', 'Ön sensörler, farlar, direksiyon'], ['R', 'Arka kart', 'Arka sensörler, arka ışıklar']];
function kartCiz() {
  const y = $('#y-kart'), k = D.sis?.kart || [], iz = D.kart + k.join(); if (y.dataset.iz === iz) return; y.dataset.iz = iz;
  y.replaceChildren(yap('h2', { textContent: k.length ? `${k.length} USB kartı takılı` : 'Takılı USB kartı yok' }), ...KART_AD.map(([a, ad, is]) => yap('div', { className: 'kart' + (D.kart === a ? ' sec' : '') }, yap('b', { textContent: ad }), yap('span', { textContent: D.kart === a ? 'Seçili' : '' }), yap('span', { textContent: is }))), ...(k.length ? [yap('div', { className: 'kart' }, ...k.map((x) => yap('small', { textContent: x })))] : []));
}
let iletiT = 0; function ileti(s, iyi = false, sn = 5000) { const e = $('#ileti'); if (!s) return; e.textContent = s; e.className = 'on' + (iyi ? '' : ' kotu'); clearTimeout(iletiT); iletiT = setTimeout(() => { e.className = e.className.replace('on', ''); }, Math.min(sn, 2 ** 31 - 1)); }
function flas() { const f = $('#flas'); f.className = ''; void f.offsetWidth; f.className = 'on'; sahne?.dur(); }

/* ---------- Pencere ---------- */
function pencere(p) {
  const w = $('#pencere'), k = $('div', w); w.hidden = !p; if (!p) return; const dg = (ad, tus, yanit, ana) => yap('button', { className: 'dugme' + (ana ? ' ana' : ''), onclick: () => yolla({ is: 'pencere', yanit }) }, yap('kbd', { textContent: tus }), ad);
  if (p.tur === 'sor') k.replaceChildren(yap('h2', { textContent: p.metin }), dg('Evet', 'E', 'evet', true), dg('Vazgeç', 'Esc', 'hayir'));
  else {
    const n = p.kare.length, NS = 'http://www.w3.org/2000/svg', s = document.createElementNS(NS, 'svg'), y = document.createElementNS(NS, 'path'); s.setAttribute('viewBox', `-4 -4 ${n + 8} ${n + 8}`); s.setAttribute('shape-rendering', 'crispEdges'); s.setAttribute('role', 'img'); s.setAttribute('aria-label', 'Telefonla okutulacak karekod'); y.setAttribute('d', p.kare.map((r, j) => [...r].map((c, i) => (c === '1' ? `M${i} ${j}h1v1h-1z` : '')).join('')).join('')); s.append(y);
    k.replaceChildren(yap('div', { className: 'tel' }, s, yap('div', {}, yap('h2', { textContent: 'Telefonu bağla' }), yap('ol', {}, yap('li', {}, yap('b', { textContent: '1' }), 'Telefonun kamerasıyla karekodu okut.'), yap('li', {}, yap('b', { textContent: '2' }), 'Açılan sayfaya bu kodu yaz:')), yap('div', { className: 'kod', textContent: `${p.kod.slice(0, 3)} ${p.kod.slice(3)}` }), yap('code', { textContent: p.adres }), yap('div', {}, dg('Kapat', 'Esc', 'hayir')))));
  } $('button', k)?.focus();
}

/* ---------- Sürüş kipi ---------- */
function buyuk(s) { return s.charAt(0).toLocaleUpperCase('tr') + s.slice(1); }
const YON = { KeyW: 'ileri', ArrowUp: 'ileri', KeyS: 'geri', ArrowDown: 'geri', KeyA: 'sol', ArrowLeft: 'sol', KeyD: 'sag', ArrowRight: 'sag' }; let gaz = 0, dir = 0;
function kullanBasla() { D.kullan = true; D.tus.clear(); gaz = dir = 0; B.classList.add('kullan'); sahne?.git('kullan'); sahne?.kaydir(0, 0); yolla({ is: 'basla-surus' }); $('#k-not').textContent = 'Tuşu bırakınca gaz kesilir'; tuslar(); }
function kullanBitir() { if (!D.kullan) return; yolla({ is: 'sur', t: 0, s: 0 }); D.kullan = false; D.tus.clear(); B.classList.remove('kullan'); sekmeAc(D.sekme); tuslar(); }
const stop = () => { yolla({ is: 'stop' }); if (ws?.readyState !== 1) ileti('STOP ULAŞMADI: panel sunucusu yok. Beslemeyi kes.', false, 1e9); kullanBitir(); };
const dz = (x) => (Math.abs(x) < .12 ? 0 : (x - Math.sign(x) * .12) / .88); let kolOnce = [];
setInterval(() => {
  const p = [...(navigator.getGamepads?.() || [])].find((q) => q?.connected && q.mapping === 'standard'), bas = p ? p.buttons.map((b) => b.pressed) : [], yeni = (i) => bas[i] && !kolOnce[i]; if (yeni(1)) stop();
  else if (!D.kullan && !D.acilis && !D.durum?.pencere) { if (yeni(12)) gez(-1); if (yeni(13)) gez(1); if (yeni(14)) degistir(-1); if (yeni(15)) degistir(1); if (yeni(4)) sekmeGez(-1); if (yeni(5)) sekmeGez(1); if (yeni(0)) calistir(); } kolOnce = bas; if (!D.kullan) return;
  let g = (D.tus.has('ileri') ? 1 : 0) - (D.tus.has('geri') ? 1 : 0), s = (D.tus.has('sag') ? 1 : 0) - (D.tus.has('sol') ? 1 : 0), kol = false; if (p && D.durum?.is.ad !== 'Mac’teki oyun') { /* orada kolu aracın yazılımı kendisi okur */ const a = p.buttons[7].value - p.buttons[6].value, b = dz(p.axes[0]); if (Math.abs(a) > .03 || b) { g = a; s = b; kol = true; } }
  gaz = !g ? 0 : kol ? g : gaz + Math.max(-.12, Math.min(.06, g * .7 - gaz)); if (!kol && g && Math.sign(gaz) !== Math.sign(g)) gaz = 0; dir = kol ? s : dir + Math.max(-.22, Math.min(.22, s - dir)); yolla({ is: 'sur', t: +gaz.toFixed(3), s: +dir.toFixed(3) }); $$('#k-tus kbd').forEach((k) => k.classList.toggle('on', D.tus.has(k.dataset.t)));
  const t = D.durum?.tel; $('#k-not').textContent = t?.kilit ? 'Araç kilitli. Esc ile dön, yeniden “Buradan sür”.' : t?.bekle ? `${buyuk(t.bekle)}. Gazı bırak, açılınca bas.` : t?.blok || 'Tuşu bırakınca gaz kesilir';
}, 50);
addEventListener('gamepadconnected', (e) => e.gamepad.mapping === 'standard' ? ileti('Oyun kolu bağlandı. “Buradan sür” ile sür; B tuşu STOP’tur.', true) : ileti('Oyun kolu görüldü ama tuş düzeni tanınmadı: bununla sürülemez. Kolda X/D anahtarı varsa X’e al ya da klavyeyi kullan.', false, 15000));
addEventListener('gamepaddisconnected', () => ileti('Oyun kolu ayrıldı.', false));
const birak = () => { D.tus.clear(); if (D.kullan) { gaz = 0; yolla({ is: 'sur', t: 0, s: 0 }); } }; addEventListener('blur', birak); document.addEventListener('visibilitychange', () => document.hidden && birak());

/* ---------- Tuşlar ---------- */
function tuslar() { const L = D.kullan ? [['Esc', 'Menü']] : B.classList.contains('ac') ? [['L', 'Günlüğü kapat']] : [['↑ ↓', 'Seç'], ['← →', 'Değiştir'], ['Enter', 'Çalıştır'], ['1–4', 'Bölüm'], ...(D.durum?.is.ad ? [['L', 'Günlük']] : []), ...(D.durum?.is.surer ? [['D', 'İşi durdur']] : []), ['Q', 'Çık']], iz = JSON.stringify(L); if (tuslar.iz === iz) return; tuslar.iz = iz; $('#tuslar').replaceChildren(...L.map(([k, a]) => yap('span', {}, yap('kbd', { textContent: k }), a))); }
addEventListener('keydown', (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey) return; const k = e.key, l = k.toLocaleLowerCase('tr'); if (k === ' ') { e.preventDefault(); if (!e.repeat) stop(); return; }
  if (D.kullan) { if (k === 'Escape') return kullanBitir(); if (YON[e.code]) { D.tus.add(YON[e.code]); e.preventDefault(); } return; }
  if (D.acilis) { if (k === 'Enter') { if (denBitti && !kuyruk.length) acilisBitir(); } return; } const p = D.durum?.pencere; if (p) { if (k === 'Escape') yolla({ is: 'pencere', yanit: 'hayir' }); else if (l === 'e' && p.tur === 'sor') yolla({ is: 'pencere', yanit: 'evet' }); return; }
  const T = { ArrowUp: () => gez(-1), ArrowDown: () => gez(1), ArrowLeft: () => degistir(-1), ArrowRight: () => degistir(1), Enter: calistir, Tab: () => sekmeGez(e.shiftKey ? -1 : 1), Escape: () => B.classList.remove('ac') }[k]; if (T) { e.preventDefault(); T(); tuslar(); return; }
  if (/^[1-4]$/.test(k)) sekmeAc(+k - 1); else if (e.repeat) return; else if (l === 'l') { B.classList.toggle('ac'); tuslar(); } else if (l === 'd') yolla({ is: 'dur' }); else if (l === 'q') yolla({ is: 'cik' });
});
addEventListener('keyup', (e) => { if (YON[e.code]) D.tus.delete(YON[e.code]); });
addEventListener('resize', () => { menuIz = ''; menuCiz(true); if (!D.acilis && !D.kullan) sahne?.kaydir(innerWidth * .035, -innerHeight * .02); });

/* Seçili kartın adı, 3B yerinden çıkan çizgiyle */
if (sahne) sahne.herKare = () => {
  const c = $('#cagri'), y = $('#cagri-yazi'), v = !D.acilis && !D.kullan && D.sekme === 1 && D.kart && sahne.yer(KARTLAR[D.kart]); c.style.opacity = y.style.opacity = v ? 1 : 0; if (!v) return; const [a, b] = v, sag = a > innerWidth * .52 ? 1 : -1, x = a + sag * 54, z = b - 92; if (!c.children.length) c.innerHTML = '<path/><circle r="4"/>';
  c.children[0].setAttribute('d', `M${a} ${b}L${x} ${z}H${x + sag * 26}`); c.children[1].setAttribute('cx', a); c.children[1].setAttribute('cy', b); y.textContent = KART_AD.find((k) => k[0] === D.kart)[1]; y.style.transform = `translate(${x + sag * 34 - (sag < 0 ? y.offsetWidth : 0)}px,${z - 14}px)`;
};
setInterval(() => { $('#saat').textContent = new Date().toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' }); }, 1000);
sahne?.yukle().catch((h) => { console.error(h); sahne.hata = true; });
window.__p = { D, sahne }; baglan();
