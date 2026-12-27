/* Zifyr ev ayarları: Home Assistant bağlantısı (pi/ev_bagi.py) ve dışarıdan nöbet izleme (pi/disari.py). Yalnız araç sahibi açar. */
const $ = (i) => document.getElementById(i);
let H = null, T = null, elde = false;                  // elde: form doldurulurken yenileme alanların üstüne yazmasın
const AG = 'Araca ulaşılamıyor. Telefonun aracın Wi-Fi ağında mı, kontrol et.';
async function iste(yol, govde) {
  let y;
  try { y = await fetch(yol, govde === undefined ? { cache: 'no-store' } : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(govde) }); } catch { throw new Error(AG); }
  if (y.status === 401) { location.replace('/'); throw new Error(''); }
  let d; try { d = await y.json(); } catch { throw new Error(AG); }
  if (d.hata) throw new Error(d.metin); return d;
}
const hata = (m) => { $('hata').textContent = m; $('hata').hidden = !m; if (m) $('hata').scrollIntoView({ block: 'nearest' }); };
const HA = { kapali: 'Kapalı', baglaniyor: 'Bağlanıyor…', bagli: 'Bağlı, durum gidiyor' }, DI = { kapali: 'Kapalı', acik: 'Açık' };
function ciz() {
  $('bekle').hidden = true; $('icerik').hidden = false; $('yeniden').hidden = true;
  $('haDurum').textContent = H.evre === 'hata' ? H.neden : H.adres || H.acik ? HA[H.evre] : 'Kurulmadı';
  $('haSil').hidden = !H.adres && !H.parolaVar; $('haParola').textContent = H.parolaVar ? 'Kayıtlı. Değiştirmeyeceksen boş bırak.' : 'Araçta saklanır, bir daha gösterilmez.';
  if (!elde) { const f = $('ha').elements; for (const k of ['adres', 'kapi', 'kullanici']) f[k].value = H[k] ?? ''; f.tls.checked = H.tls; f.acik.checked = H.acik; }
  $('dDurum').textContent = !T.kurulu ? 'Kurulmadı' : T.evre === 'hata' ? T.neden : T.acik && T.evre === 'kapali' ? 'Açılıyor…' : DI[T.evre];
  $('dKurulu').hidden = !T.kurulu; $('tunel').hidden = T.kurulu; if (!T.kurulu) { $('kodK').hidden = true; $('kod').textContent = ''; return; }
  $('dAcik').checked = T.acik; $('dAcik').disabled = !T.kodVar; $('dAdres').textContent = `http://${T.adres.includes(':') ? `[${T.adres}]` : T.adres}:${T.kapi}`; $('acikAnahtar').textContent = T.acik_anahtar;
  $('kodYeni').textContent = T.kodVar ? 'Yeni erişim kodu oluştur' : 'Erişim kodu oluştur';
}
async function oku() {
  try { [H, T] = await Promise.all([iste('/api/ev'), iste('/api/disari')]); if ($('hata').textContent === AG) hata(''); ciz(); }
  catch (h) { hata(h.message); if (!H) { $('bekle').hidden = true; $('yeniden').hidden = false; } }
}
const mesgul = async (b, f) => { if (b.disabled) return; b.disabled = true; b.setAttribute('aria-busy', 'true'); hata(''); try { await f(); } catch (h) { hata(h.message); } finally { b.disabled = false; b.removeAttribute('aria-busy'); if (H) ciz(); } };
const sor = (bas, yazi, var_) => new Promise((tamam) => {
  $('sorBas').textContent = bas; $('sorYazi').textContent = yazi; $('sorVar').textContent = var_; const d = $('sor'); let c = false;
  $('sorVar').onclick = () => { c = true; d.close(); }; $('sorYok').onclick = () => d.close(); d.onclose = () => tamam(c); d.showModal();
});
const bos = (f, L) => { let ilk = null; for (const k of L) { const x = f[k], y = !(x.type === 'checkbox' ? x.checked : x.value.trim()); x.setAttribute('aria-invalid', y); if (y) ilk ||= x; } ilk?.focus(); if (ilk) hata('İşaretli alanları doldur.'); return !!ilk; };

$('ha').oninput = (e) => { elde = true; e.target.removeAttribute('aria-invalid'); }; $('tunel').oninput = (e) => e.target.removeAttribute('aria-invalid');
$('ha').onsubmit = (e) => { e.preventDefault(); const f = $('ha').elements; if (bos(f, ['adres'])) return;
  mesgul(e.submitter || $('ha').querySelector('.ana'), async () => { H = await iste('/api/ev', { acik: f.acik.checked, adres: f.adres.value, kapi: f.kapi.value.trim() || 1883, tls: f.tls.checked, kullanici: f.kullanici.value, parola: f.parola.value }); f.parola.value = ''; elde = false; }); };
$('haSil').onclick = async () => { if (await sor('Home Assistant bağlantısı silinsin mi?', 'Adres ve parola araçtan silinir.', 'Bağlantıyı sil')) mesgul($('haSil'), async () => { H = await iste('/api/ev/sil', {}); elde = false; $('ha').elements.parola.value = ''; }); };
$('tunel').onsubmit = (e) => { e.preventDefault(); const f = $('tunel').elements; if (bos(f, ['sunucu', 'uc', 'adres', 'izin', 'onay'])) return;
  mesgul(e.submitter || $('tunel').querySelector('.ana'), async () => { T = await iste('/api/disari', { sunucu: f.sunucu.value.trim(), uc: f.uc.value.trim(), adres: f.adres.value.trim(), izin: f.izin.value.split(/[\s,]+/).filter(Boolean), onay: true }); $('tunel').reset(); }); };
$('kodYeni').onclick = () => mesgul($('kodYeni'), async () => { const d = await iste('/api/disari/kod', {}); T = d; $('kod').textContent = d.kod; $('kodK').hidden = false; });
$('dAcik').onchange = () => { const acik = $('dAcik').checked; mesgul($('dAcik'), async () => { T = await iste('/api/disari/acik', { acik }); }); };
$('dSil').onclick = async () => { if (await sor('Tünel ve anahtarı silinsin mi?', 'Araç dışarıdan izlenemez olur. Yeniden açmak için baştan kurman gerekir.', 'Tüneli sil')) mesgul($('dSil'), async () => { T = await iste('/api/disari/sil', {}); }); };
$('yeniden').onclick = () => { $('bekle').hidden = false; $('yeniden').hidden = true; hata(''); oku(); };
oku(); setInterval(() => { if (!document.hidden && !document.querySelector('[aria-busy=true]') && !$('sor').open) oku(); }, 3000);
