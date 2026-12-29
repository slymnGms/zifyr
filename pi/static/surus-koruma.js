/* Zifyr koruma ekranı: bağlantı ve sıcaklık şeridi, unutulan araç uyarısı, kapandı ekranı. Belge: koruma.md.
   Sürüş ekranının şablonuna karışmaz; #uyg üstüne kendi katmanını koyar. Kararı araç verir, burası gösterir. */
const CSS = `
.krm-serit{position:absolute;left:var(--krm-sol,0);right:0;top:var(--krm-ust,92px);z-index:6;display:flex;justify-content:center;pointer-events:none;padding:0 16px}
.krm-serit span{display:flex;align-items:center;gap:8px;padding:6px 18px;background:#20242a;color:#eef1f5;font-size:15px;line-height:20px;font-weight:600;clip-path:polygon(8px 0,100% 0,calc(100% - 8px) 100%,0 100%);animation:krm-gir .2s ease-out}
.krm-serit[data-tur=hiz] span{background:#8f1d16}
.krm-serit svg{flex:none}
.krm-perde{position:absolute;inset:0;z-index:20;display:flex;align-items:flex-end;justify-content:center;background:rgb(6 7 8 / .82);touch-action:auto}
.krm-kutu{box-sizing:border-box;width:min(100%,460px);max-height:100%;overflow:auto;padding:28px 24px calc(24px + env(safe-area-inset-bottom));background:#14171b;animation:krm-gir .22s ease-out}
.krm-kutu h1{margin:0 0 8px;font-size:28px;line-height:32px;font-weight:600;text-wrap:balance}
.krm-kutu p{margin:0 0 16px;font-size:17px;line-height:24px;color:#c9ced6;text-wrap:pretty}
.krm-kutu .krm-dip{margin:14px 0 0;font-size:14px;line-height:20px;color:#a0a7b1}
.krm-kutu button,.krm-kutu a{box-sizing:border-box;display:flex;align-items:center;justify-content:center;text-decoration:none;width:100%;min-height:56px;background:#c4231a;color:#fff;font-size:18px;font-weight:600;clip-path:polygon(12px 0,100% 0,calc(100% - 12px) 100%,0 100%);transition:transform .15s ease-out}
.krm-kutu .krm-iki{margin-top:10px;background:#20242a;min-height:48px;font-size:16px}
.krm-kutu [hidden]{display:none}
.krm-kutu button:focus-visible,.krm-kutu a:focus-visible{outline-offset:-5px}
.krm-perde[data-son]{align-items:center;background:#060708}
.krm-perde[data-son] .krm-kutu{background:none}
[data-dortlu] .krm-serit,[data-stop] .krm-serit{display:none}
[hidden].krm-serit,[hidden].krm-perde{display:none}
@media (orientation:landscape) and (max-height:500px){.krm-serit{top:56px}body:has(.is-sayfa:not(.ot-sayfa):not([hidden])) .krm-serit{right:400px}.krm-perde{align-items:center}}
@keyframes krm-gir{from{opacity:0;transform:scale(.97)}}
@media (prefers-reduced-motion:reduce){.krm-serit span,.krm-kutu{animation:none}.krm-kutu button,.krm-kutu a{transition:none}}`;
const CUBUK = (n) => `<svg aria-hidden="true" width="18" height="14" viewBox="0 0 18 14">${[0, 1, 2].map((i) => `<path d="M${1 + i * 6} ${10 - i * 4}h4V14h-4z" fill="${i < n ? '#fff' : 'rgb(255 255 255 / .3)'}"/>`).join('')}</svg>`;
const ISI = '<svg aria-hidden="true" width="12" height="16" viewBox="0 0 12 16" fill="none" stroke="#fff" stroke-width="1.6"><path d="M4 9V3a2 2 0 0 1 4 0v6a3.5 3.5 0 1 1-4 0z"/></svg>';
const AD = { motor: 'Motor', esc: 'Motor sürücüsü' }, buyuk = (s) => s.charAt(0).toLocaleUpperCase('tr') + s.slice(1);
const dk = (sn) => (sn >= 60 ? `${Math.floor(sn / 60)}:${String(sn % 60).padStart(2, '0')}\u00a0dk` : `${sn}\u00a0sn`);

