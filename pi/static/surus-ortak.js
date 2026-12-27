/* Zifyr sürüş ekranı: ortak sürüş ve çocuk modu çubuğu. Kimin sürdüğü, kimin yardım ettiği ve tek dokunuşla geri alma. Araç tarafı: pi/ortak.py, pi/cocuk.py.
   surus.js'i değiştirmez; window.__zifyr üstünden telemetriyi okur. Deneme sayfasında yüklenmez. */
const uyg = window.__zifyr, kok = document.getElementById('uyg');
const stil = document.createElement('style');
stil.textContent = `
.ort{position:absolute;left:16px;right:16px;top:54px;z-index:5;max-width:460px;margin:0 auto;box-sizing:border-box;min-height:52px;padding:4px 4px 4px 16px;display:flex;align-items:center;gap:12px;background:#14171b;color:#eef1f5;box-shadow:0 0 0 1px rgb(255 255 255 / .1),0 8px 24px rgb(4 6 10 / .6);animation:ort-gir .2s ease-out}
.ort[hidden]{display:none}
.ort.uy{box-shadow:0 0 0 1.5px #ff8a80,0 8px 24px rgb(4 6 10 / .6)}
.ort span{flex:1;min-width:0}
.ort b{display:block;font-size:16px;line-height:20px;font-weight:600}
.ort small{display:block;font-size:14px;line-height:18px;color:#b4bac3}
.ort button{flex:none;height:44px;padding:0 14px;background:#2a2f36;color:#eef1f5;font-size:15px;font-weight:600}
@keyframes ort-gir{from{opacity:0;transform:scale(.97)}}
@media (prefers-reduced-motion:reduce){.ort{animation:none}}`;
document.head.append(stil);
const cubuk = document.createElement('div'); cubuk.className = 'ort koyu'; cubuk.hidden = true; cubuk.setAttribute('role', 'status');
cubuk.innerHTML = '<span><b></b><small></small></span><button type="button"></button>';
const [b, alt, dugme] = cubuk.querySelectorAll('b, small, button');
kok.after(cubuk);
const SUREN = { sahip: 'Araç sahibi sürüyor', misafir: 'Misafir sürüyor', cocuk: 'Çocuk sürüyor', kol: 'Oyun kolu sürüyor', kendi: 'Araç kendi gidiyor' };
const yaz = (e, y) => { if (e.textContent !== y) e.textContent = y; };
let is = null;

function sec(d) {
  const o = d?.ortak, c = d?.cocuk;
  if (o) {
    const koptu = o.durum === 'koptu', kim = o.yardimci === 'sahip' ? 'Yardımcı: araç sahibi' : 'Yardımcı: davetli';
    return { uy: koptu, b: koptu ? 'Yardımcı koptu, araç durdu' : SUREN[o.surucu] || 'Şu an kimse sürmüyor', alt: koptu ? 'Yalnız sürmek için yardımı bitir' : o.fren >= 5 ? 'Yardımcı yavaşlatıyor' : o.yon ? 'Yardımcı direksiyonu düzeltiyor' : kim,
      dugme: 'Yardımı bitir', is: async () => { await fetch('/api/ortak/bitir', { method: 'POST' }); } };
  }
  if (c) return { uy: c.doldu, b: c.doldu ? 'Çocuğun süresi doldu' : 'Çocuk modu açık', alt: c.doldu ? 'Sürmek için PIN ile kapat ya da süre ekle' : `Hız sınırlı, ${Math.floor(c.kalan / 60)}:${String(c.kalan % 60).padStart(2, '0')} kaldı`, dugme: 'Yönet', is: () => { location.href = '/cocuk'; } };
  return null;
}
dugme.onclick = async () => { dugme.disabled = true; try { await is?.(); } catch { uyg.soyle('Araca ulaşılamadı, yeniden dene'); } finally { dugme.disabled = false; } };
setInterval(() => {
  const x = sec(uyg.arka?.son); cubuk.hidden = !x; if (!x) return;
  cubuk.classList.toggle('uy', x.uy); yaz(b, x.b); yaz(alt, x.alt); yaz(dugme, x.dugme); is = x.is;
}, 200);
