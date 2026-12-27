/* Zifyr sürüş PIN'i: sahibin ayar sayfası. PIN'i ve kilidi araç denetler (pi/surus_pin.py); PIN çocuk modununkiyle aynıdır. */
const $ = (i) => document.getElementById(i);
let D, sira = 0;

async function iste(yol, govde) {
  const no = ++sira; let d;
  try {
    const y = await fetch(yol, govde === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(govde) });
    if (y.status === 401 || y.status === 403 && govde === undefined) return location.replace('/');
    d = await y.json();
  } catch { d = { hata: 'ag', metin: 'Araca ulaşılamıyor. Telefonun aracın Wi-Fi ağında mı, kontrol et.' }; }
  if (d.hata && govde === undefined) { $('ag').textContent = d.metin; $('ag').hidden = false; $('bekle').hidden = !!D; }
  if (d.tamam) { $('ag').hidden = true; if (no === sira && 'sureler' in d) { D = d; ciz(); } }
  return d;
}
function ciz() {
  $('bekle').hidden = true; $('ayar').hidden = false; $('pinUnut').hidden = !D.pinVar;
  if (!$('sureler').children.length) $('sureler').append(...D.sureler.map((k) => { const x = document.createElement('label'), g = document.createElement('input'), s = document.createElement('span'); g.type = 'radio'; g.name = 'dk'; g.value = k; g.checked = k === (D.dk ?? 15); s.textContent = `${k} dk`; x.append(g, s); return x; }));
  $('baslik').textContent = !D.acik ? 'Sürmeden önce PIN sorulsun mu?' : D.gerek ? 'Araç PIN bekliyor' : D.cocuk ? 'Çocuk modu açık, PIN sorulmuyor' : 'PIN girildi, araç sürülebilir';
  $('aciklama').textContent = !D.acik ? 'Telefonun açık kalsa bile kimse PIN’siz süremez. STOP her zaman çalışır.' : D.gerek ? 'Sürüş ekranında START’a ya da gaza basınca sorar.' : 'Araç kapanınca ya da boş durunca yeniden sorar.';
  $('kilitle').hidden = !D.acik || D.gerek || D.cocuk; $('kapat').hidden = !D.acik; $('gonder').textContent = D.acik ? 'Süreyi değiştir' : 'Sürüş PIN’ini aç';
  $('tekrarKutu').hidden = D.pinVar; $('pinEtiket').textContent = D.pinVar ? 'PIN' : 'Yeni PIN';
  $('pinNot').textContent = D.pinVar ? 'Çocuk modunun PIN’iyle aynıdır.' : 'Kolay tahmin edilmeyecek 4 rakam seç. Çocuk modu da bu PIN’i kullanır.';
}
function hata(p, giris, metin) { p.textContent = metin; p.hidden = false; giris.setAttribute('aria-invalid', 'true'); giris.focus(); giris.select(); giris.classList.remove('salla'); void giris.offsetWidth; giris.classList.add('salla'); }
for (const g of document.querySelectorAll('input.kod')) g.oninput = () => { g.removeAttribute('aria-invalid'); g.closest('form').querySelector('.hata').hidden = true; };
async function mesgul(form, is) { const l = [...form.querySelectorAll('button')]; l.forEach((b) => { b.disabled = true; }); try { return await is(); } finally { l.forEach((b) => { b.disabled = false; }); } }

function gonder(dk) {
  const pin = $('pin').value; if (!/^\d{4}$/.test(pin)) return hata($('hata'), $('pin'), 'PIN 4 rakamdan oluşur.');
  if (!D.pinVar && $('tekrar').value !== pin) return hata($('hata'), $('tekrar'), 'İki PIN aynı değil.');
  mesgul($('ayar'), async () => {
    if (!D.pinVar) { const o = await iste('/api/cocuk/pin', { pin }); if (o.hata) return hata($('hata'), $('pin'), o.metin); }
    const o = await iste('/api/surus-pin/ayar', { pin, dk }); if (o.hata) return hata($('hata'), $('pin'), o.metin);
    $('ayar').reset(); $('hata').hidden = true; document.querySelectorAll('#sureler input').forEach((g) => { g.checked = +g.value === (D.dk ?? 15); });
    for (const g of [$('pin'), $('tekrar')]) g.removeAttribute('aria-invalid');
  });
}
$('ayar').onsubmit = (e) => { e.preventDefault(); gonder(+new FormData($('ayar')).get('dk')); };
$('kapat').onclick = () => gonder(null);
$('kilitle').onclick = () => mesgul($('ayar'), async () => { const o = await iste('/api/surus-pin/kilitle', {}); $('hata').hidden = !o.hata; $('hata').textContent = o.metin || ''; });
$('unut').onsubmit = (e) => { e.preventDefault(); const kod = $('kod').value.replace(/\D/g, ''); if (kod.length !== 6) return hata($('uHata'), $('kod'), 'Kod 6 rakamdan oluşur.'); mesgul($('unut'), async () => { const o = await iste('/api/cocuk/sifirla', { kod }); if (o.hata) return hata($('uHata'), $('kod'), o.metin); $('unut').reset(); $('pinUnut').open = false; await iste('/api/surus-pin'); }); };
if (location.hash === '#unuttum') $('pinUnut').open = true;
iste('/api/surus-pin'); setInterval(() => { if (!document.hidden) iste('/api/surus-pin'); }, 2000);