const eksi = (c) => `${c} °C`.replace('-', '−');

/* Şeritte tek mesaj görünür; en önemlisi önce */
export function seritSec(k, izle = false) {
  if (!k) return null;
  for (const x of ['motor', 'esc']) if (k.isi[x].durum === 'durdu') return { tur: 'hiz', ik: ISI, yazi: `${AD[x]} çok sıcak${k.isi[x].c == null ? '' : `, ${k.isi[x].c} °C`}. Soğuyunca sürersin` };
  if (k.goruntu?.donuk && !izle) return { tur: 'hiz', ik: ISI, yazi: 'Görüntü dondu, gaz kesildi' };
  const b = k.bag;
  if (!b.kol && (b.kademe === 'kotu' || b.kademe === 'zayif')) return { tur: 'hiz', ik: CUBUK(b.kademe === 'kotu' ? 0 : 1), yazi: izle ? `Bağlantı ${b.kademe === 'kotu' ? 'çok zayıf' : 'zayıf'}` : `Bağlantı ${b.kademe === 'kotu' ? 'çok zayıf' : 'zayıf'}, hız sınırlı` };
  for (const x of ['motor', 'esc']) {
    if (k.isi[x].durum === 'kisik') return { tur: 'uyari', ik: ISI, yazi: `${AD[x]} ısındı, ${k.isi[x].c} °C. Güç azaldı` };
    if (k.isi[x].durum === 'kopuk') return { tur: 'uyari', ik: ISI, yazi: `${AD[x]} sıcaklığı ölçülmüyor. Güç azaldı` };
  }
  const p = k.soguk;
  if (p?.coktu) return { tur: 'uyari', ik: ISI, yazi: 'Pil gerilimi düştü, gaz kısıldı' };
  if (p?.durum === 'isit') return { tur: 'uyari', ik: ISI, yazi: `Pil çok soğuk, ${eksi(p.c)}. Sürmeden önce ısıt` };
  if (p?.durum === 'soguk') return { tur: 'uyari', ik: ISI, yazi: `Pil soğuk, ${eksi(p.c)}. Güç azaldı` };
  if (p?.durum === 'kopuk') return { tur: 'uyari', ik: ISI, yazi: 'Pil sıcaklığı ölçülmüyor. Güç azaldı' };
  if (!b.kol && b.kademe === 'uyari') return { tur: 'uyari', ik: CUBUK(2), yazi: 'Bağlantı zayıflıyor, araca yaklaş' };
  if (k.unutma.hata) return { tur: 'uyari', ik: '', yazi: 'Araç kendini kapatamadı. Pil fişini çek' };
  return null;
}

