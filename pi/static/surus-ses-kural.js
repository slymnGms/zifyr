/* Zifyr'in sesli uyarıları ve yarış mühendisi: hangi söz, ne zaman. Belge: ../../sesli-uyarilar.md
   Aynı dosyayı panel (surus-ses.js) ve iPhone uygulaması (Ses.swift, JavaScriptCore) çalıştırır; bu yüzden modül değildir,
   ekrana, sese ve ağa dokunmaz. Yapay zekâ yok: cümleler burada yazılıdır.
   Sınıflar: 3 güvenlik (öbür sözü keser), 2 bilgi, 1 yarış mühendisi. */
globalThis.ZSES = (() => {
  const GUVENLIK = 3, BILGI = 2, YARIS = 1;
  const BAYAT = 4, TEMIZ = 3;                              // sn: sırada bekleyen söz bundan eskiyse söylenmez; koşul bu kadar kalkık kalmadan "yeniden oldu" sayılmaz
  const geri = (d) => d.gear === 'R', hizli = (d) => Math.abs(d.speed || 0);
  /* Uzaklık eşiği hızla açılır: söz yaklaşık bir saniye sürer. TAHMİN, gerçek araçta ayarlanacak */
  const yakin = (d, m) => m != null && (hizli(d) > 0.08 || Math.abs(d.throttle || 0) > 0.02) && m < Math.max(0.5, hizli(d) * 1.2);
  const bag = (d) => (d.koruma?.bag?.kol ? '' : d.koruma?.bag?.kademe);
  const garaj = (d) => !!d.garaj?.mod;                     // Garaj modu: gözün duvarları engel değildir, gerçek engelde mod durur ve bunu söyler
  const isi = (d, x) => d.koruma?.isi?.[x]?.durum;

  /* [ad, sınıf, söz, koşul bu kadar sürsün (sn), aynı söz en az bu kadar arayla (sn), koşul] */
  const KURAL = [
    ['pil_dur', GUVENLIK, 'Pil bitiyor, hemen dur', 0, 60, (d) => d.battery?.kademe === 'dur' || d.battery?.state === 'cutoff' || !!d.battery?.stop],
    ['kenar', GUVENLIK, 'Kenar var, dur', 0, 6, (d) => !!(d.dusme?.on?.kesik || d.dusme?.arka?.kesik)],
    ['engel_arka', GUVENLIK, 'Arkada engel var', 0.15, 6, (d) => !garaj(d) && geri(d) && yakin(d, d.rearDist)],
    ['engel_on', GUVENLIK, 'Önde engel var', 0.15, 6, (d) => !garaj(d) && !geri(d) && yakin(d, d.frontDist)],
    ['motor_durdu', GUVENLIK, 'Motor çok sıcak, güç kesildi', 0, 60, (d) => isi(d, 'motor') === 'durdu'],
    ['esc_durdu', GUVENLIK, 'Motor sürücüsü çok sıcak, güç kesildi', 0, 60, (d) => isi(d, 'esc') === 'durdu'],
    ['bag_zayif', GUVENLIK, 'Bağlantı zayıf, araca yaklaş', 1, 20, (d) => ['zayif', 'kotu'].includes(bag(d))],
    ['garaj_durdu', GUVENLIK, 'Garaj modu durdu', 0, 3, (d) => !garaj(d) && d.garaj?.durum === 'durdu' && !['surucu', 'iptal', 'dur'].includes(d.garaj.kod)],
    ['garaj', BILGI, 'Garaj modu', 0, 3, garaj],
    ['pil_don', BILGI, 'Pil azaldı, dönüşe geç', 0, 120, (d) => d.battery?.kademe === 'don' || d.battery?.state === 'low'],
    ['motor_isindi', BILGI, 'Motor ısındı, güç azaldı', 1, 60, (d) => isi(d, 'motor') === 'kisik' || isi(d, 'esc') === 'kisik'],
  ];
  /* Ağırı söylenirken hafifi susar */
  const ORTER = { pil_dur: 'pil_don', motor_durdu: 'motor_isindi', esc_durdu: 'motor_isindi' };

  /* Viraj koçu: önerinin adını araç bulur (viraj_koc.py), sözü buradadır. Yarış sınıfıdır: güvenlik uyarısı her zaman keser */
  const KOC = { fren_erken: 'Daha erken fren yap', fren_gec: 'Daha geç fren yapabilirsin', gaz_gec: 'Gazı daha geç aç', gaz_erken: 'Gazı daha erken aç', hizli_gir: 'Viraja biraz daha hızlı girebilirsin' };
  const KOC_BAYAT = 0.6;                                   // sn: virajdan hemen sonra söylenemeyen öneri sonraki viraja kalmaz

  /* Uyarı yalnız sürerken anlamlıdır: kilitli, kapalı, bakımdaki ve nöbetteki araç konuşmaz */
  const suruluyor = (d) => !d.locked && !d.service && !d.nobet?.acik && !['off', 'shut'].includes(d.power?.state);

  const sayi = (sn) => (Math.round(sn * 10) / 10).toFixed(1).replace('.', ',');
  const sure = (ms) => { const t = Math.round(ms / 100) / 10, dk = Math.floor(t / 60); return dk ? `${dk} dakika ${sayi(t - dk * 60)} saniye` : `${sayi(t)} saniye`; };

  /* Pille kalan tur: kalan dakika / son turların ortalaması. Süre ölçülmüyorsa null */
  function kalanTur(d) {
    const T = (d.isaret?.tur?.turlar || []).slice(-5), dk = d.battery?.minLeft;
    return dk == null || !T.length ? null : Math.floor(dk * 60000 / (T.reduce((a, b) => a + b, 0) / T.length));
  }
  /* Biten turun cümleleri; her biri ayrı çevrilir. 30’dan çok tur varken sayı karar değiştirmez, söylenmez */
  function turSozu(d) {
    const t = d.isaret?.tur; if (!t?.sayi || t.son == null) return null;
    const s = [], f = t.fark == null ? null : Math.round(t.fark / 100) / 10, k = kalanTur(d);
    if (f == null) s.push(`İlk tur ${sure(t.son)}.`);
    else if (f < 0) s.push(`En iyi tur ${sure(t.son)}.`, `Öncekinden ${sayi(-f)} saniye hızlı.`);
    else s.push(`Tur ${sure(t.son)}.`, f === 0 ? 'En iyi turla aynı.' : `En iyiden ${sayi(f)} saniye yavaş.`);
    if (k !== null && k <= 30) s.push(k < 1 ? 'Pil bir tura daha yetmeyebilir.' : `Pille yaklaşık ${k} tur kaldı.`);
    return s;
  }

  class Kural {
    constructor() { this.sifirla(); }
    sifirla() { this.d = {}; this.sira = []; this.tur = null; this.koc = null; this.surus = false; this.okunan = null; }
    /* d: telemetri, now: sn, secim: {uyari, yaris, koc}, konusan: o an okunan sözün sınıfı (0: sessiz).
       Dönüş: null ya da {ad, sinif, kes, parca: [cümle]}; kes doğruysa okunan söz yarıda bırakılır.
       parca boşsa yalnız susulur (viraja girildi, koçun sözü yarıda kaldı) */
    oku(d, now, secim, konusan = 0) {
      this.surus = suruluyor(d);
      const etkin = new Set();
      for (const [ad, , , , , f] of KURAL) if (this.surus && f(d)) etkin.add(ad);
      for (const a in ORTER) if (etkin.has(a)) etkin.delete(ORTER[a]);
      for (const [ad, sinif, soz, bekle, ara] of KURAL) {
        const q = this.d[ad] ||= { bas: null, son: -1e9, kalkti: -1e9, dendi: false };
        if (!etkin.has(ad)) { if (q.bas !== null) { q.bas = null; q.kalkti = now; } if (q.dendi && now - q.kalkti >= TEMIZ) q.dendi = false; continue; }
        q.bas ??= now;
        if (q.dendi || now - q.bas < bekle || now - q.son < ara) continue;
        q.dendi = true;                                    // ses kapalıyken de işaretlenir: açınca eski uyarılar dökülmez
        if (secim.uyari) this.sira.push({ ad, sinif, parca: [soz], t: now });
      }
      const n = d.isaret?.tur?.sayi ?? null;
      if (n !== null && this.tur !== null && n > this.tur) this.turBitti(d, now, secim);
      this.tur = n;
      const c = d.koc, viraj = !!c?.viraj;
      if (c && this.koc !== null && c.no > this.koc && secim.koc && this.surus && !viraj && KOC[c.oneri]) {
        this.sira = this.sira.filter((x) => x.ad !== 'koc'); this.sira.push({ ad: 'koc', sinif: YARIS, parca: [KOC[c.oneri]], t: now, omur: KOC_BAYAT });
      }
      this.koc = c ? c.no : null;
      if (viraj && konusan === YARIS && this.okunan === 'koc') { this.okunan = null; this.sira = this.sira.filter((x) => x.ad !== 'koc'); return { ad: 'sus', sinif: 0, kes: true, parca: [] }; }
      return this.sec(now, konusan, (x) => (x.ad === 'koc' ? !viraj && this.surus : x.ad === 'tur' || etkin.has(x.ad)));
    }
    /* Turu araç değil yarış sunucusu saydığında Zifyr Yarış doğrudan çağırır */
    turBitti(d, now, secim) {
      const p = secim.yaris ? turSozu(d) : null; if (!p) return;
      this.sira = this.sira.filter((x) => x.ad !== 'tur'); this.sira.push({ ad: 'tur', sinif: YARIS, parca: p, t: now });
    }
    sec(now, konusan, gecerli) {
      this.sira = this.sira.filter((x) => now - x.t <= (x.omur ?? BAYAT) && gecerli(x)).sort((a, b) => b.sinif - a.sinif || a.t - b.t);
      const x = this.sira[0]; if (!x) return null;
      if (konusan && !(x.sinif === GUVENLIK && konusan < GUVENLIK)) return null;
      this.sira.shift();
      const q = this.d[x.ad]; if (q) q.son = now;
      this.okunan = x.ad;
      return { ad: x.ad, sinif: x.sinif, kes: konusan > 0, parca: x.parca };
    }
    /* Bağlantı gitti: telemetri gelmeyeceği için ayrı çağrılır. Yalnız sürerken söylenir */
    koptu(now, secim, konusan = 0) {
      const s = this.surus; this.surus = false; this.sira = []; this.tur = null; this.koc = null;
      if (!s || !secim.uyari || now - (this.kopus ?? -1e9) < 10) return null;
      this.kopus = now; this.okunan = 'koptu';
      return { ad: 'koptu', sinif: GUVENLIK, kes: konusan > 0, parca: ['Bağlantı koptu'] };
    }
  }
  return { Kural, turSozu, kalanTur, KURAL, KOC, GUVENLIK, BILGI, YARIS };
})();
