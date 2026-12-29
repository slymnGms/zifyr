/* Zifyr teması: koyu (varsayılan), açık (güneşte okunan) ya da sistemin ayarı. Renk tablosu pi/panel/renk.py'dedir, sayfaya uret.py koyar.
   Seçim bu telefonda saklanır; <html data-sistem> yazan sayfa seçim yoksa telefonun ayarına uyar (/ev, /murettebat, /izle: başka telefonda da açılırlar); sayfa açılırken <head> içindeki kısa betik aynı kuralı uygular ki ekran bir an koyu yanıp sönmesin. */
const TABLO = window.ZIFYR?.renk || {}, AD = 'zifyr-tema', SISTEM = matchMedia('(prefers-color-scheme: light)');
/* Betiklerin ürettiği #rrggbb renkleri şablondakiler gibi değişkene çevirir */
export const renkle = (s) => (typeof s === 'string' && s.includes('#') ? s.replace(/#(?:[0-9a-f]{6}|[0-9a-f]{3})\b/gi, (h) => { const a = TABLO[h.toLowerCase()]; return a ? `var(--${a})` : h; }) : s);
/* Tuvale çizenler için: değişkenin o öğedeki gerçek değeri */
export const renkDeger = (el, hex) => { const a = TABLO[hex]; return (a && getComputedStyle(el).getPropertyValue(`--${a}`).trim()) || hex; };

export const TEMALAR = [['koyu', 'Koyu'], ['acik', 'Açık'], ['sistem', 'Sisteme uy']];
const YOKSA = 'sistem' in document.documentElement.dataset ? 'sistem' : 'koyu';
const oku = () => { try { const v = localStorage.getItem(AD); return TEMALAR.some(([k]) => k === v) ? v : YOKSA; } catch { return YOKSA; } };
let secim = oku();
const dinleyen = new Set();
let koyuZorla = false;
export const tema = {
  get secim() { return secim; },
  get acik() { return !koyuZorla && (secim === 'acik' || (secim === 'sistem' && SISTEM.matches)); },
  sec(v) { secim = v; let kaldi = true; try { localStorage.setItem(AD, v); } catch { kaldi = false; } uygula(); return kaldi; },
  degis() { return this.sec(this.acik ? 'koyu' : 'acik'); },
  dinle(f) { dinleyen.add(f); },
  /* Gece göstergesi: seçilen tema değişmeden ekran koyu kalır */
  koyuTut(v) { if (v !== koyuZorla) { koyuZorla = v; queueMicrotask(uygula); } },
};
function uygula() {
  const d = document.documentElement; d.classList.add('tema-gecis'); d.dataset.tema = tema.acik ? 'acik' : 'koyu';
  document.querySelector('meta[name=theme-color]')?.setAttribute('content', getComputedStyle(d).getPropertyValue('--zemin').trim() || '#060708');
  requestAnimationFrame(() => requestAnimationFrame(() => d.classList.remove('tema-gecis')));
  for (const f of dinleyen) f();
}
SISTEM.addEventListener('change', () => { if (secim === 'sistem') uygula(); });
addEventListener('storage', (e) => { if (e.key === AD) { secim = oku(); uygula(); } });
uygula();
