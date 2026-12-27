/* Zifyr Erişim sayfası: anahtarla sürüş, yavaş tepki desteği, yazılı komutlar, hazır rutinler (../../erisim.md). Kurallar araçtadır (pi/erisim.py);
   burası gösterir, ister ve basılı anahtarın nabzını yollar. Nabız kesilince araç kendiliğinden durur. Tepki süresi bu sayfadan çıkmaz.
   Mikrofon ve kamera burada yoktur: tarayıcının ses tanıması sesi dışarı yollayabilir. Sesli komut ve baş hareketi iPhone uygulamasındadır. */
import { $, e, haber, tr } from './sayfa-ortak.js';
import { Oyun, Tarama, TUR, oner } from './erisim-cekirdek.js';
const SEKME = ['anahtar', 'tepki', 'komut', 'rutin'], YON = { ileri: ['İleri', 'M12 20V4M5 11L12 4L19 11'], sol: ['Sola', 'M19 20C19 12 14 9 5 9M11 3L5 9L11 15'], sag: ['Sağa', 'M5 20C5 12 10 9 19 9M13 3L19 9L13 15'], geri: ['Geri', 'M12 4V20M5 13L12 20L19 13'] };
const GIT = { ileri: 'ileri git', sol: 'sola git', sag: 'sağa git', geri: 'geri git' }, KADEME = ['Kapalı', 'Hafif', 'Orta düzey', 'Güçlü'];
const svg = (d) => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); for (const [k, v] of Object.entries({ width: 32, height: 32, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': 1.7, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true' })) s.setAttribute(k, v); const p = document.createElementNS(s.namespaceURI, 'path'); p.setAttribute('d', d); s.append(p); return s; };
let ws = null, H = null, D = null, K = null, sekme = 'anahtar', imza = {}, son = false, sorulan = null, yanit = null, bekleyen = false, rutinSonuc = {}, rutinBekleyen = null;

/* Bu telefonun seçimi: kaç anahtar, tarama hızı */
const ayar = { anahtar: 1, tarama: 1500 };
try { const a = JSON.parse(localStorage.getItem('zifyr-erisim')); if ([1, 2].includes(a?.anahtar)) ayar.anahtar = a.anahtar; if ([1000, 1500, 2500].includes(a?.tarama)) ayar.tarama = a.tarama; } catch { /* ilk ayar */ }
const ayarla = (k, v) => { ayar[k] = v; try { localStorage.setItem('zifyr-erisim', JSON.stringify(ayar)); } catch { /* yalnız bu oturum */ } tarama.sure = ayar.tarama; tarama.oto = ayar.anahtar === 1; ciz(); };
const tarama = new Tarama(Object.keys(YON), ayar.tarama); tarama.oto = ayar.anahtar === 1;

