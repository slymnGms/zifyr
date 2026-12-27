/* Zifyr sürüş uygulaması: sürüş PIN'i penceresi (surus-pini.md). Kilidi araç tutar (pi/surus_pin.py); burası yalnız sorar.
   PIN hiçbir yere saklanmaz: yanıt gelince kutu boşalır. */
import { h } from './surus-kumanda.js';

export class SurusPini {
  constructor(uyg) { this.uyg = uyg; this.d = null; this.pencere = null; }
  get gerek() { return !!this.d?.gerek; }
  oku(d, kilitli) {
    this.d = d || null; if (!this.pencere) return;
    if (!this.gerek) { this.bitti(); return; }                       // PIN başka telefondan girildi ya da özellik kapandı
    this.stop.hidden = kilitli; this.beklet(d.bekle);
  }
  /* Bekleme süresi araçtan gelir ve geri sayar; kutu o sırada kapalıdır, STOP açıktır */
  beklet(sn) {
    const vardi = this.sn > 0; this.sn = sn;
    if (sn > 0) this.hata.textContent = `Çok fazla yanlış PIN girildi. ${sn} saniye bekle.`;
    else if (vardi) { this.hata.textContent = ''; this.kutu.removeAttribute('aria-invalid'); }
    this.kutu.disabled = sn > 0; this.tamam.disabled = sn > 0 || this.mesgul; if (vardi && !(sn > 0)) this.kutu.focus();
  }
  bitti() { const f = this.sonra; this.sonra = null; this.pencere?.close(); f?.(); }
  /* sonra: doğru PIN'den sonra yapılacak iş (START) */
  sor(sonra) {
    if (this.pencere) return; this.sonra = sonra; this.sn = 0; this.mesgul = false;
    this.hata = h('p', { class: 'hata', id: 'spn-h', role: 'alert' });
    this.kutu = h('input', { id: 'spn-k', type: 'password', inputmode: 'numeric', maxlength: 4, autocomplete: 'off', enterkeyhint: 'go', 'aria-describedby': 'spn-h', style: 'text-align:center;font-size:28px;height:60px;letter-spacing:.3em' });
    this.tamam = h('button', { class: 'kmd ana', type: 'submit' }, 'Kilidi aç');
    this.stop = h('button', { class: 'kmd', type: 'button', onclick: () => this.uyg.durdur() }, 'STOP');
    this.stop.hidden = this.uyg.state.dur || !this.uyg.state.on;
    const d = this.pencere = h('dialog', { class: 'kmk', 'aria-labelledby': 'spn-b' }, h('form', { novalidate: true, onsubmit: (e) => { e.preventDefault(); this.yolla(); } },
      h('h1', { id: 'spn-b' }, 'Sürmek için PIN’i yaz'), h('label', { for: 'spn-k' }, '4 haneli PIN'), this.kutu, this.hata,
      h('div', { class: 'alt' }, h('a', { class: 'sil', href: '/surus-pin#unuttum', style: 'color:inherit;display:flex;align-items:center' }, 'PIN’i unuttum'), this.stop,
        h('button', { class: 'duz', type: 'button', onclick: () => d.close() }, 'Vazgeç'), this.tamam)));
    this.kutu.addEventListener('input', () => { if (this.sn > 0) return; this.hata.textContent = ''; this.kutu.removeAttribute('aria-invalid'); if (/^\d{4}$/.test(this.kutu.value)) this.yolla(); });
    d.addEventListener('close', () => { this.kutu.value = ''; this.pencere = this.sonra = null; });
    this.uyg.kumanda.ac(d); this.beklet(this.d?.bekle || 0); this.kutu.focus();
  }
  yanlis(metin) {
    this.hata.textContent = metin; const k = this.kutu; k.value = ''; k.setAttribute('aria-invalid', 'true'); k.focus();
    if (!this.uyg.az()) k.animate([0, -10, 10, -6, 6, -3, 0].map((x) => ({ transform: `translateX(${x}px)` })), { duration: 360, easing: 'ease-out' });
  }
  async yolla() {
    if (this.mesgul || this.sn > 0) return; const pin = this.kutu.value, d = this.pencere;
    if (!/^\d{4}$/.test(pin)) return this.yanlis('PIN 4 rakamdan oluşur.');
    this.mesgul = this.tamam.disabled = true; let y;
    try { y = await (await fetch('/api/surus-pin/ac', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pin }) })).json(); }
    catch { y = { hata: 'ag', metin: 'Araca ulaşılamadı, yeniden dene' }; }
    this.mesgul = false; if (this.pencere !== d) return; this.tamam.disabled = this.sn > 0;
    if (y.tamam) { this.d = { gerek: false, bekle: 0 }; this.bitti(); } else this.yanlis(y.metin);
  }
}
