/* Zifyr sürüş uygulaması, Garaj modu: göze kendiliğinden girme ve çıkma. Araç tarafı: pi/garaj_hat.py, belge: garaj-sozlesme.md.
   Tek dokunuşla başlar; mod asistanı ve freni kendi ayarlar, bitince geri verir. Sayfa kapansa da sürer: garajın izni kesilirse araç durur.
   Sayfa, düğme ve çip surus-otonom.js'indir. */
import { SAYFA, CIP, IK, SIMGE, stil, ic, $, htm, satir, cm, tr, veri, gonder, taze, ciz, soru, acikSayfa } from './surus-otonom.js';

stil.textContent += `
.ot-ic .ga-kod{font:600 20px/28px ui-monospace,Menlo,monospace;letter-spacing:.06em}
.ot-ic .ga-no{display:flex;align-items:center;gap:8px}
.ot-ic .ga-no b{flex:1;font-weight:600}
.ot-ic .ga-no output{min-width:44px;text-align:center;font:700 17px/44px Barlow,system-ui,sans-serif;letter-spacing:0;font-variant-numeric:tabular-nums}
.ot-ic .ga-no button{width:48px;height:44px;background:#2a2f36;font-size:22px;font-weight:600}
.ot-ic .ga-no button:disabled{opacity:.4}`;

