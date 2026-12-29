/* Zifyr sürüş uygulaması: sürücü profilleri ve oyun kolu tuş atama (kumanda-ve-ekran.md). Kural ve kayıt araçtadır (pi/kumanda.py);
   burada yalnız ekranlar ve telefona bağlı kolun tuşları var. surus.js: yer(), mesaj(), deger(), tuslar() ve kolAc() kullanır. */
import { islevVar } from './surus-ozellik.js';
import * as GS from './surus-gercek.js';
import { etkin, satirlar, temel } from './surus-kol.js';
import { DUZENLER, yaz as duzenKaydet, yerler } from './surus-duzen.js';
const AYAR = window.ZIFYR || {}, KOL = AYAR.kol || { tuslar: {}, islevler: {}, varsayilan: {} }, KR = AYAR.karakter || [];
const TEPKI = [['yumusak', 'Yumuşak'], ['orta', 'Orta'], ['tam', 'Tam']], TIT_AD = ['kapalı', 'hafif', 'orta', 'güçlü'], DUZEN_AD = { iki: 'iki el', solak: 'solak', sag: 'yalnız sağ el', sol: 'yalnız sol el' };
const kucuk = (x) => x.toLocaleLowerCase('tr'), tepkiAd = (k) => kucuk(TEPKI.find(([i]) => i === k)?.[1] || '');
export const h = (ad, oz = {}, ...ic) => {
  const e = document.createElement(ad);
  for (const [k, v] of Object.entries(oz)) { if (v == null || v === false) continue; if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v === true ? '' : v); }
  e.append(...ic.flat().filter((x) => x != null && x !== false)); return e;
};
const SVG = (yol, w = 22) => { const N = 'http://www.w3.org/2000/svg', s = document.createElementNS(N, 'svg'), p = document.createElementNS(N, 'path'); for (const [k, v] of Object.entries({ viewBox: '0 0 24 24', width: w, height: w, fill: 'none', stroke: 'currentColor', 'stroke-width': 1.7, 'stroke-linejoin': 'round', 'stroke-linecap': 'round', 'aria-hidden': 'true' })) s.setAttribute(k, v); p.setAttribute('d', yol); s.append(p); return s; };
const GERI = 'M15 4L7 12L15 20', KALEM = 'M4 20L5 15.5L16 4.5L19.5 8L8.5 19L4 20ZM13.5 7L17 10.5', ILERI = 'M9 5L16 12L9 19';

