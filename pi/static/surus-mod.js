/* Zifyr sürüş modu: hız kademesi ile sürüş karakteri tek seçimdir (surus-karakteri.md). Ağa ve sayfaya dokunmaz (tests/test_surus_mod.py).
   Yeni bir sınır koymaz, var olan iki seçimi birlikte söyler: Sakin, Normal, Spor üç hız kademesidir (karakter Normal);
   Eco, Kaygan, Halı aracın karakterleridir ve orta kademeyle gider. Aynı kural telefonda SurusModu.swift. */
export const KADEME = ['Sakin', 'Normal', 'Spor'], ORTA = 1, SPOR = 2;

/* Bu araçta seçilebilenler. kademe yoksa yalnız karakterler, karakter yoksa yalnız kademeler */
export function modListesi(kademeVar, karakterler) {
  const K = karakterler || [];
  if (!kademeVar) return K.map((x) => ({ id: x.id, ad: x.ad, kademe: null, karakter: x.id }));
  return [...KADEME.map((ad, i) => ({ id: `k${i}`, ad, kademe: i, karakter: K.length ? 'normal' : null })), ...K.filter((x) => x.id !== 'normal').map((x) => ({ id: x.id, ad: x.ad, kademe: ORTA, karakter: x.id }))];
}
/* Araç şu an hangi modda: normal dışındaki karakter kademeden önce gelir */
export const bulunan = (L, kademe, karakter) => L.find((x) => x.karakter === karakter && karakter !== 'normal') || L.find((x) => x.kademe === kademe) || L.find((x) => x.karakter === karakter) || L[0];
/* Dokununca sıradaki: üç kademe arasında döner. Eco, Kaygan ya da Halı'dan çıkış hep en yavaşadır. */
export function siradaki(L, bu) {
  const U = L.filter((x) => x.id === `k${x.kademe}`), D = U.length ? U : L, i = D.indexOf(bu);
  return D[(i + 1) % D.length];
}
/* O modun en yüksek hızı (km/sa) ya da null: araç ölçmediyse söylenmez */
export function enCok(x, { kmh, turbo, ust = {}, turboda = false, kademe }) {
  const i = x.kademe === null ? kademe : x.kademe, h = (turboda && turbo?.[i]) || kmh?.[i]; if (h == null) return null;
  return Math.min(h, Math.floor(ust[x.karakter] ?? h));
}

/* Turbo: Spor'da gazı sonuna kadar itip biraz daha itince gelir, geri çekince biter. ham: parmağın yeri, 1 kumandanın ucu (tam gaz 0,8'de başlar).
   Uca doğrudan basmak yetmez: parmak aynı basışta aşağıdan gelmeli ve AC'nin üstünde TUT sn kalmalı. */
export const DIP = { ac: 0.97, kapat: 0.88, tut: 0.3 };
export class Dip {
  constructor() { this.birak(); }
  birak() { this.hazir = false; this.t = null; this.acik = false; }
  adim(ham, izin, an) {
    if (ham == null || !izin) { this.birak(); return false; }
    if (ham < DIP.ac) this.hazir = true;
    if (this.acik) { if (ham < DIP.kapat) { this.acik = false; this.t = null; } return this.acik; }
    if (!this.hazir || ham < DIP.ac) { this.t = null; return false; }
    this.t ??= an; if (an - this.t >= DIP.tut) this.acik = true;
    return this.acik;
  }
}

/** Aracın kayıtlarındaki kademe adı (config.json: “Hız 2”) ekrandaki adıyla. */
export const modAdi = (ad) => KADEME[+/^Hız ([123])$/.exec(ad || '')?.[1] - 1] || ad;
