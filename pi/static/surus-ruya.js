/* Rüya sonucu (../ruya.md): bilgisayardaki ruya.py'nin yazdığı ruya.json'u denetler ve gösterir. Dosya yalnız bu telefonda okunur, araca gitmez. */
const tr = (n, k = 2) => n.toFixed(k).replace('.', ',');
export const EN_BUYUK = 2e6;
const UYARI = {
  orta: 'Pistin ortası, turların ortası sayıldı. Hep bir kenardan sürdüysen önerilen çizgi o kenarı aşabilir.',
  varsayim: 'Turların hep aynı yerden geçmiş, pistin genişliği bilinmiyor. İki yanda 15 cm boş yer olduğu varsayıldı.',
  az_tur: 'Üçten az tur var, sonuç tek turun yanlışından çok etkilenir.',
  zayif: 'Kayıtta belirgin hızlanma ya da fren yok, varsayılan değer kullanıldı.',
  ikiz_yok: 'İkiz, çizgilerden birini sonuna kadar süremedi.',
};
const sayi = (...L) => L.every((n) => Number.isFinite(n) && Math.abs(n) < 1e5);
const cizgi = (L) => Array.isArray(L) && L.length > 9 && L.length < 3000 && L.every((q) => Array.isArray(q) && q.length === 2 && sayi(...q));

/* Metin → sonuç. Yanlış dosyada kullanıcıya gösterilecek cümleyle hata atar */
export function oku(metin) {
  let d; try { d = JSON.parse(metin); } catch { d = null; }
  if (d?.tip !== 'zifyr-ruya') throw new Error('Bu dosya rüya sonucu değil. Bilgisayarda oluşan ruya.json dosyasını seç.');
  if (d.surum !== 1) throw new Error('Dosyanın sürümü tanınmıyor. Aracı ve bilgisayardaki betiği aynı sürüme getir.');
  const v = d.viraj, k = d.ikiz;
  if (!['sen', 'oneri', 'sag', 'sol'].every((a) => cizgi(d[a])) || !Array.isArray(d.kazanc_s) || d.kazanc_s.length !== 3 || !sayi(...d.kazanc_s, d.ayni_cizgi_s, d.oneri_s, d.boy_m, d.yer_m, d.tur?.alinan, d.tur?.bulunan, d.tur?.en_iyi_s)
    || !Array.isArray(v) || !v.every((q) => q && sayi(q.no, q.giris, q.orta, q.cikis, q.kazanc_s, q.i) && d.oneri[q.i]) || (k && !sayi(k.sen_s, k.oneri_s))) throw new Error('Dosya eksik ya da bozuk. Betiği yeniden çalıştırıp dosyayı baştan seç.');
  return d;
}

/* Gösterilecek yazılar. viraj: [no, yön, [parça cümleler], kazanç] */
export function ozet(d) {
  const [a, o, u] = d.kazanc_s, yer = (n, ic, dis) => (Math.abs(n) < 0.04 ? null : n > 0 ? dis(Math.round(n * 100)) : ic(Math.round(-n * 100)));
  return {
    baslik: !d.belirgin ? 'Belirgin kazanç yok' : d.varsayim ? `Pist yeterince genişse turda yaklaşık ${tr(o)} sn` : `Turda yaklaşık ${tr(o)} sn kazandırabilir`,
    alt: d.belirgin ? `Tahmin: ${tr(a)} ile ${tr(u)} sn arası. Aynı sertlikte, yalnız çizgi değişerek.` : 'Bulunan fark, tahminin oynama payının içinde. Kendi çizgin bu sertlikte zaten iyi.',
    viraj: d.belirgin ? d.viraj.map((q) => [q.no, q.yon === 'sol' ? 'sola' : 'sağa', [
      yer(q.giris, (n) => `Girişte ${n} cm içten`, (n) => `Girişte ${n} cm dıştan`), yer(q.orta, (n) => `Ortada ${n} cm içten`, (n) => `Ortada ${n} cm dıştan`),
      yer(q.cikis, (n) => `Çıkışta ${n} cm içten`, (n) => `Çıkışta ${n} cm dıştan`)].filter(Boolean), `${tr(q.kazanc_s)} sn`]).filter((q) => q[2].length) : [],
    sayi: [['Ölçülen en hızlı turun', `${tr(d.tur.en_iyi_s)} sn`], ['Aynı çizgi, hesaplanan', `${tr(d.ayni_cizgi_s)} sn`], ['Önerilen çizgi, hesaplanan', `${tr(d.oneri_s)} sn`],
      ...(d.ikiz ? [['İkizde senin çizgin', `${tr(d.ikiz.sen_s)} sn`], ['İkizde önerilen çizgi', `${tr(d.ikiz.oneri_s)} sn`]] : []), ['Kullanılan tur', `${d.tur.alinan} / ${d.tur.bulunan}`], ['Pist boyu', `${tr(d.boy_m, 1)} m`]],
    uyari: (d.uyari || []).map((k) => UYARI[k]).filter(Boolean),
  };
}

/* Üstten görünüş (SVG metni). Kayıtta x ileri, y sol: yukarı ileri */
export function sekil(d) {
  const P = ['sen', 'oneri', 'sag', 'sol'].flatMap((a) => d[a]), X = P.map((q) => -q[1]), Y = P.map((q) => -q[0]);
  const x0 = Math.min(...X), y0 = Math.min(...Y), en = Math.max(...X) - x0, boy = Math.max(...Y) - y0, pay = 0.06 * Math.max(en, boy, 1), k = (Math.max(en, boy) + 2 * pay) / 100;
  const yer = (q) => [(-q[1] - x0 + pay).toFixed(3), (-q[0] - y0 + pay).toFixed(3)], yol = (L) => `M${L.map((q) => yer(q).join(' ')).join('L')}Z`;
  const no = d.viraj.map((v) => { const [x, y] = yer(d.oneri[v.i]); return `<text x="${x}" y="${y}" dy="${(-2.4 * k).toFixed(3)}">${v.no}</text>`; }).join('');
  return `<svg class="kf-pist" viewBox="0 0 ${(en + 2 * pay).toFixed(3)} ${(boy + 2 * pay).toFixed(3)}" role="img" aria-label="Pistin üstten görünüşü: senin çizgin ve önerilen çizgi" style="font-size:${(4 * k).toFixed(3)}px">
    <path class="yer" fill-rule="evenodd" d="${yol(d.sol)}${yol(d.sag)}"></path><path class="sen" d="${yol(d.sen)}" stroke-width="${(0.6 * k).toFixed(3)}" stroke-dasharray="${(1.6 * k).toFixed(3)} ${(1.3 * k).toFixed(3)}"></path><path class="oneri" d="${yol(d.oneri)}" stroke-width="${(0.9 * k).toFixed(3)}"></path>${no}</svg>`;
}
