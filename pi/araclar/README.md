# Araç profilleri

Her araç bir dosyadır: `araclar/<ad>.json`. Yazılım aynıdır, aracı ayıran her şey burada yazar. Hangi aracın kullanılacağını `../config.json` içindeki `"arac"` seçer; tek seferlik denemek için `--arac <ad>`.

| Dosya | Araç |
|---|---|
| `zifyr.json` | Kendi aracımız, tam donanımlı |
| `ornek-kamera.json` | Örnek: bir ESP32 kartı, bir ön kamera, sensör yok |
| `ornek-beyin.json` | `ornek-kamera` ile aynı araç, ESP32 [beyin kartında](../bolge/beyin-bagi.md): USB kablosu yok (`"can": {"hat": "uart"}`) |
| `ornek-serit.json` | Zifyr’in aynısı, ANA KART [Pi şeridinde](../bolge/beyin-bagi.md): USB kablosu yok. Kalıcı kullanımda `zifyr.json`’a tek satır eklenir |
| `ornek-goz.json` | Örnek: yalnız kamera, motora hiç komut gitmez |
| `mn-78.json` | MN-78, 1:12, yalnız kamera ([Göz denemesi](../../goz-denemesi.md)). Ölçüler satıcıdan ya da tahmin, araç alınmadı |

Örnekler benzetimde açıldı, gerçek araçta denenmedi. İçlerindeki ölçüler örnektir.

## Araç kurulumu ekranı

Yeni aracın en kolay yolu: **Bakım → Ayarlar → Araç kurulumu**. Yalnız araç sahibine açıktır, yarım bırakılınca kaldığı yerden sürer. Benzetimde sınandı, gerçek araçta denenmedi.

1. Ad, tür (kamera ve sürüş / yalnız kamera) ve ölçek. Dosyayı sunucu açar; var olan bir aracın üstüne yazmaz.
2. Takılı parçalar ve bunların açtığı özellikler.
3. Ölçüler. Sonra yeni araca geçilir: sunucu servisle çalışıyorsa kendisi yeniden açılır, elle başlatıldıysa sayfa yeniden başlatmanı ister.
4. Direksiyon, gaz yönü ve durma sınamaları: tekerler havada, düğme basılı tutuldukça. Yalnız kameralı araçta bu bölüm yoktur.

Bu ekranla açılan profilde `kurulum` bölümü vardır. Bütün sınamalar geçene kadar araç sürülmez; direksiyon, yön, ESC ya da kart ayarı değişince ilgili sınama yeniden istenir. Benzetimde geçen sınama gerçek aracı açmaz. **Bölümü elle değiştirme ya da silme:** bölümü olmayan profil bu kilide hiç girmez.

| Sınama | Kez | Sistem neyi görür | Motorun durduğunu kim söyler |
|---|---|---|---|
| STOP | 1 | STOP’un geldiğini | teker hızı sensörü, yoksa sen |
| Telefon bağlantısı | 1 | telefonun sustuğunu | teker hızı sensörü, yoksa sen |
| `RST` ve USB kablosu | 2 + 2 | kartın sustuğunu; ikisini birbirinden ayıramaz | sen |
| ESC sinyal teli | 2 | göremez | teker hızı sensörü, yoksa sen |

Kayıtta ikisi ayrı yazar: `sistem` ve `motor` (`olculdu` ya da `onay`).

**İlk deneme kipiyle ilişkisi:** kurulum her yeni araçta bir kez geçilen kapıdır; `ilk_deneme` ise ilk yer sürüşlerinde gazı kısan ayardır. Kurulum o sınırı da sensörsüz araçtaki %12’yi de yükseltmez.

## Elle araç eklemek