/* Tanılama satırları: ölçülmeyene sayı yazılmaz */
export function korumaSatir(k) {
  const isi = (x) => {
    const q = k?.isi[x], ad = `${AD[x]} sıcaklığı`;
    if (!q || q.durum === 'yok') return { ad, de: 'Ölçülmüyor', alt: 'Sensör takılı değil', uy: false };
    if (q.c == null) return { ad, de: 'Ölçülmüyor', alt: q.durum === 'bekliyor' ? 'Ölçüm bekleniyor' : 'Sensör kopuk, güç azaltıldı', uy: q.durum !== 'bekliyor' };
    return { ad, de: `${q.c} °C`, alt: q.durum === 'iyi' ? '' : q.durum === 'durdu' ? 'Motor gücü kapalı, soğuyor' : `Güç %${q.guc}`, uy: q.durum !== 'iyi' };
  };
  const b = k?.bag, AD_K = { iyi: 'İyi', uyari: 'Zayıflıyor', zayif: 'Zayıf', kotu: 'Çok zayıf' };
  const olcu = b ? [b.kayip == null ? '' : `kayıp %${b.kayip}`, `Pi Wi-Fi ${b.sinyal == null ? 'ölçülmüyor' : `${b.sinyal} dBm`.replace('-', '−')}`].filter(Boolean).join(', ') : '';
  const bag = { ad: 'Telefon bağlantısı', de: !b?.olculdu ? 'Ölçülmüyor' : b.gecikme == null ? AD_K[b.kademe] : `${b.gecikme} ms`, alt: b?.olculdu ? `${AD_K[b.kademe]}, ${olcu}` : buyuk(olcu), uy: !!b && b.kademe !== 'iyi' };
  const p = k?.soguk;
  const pil = { ad: 'Pil soğuk koruması', de: !p || ['yok', 'kopuk'].includes(p.durum) ? 'Ölçülmüyor' : p.durum === 'iyi' ? 'Hazır' : `Güç %${p.guc}`, alt: !p || p.durum === 'yok' ? 'Soğukta güç kendiliğinden azalmaz' : p.durum === 'kopuk' ? 'Ölçüm kesildi, güç azaltılmış kaldı' : p.durum === 'iyi' ? '' : `Pil ${eksi(p.c)}`, uy: !!p && ['soguk', 'isit', 'kopuk'].includes(p.durum) };
  const dir = { ad: 'Direksiyon sıkışması', de: 'Algılanmaz', alt: 'Sensörü yok. Teker takılırsa direksiyonu bırak', uy: false };
  return { isi: [isi('motor'), isi('esc')], bag, pil, dir };
}

