/* Zifyr tur araçları: bölüm süreleri, kalkış ışığı, işaret avı (araç tarafı: pi/tur_ek.py). surus-isaret.js'in sayfa ve çubuk düzenini
   kullanır, girişleri onun tur sayfasındadır; sürüş ekranına yeni düğme eklemez. İki tur karşılaştırma: surus-kiyas.js. */
import { Kiyas } from './surus-kiyas.js';
const tr = (n, k = 1) => n.toFixed(k).replace('.', ','), sn = (ms) => tr(ms / 1000, 2);
const kac = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const OK = '<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"><path d="M9 5L16 12L9 19"></path></svg>';
const LAMBA = 5;

const CSS = `
.is-yol{display:flex;align-items:center;gap:12px;width:100%;min-height:54px;text-align:left;border-top:1px solid #22262c}
.is-yol>span{flex:1;min-width:0;font-size:17px;line-height:22px}
.is-yol small{display:block;font-size:14px;line-height:18px;color:#a0a7b1}
.is-bas{margin:18px 0 0!important}
.is-sec{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:10px}
.is-sec button{height:44px;font-size:16px;color:#a0a7b1;border-bottom:2px solid #2a2f36}
.is-sec button[aria-pressed=true]{color:#fff;font-weight:600;border-color:#ff3b2f}
ol+.is-tablo{margin-top:20px}
.is-tablo{width:100%;border-collapse:collapse;font-size:17px;line-height:22px}
.is-tablo th{font-size:14px;line-height:18px;font-weight:400;color:#a0a7b1;text-align:right;padding:0 0 6px}
.is-tablo td{height:40px;border-top:1px solid #22262c;text-align:right}
.is-tablo :is(th,td):first-child{text-align:left}
.is-tablo td.iyi{font-weight:600}
.is-lamba{display:flex;gap:8px;flex:none}
.is-lamba i{width:26px;height:26px;border-radius:50%;background:#20242a;box-shadow:inset 0 0 0 1.5px #59616c}
.is-lamba i.yan{background:#ff3b2f;box-shadow:none}
.is-lamba.iri{justify-content:center;gap:14px;padding:10px 0}.is-lamba.iri i{width:40px;height:40px}
.is-ara{pointer-events:auto;flex:none;height:44px;min-width:44px;display:grid;place-items:center;font-size:24px;background:#20242a}
.is-ara:disabled{color:#59616c}
.is-adet{display:flex;align-items:center;gap:12px;min-height:54px}.is-adet>span{flex:1}.is-adet output{min-width:32px;text-align:center;font-size:24px;font-weight:600}
.is-ipucu{display:flex;align-items:center;gap:12px;min-height:54px;border-top:1px solid #22262c}
.is-ipucu b{width:28px;font-size:20px;font-weight:600;text-align:center}
.is-ipucu input{pointer-events:auto;flex:1;min-width:0;height:44px;box-sizing:border-box;padding:0 12px;border:0;background:#14171b;box-shadow:inset 0 0 0 1px #59616c;color:#eef1f5;font:inherit;font-size:16px;user-select:text;-webkit-user-select:text;touch-action:manipulation}
.is-ipucu input::placeholder{color:#a0a7b1}
.is-cubuk .no{flex:none;min-width:34px;font-size:40px;line-height:44px;font-weight:600;text-align:center}
.is-cubuk.var{box-shadow:0 0 0 1.5px #eef1f5,0 8px 24px rgb(4 6 10 / .6)}
.is-son{font-size:64px;line-height:68px;font-weight:300;letter-spacing:-.02em}
@media (prefers-reduced-motion:no-preference){.is-cubuk .no.yeni{animation:is-no .28s cubic-bezier(.2,.8,.2,1)}@keyframes is-no{from{opacity:0;transform:scale(.9) translateY(-6px)}}}`;

