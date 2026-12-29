/* Zifyr sürüş özeti (pi/surus_ozet.py): Kapat'tan ya da sürüşten çıkınca, araç durunca bir kez açılır. Tek dokunuşla geçilir;
   sürüşe dönmek, START ya da oyun kolu da ekranı kapatır. Yeni sürüş yoksa yeniden açılmaz. */
import { h, SVG, YOL, tr } from './surus-kayit.js';
import { mesafeYaz, sureYaz } from './surus-hesap.js';
import { renkle } from './surus-tema.js';
const EN_AZ_SN = 5, BEKLE_MS = 12000, GOSTER = 3;
const CSS = `dialog.oz{border:0;margin:0;padding:0;width:100%;height:100%;max-width:none;max-height:none;background:#0a0b0d;color:#eef1f5;font-size:16px;line-height:22px;overflow:hidden;user-select:none;-webkit-user-select:none}
dialog.oz::backdrop{background:#060708}.oz .cer{box-sizing:border-box;height:100%;max-width:480px;margin:0 auto;display:flex;flex-direction:column;padding:max(20px,env(safe-area-inset-top)) max(24px,env(safe-area-inset-right)) max(20px,env(safe-area-inset-bottom)) max(24px,env(safe-area-inset-left))}
.oz .ic{flex:1;min-height:0;overflow:hidden auto;overscroll-behavior:contain;touch-action:pan-y;display:flex;flex-direction:column;justify-content:safe center;gap:28px}.oz h1{margin:0;font-size:22px;line-height:28px;font-weight:600}
.oz .yol{margin:4px 0 0;font-size:88px;line-height:88px;font-weight:300;letter-spacing:-.02em;font-variant-numeric:tabular-nums}.oz .yol small{margin-left:10px;font-size:26px;line-height:30px;letter-spacing:0;color:#c9ced6}.oz .yol.yok{font-size:30px;line-height:38px;letter-spacing:0}
.oz dl{margin:0;display:grid;grid-template-columns:repeat(3,auto);justify-content:space-between;gap:12px}.oz dt,.oz li small,.oz .bilgi{font-size:14px;line-height:18px;color:#a0a7b1}.oz dd{margin:2px 0 0;font-size:22px;line-height:28px;font-weight:600;white-space:nowrap}.oz dd small{display:block;font-size:14px;line-height:18px;font-weight:400;color:#a0a7b1}
.oz h2{margin:0 0 6px;font-size:16px;line-height:22px;font-weight:600}.oz ul{margin:0;padding:0;list-style:none}.oz li>*{box-sizing:border-box;width:100%;min-height:52px;display:flex;align-items:center;gap:12px;padding:6px 0;text-align:left;border-top:1px solid #22262c}.oz li span{flex:1;min-width:0}.oz li small{display:block}.oz li svg{flex:none;color:#7d8590}
.oz .kyd{width:100%;min-height:56px;font-size:17px;margin-top:16px;flex:none}.oz p{margin:0}
@media (orientation:landscape) and (max-height:520px){.oz .cer{max-width:860px;padding-top:12px;padding-bottom:12px}.oz .ic{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px 48px;align-content:center;justify-content:stretch}.oz .olay{grid-column:2;grid-row:1/3;align-self:center}.oz .yol{font-size:72px;line-height:72px}.oz .kyd{align-self:flex-end;width:240px;min-height:48px;margin-top:8px}}
@media (prefers-reduced-motion:no-preference){dialog.oz[open] .ic>*{animation:oz .28s cubic-bezier(.2,.8,.2,1) backwards}dialog.oz[open] .ic>*:nth-child(2){animation-delay:50ms}dialog.oz[open] .ic>*:nth-child(3){animation-delay:100ms}@keyframes oz{from{opacity:0;transform:translateY(10px)}}}`;