const SONUC = { iceride: 'Araç gözde', cikti: 'Araç gözden çıktı', vardi: 'Araç yarış alanındaki yerinde' };
const HAL = { gidiyor: 'Yarış alanından geliyor', yanasiyor: 'Göze yanaşıyor', hizalaniyor: 'Yeniden hizalanıyor', cikiyor: 'Gözden çıkıyor' };
const BEKLE = { yol: 'Garajdan yol izni bekliyor', goz: 'Garajdan giriş izni bekliyor' };
const secim = (ad, baslik, L, secili) => `<fieldset class="ot-sec" role="radiogroup"><legend>${baslik}</legend>${L.map(([a, b]) => `<button role="radio" data-${ad}="${a}" aria-checked="${a === secili}">${b}</button>`).join('')}</fieldset>`;
const S = SAYFA.garaj = { baslik: 'Garaja gir, çık', tur: 'garaj', ust: 'liste', izle: 'garaj', kam: 'arka', var: (D) => D.gr, islem: 'gir', tip: 'tek', no: 100, kod: '', sira: null, son: null, soruldu: false,
  izleEk: () => ({ islem: S.islem, tip: S.tip, no: S.no }),
  gir() { const G = veri()?.gr; this.son = null; this.sira = G?.sira ?? null; if (G?.hat === 'bagli') this.kod = ''; },
  yanit(d) { if (d.kod) this.kod = d.kod; },
  yerel(n) {
    if (n === 'dur') gonder('dur'); else if (n === 'tamam') this.son = null;
    else if (n === 'basla') { this.son = null; gonder(this.islem === 'cik' ? 'cikBas' : 'girBas', this.izleEk()); }
    else if (n === 'kenar') gonder('kenar', { kenar: true }); else if (n === 'esles') gonder('esles', this.soruldu ? { kenar: true } : {});
  },
  ciz(D) {
    const G = D.gr, g = taze(), suren = G.mod, kenar = G.dusmeYok && !G.kenar;
    if (this.sira !== null && G.sira !== this.sira) this.son = { m: SONUC[G.kod] || G.yazi || '', tamam: G.kod in SONUC };
    this.sira = G.sira;
    const kodu = this.kod ? `<div>Garaj kodu<br><output class="ga-kod">${this.kod.match(/.{1,4}/g).join(' ')}</output></div><p>Bu kodu garajın web sayfasına yaz. Kod burada bir daha gösterilmez.</p>` : '';
    this.soruldu = soru() === 'esles' && !!G.dusmeYok;       // kenar sözü yalnız soru ekrandayken verilir
    if (soru() === 'esles') {
      htm(ic, `${G.hat === 'yok' ? '' : satir(IK.dur, 'Yeni kod, garajın elindeki eski kodu geçersiz kılar', true)}${G.dusmeYok ? `${satir(IK.dur, 'Düşme sensörü yok: merdiveni ve masa kenarını görmez', true)}<p>Bunu bir kez soruyoruz. Garaj sonradan taşınırsa yeniden eşleştir.</p>` : ''}`);
      return { alt: [['vazgec', 'Vazgeç'], ['!esles', G.dusmeYok ? 'Yakında kenar yok, kod üret' : 'Evet, yeni kod üret']] };
    }
    if (soru() === 'eslesmeSil') { htm(ic, satir(IK.dur, 'Garaj bu araca bir daha bağlanamaz', true)); return { alt: [['vazgec', 'Vazgeç'], ['eslesmeSil', 'Evet, eşleşmeyi sil']] }; }
    if (G.hat === 'yok') {
      htm(ic, `${g ? satir(IK.dur, g, true) : ''}<p>Araç garaja geri geri, kendi girer. Gözün boş, yolun açık olduğunu garaj bildirir; bu yüzden önce ikisi eşleşmeli.</p><p>Kodu burada üret, garajın web sayfasına yaz. İkisi aynı Wi-Fi’de olmalı. Bir kez yeter.</p>`);
      return G.dusmeYok ? { alt: [['?esles', 'Garaj kodu üret']] } : { ana: 'Garaj kodu üret', is: '!esles' };
    }
    const olcu = `<div class="is-iki"><div>Kalan yol<b>${G.kalan_m == null ? '—' : G.kalan_m >= 1 ? `${tr(G.kalan_m, 2)} m` : cm(Math.max(0, G.kalan_m))}</b></div><div>Ortadan kayma<b>${G.yan_m == null ? '—' : cm(Math.abs(G.yan_m))}</b></div></div>`;
    if (suren) {
      htm(ic, `<h3 class="ot-adim">Garaj modu</h3>${satir(IK.isaret, BEKLE[G.bekliyor] || HAL[G.durum] || (G.bekliyor && G.yan_m != null ? 'Garajdan yol izni bekliyor' : 'Göz işareti aranıyor'), false)}${olcu}<p>Araç kendi sürer, asistanı ve freni kendi ayarlar. Bir şey olursa durur. Direksiyona dokunman da durdurur.</p>`);
      return { ana: 'Aracı durdur', is: '!dur' };
    }
    if (G.hat !== 'bagli') {
      htm(ic, `${kodu}${g ? satir(IK.dur, g, true) : this.son && !this.son.tamam ? satir(IK.dur, this.son.m, true) : satir(IK.ara, 'Garajın bağlanması bekleniyor', false)}<p>Garaj bağlı değilken izin gelmez, araç da göze girmez. Garajın açık ve aynı Wi-Fi’de olduğuna bak.</p>`);
      return { alt: [['?esles', 'Yeni kod'], ['?eslesmeSil', 'Eşleşmeyi sil']] };
    }
    const engel = G.engel[0] || '', s = this.son;
    const [im, m, uy] = g ? [IK.dur, g, true] : s ? [s.tamam ? IK.tamam : IK.dur, s.m, !s.tamam] : kenar ? [IK.dur, 'Düşme sensörü yok: merdiveni ve masa kenarını görmez', true] : engel ? [IK.dur, engel, true] : [IK.tamam, 'Göz işareti görünüyor, yol hazır', false];
    htm(ic, `${satir(im, m, uy)}${secim('islem', 'Ne yapsın', [['gir', 'Göze gir'], ['cik', 'Gözden çık']], this.islem)}${secim('goz', 'Garaj türü', [['tek', 'Tek araçlık'], ['pit', 'Pit']], this.tip)}
      <div class="ga-no"><b id="ga-no">Göz numarası</b><button data-adim="-1" aria-label="Önceki göz"${this.no <= 100 ? ' disabled' : ''}>−</button><output aria-labelledby="ga-no">${this.no}</output><button data-adim="1" aria-label="Sonraki göz"${this.no >= 119 ? ' disabled' : ''}>+</button></div>
      <p>${this.islem === 'gir' ? 'Aracın arkası göze baksın, arka kamera işareti görsün. Bir kez dokun: garaj modu açılır, araç kendi girer ve oturunca durur.' : 'Bir kez dokun: garaj modu açılır, araç düz çıkar ve yolun ortasında durur.'}</p>
      <p>Yalnız benzetimde denendi. Gerçek araçta ilk denemeyi mukavva gözde, elin STOP’ta yap.</p>`);
    if (kenar) return { ana: 'Yakında kenar yok', is: '!kenar' };
    if (s?.tamam) return { ana: 'Tamam', is: '!tamam' };
    return { ana: this.islem === 'gir' ? 'Garaja gir' : 'Garajdan çık', is: '!basla', olmaz: !!engel };
  } };

ic.addEventListener('click', (e) => {
  const d = e.target.closest('button')?.dataset; if (!d) return;
  if (d.islem) S.islem = d.islem; else if (d.goz) S.tip = d.goz; else if (d.adim) S.no = Math.max(100, Math.min(119, S.no + +d.adim)); else return;
  S.son = null; gonder('izle', S.izleEk(), 'garaj'); ciz();
  if (d.adim) $(`[data-adim="${d.adim}"]`, ic)?.focus({ preventScroll: true }); else $(d.islem ? `[data-islem=${d.islem}]` : `[data-goz=${d.goz}]`, ic)?.focus({ preventScroll: true });
});
/* Görevi garaj da başlatabilir: hangi sayfa açık olursa olsun araç ne yaptığını söyler */
CIP.push(({ gr: G }) => (G?.mod && acikSayfa() !== 'garaj' ? [SIMGE.dur, 'Garaj modu', BEKLE[G.bekliyor] || HAL[G.durum] || 'Göz işareti aranıyor'] : null));
