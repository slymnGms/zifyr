# Sonradan eklenebilecekler

İlk araç ucuz ve basit tutulur: tek servo direksiyondadır, kapaklar elle açılır. Buradakilerin hiçbiri ilk sürüş için gerekmez. Fiyatlar tahmindir (USD, 2026 sonu) ve araç toplamına girmez.

## Yeri hazır olanlar

Parçayı tak, `pi/config.json` içindeki anahtarı `true` yap. Kart yazılımı yeniden yüklenmez.

| Anahtar | Parça | ≈ $ | Ne zaman | Takılana kadar |
|---|---|---|---|---|
| `ses` | Hoparlör + amfi modülü | 5 | İlk sürüşlerden sonra, en kolayı | Araç sessiz |
| `kapak_algi` | 5 kapak algılayıcısı + mıknatıs | 5 | Gövde bitince | Açık kapağı yazılım görmez |
| `su` | 2 su pedi + kablo | 3 | Islak zeminden önce | Islak zeminde sürme |
| `sht40` | 2 sıcaklık/nem sensörü | 8 | Yazın uzun sürüşten önce | Pil ve kart sıcaklığı yine ölçülür |
| `yuzgec_servo` | 2 yüzgeç servosu | 8 | Araç sorunsuz sürülünce | Yüzgeçler park açısında sabit |
| `hava_freni` | Hava freni servosu + kol | 10 | Yüzgeçlerle birlikte | Panel kapalı, vidalı |
| `sarj_kapak_servo` | Şarj kapağı servosu | 3 | Yüzgeçlerle birlikte | Kapak elle açılır |
| `kalkan` | Burun kalkanı: servo + kızak | 6 | En son; ön modül sökülür | Kalkan yok, kulağı hazır |

Yüzgeç, hava freni ve şarj kapağı servolarından ilki takılırken arka karta bir kez 6 V besleme eklenir (≈ 5 $). Hepsi birlikte ≈ 53 $.

## Sonraki sürümlere bırakılanlar

Modelde yeri ayrılmadı; istenirse yeniden tasarlanır.

- **IR oyunu:** burunda IR tabancası ve nişan LED’i takılı, ama kodlu atış yazılımı yazılmadı ve araçta IR alıcı yok. Oyun için hedef kutuları (ESP32 + IR alıcı + LED) ve ikinci bir ekran gerekir. Fikirler: süreli devriye, iki araçla takip, ışıklar kapalı gizlilik görevi.
- **LiDAR:** odanın haritasını çıkarır, park sensörünün göremediği uzaklığı görür.
- **Yan kameralar:** park ekranında 360° görünüm.
- **Yan lazer mesafe sensörleri:** yan park sensörleri yeterli olduğu için ertelendi.

## Vazgeçilenler

Drone, projektör, taret, köpük dart atıcı, açılan tavan kapağı, vinç ve duman çıkarıldı: karmaşık ya da ağırlar, sürüşe katkıları az. Ayrıntılı ilk araştırma git geçmişindedir.
