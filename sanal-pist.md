# Kamerada sanal pist

Basılı dört levha dört kapı olur. Telefon kapıyı, yön okunu ve sanal engeli canlı görüntünün üstüne çizer; araç turu sayar.

**Yalnız benzetimde denendi.** Gerçek kamerada çizginin levhaya ne kadar oturduğu, titreme ve gecikme bilinmiyor.

## Kurulum

1. 81, 82, 83 ve 84 numaralı levhaları bas (`isaretler/kapi-1-81.pdf` … `kapi-4-84.pdf`) ve sırayla koy. Bir levha da yeter.
2. Levha kapının **sağ** direğidir. Kapı levhanın solunda 1,2 metre açıktır, yüksekliği 0,6 metredir.
3. Yarış günü → Kamerada sanal pist → "Sanal pisti aç". Tur birinci kapıda başlar.

Sıradaki kapı kırmızı ve okludur, ötekiler beyazdır. Kapı atlanırsa tur sayılmaz. Sanal engele çarparsan tura 2 saniye eklenir; engeller
kapatılabilir.

## Güvenlik

- Aracı hiç etkilemez: ne gaz ne direksiyon.
- **Sanal engel gerçeği örtmez.** Önde 1,5 metreden yakın gerçek bir şey ölçülürse sanal engel çizilmez, kapı soluklaşır.
- Çizim yalnız kesik çizgidir, içi boştur. Asistan uyarısı, frenleme yazısı ve aracın yolu çizimin üstündedir.
- Kapı yalnız levhası görülürken durur; 0,8 saniye görülmezse kalkar. Levhasız yere kapı çizilmez.

## Sınırları

- Kapıdan geçiş, levha görüşten çıktıktan sonra tekerlekten hesaplanır.
- Yalnız ön kamerada çizilir. Kamera yoksa tur yine sayılır, kapı görünmez.
- Kamera ayarı yapılmadıysa kapı levhadan kayık görünebilir (bkz. [`isaretle-surus.md`](isaretle-surus.md)).

Kod: `pi/sanal_pist.py`, çizim `pi/static/surus-yarisgunu.js` ve iPhone’da `YarisGunu.swift`. Sınama: `pi/tests/test_yaris_gunu.py`.
