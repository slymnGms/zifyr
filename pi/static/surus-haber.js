/* Zifyr: şarj bitince haber ver ve uzun bekleme (saklama) hatırlatması. Belge: koruma.md § 7–8.
   İkisi de bu sayfa açıkken çalışır; telefon bildirimi yalnız https'te ve kullanıcı isteyince denenir. */
const SW = new URL('bildirim-sw.js', import.meta.url), BITTI = ['full', 'limit', 'fault'];
const v2 = (x) => `${x.toFixed(2).replace('.', ',')} V`;

/* Haber metni ya da null. Düğme yalnız şarj sürerken göründüğü için bitmiş bir şarja haber kurulamaz */
export const sarjSuruyor = (c) => !!c?.plugged && !BITTI.includes(c.state);
export function sarjHaberi(c) {
  if (!c || !BITTI.includes(c.state)) return null;
  if (c.state === 'fault') return { baslik: 'Şarjda sorun var, fişi çek', yazi: `${c.text.charAt(0).toLocaleUpperCase('tr') + c.text.slice(1)}. Pile dokunmadan önce ısınmış mı diye bak.` };
  if (c.state === 'limit') return { baslik: `Şarj %${c.limit} sınırına geldi`, yazi: 'Fişi şimdi çek: araç şarj cihazını durduramaz, takılı kalırsa dolmaya devam eder.' };
  return { baslik: 'Şarj bitti', yazi: 'Pil doldu. Fişi çek.' };
}

/* Araç kapandı, pil saklama aralığının dışında */
export function saklamaMetni(q) {
  return q.durum === 'bos'
    ? { baslik: 'Pil boş bekliyor', yazi: `Hücre başına ${v2(q.hucre)}. Böyle kalırsa bozulabilir: bugün şarj et. Uzun duracaksa %55 sınırını seç, hücre yaklaşık 3,8 V olur.` }
    : { baslik: 'Pil dolu bekliyor', yazi: `Hücre başına ${v2(q.hucre)}. Bir günden uzun kullanmayacaksan 3,8 V’a kadar indir: biraz sür ya da şarj cihazının saklama kipini kullan.` };
}

export class Haber {
  constructor(ekran) { this.ekran = ekran; this.acik = false; this.no = null; this.sw = null; }
  /* Şarj ekranındaki düğme: önce ne yapacağını anlatır, izin ancak "Haber ver"e basınca sorulur */
  tikla() {
    if (this.acik) { this.acik = false; return; }
    this.hazirla();
    this.ekran.sor({ baslik: 'Şarj bitince haber vereyim mi?', yazi: 'Bu sayfa açık ve ekran uyanık kaldıkça uyarı çıkar, telefonun sesi açıksa öter. Sayfayı kapatırsan ya da ekranı kilitlersen haber gelmez. Haber, şarjın başında durmanın yerine geçmez.',
      dugme: 'Haber ver', tap: () => this.ac(), ikinci: 'Vazgeç' });
  }
  hazirla() {
    if (this.sw || !window.isSecureContext || !('Notification' in window) || !navigator.serviceWorker) return;
    navigator.serviceWorker.register(SW).then((r) => { this.sw = r; }, () => { /* sertifika güvenilir değil: sayfadaki uyarı yeter */ });
  }
  ac() {
    this.acik = true;
    try { this.ses = this.ses || new AudioContext(); this.ses.resume(); } catch { /* ses yoksa titreşim ve pencere kalır */ }
    if (this.sw && Notification.permission === 'default') Notification.requestPermission().catch(() => {});
  }
  bip() {
    const a = this.ses; if (!a || a.state !== 'running') return;
    [0, 0.25, 0.5].forEach((t) => { const o = a.createOscillator(), g = a.createGain(); o.frequency.value = 880; g.gain.setValueAtTime(0.25, a.currentTime + t); g.gain.exponentialRampToValueAtTime(0.001, a.currentTime + t + 0.2); o.connect(g).connect(a.destination); o.start(a.currentTime + t); o.stop(a.currentTime + t + 0.2); });
  }
  oku(d) {
    const c = d.charge, q = d.koruma?.saklama;
    const h = this.acik ? sarjHaberi(c) : null;
    if (c && !c.plugged) this.acik = false;                                           // fiş çekildi: haber verecek şey kalmadı
    if (h) {
      this.acik = false; this.bip();
      this.ekran.sor({ ...h, dugme: 'Tamam' });
      if (this.sw && Notification.permission === 'granted') this.sw.showNotification(ZDIL.cevir(h.baslik), { body: ZDIL.cevir(h.yazi), lang: ZDIL.dil, tag: 'zifyr-sarj', icon: new URL('gorsel/simge-192.png', import.meta.url).href }).catch(() => {});
    }
    if (!q) return;
    if (this.no !== null && q.no > this.no && q.durum) this.sakla(q);                 // yalnız bu sayfa açıkken olan kapanış
    else if (!q.durum && this.ekran.ek?.saklama) this.ekran.sor(null);                 // araç yeniden açıldı
    this.no = q.no;
  }
  sakla(q) {
    const yarin = Math.floor(Date.now() / 1000) + 86400;
    this.ekran.sor({ ...saklamaMetni(q), saklama: true, dugme: 'Yarın hatırlat', adres: `/saklama.ics?ne=${q.durum}&t=${yarin}&dil=${ZDIL.dil}`, ikinci: 'Gerek yok', dip: 'Hatırlatma telefonunun takvimine eklenir. Araç kapalıyken pili ölçemez.' });
  }
}
