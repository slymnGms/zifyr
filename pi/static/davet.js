/* Zifyr misafir daveti: sahibin sayfası. Durum saniyede bir araçtan okunur. */
const $ = (i) => document.getElementById(i);
const sa = (k) => `${Math.floor(k / 60)}:${String(k % 60).padStart(2, '0')}`;
let D, sira = 0;
const kare = { ham: '' };

async function iste(yol, govde) {
  const no = ++sira; let d;
  try {
    const y = await fetch(yol, govde === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(govde) });
    if (y.status === 401) return location.replace('/');
    d = await y.json();
  } catch { d = { hata: 'ag', metin: 'Araca ulaşılamıyor. Telefonun aracın Wi-Fi ağında mı, kontrol et.' }; }
  if (d.hata) { $('hata').dataset.ne = d.hata; $('hata').textContent = d.metin; $('hata').hidden = false; return null; }
  if (govde !== undefined || $('hata').dataset.ne === 'ag') $('hata').hidden = true;   // saniyelik okuma, eylemin hatasını silmesin
  if (no === sira && 'telefonlar' in d) { D = d; ciz(); }            // geç gelen eski yanıt yenisini ezmesin
  return d;
}
const bas = (id, f) => { $(id).onclick = async () => { $(id).disabled = true; try { await f(); } finally { $(id).disabled = false; } }; };

/* Hız modunun simgesi, sürüş ekranındakiyle aynı: bir, iki, üç ok */
const ok = (n) => { const d = document.createElement('i'); d.className = 'ok'; d.innerHTML = `<svg aria-hidden="true" width="${4 + 7 * n}" height="13" viewBox="0 0 ${4 + 7 * n} 13" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"><path d="${[...Array(n).keys()].map((i) => `M${1.5 + 7 * i} 1.5L${6.5 + 7 * i} 6.5L${1.5 + 7 * i} 11.5`).join('')}"/></svg>`; return d; };

function ciz() {
  const m = D.misafir, v = D.davet;
  $('bekle').hidden = true; $('yeni').hidden = !!(m || v); $('davet').hidden = !v || !!m; $('suren').hidden = !m; $('sifresiz').hidden = D.sifreli || !!m;
  if (!$('modlar').children.length) $('modlar').append(...D.modlar.map((x, i) => {
    const l = document.createElement('label'), g = document.createElement('input'), s = document.createElement('span'), k = document.createElement('small');
    g.type = 'radio'; g.name = 'mod'; g.value = i; g.checked = i === 0; g.onchange = ciz; g.setAttribute('aria-label', `${x.ad}, en çok ${x.kmh} km/sa`); k.textContent = 'km/sa'; s.append(ok(i + 1), String(x.kmh), k); l.append(g, s); return l; }));
  const secili = +(document.querySelector('[name=mod]:checked')?.value ?? 0);
  $('modNot').hidden = secili <= D.mod; $('modNot').textContent = `Aracın sınırı şimdi ${D.modlar[D.mod].kmh} km/sa, misafir bunu geçemez. Daha hızlısı için sınırı sürüş ekranından yükselt.`;
  if (v) {
    if (kare.ham !== v.kare) { kare.ham = v.kare; $('kare').src = `data:image/svg+xml,${encodeURIComponent(v.kare)}`; }
    $('dOzet').textContent = `En çok ${v.kmh} km/sa, ${v.dakika} dakika, kamera ${v.kamera ? 'açık' : 'kapalı'}.`; $('dKalan').textContent = sa(v.kalan);
  }
  if (m) {
    $('sBaslik').textContent = m.cocuk && m.suruyor ? 'Çocuk sürüyor' : m.beklemede ? 'Kontrol sende' : m.durdurdu ? 'Misafir aracı durdurdu' : D.kilitli ? 'Araç durduruldu' : !m.bagli ? 'Misafirin ekranı kapalı' : !D.acik ? 'Misafir bağlı, araç kapalı' : m.suruyor ? 'Misafir sürüyor' : 'Misafir sürmeye hazır';
    $('sKalan').textContent = sa(m.kalan); $('sHiz').textContent = `${D.hiz.toFixed(1).replace('.', ',')} km/sa`;
    $('sOzet').textContent = `En çok ${m.kmh} km/sa, kamera ${m.kamera ? 'açık' : 'kapalı'}.`;
    const durdu = m.beklemede || D.kilitli; $('dur').hidden = D.kilitli; $('ver').hidden = !durdu; $('ver').className = D.kilitli ? 'ana' : 'ikinci'; $('al').hidden = m.beklemede;   // araç yürüyebiliyorsa STOP hep görünür
  }
  const imza = JSON.stringify(D.telefonlar);
  if ($('telefonlar').dataset.i !== imza) {
    $('telefonlar').dataset.i = imza;
    $('telefonlar').replaceChildren(...D.telefonlar.map((t) => {
      const s = document.createElement('div'), a = document.createElement('span'), k = document.createElement('small'), b = document.createElement('button');
      s.className = 'telefon'; k.textContent = t.ben ? ' bu telefon' : ` ${t.kimlik}`; a.append(t.ad, k); b.className = 'yalin'; b.textContent = 'Çıkar'; b.setAttribute('aria-label', `${t.ad} telefonunu çıkar`);
      b.onclick = async () => { if (!confirm(t.ben ? 'Bu telefonu çıkarırsan yeniden eşleşmek için araçtaki düğme gerekir. Çıkarılsın mı?' : `${t.ad} (${t.kimlik}) artık aracı süremez. Çıkarılsın mı?`)) return; await iste('/api/telefon/cikar', { kimlik: t.kimlik }); if (t.ben) location.replace('/'); };
      s.append(a, b); return s; }));
  }
}
$('yeni').onsubmit = async (e) => {
  e.preventDefault(); const b = $('yeni').querySelector('.ana'), f = new FormData($('yeni')); b.disabled = true;
  try { await iste('/api/davet', { mod: +f.get('mod'), dakika: +f.get('dakika'), kamera: $('kamera').checked }); } finally { b.disabled = false; }
};
bas('iptal', () => iste('/api/davet/iptal', {})); bas('al', () => iste('/api/misafir/geri-al', {})); bas('ver', () => iste('/api/misafir/geri-ver', {})); bas('bitir', () => iste('/api/misafir/bitir', {}));
$('dur').onpointerdown = async () => { await iste('/api/dur', {}); iste('/api/misafir'); };
$('dur').onclick = (e) => { if (e.detail === 0) $('dur').onpointerdown(); };
bas('paylas', async () => {
  const url = D.davet.baglanti;
  try { if (navigator.share) return await navigator.share({ title: ZDIL.cevir(`${D?.ad || 'Zifyr'} sürüş daveti`), url }); await navigator.clipboard.writeText(url); $('paylas').textContent = 'Bağlantı kopyalandı'; setTimeout(() => { $('paylas').textContent = 'Bağlantıyı paylaş'; }, 2000); }
  catch (h) { if (h.name !== 'AbortError') prompt('Bağlantıyı kopyala:', url); }        // http'de pano ve paylaşım kapalı
});
iste('/api/misafir'); setInterval(() => { if (!document.hidden) iste('/api/misafir'); }, 1000);
