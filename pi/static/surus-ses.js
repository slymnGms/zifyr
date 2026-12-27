/* Zifyr sesli uyarılar ve yarış mühendisi: panelin konuşan yanı. Ne denileceğine surus-ses-kural.js karar verir.
   Yalnız telefonun kendi (internetsiz) sesi kullanılır; metin dışarı gitmez. Tercih bu telefonda kalır. Belge: ../../sesli-uyarilar.md */
import './surus-ses-kural.js';
const AD = 'zifyr-ses', SECIM = ['uyari', 'yaris', 'koc'], HABER = { uyari: 'Sesli uyarılar açık', yaris: 'Yarış mühendisi açık', koc: 'Viraj koçu açık' };
const KAPALI = Object.fromEntries(SECIM.map((k) => [k, false]));
const an = () => performance.now() / 1000;
const oku = () => { try { const v = (localStorage.getItem(AD) || '').split(','); return Object.fromEntries(SECIM.map((k) => [k, v.includes(k)])); } catch { return { ...KAPALI }; } };

const CSS = `
.ses-sus{position:absolute;left:calc(16px + env(safe-area-inset-left));top:calc(108px + env(safe-area-inset-top));z-index:9;display:flex;align-items:center;gap:10px;min-height:48px;padding:0 22px;background:#20242a;color:#fff;font-size:16px;font-weight:600;white-space:nowrap;touch-action:manipulation;clip-path:polygon(10px 0,100% 0,calc(100% - 10px) 100%,0 100%);animation:ses-gir .2s ease-out}
.ses-sus[hidden]{display:none}.ses-sus:focus-visible{outline:2px solid #fff;outline-offset:-4px}
@keyframes ses-gir{from{opacity:0;transform:scale(.97)}}
@media (prefers-reduced-motion:reduce){.ses-sus{animation:none}}`;
const HOPARLOR = '<svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5V14.5H8L13 19V5L8 9.5ZM17 9.5L22 14.5M22 9.5L17 14.5"/></svg>';

/* Telefonda bu dilde internetsiz ses: yoksa susulur. Uzaktaki ses (localService: false) metni dışarı yollardı */
export function sesSec(sesler, dil) {
  const uy = sesler.filter((v) => v.localService && v.lang.replace('_', '-').toLowerCase().startsWith(dil));
  return uy.find((v) => v.default) || uy[0] || null;
}

export class Ses {
  /* kok: panelin kökü (Sustur düğmesi yanına konur); ciz: ayar değişince paneli yeniden çizer; soyle: ekrandaki kısa haber */
  constructor(kok, ciz, soyle) {
    this.kural = new ZSES.Kural(); this.secim = oku(); this.konusan = 0; this.ciz = ciz; this.soyle = soyle; this.s = window.speechSynthesis;
    const st = document.createElement('style'); st.textContent = CSS; document.head.append(st);
    const b = this.dug = document.createElement('button'); b.type = 'button'; b.classList.add('ses-sus', 'koyu'); b.hidden = true; b.innerHTML = HOPARLOR + '<span>Sesi kapat</span>';
    b.addEventListener('click', () => { this.hepsiniKapat(); }); kok.after(b);
    if (!this.s) return;
    this.s.addEventListener?.('voiceschanged', () => this.ciz()); this.s.getVoices();
    /* Tarayıcı, sayfaya bir kez dokunulmadan konuşturmaz */
    addEventListener('pointerup', () => { if (this.acik()) { const u = new SpeechSynthesisUtterance(' '); u.volume = 0; this.s.speak(u); } }, { once: true });
  }
  ses() { return this.s ? sesSec(this.s.getVoices(), ZDIL.dil) : null; }
  acik() { return SECIM.some((k) => this.secim[k]); }
  yaz() { try { localStorage.setItem(AD, SECIM.filter((k) => this.secim[k]).join()); } catch { /* bu oturumda geçerli */ } }
  sec(k) {
    this.secim = { ...this.secim, [k]: !this.secim[k] }; this.yaz();
    if (!this.secim[k]) this.sus(); else this.konus({ sinif: 1, parca: [HABER[k]] });
    this.ciz();
  }
  hepsiniKapat() { this.secim = { ...KAPALI }; this.yaz(); this.sus(); this.soyle('Ses kapandı. Ayarlar’dan yeniden açılır', 3200); this.ciz(); }
  sus() { this.no = (this.no || 0) + 1; this.konusan = 0; this.s?.cancel(); clearTimeout(this.t); this.dug.hidden = true; }
  konus(x) {
    const v = this.ses(); if (!v) return;
    this.s.cancel(); const no = this.no = (this.no || 0) + 1; this.konusan = x.sinif;
    const u = this.u = new SpeechSynthesisUtterance(x.parca.map((p) => ZDIL.cevir(p)).join(' '));                      // this.u: çöp toplayıcı sözü yarıda silmesin
    u.voice = v; u.lang = v.lang; u.rate = 1.05;
    const bitti = () => { if (this.no !== no) return; this.konusan = 0; clearTimeout(this.t); this.t = setTimeout(() => { this.dug.hidden = true; }, 2500); };
    u.onend = u.onerror = bitti; clearTimeout(this.t); this.t = setTimeout(bitti, 12000);                              // bitti haberi gelmezse susup kalmasın
    this.dug.hidden = !x.ad; this.s.speak(u);                                                                           // düğme sürerken çıkar; STOP’tan uzakta, sol üsttedir
  }
  oku(d) { const x = this.kural.oku(d, an(), this.secim, this.konusan); if (x) x.parca.length ? this.konus(x) : this.sus(); }
  koptu() { const x = this.kural.koptu(an(), this.secim, this.konusan); if (x) this.konus(x); }
  /* Ayarlar'daki üç satır */
  deger(dug, tur, koc) {
    const yok = !this.s || (this.s.getVoices().length > 0 && !this.ses());
    return { u: dug('sesUyari', this.secim.uyari, () => this.sec('uyari')), y: dug('sesYaris', this.secim.yaris, () => this.sec('yaris')), k: dug('sesKoc', this.secim.koc, () => this.sec('koc')), tur, koc,
      not: yok ? (ZDIL.dil === 'en' ? 'Bu telefonda internetsiz İngilizce ses yok' : 'Bu telefonda internetsiz Türkçe ses yok') : 'Pil, engel ve bağlantı. Telefonun kendi sesiyle' };
  }
}
