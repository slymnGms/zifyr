# Sesli uyarılar, Siri, belgede arama ve ağda bulma

Yedi küçük özellik. Hepsi **benzetimde** denendi, araç henüz kurulmadı. Hiçbiri internete çıkmaz, model ya da paket indirmez, aracı yürütmez.

## Sesli uyarılar

Bu sesler telefondan çıkar. Aracın kendi hoparlörü için: [arac-sesi.md](arac-sesi.md).

Telefon kendi sesiyle kısa cümleler okur: önde ya da arkada engel, pil azaldı, bağlantı zayıf ya da koptu. Panelde **Daha fazla → Ayarlar → Ekran ve ses**, iPhone’da **Ayarlar** içinden açılıp kapanır. Yalnız araç sürülürken konuşur.

- Güvenlik uyarısı öbür sözü keser. Aynı uyarı, durum düzelmeden yeniden okunmaz.
- Uyarı okunurken ekranda **Sesi kapat** çıkar.
- Engel eşiği hıza göre büyür: en az 0,5 m, hızın 1,2 saniyelik yolu. Bu sayı **tahmindir**, gerçek araçta ayarlanacak.
- Garaj modu açılınca “Garaj modu” der. Mod sürerken gözün duvarlarını engel diye okumaz; bir engel, kesilen izin ya da arıza yüzünden durursa “Garaj modu durdu” der.
- Kurallar tek dosyadadır (`pi/static/surus-ses-kural.js`); panel ve iPhone aynı dosyayı çalıştırır.

## Yarış mühendisi

Tur bitince tur süresini, en iyi tura farkı ve kalan tur tahminini okur. Ayrı düğmeyle açılır. Cümleler kuralla kurulur, yapay zekâ yoktur. Kalan tur 30’dan çoksa söylenmez.

## Viraj koçu

Tur sayacı açıkken viraj çıkışında tek öneri söyler, virajın içinde susar. Üçüncü anahtardır, kapalı başlar. Güvenlik uyarısı onu da keser: [`saglik-gecmisi.md`](saglik-gecmisi.md) § 8.

## Siri ve kestirmeler

iPhone’daki Kestirmeler uygulamasında üç hazır düğme durur. Zifyr uygulaması açılmadan çalışırlar, eylem düğmesine de atanabilirler.

| Kestirme | Ne yapar | Kilitli telefonda |
|---|---|---|
| Pil durumu | Yüzdeyi ve kalan süreyi söyler | çalışır |
| Nöbeti aç | Duran aracı nöbete geçirir | çalışır |
| Aracı bul | Duran aracın ışıklarını yakar | önce kilit açılır |

Sınır araçtadır (`pi/kisayol.py`): sürmek, START, kilit açmak ve nöbeti **kapatmak** listede yoktur, istek gelse de reddedilir. Yalnız sahibin eşleşmiş telefonu girer. Siri’nin Türkçe sözleri tanıyıp tanımadığı denenmedi; düğmeler dilden bağımsız çalışır.

## Belgede arama

**Tanılama → Arızalar → Belgede ara.** Soru ya da arıza kodu yazılır (“U-037 ne demek”, “pili nasıl çıkarırım”); aracın kendi belgesindeki bölüm, adıyla birlikte aynen gelir.

- Metin üretmez. Yeterince eşleşen bölüm yoksa “Bilmiyorum” der.
- Güç ve pil sorularında `ilk-acilis.md` içindeki güvenlik uyarıları en üstte aynen durur; uygulama kendi öğüdünü eklemez.
- Arıza kodunun adı aracın kod tablosundan, adımlar Tanılama’daki çözüm ekranının dosyasından gelir.
- Fiyat, alışveriş, günlük not ve eski düzen belgeleri aranmaz (`pi/tools/belge_uret.py` → `DISI`).
- Belgeler Türkçedir; İngilizce ekranda da Türkçe sorulur.

Belge değişince arama dosyası yeniden üretilir: `cd pi && python3 -B tools/belge_uret.py`

## Ağda bulma

Araç kendini aynı Wi-Fi’de adıyla tanıtır (`pi/duyuru.py`, `_zifyr._tcp`). iPhone uygulaması onu hem ilk bağlantı ekranında hem “Zifyr’e ulaşılamıyor” ekranında listeler. Adres ya da ad değişirse duyuru en geç 10 saniyede yenilenir.

Duyuruda yalnız ad ve adres vardır, güven vermez: bağlanmak yine eşleştirme kodu ister. Kapatmak için `config.json` → `"duyuru": {"acik": false}`. Https açıksa duyuru yapılmaz, çünkü uygulama http ile bağlanır.

## İlk sürüş hatırlatması

START’a ilk basışta bir kez çıkar: kapalı alan ya da boş otopark en kolayı, trafiğe açık yolda sürme, kalabalıkta yavaşla, kimseyi izinsiz çekme. Hukuki bilgi değildir. STOP’un önüne geçmez. Zifyr Yarış’ta ve demoda çıkmaz.

## Yalnız gerçek araçla kapanacaklar

- Rüzgârda ve motor sesinde uyarının duyulup duyulmadığı, engel eşiğinin yeri
- Raspberry Pi’de `avahi-publish-service` ile duyuru (Mac’te `dns-sd` ile denendi)
- Gerçek iPhone’da Siri’nin Türkçe sözleri, kilitli ekran ve eylem düğmesi