const CSS = `
.kum{font-size:16px;line-height:20px}.kum p,.kma p{margin:0;text-wrap:pretty}.kum small,.kma small{display:block;font-size:14px;line-height:18px;color:var(--soluk)}
.kum ul,.kma ul{list-style:none;margin:0;padding:0}
.kum li{display:flex;align-items:center;gap:4px;border-top:1px solid var(--cizgi)}.kum li:first-child{border-top:0}
.kum .sec{flex:1;min-width:0;min-height:58px;padding:8px 0;display:flex;align-items:center;gap:14px;text-align:left}.kum .sec>span{flex:1;min-width:0}.kum .sec b{font-size:17px;line-height:21px;font-weight:600;overflow-wrap:anywhere}
.kum .imi{flex:none;width:22px;height:18px}.kum .imi path{fill:none;stroke:var(--orta4);stroke-width:1.6}.kum [aria-pressed=true] .imi path{fill:var(--kirmizi);stroke:var(--kirmizi)}
.kum .kalem{flex:none;width:44px;height:44px;display:grid;place-items:center;margin-right:-10px;color:var(--yazi3)}
.kum .fark{display:flex;align-items:center;gap:8px;padding:2px 0 6px 36px;border:0}.kum .fark small{flex:1}
.kmd{min-height:44px;padding:0 20px;background:var(--yuzey3);color:var(--beyaz);font-size:15px;font-weight:600;clip-path:polygon(9px 0,100% 0,calc(100% - 9px) 100%,0 100%)}
.kmd.ana{background:#c4231a;color:var(--ust)}.kmd:disabled{color:var(--soluk);cursor:default}.kum .kmd.tam{width:100%;min-height:48px;margin-top:10px;font-size:16px}
.kmd:focus-visible{outline-offset:-4px}
.kma .duz,.kum .duz{min-height:44px;padding:0 8px;font-weight:600;text-decoration:underline;text-underline-offset:.2em}
.kum .silindi{position:sticky;bottom:0;display:flex;align-items:center;gap:12px;margin:0 -12px;padding:4px 12px;background:var(--yuzey3)}.kum .silindi span{flex:1}
.kum .uyr,.kma .uyr{color:var(--uyari)}
.kum .isk i{display:block;height:44px;margin:10px 0;background:var(--yuzey2);animation:nefes 1.4s ease-in-out infinite}
dialog.kma,dialog.kmk{border:0;box-sizing:border-box;color:var(--yazi);font-size:16px;line-height:22px;user-select:none;-webkit-user-select:none}
dialog.kmk{margin:max(16px,env(safe-area-inset-top)) auto auto;width:min(400px,calc(100vw - 32px));max-height:calc(100dvh - 32px);overflow:auto;padding:20px;background:var(--yuzey);animation:gir .22s cubic-bezier(.2,.8,.2,1)}
dialog.kmk::backdrop{background:rgb(4 5 6/.72)}dialog.kmk h1{margin:0 0 14px;font-size:22px;line-height:26px;font-weight:600}
.kmk label{display:block;font-size:14px;line-height:18px;color:var(--soluk)}.kmk input{display:block;box-sizing:border-box;width:100%;height:48px;margin:6px 0 4px;padding:0 14px;border:1px solid var(--orta5);border-radius:0;background:var(--zemin);color:var(--yazi);font:inherit;font-size:17px;user-select:text;-webkit-user-select:text}
.kmk input[aria-invalid=true]{border-color:var(--uyari)}.kmk .hata{min-height:20px;margin:0 0 10px;font-size:14px;line-height:20px;color:var(--uyari)}
.kmk .alt{display:flex;align-items:center;gap:8px}.kmk .alt .sil{margin-right:auto;min-height:44px;padding:0 8px 0 0;color:var(--uyari);text-decoration:underline;text-underline-offset:.2em}
.kmk .kmt{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:1fr 1fr;gap:4px 16px}.kmt li{display:flex;align-items:center;gap:10px;min-height:32px}.kmt b{min-width:30px;box-sizing:border-box;padding:0 6px;font-size:14px;line-height:22px;font-weight:600;text-align:center;box-shadow:inset 0 0 0 1px var(--orta)}.kmk .kmt-not{margin:14px 0;font-size:14px;line-height:18px;color:var(--soluk)}
dialog.kma{margin:0;padding:0;width:100%;height:100%;max-width:none;max-height:none;background:var(--zemin);overflow:hidden}
.kma .cer{height:100%;box-sizing:border-box;max-width:760px;margin:0 auto;display:flex;flex-direction:column;padding:env(safe-area-inset-top) max(20px,env(safe-area-inset-right)) 0 max(20px,env(safe-area-inset-left))}
.kma header{display:flex;align-items:center;gap:8px;min-height:60px;margin-left:-12px}.kma header button{width:44px;height:44px;display:grid;place-items:center}.kma h1{margin:0;font-size:24px;line-height:28px;font-weight:600;text-wrap:balance}
.kma .not{padding-bottom:12px;color:var(--yazi3)}
.kma .ic{margin-right:-14px;padding-right:14px;flex:1;min-height:0;overflow:hidden auto;overscroll-behavior:contain;touch-action:pan-y;scrollbar-width:thin;scrollbar-color:var(--pasif) transparent;padding-bottom:max(20px,env(safe-area-inset-bottom))}
.kma .str{width:100%;min-height:50px;padding:6px 0;display:flex;align-items:center;gap:14px;text-align:left;border-top:1px solid var(--cizgi)}.kma .str>span:first-of-type{flex:1;min-width:0}.kma .str>.sag{flex:none;color:var(--yazi3)}.kma .str>.sag.bos{color:var(--soluk)}.kma .str>svg{flex:none;color:var(--orta5)}
.kma .str[aria-pressed=true] .imi path{fill:var(--kirmizi);stroke:var(--kirmizi)}.kma .imi{flex:none;width:22px;height:18px}.kma .imi path{fill:none;stroke:var(--orta4);stroke-width:1.6}
.kma .str[aria-disabled=true]{color:var(--soluk);cursor:default}
.kma .cak{padding:12px 16px 14px;background:var(--yuzey);box-shadow:inset 3px 0 var(--kirmizi)}.kma .cak div{display:flex;gap:8px;margin-top:10px}
.kma .str b{font-weight:600}.kma .son{border-top:1px solid var(--cizgi);padding-top:12px;display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px}
@media (min-width:700px){.kma ul.iki{display:grid;grid-template-columns:1fr 1fr;column-gap:32px}}`;
const imi = () => { const N = 'http://www.w3.org/2000/svg', s = document.createElementNS(N, 'svg'), p = document.createElementNS(N, 'path'); s.setAttribute('class', 'imi'); s.setAttribute('viewBox', '0 0 22 18'); s.setAttribute('aria-hidden', 'true'); p.setAttribute('d', 'M6 1H21L16 17H1Z'); s.append(p); return s; };

