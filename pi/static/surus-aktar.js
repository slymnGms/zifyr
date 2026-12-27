/* Zifyr kayıtları: videoyu indirme penceresi ve kayıtları bilgisayara aktarma (pi/kayit_aktar.py). surus-kayit.js kullanır. */
import { h, SVG, YOL, boyut, getir } from './surus-kayit.js';
import { videoYap, videoYap3 } from './surus-video.js';
import { renkle } from './surus-tema.js';
const DOKUN = matchMedia('(pointer: coarse)').matches, ANAHTAR = 'zifyr-aktarilan';
let css = false;
const CSS = `dialog.kyp{border:0;padding:24px;width:min(420px,calc(100vw - 32px));box-sizing:border-box;max-height:calc(100dvh - 32px);overflow:hidden auto;background:#14171b;color:#eef1f5;font-size:16px;line-height:22px;box-shadow:0 24px 60px rgb(4 6 10/.7),0 0 0 1px rgb(255 255 255/.08)}
dialog.kyp [hidden]{display:none!important}dialog.kyp::backdrop{background:rgb(6 7 8/.72)}dialog.kyp[open]{animation:kyp .2s ease-out}@keyframes kyp{from{opacity:0;transform:scale(.97)}}@media (prefers-reduced-motion:reduce){dialog.kyp[open]{animation:none}}
.kyp h1{margin:0 0 8px;font-size:22px;line-height:28px;font-weight:600}.kyp p{margin:0 0 16px;text-wrap:pretty;color:#c9ced6}.kyp label{display:flex;align-items:center;gap:12px;min-height:48px;border-top:1px solid #22262c}.kyp label input{width:22px;height:22px;margin:0;accent-color:#ff3b2f;flex:none}.kyp label small{margin-left:auto}
.kyp small{font-size:14px;line-height:18px;color:#a0a7b1}.kyp .dg{display:flex;gap:12px;margin-top:20px}.kyp .dg .kyd{flex:1;min-height:48px;display:grid;place-items:center;text-decoration:none;font-size:16px}.kyp progress{width:100%;height:6px;accent-color:#ff3b2f;margin:4px 0 0}
.kyp .uyr{color:#ff8a80;margin:16px 0 0}.kyp ol{margin:0 0 4px;padding-left:20px;color:#c9ced6}.kyp li{margin-bottom:10px;text-wrap:pretty}.kyp b.adr{display:block;color:#fff;font-weight:600;user-select:all;-webkit-user-select:all;overflow-wrap:anywhere}`;

function pencere(ad, ...ic) {
  if (!css) { css = true; document.head.append(h('style', {}, renkle(CSS))); }
  const d = h('dialog', { class: 'kyp', 'aria-label': ad }, ic); d.addEventListener('keydown', (e) => e.stopPropagation()); d.addEventListener('close', () => d.remove()); document.body.append(d); d.showModal(); return d;
}

