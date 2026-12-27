/* Zifyr pit ekranı daveti: sahibin sayfası. İzleyicinin ekranı izle.js, kural pi/izle.py. */
const $ = (i) => document.getElementById(i);
let D = null, kare = '';
async function iste(yol = '', govde) {
  let d;
  try {
    const y = await fetch(`/api/izle${yol}`, govde === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(govde) });
    if (y.status === 401) return location.replace('/');
    d = await y.json();
  } catch { d = { hata: 'ag', metin: 'Araca ulaşılamıyor. Telefonun aracın Wi-Fi ağında mı, kontrol et.' }; }
  if (d.hata) { $('hata').dataset.ne = d.hata; $('hata').textContent = d.metin; $('hata').hidden = false; if (D) $('konum').checked = D.konum; return; }
  if (govde !== undefined || $('hata').dataset.ne === 'ag') $('hata').hidden = true;
  D = d; ciz();
}
function ciz() {
  const v = D.davet;
  $('bekle').hidden = true; $('davet').hidden = !v; $('durum').hidden = false; $('et').hidden = !!v || D.izleyen >= D.enCok; $('konumK').hidden = !D.konumVar; $('konum').checked = D.konum;
  $('sayi').textContent = D.izleyen ? `${D.izleyen} ekran izliyor, en çok ${D.enCok}` : v ? '' : 'Şu an kimse izlemiyor.'; $('bitir').hidden = !D.izleyen;
  if (!v) return;
  if (kare !== v.kare) { kare = v.kare; $('kare').src = `data:image/svg+xml,${encodeURIComponent(kare)}`; }
  $('kalan').textContent = `${Math.floor(v.kalan / 60)}:${String(v.kalan % 60).padStart(2, '0')}`;
}
const bas = (id, f) => { $(id).onclick = async () => { $(id).disabled = true; try { await f(); } finally { $(id).disabled = false; } }; };
bas('et', () => iste('/davet', {})); bas('iptal', () => iste('/iptal', {})); bas('bitir', () => iste('/bitir', {}));
$('konum').onchange = () => iste('/konum', { acik: $('konum').checked });
bas('paylas', async () => {
  const url = D.davet.baglanti;
  try { if (navigator.share) return await navigator.share({ url }); await navigator.clipboard.writeText(url); $('paylas').textContent = 'Bağlantı kopyalandı'; setTimeout(() => { $('paylas').textContent = 'Bağlantıyı paylaş'; }, 2000); }
  catch (h) { if (h.name !== 'AbortError') prompt('Bağlantıyı kopyala:', url); }        // http'de pano ve paylaşım kapalı
});
iste(); setInterval(() => { if (!document.hidden) iste(); }, 1000);
