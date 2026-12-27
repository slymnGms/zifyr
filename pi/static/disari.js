/* Zifyr'i evin dışından izleme: nöbet olayları ve pil. Aracın ayrı, yalnız tünelden ulaşılan sunucusundan gelir (pi/disari.py); sürüş yolu yoktur. */
const $ = (i) => document.getElementById(i), GOR = ['bekle', 'giris', 'durum', 'bitti'];
let son = 0, imza = '', bitti = false;
const goster = (ad) => { for (const k of GOR) $(k).hidden = k !== ad; };
const post = (yol, d) => fetch(yol, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(d) });
const saat = (t, o) => new Date(t).toLocaleString(window.ZDIL?.dil === 'en' ? 'en-GB' : 'tr-TR', o);
function zaman(koptu) {
  $('zaman').className = koptu ? 'eski' : '';
  const s = saat(son, { hour: '2-digit', minute: '2-digit', second: '2-digit' }); $('zaman').textContent = koptu ? `Araca ulaşılamıyor. Son bilgi ${s}` : `Son güncelleme ${s}`;
}
function ciz(d) {
  $('ad').textContent = d.ad; $('nobet').textContent = d.nobet ? 'Nöbet açık' : 'Nöbet kapalı'; $('pil').textContent = d.pil == null ? '–' : `%${d.pil}`; $('sarj').textContent = d.pil == null ? 'Pil ölçülmüyor' : d.sarjda ? 'Şarj oluyor' : 'Pil';
  $('gizli').hidden = !d.gizli; $('bos').hidden = d.olaylar.length > 0;
  const i = JSON.stringify([d.olaylar, window.ZDIL?.dil]); if (i === imza) return; imza = i;
  $('olaylar').replaceChildren(...d.olaylar.map((o) => {
    const li = document.createElement('li'), h = document.createElement('h2'), z = document.createElement('small'); h.append(o.neden, z); z.textContent = saat(o.zaman * 1000, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }); li.append(h);
    if (o.foto.length) { const k = document.createElement('div'); k.className = 'fotolar'; for (const f of o.foto) { const g = new Image(); g.loading = 'lazy'; g.alt = f.startsWith('arka') ? 'Arka kameradan' : 'Ön kameradan'; g.onerror = () => { const n = document.createElement('small'); n.textContent = 'Fotoğraf bulunamadı'; g.replaceWith(n); }; g.src = `/foto/${o.no}/${encodeURIComponent(f)}`; k.append(g); } li.append(k); }
    else { const n = document.createElement('small'); n.textContent = 'Fotoğraf yok'; li.append(n); }
    return li;
  }));
}
async function oku() {
  if (bitti) return;
  try {
    const y = await fetch('/durum', { cache: 'no-store', signal: AbortSignal.timeout(8000) });
    if (y.status === 401) { if ($('giris').hidden) { goster('giris'); $('kod').focus(); } return; }
    if (!y.ok) throw 0; const d = await y.json(); if (bitti) return; son = Date.now(); ciz(d); zaman(false); goster('durum');
  } catch { if (son) zaman(true); else if ($('giris').hidden) { goster('giris'); hata('Araca ulaşılamıyor. Tünel açık mı, kontrol et.'); } }
}
function hata(m) { $('gHata').textContent = m; $('gHata').hidden = !m; $('kod').setAttribute('aria-invalid', !!m); }
$('giris').onsubmit = async (e) => {
  e.preventDefault(); const b = $('giris').querySelector('.ana'); if (b.disabled) return; if (!$('kod').value.trim()) { hata('Erişim kodunu yaz'); $('kod').focus(); return; }
  b.disabled = true; hata('');
  try { const y = await post('/giris', { kod: $('kod').value }), d = await y.json(); if (y.ok) { $('kod').value = ''; goster('bekle'); await oku(); } else { hata(d.metin); $('kod').focus(); } }
  catch { hata('Araca ulaşılamıyor. Tünel açık mı, kontrol et.'); } finally { b.disabled = false; }
};
$('sil').onclick = () => $('sor').showModal(); $('yok').onclick = () => $('sor').close();
$('var').onclick = async () => {
  $('var').disabled = true;
  try { if (!(await post('/anahtari-sil', { onay: true })).ok) throw 0; bitti = true; goster('bitti'); } catch { zaman(true); } finally { $('var').disabled = false; $('sor').close(); }
};
oku(); setInterval(() => { if (!document.hidden) oku(); }, 10000); document.addEventListener('visibilitychange', () => { if (!document.hidden) oku(); });
