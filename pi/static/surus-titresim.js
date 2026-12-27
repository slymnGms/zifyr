/* Telefona bağlı oyun kolunun titreşimi (Gamepad vibrationActuator). Desenler pi/titresim.py'deki DESEN'dir, sayfaya pi/panel/uret.py koyar.
   Pi'ye bağlı kol buradan geçmez: onu pi/titresim.py titretir. Desteklemeyen kolda ve tarayıcıda sessizce hiçbir şey olmaz. */
const AYAR = window.ZIFYR?.titresim || { desen: {}, engel: [0.12, 0.45, 0.14, 0.7], siddet: [0, 0.4, 0.7, 1] };
export const aralik = (d) => Math.max(AYAR.engel[2], Math.min(AYAR.engel[3], AYAR.engel[0] + AYAR.engel[1] * Math.max(0, d)));

const kollar = () => { try { return isSecureContext && navigator.getGamepads ? [...navigator.getGamepads()].filter(Boolean) : []; } catch { return []; } };
const motoru = (p) => { const m = p.vibrationActuator; return m?.playEffect && (!m.effects || m.effects.includes('dual-rumble')) ? m : null; };

export class Titresim {
  constructor() { this.siddet = 2; this.sira = null; this.once = -1; this.is = 0; this.bozuk = new Set(); this.aralik = null; }
  secili() { const h = kollar(); return h.find((p) => p.mapping === 'standard') || h[0]; }   // surus.js kolOku ile aynı kol
  kol() { const p = this.secili(); return !p ? 'yok' : motoru(p) && !this.bozuk.has(p.id) ? 'var' : 'desteksiz'; }
  async cal(ad) {
    const d = AYAR.desen[ad], k = AYAR.siddet[this.siddet], p = this.secili();
    if (!d || !k || !p || d.once < this.once || this.kol() !== 'var') return false;
    const is = ++this.is, m = motoru(p); this.once = d.once;
    try {
      for (const [g, z, ms, ara] of d.vurus) {
        if (is !== this.is) return true;
        m.playEffect('dual-rumble', { startDelay: 0, duration: ms, strongMagnitude: g * k, weakMagnitude: z * k }).catch(() => this.bozuk.add(p.id));
        await new Promise((r) => setTimeout(r, ms + ara));
      }
    } catch { this.bozuk.add(p.id); }
    if (is === this.is) this.once = -1;
    return true;
  }
  /* Araçtan gelen son olay; ilk telemetrideki eski olay çalınmaz. Dönüş: ekranda gösterilecek yazı ya da '' */
  olay(t, piKolu) {
    const o = t.olay, yeni = o && this.sira !== null && o.sira !== this.sira; this.sira = o ? o.sira : 0;
    if (!yeni || o.dene || !this.siddet) return '';
    if (piKolu) return t.kol === 'var' ? o.yazi : '';
    if (this.kol() !== 'var') return '';
    this.cal(o.ad); return o.yazi;
  }
  /* Engel vuruşları: aralığı araç verir (s), null olunca ya da 0,7 sn haber gelmeyince susar */
  engel(s) {
    this.aralik = s; clearTimeout(this.bekci); if (s == null) return;
    this.bekci = setTimeout(() => { this.aralik = null; }, 700);
    if (this.vuran) return;
    const vur = () => { if (this.aralik == null || document.hidden) { this.vuran = null; return; } this.cal('engel'); this.vuran = setTimeout(vur, this.aralik * 1000); };
    vur();
  }
}
