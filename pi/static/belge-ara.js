/* Belgede arama: sözcük araması, dil modeli yok. Metin üretmez, belgedeki bölümü bulur; yeterince eşleşme yoksa boş döner ("bilmiyorum").
   Türkçe ekler kabaca kesilir ("pili", "pilin" → "pil"), aksanlar ve büyük harf önemsizdir. Sınaması tests/test_belge.py. */
const HARF = { ı: 'i', İ: 'i', ş: 's', ç: 'c', ğ: 'g', ö: 'o', ü: 'u', â: 'a', î: 'i', û: 'u' };
export const katla = (m) => m.toLocaleLowerCase('tr').replace(/[ıİşçğöüâîû]/g, (c) => HARF[c]);
const EK = ('lerinden larindan lerinin larinin lerini larini lerine larina lerin larin leri lari ler lar inden indan undan unden inin unun sinin sunun sini sunu sina sine ' +
  'nin nun den dan ten tan nda nde da de ta te yla yle la le yi yu ya ye im um si su in un i u a e ' +
  'yorum iyor uyor yor irim arim erim urum ilir ulur mak mek mali meli madan meden ince unca dim dum ti tu di du mis mus r').split(' ').sort((a, b) => b.length - a.length);
export function kok(s) {
  if (/\d/.test(s)) return s;
  for (let i = 0; i < 3; i++) { const e = EK.find((x) => s.endsWith(x) && s.length - x.length >= 3); if (!e) break; s = s.slice(0, -e.length); }
  return s;
}
const ES = { batarya: 'pil', aku: 'pil', lipo: 'pil', sok: 'cikar', tekerlek: 'teker', lastig: 'lastik', wi: 'wifi', lamba: 'isik', isig: 'isik' };
const YAKIN = { cikar: ['degis'], degistir: ['degis'], degis: ['cikar'], degist: ['degis'], tak: ['bagla'], tem: ['sil'] };      // yalnız soruda, düşük ağırlıkla
const BOS = new Set(('ne nedir demek nasil neden niye nicin hangi kac mi mu midir ve veya ya da de bir bu o icin ile gibi kadar olur oluyor olan olarak var yok yapilir yapar yaparim yapiyor yapmali yapmaliyim yapmam ' +
  'gerek gerekir gerekiyor lazim nerede nereden nereye zaman benim bana beni ben sen arac araci aracin aracta arabam araba arabanin arabayi zifyr zifyrin zifyrin anlama anlami geliyor gelir et eder ederim edilir ederiz ' +
  'istiyorum olmali misin musun lutfen acaba bilgi hakkinda what is how the to do does my a of i can car').split(' '));
