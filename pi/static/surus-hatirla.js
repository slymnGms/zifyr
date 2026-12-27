/* Zifyr: ilk sürüşten önce bir kez çıkan kısa hatırlatma (nerede sürülür). Bu telefonda bir kez gösterilir; hukuki bilgi değildir.
   Yalnız START'ta sorulur: araç zaten kilitlidir, STOP'un önüne geçmez. iPhone karşılığı IlkSurus.swift. */
const AD = 'zifyr-ilk-surus';
let goruldu = (() => { try { return !!localStorage.getItem(AD); } catch { return false; } })();

/* Kart açıldıysa true döner; "Anladım"dan sonra devam() çalışır. ekran: KorumaEkrani */
export function hatirlat(ekran, devam) {
  if (goruldu || ekran.oncelik) return false;              // unutma uyarısı ekrandaysa START beklemez, kart sonraki sefere kalır
  ekran.sor({ baslik: 'Nerede süreceksin?', yazi: 'En kolayı kapalı bir alan ya da boş bir otopark. Trafiğe açık yolda sürme, kalabalıkta yavaşla, kimseyi izni olmadan çekme.', dugme: 'Anladım, sür', ikinci: 'Şimdi değil',
    dip: 'Kısa bir hatırlatmadır, hukuki bilgi değildir. Onaylayınca bir daha çıkmaz.',
    tap: () => { goruldu = true; try { localStorage.setItem(AD, '1'); } catch { /* bu oturumda bir daha çıkmaz */ } devam(); } });
  return true;
}