export class KorumaEkrani {
  constructor(kok, gonder) {
    const s = document.createElement('style'); s.textContent = CSS; document.head.append(s);
    this.serit = document.createElement('div'); this.serit.className = 'krm-serit koyu'; this.serit.setAttribute('role', 'status'); this.serit.hidden = true;
    this.perde = document.createElement('div'); this.perde.className = 'krm-perde koyu'; this.perde.hidden = true;
    this.perde.innerHTML = '<div class="krm-kutu" role="alertdialog" aria-modal="true" aria-labelledby="krm-b" aria-describedby="krm-y"><h1 id="krm-b"></h1><p id="krm-y"></p><button type="button" class="krm-ana"></button><a class="krm-ana2" download="zifyr-pil.ics"></a><button type="button" class="krm-iki"></button><p class="krm-dip"></p></div>';
    this.gonder = gonder; this.kapaniyor = false;
    [this.dugme, this.bag, this.iki, this.dip] = ['.krm-ana', '.krm-ana2', '.krm-iki', '.krm-dip'].map((x) => this.perde.querySelector(x));
    this.dugme.addEventListener('click', () => { const t = this.simdi?.tap; this.sor(null); this.goster(null); t?.(); });
    this.iki.addEventListener('click', () => this.sor(null));
    this.bag.addEventListener('click', () => setTimeout(() => this.sor(null), 300));                                     // bağlantı takvimi açsın, sonra kapan
    this.perde.addEventListener('keydown', (e) => {
      e.stopPropagation(); if (e.key === 'Escape' && !this.iki.hidden) this.sor(null);
      if (e.key !== 'Tab') return; e.preventDefault();
      const l = [this.dugme, this.bag, this.iki].filter((x) => !x.hidden); l[(l.indexOf(document.activeElement) + (e.shiftKey ? l.length - 1 : 1)) % l.length]?.focus();
    });   // boşluk tuşu alttaki ekrana STOP olarak gitmesin
    kok.after(this.serit, this.perde);
  }
  yaz(el, y) { if (el.textContent !== y) el.textContent = y; }
  goster(d) {
    const acik = !this.perde.hidden;
    if (!d) { if (acik) { this.perde.hidden = true; this.once?.focus?.(); } return; }
    const [b, y] = this.perde.querySelectorAll('h1, p'), ana = d.adres ? this.bag : this.dugme, im = d.tur || d.baslik, yeni = !acik || this.pencere !== im;
    this.simdi = d; this.pencere = im; this.yaz(b, d.baslik); this.yaz(y, d.yazi); this.yaz(ana, d.dugme || ''); this.yaz(this.iki, d.ikinci || ''); this.yaz(this.dip, d.dip || '');
    this.dugme.hidden = !d.dugme || !!d.adres; this.bag.hidden = !d.adres; if (d.adres) this.bag.href = d.adres; this.iki.hidden = !d.ikinci; this.dip.hidden = !d.dip; this.perde.toggleAttribute('data-son', !d.dugme);
    if (!acik) { this.once = document.activeElement; this.perde.hidden = false; }
    if (yeni) { if (d.dugme) ana.focus(); if (!d.ikinci || d.saklama) navigator.vibrate?.([200, 100, 200]); }
  }
  /* Şarj ve saklama pencereleri; unutma uyarısı her zaman önce gelir */
  sor(d) { this.ek = d; if (!this.oncelik) this.goster(d); }
  oku(k) {
    if (!k) return;
    const s = seritSec(k, this.izle), im = s ? s.tur + s.yazi : '';
    if (im !== this.im) { this.im = im; this.serit.hidden = !s; this.serit.dataset.tur = s?.tur || ''; this.serit.innerHTML = s ? `<span>${s.ik}<b style="font-weight:600"></b></span>` : ''; if (s) this.serit.querySelector('b').textContent = s.yazi; }
    const u = k.unutma, fis = u.pilFisi ? ' Kapandıktan sonra pil fişini de çek: bu araçta yazılım pili kesemez.' : '';
    this.kapaniyor = u.durum === 'kapaniyor' || u.durum === 'kapandi'; this.pilFisi = u.pilFisi; this.oncelik = this.kapaniyor || u.durum === 'uyari';
    if (this.kapaniyor && k.saklama?.durum) this.saklama = k.saklama; else if (!this.kapaniyor) this.saklama = null;
    if (u.durum === 'uyari') this.goster({ baslik: `Araç açık kaldı, ${dk(u.kalan)} sonra kapanacak`, yazi: `Bir süredir hareket etmiyor.${fis}`, tur: 'unutma', dugme: 'Açık tut', tap: () => this.gonder({ type: 'unutmaErtele' }) });
    else if (this.kapaniyor) this.son();
    else this.goster(this.ek);
  }
  son() {
    this.serit.hidden = true; this.im = null; this.ek = null;
    const q = this.saklama, sak = !q ? '' : q.durum === 'bos' ? ' Pil boşa yakın: bugün şarj et.' : ' Pil dolu: bir günden uzun bekleyecekse hücre başına 3,8 V’a indir.';
    this.goster(this.pilFisi ? { baslik: 'Şimdi pil fişini çek', yazi: 'Araç unutulduğu için kendini kapatıyor. Pil hâlâ bağlı: fişi çekilmezse boşalmaya devam eder ve bozulabilir. Çekmeden önce Pi’nin yeşil ışığının sönmesini bekle.' + sak }
      : { baslik: 'Araç unutulduğu için kapandı', yazi: 'Güç kartı pili 15 saniye içinde kesecek. Yeniden açmak için burun düğmesine bas.' + sak });
  }
  /* Bağlantı gitti: araç kendini kapattıysa "bağlantı yok" yerine ne yapılacağı görünür */
  /* Bağlantı şeridi görünürken gecikme uyarısı (surus-gecikme.js) aynı şeyi ikinci kez söylemez */
  get seritYazi() { return this.serit.hidden ? '' : this.serit.textContent.trim(); }
  get baglantiSeridi() { return !this.serit.hidden && /^(hiz|uyari)Bağlantı/.test(this.im || ''); }
  koptu() { if (this.kapaniyor) this.son(); else { this.oncelik = false; this.goster(this.ek); this.serit.hidden = true; this.im = null; } }
}