export class TurEk {
  /* k: surus-isaret.js'in ortak işleri: { uyg, ev, gonder, sure, IK, ac, kapat, acik(), htm, yaz, ciz } */
  constructor(k) {
    Object.assign(this, k); this.kiyas = new Kiyas(k.uyg); this.lamba = 0; this.son = {}; this.zaman = [];
    document.head.append(Object.assign(document.createElement('style'), { textContent: CSS }));
    const p = document.createElement('div');
    p.innerHTML = `
<div class="is-cubuk" data-cubuk="kalkis" hidden><div class="is-lamba" role="img">${'<i></i>'.repeat(LAMBA)}</div><span role="status"><b></b><small></small></span><button data-tek></button><button data-kbirak aria-label="Kapat" style="min-width:44px;padding:0 10px">${this.IK.kapat}</button></div>
<div class="is-cubuk" data-cubuk="av" hidden><span class="no" aria-hidden="true"></span><span role="status"><b></b><small></small></span><span class="buyuk" style="min-width:72px"></span><button data-ac="av"></button></div>
<section class="is-sayfa" data-sayfa="kalkis" role="dialog" aria-modal="true" aria-labelledby="is-h3" hidden>
  <header><h2 id="is-h3" tabindex="-1">Kalkış ışığı</h2><button data-kapat aria-label="Kapat">${this.IK.kapat}</button></header>
  <div class="is-orta"><div class="is-lamba iri" aria-hidden="true">${'<i class="yan"></i>'.repeat(LAMBA)}</div><p>Beş kırmızı sırayla yanar, sonra birden söner. Söndüğü anda gaza bas. Araç kendiliğinden kalkmaz, önünü boş bırak.</p><div class="is-satir" data-durum role="status"></div><p data-rekor></p></div>
  <button class="is-ana" data-kbasla><span></span></button>
</section>
<section class="is-sayfa" data-sayfa="av" role="dialog" aria-modal="true" aria-labelledby="is-h4" hidden>
  <header><h2 id="is-h4" tabindex="-1">İşaret avı</h2><button data-kapat aria-label="Kapat">${this.IK.kapat}</button></header>
  <div class="is-orta"><div class="is-liste"></div><div class="is-satir uy" data-durum role="status" hidden></div></div>
  <button class="is-ana" data-avbasla><span></span></button>
</section>`;
    this.ev.append(...p.children);
    const $ = (s) => this.ev.querySelector(s);
    this.kC = $('[data-cubuk=kalkis]'); this.aC = $('[data-cubuk=av]'); this.kS = $('[data-sayfa=kalkis]'); this.aS = $('[data-sayfa=av]');
    this.ev.addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) this.tikla(b); });
    this.aS.addEventListener('keydown', (e) => { if (e.target.matches('input') && e.code !== 'Escape' && e.code !== 'Tab') e.stopPropagation(); });      // yazarken sürüş kısayolları çalışmasın
    this.aS.addEventListener('change', (e) => { if (e.target.matches('input')) this.ipucuGonder(); });
  }
  V() { return this.uyg.arka.hello && this.uyg.arka.son?.isaret; }
  tikla(b) {
    const D = this.V(), d = b.dataset; if (!D) return;
    if ('kbasla' in d || 'tek' in d) { if (b.getAttribute('aria-disabled') === 'true') { this.uyg.soyle(D.kalkis.engel); return; } this.basladi(); }
    else if ('kbirak' in d) { this.gizle = D.kalkis.no; this.gonder('kalkisBirak'); this.ciz(D); }
    else if ('avbasla' in d) {
      if (D.av.durum === 'suruyor') { this.gonder('avBirak'); return; }
      if (D.av.durum === 'bitti' && !this.hazirlik) { this.hazirlik = true; this.gonder('avBirak'); this.ciz(D); return; }
      if (b.getAttribute('aria-disabled') === 'true') { this.uyg.soyle(D.av.engel); return; }
      this.ipucuGonder(); this.gonder('avBasla'); this.avIstek = D.av.no;
    }
    else if (d.adet) { this.adet = Math.max(3, Math.min(10, (this.adet ?? D.av.adet) + +d.adet)); this.gonder('avAyar', { adet: this.adet }); this.ciz(D); }
    else if (d.karisik) { this.karisik = d.karisik === '1'; this.gonder('avAyar', { karisik: this.karisik }); this.ciz(D); }
    else if (d.bolum) { this.yontem = d.bolum; this.gonder('bolumAyar', { yontem: d.bolum }); this.ciz(D); this.yenile(); }
    else if ('gun' in d) { this.kapat(); this.uyg.yarisGunu.ac(); }
    else if ('operasyon' in d) { this.kapat(); this.uyg.operasyon.ac(); }
    else if ('kiyas' in d) { this.kapat(); this.kiyas.ac(); }
  }
  basladi() {
    this.gonder('kalkisBasla'); this.gizle = null; if (this.acik()) this.kapat();
    if (!['surus', 'kamera', 'park'].includes(this.uyg.state.ekran)) this.uyg.git('surus');
  }
  ipucuGonder() {
    const g = [...this.aS.querySelectorAll('.is-ipucu input')]; if (!g.length) return;
    this.ipucu = { ...this.ipucu, ...Object.fromEntries(g.map((e) => [e.dataset.no, e.value.trim()])) }; this.gonder('avAyar', { ipucu: this.ipucu });
  }
  acildi(ad) { if (ad === 'av') { const a = this.V()?.av; this.hazirlik = a?.durum !== 'bitti'; this.adet = this.karisik = this.ipucu = null; this.avGovde = ''; } this.yontem = null; }

  /* Araçtan hemen gelen ileti: ışıkları telefon da aynı anda yakıp söndürür. Sönme anı 0,25 sn önce gelir, yol süresinin yarısı düşülür. */
  mesaj(d) {
    for (const z of this.zaman) clearTimeout(z); this.zaman = [];
    const gidis = Math.min(200, (this.uyg.arka.gecikme?.komut || 0) / 2), sonra = (ms, f) => this.zaman.push(setTimeout(f, Math.max(0, ms - gidis)));
    if (d.evre === 'isik') { this.gizle = null; this.lamba = 0; this.sondu = false; this.yerel = d.no; for (let i = 0; i < d.lamba; i++) sonra(d.bas_ms + i * d.aralik_ms, () => { this.lamba = i + 1; this.yak(); }); this.izle(); }
    else if (d.evre === 'sonecek') { this.lamba = LAMBA; this.yak(); sonra(d.kalan_ms, () => { this.lamba = 0; this.sondu = true; this.yak(); }); }
    else { this.lamba = 0; this.sondu = false; this.yerel = null; this.yak(); }
  }
  yak() { [...this.kC.querySelectorAll('i')].forEach((e, i) => e.classList.toggle('yan', i < this.lamba)); if (this.sondu) this.yaz(this.kC.querySelector('b'), 'Gaza bas'); }
  /* Gaz 20 Hz'lik komutu beklemeden haber verilir: ölçüme 50 ms'ye varan ek gecikme girmesin. Gazı bu ileti açmaz, sürüş komutu açar. */
  izle() {
    const no = this.yerel, u = this.uyg, bak = () => {
      if (this.yerel !== no) return;
      if ((u.tut.g && u.dok.g > 0.05) || u.tus.has('KeyW') || u.tus.has('ArrowUp')) { this.gonder('kalkisGaz'); return; }
      requestAnimationFrame(bak);
    }; requestAnimationFrame(bak);
  }

  /* ---------- Tur sayfasına eklenen parçalar ---------- */
  girisler(oz) {
    const s = (nitelik, ad, alt) => `<button class="is-yol" ${nitelik}><span>${ad}<small>${alt}</small></span>${OK}</button>`;
    return (oz.kalkis_isigi ? s('data-ac="kalkis"', 'Kalkış ışığı', 'Tepki süreni ölç') : '') + (oz.isaret_avi ? s('data-ac="av"', 'İşaret avı', 'Saklanan işaretleri sırayla bul') : '')
      + (oz.tur_sayaci ? s('data-kiyas', 'İki turu karşılaştır', 'Zamanı nerede kaybettiğini gör') : '')
      + (this.uyg.yarisGunu?.var_() ? s('data-gun', 'Yarış günü', 'Pit durağı, rakip tur, sanal pist') : '') + (this.uyg.operasyon?.var_() ? s('data-operasyon', 'Operasyon', 'Görevler, mürettebat, sonar görüşü') : '');
  }
  bolumSecim(B) {
    const y = this.yontem || B.yontem, d = (k, ad) => `<button data-bolum="${k}" aria-pressed="${y === k}">${ad}</button>`;
    return `<h3 class="is-bas">Tur bölümleri</h3><div class="is-sec" role="group" aria-label="Tur bölümleri">${d('yol', 'Eşit yol')}${d('isaret', 'Levhayla')}</div><p style="padding:8px 0 2px;font-size:14px;line-height:18px">${y === 'yol' ? `Her tur ${B.sayi} eşit parçaya ayrılır.` : 'Pist kenarına 13–17 numaralı levhaları dik koy, yüzleri gelen araca baksın.'}</p>`;
  }
  bolumTablo(B) {
    if (!B.en_iyi.length) return '';
    const h = (x) => (x == null ? '—' : sn(x));
    return `<table class="is-tablo"><thead><tr><th scope="col">Bölüm</th><th scope="col">Son tur</th><th scope="col">En iyi</th></tr></thead><tbody>${B.en_iyi.map((x, i) => `<tr><td>${i + 1}</td><td${B.son[i] != null && B.son[i] === x ? ' class="iyi"' : ''}>${h(B.son[i])}</td><td>${h(x)}</td></tr>`).join('')}</tbody></table>${B.olasi == null ? '<p style="padding:8px 0 14px">Bir bölüm hiç ölçülmedi, olası en iyi tur hesaplanamıyor.</p>' : '<p style="padding:8px 0 14px">Olası en iyi, en hızlı bölümlerin toplamıdır.</p>'}`;
  }
  /* Viraj koçu: kendi en iyi turuna göre en çok süre kaybedilen üç viraj */
  kocTablo(K) {
    if (!K?.liste?.length) return '';
    return `<h3>Süre kaybettiğin virajlar</h3><ol>${K.liste.map((v) => `<li><span>${v.yon === 'sag' ? `${v.viraj}. viraj, sağa` : `${v.viraj}. viraj, sola`}<small>${v.oneri ? ZSES.KOC[v.oneri] : 'En iyi turundan yavaş'}</small></span><b>+${sn(v.kayip * 1000)}</b></li>`).join('')}</ol>`;
  }

  /* ---------- Çizim (surus-isaret.js ciz() içinden) ---------- */
  ciz(D) {
    const acik = this.acik(), K = D.kalkis, A = D.av, now = performance.now(), { htm, yaz } = this;
    // Kalkış şeridi
    const olcuyor = K.durum === 'isik' || K.durum === 'sondu', goster = (olcuyor || K.durum === 'bitti' || (K.neden && this.gorulenK === K.no)) && this.gizle !== K.no && !acik;
    if (olcuyor) this.gorulenK = K.no;
    if (K.durum === 'bitti' && this.gorulenK == null) this.gizle = K.no;      // ekran açılmadan önce biten ölçüm
    this.kC.hidden = !goster;
    if (goster) {
      const r = K.sonuc, l = this.kC.querySelector('.is-lamba'), tek = this.kC.querySelector('[data-tek]'); l.hidden = !olcuyor; tek.hidden = olcuyor; tek.setAttribute('aria-disabled', String(!!K.engel)); yaz(tek, 'Yeniden');
      if (this.yerel == null && olcuyor) { this.lamba = K.yanan; this.yak(); }
      l.setAttribute('aria-label', `${this.lamba} ışık yanıyor`);
      const [b, s] = olcuyor ? (K.durum === 'sondu' || this.sondu ? ['Gaza bas', ''] : ['Sönünce bas', K.bant ? '' : 'Araçtaki bant kapalı, buradan izle']) : !r ? ['Kalkış durdu', K.neden || ''] : this.sonucYazi(r, K);
      yaz(this.kC.querySelector('b'), b); yaz(this.kC.querySelector('small'), s); this.kC.querySelector('small').hidden = !s;
      this.kC.classList.toggle('uy', !olcuyor && (!r || r.tur !== 'tamam')); this.kC.classList.toggle('var', !!r?.rekor && r.tur === 'tamam');
    }
    // Av şeridi
    if (A.durum === 'suruyor' && this.avNo !== A.no) { this.avNo = A.no; this.avBitti = null; if (acik === 'av') this.kapat(); if (!['surus', 'kamera', 'park'].includes(this.uyg.state.ekran)) this.uyg.git('kamera'); }
    if (this.avSure !== A.sure) { this.avSure = A.sure; this.avT = now; }
    if (A.olay && A.olay.sira !== this.olaySira) { if (this.olaySira != null || A.durum === 'suruyor') this.olayT = now; this.olaySira = A.olay.sira; }
    if (this.avOnce === 'suruyor' && A.durum === 'kapali' && A.neden) this.uyg.soyle(`Av bitti: ${A.neden.charAt(0).toLocaleLowerCase('tr')}${A.neden.slice(1)}`, 3200);
    if (this.avOnce === 'suruyor' && A.durum === 'bitti') this.avBitti = A.no;
    this.avOnce = A.durum;
    const surer = A.durum === 'suruyor', yeniBitti = A.durum === 'bitti' && this.avBitti === A.no;
    this.aC.hidden = !!acik || !this.kC.hidden || !(surer || yeniBitti);
    if (!this.aC.hidden) {
      const no = this.aC.querySelector('.no'), taze = now - (this.olayT || -1e9) < 2600, yanlis = surer && taze && A.olay?.tur === 'yanlis';
      no.hidden = !surer; this.aC.querySelector('.buyuk').hidden = !surer; yaz(this.aC.querySelector('[data-ac]'), surer ? 'Bitir' : 'Sonuç');
      if (surer) {
        if (no.textContent !== String(A.hedef)) { no.textContent = A.hedef; no.classList.remove('yeni'); void no.offsetWidth; no.classList.add('yeni'); }
        const el = this.aC.querySelector('small'); el.translate = !(A.ipucuYazi && !D.neden && !yanlis && A.uzak == null);
        yaz(this.aC.querySelector('b'), yanlis ? `Bu ${A.olay.no} numara, yanlış işaret` : A.uzak != null ? `Görünüyor, ${tr(A.uzak)} m` : `Sıradaki işaret ${A.bulunan + 1} / ${A.toplam}`);
        yaz(el, D.neden || (yanlis ? `Aradığın ${A.hedef} numara` : A.uzak != null ? 'Yaklaş ve kameraya göster' : A.ipucuYazi || (A.gorulduS != null ? `${A.gorulduS} sn önce görmüştün` : 'Henüz görülmedi')));
      } else { yaz(this.aC.querySelector('b'), `Av bitti, ${this.sure(A.sure)}`); yaz(this.aC.querySelector('small'), this.rekorYazi(A)); }
      this.aC.classList.toggle('uy', yanlis || (surer && !!D.neden)); this.aC.classList.toggle('var', !yanlis && surer && (A.uzak != null || (taze && A.olay?.tur === 'bulundu')));
    }
    if (yeniBitti && !acik && Math.abs(this.uyg.arka.son.speed) < 0.05 && !this.uyg.tut.g && !this.uyg.state.g) { this.avBitti = null; this.ac('av'); }      // sonuç araç durunca açılır: pedalların üstünü sürerken örtmez
    if (acik === 'kalkis') this.kalkisSayfa(K); if (acik === 'av') this.avSayfa(A);
  }
  saat() { const A = this.V()?.av; if (A?.durum === 'suruyor' && !this.aC.hidden) this.yaz(this.aC.querySelector('.buyuk'), tr((A.sure + performance.now() - this.avT) / 1000, 1)); }
  sonucYazi(r, K) {
    if (r.tur === 'yok') return ['Gaz gelmedi', 'Işıklar sönünce 3 saniye beklendi'];
    if (r.tur === 'erken') return ['Erken kalktın', r.once_ms != null ? `Işıklar sönmeden ${sn(r.once_ms)} sn önce bastın` : 'Işığı görmeden basmış olmalısın, 0,10 saniyenin altı sayılmaz'];
    const pay = r.kol ? 'Kolun kendi gecikmesi içinde' : r.pay_ms == null ? 'Gecikme ölçülmedi, gerçeği daha kısa' : `Ölçülen ${sn(r.ham_ms)}, bağlantı payı ${sn(r.pay_ms)}`;
    return [`Tepki yaklaşık ${sn(r.tepki_ms)} sn${r.rekor ? ', en iyin' : ''}`, pay];
  }
  kalkisSayfa(K) {
    const d = this.kS.querySelector('[data-durum]'), b = this.kS.querySelector('[data-kbasla]'), r = this.kS.querySelector('[data-rekor]');
    this.htm(d, `${K.engel ? this.IK.yok : this.IK.var_}<span>${K.engel || (K.bant ? 'Hazır. Işıklar aracın ön bandında ve burada yanar' : 'Hazır. Araçtaki bant kapalı, ışıklar yalnız burada yanar')}</span>`); d.classList.toggle('uy', !!K.engel);
    this.yaz(r, K.en_iyi == null ? 'Süre yaklaşıktır: telefon ile araç arasındaki gecikme ölçülüp düşülür.' : `En iyi tepkin yaklaşık ${sn(K.en_iyi)} sn, ${K.sayi} deneme.`);
    b.setAttribute('aria-disabled', String(!!K.engel)); this.yaz(b.firstElementChild, K.engel ? 'Kalkış başlatılamıyor' : 'Işıkları başlat');
  }
  rekorYazi(A) { const f = A.onceki == null ? 0 : A.sure - A.onceki; return A.onceki == null ? 'Bu dizilişte ilk süren' : f < 0 ? `Yeni rekor, ${sn(-f)} sn daha hızlı` : `Rekordan ${sn(f)} sn yavaş`; }
  avSayfa(A) {
    const L = this.aS.querySelector('.is-liste'), b = this.aS.querySelector('[data-avbasla]'), d = this.aS.querySelector('[data-durum]'), surer = A.durum === 'suruyor', sonuc = A.durum === 'bitti' && !this.hazirlik;
    this.yaz(this.aS.querySelector('h2'), sonuc ? 'Av bitti' : 'İşaret avı');
    if (sonuc) {
      this.htm(L, `<div class="is-son">${this.sure(A.sure)}</div><p>${this.rekorYazi(A)}. ${A.yanlis ? `${A.yanlis} yanlış işaret okuttun.` : 'Hiç yanlış okutmadın.'}</p><ol style="padding-top:14px">${A.ara.map((x) => `<li><span>${x.no} numara</span><b>${sn(x.ms)}</b></li>`).join('')}</ol>`); this.avGovde = '';
      d.hidden = true; b.setAttribute('aria-disabled', 'false'); this.yaz(b.firstElementChild, 'Yeni av'); b.style.background = ''; return;
    }
    if (surer) { this.htm(L, `<p>${A.toplam} işaretin ${A.bulunan} tanesi bulundu. Av sürüyor.</p>`); this.avGovde = ''; d.hidden = true; b.setAttribute('aria-disabled', 'false'); this.yaz(b.firstElementChild, 'Avı bitir'); b.style.background = '#2a2f36'; return; }
    const n = this.adet ?? A.adet, k = this.karisik ?? A.karisik; this.ipucu ??= { ...A.ipucu };
    const im = `${n}|${k}`; if (this.avGovde !== im) {      // yazılan ipucu silinmesin: gövde yalnız sayı ya da sıra değişince yeniden kurulur
      for (const e of L.querySelectorAll('.is-ipucu input')) this.ipucu[e.dataset.no] = e.value;
      this.avGovde = im; L.is_ = null;
      const odak = L.contains(document.activeElement) ? Object.entries(document.activeElement.dataset)[0] : null;
      L.innerHTML = `<p>İşaret avı levhalarını (1–${n}) dağıt, yüzleri açıkta kalsın. Aracı sen sürersin. İstenen işarete 1,5 metreye kadar yaklaşınca okunur.</p>
<div class="is-adet"><span>İşaret sayısı</span><button class="is-ara" data-adet="-1" aria-label="Azalt"${n <= 3 ? ' disabled' : ''}>−</button><output>${n}</output><button class="is-ara" data-adet="1" aria-label="Artır"${n >= 10 ? ' disabled' : ''}>+</button></div>
<div class="is-sec" role="group" aria-label="Sıra"><button data-karisik="1" aria-pressed="${k}">Karışık sıra</button><button data-karisik="0" aria-pressed="${!k}">Sırayla</button></div>
<h3 class="is-bas">İpuçları (istersen)</h3>${Array.from({ length: n }, (_, i) => `<label class="is-ipucu"><b>${i + 1}</b><input data-no="${i + 1}" type="text" maxlength="60" autocomplete="off" enterkeyhint="done" aria-label="${i + 1} numaranın ipucu" placeholder="Nereye koydun?" value="${kac(this.ipucu[i + 1] || '')}"></label>`).join('')}`;
      if (odak) L.querySelector(`[data-${odak[0]}="${odak[1]}"]:not(:disabled)`)?.focus();
    }
    d.hidden = !A.engel; if (A.engel) this.htm(d, `${this.IK.yok}<span>${A.engel}</span>`);
    b.setAttribute('aria-disabled', String(!!A.engel)); this.yaz(b.firstElementChild, A.engel ? 'Av başlatılamıyor' : 'Avı başlat'); b.style.background = '';
  }
}
