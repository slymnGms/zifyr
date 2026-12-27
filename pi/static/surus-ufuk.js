/* Zifyr sürüş uygulaması, tanılama: yakınlık ufku. On iki park sensörü yön sırasıyla (arka, sol, ön, sağ, arka) yan yana; sütun yükseldikçe engel yakındır.
   Soluk bant son 3 saniyede okunan en yakın ve en uzak değerdir: araç dururken bant genişse sensör titriyor demektir. Yalnız gösterir, komut göndermez. iPhone'daki eşi TaniSayfasi.swift → YakinlikUfku. */
const SIRA = [9, 8, 5, 4, 0, 1, 2, 3, 7, 6, 11, 10], GRUP = [['Arka', 2], ['Sol', 2], ['Ön', 4], ['Sağ', 2], ['Arka', 2]];
export const MENZIL = 1.5, BANT_S = 3;
export const boy = (d) => Math.max(0, Math.min(1, 1 - d / MENZIL));

/* Son 3 saniyenin en yakını ve en uzağı; engel görünmüyorsa (boş) menzilin ucu sayılır */
export function bantla(gecmis, q, now) {
  const L = gecmis.filter((x) => now - x[0] < BANT_S * 1000);
  if (['ok', 'near', 'clear'].includes(q.st)) L.push([now, q.st === 'ok' ? q.uz : q.st === 'near' ? 0 : MENZIL]);
  return [L, L.length > 1 ? [Math.min(...L.map((x) => x[1])), Math.max(...L.map((x) => x[1]))] : null];
}

const e = (ad, sinif, ...ic) => { const n = document.createElement(ad); if (sinif) n.className = sinif; n.append(...ic); return n; };
let bicem = false;
export function ufukKur(yer, park) {
  if (!bicem) {
    bicem = true;
    const stil = `
.uf{margin:2px 0 16px}.uf-alan{position:relative;height:132px;display:grid;grid-template-columns:repeat(12,1fr);column-gap:3px;border-bottom:2px solid var(--orta)}
.uf-cz{position:absolute;left:0;right:0;border-top:1px solid var(--cizgi2);font-size:12px;line-height:14px;color:var(--soluk);pointer-events:none}
.uf-s{position:relative;overflow:hidden}.uf-s i,.uf-s b{position:absolute;left:0;right:0;bottom:0;height:100%;transform:scaleY(0);transform-origin:50% 100%}
.uf-s i{background:var(--yazi);opacity:.2}.uf-s b{background:var(--orta3);transition:transform .12s ease-out}.uf-s[data-y] b{background:var(--kirmizi)}
.uf-s span{position:absolute;inset:auto 0 4px;text-align:center;font-size:15px;line-height:18px;font-weight:600;color:var(--uyari)}
.uf-ad{display:grid;grid-template-columns:repeat(12,1fr);column-gap:3px;margin-top:4px;text-align:center;font-size:13px;line-height:16px;color:var(--soluk)}
.uf-ad span{grid-column:span var(--n);border-top:1px solid var(--cizgi3);padding-top:3px}
@media (prefers-reduced-motion:reduce){.uf-s b{transition:none}}`;
    // Tanı sayfasının güvenlik kuralı (CSP) satır içi <style> istemez; hazır sayfa nesnesi serbesttir (basma.js ile aynı)
    try { const s = new CSSStyleSheet(); s.replaceSync(stil); document.adoptedStyleSheets = [...document.adoptedStyleSheets, s]; } catch { document.head.append(Object.assign(document.createElement('style'), { textContent: stil })); }
  }
  const alan = e('div', 'uf-alan'), S = SIRA.map(() => { const s = e('div', 'uf-s', e('b'), e('i'), e('span')); alan.append(s); return s; });
  for (const [m, ad] of [[1, '1 m'], [0.5, '50 cm'], [0.25, '25 cm']]) { const c = e('div', 'uf-cz', ad); c.style.bottom = `${boy(m) * 100}%`; alan.prepend(c); }
  const adlar = e('div', 'uf-ad', ...GRUP.map(([a, n]) => { const s = e('span', '', a); s.style.setProperty('--n', n); return s; })), kap = e('div', 'uf', alan, adlar);
  kap.setAttribute('role', 'img'); yer.replaceChildren(kap);
  let G = SIRA.map(() => []);
  const ciz = () => {
    if (!kap.isConnected) { clearInterval(z); return; }
    const P = park() || [], now = performance.now(); kap.hidden = !P.some((q) => q.st && q.st !== 'absent'); if (kap.hidden) return;
    let en = null;
    SIRA.forEach((n, i) => {
      const q = P[n] || {}, [L, b] = bantla(G[i], q, now), [sutun, bant, not] = S[i].children; G[i] = L;
      const d = q.st === 'ok' ? q.uz : q.st === 'near' ? 0 : null; if (d != null && (!en || d < en[0])) en = [d, q.ad];
      sutun.style.transform = `scaleY(${d == null ? 0 : boy(d)})`; S[i].toggleAttribute('data-y', d != null && d < 0.5);
      bant.style.transform = b && b[1] - b[0] > 0.03 ? `translateY(${-boy(b[1]) * 100}%) scaleY(${boy(b[0]) - boy(b[1])})` : 'scaleY(0)';
      not.textContent = q.uy ? '!' : '';
    });
    const m = en ? `Yakınlık ufku. En yakın engel: ${en[1]}, ${Math.round(en[0] * 100)} cm` : 'Yakınlık ufku. Engel görünmüyor'; if (kap.getAttribute('aria-label') !== m) kap.setAttribute('aria-label', m);
  };
  const z = setInterval(ciz, 100); requestAnimationFrame(ciz);
}