/* Telefona bağlı kolda işlev → klavye kısayolu (surus.js kisayol); kalanlar aşağıda */
const SINYAL = { sinyal_sol: -1, sinyal_sag: 1 };
const ISLEV = { far: 'KeyL', stop: 'Space', kamera: 'KeyC', asistan: 'KeyY', park: 'KeyP', baslat: 'Enter', sakla: 'KeyR', sabitle: 'KeyK' };

const REHBER_MS = 6000;

export class Kumanda {
  constructor(uyg, demo) { this.uyg = uyg; this.demo = demo; this.d = null; this.atama = { ...KOL.varsayilan }; this.once = {}; this.pencere = null; this.sira = []; }
  gonder(o) { this.uyg.arka.gonder?.({ type: 'kumanda', ...o }); }
  /* İstek ve yanıt sırayla gelir; araç 3 sn susarsa ekran beklemede kalmaz */
  iste(ne, ek = {}) {
    return new Promise((son) => {
      const k = { ne, son: (m) => { clearTimeout(k.t); this.sira = this.sira.filter((x) => x !== k); son(m); } };
      k.t = setTimeout(() => k.son({ tamam: false, metin: 'Araç yanıt vermedi, yeniden dene' }), 3000);
      this.sira.push(k); this.gonder({ ne, ...ek });
    });
  }
  mesaj(m) {
    if (m.durum) {
      const ilk = !this.d; this.d = m.durum; this.atama = m.durum.atama;
      if (ilk && this.d.uyari.length) this.uyg.soyle(this.d.uyari[0], 5000);
      this.ciz(); this.uyg.setState({});
    }
    if (m.ne) this.sira.find((x) => x.ne === m.ne)?.son(m);
  }
  /* Sürücü tanıma (pi/tanima.py): bu telefonun ve bağlı kolun profili. haber: araç profili kendisi seçti */
  tani(m) { this.t = m; if (m.haber) this.uyg.soyle(m.haber, 3500); this.ciz(); }
  taniSatir() {
    const t = this.t, d = this.d, a = this.aktif, ad = (id) => d.profiller.find((p) => p.id === id)?.ad, kol = t?.kol, kolda = kol && ad(kol.profil), l = [];
    const sat = (id, on, yazi, alt, ne, ek) => h('li', {}, h('button', { class: 'sec', 'aria-pressed': String(on), 'data-id': id, onclick: async () => { const m = await this.iste(ne, ek); if (!m.tamam) this.uyg.soyle(m.metin, 3500); } }, imi(), h('span', {}, yazi, alt && h('small', {}, alt))));
    if (t && ad(t.profil)) l.push(sat('tani-tel', t.acik, `Bu telefon bağlanınca ${ad(t.profil)} seçilsin`, null, 'tani', { on: !t.acik }));
    if (kol && (a || kolda)) l.push(sat('tani-kol', !!kolda, `Oyun kolu bağlanınca ${kolda || a.ad} seçilsin`, kol.ad, 'tani_kol', { id: kolda ? null : a.id }));
    return l.length > 0 && h('ul', { style: 'margin-top:14px;border-top:1px solid var(--cizgi)' }, l);
  }
  koptu() { this.d = this.t = null; for (const k of [...this.sira]) k.son({ tamam: false, metin: 'Bağlantı koptu, yeniden dene' }); this.ciz(); }