export const sozcuk = (m) => (katla(m).replace(/['’]\p{L}+/gu, '').replace(/wi-fi/g, 'wifi').match(/[\p{L}\p{N}]+/gu) || []);
const es = (k) => ES[k] || k;
const kokler = (m) => sozcuk(m).filter((s) => s.length > 1).map((s) => es(kok(s)));

/* "u37", "U 037", "P-10" → "U-037" */
export function kodBul(soru) {
  const m = /(?:^|[^\p{L}\p{N}])([PCBU])\s?[-–]?\s?(\d{2,3})(?![\p{L}\p{N}])/iu.exec(soru);
  return m ? `${m[1].toUpperCase()}-${m[2].padStart(3, '0')}` : null;
}

export class Arama {
  constructor(d) {
    this.d = d; this.df = new Map(); this.boy = 0;
    this.b = d.bolum.map(([bi, , bas, metin]) => {
      const say = new Map(), ekle = (l, a) => { for (const k of l) say.set(k, (say.get(k) || 0) + a); };
      const g = kokler(metin), cumle = metin.split(/[.;:]\s|\n/).map((c) => new Set(kokler(c))), b = kokler(bas); ekle(g, 1); ekle(b, 4); ekle(kokler(d.belge[bi][1]), 1.5);
      for (const k of say.keys()) this.df.set(k, (this.df.get(k) || 0) + 1);
      this.boy += g.length; return { say, boy: g.length, bas: new Set(b), cumle };
    });
    this.boy /= this.b.length || 1;
  }
  idf(k) { const n = this.df.get(k) || 0; return Math.log(1 + (this.b.length - n + 0.5) / (n + 0.5)); }
  /* Sıralı bölüm numaraları. Sorunun ayırt edici sözcüklerinin çoğu aynı bölümde geçmiyorsa bölüm sayılmaz. */
  ara(soru, en = 5) {
    const l = [...new Set(sozcuk(soru.replace(/(?<!\p{L})şu(?!\p{L})/giu, ' ')).filter((s) => s.length > 1 && !BOS.has(s)).map((s) => es(kok(s))))]; if (!l.length) return [];
    // Ek kesme şaşarsa uzun ortak başlangıç da sayılır ("cikarir" ~ "cikar")
    const aday = l.map((q) => [[q, 1], ...(YAKIN[q] || []).map((k) => [k, 0.7]), ...(q.length < 4 ? [] : [...this.df.keys()].filter((k) => k !== q && k.length >= 4 && (k.startsWith(q) || q.startsWith(k)) && Math.abs(k.length - q.length) < 4).map((k) => [k, 0.7]))]);
    const agir = aday.map((a) => Math.min(...a.filter(([k]) => this.df.has(k)).map(([k]) => this.idf(k)), this.idf(a[0][0]))), top = agir.reduce((a, x) => a + x, 0);
    const out = [];
    this.b.forEach((b, i) => {
      let puan = 0, kap = 0;
      aday.forEach((a, n) => {
        const f = Math.max(0, ...a.map(([k, c]) => c * (b.say.get(k) || 0))); if (!f) return;
        kap += agir[n]; puan += agir[n] * f * 2.2 / (f + 1.2 * (0.6 + 0.4 * b.boy / this.boy));
      });
      if (b.boy > 3 && kap / top >= 0.65) out.push([i, puan * (kap / top) ** 2 * (l.length > 1 && b.cumle.some((c) => aday.every((a) => a.some(([k]) => c.has(k)))) ? 1.4 : 1)]);      // sözcükler aynı cümledeyse
    });
    out.sort((a, b) => b[1] - a[1]);
    return out.filter((x) => x[1] >= out[0][1] * 0.55).slice(0, en).map((x) => x[0]);
  }
  /* Adı soruya tam uyan arıza kodları: "fan dönmüyor" → P-067 … */
  kodAra(soru, kodlar, en = 3) {
    const l = [...new Set(sozcuk(soru).filter((s) => s.length > 1 && !BOS.has(s)).map((s) => es(kok(s))))]; if (l.length < 2) return [];
    return Object.keys(kodlar).filter((k) => { const c = new Set(kokler(kodlar[k][0])); return !/kullanım dışı/.test(kodlar[k][0]) && l.every((q) => c.has(q)); }).slice(0, en);
  }
  /* Bu kodun geçtiği bölümler */
  kodda(kod, en = 5) { return this.d.bolum.map((b, i) => [i, b[3].split(kod).length - 1 + (b[2].includes(kod) ? 9 : 0)]).filter((x) => x[1]).sort((a, b) => b[1] - a[1]).slice(0, en).map((x) => x[0]); }
  /* Güç ya da pil sorusu: belgenin kendi güvenlik bölümü de gösterilir, uygulama öğüt eklemez */
  guc(soru, sonuc) {
    const G = /^(pil|sarj|sigorta|esc|voltaj|gerilim|akim|besleme|guc|xt90|xt60|hucre|lehim)$/;
    return kokler(soru).some((k) => G.test(k)) || sonuc.slice(0, 1).some((i) => [...this.b[i].bas].some((k) => G.test(k)) || /^elektrik\/guc/.test(this.d.belge[this.d.bolum[i][0]][0]));
  }
}
