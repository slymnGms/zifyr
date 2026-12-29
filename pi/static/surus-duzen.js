/* Zifyr sürüş uygulaması: kumandaların yeri. Dört düzen, her biri dikey (390 birim en) ve yatay (en az 844 birim en) için.
   Yer: [kenar, kenardan uzaklık, üstten, en, boy]; üst, 844 / 390 birimlik tabandandır. Sol düzenler sağın aynasıdır.
   STOP her düzende ve her sürüş görünümünde vardır; hiçbir kumanda onun üstüne binmez (tests/test_konfor.py denetler). */
const AYNA = { sol: 'sag', sag: 'sol' }, ayna = (T) => Object.fromEntries(Object.entries(T).map(([k, [y, ...r]]) => [k, [AYNA[y], ...r]]));
const DIKEY = {
  iki: { gaz: ['sol', 16, 624, 118, 196], dir: ['sag', 16, 658, 122, 128], motor: ['sol', 149, 676, 92, 92], egim: ['sag', 16, 636, 122, 18], sakla: ['sol', 173, 620, 44, 44], sinyal: ['sol', 145, 776, 100, 44] },
  tek: { cift: ['sag', 16, 634, 186, 186], motor: ['sag', 222, 676, 92, 92], egim: ['sag', 16, 610, 186, 18], sakla: ['sag', 246, 620, 44, 44], sinyal: ['sag', 326, 674, 44, 96] },
};
const ORTAK = { deste: ['sol', 172, 272, 140, 104], sabit: ['sol', 172, 222, 140, 44], daha: ['sag', 236, 226, 44, 44], korna: ['sag', 288, 226, 44, 44], foto: ['sag', 228, 208, 60, 60], sakla: ['sag', 236, 158, 44, 44] };
const YATAY = {
  iki: { gaz: ['sol', 44, 196, 112, 176], dir: ['sag', 40, 246, 150, 120], motor: ['sag', 212, 280, 92, 92], egim: ['sag', 40, 226, 150, 18], ...ORTAK },
  tek: { cift: ['sag', 40, 208, 164, 164], motor: ['sag', 212, 280, 92, 92], egim: ['sag', 40, 188, 164, 18], ...ORTAK },
};
export const DUZENLER = [['iki', 'İki el', 'Gaz solda, direksiyon sağda'], ['solak', 'Solak', 'Gaz sağda, direksiyon solda'], ['sag', 'Yalnız sağ el', 'Gaz ve direksiyon tek kumandada, sağda'], ['sol', 'Yalnız sol el', 'Gaz ve direksiyon tek kumandada, solda']];
export const yerler = (yatay, ad) => { const T = yatay ? YATAY : DIKEY; return ad === 'solak' ? ayna(T.iki) : ad === 'sag' ? T.tek : ad === 'sol' ? ayna(T.tek) : T.iki; };

/* Şablonun değerleri: her parça için CSS yeri */
export function duzen(yatay, ad, g, d) {
  const Y = yerler(yatay, ad), o = { tek: !!Y.cift, iki: !Y.cift };
  for (const [k, [kenar, x, ust]] of Object.entries(Y)) o[k] = `${kenar === 'sol' ? 'left' : 'right'}: ${x}px; top: ${ust}px`;
  o.egimEn = Y.egim[3]; if (Y.sinyal) o.sinyal += `; width: ${Y.sinyal[3]}px; height: ${Y.sinyal[4]}px; flex-direction: ${Y.sinyal[4] > Y.sinyal[3] ? 'column' : 'row'}`;      // tek elde STOP'un yanında alt alta: altında Kendi gitsin durur
  if (Y.cift) { const b = Y.cift[3], r = b / 2 - 26; o.en = b; o.olcek = (b / 186).toFixed(3); o.kx = (b / 2 + d * r).toFixed(1); o.ky = (b / 2 - g * r).toFixed(1); o.yol = `M${b / 2} ${b / 2}L${o.kx} ${o.ky}`; }
  return o;
}
/* Tek kumanda: orta bölge ölü, eksenler birbirine bulaşmaz (düz giderken direksiyon, dönerken gaz titremez) */
export const cubuk = (x) => { const m = Math.min(1, Math.max(0, (Math.abs(x) * 1.3 - 0.14) / 0.86)); return m ? Math.sign(x) * m : 0; };

const AD = 'zifyr-duzen';
export const oku = () => { try { const v = localStorage.getItem(AD); return DUZENLER.some(([k]) => k === v) ? v : 'iki'; } catch { return 'iki'; } };
export const yaz = (v) => { try { localStorage.setItem(AD, v); return true; } catch { return false; } };
