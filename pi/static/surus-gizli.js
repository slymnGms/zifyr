/* Zifyr sürüş uygulaması, gizlilik düğmesi (cekimler.md). Araç tarafı: pi/gizlilik.py. Kamera ekranındaki düğme tek dokunuşla iki kamerayı da
   kapatır; kapalıyken her ekranda üstte yazar ve oradan açılır. Durum telemetriden okunur: başka telefon kapattıysa burada da görünür. */
const uyg = window.__zifyr, kok = document.getElementById('uyg');
const ik = (d) => `<svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"><path d="${d}"></path></svg>`;
const KAPALI = ik('M3 3L21 21M9.5 6H14.5L16 8H20.5V17M17.5 19H3.5V8H6.5M9.2 11.2A3.6 3.6 0 0 0 14 16.2');

const stil = document.createElement('style');
stil.textContent = `
.gz-ac{position:absolute;width:48px;height:48px;display:grid;place-items:center;color:#eef1f5;filter:drop-shadow(0 1px 3px #000)}
.gz .is-cubuk svg{flex:none}
.gz .is-cubuk{animation:is-ac .26s cubic-bezier(.2,.8,.2,1)}`;
document.head.append(stil);
const ev = document.createElement('div');
ev.className = 'is koyu'; ev.classList.add('gz');
ev.innerHTML = `
<button class="gz-ac" aria-label="Kameraları kapat" title="Kameraları kapat">${KAPALI}</button>
<div class="is-cubuk" role="status" hidden>${KAPALI}<span><b>Kameralar kapalı</b><small>Görüntü yok, kayıt yok</small></span><button>Geri aç</button></div>`;
kok.append(ev);
const giris = ev.querySelector('.gz-ac'), cubuk = ev.querySelector('.is-cubuk'), acDugme = cubuk.querySelector('button');
let mesgul = false;

export async function gizle(acik) {
  if (mesgul) return; mesgul = true; const dur = new AbortController(), z = setTimeout(() => dur.abort(), 5000);
  try {
    const r = await fetch('/gizlilik', { method: 'POST', signal: dur.signal, headers: { 'X-Zifyr': '1', 'Content-Type': 'application/json' }, body: JSON.stringify({ acik }) });
    if (!r.ok) throw new Error(r.status === 401 || r.status === 403 ? 'Kameraları yalnız araç sahibi kapatıp açabilir' : '');
    if (uyg.arka.son) uyg.arka.son.gizli = acik; uyg.soyle(acik ? 'Kameralar kapandı' : 'Kameralar açıldı', 1600);
  } catch (e) { uyg.soyle(e.name !== 'AbortError' && e.message && !(e instanceof TypeError) ? e.message : acik ? 'Kameralar kapatılamadı, yeniden dene' : 'Kameralar açılamadı, yeniden dene', 3200); } finally { clearTimeout(z); mesgul = false; ciz(); }
}
giris.addEventListener('click', () => gizle(true)); acDugme.addEventListener('click', () => gizle(false));

function ciz() {
  const V = uyg.V, D = uyg.arka.son, E = uyg.state.ekran, gizli = D?.gizli, var_ = !!uyg.arka.hello && uyg.state.on && gizli != null;
  ev.hidden = !var_; if (!var_ || !V.ekT) return;
  const surus = ['kamera', 'surus', 'park'].includes(E), iz = V.ekT + V.yan + surus;      // sürüşte üstteki uyarıların ve kip çubuğunun altında
  if (ev.eski !== iz) {
    ev.eski = iz; ev.style.cssText = V.ekT;
    const W = parseFloat(ev.style.width), H = parseFloat(ev.style.height), yatay = W > H * 1.08, sol = parseFloat(V.yan);
    giris.style.cssText = yatay ? (V.g.sade ? 'right:196px;top:60px' : 'left:294px;top:60px') : V.g.sade ? `right:${sol + 8}px;top:${V.kamH - 208}px` : `left:${sol + 227}px;bottom:394px`;
    cubuk.style.cssText = yatay ? `left:${W / 2 - 160}px;width:320px;top:${surus ? 104 : 54}px` : `left:${sol + 12}px;width:366px;top:${surus ? 118 : 54}px`;
  }
  cubuk.hidden = !gizli;
  giris.hidden = gizli || E !== 'kamera' || !!document.querySelector('.is-sayfa:not([hidden])');
}
setInterval(ciz, 200);