/* ---------- Video ---------- */
/* S: 3D tekrar açıksa onun videosu; değilse kare listesindeki kamera */
export function videoPenceresi(K, k, V, kare, S) {
  const kesici = new AbortController(), sure = Math.round(V.t.at(-1) - (S ? V.t[0] : Math.max(V.t[0], kare[0][0]))); let adres = null;
  const kutu = h('input', { type: 'checkbox', checked: K.bindirme }), d = pencere('Videoyu indir');
  d.addEventListener('close', () => { kesici.abort(); if (adres) setTimeout(() => URL.revokeObjectURL(adres), 60000); });
  const ciz = (...x) => d.replaceChildren(h('h1', {}, 'Videoyu indir'), ...x.filter(Boolean)), vaz = (ad = 'Vazgeç') => h('button', { class: 'kyd', onclick: () => d.close() }, ad);
  const sor = (hata) => ciz(h('p', {}, `Video bu cihazda hazırlanır, yaklaşık ${sure} saniye sürer. Bitene kadar ekranı açık tut.`), S && h('p', {}, 'Video, 3D tekrarda seçtiğin görünüşle çekilir. “Otomatik” pist kenarı, tekerlek yanı ve tepe kameraları arasında kendi geçer.'), h('label', {}, kutu, 'Hız ve g görüntüde yazsın'), hata ? h('p', { class: 'uyr', role: 'alert' }, hata) : null, h('div', { class: 'dg' }, vaz(), h('button', { class: 'kyd ana', onclick: yap }, hata ? 'Yeniden dene' : 'Hazırla')));
  const EVRE = { al: 'Görüntüler alınıyor', yap: 'Video hazırlanıyor', bekle: 'Araç yürüyor, durunca sürecek', gizli: 'Bekliyor, bu ekrana dön' };
  const yap = async () => {
    const cub = h('progress', { max: 1, value: 0, 'aria-label': 'Video ilerlemesi' }), yazi = h('p', { role: 'status' }, EVRE.al); if (S) { yazi.textContent = EVRE.yap; } ciz(yazi, cub, h('div', { class: 'dg' }, vaz()));
    try {
      const durum = (o, e) => { cub.value = o; if (yazi.textContent !== EVRE[e]) yazi.textContent = EVRE[e]; };
      const b = S ? await videoYap3({ S, V, yazi: kutu.checked, sinyal: kesici.signal, durum }) : await videoYap({ id: k.id, V, kare, yazi: kutu.checked, ad: K.uyg.arka.son?.isik?.ad, sinyal: kesici.signal, yuruyor: () => Math.abs(K.uyg.arka.veri.hiz) > 0.2, durum });
      adres = URL.createObjectURL(b); const tur = b.type.includes('mp4') ? 'mp4' : 'webm';
      const kay = h('a', { class: 'kyd ana', href: adres, download: `zifyr-${k.id}-${k.tur}.${tur}`, onclick: () => { yaz.textContent = 'Kaydedildi. İndirilenler klasörüne bak.'; } }, 'Kaydet'), yaz = h('p', { role: 'status' }, `Video hazır: ${sure} sn, ${boyut(b.size)}.`);
      ciz(yaz, h('div', { class: 'dg' }, vaz('Kapat'), kay)); kay.focus();
    } catch (e) { if (e.name !== 'AbortError') { console.error(e); sor(S ? 'Video hazırlanamadı. Başka sekmeleri kapatıp yeniden dene.' : 'Video hazırlanamadı. Bağlantıyı kontrol et; olmazsa ham veriyi indir.'); } }
  };
  sor();
}

