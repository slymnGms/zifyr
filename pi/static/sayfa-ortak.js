/* Çarpma sonrası kontrol ve hayat defteri sayfalarının ortak parçaları: öğe kurma, sunucuya istek, haber, onay penceresi. */
export const $ = (id) => document.getElementById(id);
export const tr = (n, k = 1) => n.toLocaleString('tr-TR', { maximumFractionDigits: k });
export const gun = (t) => (t ? new Date(t * 1000).toLocaleDateString('tr-TR', { day: 'numeric', month: 'short', year: 'numeric' }) : 'Tarih bilinmiyor');

/* e('div.sinif', { oznitelik }, ...cocuk): metin her zaman textContent'tir, HTML yorumlanmaz */
export function e(ad, oz = {}, ...cocuk) {
  const [t, ...s] = ad.split('.'), n = document.createElement(t); if (s.length) n.className = s.join(' ');
  for (const [k, v] of Object.entries(oz)) { if (v == null || v === false) continue; if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else if (k in n) n[k] = v; else n.setAttribute(k, v); }
  n.append(...cocuk.flat(9).filter((x) => x != null && x !== false)); return n;
}
export const satir = (ad, alt, sag, uy) => e('div.satir', {}, e('span', {}, ad, alt && e('small', {}, alt)), typeof sag === 'string' ? e('b' + (uy ? '.uy' : ''), {}, sag) : sag);

let haberT;
export function haber(m) { clearTimeout(haberT); $('haber').replaceChildren(e('div', {}, m)); haberT = setTimeout(() => $('haber').replaceChildren(), 5000); }
export const yap = (f) => async (ev) => {
  const b = ev?.currentTarget; if (b?.dataset.surer) return; if (b) { b.dataset.surer = 1; b.setAttribute('aria-busy', 'true'); }
  try { await f(ev); } catch (h) { haber(h.message); } finally { if (b) { delete b.dataset.surer; b.removeAttribute('aria-busy'); } }
};
export function sor(baslik, yazi, ad, f) {
  $('onayBas').textContent = baslik; $('onayYazi').textContent = yazi; $('onayVar').textContent = ad;
  $('onayVar').onclick = yap(async () => { try { await f(); } finally { $('onay').close(); } }); $('onay').showModal();
}

/* Sayfanın verisi: ara(D) kadar beklenip yeniden okunur; yalnız değişince çizilir, odak korunur */
export function sayfa(yol, ciz, ara) {
  let D = null, no = 0, son = 0, bekle, bitti = false, imza = '';
  const yer = $('icerik');
  function kur(d) {
    D = d; const i = JSON.stringify(d); if (i === imza) return; imza = i;
    $('bekle').hidden = true; if ($('sim')) $('sim').hidden = !d.sim;
    const od = yer.contains(document.activeElement) ? document.activeElement.dataset.od : null;
    yer.hidden = false; yer.replaceChildren(...[ciz(d)].flat(9).filter(Boolean));
    if (od) (yer.querySelector(`[data-od="${CSS.escape(od)}"]`) || yer.querySelector('[data-ilk]'))?.focus();
  }
  async function iste(govde) {
    const n = ++no; let y;
    try { y = await fetch(yol, { cache: 'no-store', ...(govde && { method: 'POST', body: JSON.stringify(govde) }), headers: { 'X-Zifyr-Saat': String(Date.now() / 1000), ...(govde && { 'Content-Type': 'application/json' }) } }); }
    catch { $('kopuk').textContent = 'Zifyr’e ulaşılamıyor. Araç açık mı, telefon aynı Wi-Fi’de mi? Yeniden deneniyor.'; $('kopuk').hidden = false; throw new Error('Zifyr’e ulaşılamadı. Bağlantı gelince yeniden dene.'); }
    $('kopuk').hidden = true;
    if (y.status === 401 || y.status === 403) { bitti = true; $('bekle').hidden = true; $('kopuk').textContent = 'Bu sayfa yalnız araç sahibine açık. Ana ekrana dönüp giriş yap.'; $('kopuk').hidden = false; }
    const d = await y.json().catch(() => ({}));
    if (!y.ok) throw new Error(d.metin || 'İşlem yapılamadı. Yeniden dene.');
    if (n > son) { son = n; kur(d); }                                   // geç gelen eski yanıt yenisini ezmesin
    clearTimeout(bekle); if (!bitti) bekle = setTimeout(dongu, ara(D)); return d;
  }
  async function dongu() {
    clearTimeout(bekle); if (bitti) return;
    if (!document.hidden) { try { await iste(); return; } catch { /* bildirildi */ } }
    if (!bitti) bekle = setTimeout(dongu, 2500);
  }
  $('onayYok').onclick = () => $('onay').close();
  document.addEventListener('visibilitychange', () => { if (!document.hidden) dongu(); });
  dongu();
  return { iste, yenile() { imza = ''; if (D) kur(D); } };
}
