/* Zifyr'in dili. Kodda, şablonda ve Pi'den gelen mesajda metin Türkçe yazılır; İngilizce seçiliyse çeviri burada, yazı ekrana
   düşerken yapılır (tablo: dil-en.js, belge: ingilizce.md). Türkçede hiçbir şey çalışmaz. Çevirisi olmayan metin Türkçe kalır.
   <head> içinde, modüllerden önce ve eşzamanlı yüklenir ki ekran önce Türkçe görünüp sonra değişmesin. */
(() => {
  const AD = 'zifyr-dil', KOK = document.documentElement, TABAN = document.currentScript?.src.replace(/dil\.js.*$/, '') || '';
  const OZ = ['aria-label', 'title', 'placeholder', 'alt', 'data-text', 'aria-valuetext', 'label', 'content'];
  const tablo = new Map(), kalip = new Map(), duzenli = [], ters = new Map(), eksik = new Set(), dinleyen = new Set();
  let bellek = new Map(), secili = null, gozcu = null, yuklu = false;

  /* ---------- Metin çevirisi ---------- */
  const SAYI = /\d+(?:[.,:]\d+)*/g, HARF = /[A-Za-zÇĞİÖŞÜçğıöşü]/;
  const AYLAR = { Ocak: 'January', Şubat: 'February', Mart: 'March', Nisan: 'April', Mayıs: 'May', Haziran: 'June', Temmuz: 'July', Ağustos: 'August', Eylül: 'September', Ekim: 'October', Kasım: 'November', Aralık: 'December', Oca: 'Jan', Şub: 'Feb', Mar: 'Mar', Nis: 'Apr', May: 'May', Haz: 'Jun', Tem: 'Jul', Ağu: 'Aug', Eyl: 'Sep', Eki: 'Oct', Kas: 'Nov', Ara: 'Dec' };
  const AY = new RegExp(`(\\d{1,2}) (${Object.keys(AYLAR).join('|')})(?=$|[ ,.)])`, 'g');
  /* Çeviri istemeyen metin: yalnız sayı, birim, ad ve kod */
  const NOTR = /^(?:[\s\d.,:;%±≈<>=°·+\-−–—…/()“”’*→×]|(?:V|A|W|Wh|µs|mAh|mV|mΩ|C|cm|mm|m|km|MB|GB|KB|B|g|G|ms|dBm|GPS|IMU|CAN|USB|SD|Pi|Wi-Fi|LED|R|N|D|K|KOD|START|STOP|Zifyr|Zifiri|Turbo|Eco|Normal|Raspberry|https?:\/\/\S+|[A-Z]{1,3}-?\d{1,3})(?![A-Za-zÇĞİÖŞÜçğıöşü]))*$/;
  /* 1,5 → 1.5 · %93 → 93% · 12.345 → 12,345 (tr-TR binlik) · 24 Ara → 24 Dec */
  const bicim = (t) => t.replace(/(^|[\s(≈±])(\d{1,3}(?:\.\d{3}){1,2})(,\d+)?(?=$|[\s)])/g, (_, a, b, c) => a + b.replace(/\./g, '\u0001') + (c || '').replace(',', '.'))
    .replace(/(\d),(?=\d)/g, '$1.').replace(/\u0001/g, ',').replace(/%\s?(\d+(?:\.\d+)?)/g, '$1%').replace(AY, (_, g, a) => `${g} ${AYLAR[a]}`);
  /* Yalnız düz sözcüklerin ilk harfi çevrilir; STOP, Pi, USB olduğu gibi kalır */
  const buyut = (t) => t.charAt(0).toUpperCase() + t.slice(1), kucult = (t) => (/^[A-Z](?:[a-z]{2,}|\b)/.test(t) && !/^(Zif|Wi-|Pi\b|Bat|Park mode|Eco|I\b)/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t);
  const cevirHarf = (t) => { const a = t.charAt(0), k = a.toLocaleLowerCase('tr'); return a === k ? [a.toLocaleUpperCase('tr') + t.slice(1), kucult] : [k + t.slice(1), buyut]; };
  const bul = (t) => { if (tablo.has(t)) return tablo.get(t); const [o, f] = cevirHarf(t), e = tablo.get(o); return e === undefined ? undefined : f(e); };
  /* {} sıradaki, {0} numaralı değişken; {=} ve {0=} olduğu gibi (kişinin verdiği ad); {s} önceki sayı 1 değilse çoğul eki */
  const koy = (en, d) => {
    let i = 0, son = null;
    return en.replace(/\{(\d*)(=?)\}|\{([^{}|]*)\|([^{}|]*)\}|\{s\}/g, (m, n, ham, tek, cok) => {
      if (m === '{s}') return son === '1' ? '' : 's';
      if (tek !== undefined) return son === '1' ? tek : cok;
      const v = d[n === '' ? i++ : +n] ?? '', [y, tamam] = ham ? [v, true] : cekirdek(v); if (!tamam) eksik.add(v); if (/^[\d.,]+$/.test(v)) son = v; return y;
    });
  };
  const kalipla = (t) => { const d = []; return [t.replace(SAYI, (x) => { d.push(x); return '{}'; }), d]; };
  const AYRAC = ['\n', ' · ', '. ', ': ', ' (', ', ', ' / '];

  /* [çeviri, tanındı mı] */
  function cekirdek(t, derin = 0) {
    if (!HARF.test(t)) return [bicim(t), true];
    const [, bas, orta, son0] = /^(\s*)([^]*?)(\s*)$/.exec(t); if (bas || son0) { const [y, tamam] = cekirdek(orta, derin); return [bas + y + son0, tamam]; }
    const tam = bul(t); if (tam !== undefined) return [koy(tam, []), true];
    if (NOTR.test(t)) return [bicim(t), true];
    const [k, d] = kalipla(t);
    for (const [a, f] of [[k, (x) => x], cevirHarf(k)]) { const o = d.length ? kalip.get(a) : undefined; if (o && o.sabit.every(([i, s]) => d[i] === s)) return [f(koy(o.en, o.yer.map((i) => d[i]))), true]; }
    const ay = bicim(t); if (ay !== t && NOTR.test(ay.replace(/\b[A-Z][a-z]{2,8}\b/g, (x) => (Object.values(AYLAR).includes(x) ? '' : x)))) return [ay, true];
    /* Değişken ya bilinen bir metin, ya tek sözcük, ya da {=} ile olduğu gibi bırakılan ad. Önce içinde ayraç olmayanlar denenir:
       "iyi, kayıp %0, Pi Wi-Fi ölçülmedi" üç parçadır, "{} ölçülmedi" değil. Cümle sonu noktası sayının parçası sayılmaz. */
    const kalipBul = (ayracli) => {
      for (const { re, en } of duzenli) for (const [a, f] of [[t, (x) => x], cevirHarf(t)]) {
        const m = re.exec(a); if (!m || m.slice(1).some((x) => /^\d.*[.,]$/.test(x)) || (!ayracli && m.slice(1).some((x) => /[,.:·] |\n| \(/.test(x)))) continue;
        if (en.includes('=}') || (derin < 6 && m.slice(1).every((x) => !/\s/.test(x.trim()) || cekirdek(x, derin + 1)[1]))) return [f(koy(en, m.slice(1))), true];
      }
      return null;
    };
    const yalin = kalipBul(false); if (yalin) return yalin;
    if (derin < 6) for (const a of AYRAC) {
      let i = t.indexOf(a);
      while (i > 0 && i < t.length - a.length) {
        const cumle = a === '. ' ? bul(t.slice(0, i + 1)) : undefined;        // tabloda noktasıyla yazılmış cümle
        const [x, x1] = cumle === undefined ? cekirdek(t.slice(0, i), derin + 3) : [koy(cumle, []).replace(/\.$/, ''), true], sag = t.slice(i + a.length), son = a === ' (' && sag.endsWith(')') ? ')' : '';
        if (x1) { const [y, y1] = cekirdek(son ? sag.slice(0, -1) : sag, derin + 1); if (y1) return [x + a + y + son, true]; }
        i = t.indexOf(a, i + 1);
      }
    }
    const genis = kalipBul(true); if (genis) return genis;
    const uc = /^([\s.,:;·()“”…!?-]*)([^]*?)([\s.,:;·()“”…!?-]*)$/.exec(t);
    if (uc[1]) { const [y, tamam] = cekirdek(uc[2] + uc[3], derin + 1); if (tamam) return [uc[1] + y, true]; }        // "! Cümle.": cümle tabloda noktasıyla yazılı
    if (uc[1] || uc[3]) { const [y, tamam] = cekirdek(uc[2], derin + 1); if (tamam) return [uc[1] + y + uc[3], true]; }
    return [t, false];
  }
  /* el: aynı Türkçe sözcüğün iki anlamı varsa ("Kapat": pencereyi ya da aracı) üstündeki data-baglam="arac", tabloda "Kapat@arac" anahtarını seçer */
  function cevir(t, el) {
    if (secili !== 'en' || typeof t !== 'string' || !/[^\s]/.test(t)) return t;
    const bag = el?.closest?.('[data-baglam]')?.dataset.baglam, ozel = bag && bul(`${t.trim()}@${bag}`); if (ozel) return ozel;
    if (!HARF.test(t)) return bicim(t);
    let y = bellek.get(t);
    if (y === undefined) {
      const [, a, o, b] = /^(\s*)([^]*?)(\s*)$/.exec(t), [e, tamam] = cekirdek(o.replace(/[ \t]*\n[ \t]*/g, '\n').replace(/[ \t]{2,}/g, ' ').replace(/'/g, '’'));
      if (!tamam) eksik.add(o); y = a + (tamam ? e : o) + b;
      if (bellek.size > 3000) bellek = new Map(); bellek.set(t, y); if (tamam && y !== t) { if (ters.size > 3000) ters.clear(); ters.set(y, t); }
    }
    return y;
  }
  /* Harfe ya da cümle sonuna bitişik {} boş da kalabilir: `Kayıt ${n ? 'var, ' : ''}bitti` */
  const desen = (tr) => { const p = tr.split('{}'); return new RegExp('^' + p.map((x, i) => x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + (i === p.length - 1 ? '' : /^[a-zçğıöşü]/i.test(p[i + 1]) || (/[a-zçğıöşü.!?]$/i.test(x) && /^( |$)/.test(p[i + 1])) ? '([^]*?)' : '([^]+?)')).join('') + '$'); };
  /* dil-en.js çağırır: bölüm adı yalnız okuyana */
  function ekle(_bolum, o) {
    for (const [ham0, en] of Object.entries(o)) {
      const tr = ham0.replace(/'/g, '’');
      tablo.set(tr, en);
      let i = 0; const yer = [], sabit = [], ham = tr.replace(/\{\}|\d+(?:[.,:]\d+)*/g, (x) => { if (x === '{}') yer.push(i); else sabit.push([i, x]); i++; return '{}'; });
      if (i) kalip.set(ham, { en, yer, sabit });
      if (yer.length) duzenli.push({ tr, en, agir: tr.replace(/\{\}/g, '').length, re: desen(tr) });
    }
    duzenli.sort((a, b) => b.agir - a.agir); bellek = new Map();
    if (secili === 'en') { geri(); hepsi(KOK); }        // sayfa çevrildikten sonra gelen tablo (yarış merkezi): ekrandakiler yeniden çevrilir
  }

  /* ---------- Sayfa: yazılar ve okunan öznitelikler ---------- */
  const yazi = new WeakMap(), oznitelik = new WeakMap();
  const atla = (el) => !el || /^(SCRIPT|STYLE|TEXTAREA|NOSCRIPT)$/.test(el.nodeName) || !!el.closest?.('[translate=no]');
  function metinYaz(n) {
    const k = yazi.get(n), v = n.data; if (k && k.en === v) return;
    if (!/\S/.test(v) || atla(n.parentNode)) return;
    const tr = ters.get(v) ?? v, en = cevir(tr, n.parentElement); yazi.set(n, { tr, en }); if (en !== v) n.data = en;
  }
  function ozYaz(el, a) {
    const v = el.getAttribute(a); if (!v || (a === 'content' && el.getAttribute('name') !== 'description')) return;
    let k = oznitelik.get(el); if (k?.[a]?.en === v) return; if (atla(el)) return;
    const tr = ters.get(v) ?? v, en = cevir(tr, el); if (!k) oznitelik.set(el, k = {}); k[a] = { tr, en }; if (en !== v) el.setAttribute(a, en);
  }
  const OZLU = OZ.map((a) => `[${a}]`).join();
  function gez(kok, f, g) {
    if (kok.nodeType === 3) { f(kok); return; } if (kok.nodeType !== 1) return;
    if (kok.matches(OZLU)) g(kok); for (const e of kok.querySelectorAll(OZLU)) g(e);
    const y = document.createTreeWalker(kok, 4); let n; while ((n = y.nextNode())) f(n);
  }
  const hepsi = (kok) => gez(kok, metinYaz, (e) => { for (const a of OZ) if (e.hasAttribute(a)) ozYaz(e, a); });
  const geri = () => gez(KOK, (n) => { const k = yazi.get(n); if (k && k.en === n.data) n.data = k.tr; yazi.delete(n); }, (e) => { const k = oznitelik.get(e); if (k) for (const a in k) if (e.getAttribute(a) === k[a].en) e.setAttribute(a, k[a].tr); oznitelik.delete(e); });

  /* Tuval yazıları ve tarayıcı pencereleri sayfanın parçası değildir; aynı tabloyu buradan kullanır */
  const TUVAL = [window.CanvasRenderingContext2D, window.OffscreenCanvasRenderingContext2D].filter(Boolean).map((c) => c.prototype), ASIL = TUVAL.map((p) => ({ fillText: p.fillText, strokeText: p.strokeText, measureText: p.measureText })), PEN = { confirm: window.confirm, alert: window.alert, prompt: window.prompt };
  function sar(ac) {
    TUVAL.forEach((p, i) => { for (const ad of ['fillText', 'strokeText', 'measureText']) { const f = ASIL[i][ad]; p[ad] = ac ? function (m, ...k) { return f.call(this, cevir(String(m)), ...k); } : f; } });
    for (const ad in PEN) window[ad] = ac ? (m, ...k) => PEN[ad].call(window, cevir(m), ...k) : PEN[ad];
  }

  /* ---------- Seçim ---------- */
  const telefon = () => (/^tr\b/i.test((navigator.languages?.[0] || navigator.language || 'tr')) ? 'tr' : 'en');
  const oku = () => { try { const v = localStorage.getItem(AD); return v === 'tr' || v === 'en' ? v : null; } catch { return null; } };
  function uygula(d) {
    if (d === secili) return;
    if (gozcu) { gozcu.disconnect(); gozcu = null; } if (secili === 'en') { geri(); sar(false); }
    secili = d; KOK.lang = d;
    if (d === 'en') {
      sar(true); hepsi(KOK);
      gozcu = new MutationObserver((l) => { for (const m of l) { if (m.type === 'childList') m.addedNodes.forEach(hepsi); else if (m.type === 'attributes') ozYaz(m.target, m.attributeName); else metinYaz(m.target); } });
      gozcu.observe(KOK, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: OZ });
    }
    for (const f of dinleyen) f(d);
  }
  let istek = 0;
  function gec(d) {
    const no = ++istek; if (d !== 'en' || yuklu) { uygula(d); return Promise.resolve(true); }
    return new Promise((tamam) => { const s = document.createElement('script'); s.src = `${TABAN}dil-en.js`; s.onload = () => { if (no === istek) uygula('en'); tamam(true); }; s.onerror = () => { s.remove(); tamam(false); }; document.head.append(s); });
  }
  window.ZDIL = {
    ekle, cevir, eksik,
    /* dil-en.js çağırır. Çeviri dosyanın sonunda başlar: bu satırdan sonra eklenen bölümler de ilk ekrana yetişsin */
    basla() { yuklu = true; const f = () => { if (!secili) uygula('en'); }; if (window.queueMicrotask) window.queueMicrotask(f); else f(); },
    get dil() { return secili || 'tr'; },
    /* Bu telefonda saklar. Sayfa yenilenmez, sürüş ve bağlantı sürer. [geçti mi, saklandı mı] */
    async sec(d) { let kaldi = true; const oldu = await gec(d); if (oldu) try { localStorage.setItem(AD, d); } catch { kaldi = false; } return [oldu, kaldi]; },
    dinle(f) { dinleyen.add(f); },
  };
  addEventListener('storage', (e) => { if (e.key === AD) gec(oku() || telefon()); });
  /* <button data-dil>: ayarların olmadığı sayfalarda (giriş) öteki dile geçirir */
  addEventListener('click', (e) => { if (e.target.closest?.('[data-dil]')) window.ZDIL.sec(secili === 'en' ? 'tr' : 'en'); });

  const ilk = oku() || telefon();
  if (ilk === 'en') document.write(`<script src="${TABAN}dil-en.js"><\/script>`); else uygula('tr');
})();
