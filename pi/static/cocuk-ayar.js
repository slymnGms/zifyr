/* Zifyr çocuk modu: sahibin ayar sayfası. Sınırları ve PIN'i araç denetler (pi/cocuk.py). */
const $ = (i) => document.getElementById(i), sa = (k) => `${Math.floor(k / 60)}:${String(k % 60).padStart(2, '0')}`;
let D, sira = 0, acildi = false;

async function iste(yol, govde) {
  const no = ++sira; let d;
  try {
    const y = await fetch(yol, govde === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(govde) });
    if (y.status === 401) return location.replace('/');
    d = await y.json();
  } catch { d = { hata: 'ag', metin: 'Araca ulaşılamıyor. Telefonun aracın Wi-Fi ağında mı, kontrol et.' }; }
  if (d.hata && govde === undefined) { $('ag').textContent = d.metin; $('ag').hidden = false; $('bekle').hidden = !!D; }
  if (d.tamam) { $('ag').hidden = true; if (no === sira) { D = d; ciz(); } }
  return d;
}
const secim = (ad, l) => l.map(({ v, yazi, alt, sec }) => { const x = document.createElement('label'), g = document.createElement('input'), s = document.createElement('span'); g.type = 'radio'; g.name = ad; g.value = v; g.checked = !!sec; s.append(yazi); if (alt) { const k = document.createElement('small'); k.textContent = alt; s.append(k); } x.append(g, s); return x; });

function ciz() {
  if (D.cocuk) return location.replace('/');                          // bu telefon çocukta
  $('bekle').hidden = true; $('yeni').hidden = !!D.mod; $('acik').hidden = !D.mod; $('pinDeg').hidden = !D.pinVar || !!D.mod; $('pinUnut').hidden = !D.pinVar && !D.mod;
  if (!$('hizlar').children.length) {
    $('hizlar').append(...secim('hiz', D.hizlar.map((k, i) => ({ v: i, yazi: `${k}`, alt: 'km/sa', sec: i === 0 }))));
    $('sureler').append(...secim('dakika', D.dakikalar.map((k, i) => ({ v: k, yazi: `${k} dk`, sec: i === 1 }))));
  }
  $('tekrarKutu').hidden = $('pinNot').hidden = D.pinVar; $('pinEtiket').textContent = D.pinVar ? 'PIN' : 'Yeni PIN';
  if (D.mod) {
    const kayip = !D.pinVar;                                         // kayıt bozuldu: PIN'le çıkılamaz, yol araçtaki düğme
    $('yonet').hidden = $('sureli').hidden = kayip; if (kayip && !acildi) $('pinUnut').open = acildi = true;
    $('aBaslik').textContent = kayip ? 'PIN kaydı okunamadı' : D.mod.doldu ? 'Çocuğun süresi doldu' : D.kilitli ? 'Araç durduruldu' : D.suruyor ? 'Çocuk sürüyor' : 'Çocuk modu açık';
    $('aKalan').textContent = sa(D.mod.kalan); $('aHiz').textContent = `En çok ${D.kmh} km/sa`; $('dur').hidden = D.kilitli; $('davetEt').hidden = kayip || D.mod.telefon || D.misafir;
  }
}
function hata(p, giris, metin) { p.textContent = metin; p.hidden = false; giris.setAttribute('aria-invalid', 'true'); giris.focus(); giris.select(); giris.classList.remove('salla'); void giris.offsetWidth; giris.classList.add('salla'); }
const pinler = document.querySelectorAll('input.kod');
for (const g of pinler) g.oninput = () => { g.removeAttribute('aria-invalid'); g.closest('form').querySelector('.hata').hidden = true; };
const dort = (g, p) => (/^\d{4}$/.test(g.value) ? g.value : (hata(p, g, 'PIN 4 rakamdan oluşur.'), null));
async function mesgul(form, is) { const l = [...form.querySelectorAll('button')]; l.forEach((b) => { b.disabled = true; }); try { return await is(); } finally { l.forEach((b) => { b.disabled = false; }); } }

$('yeni').onsubmit = (e) => {
  e.preventDefault(); const f = new FormData($('yeni')), pin = dort($('pin'), $('hata')); if (!pin) return;
  if (!D.pinVar && $('tekrar').value !== pin) return hata($('hata'), $('tekrar'), 'İki PIN aynı değil.');
  mesgul($('yeni'), async () => {
    if (!D.pinVar) { const o = await iste('/api/cocuk/pin', { pin }); if (o.hata) return hata($('hata'), $('pin'), o.metin); }
    const yer = f.get('yer'), o = await iste('/api/cocuk/basla', { pin, hiz: +f.get('hiz'), gaz: f.get('gaz'), dakika: +f.get('dakika'), yer });
    if (o.hata) return hata($('hata'), $('pin'), o.metin);
    for (const g of pinler) g.value = '';
    if (yer === 'bu') location.replace('/');
  });
};
const yonet = (yol, ek) => { const pin = dort($('aPin'), $('aHata')); if (pin) mesgul($('yonet'), async () => { const o = await iste(yol, { pin, ...ek }); if (o.hata) hata($('aHata'), $('aPin'), o.metin); else $('aPin').value = ''; }); };
$('uzat').onclick = () => yonet('/api/cocuk/uzat', { dakika: 10 });
$('yonet').onsubmit = (e) => { e.preventDefault(); yonet('/api/cocuk/bitir'); };
$('degis').onsubmit = (e) => { e.preventDefault(); const eski = dort($('eski'), $('dHata')), pin = eski && dort($('yeniPin'), $('dHata')); if (pin) mesgul($('degis'), async () => { const o = await iste('/api/cocuk/pin', { pin, eski }); if (o.hata) return hata($('dHata'), $(o.hata === 'pin' || o.hata === 'cok' ? 'eski' : 'yeniPin'), o.metin); $('degis').reset(); $('pinDeg').open = false; }); };
$('unut').onsubmit = (e) => { e.preventDefault(); const kod = $('kod').value.replace(/\D/g, ''); if (kod.length !== 6) return hata($('uHata'), $('kod'), 'Kod 6 rakamdan oluşur.'); mesgul($('unut'), async () => { const o = await iste('/api/cocuk/sifirla', { kod }); if (o.hata) return hata($('uHata'), $('kod'), o.metin); $('unut').reset(); $('pinUnut').open = false; }); };
$('dur').onpointerdown = async () => { await fetch('/api/dur', { method: 'POST' }).catch(() => {}); iste('/api/cocuk'); };
$('dur').onclick = (e) => { if (e.detail === 0) $('dur').onpointerdown(); };
iste('/api/cocuk'); setInterval(() => { if (!document.hidden) iste('/api/cocuk'); }, 1000);
