/* Zifyr yazılım güncelleme sayfası (pi/koruma_web.py). Tek ana eylem: paketi seç, sonra kur. Kendiliğinden hiçbir şey indirmez. */
const $ = (i) => document.getElementById(i);
let D = null, yolda = false, hata = '', bekler = 0, onceki = '', koptu = 0;
const UC = '/api/guncelleme';

async function istek(yol, secim = {}) {
  const r = await fetch(UC + yol, { cache: 'no-store', ...secim });
  const d = await r.json().catch(() => ({}));
  if (r.status === 401 || r.status === 403) { location.href = '/'; throw new Error(d.metin || 'Yetki yok'); }
  if ('surum' in d) D = d;
  if (!r.ok) throw new Error(d.metin || 'Araç isteği yapamadı. Yeniden dene.');
  return d;
}
async function yap(f) {
  hata = ''; yolda = true; ciz();
  try { await f(); } catch (e) { hata = e instanceof TypeError ? 'Araçla bağlantı koptu. Araca yaklaş ve yeniden dene.' : e.message; }
  yolda = false; ciz();
}
const gonder = (yol) => yap(() => istek(yol, { method: 'POST' }));

/* Dosya: ilerleme için XHR (fetch yükleme oranı vermez) */
const yukle = (dosya) => yap(() => new Promise((tamam, ret) => {
  const x = new XMLHttpRequest(); x.open('PUT', UC + '/paket');
  D.is = { adim: 'aliniyor', yuzde: 0 };
  x.upload.onprogress = (e) => { if (e.lengthComputable) { D.is = { adim: 'aliniyor', yuzde: Math.round(100 * e.loaded / e.total) }; ciz(); } };
  x.onerror = () => { D.is = { adim: 'bos' }; ret(new TypeError('ağ')); };
  x.onload = () => { let d = {}; try { d = JSON.parse(x.responseText); } catch { /* boş yanıt */ } if ('surum' in d) D = d; else D.is = { adim: 'bos' }; if (x.status === 200) tamam(); else ret(new Error(d.metin || 'Dosya aktarılamadı. Yeniden dene.')); };
  x.send(dosya);
}));

