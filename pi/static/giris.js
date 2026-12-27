/* Zifyr girişi: sahip eşleştirmesi (araçtaki kod) ve misafir daveti (#d=…). İzinleri sunucu verir (pi/yetki.py). */
const $ = (i) => document.getElementById(i);
const goster = (ad) => { for (const x of ['bekle', 'esles', 'davet', 'olmadi']) $(x).hidden = x !== ad; };
const ek = new URLSearchParams(location.hash.slice(1)), yardim = ek.get('y'), izle = ek.get('i'), murettebat = ek.get('m'), davet = ek.get('d') || yardim || izle || murettebat;
if (davet) history.replaceState(null, '', location.pathname);        // tek kullanımlık anahtar geçmişte ve adres çubuğunda kalmasın

async function iste(yol, govde) {
  let y;
  try { y = await fetch(yol, govde ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(govde) } : {}); }
  catch { return { hata: 'ag', metin: 'Araca ulaşılamadı. Telefonun aracın Wi-Fi ağında mı, kontrol et.' }; }
  try { return await y.json(); } catch { return { hata: 'sunucu', metin: 'Araç yanıt vermedi. Birazdan yeniden dene.' }; }
}
function olmadi(d, tekrar) {
  $('oBaslik').textContent = d.hata === 'ag' || d.hata === 'sunucu' ? 'Araca ulaşılamıyor' : d.hata === 'zaten' ? (yardim || izle || murettebat ? 'Bu telefon zaten bağlı' : 'Bu telefon aracın sahibi') : d.hata === 'cok' ? 'Biraz bekle' : 'Bu davet geçerli değil';
  $('oMetin').textContent = d.metin;
  const t = d.hata === 'ag' || d.hata === 'sunucu' || d.hata === 'cok'; $('oTekrar').hidden = !t; $('oAna').hidden = t; $('oTekrar').onclick = tekrar;
  goster('olmadi');
}
async function mesgul(dugme, yazi, is) { const e = dugme.textContent; dugme.disabled = true; dugme.textContent = yazi; try { return await is(); } finally { dugme.disabled = false; dugme.textContent = e; } }

async function ac() {
  goster('bekle'); const d = await iste('/api/oturum');
  if (d.hata) return olmadi(d, ac);
  if (davet) { if (yardim) { $('dBaslik').textContent = 'Sürücüye yardım etmeye davetlisin'; $('dMetin').textContent = 'Aracı yavaşlatır, durdurur ve direksiyonu biraz düzeltirsin. Hesap açmana gerek yok.'; $('dBasla').textContent = 'Yardımcı ekranını aç'; } if (izle) { $('dBaslik').textContent = 'Pit ekranına davetlisin'; $('dMetin').textContent = 'Turu, pili ve sıcaklığı canlı izlersin. Aracı süremezsin, yalnız durdurabilirsin.'; $('dBasla').textContent = 'Pit ekranını aç'; } if (murettebat) { $('dBaslik').textContent = 'Zifyr’in mürettebatına davetlisin'; $('dMetin').textContent = 'Enerjiyi, ışığı, radarı ve hedefi sen yönetirsin. Aracı süremezsin, istediğin an durdurabilirsin.'; $('dBasla').textContent = 'Koltuğa geç'; } return goster('davet'); }
  if (d.rol) return location.replace('/');
  if (d.sahipVar) { $('eBaslik').textContent = 'Bu Zifyr’in bir sahibi var'; $('eNot').hidden = false; }
  goster('esles');
}
$('dBasla').onclick = () => mesgul($('dBasla'), 'Bağlanıyor…', async () => { const d = await iste(murettebat ? '/api/murettebat/kullan' : izle ? '/api/izle/kullan' : yardim ? '/api/ortak/kullan' : '/api/davet/kullan', { davet }); if (d.hata) olmadi(d, () => goster('davet')); else location.replace('/'); });
$('kod').oninput = () => { $('hata').hidden = true; $('kod').removeAttribute('aria-invalid'); };
function hata(metin) {
  $('hata').textContent = metin; $('hata').hidden = false; const k = $('kod'); k.setAttribute('aria-invalid', 'true'); k.focus(); k.select();
  k.classList.remove('salla'); void k.offsetWidth; k.classList.add('salla');
}
$('esles').onsubmit = (e) => {
  e.preventDefault(); const kod = $('kod').value.replace(/\D/g, '');
  if (kod.length !== 6) return hata('Kod 6 rakamdan oluşur.');
  mesgul($('eGonder'), 'Eşleşiyor…', async () => { const d = await iste('/api/esles', { kod }); if (d.hata) hata(d.metin); else location.replace('/'); });
};
ac();