/* ---------- Bağ ---------- */
const kopuk = (m) => { if ($('kopuk').textContent !== m) $('kopuk').textContent = m; $('kopuk').hidden = !m; };
function yolla(d, sessiz) { if (ws?.readyState === 1) { ws.send(JSON.stringify({ type: 'erisim', ...d })); return true; } if (!sessiz) haber('Bağlantı yok, istek gönderilemedi'); return false; }
function baglan() {
  const w = ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`);
  w.onopen = () => { yolla({ is: 'oku' }); izle(); };
  w.onmessage = (m) => {
    const d = JSON.parse(m.data);
    if (d.type === 'olc') w.send(JSON.stringify({ type: 'yanki', id: d.id }));
    else if (d.type === 'hello') H = d;
    else if (d.type === 'telemetry' && d.erisim) { D = d; hazir(); }
    else if (d.type === 'erisimYanit') cevap(d);
    else if (d.type === 'uyari') { bekleyen = false; rutinBekleyen = null; haber(d.metin); if (K) ciz(); }
  };
  w.onclose = async (o) => {
    if (o.code === 4401) { location.replace('/'); return; }
    birak(true); D = null; bekleyen = false; rutinBekleyen = null; if (K) ciz();
    let yetki = true; try { const y = await fetch('/erisim', { method: 'HEAD', cache: 'no-store', redirect: 'manual' }); yetki = y.ok; } catch { /* araç kapalı olabilir */ }
    if (!yetki) { son = true; $('bekle').hidden = true; $('surucu').hidden = true; for (const s of SEKME) $('p-' + s).hidden = true; kopuk('Bu sayfa yalnız araç sahibine açık.'); return; }
    kopuk('Zifyr’e ulaşılamıyor. Araç açık mı, telefon aynı Wi-Fi’de mi? Yeniden deneniyor.'); setTimeout(baglan, 1500);
  };
}
function hazir() { if (!K || !H || son) return; kopuk(''); $('bekle').hidden = true; ciz(); }
function cevap(d) {
  if (d.kademeler) { K = d; hazir(); }
  if (d.is === 'anahtarBas') { if (!d.tamam) { nabizDur(); sorulan = d.yazi; surucu(); } }
  else if (d.is === 'komut' || d.is === 'onay') { bekleyen = false; yanit = d; if (d.komut === 'dur') birak(true); if (d.is === 'komut' && (d.tamam && !d.oneri)) { const g = $('p-komut').querySelector('input'); if (g) g.value = ''; } ciz(); $('p-komut').querySelector('[data-od=evet0]')?.focus(); }
  else if (d.is === 'rutin') { if (rutinBekleyen) rutinSonuc[rutinBekleyen] = d; rutinBekleyen = null; ciz(); }
  else if (!d.tamam && d.yazi) { haber(d.yazi); ciz(); }
}
function izle() { if (sekme === 'anahtar' && !document.hidden) yolla({ is: 'izle', ne: 'anahtar', basili: bas }, true); }

/* ---------- Basılı anahtar ---------- */
const T = $('tut'); let bas = false, nabiz = null, bekleme = null;
const kademe = () => K?.kademeler[D?.erisim.tepki ?? 0], acikMi = (k) => !!H?.arac?.ozellik?.[k]?.acik;
function neden() {
  if (!D) return 'Araca bağlanıyor'; const a = D.erisim.anahtar;
  if (D.locked) return 'Araç kilitli. Sürüş ekranında START’a bas';
  return tarama.yon !== 'geri' && a.engel[0] || null;                       // geri giderken engeli araç basınca sorar
}
function tut() {
  if (bas) return; bas = true; sorulan = null; T.classList.add('basili');
  if (D && !D.erisim.kenarOnay && !neden()) { yolla({ is: 'kenarOnay' }); surucu(); return; }      // bu basış yalnız onaylar, araç bırakıp yeniden basınca gider
  const n = neden(); if (n) { sorulan = n; surucu(); return; }
  bekleme = setTimeout(() => {
    bekleme = null; if (!yolla({ is: 'anahtarBas', yon: tarama.yon })) return;
    nabiz = setInterval(() => yolla({ is: 'tut' }, true), 100);
  }, kademe()?.bekle_ms ?? 0);
  surucu();
}
function nabizDur() { clearInterval(nabiz); clearTimeout(bekleme); nabiz = bekleme = null; }
function birak(sessiz) { if (!bas) return; bas = false; nabizDur(); T.classList.remove('basili'); yolla({ is: 'birak' }, true); izle(); if (!sessiz) surucu(); }
T.addEventListener('pointerdown', (ev) => { if (ev.button > 0) return; ev.preventDefault(); try { T.setPointerCapture(ev.pointerId); } catch { /* işaretçi bitmiş */ } T.focus(); tut(); });
for (const o of ['pointerup', 'pointercancel', 'lostpointercapture', 'blur']) T.addEventListener(o, () => birak());
T.addEventListener('contextmenu', (ev) => ev.preventDefault());
/* Bluetooth anahtar klavye gibi davranır: tek anahtarda boşluk ve Enter sürer; iki anahtarda Enter yönü değiştirir, boşluk sürer */
const surer = (k) => k === ' ' || (k === 'Enter' && ayar.anahtar === 1);
addEventListener('keydown', (ev) => {
  if (ev.key === 'Escape') { ev.preventDefault(); dur(); return; }
  if (sekme !== 'anahtar' || !D || (document.activeElement !== T && document.activeElement !== document.body)) return;
  if (surer(ev.key)) { ev.preventDefault(); if (!ev.repeat) tut(); } else if (ev.key === 'Enter') { ev.preventDefault(); if (!ev.repeat && !bas) { tarama.ileri(performance.now()); sorulan = null; ciz(); } }
});
addEventListener('keyup', (ev) => { if (surer(ev.key)) birak(); });
addEventListener('blur', () => birak()); addEventListener('pagehide', () => birak()); document.addEventListener('visibilitychange', () => (document.hidden ? birak() : izle()));
function dur() { birak(true); fetch('/api/dur', { method: 'POST' }).then((y) => haber(y.ok ? 'STOP verildi. Sürüş ekranında START’a basınca açılır.' : 'STOP iletilemedi, yeniden bas'), () => haber('STOP iletilemedi, yeniden bas')); surucu(); }
$('stop').onclick = dur;

let sira = null, bitti = null;
function surucu() {
  $('surucu').hidden = !K; if (!K) return;
  const a = D?.erisim.anahtar, surulur = sekme === 'anahtar' && acikMi('anahtar_surus'), gider = !!a && a.durum !== 'kapali', y = $('kosYazi'); T.hidden = !surulur;
  if (a) { if (sira !== null && a.sira !== sira) { bitti = a.neden; nabizDur(); } sira = a.sira; if (gider) bitti = null; }
  const onay = !!D && !D.erisim.kenarOnay, n = neden();
  const m = !surulur ? 'STOP her sekmede çalışır' : gider ? `Gidiyor, en çok ${Math.ceil(a.kalan ?? 0)} sn daha` : sorulan || n || (onay ? 'Düşme sensörü yok: merdiveni ve masa kenarını görmez' : bitti || 'Bırakınca araç durur');
  y.setAttribute('aria-live', gider ? 'off' : 'polite'); if (y.textContent !== m) y.textContent = m;
  T.setAttribute('aria-disabled', String(!!n && !gider));
  const t = gider ? 'Bırakınca durur' : onay && !n ? 'Yakında kenar yok' : `Basılı tut, ${GIT[tarama.yon]}`; if (T.textContent !== t) T.textContent = t;
}

/* ---------- Bölümler ---------- */
function bolum(ad, veri, kur) {
  const i = JSON.stringify(veri); if (imza[ad] === i) return; imza[ad] = i;
  const yer = $('p-' + ad), od = yer.contains(document.activeElement) ? document.activeElement.dataset.od : null; yer.replaceChildren(...[kur()].flat(9).filter(Boolean));
  if (od) yer.querySelector(`[data-od="${CSS.escape(od)}"]`)?.focus();
}
const bas_ = (h, ...p) => e('div.bas', {}, e('h2', {}, h), p.map((x) => e('p', {}, x)));
const dugme = (ad, tikla, sinif = 'ikincil', oz = {}) => e(`button.${sinif}`, { type: 'button', onclick: tikla, 'data-od': ad, ...oz }, ad);
/* Tek seçimli düğme dizisi: ok tuşlarıyla gezilir */
const oklar = (ev) => { const y = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[ev.key]; if (!y) return; ev.preventDefault(); const l = [...ev.currentTarget.querySelectorAll('[role=radio]')], n = l[(l.indexOf(document.activeElement) + y + l.length) % l.length]; n.focus(); n.click(); };
const secim = (ad, no, l, secili, f) => e('fieldset', {}, e('legend', { id: `l-${no}` }, ad), e('div.secenek', { role: 'radiogroup', 'aria-labelledby': `l-${no}`, onkeydown: oklar },
  l.map(([v, y]) => e('button', { type: 'button', role: 'radio', 'aria-checked': String(v === secili), tabindex: v === secili ? 0 : -1, 'data-od': `${no}${v}`, onclick: (ev) => { f(v); if (ev.detail) T.focus({ preventScroll: true }); } }, y))));

function anahtar() {
  const uz = D?.erisim.enUzun ?? 0;
  bolum('anahtar', [ayar, uz, K.uzunlar], () => [
    bas_('Bir anahtarla aracı sür', ayar.anahtar === 1 ? 'Yönler sırayla yanar. İstediğin yanınca basılı tut, araç yavaşça gider. Bırakınca durur.' : 'Birinci anahtar yönü değiştirir, ikinciyi basılı tutunca araç yavaşça gider. Bırakınca durur.'),
    e('div.yonler', { role: 'radiogroup', 'aria-label': 'Yön', onkeydown: oklar }, Object.entries(YON).map(([k, [ad, d]]) => e('button', { type: 'button', role: 'radio', 'data-yon': k, 'data-od': `y-${k}`, onclick: (ev) => { if (bas) return; tarama.sec(k, performance.now()); sorulan = null; yonler(); surucu(); if (ev.detail) T.focus({ preventScroll: true }); } }, svg(d), ad))),
    secim('Kaç anahtar var?', 'anahtar', [[1, 'Bir'], [2, 'İki']], ayar.anahtar, (v) => ayarla('anahtar', v)),
    ayar.anahtar === 1 && secim('Yön ne kadar yanık kalsın?', 'tarama', [[1000, '1 sn'], [1500, '1,5 sn'], [2500, '2,5 sn']], ayar.tarama, (v) => ayarla('tarama', v)),
    secim('Bir basışta en uzun gidiş', 'uzun', K.uzunlar.map((s) => [s, `${s} sn`]), uz, (sn) => yolla({ is: 'enUzun', sn })),
    e('p.soluk', {}, ayar.anahtar === 1 ? 'Klavye gibi davranan her Bluetooth anahtar olur: boşluk ya da Enter gönderen.' : 'Klavye gibi davranan her Bluetooth anahtar olur: Enter yönü değiştirir, boşluk sürer.'),
    e('p.soluk', {}, 'Baş hareketiyle sürüş ve sesli komut, iPhone’daki Zifyr uygulamasındadır.')]);
  yonler();
}
function yonler() { for (const b of $('p-anahtar').querySelectorAll('[data-yon]')) { const s = b.dataset.yon === tarama.yon; b.setAttribute('aria-checked', String(s)); b.tabIndex = s ? 0 : -1; } }

const oyun = new Oyun(); let kare = 0;
function oyunAdim() { kare = 0; const h = oyun.hal, n = oyun.sureler.length; oyun.adim(performance.now()); if (oyun.hal !== h || oyun.sureler.length !== n) ciz(); if (sekme === 'tepki' && ['bekle', 'yandi'].includes(oyun.hal)) kare = requestAnimationFrame(oyunAdim); }
function oyunBas(ev) {
  if (ev.type === 'keydown' && (ev.repeat || ![' ', 'Enter'].includes(ev.key))) return; if (ev.button > 0) return; ev.preventDefault(); const t = performance.now();
  if (['hazir', 'bitti'].includes(oyun.hal)) oyun.basla(t); else oyun.dokun(t);
  if (!kare) kare = requestAnimationFrame(oyunAdim); ciz();
}
const OYUN = { hazir: ['Oyunu başlat', 'Kutu beyaza dönünce dokun'], bekle: ['Bekle', 'Kutu beyaza dönünce dokun'], yandi: ['Şimdi dokun', ''], bitti: ['Yeniden oyna', ''] };
function tepki() {
  const sec = D?.erisim.tepki ?? 0, s = oyun.sonuc, o = s === null ? null : oner(s, K.kademeler), n = oyun.sureler.length, [b, alt] = OYUN[oyun.hal];
  bolum('tepki', [oyun.hal, n, oyun.erken, sec, K.kademeler], () => {
    const yer = e('button.oyunyer', { type: 'button', 'data-hal': oyun.hal, 'data-od': 'oyun', 'data-basma': 'yok', onpointerdown: oyunBas, onkeydown: oyunBas }, e('b', {}, b), e('span', {}, oyun.erken ? 'Erken dokundun, bu tur yeniden' : alt));
    return e('div.genislik', {}, bas_('Aracı kendi tepki hızına uydur', 'Oyun beş turdur. Sonunda sana uyan desteği önerir, seçimi sen yaparsın.'), yer,
      e('p.soluk', { role: 'status' }, s === null ? (oyun.hal === 'hazir' ? '' : `Tur ${Math.min(n + 1, TUR)} / ${TUR}`) : `Ortanca süren ${tr(s / 1000, 2)} sn. Sana uyan destek: ${KADEME[o]}`),
      o !== null && o !== sec && e('div.sira', {}, dugme('Önerilen desteği seç', () => yolla({ is: 'tepki', kademe: o }), 'ana')),
      e('div.blok', {}, e('h2', { id: 'l-kademe' }, 'Destek'), e('p.soluk', {}, 'Desteği araç dururken azaltabilirsin. Fren hiçbir düzeyde zayıflamaz.'),
        e('div.kademeler', { role: 'radiogroup', 'aria-labelledby': 'l-kademe', onkeydown: (ev) => { const y = { ArrowDown: 1, ArrowUp: -1 }[ev.key]; if (!y) return; ev.preventDefault(); const l = [...ev.currentTarget.children]; l[(l.indexOf(document.activeElement) + y + l.length) % l.length].focus(); } }, K.kademeler.map((k, i) => e('button', { type: 'button', role: 'radio', 'aria-checked': String(i === sec), 'data-od': `k${i}`, onclick: () => i !== sec && yolla({ is: 'tepki', kademe: i }) }, e('i', { 'aria-hidden': 'true' }),
          e('span', {}, e('b', {}, KADEME[i]), e('small', {}, k.tavan === null ? 'Araç her zamanki gibi sürülür' : `En çok ${tr(k.tavan * 3.6)} km/sa. Uyarı ve fren daha erken gelir, anahtar ${tr(k.bekle_ms / 1000, 2)} sn basılı kalınca çalışır`)))))),
      e('p.soluk', {}, 'Bu bir oyundur, sağlık değerlendirmesi değildir. Süren bu telefonda kalır, saklanmaz ve araca gönderilmez.'));
  });
}

const soyle = (metin) => { metin = metin.trim(); if (!metin || bekleyen) return; if (yolla({ is: 'komut', metin })) { bekleyen = true; yanit = null; ciz(); } };
function komut() {
  const en = window.ZDIL?.dil === 'en';
  if (!$('p-komut').firstChild || imza.komut !== JSON.stringify([K.komutlar, en])) bolum('komut', [K.komutlar, en], () => {
    const g = e('input', { id: 'soz', type: 'text', maxLength: 120, autocomplete: 'off', enterKeyHint: 'send', 'data-od': 'soz' });
    return e('div.genislik', {}, bas_('Araca ne yapacağını yaz', 'Kendi sözlerinle yazabilirsin. Araç emin olmadığında önce sorar.'),
      e('form', { onsubmit: (ev) => { ev.preventDefault(); if (g.value.trim()) soyle(g.value); else haber('Önce bir komut yaz'); } }, e('label', { htmlFor: 'soz' }, 'Komut'), e('div.yaz', {}, g, e('button.ana', { type: 'submit', 'data-od': 'yolla' }, 'Yolla'))),
      e('div.yanit', { role: 'status' }),
      e('div.blok', {}, e('h2', {}, 'Yapabildikleri'), e('p.soluk', {}, 'Komutla araç yürütülmez, kilit açılmaz, hız artmaz. “Dur” her cümlede STOP’a basar.'),
        K.komutlar.length ? K.komutlar.map((k) => e('div.satir', {}, e('span', {}, k.ad, e('small', { lang: en ? 'en' : 'tr', 'data-dil': 'yok' }, `“${en ? k.sozEn : k.soz}”`)), e('button.ikincil', { type: 'button', 'data-od': `k-${k.id}`, 'aria-label': k.ad, onclick: () => { soyle(k.soz); scrollTo({ top: 0, behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth' }); } }, 'Yap'))) : e('p', {}, 'Bu araçta komutla yapılabilen bir iş yok.')));
  });
  const y = yanit, i = JSON.stringify([bekleyen, y]), yer = $('p-komut').querySelector('.yanit'); if (yer.dataset.i === i) return; yer.dataset.i = i;
  yer.replaceChildren(...(bekleyen ? [e('p.soluk', {}, 'Araca soruluyor')] : !y ? [] : y.oneri ? [e('p', {}, y.oneri.length > 1 ? 'Hangisini demek istedin?' : 'Bunu mu demek istedin?'), e('div.sira', {},
    y.oneri.map((o, n) => dugme(o.ad, () => { if (yolla({ is: 'onay', no: y.no, komut: o.id })) { bekleyen = true; ciz(); } }, y.oneri.length === 1 ? 'ana' : 'ikincil', { 'data-od': `evet${n}` })), dugme('Vazgeç', () => { yolla({ is: 'vazgec' }); yanit = null; ciz(); $('soz').focus(); }, 'metin'))] : [e(y.tamam ? 'p' : 'p.hata', {}, y.yazi)]));
}

const NE = { aksam: 'Sen isteyince. Siri ve sesli komutla da çalışır.', sarj: 'Şarj bitince kendiliğinden.', kapanis: 'Araç kapanınca kendiliğinden.' };
function rutin() {
  bolum('rutin', [K.rutinler, K.profil, K.profiller, rutinSonuc, rutinBekleyen], () => e('div.genislik', {}, bas_('Birkaç işi tek seferde yaptır', 'Rutin aracı yürütemez, kilidi açamaz, hız sınırını yükseltemez.'),
    K.rutinler.map((r) => { const s = rutinSonuc[r.id], bos = !r.adim.some((a) => a.acik); return e('div.blok', {}, e('h2', { id: `r-${r.id}` }, r.ad), e('p.soluk', {}, NE[r.id]),
      r.adim.map((a) => [e('button.acma', { type: 'button', role: 'switch', 'aria-checked': String(a.acik), 'data-od': `${r.id}-${a.id}`, onclick: () => yolla({ is: 'rutinAyar', ad: r.id, adim: a.id, acik: !a.acik }) }, e('span', {}, a.ad), e('i', { 'aria-hidden': 'true' })),
        a.id === 'profil' && a.acik && (K.profiller.length ? e('select.sec', { 'aria-label': 'Sürücü profili', 'data-od': 'profil', onchange: (ev) => yolla({ is: 'rutinProfil', id: ev.target.value || null }) }, e('option', { value: '', selected: !K.profil }, 'Profil seç'), K.profiller.map((p) => e('option', { value: p.id, selected: p.id === K.profil, 'data-dil': 'yok' }, p.ad))) : e('p.soluk', {}, 'Kayıtlı sürücü profili yok. Sürüş ekranındaki Ayarlar’dan ekleyebilirsin.'))]),
      !r.kendi && e('div.sira', {}, e('button.ana', { type: 'button', 'data-od': `c-${r.id}`, disabled: bos || !!rutinBekleyen, onclick: () => { if (yolla({ is: 'rutin', ad: r.id })) { rutinBekleyen = r.id; ciz(); } } }, rutinBekleyen === r.id ? 'Hazırlanıyor' : 'Şimdi hazırla')),
      !r.kendi && bos && e('p.soluk', {}, 'Önce bir adım seç.'), s && e(s.tamam ? 'p' : 'p.hata', { role: 'status' }, s.yazi)); })));
}

/* ---------- Sayfa ---------- */
const CIZ = { anahtar, tepki, komut, rutin }, OZ = { anahtar: 'anahtar_surus', tepki: 'yavas_tepki' };
function ciz() {
  if (!K || !H || son) return; $('sim').hidden = !H.sim;
  for (const s of SEKME) { const b = $('s-' + s); b.setAttribute('aria-selected', String(s === sekme)); b.tabIndex = s === sekme ? 0 : -1; $('p-' + s).hidden = s !== sekme; }
  if (OZ[sekme] && !acikMi(OZ[sekme])) bolum(sekme, 'yok', () => bas_('Bu araçta kullanılamaz', 'Gereken bir parça takılı değil. Hangisi olduğunu Tanılama → Bu araç gösterir.')); else CIZ[sekme]();
  surucu();
}
function sec(s, odak) { if (!SEKME.includes(s)) return; birak(); if (oyun.hal !== 'bitti') oyun.hal = 'hazir'; sekme = s; history.replaceState(null, '', '#' + s); sorulan = null; ciz(); izle(); if (odak) $('s-' + s).focus(); else if (s === 'anahtar') T.focus({ preventScroll: true }); $('s-' + s).scrollIntoView({ block: 'nearest', inline: 'center' }); }
for (const s of SEKME) $('s-' + s).onclick = (ev) => sec(s, !ev.detail);
document.querySelector('.sekme').addEventListener('keydown', (ev) => { const y = { ArrowRight: 1, ArrowLeft: -1 }[ev.key]; if (y) { ev.preventDefault(); sec(SEKME[(SEKME.indexOf(sekme) + y + SEKME.length) % SEKME.length], true); } });
addEventListener('hashchange', () => sec(location.hash.slice(1)));
if (SEKME.includes(location.hash.slice(1))) sekme = location.hash.slice(1);
window.ZDIL?.dinle(() => ciz());                          // örnek sözler seçilen dilde
setInterval(izle, 1000);
setInterval(() => { if (sekme !== 'anahtar' || !D) return; const a = D.erisim.anahtar; if (tarama.adim(performance.now(), bas || a.durum !== 'kapali' || D.locked)) { yonler(); if (!bas) sorulan = null; surucu(); } }, 50);
baglan();