export class OzetEkrani {
  constructor(uyg) { this.uyg = uyg; this.bekle = null; this.gosterilen = {}; document.head.append(h('style', {}, renkle(CSS))); }
  /* Sürüş bitti: araç durunca göster */
  bitti(neden) { this.bekle = { neden, son: performance.now() + BEKLE_MS }; this.durT = null; }
  kapat() { this.bekle = null; this.pencere?.close(); }
  yeni(o) { return (o.sn || 0) - (this.gosterilen.no === o.no ? this.gosterilen.sn : 0) >= EN_AZ_SN; }
  veri(d) {
    this.anlar = d.cekim?.yakala?.liste || []; const o = d.surusOzet, b = this.bekle, s = this.uyg.state, t = performance.now(), P = this.uyg.arka.koruma?.perde;
    // Koruma uyarısı (açık kalan araç, kapanma, saklama) pencerelerin altında kalmasın: açık pencere kapanır, özet uyarıyı bekler
    if (P && !P.hidden) { const l = document.querySelectorAll('dialog[open]'); if (l.length) { l.forEach((d) => d.close()); P.querySelector('button:not([hidden]),a:not([hidden])')?.focus(); } if (b) b.son = t + BEKLE_MS; return; }
    if (!o) return;
    if (this.pencere) { this.guncelle(o); return; }
    if (!b) return;
    if (t > b.son || !this.yeni(o) || !['ana', 'ortulu'].includes(s.ekran)) { this.bekle = null; return; }
    if (Math.abs(d.speed) > 0.05) { this.durT = null; return; }
    this.durT ??= t; if (t - this.durT < 400 || s.aciliyor || document.querySelector('dialog[open]')) return;
    this.bekle = null; this.goster(o);
  }
  /* Kaydı hazır olan olay dokununca açılır; kayıt hâlâ yazılıyorsa satır düz yazıdır */
  kaydi(e) { return (this.uyg.kayit.liste || []).find((k) => k.anlar?.some((a) => Math.abs(a - e.t) < 0.6)); }
  iz(o) { return JSON.stringify([o.km && Math.round(o.km * 1000), o.sn, o.hiz, o.mah, o.olaySayi, this.anlar?.length, o.olay.map((e) => this.kaydi(e)?.id)]); }
  guncelle(o) { this.gosterilen = { no: o.no, sn: o.sn || 0 }; const z = this.iz(o); if (z === this.im) return; this.im = z; const e = this.pencere.querySelector('.ic'), odak = e.contains(document.activeElement); e.replaceChildren(...this.govde(o)); if (odak) this.tamam.focus(); }
  govde(o) {
    const oz = this.uyg.arka.g.oz, [m, b] = o.km == null ? [] : mesafeYaz(o.km), kutu = (ad, deger, alt) => h('div', {}, h('dt', {}, ad), h('dd', {}, deger, alt ? h('small', {}, alt) : null)), l = [...o.olay].reverse().slice(0, GOSTER);
    return [h('div', {}, h('h1', {}, 'Sürüş özeti'), m ? h('p', { class: 'yol' }, m, h('small', {}, b)) : oz.kilometre && h('p', { class: 'yol yok' }, 'Yol ölçülmedi'), m || !oz.kilometre ? null : h('p', { class: 'bilgi' }, 'Teker sensöründen veri gelmedi.')),
      h('dl', {}, kutu('Hareket süresi', sureYaz(o.sn || 0)), oz.hiz_olcumu && kutu('En yüksek hız', `${tr(o.hiz * 3.6)} km/sa`, o.tahmin ? 'Tahmini' : null), oz.pil && kutu('Harcanan pil', o.yuzde == null ? 'Ölçülmedi' : o.yuzde > 0 && o.yuzde < 1 ? '%1’den az' : `%${Math.round(o.yuzde)}`, o.mah ? `${o.mah} mAh` : null), o.donus && kutu('Sinyal verilen dönüş', `${o.donus[0]} / ${o.donus[1]}`)),
      this.anlar?.length ? h('div', { class: 'olay' }, h('h2', {}, 'Yakalanan anlar'), h('ul', {}, this.anlar.slice(-GOSTER).reverse().map((a) => h('li', {}, h('button', { 'aria-label': `${a.ad}, videosunu aç`, onclick: () => { this.kapat(); this.uyg.cekimler.ac('video', a.id); } }, h('img', { src: `/cekim/${a.id}/kapak`, alt: '', width: 64, height: 48, style: 'object-fit:cover;flex:none' }), h('span', {}, a.ad, h('small', {}, a.metin)), SVG(YOL.ileri, 16)))))) : null,
      this.anlar?.length && !l.length ? null : h('div', { class: 'olay' }, h('h2', {}, l.length ? 'Olaylar' : 'Olay yok'), l.length ? h('ul', {}, l.map((e) => { const k = this.kaydi(e), ic = [h('span', {}, e.ad, e.kod ? ` ${e.kod}` : '', h('small', {}, [e.metin, `START’tan ${sureYaz(e.sn)} sonra`].filter(Boolean).join(', '))), k ? SVG(YOL.ileri, 16) : null]; return h('li', {}, k ? h('button', { 'aria-label': `${e.ad}, kaydı izle`, onclick: () => this.uyg.kayit.ac(k.id) }, ic) : h('div', {}, ic)); })) : h('p', { class: 'bilgi' }, 'Çarpma, devrilme, acil durdurma ya da hata kodu kaydedilmedi.'),
        o.olaySayi > l.length ? h('p', { class: 'bilgi', style: 'padding-top:6px' }, `${o.olaySayi - l.length} olay daha var, hepsi Tanılama’daki Kayıtlar’da.`) : null)].filter(Boolean);
  }
  goster(o) {
    this.uyg.kayit.yenile(); this.im = null; this.tamam = h('button', { class: 'kyd ana', onclick: () => d.close() }, 'Tamam');
    const d = this.pencere = h('dialog', { class: 'oz', 'aria-label': 'Sürüş özeti' }, h('div', { class: 'cer' }, h('div', { class: 'ic' }), this.tamam));
    d.addEventListener('close', () => { d.remove(); if (this.pencere === d) this.pencere = null; }); document.body.append(d); this.guncelle(o); d.showModal(); this.tamam.focus();
  }
}