  /* ---------- Profil ---------- */
  duzen() { return this.uyg.konfor.duzen; }   // kumandaların yeri telefonda (surus-duzen.js), adı profilde durur
  duzenYaz(v) { const K = this.uyg.konfor; if (!DUZENLER.some(([k]) => k === v) || K.duzen === v) return; K.duzen = v; duzenKaydet(v); this.uyg.birak(); this.uyg.setState({}); }
  get aktif() { return this.d?.profiller.find((p) => p.id === this.d.aktif) || null; }
  farkli(p) { const s = this.uyg.state, a = p.ayar, z = this.duzen(); return a.karakter !== s.karakter || a.titresim !== s.titresim || a.gaz !== this.d.gaz || a.dir !== this.d.dir || !!(z && a.duzen && a.duzen !== z) || (a.selam != null && this.uyg.konfor.k != null && a.selam !== this.uyg.konfor.k.selam); }
  ozet(a) { return [KR.find((x) => x.id === a.karakter)?.ad, `gaz ${tepkiAd(a.gaz)}`, `direksiyon ${tepkiAd(a.dir)}`, `titreşim ${TIT_AD[a.titresim]}`, DUZEN_AD[a.duzen], a.selam != null && `karşılama ışığı ${a.selam ? 'açık' : 'kapalı'}`].filter(Boolean).join(', '); }
  async sec(p) { const m = await this.iste('profil_sec', { id: p.id }); if (m.tamam) this.duzenYaz(m.ayar.duzen); this.uyg.soyle(m.metin, m.tamam ? 2200 : 3500); }
  async kaydet(ne, ek) { const z = this.duzen(), m = await this.iste(ne, { ...ek, ...(z ? { duzen: z } : {}) }); if (m.metin) this.uyg.soyle(m.metin); return m; }
  /* surus.js degerler(): şablondaki hassasiyet düğmeleri ve Araç sayfasındaki satır */
  deger(sec) {
    const d = this.d, dug = (alan) => TEPKI.map(([k]) => sec((d?.[alan] ?? 'tam') === k, async () => { const m = await this.iste('hassasiyet', { [alan]: k }); if (!m.tamam) this.uyg.soyle(m.metin, 3500); }));
    const i = `${this.aktif?.id}${this.aktif && this.farkli(this.aktif)}`; if (this.el && i !== this.cizilen) queueMicrotask(() => this.ciz());
    return { gaz: dug('gaz'), dir: dug('dir'), ad: this.aktif ? `Profil: ${this.aktif.ad}` : '', kolAc: () => this.kolAc() };
  }
  yer(el) { this.el = el; if (el) this.ciz(); }
  ciz() {
    if (this.pencere) this.pencereCiz?.();
    if (!this.el) return; if (!this.stil) document.head.append(this.stil = h('style', {}, CSS));
    const d = this.d, a = this.aktif, degisti = a && this.farkli(a); this.cizilen = `${a?.id}${!!degisti}`; if (!a) this.cizilen = 'undefinednull';
    const kok = h('div', { class: 'kum' }), yeni = (ad, ana) => h('button', { class: `kmd tam${ana ? ' ana' : ''}`, onclick: () => this.adSor() }, ad);
    if (!d) kok.append(h('div', { class: 'isk', role: 'status', 'aria-label': 'Profiller yükleniyor' }, h('i'), h('i'), h('i')));
    else {
      for (const u of d.uyari) kok.append(h('p', { class: 'uyr' }, u));
      if (!d.profiller.length) kok.append(h('p', { style: 'padding-top:12px' }, 'Kayıtlı profil yok', h('small', {}, 'Karakteri, gaz ve direksiyon tepkisini, titreşimi, kumandaların yerini ve karşılama ışığını istediğin gibi ayarla, sonra adıyla sakla. Tek dokunuşla geri gelir.')), yeni('Şimdiki ayarı sakla', true));
      else {
        kok.append(h('ul', {}, d.profiller.flatMap((p) => [
          h('li', {}, h('button', { class: 'sec', 'aria-pressed': String(p === a), 'data-id': p.id, onclick: () => this.sec(p) }, imi(), h('span', {}, h('b', { translate: 'no' }, p.ad), h('small', {}, this.ozet(p.ayar)))),
            h('button', { class: 'kalem', 'aria-label': `${p.ad} profilini düzenle`, onclick: () => this.adSor(p) }, SVG(KALEM, 20))),
          p === a && degisti && h('li', { class: 'fark' }, h('small', {}, 'Ayarlar şu an farklı'), h('button', { class: 'duz', onclick: () => this.kaydet('profil_kaydet', { id: p.id }) }, 'Profile kaydet'))])));
        if (d.profiller.length < 6) kok.append(yeni('Şimdiki ayarı yeni profil yap'));
        kok.append(...[this.taniSatir()].filter(Boolean));
      }
      if (this.silinen) kok.append(h('div', { class: 'silindi', role: 'status' }, h('span', {}, this.silinen), h('button', { class: 'duz', onclick: async () => { this.silinen = null; const m = await this.iste('profil_geri'); if (!m.tamam) this.uyg.soyle(m.metin); this.ciz(); } }, 'Geri al')));
    }
    const odak = this.el.contains(document.activeElement) ? document.activeElement.dataset.id : null;
    this.el.replaceChildren(kok); if (odak) kok.querySelector(`[data-id="${odak}"]`)?.focus();
  }
  /* Ad penceresi ekranın üstünde açılır: klavye onu ve düğmeleri örtmez */
  adSor(p) {
    const hata = h('p', { class: 'hata', id: 'kmk-h', role: 'alert' }), kutu = h('input', { id: 'kmk-ad', type: 'text', maxlength: 24, autocomplete: 'off', autocapitalize: 'words', enterkeyhint: 'done', 'aria-describedby': 'kmk-h', value: p?.ad });
    const tamam = h('button', { class: 'kmd ana', type: 'submit' }, 'Kaydet');
    const d = h('dialog', { class: 'kmk', 'aria-labelledby': 'kmk-b' }, h('form', { onsubmit: async (e) => {
      e.preventDefault(); if (tamam.disabled) return; const ad = kutu.value.trim(); tamam.disabled = true;
      const m = !ad ? { tamam: false, metin: 'Profil adını yaz' } : p && ad === p.ad ? { tamam: true } : p ? await this.iste('profil_ad', { id: p.id, ad }) : await this.kaydet('profil_ekle', { ad });
      tamam.disabled = false; if (m.tamam) { d.close(); return; } hata.textContent = m.metin; kutu.setAttribute('aria-invalid', 'true'); kutu.focus();
    } }, h('h1', { id: 'kmk-b' }, p ? 'Profili düzenle' : 'Yeni profil'), h('label', { for: 'kmk-ad' }, 'Ad'), kutu, hata,
    h('div', { class: 'alt' }, p && h('button', { class: 'sil', type: 'button', onclick: async () => { const m = await this.iste('profil_sil', { id: p.id }); d.close(); if (!m.tamam) { this.uyg.soyle(m.metin); return; } this.silinen = m.metin; clearTimeout(this.st); this.st = setTimeout(() => { this.silinen = null; this.ciz(); }, 10000); this.ciz(); } }, 'Sil'),
      h('button', { class: 'duz', type: 'button', style: p ? '' : 'margin-left:auto', onclick: () => d.close() }, 'Vazgeç'), tamam)));
    kutu.addEventListener('input', () => { hata.textContent = ''; kutu.removeAttribute('aria-invalid'); });
    this.ac(d); kutu.focus(); kutu.select();
  }
  ac(d) { if (!this.stil) document.head.append(this.stil = h('style', {}, CSS)); d.addEventListener('keydown', (e) => e.stopPropagation()); d.addEventListener('close', () => d.remove()); document.body.append(d); d.showModal(); }

