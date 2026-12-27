/* Zifyr Eğitim sayfası: bloklar, komut kartları, dersler, arıza oyunu, sınıf, bilgisayar bağı. Kurallar araçtadır (pi/egitim.py);
   burası gösterir, ister ve basılı düğmenin nabzını yollar. Nabız kesilince araç kendiliğinden durur. */
import { Duzenleyici, e, turu, deger } from './blok.js';
const $ = (id) => document.getElementById(id), SEKME = ['blok', 'kart', 'ders', 'ariza', 'sinif', 'bag'], KOSAN = ['blok', 'kart', 'sinif'];
const tr = (n, k = 1) => n.toLocaleString('tr-TR', { maximumFractionDigits: k });
const OZ = { blok: 'blok_kodlama', kart: 'komut_kartlari', ders: 'surus_dersleri', sinif: 'sinif_modu' };
let D = null, ws = null, sekme = 'blok', imza = {}, basili = null, bas = false, duz = null, son = false;

/* ---------- Bağ ---------- */
const HATA = 'Zifyr’e ulaşılamıyor. Araç açık mı, telefon aynı Wi-Fi’de mi? Yeniden deneniyor.';
function kopuk(m) { $('kopuk').textContent = m; $('kopuk').hidden = !m; }
function yolla(d) { if (ws?.readyState === 1) { ws.send(JSON.stringify(d)); return true; } haber('Bağlantı yok, istek gönderilemedi'); return false; }
async function yetkili() { try { const y = await fetch('/api/egitim', { cache: 'no-store' }); return y.status !== 401 && y.status !== 403; } catch { return true; } }
function baglan() {
  ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/egitim`);
  ws.onmessage = (m) => {
    const d = JSON.parse(m.data);
    if (d.type === 'egitim') { D = d; kopuk(''); $('bekle').hidden = true; ciz(); }
    else if (d.type === 'basildi') { if (d.neden) { birak(false); haber(d.neden[0]); } }
    else if (d.type === 'yanit' && d.neden) haber(d.neden);
    else if (d.type === 'bitti') son = true;
  };
  ws.onclose = async () => {
    birak(false); if (D) { D.kosu = null; surucu(); }
    if (son || !(await yetkili())) { son = true; kopuk('Bu sayfa yalnız araç sahibine açık.'); $('bekle').hidden = true; $('surucu').hidden = true; for (const s of SEKME) $('p-' + s).hidden = true; return; }
    kopuk(HATA); setTimeout(baglan, 1500);
  };
}
let haberT; function haber(m) { clearTimeout(haberT); $('haber').replaceChildren(e('div', {}, m)); haberT = setTimeout(() => $('haber').replaceChildren(), 5000); }
function sor(baslik, yazi, ad, f) { $('onayBas').textContent = baslik; $('onayYazi').textContent = yazi; $('onayVar').textContent = ad; $('onayVar').onclick = () => { $('onay').close(); f(); }; $('onay').showModal(); }
$('onayYok').onclick = () => $('onay').close();
const dugme = (ad, tikla, sinif = 'ikincil', oz = {}) => e(`button.${sinif}`, { type: 'button', onclick: tikla, 'data-od': ad, ...oz }, ad);
function bolum(ad, veri, kur) {
  const i = JSON.stringify(veri); if (imza[ad] === i) return; imza[ad] = i;
  const yer = $('p-' + ad), no = yer.contains(document.activeElement) ? document.activeElement.dataset.od : null; yer.replaceChildren(...[kur()].flat(9).filter(Boolean));
  if (no) yer.querySelector(`[data-od="${CSS.escape(no)}"]`)?.focus();
}
const bas_ = (h, ...p) => e('div.bas', {}, e('h2', {}, h), p.map((x) => e('p', {}, x)));

/* ---------- Basılı düğme ---------- */
const neden = () => {
  if (!D) return 'Araca bağlanıyor'; if (D.engeller.length) return D.engeller[0];
  if (sekme === 'blok' && !duz.p.length) return 'Önce bir blok ekle';
  if (sekme === 'kart' && D.kartlar.engel) return D.kartlar.engel;
  if (sekme === 'sinif' && !D.sinif.ogrenciler?.some((o) => o.yer)) return 'Sırada program yok'; return null;
};
function tut() {
  if (bas || D?.kosu) return; const n = neden(); if (n) { haber(n); return; }
  bas = true; $('tut').classList.add('basili');
  if (!yolla({ is: 'bas', tur: sekme, ...(sekme === 'blok' ? { program: duz.program() } : {}) })) { birak(false); return; }
  basili = setInterval(() => ws?.readyState === 1 && ws.send('{"is":"nabiz"}'), 120);
}
function birak(soyle = true) { if (!bas) return; bas = false; clearInterval(basili); $('tut').classList.remove('basili'); if (soyle && ws?.readyState === 1) ws.send('{"is":"birak"}'); }
const T = $('tut');
T.addEventListener('pointerdown', (ev) => { if (ev.button > 0) return; ev.preventDefault(); T.setPointerCapture(ev.pointerId); T.focus(); tut(); });
for (const o of ['pointerup', 'pointercancel', 'lostpointercapture', 'blur']) T.addEventListener(o, () => birak());
T.addEventListener('contextmenu', (ev) => ev.preventDefault());
T.addEventListener('keydown', (ev) => { if (ev.key === ' ' || ev.key === 'Enter') { ev.preventDefault(); if (!ev.repeat) tut(); } });
T.addEventListener('keyup', (ev) => { if (ev.key === ' ' || ev.key === 'Enter') birak(); });
addEventListener('blur', () => birak()); document.addEventListener('visibilitychange', () => document.hidden && birak());
$('stop').onclick = () => { birak(); if (ws?.readyState === 1) ws.send('{"is":"stop"}'); fetch('/api/dur', { method: 'POST' }).then((y) => haber(y.ok ? 'STOP verildi. Sürüş ekranında START’a basınca açılır.' : 'STOP iletilemedi'), () => haber('STOP iletilemedi, araca ulaşılamıyor')); };
function surucu() {
  const acik = !!D && KOSAN.includes(sekme) && D.ozellik[OZ[sekme]] && (sekme !== 'sinif' || D.sinif.acik); $('surucu').hidden = !acik && !D?.kosu; if ($('surucu').hidden) return;
  const k = D.kosu, n = k ? null : neden(), s = D.son?.tur === sekme ? D.son : null;
  $('kosYazi').textContent = k ? `Çalışıyor, ${tr(k.gecen, 0)} / ${k.sure} sn` : n || (s ? [s.sonuc.neden, s.sonuc.not].filter(Boolean).join('. ') : 'Düğmeyi bırakınca araç durur');
  T.setAttribute('aria-disabled', String(!!n)); T.textContent = k ? 'Bırakınca durur' : bas && s ? 'Bitti, bırakabilirsin' : sekme === 'sinif' ? 'Basılı tut, sıradakini çalıştır' : 'Basılı tut, çalıştır';
}

/* ---------- Bölümler ---------- */
const ORNEK = [{ b: 'ileri', cm: 100 }, { b: 'eger', cm: 80, ic: [{ b: 'dur' }], degilse: [] }, { b: 'isik', renk: 'beyaz' }];
function blok() {
  if (!duz) duz = new Duzenleyici($('p-blok'), { kayit: 'zifyr-blok', ornek: ORNEK, degisti: () => D && surucu(), soyle: haber });
  const k = D.kosu?.tur === 'blok' ? D.kosu : null, s = !k && D.son?.tur === 'blok' ? D.son : null; duz.kosu(k ? k.no : null, k ? k.yer : s ? s.yer : null, !!k);
}
function kart() {
  const K = D.kartlar, ad = Object.fromEntries(K.liste.map((x) => [x.no, x.ad])), k = D.kosu?.tur === 'kart' ? D.kosu : null, s = !k && D.son?.tur === 'kart' ? D.son : null, y = (k || s)?.kartlar;
  bolum('kart', [K, y, !!k, k?.no], () => e('div.genislik', {}, bas_('Kartları yola diz, araç sırayla yapsın', 'Araç düz gider, kartın yanına gelince üstündeki işi yapar. Ekran gerekmez, en çok sekiz kart.'),
    e('div.blok', {}, e('h2', {}, y ? (k ? 'Yapılan kartlar' : 'Son koşuda yapılanlar') : 'Kameranın gördüğü'), e('div.gorunen', { 'aria-live': 'polite' }, y ? (y.length ? y.map((n) => e('b', {}, ad[n])) : e('p.soluk', {}, 'Henüz kart yok')) : K.gorunen.length ? K.gorunen.map((g) => e('b', {}, `${ad[g.no]}, ${tr(g.m)} m`)) : e('p.soluk', {}, K.engel || 'Kart görünmüyor. Kartı aracın önüne, 1–2 metreye dik koy.'))),
    e('div.blok', {}, e('h2', {}, 'Nasıl dizilir'), e('ol.adimlar', {}, ['Kartları yazdır, kartona yapıştır, dik dursun. Yere yatırma, kamera yerden 5 cm yüksekte.', 'İlk kartı aracın 1–2 metre önüne, yolun 30–50 cm kenarına koy.', 'Sonraki kartları yaklaşık 1 metre arayla, yüzü gelen araca bakacak biçimde diz.', 'Dönüş kartından sonra aracın dönüp gideceği yeri boş bırak. Üç metre kart görmezse durur.'].map((m) => e('li', {}, m)))),
    e('div.blok', {}, e('h2', {}, 'Kartlar'), K.liste.map((x) => e('div.satir', {}, e('span', {}, x.ad), e('b', { translate: 'no' }, `kart-${x.no}`))), e('p.soluk', {}, 'Baskı dosyaları projenin isaretler klasöründe. %100 ölçekle yazdır.'))));
}
function sonucKutu(s) {
  return e('div.sonuc', {}, e('b', {}, s.gecti ? 'Geçtin' : 'Bir daha dene'), s.neden && e('p', {}, s.neden), s.olculen.length > 0 && e('dl', {}, s.olculen.map((o) => e('div', {}, e('dt', {}, o.ad), e('dd' + (o.tamam === false ? '.uy' : ''), {}, `${tr(o.deger)}${o.birim === '°' ? '' : ' '}${o.birim}`.trim(), o.sinir && e('small', {}, o.sinir))))));
}
function ders() {
  const a = D.ders;
  bolum('ders', [D.dersler, a], () => e('div.genislik', {}, bas_('Üç derste aracı tanı', 'Sen sürersin, araç ölçer. Dersi başlat, sürüş ekranına geç, bitince sonuca buradan bak. Sınırlar tahmindir, gerçek araçta denendikçe değişebilir.'),
    D.dersler.map((d) => { const s = a?.ders === d.id; return e('div.blok', {}, e('h2', {}, d.ad), e('p.soluk', {}, `${d.ne} ${d.hazirlik}`),
      s && e('ol.adimlar', {}, d.adimlar.map((m, i) => e('li' + (i < a.adim ? '.oldu' : i === a.adim ? '.simdi' : ''), i === a.adim ? { 'aria-current': 'step' } : {}, m))), !s && d.son && sonucKutu(d.son),
      e('div.sira', {}, s ? [e('a.ana', { href: '/' }, 'Sürüş ekranına geç'), dugme('Dersi bırak', () => yolla({ is: 'dersBirak' }))] : dugme(d.son ? 'Yeniden dene' : 'Dersi başlat', () => yolla({ is: 'ders', id: d.id }), 'ikincil', { 'data-od': 'ders-' + d.id, disabled: !!a }))); })));
}
function ariza() {
  const o = D.oyun;
  bolum('ariza', o, () => {
    if (!o.var) return bas_('Arıza oyunu yalnız benzetimde açılır', 'Gerçek araçta uydurma arıza gösterilmez, gerçek arızayla karışmasın. Oyunu bilgisayardaki benzetimde aç.');
    if (!o.acik) return [bas_('Bir parça gizlice bozuk, bul', 'Arıza kodlarına bak, doğru yerleri ölç, bozuk parçayı söyle. İlk iki ölçüm bedava, sonra her ölçüm 8 puan, her yanlış tahmin 25 puan götürür.'), e('p.soluk', {}, 'Arızalar uydurmadır. Aracın kendi arızalarına ve ayarlarına dokunmaz, araç yürürse oyun kapanır.'), e('div.sira', {}, dugme('Oyuna başla', () => yolla({ is: 'arizaBasla' }), 'ana'))];
    const s = o.sonuc;
    return [e('p.oyun', {}, 'Oyun: bu arıza uydurma, aracında arıza yok'), s && e('div.sonuc', { role: 'status' }, e('b', {}, s.tur === 'buldu' ? `Buldun: ${s.ad}` : `Yanıt: ${s.ad}`), e('p', {}, s.neden), e('div.sira', {}, dugme('Yeni arıza', () => yolla({ is: 'arizaBasla' }), 'ana'), dugme('Oyunu kapat', () => yolla({ is: 'arizaKapat' })))),
      e('div.puan', {}, e('b', {}, String(o.puan)), e('span', {}, 'puan'), !s && o.bedava > 0 && e('span.soluk', {}, `${o.bedava} ölçüm bedava`)),
      e('div.blok', {}, e('h2', {}, 'Arıza kodları'), o.kodlar.map((k) => e('div.satir', {}, e('span', {}, k.metin), e('b', { translate: 'no' }, k.kod)))),
      e('div.blok', {}, e('h2', {}, 'Ölç'), o.olcumler.map((m) => e('div.satir', {}, e('span', {}, m.ad, e('small', {}, m.deger ? `Sağlam araçta: ${m.saglam}` : m.nasil)), m.deger ? e('b', {}, m.deger) : !s && dugme('Ölç', () => yolla({ is: 'arizaOlc', id: m.id }), 'ikincil', { 'data-od': 'olc-' + m.id, 'aria-label': `Ölç: ${m.ad}` })))),
      !s && e('div.blok', {}, e('h2', {}, 'Bozuk parça hangisi?'), e('div.parcalar', {}, o.parcalar.map((p) => { const y = o.yanlis.includes(p.id); return e('button' + (y ? '.yanlis' : ''), { type: 'button', disabled: y, 'data-od': 'parca-' + p.id, onclick: () => yolla({ is: 'arizaTahmin', id: p.id }) }, p.ad); })),
        e('div.sira', {}, dugme('Yanıtı göster', () => sor('Yanıt gösterilsin mi?', 'Bu turdan puan alamazsın.', 'Yanıtı göster', () => yolla({ is: 'arizaGoster' })), 'metin'), dugme('Oyunu kapat', () => yolla({ is: 'arizaKapat' }), 'metin')))];
  });
}
const DURUM = { bos: 'Program göndermedi', sirada: 'Sırada', calisiyor: 'Çalışıyor', bitti: 'Bitti' };
/* Her parça ayrı yazı düğümü: çeviri bütün satırı değil parçaları görür */
const ozetle = (p) => [p.bloklar.slice(0, 4).map((b, i) => [i ? ', ' : '', turu(b).ad, ' ', deger(b)]), p.bloklar.length > 4 && '…'];
function sinif() {
  const s = D.sinif, k = D.kosu?.tur === 'sinif';
  bolum('sinif', [s, k], () => {
    if (!s.acik) return [bas_('Her öğrenci program yazsın, araç sırayla çalıştırsın', 'Öğrenciler kendi telefonundan katılır, blok dizip gönderir. Sen düğmeyi basılı tutunca sıradaki çalışır, bırakınca araç durur.', 'Ad sorulmaz, takma adı araç verir. Sınıf kapanınca her şey silinir.'), e('div.sira', {}, dugme('Sınıfı aç', () => yolla({ is: 'sinifAc' }), 'ana'))];
    const kare = s.kare && new DOMParser().parseFromString(s.kare, 'image/svg+xml').documentElement; if (kare) { kare.setAttribute('role', 'img'); kare.setAttribute('aria-label', 'Sınıfa katılma kare kodu'); }
    const secenek = (ad, liste, simdi, f) => e('div.secenek', { role: 'radiogroup', 'aria-label': ad }, liste.map(([v, m]) => e('button', { type: 'button', role: 'radio', 'aria-checked': String(v === simdi), 'data-od': `${ad}-${v}`, onclick: () => yolla({ is: 'sinifAyar', ...f(v) }) }, m)));
    return [e('div.katil', {}, kare, e('div', {}, e('p.soluk', {}, 'Kare kodu okut ya da aynı Wi-Fi’de bu adresi aç'), s.adres && e('p', { translate: 'no' }, s.adres.replace(/^https?:\/\//, '')), e('p.no', { translate: 'no' }, s.kod.replace(/(...)/, '$1 ')))),
      e('div.satir', {}, e('span', {}, 'Program süresi'), secenek('Süre', s.sureler.map((x) => [x, `${x} sn`]), s.sure, (v) => ({ sure: v }))), e('div.satir', {}, e('span', {}, 'En yüksek hız'), secenek('Hız', [['yavas', 'Yavaş'], ['orta', 'Orta']], s.hiz, (v) => ({ hiz: v }))),
      e('div.blok', {}, e('h2', {}, 'Öğrenciler'), s.ogrenciler.length ? s.ogrenciler.map((o) => e('div.ogr', {}, e('span', {}, o.yer ? `${o.yer}. ${o.ad}` : o.ad, e('small', {}, o.program ? ozetle(o.program) : o.sonuc ? o.sonuc.neden : DURUM[o.durum])),
        o.yer > 1 && dugme('Öne al', () => yolla({ is: 'sinifOne', id: o.id }), 'metin', { 'data-od': 'one-' + o.id }), o.yer && dugme('Sıradan al', () => yolla({ is: 'sinifSil', id: o.id }), 'metin', { 'data-od': 'sil-' + o.id }),
        o.durum !== 'calisiyor' && dugme('Çıkar', () => sor(`${o.ad} sınıftan çıkarılsın mı?`, 'Gönderdiği program silinir. Kodla yeniden katılabilir.', 'Çıkar', () => yolla({ is: 'sinifCikar', id: o.id })), 'metin', { 'data-od': 'cik-' + o.id }))) : e('p.soluk', {}, 'Henüz katılan yok. Kodu tahtaya yaz ya da kare kodu göster.')),
      e('div.sira', {}, dugme('Sınıfı kapat', () => sor('Sınıf kapatılsın mı?', 'Öğrenciler çıkar, gönderdikleri programlar silinir.', 'Sınıfı kapat', () => yolla({ is: 'sinifKapat' }))))];
  });
}
function bag() {
  const p = D.program;
  bolum('bag', [p, D.ozellik.ros_koprusu], () => e('div.genislik', {}, bas_('Bilgisayardan sür: Python ve ROS 2', 'Araçtaki düğmeyle açılan 6 haneli kodla bağlanılır. Hız en düşük moddadır, STOP ve asistan her zaman üsttedir.'),
    e('div.satir', {}, e('span', {}, 'Durum'), e('b', { role: 'status' }, p.bagli ? 'Bir program bağlı' : 'Bağlı program yok')),
    e('div.satir', {}, e('span', {}, 'Programa kamera izni', e('small', {}, 'Bağlı program kamera görüntüsünü de alır. Araç kapanınca izin kalkar.')), dugme(p.kamera ? 'İzni kaldır' : 'İzin ver', () => yolla({ is: 'kamera', on: !p.kamera }), 'ikincil', { 'data-od': 'kamera', 'aria-pressed': String(p.kamera) })),
    e('div.blok', {}, e('h2', {}, 'Bağlanmak için'), e('p.soluk', {}, 'Bilgisayarda, projenin program klasöründe:'), e('code.komut', { translate: 'no', tabIndex: 0 }, `python3 zifyr.py esles ${location.host} 123456\npython3 ornekler/ilk_surus.py\npython3 ros_kopru.py`), e('p.soluk', {}, 'Son satır ROS 2 köprüsüdür: sensörler ve kamera konu olarak yayınlanır, cmd_vel istekleri aynı sınırlardan geçer. ROS 2 ayrıca kurulmalıdır.'))));
}

/* ---------- Sayfa ---------- */
const CIZ = { blok, kart, ders, ariza, sinif, bag };
function ciz() {
  $('sim').hidden = !D.sim; blok();
  for (const s of SEKME) { $('s-' + s).setAttribute('aria-selected', String(s === sekme)); $('s-' + s).tabIndex = s === sekme ? 0 : -1; $('p-' + s).hidden = s !== sekme; }
  if (OZ[sekme] && !D.ozellik[OZ[sekme]]) { if (sekme !== 'blok') bolum(sekme, 'yok', () => bas_('Bu araçta kullanılamaz', 'Gereken bir parça takılı değil. Hangisi olduğunu Tanılama → Bu araç gösterir.')); } else CIZ[sekme]();
  surucu();
}
function sec(s, odak) { if (!SEKME.includes(s)) return; birak(); sekme = s; history.replaceState(null, '', '#' + s); if (D) ciz(); if (s === 'kart') izle(); if (odak) $('s-' + s).focus(); $('s-' + s).scrollIntoView({ block: 'nearest', inline: 'center' }); }
function izle() { if (sekme === 'kart' && !document.hidden && ws?.readyState === 1) ws.send('{"is":"izle"}'); }
setInterval(izle, 1000);
for (const s of SEKME) $('s-' + s).onclick = () => sec(s);
document.querySelector('.sekme').addEventListener('keydown', (ev) => { const y = { ArrowRight: 1, ArrowLeft: -1 }[ev.key]; if (y) { ev.preventDefault(); sec(SEKME[(SEKME.indexOf(sekme) + y + SEKME.length) % SEKME.length], true); } });
addEventListener('hashchange', () => sec(location.hash.slice(1)));
if (SEKME.includes(location.hash.slice(1))) sekme = location.hash.slice(1);
baglan();
