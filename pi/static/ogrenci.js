/* Zifyr sınıf modu, öğrencinin sayfası: katıl, blok diz, gönder, sıranı gör. Aracı buradan kimse süremez; programı öğretmen çalıştırır (pi/sinif.py). */
import { Duzenleyici } from './blok.js';
const $ = (id) => document.getElementById(id); let duz = null, zaman = null, gonderilen = null, B = null;
const HATA = 'Zifyr’e ulaşılamıyor. Wi-Fi’ni kontrol et. Yeniden deneniyor.';
const hata = (m) => { $('hata').textContent = m || ''; $('hata').hidden = !m; };
async function iste(yol, govde) {
  let y; try { y = await fetch('/api/sinif/' + yol, govde === undefined ? { cache: 'no-store' } : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(govde) }); } catch { throw Object.assign(new Error(HATA), { ag: true }); }
  const d = await y.json().catch(() => ({})); if (!y.ok) throw Object.assign(new Error(d.metin || 'İşlem yapılamadı. Yeniden dene.'), { kod: y.status }); return d;
}
function ciz(d) {
  const once = B; B = d; $('bekle').hidden = true; $('katil').hidden = d.acik; $('yaz').hidden = !d.acik; if (!d.acik) return;
  $('sayfa').style.width = 'min(100%, 980px)'; duz ||= new Duzenleyici($('blok'), { kayit: 'zifyr-blok-sinif', degisti: dugme, soyle: hata });
  $('ad').textContent = d.ad;
  $('durum').textContent = d.durum === 'sirada' ? (d.yer === 1 ? 'Sıra sende. Öğretmenin başlatınca araç programını çalıştıracak.' : `Programın sırada, önünde ${d.yer - 1} program var.`) : d.durum === 'calisiyor' ? 'Programın şimdi çalışıyor, araca bak.' : d.durum === 'bitti' ? `Bitti: ${[d.sonuc.neden, d.sonuc.not].filter(Boolean).join('. ')}. Değiştirip yeniden gönderebilirsin.` : 'Blokları diz, hazır olunca gönder.';
  $('cek').hidden = d.durum !== 'sirada'; if (once && once.durum !== d.durum && d.durum !== 'sirada') gonderilen = null; dugme();
}
function dugme() { if (!duz || !B) return; const ayni = B.durum === 'sirada' && gonderilen === JSON.stringify(duz.p); $('gonder').disabled = !duz.p.length || B.durum === 'calisiyor' || ayni; $('gonder').textContent = ayni ? 'Gönderildi' : B.durum === 'sirada' ? 'Yenisini gönder' : 'Programı gönder'; }
async function dongu() {
  clearTimeout(zaman);
  if (!document.hidden) try { ciz(await iste('ben')); if ($('hata').textContent === HATA) hata(''); } catch (h) { if (h.kod === 401 || h.kod === 403) { const vardi = B?.acik; ciz({ acik: false }); if (vardi) hata('Sınıf kapandı ya da öğretmenin seni çıkardı.'); return; } hata(HATA); }
  zaman = setTimeout(dongu, 1500);
}
document.addEventListener('visibilitychange', () => !document.hidden && B?.acik && dongu());
$('katil').addEventListener('submit', async (ev) => {
  ev.preventDefault(); const k = $('kod').value.replace(/\D/g, ''), b = ev.submitter || $('katil').querySelector('.ana');
  const yanlis = (m) => { hata(m); $('kod').setAttribute('aria-invalid', 'true'); $('kod').classList.remove('salla'); void $('kod').offsetWidth; $('kod').classList.add('salla'); $('kod').focus(); };
  if (k.length !== 6) { yanlis('Kod 6 haneli olmalı.'); return; }
  b.disabled = true; try { const d = await iste('katil', { kod: k }); hata(''); $('kod').removeAttribute('aria-invalid'); ciz(d); dongu(); } catch (h) { yanlis(h.message); } finally { b.disabled = false; }
});
$('gonder').onclick = async () => { const p = duz.program(); $('gonder').disabled = true; try { const d = await iste('gonder', p); gonderilen = JSON.stringify(p.bloklar); hata(''); ciz(d); } catch (h) { hata(h.message); dugme(); } };
$('cek').onclick = async () => { try { gonderilen = null; ciz(await iste('geri-cek', {})); } catch (h) { hata(h.message); } };
$('stop').onclick = async () => { try { const y = await fetch('/api/dur', { method: 'POST' }); hata(y.ok ? 'STOP verildi. Aracı öğretmenin yeniden açar.' : 'STOP iletilemedi'); } catch { hata('STOP iletilemedi, araca ulaşılamıyor'); } };
const k = new URLSearchParams(location.hash.slice(1)).get('k'); if (/^\d{6}$/.test(k || '')) { $('kod').value = `${k.slice(0, 3)} ${k.slice(3)}`; history.replaceState(null, '', location.pathname); }
dongu();