/* ---------- Bilgisayara aktarma ---------- */
export class Aktarma {
  constructor(K) { this.K = K; this.a = null; this.no = 0; }
  anahtar(k) { return `${k.id}:${k.boyut}:${k.zaman}`; }
  /* Hangi kayıtların alındığını bu bilgisayarın tarayıcısı hatırlar; araca bir şey yazılmaz */
  alinan() { try { return new Set(JSON.parse(localStorage.getItem(ANAHTAR) || '[]')); } catch { return new Set(); } }
  isaretle(l) { try { localStorage.setItem(ANAHTAR, JSON.stringify([...new Set([...this.alinan(), ...l])].slice(-5000))); } catch { /* özel pencere: her seferinde hepsi yeni görünür */ } }
  secim() { const L = this.K.liste.filter((k) => !k.bozuk), a = this.alinan(); return { hepsi: L, yeni: L.filter((k) => !a.has(this.anahtar(k))) }; }
  telemetri(a) {
    const once = this.a; this.a = a;
    if (!a || (once && once.no === a.no && once.durum === a.durum && once.n === a.n && once.mb === a.mb)) return;
    if (this.istenen && a.no > this.no && a.durum !== 'suruyor') { if (a.durum === 'bitti') this.isaretle(this.istenen); this.istenen = null; this.K.uyg.soyle(a.durum === 'bitti' ? 'Kayıtlar bilgisayara aktarıldı' : a.metin, 4000); }
    this.yaz();
  }
  yaz() { const eski = this.el; if (eski?.isConnected) eski.replaceWith(this.satir()); }
  satir() {
    const a = this.a;
    if (a?.durum === 'suruyor') return this.el = h('div', { class: 'ust', style: 'border-top:1px solid #22262c' }, h('span', { role: 'status' }, `Aktarılıyor, ${a.n} / ${a.adet} kayıt`, h('small', {}, `${boyut(a.mb * 1e6)} gitti. Araç yürürse aktarma durur`)), h('button', { class: 'kyd', 'data-k': 'iptal', onclick: () => getir('/kayit/aktar/iptal', true).catch(() => this.K.uyg.soyle('İptal edilemedi, yeniden dene')) }, 'İptal'));
    const { yeni } = this.secim(), n = yeni.length;
    return this.el = h('button', { class: 'str', 'data-k': 'aktar', onclick: () => this.ac() }, h('span', {}, 'Bilgisayara aktar', h('small', {}, DOKUN ? 'Ev Wi-Fi’sinde, bilgisayarın tarayıcısından' : n ? `${n} yeni kayıt, ${boyut(yeni.reduce((x, k) => x + k.boyut, 0))}` : 'Yeni kayıt yok')), SVG(YOL.ileri, 16));
  }
  ac() {
    const bas = h('h1', {}, 'Bilgisayara aktar'); let d; const kapat = (ad) => h('button', { class: 'kyd', onclick: () => d.close() }, ad);
    if (DOKUN) {
      d = pencere('Bilgisayara aktar', bas, h('ol', {}, h('li', {}, 'Aracı ve bilgisayarı aynı Wi-Fi’ye bağla.'), h('li', {}, 'Bilgisayarın tarayıcısında bu adresi aç:', h('b', { class: 'adr' }, location.origin)), h('li', {}, 'İlk seferde araçtaki düğmeyle kod açıp bilgisayarı eşleştir.'), h('li', {}, 'Tanılama, Kayıtlar, Bilgisayara aktar yolunu izle.')), h('small', {}, 'Kayıtlar internete çıkmaz, araçtan da silinmez.'), h('div', { class: 'dg' }, kapat('Tamam')));
      return;
    }
    const S = this.secim(), top = (l) => `${l.length} kayıt, ${boyut(l.reduce((x, k) => x + k.boyut, 0))}`, uy = h('p', { class: 'uyr', role: 'alert', hidden: true });
    const sec = (v, ad, l, on) => h('label', {}, h('input', { type: 'radio', name: 'kyp', value: v, checked: on, disabled: !l.length }), ad, h('small', {}, l.length ? top(l) : 'Yok'));
    const dug = h('button', { class: 'kyd ana', disabled: !S.hepsi.length, onclick: async () => {
      const l = S[d.querySelector('input:checked')?.value || 'hepsi']; dug.disabled = true; dug.textContent = 'Başlıyor'; uy.hidden = true;
      try { await this.basla(l); d.close(); } catch (e) { uy.textContent = e.message; uy.hidden = false; dug.disabled = false; dug.textContent = 'Yeniden dene'; }
    } }, 'Aktar');
    d = pencere('Bilgisayara aktar', bas, h('p', {}, 'Kayıtlar tek bir zip dosyası olarak iner. İnternete çıkmaz, araçtan silinmez. Bitene kadar aracı yürütme.'), sec('yeni', 'Yeni kayıtlar', S.yeni, S.yeni.length > 0), sec('hepsi', 'Hepsi', S.hepsi, !S.yeni.length), uy, h('div', { class: 'dg' }, kapat('Vazgeç'), dug));
  }
  async basla(l) {
    let r; try { r = await fetch('/kayit/aktar', { method: 'POST', headers: { 'X-Zifyr': '1', 'Content-Type': 'application/json' }, body: JSON.stringify({ idler: l.map((k) => k.id) }) }); } catch { throw new Error('Araca ulaşılamadı. Bağlantıyı kontrol et.'); }
    const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.metin || 'Aktarma başlatılamadı.');
    this.no = this.a?.no || 0; this.istenen = l.map((k) => this.anahtar(k)); const a = h('a', { href: j.adres, download: '' }); document.body.append(a); a.click(); a.remove();
  }
}
