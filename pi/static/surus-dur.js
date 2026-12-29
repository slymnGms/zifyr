/* Zifyr: STOP'un araca gidişi. İki yoldan yollanır: açık WebSocket ve oturum istemeyen POST /api/dur; biri takılırsa öbürü yeter.
   Araç "kilitli" demeden (telemetri ya da 200) ekran da demez. Yanıt gelmezse kendisi yineler; yinelenen STOP zararsızdır, kilidi asla açmaz.
   START (ac) bekleyen STOP'u geçersiz kılar: yoldaki istek kesilir, yenisi gitmez. iPhone karşılığı DurKurali.swift. */
export const DENEME = 3, SURE = 1500, ARA = 500, EN_COK = 20;      // 3 denemeden sonra ekran "iletilemedi" der, arkada 20'ye kadar sürer; sonrası yeni basış ister
export class Durdurma {
  /* ws: WebSocket'e yazar; iste(signal): POST /api/dur; oldu: araç doğruladı; degis: ekran yenilensin */
  constructor({ ws, iste, oldu, degis, an = () => performance.now() }) { Object.assign(this, { ws, iste, oldu, degis, an }); this.hal = ''; this.dongu = 0; this.nesil = 0; this.acildi = -1e9; this.yolda = new Set(); }
  get bekler() { return this.hal !== ''; }                 // bu sırada gaz ve direksiyon sıfırda kalır
  get yazi() { return this.hal === 'yollaniyor' ? 'STOP yollanıyor' : ''; }
  get uyari() { return this.hal === 'ulasmadi' ? 'STOP iletilemedi, yeniden bas' : ''; }
  bas() { this.hal = 'yollaniyor'; this.kez = 0; this.dene(++this.dongu); this.degis(); }
  ac() { this.nesil++; this.dongu++; this.acildi = this.an(); for (const k of this.yolda) k.abort(); this.yolda.clear(); if (this.hal) { this.hal = ''; this.degis(); } }
  /* START'tan hemen sonra gelen "kilitli" ondan önceki hâldir, STOP'u doğrulamaz */
  telemetri(kilitli) { if (kilitli && this.bekler && this.an() - this.acildi > 1000) this.tamam(); }
  tamam() { this.hal = ''; this.dongu++; this.oldu(); }
  dene(no) {
    if (no !== this.dongu || !this.bekler) return;
    if (this.kez === DENEME) { this.hal = 'ulasmadi'; this.degis(); }
    if (this.kez >= EN_COK) return;
    this.kez++; this.ws();
    const n = this.nesil, k = new AbortController(); this.yolda.add(k);
    let bitti = false; const sonra = (ms) => { if (bitti) return; bitti = true; clearTimeout(t); setTimeout(() => this.dene(no), ms); };
    const t = setTimeout(() => sonra(0), SURE);              // yavaş istek kesilmez: geç de olsa varması iyidir
    this.iste(k.signal).then((y) => y.ok, () => false).then((ok) => { this.yolda.delete(k); if (n !== this.nesil) return; if (ok && this.bekler) this.tamam(); else sonra(ARA); });
  }
}
