/* Zifyr: basma tepkisi ve basılı tutma, bütün sayfalarda aynı (basma-tepkisi.md). dil.js gibi <head> içinde yüklenir.
   Parmak değince düğme hemen aydınlanır ve içeri girer, kalkınca yaylanır. :active yetmez: hızlı dokunuşta hiç çizilmez,
   küçük simgede parmağın altında kalır. Düğmenin kendi stiline yazmaz (Web Animations): sayfa düğmeyi yeniden çizse de bozulmaz.
   data-basma="sekil" : zemini çizimden gelen düğme (Sür altıgeni): kutu değil çizimin kendisi aydınlanır
   data-basma="yok"   : pedal, STOP / START gibi kendi tepkisi olanlar
   data-basili="800"  : iş bu kadar ms basılı tutunca olur; düğme "tutuldu" olayını alır. Balonun yazısı data-basili-soz'dur. */
(() => {
  const SEC = 'button,a[href],summary,[role=button],[role=tab],[role=switch],label', AZ = matchMedia('(prefers-reduced-motion: reduce)');
  const GIR = 80, EN_AZ = 110, CIK = 300, KAYMA = 28, KALIN = 9999;          // ms, ms, ms, px
  const stil = `button,a,summary,label,[role=button]{-webkit-tap-highlight-color:transparent}
[data-basili]{-webkit-touch-callout:none;-webkit-user-select:none;user-select:none;touch-action:none}
.basma-balon{position:fixed;z-index:2147483000;left:0;top:0;box-sizing:border-box;max-width:calc(100vw - 24px);padding:11px 16px 13px;overflow:hidden;pointer-events:none;background:#20242a;color:#fff;font:600 16px/20px 'Saira','Avenir Next Condensed','Roboto Condensed','Arial Narrow',sans-serif;text-align:center;box-shadow:0 8px 28px rgb(4 6 10/.55);clip-path:polygon(8px 0,100% 0,calc(100% - 8px) 100%,0 100%)}
.basma-balon i{position:absolute;left:0;right:0;bottom:0;height:5px;background:#ff3b2f;transform:scaleX(0);transform-origin:0 50%}`;
  // Sayfaların güvenlik kuralı (CSP) satır içi <style> istemez; hazır sayfa nesnesi serbesttir. Çok eski tarayıcıda <style> kalır
  try { const s = new CSSStyleSheet(); s.replaceSync(stil); document.adoptedStyleSheets = [...document.adoptedStyleSheets, s]; } catch { const s = document.createElement('style'); s.textContent = stil; document.head.append(s); }

  const dugme = (t) => {
    const e = t instanceof Element && t.closest(SEC);
    if (!e || e.closest('[data-basma=yok]') || e.matches(':disabled,[aria-disabled=true]')) return null;
    if (e.localName !== 'label') return e;
    const g = e.control; return g && /^(radio|checkbox)$/.test(g.type) && !g.disabled ? e : null;
  };
  const saydam = (r) => r === 'transparent' || /[,/]\s*0\)$/.test(r);

  const yaziEn = (e) => { const a = document.createRange(); a.selectNodeContents(e); return a.getBoundingClientRect().width; };

  /* ---------- Basma ---------- */
  let bas = null;
  function don(e) {
    const r = e.getBoundingClientRect(), s = getComputedStyle(e), L = [], dolu = !saydam(s.backgroundColor) || s.backgroundImage !== 'none';
    if (e.dataset.basma === 'sekil') {
      for (const c of e.children) { L.push([c, 'filter', 'brightness(1)', 'brightness(1.28)', 'ease-out']); if (!AZ.matches) L.push([c, 'scale', '1', '.92', 'cubic-bezier(.3,1.9,.5,1)']); }
      return L;
    }
    const golge = (o) => ['inset', 0, 0, 0, `${KALIN}px`, `color-mix(in srgb, ${s.color} ${o}%, transparent)`].join(' '), dar = !dolu && r.width < 120 && parseFloat(s.paddingLeft) < 6 && !!e.textContent.trim() && r.width - yaziEn(e) < 12,      // zemini yazıya yapışık düğme: aydınlık yazının dışına taşar
      ikisi = (o) => golge(o) + (dar ? `, 0 0 0 8px color-mix(in srgb, ${s.color} ${o}%, transparent)` : ''), isik = ikisi(dolu ? 18 : 13), sonuk = ikisi(0);
    const ek = s.boxShadow === 'none' ? '' : `${s.boxShadow}, `;                   // düğmenin kendi gölgesi kalır
    L.push([e, 'boxShadow', ek + sonuk, ek + isik, 'ease-out']);
    if (!AZ.matches) {
      const cocuk = [...e.children].filter((c) => c.getBoundingClientRect().height > 6);
      // Zeminsiz küçük düğmede simge küçülür, dokunma alanı küçülmez. Büyükte düğmenin kendisi, kenardan en çok 2 px: kenara basan parmak dışarıda kalmasın
      if (!dolu && r.width <= 120 && cocuk.length) for (const c of cocuk) L.push([c, 'scale', '1', '.84', 'cubic-bezier(.3,1.9,.5,1)']);
      else L.push([e, 'scale', '1', String(Math.max(0.94, 1 - 4 / Math.max(1, Math.min(r.width, r.height * 2.2)))), 'cubic-bezier(.3,1.7,.5,1)']);
    }
    return L;
  }
  function basla(e) {
    birak(); const L = don(e);
    bas = { e, L, t: performance.now(), a: L.map(([n, k, once, sonra]) => n.animate({ [k]: [once, sonra] }, { duration: GIR, easing: 'ease-out', fill: 'forwards' })) };
  }
  function birak() {
    if (!bas) return; const b = bas; bas = null;
    setTimeout(() => b.L.forEach(([n, k, once, sonra, egri], i) => { n.animate({ [k]: [sonra, once] }, { duration: k === 'scale' ? CIK : 180, easing: egri }); b.a[i].cancel(); }), Math.max(0, EN_AZ - (performance.now() - b.t)));
  }

  /* ---------- Basılı tutma ---------- */
  let tut = null, balon = null, saat = 0, yut = false;      // yut: iş bitti, parmağın kalkışı yeni tıklama sayılmaz (Durdur o anda Başlat'a dönüşür)
  function balonAc(e) {
    clearTimeout(saat); balon?.remove(); balon = document.createElement('div'); balon.className = 'basma-balon'; balon.setAttribute('role', 'status');
    const y = document.createElement('span'), c = document.createElement('i'); y.textContent = e.dataset.basiliSoz || ''; balon.append(y, c); (e.closest('dialog[open]') || document.body).append(balon);
    const yer = () => { if (!balon) return; const r = e.getBoundingClientRect(), w = balon.offsetWidth, h = balon.offsetHeight, ust = r.top - h - 14; balon.style.left = `${Math.max(12, Math.min(innerWidth - w - 12, r.left + r.width / 2 - w / 2))}px`; balon.style.top = `${ust < 8 ? r.bottom + 14 : ust}px`; };
    yer(); requestAnimationFrame(yer);                                            // çeviri yazının boyunu değiştirebilir
    if (!AZ.matches) balon.animate({ opacity: [0, 1], scale: ['.94', '1'], translate: ['0 8px', '0 0'] }, { duration: 160, easing: 'cubic-bezier(.2,.8,.2,1)' });
    return c;
  }
  function balonKapat(ms) { clearTimeout(saat); saat = setTimeout(() => { const b = balon; balon = null; if (!b) return; const a = b.animate({ opacity: [1, 0] }, { duration: 160, fill: 'forwards' }); a.onfinish = () => b.remove(); }, ms); }
  function tutBasla(e, id) {
    tutBirak(); const ms = +e.dataset.basili, cubuk = balonAc(e), t0 = performance.now(); tut = { e, id, cubuk };
    const adim = () => {
      if (!tut || tut.e !== e) return; if (!e.isConnected) { tutBirak(); return; }
      const p = Math.min(1, (performance.now() - t0) / ms); cubuk.style.transform = `scaleX(${p})`;
      if (p < 1) { tut.r = requestAnimationFrame(adim); return; }
      tut = null; yut = true; birak(); navigator.vibrate?.(20); balonKapat(120); e.dispatchEvent(new CustomEvent('tutuldu'));
    };
    tut.r = requestAnimationFrame(adim);
  }
  function tutBirak() {
    if (!tut) return; const t = tut; tut = null; cancelAnimationFrame(t.r);
    if (!AZ.matches) t.cubuk.style.transition = 'transform .2s ease-out'; t.cubuk.style.transform = 'scaleX(0)'; balonKapat(1300);
  }
  const hepsi = () => { tutBirak(); birak(); };

  /* ---------- Olaylar ---------- */
  addEventListener('pointerdown', (o) => {
    if (o.button) return; const e = dugme(o.target); if (!e) return;
    basla(e); bas.id = o.pointerId; bas.x = o.clientX; bas.y = o.clientY;
    if (e.dataset.basili) { try { e.setPointerCapture(o.pointerId); } catch { /* işaretçi bitmiş */ } tutBasla(e, o.pointerId); }
  }, true);
  addEventListener('pointermove', (o) => {
    if (!bas || bas.id !== o.pointerId) return; const r = bas.e.getBoundingClientRect();
    if (o.clientX < r.left - KAYMA || o.clientX > r.right + KAYMA || o.clientY < r.top - KAYMA || o.clientY > r.bottom + KAYMA) hepsi();
  }, { capture: true, passive: true });
  for (const ad of ['pointerup', 'pointercancel']) addEventListener(ad, (o) => { if (tut?.id === o.pointerId) tutBirak(); if (bas?.id === o.pointerId) birak(); if (yut) setTimeout(() => { yut = false; }, 400); }, true);
  addEventListener('blur', hepsi); document.addEventListener('visibilitychange', () => { if (document.hidden) hepsi(); });
  addEventListener('contextmenu', (o) => { if (o.target instanceof Element && o.target.closest('[data-basili]')) o.preventDefault(); });   // uzun basış menüsü
  addEventListener('keydown', (o) => {
    if (o.key !== 'Enter' && o.key !== ' ') return; const e = dugme(o.target); if (!e || e !== o.target) return;
    if (e.dataset.basili) o.preventDefault(); if (o.repeat) return;
    basla(e); bas.id = 'tus'; if (e.dataset.basili) tutBasla(e, 'tus');
  }, true);
  addEventListener('keyup', (o) => { if (o.key !== 'Enter' && o.key !== ' ') return; if (o.target instanceof Element && o.target.closest('[data-basili]')) o.preventDefault(); if (tut?.id === 'tus') tutBirak(); if (bas?.id === 'tus') birak(); }, true);
  /* Ekran okuyucu basılı tutamaz: onun gönderdiği tıklama (parmak ve tuş yok) işi doğrudan yapar */
  let sonDokunus = -1e9; for (const ad of ['pointerdown', 'pointerup', 'keydown', 'keyup']) addEventListener(ad, () => { sonDokunus = performance.now(); }, true);
  for (const ad of ['pointerdown', 'keydown']) addEventListener(ad, (o) => { if (!o.repeat) yut = false; }, true);
  addEventListener('click', (o) => { if (yut) { yut = false; o.preventDefault(); o.stopImmediatePropagation(); return; } const e = o.target instanceof Element && o.target.closest('[data-basili]'); if (e && o.detail === 0 && performance.now() - sonDokunus > 400) e.dispatchEvent(new CustomEvent('tutuldu')); }, true);
})();