  /* ---------- Oyun kolu ---------- */
  get yakaliyor() { return !!(this.pencere || this.liste); }
  /* Tarayıcıdaki kolun tuşları: basışta işlevi çalıştırır. Dönüş: turbo basılı mı. Atama ekranı açıkken yalnız STOP çalışır. */
  tuslar(p, kisayol) {
    let turbo = false; const u = this.uyg, T = this.tablo();
    for (const [tus, { i }] of Object.entries(KOL.tuslar)) {
      const v = (p.buttons[i]?.value ?? 0) > 0.5, yeni = v && !this.once[tus], is = T[tus]; if (!v && this.once[tus]) this.birakildi(this.once[tus], u); this.once[tus] = v && (this.once[tus] || is);      // basıldığı andaki işlev bırakılır
      if (v && is === 'turbo' && !this.yakaliyor) turbo = true; if (!yeni) continue;
      if (this.yakaliyor) { this.basildi(tus); if (is !== 'stop') continue; }
      this.calistir(is, kisayol, u);
    }
    return turbo;
  }
  tablo() { const g = GS.kip(this.uyg.konfor.k, this.uyg.arka.g.oz); return etkin(this.atama, g.v); }
  /* Kol bağlandı ya da ayrıldı: ekrandaki parmak bırakılmış sayılır, yoksa gizlenen kumanda gazda takılı kalırdı */
  kolDegisti(v) {
    const u = this.uyg; this.kolda = v; this.rehberT = performance.now(); u.birak();
    u.soyle(v ? 'Oyun kolu bağlandı, ekran kumandaları gizlendi' : 'Oyun kolu ayrıldı, ekrandan sür', 3200); u.setState({});
  }
  /* Gaz ve direksiyonun yerinde temel tuşlar ve hepsini gösteren düğme. Yazılar START'tan önce hep, sürerken 6 sn durur; düğme kalır */
  rehberDeger(yatay, duzen, dur) {
    if (!this.kolda) return { v: false };
    const Y = yerler(yatay, duzen), c = Y.cift, yer = ([kenar, x, ust, en, boy]) => `${kenar === 'sol' ? 'left' : 'right'}: ${x}px; top: ${ust}px; width: ${en}px; height: ${boy}px`;
    const l = temel(this.tablo(), (i) => islevVar(this.uyg.arka.g, i)), acik = dur || performance.now() - (this.rehberT || 0) < REHBER_MS;
    const o = { v: true, s: yer(c ? [c[0], c[1] + 62, c[2], c[3] - 62, c[4]] : Y.gaz), d: yer(c ? [c[0], c[1], c[2] + c[4] / 2 - 32, 56, 64] : [Y.dir[0], Y.dir[1] + Y.dir[3] / 2 - 28, Y.gaz[2] + Y.gaz[4] / 2 - 32, 56, 64]), o: acik ? 1 : 0, ac: () => this.listeAc() };
    for (let i = 0; i < 5; i++) o[`r${i}`] = { v: !!l[i], t: l[i]?.[0] || '', a: l[i]?.[1] || '' };
    return o;
  }
  /* Bütün tuşlar. Açıkken gaz kesilir, koldan yalnız STOP çalışır */
  listeAc() {
    if (this.liste) return; const u = this.uyg; u.birak();
    const kapat = () => d.close(), d = h('dialog', { class: 'kmk', 'aria-labelledby': 'kmk-b', 'data-baglam': 'kol' }, h('h1', { id: 'kmk-b' }, 'Kol tuşları'),
      h('ul', { class: 'kmt' }, satirlar(this.tablo(), (i) => islevVar(u.arka.g, i)).map(([t, a]) => h('li', {}, h('b', {}, t), h('span', {}, a)))),
      h('p', { class: 'kmt-not' }, 'Bu pencere açıkken gaz kesilir, koldan yalnız STOP çalışır.'),
      h('div', { class: 'alt' }, !this.demo && h('button', { class: 'duz', onclick: () => { d.close(); this.kolAc(); } }, 'Tuşları değiştir'), h('button', { class: 'kmd', style: 'margin-left:auto', onclick: kapat }, 'Kapat')));
    d.addEventListener('click', (e) => { if (e.target === d) kapat(); }); d.addEventListener('close', () => { this.liste = null; this.rehberT = performance.now(); u.setState({}); });
    this.liste = d; this.ac(d);
  }
  /* Kol tuş basılıyken koptu: basılı kalmış sayılmaz */
  kolYok() { for (const t in this.once) if (this.once[t]) { this.birakildi(this.once[t], this.uyg); this.once[t] = false; } }
  birakildi(is, u) { if (SINYAL[is]) GS.birak(SINYAL[is]); else if (is === 'korna') u.korna?.birak(); else if (is === 'far') this.farTusu?.birak(); }
  calistir(is, kisayol, u = this.uyg) {
    if (u.kayit.pencere && is !== 'stop') return;               // kayıt izlenirken yalnız STOP; hangi tuşa atandıysa o
    if (!islevVar(u.arka.g, is)) return;                         // araçta olmayan özellik
    if (is === 'korna') u.korna?.bas(); if (SINYAL[is]) GS.bas(SINYAL[is]); if (is === 'dortlu') u.konfor.dortluCevir();
    if (is === 'far') { this.farTusu ||= new GS.FarTusu((on) => u.konfor.gonder({ ne: 'selektor', on }), () => kisayol(u, ISLEV.far)); this.farTusu.bas(); return; }
    if (ISLEV[is]) kisayol(u, ISLEV[is]);
    else if (is === 'mod_ust') u.ayar('mode', Math.min(2, u.state.mode + 1)); else if (is === 'mod_alt') u.ayar('mode', Math.max(0, u.state.mode - 1));
    else if (is === 'karakter_sonraki') u.karakterKaydir(1); else if (is === 'karakter_onceki') u.karakterKaydir(-1);
  }
  kolMesaj(m, kisayol) { if (m.tus) this.basildi(m.tus); else if (m.islev) this.calistir(m.islev, kisayol); }
  basildi(tus) { if (this.pencere && KOL.tuslar[tus]) { this.secili = tus; this.cakisma = null; this.basilan = tus; this.pencereCiz(); } }
  kolAc() {
    if (this.pencere) return; const ic = h('div', { class: 'cer' }), d = h('dialog', { class: 'kma', 'aria-label': 'Oyun kolu tuşları', 'data-baglam': 'kol' }, ic);
    this.secili = this.cakisma = this.basilan = null; this.sor = false; this.hata = ''; this.pencere = d; this.pencereCiz = () => this.kolCiz(ic);
    const haber = () => this.gonder({ ne: 'yakala', on: true }); haber(); const t = setInterval(haber, 2500);
    d.addEventListener('cancel', (e) => { if (this.secili) { e.preventDefault(); this.geri(); } });
    d.addEventListener('close', () => { clearInterval(t); this.pencere = this.pencereCiz = null; this.gonder({ ne: 'yakala', on: false }); });
    this.kolCiz(ic); this.ac(d);
  }
  geri() { const t = this.secili; this.secili = this.cakisma = this.basilan = null; this.hata = ''; this.pencereCiz(); this.pencere.querySelector(`[data-t="${t}"]`)?.focus(); }
  async ata(is, tasi) {
    const tus = this.secili, m = await this.iste('kol_ata', { tus, islev: is, tasi: !!tasi }); if (!this.pencere) return;
    if (m.cakisma) { this.cakisma = [is, m.cakisma]; this.hata = ''; this.pencereCiz(); this.pencere.querySelector('.cak .kmd')?.focus(); return; }
    if (!m.tamam) { this.cakisma = null; this.hata = m.metin; this.pencereCiz(); return; }
    this.geri(); this.durum = `${KOL.tuslar[tus].ad}: ${KOL.islevler[is].ad}`; this.pencereCiz();
  }
  kolCiz(ic) {
    const T = KOL.tuslar, I = KOL.islevler, A = this.atama, u = this.uyg, bagli = this.kolVar?.(), tek = Object.values(A).filter((x) => x === 'stop').length === 1, kay = ic.querySelector('.ic')?.scrollTop || 0;
    const bas = (ad, geri, et) => h('header', {}, h('button', { 'aria-label': et, onclick: geri }, SVG(GERI, 24)), h('h1', {}, ad));
    if (this.secili) {
      const t = this.secili, kilit = A[t] === 'stop' && tek, nerede = (i) => Object.keys(A).filter((k) => A[k] === i && k !== t);
      const satir = ([i, x]) => {
        const on = A[t] === i, baska = i === 'bos' ? [] : nerede(i), kapali = kilit && !on;
        return [h('li', {}, h('button', { class: 'str', 'aria-pressed': String(on), 'aria-disabled': kapali ? 'true' : null, onclick: () => { if (kapali) return; if (on) this.geri(); else this.ata(i); } }, imi(), h('span', {}, x.ad, x.not && h('small', {}, x.not)), baska.length ? h('span', { class: 'sag' }, h('small', {}, baska.map((k) => T[k].ad).join(', '))) : null)),
          this.cakisma?.[0] === i && h('li', { class: 'cak', role: 'alert' }, h('p', {}, `${x.ad} şu an “${T[this.cakisma[1]].ad}” tuşunda. Taşırsan o tuş boş kalır.`), h('div', {}, h('button', { class: 'kmd ana', onclick: () => this.ata(i, true) }, 'Taşı'), h('button', { class: 'kmd', onclick: () => { this.cakisma = null; this.pencereCiz(); } }, 'Vazgeç')))];
      };
      ic.replaceChildren(bas(T[t].ad, () => this.geri(), 'Tuş listesine dön'),
        h('p', { class: `not${this.hata ? ' uyr' : ''}`, role: 'status' }, this.hata || (kilit ? 'STOP’un tek tuşu bu, o yüzden değişmez. Önce STOP’u başka bir tuşa da ver.' : 'Bu tuşun işlevini seç.')),
        h('div', { class: 'ic' }, h('ul', {}, Object.entries(I).filter(([i]) => (i === 'ses' ? u.arka.hello?.opsiyon?.ses : islevVar(u.arka.g, i)) || A[t] === i).flatMap(satir))));
    } else {
      const son = this.sor ? [h('p', { role: 'alert', style: 'flex:1 1 200px' }, 'Bütün tuşlar ilk hâline dönsün mü?'), h('button', { class: 'kmd ana', onclick: async () => { const m = await this.iste('kol_varsayilan'); this.sor = false; this.durum = m.tamam ? 'Varsayılan tuşlara dönüldü' : ''; this.hata = m.tamam ? '' : m.metin; this.pencereCiz?.(); } }, 'Varsayılana dön'), h('button', { class: 'kmd', onclick: () => { this.sor = false; this.pencereCiz(); } }, 'Vazgeç')]
        : [h('button', { class: 'kmd', onclick: () => { this.sor = true; this.pencereCiz(); ic.querySelector('.son .kmd')?.focus(); } }, 'Varsayılana dön')];
      ic.replaceChildren(bas('Oyun kolu tuşları', () => this.pencere.close(), 'Kapat'),
        h('p', { class: `not${this.hata ? ' uyr' : ''}`, role: 'status' }, this.hata || this.durum || (bagli ? 'Kolda değiştirmek istediğin tuşa bas ya da listeden seç.' : 'Kol bağlı değil. Atamayı listeden yapabilirsin.')),
        h('div', { class: 'ic' }, h('ul', { class: 'iki' }, Object.entries(T).map(([k, x]) => h('li', {}, h('button', { class: 'str', 'data-t': k, onclick: () => { this.durum = this.hata = ''; this.secili = k; this.pencereCiz(); ic.querySelector('header button')?.focus(); } }, h('span', {}, x.ad), h('span', { class: `sag${A[k] === 'bos' ? ' bos' : ''}` }, A[k] === 'stop' ? h('b', {}, 'STOP') : I[A[k]].ad), SVG(ILERI, 16))))),
          h('p', { style: 'border-top:1px solid var(--cizgi);padding:12px 0' }, h('small', {}, 'Gaz ve fren tetiklerde, direksiyon çubukta kalır. Bu ekran açıkken koldan yalnız STOP çalışır.')), h('div', { class: 'son' }, son)));
    }
    ic.querySelector('.ic').scrollTop = this.kayT === this.secili ? kay : 0; this.kayT = this.secili;
  }
}