function ekran() {
  const a = D.is.adim, s = D.sonuc, sec = { yazi: 'Dosya seç', tap: () => $('dosya').click() }, bak = { yazi: 'Yeni sürüme bak', tap: () => gonder('/bak') };
  const son = s?.ne === 'geri' ? `${s.surum} kurulamadı: ${s.neden}. Araç önceki sürümüne döndü, ayarların duruyor.` : s?.ne === 'yedek' ? `Son sürüm açılamadı (${s.neden}). Araç yedek sürümüyle çalışıyor.` : '';
  if (koptu) return { b: 'Araç yeniden açılıyor', y: 'Bu sayfa kendiliğinden döner. Pil fişini çekme.' };
  if (!D.destek) return { b: `Sürüm ${D.surum}`, y: 'Bu kurulum telefondan güncellenemez. Bilgisayardan araca bağlanıp ./install.sh --iki-surum çalıştır, sonra bu sayfaya dön.' };
  if (!D.anahtar) return { b: `Sürüm ${D.surum}`, y: 'Araçta imza anahtarı yok. Paketin kimden geldiği doğrulanamadığı için güncelleme kapalı. Anahtarı bilgisayardan koyabilirsin (koruma.md).' };
  if (D.deneme) return { b: `Sürüm ${D.surum} sınanıyor`, y: 'Yaklaşık 10 saniye sürer, bu sırada sürüş kilitli. Sorun çıkarsa araç önceki sürümüne kendiliğinden döner.' };
  if (a === 'aliniyor') return { b: 'Paket araca aktarılıyor', y: 'Araca yakın dur ve bu sayfayı açık tut.', oran: D.is.yuzde };
  if (a === 'kuruluyor' || a === 'yeniden') return { b: `Sürüm ${D.is.surum} kuruluyor`, y: 'Elektrik kesilirse araç eski sürümüyle açılır.' };
  if (a === 'hazir') return { b: `Sürüm ${D.is.surum} hazır`, y: `${D.is.not ? `${D.is.not}\n\n` : ''}İmzası doğrulandı. Kurulum bir dakika kadar sürer, ayarların ve kayıtların kalır.`, engel: D.engel, ana: { yazi: 'Kur', tap: () => gonder('/kur'), kapali: D.engel.length > 0 }, ikinci: { yazi: 'Vazgeç', tap: () => gonder('/vazgec') } };
  return { b: s?.ne === 'kuruldu' ? `Sürüm ${D.surum} çalışıyor` : `Sürüm ${D.surum}`, y: son || (D.adres ? 'Araç internete bağlıysa yeni sürüme bakabilir. Değilse paketi telefonundan seç.' : 'Telefonuna indirdiğin .zfr paketini seç. İmzası doğrulanmadan kurulmaz.'), uyari: !!son, ana: D.adres ? bak : sec, ikinci: D.adres ? sec : null };
}
function yaz(el, y) { if (el.textContent !== y) el.textContent = y; }
function dugme(el, d) { el.hidden = !d; if (!d) return; yaz(el, d.yazi); el.disabled = yolda || !!d.kapali; el.onclick = d.tap; }
function ciz() {
  $('bekle').hidden = !!D; $('icerik').hidden = $('alt').hidden = !D; if (!D) return;
  const e = ekran();
  yaz($('baslik'), e.b); yaz($('yazi'), e.y);
  $('oran').hidden = e.oran == null; if (e.oran != null) $('oran').value = e.oran;
  $('hata').hidden = !hata; yaz($('hata'), hata);
  const en = (e.engel || []).join('\n'); $('engel').hidden = !en;
  if (en !== onceki) { onceki = en; $('engel').replaceChildren(...(e.engel || []).map((x) => Object.assign(document.createElement('li'), { textContent: x }))); }
  dugme($('ana'), e.ana); dugme($('ikinci'), e.ikinci);
  $('pil').hidden = !D.pilOlculmuyor; $('kartBas').hidden = $('kartlar').hidden = !D.kartlar.length && !!D.kartsiz;
  const k = JSON.stringify(D.kartlar);
  if (k !== ciz.k) { ciz.k = k; $('kartlar').replaceChildren(...(D.kartlar.length ? D.kartlar : [{ ad: 'Kartlar', surum: null, yok: true }]).map((x) => { const s = document.createElement('div'); s.append(Object.assign(document.createElement('dt'), { textContent: x.ad }), Object.assign(document.createElement('dd'), { textContent: x.yok ? 'Bağlı değil' : x.uyumsuz ? `${x.surum}, uyumsuz: sürüş kilitli` : x.surum || 'Yanıt yok' })); return s; })); }
  const don = D.onceki && D.is.adim === 'bos' && !D.deneme && !koptu;
  $('don').hidden = !don; if (don) { yaz($('don'), `Önceki sürüme dön (${D.onceki})`); $('don').disabled = yolda; }
}
$('don').onclick = () => { if (confirm(`Araç ${D.onceki} sürümüne dönsün mü? Ayarların ve kayıtların kalır.`)) gonder('/don'); };
$('dosya').onchange = () => { const f = $('dosya').files[0]; $('dosya').value = ''; if (f) yukle(f); };

async function tazele() {
  clearTimeout(bekler);
  if (!yolda && (!D || !document.hidden)) {
    try { await istek(''); koptu = 0; } catch (e) { if (e instanceof TypeError) { if (D) koptu = 1; else { $('bekle').hidden = true; $('icerik').hidden = false; yaz($('baslik'), 'Araca ulaşılamıyor'); yaz($('yazi'), 'Telefonun aracın Wi-Fi ağında mı, bak. Bağlanınca sayfa kendiliğinden açılır.'); dugme($('ana'), null); } } }
    if (D) ciz();
  }
  bekler = setTimeout(tazele, D && D.is.adim === 'bos' && !D.deneme && !koptu ? 3000 : 1000);
}
tazele();
