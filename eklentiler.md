# Sonradan eklenebilecekler

İlk araç ucuz ve basit tutulur: tek servo direksiyondadır, kapaklar elle açılır. Buradakilerin hiçbiri ilk sürüş için gerekmez. Fiyatlar tahmindir (USD, 2026 sonu) ve araç toplamına girmez.

## Yeri hazır olanlar

Parçayı tak, `pi/araclar/zifyr.json` içindeki anahtarı `true` yap. Kart yazılımı yeniden yüklenmez.

| Anahtar | Parça | ≈ $ | Ne zaman | Takılana kadar |
|---|---|---|---|---|
| `ses` | Hoparlör + amfi modülü | 5 | İlk sürüşlerden sonra, en kolayı | Araç sessiz ([ne eklenir](arac-sesi.md)) |
| `kapak_algi` | 5 kapak algılayıcısı + mıknatıs | 5 | Gövde bitince | Açık kapağı yazılım görmez |
| `su` | 2 su pedi + kablo | 3 | Islak zeminden önce | Islak zeminde sürme |
| `sht40` | 2 sıcaklık/nem sensörü | 8 | Yazın uzun sürüşten önce | Pil ve kart sıcaklığı yine ölçülür |
| `yuzgec_servo` | 2 yüzgeç servosu | 8 | Araç sorunsuz sürülünce | Yüzgeçler park açısında sabit |
| `hava_freni` | Hava freni servosu + kol | 10 | Yüzgeçlerle birlikte | Panel kapalı, vidalı |
| `sarj_kapak_servo` | Şarj kapağı servosu | 3 | Yüzgeçlerle birlikte | Kapak elle açılır |
| `kalkan` | Burun kalkanı: servo + kızak | 6 | En son; ön modül sökülür | Kalkan yok, kulağı hazır |

Yüzgeç, hava freni ve şarj kapağı servolarından ilki takılırken arka karta bir kez 6 V besleme eklenir (≈ 5 $). Hepsi birlikte ≈ 53 $.

Yeri, kablosu ve yazılımı hazır dört ek daha var. Takma ve ayar adımları kendi sayfalarında:

- **Kodlu atış (düello):** burundaki IR tabancası her araca özel kodla ateş eder; isabeti ön ve arka kamera camının arkasındaki iki kızılötesi alıcı okur (2 × TSOP38238, ≈ 4 $). Modelde ve kablo listesinde yerleri var, parçalar alınmadı. Takınca karta `zone_f_oyun` ve `zone_r_oyun` yazılımı yüklenir, `"kapisma": {"ir_alici": true}` yapılır. Alıcısız araç hedef kutusuna ateş edebilir, ama vurulduğunu bilmez. Oyun gazı yalnız kısar. Yazılım bilgisayarda sınandı, gerçek donanımda denenmedi ([kurallar ve kutular](kapisma.md)).
- **Yan kameralar:** iki yan ayna olur (`opsiyon.yan_kamera`, ≈ 73 $, [ayrıntı](dikiz-ayna.md)).
- **FPV kaputu:** ön kaputun yerine geçer, içindeki kamera koltuk görüntüsü olur (`opsiyon.fpv_kaput`). Bugünkü kodu Pi’nin boş şerit kamera girişini kullanır; bütün kameralar USB’ye geçtiği için USB’li kameraya çevrilecek. Yan aynalar çalışmayı sürdürür. Kamera susarsa koltuk ön kameraya döner; görüntü donarsa araç önce gazı keser. Yalnız benzetimde denendi ([modül](fpv.md#kaput-modülü-koltuk-kamerası)).
- **Zemin sensörleri:** masa kenarını ve basamağı görür (`opsiyon.dusme`, ≈ 16 $, [ayrıntı](dusme-algilama.md)).

Başka bir modül için boş yer: katın sağ şeridinde 24,5 × 84 × 14 mm, 100 g’a kadar ([ölçüler ve besleme](elektrik/kartlar.md)). Hoparlör takılırsa bu yerin ortasını kullanır.

## Sonraki sürümlere bırakılanlar

Modelde yeri ayrılmadı; istenirse yeniden tasarlanır.

- **LiDAR:** odanın haritasını çıkarır, park sensörünün göremediği uzaklığı görür.
- **Yan lazer mesafe sensörleri:** yan park sensörleri yeterli olduğu için ertelendi.

## Vazgeçilenler

Drone, projektör, taret, köpük dart atıcı, açılan tavan kapağı, vinç ve duman çıkarıldı: karmaşık ya da ağırlar, sürüşe katkıları az. Ayrıntılı ilk araştırma git geçmişindedir.