1. Aracına en yakın örneği kopyala: `cp ornek-kamera.json araba-1.json`. Ad küçük harf (a-z), rakam ve tireden oluşur.
2. `kimlik` ve `geometry` bölümünü kendi aracında ölçerek doldur. Uzunluklar metredir ve arka akstan ölçülür.
3. `donanim` bölümüne yalnız gerçekten takılı olanı yaz.
4. `../config.json` içinde `"arac": "araba-1"` yap.
5. Önce bilgisayarda dene: `python3 zifyr.py --sim --arac araba-1`. Dosyada yanlış varsa sunucu açılmaz ve nedenini yazar.
6. Araçta tekerler havadayken direksiyonu ortala: `python3 zifyr.py --olc direksiyon`. Sonra [ilk açılış](../../ilk-acilis.md) sırasını izle; durma sınamaları her araçta yeniden yapılır.

## `donanim`

| Alan | Değer |
|---|---|
| `kartlar` | Takılı ESP32 kartları: `F` ön, `M` ana, `R` arka. Sürüş için `M` şarttır |
| `kamera` | `on`, `arka`: true / false |
| `teker_hizi`, `imu`, `gps`, `pil_olcumu`, `sarj` | true / false |
| `isik` | `far`, `fren`, `sinyal`, `geri`; üç kartlı araçta ayrıca `serit`. Lamba yoksa `[]` |

Mesafe sensörleri `sonars` listesindedir, `[]` sensör yok demektir.

## Lambalar

Tek kartlı araçta (`kartlar: ["M"]`) her lamba bir pine, **arada sürücü devresiyle** bağlanır. Devre, parçalar ve ölçme sırası: [sade ışık çıkışı](../bolge/sade-isik.md). Gerçek kartta denenmedi.

```json
"donanim": { "isik": ["far", "fren", "sinyal"] },
"isik_cikis": { "far": { "pin": 9 }, "fren": { "pwm": false } }
```

- `isik` yeterlidir. `isik_cikis` yalnız hazır pin ya da kısma ayarı değişecekse yazılır. Adlar: `far`, `fren`, `sinyal_sol`, `sinyal_sag`, `geri`.
- `pin`: 7, 8, 9, 10, 11, 13, 16 ya da 21. `pwm: false`: lamba yalnız açılıp kapanır (röle ya da kısılınca titreyen lamba).
- Karta `zone_m_tek` yazılımı yüklenir (beyin kartına `zone_m_beyin`). Başka yazılımda `U-038` çıkar, lambalar yanmaz, araç sürülür.
- **Lamba ile mesafe sensörü tek kartta birlikte yazılmaz**: aynı pinleri kullanırlar.
- Yazılmayan lambanın düğmesi panelde çıkmaz.

## Kurallar

- **Yazılan parça susarsa arızadır.** Uyarı çıkar ve sürüş bugünkü gibi kilitlenir. Yazılmayan parça uyarı üretmez, ona bağlı özellik kapalı kalır.
- **Ön mesafe sensörü ya da teker hızı yoksa** gaz ileri ve geride en çok %12’dir (ayarla en fazla %15), turbo kapalıdır. Panelden yükseltilemez.
- **Arka mesafe sensörü yoksa** aynı sınır geri viteste geçerlidir.
- **`"drive": "yok"`** olan araçta motora hiçbir komut üretilmez.
- Pil ölçümü yoksa pil kilidi de yoktur: pili kendin takip et.
- Zifyr dışındaki profilde yazılmayan zorunlu değer Zifyr’den alınmaz; sunucu eksiği söyler.

## Ölçülen değerler

`--olc` ve `--yaz` ölçtüğünü seçili aracın dosyasına yazar, önce yedeğini alır. `config.json` içinde eski düzenden kalan araç bölümleri varsa oraya yazar, çünkü `config.json` profilin üstüne geçer. Bu eski bölümler yalnız Zifyr ile çalışır; başka araç seçince sunucu onları taşımanı ya da silmeni ister.

Zifyr dışındaki aracın öğrendikleri ve bakım kayıtları `veri/arac-<ad>` klasöründe ayrı durur.
