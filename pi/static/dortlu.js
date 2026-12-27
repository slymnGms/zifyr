/* Dörtlü şeridi: çarpma, devrilme ya da kopmadan sonra ışıklar yanarken nedeni ve "Söndür" düğmesini gösterir (pi/dortlu.py).
   Sürüş ekranı ve Konum sayfası kullanır. yer verilmezse ekranın üstüne, kısa bildirim satırının (56–88 px) altına sabitlenir. */
const NEDEN = { devrilme: 'Araç devrildi', carpma: 'Çarpma algılandı', baglanti: 'Sürerken bağlantı koptu' };
let kutu = null, yazi, alt, dugme, kontrol, hataT = null;

function kur(yer) {
  kutu = document.createElement('div'); yazi = document.createElement('b'); alt = document.createElement('span'); dugme = document.createElement('button');
  kutu.setAttribute('role', 'alert'); kutu.hidden = true;
  Object.assign(kutu.style, { display: 'none', alignItems: 'center', gap: '16px', padding: '10px 10px 10px 16px', background: '#20242a', color: '#eef1f5', boxShadow: 'inset 0 0 0 1px rgb(255 255 255 / .14)', 
    fontSize: '16px', lineHeight: '21px', ...(yer ? { margin: '0 24px 8px' } : { position: 'fixed', zIndex: 20, left: '50%', top: 'calc(env(safe-area-inset-top) + 98px)', transform: 'translateX(-50%)', width: 'min(calc(100% - 32px), 420px)', boxSizing: 'border-box' }) });
  const m = document.createElement('div'); m.style.flex = '1'; Object.assign(yazi.style, { display: 'block', fontWeight: 600 }); Object.assign(alt.style, { display: 'block', fontSize: '14px', lineHeight: '19px', color: '#b4bac3' });
  Object.assign(dugme.style, { flex: 'none', minWidth: '88px', minHeight: '48px', padding: '0 16px', background: '#eef1f5', color: '#14171b', fontWeight: 600, border: 0, touchAction: 'manipulation' });
  dugme.textContent = 'Söndür'; dugme.setAttribute('aria-label', 'Dörtlüleri söndür'); dugme.onclick = sondur;
  kontrol = document.createElement('a'); kontrol.href = '/carpma'; kontrol.textContent = 'Kontrol et'; kontrol.hidden = true;      // çarpma sonrası kontrol (carpma.js)
  Object.assign(kontrol.style, { flex: 'none', padding: '13px 0', color: 'inherit', fontWeight: 600, textUnderlineOffset: '.2em' });
  m.append(yazi, alt); kutu.append(m, kontrol, dugme); if (yer) yer.replaceWith(kutu); else document.body.append(kutu);
}
async function sondur() {
  dugme.disabled = true; let hata = '';
  try {
    const r = await fetch('konum/komut', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{"ne":"dortlu_sondur"}', signal: AbortSignal.timeout(4000) });
    if (!r.ok) hata = (await r.json().catch(() => ({}))).hata || 'Söndürülemedi, tekrar dene';
  } catch { hata = 'Araca ulaşılamadı, tekrar dene'; }
  dugme.disabled = false; clearTimeout(hataT); hataT = hata ? setTimeout(() => { hataT = null; }, 4000) : null;
  if (hata) alt.textContent = hata;
}
export function dortlu(neden, yer, carpma) {
  if (!kutu) { if (!yer && !neden?.length) return; kur(yer); }
  const ac = !!neden?.length; kutu.hidden = !ac; kutu.style.display = ac ? 'flex' : 'none'; if (!ac) return; kontrol.hidden = !carpma;
  const s = NEDEN[Object.keys(NEDEN).find((k) => neden.includes(k))] || 'Uyarı'; if (yazi.textContent !== s) yazi.textContent = s;
  if (!hataT && alt.textContent !== 'Dörtlüler yanıyor') alt.textContent = 'Dörtlüler yanıyor';
}
