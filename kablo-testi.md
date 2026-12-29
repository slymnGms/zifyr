# Kablo testi

Kabloyu araca takmadan önce kopuk, kısa devre, ters ve yanlış pimli teli bulan küçük kutu. **Durum (23 Aralık 2026):** kutu yapılmadı; yazılım bilgisayarda bozuk kablo benzetimleriyle testte geçti ve ESP32-S3 için derlendi, gerçek kartta çalıştırılmadı.

> **Kablonun iki ucu da araçtan sökülü olacak. Pil ucu (`J_BAT`, `J_BAL`) bu kutuya hiç takılmaz.** Kutuda pil girişi yoktur, yalnız bilgisayarın USB’sinden beslenir.

![Ekran, örnek kısa devre](kablo-testi/ekran-ornek.png)

## Yapımı

[Bağlantı şeması](kablo-testi/sema.svg): 16 hat, her birinde 3,3 kΩ. Delikli kart yeter.

| Parça | Adet | Fiyat |
|---|---|---|
| ESP32-S3 kartı (Sepet 1’deki üçünden biri, geçici) | 1 | ek maliyet yok |
| 3,3 kΩ ¼ W direnç | 16 | 0,14–0,52 TL / adet [¹] |
| 1×40 erkek başlık 2,54 mm (kutu çıkışları) | 1 | 3–4 TL [¹] |
| Delikli kart (7 × 9 cm, Sepet A2’de var) | 1 | benzeri 11 TL [¹] |
| ESP32 için dişi başlık, dupont tel | 2 sıra, 32 | görülmedi |
| Kablo başlıkları, aşağıdaki 4 çift | 8 | **görülmedi** |

[¹] [Direnc.net](https://www.direnc.net/1-4w-direnc-kohm-serisi) arama özeti, 23 Aralık; sayfa açılmadı. Gördüğüm kalemler ≈ 1 USD tutuyor. 8 USD hedefi, Molex başlıkların fiyatı görülmeden doğrulanmış sayılmaz.

**Direnci atlama.** Yanlışlıkla gerilimli uç takılırsa yongayı koruyan odur: hesapta bacak akımı 12,6 V’ta < 4 mA, denge ucunda ≈ 1,3 mA. Kutu gerilim görürse hiçbir hattı sürmeden durur.

**Kutunun üstüne yaz:** “PİL TAKMA · KABLO ARAÇTAN SÖKÜLÜ”. A ve B başlıklarının 1. pimini boyayla işaretle.

### 11 fiş çeşidi, 4 başlık çifti

Kutuda sınanan 27 kabloda 10 ayrı fiş var. Hepsine adaptör yerine:

| Kuyruk (iki adet: A ve B) | Kablolar |
|---|---|
| XH 1×3 | 12 park sensörü kablosu |
| Micro-Fit 2×4 | X1, X2 |
| Nano-Fit 2×4 | X3L, X3R (anahtar çıkıntısı eğelenmiş tek çift ikisini de alır (T)) |
| Nano-Fit 1×8 | X5 |
| **16 tek pimli tel** | kalan 9 kablo: X4L/R, X7, F_L1, R_L4, F_E5, K_GPS, J_HALL, K_BEYIN |

- Kuyruk = aracın kartlarında da kullanılan başlığın yedeği + 8 tel + 2,54 mm dişi soket.
- Tek pimli tel = **o ailenin kendi başlığından sökülmüş bir pim** + tel + makaron. Dupont pimini kovana sokma: kalınlığı tutmazsa yay gevşer ve takılınca sorun çıkarır. XH pimi 0,64 mm; PH daha incedir (T), ötekiler ölçülmeli.
- XH 1×4 başlığı **bilerek yok**: pilin denge fişi (XH-4) sabit bir yere oturamasın.
- Yeni kuyruğu ilk kullanımda multimetreyle ölç. Yanlış lehimli kuyruk, aynı hatayı taşıyan kabloyu doğru gösterebilir.

### Yazılım

```bash
~/.venvs/pio/bin/pio run -d kablo-testi/kutu -t upload
```

**İş bitince o ESP32’ye bölge yazılımını geri yükle.** Bu yazılım yüklü kart araca takılırsa pinler direksiyon, gaz ve CAN hatlarını sürer.

## Kullanımı

1. Kutuyu boşken USB’ye tak (“USB” yazılı soket). Takılı kabloyla açılırsa sınama yapmaz.
2. `kablo-testi/ekran.html` dosyasını Chrome ya da Edge ile aç, **Kutuyu bağla**.
3. Kabloyu listeden seç, iki ucunu tak. Sonuç kendiliğinden gelir.
4. “Bağlantılar doğru” çıkınca **10 saniye salla**. Liste ancak bundan sonra “geçti” der.
5. Güç taşıyan tellerde ekranın altındaki 1 A ölçümünü yap.

Tarayıcısız: `pio device monitor`, sonra `sec X1`, `salla`, `liste`.

Kablonun ucu parçaya lehimlenecekse (LED şeridi, sensör; kaputun `X7` kablosu da böyle) kutuyu lehimden **önce** kullan. Takılı parça ölçümü bozar.

## Göremedikleri

- **Akım taşıma.** Kutu telden ≈ 0,1 mA geçirir. Tek damarla tutunan ya da 100 Ω’luk kötü krimp “doğru” görünür; hesaba göre ≈ 8 kΩ’un altındaki her direnç sağlam sayılır. Güç tellerini 1 A’e ayarlı bir güç kaynağıyla (pil değil) ölç; sınırlar ekranda ve basılı listede, hesaplanmış değerin iki katı (T).
- **Hangi kablo olduğu.** X1 ile X2’nin, 12 park kablosunun düzeni aynıdır. Etikete ve fiş rengine bak.
- **Kart tarafı.** Karttaki başlığın sırası yanlışsa kutu bunu bilemez.
- **Yalıtım.** Ezilmiş ama henüz değmeyen tel görünmez.
- Aynı hattı taşıyan iki tel (ör. X1’de 1 ve 5) kablo içinde birleşikse “uyarı” verir: ikisinin ayrı ayrı sağlam olduğu görülemez.

## Multimetreyle

[`elle-denetim.html`](kablo-testi/elle-denetim.html): 43 kablo, yazdırılabilir, 7 sayfa. 21 kablo **yalnız** böyle denetlenir (USB, XT60, motor fazları, servo, fanın kendi teli `X6`, lehimliler).

Pi’nin yazılımı hazır olana kadar veri için `K_USB` takılırsa 1. telinin (VBUS) kesik olduğunu ölç: iki uçta da ses gelmemeli. Eski kurulumun bütün listesi: `python3 kablo-testi/uret.py --yapi eski` (dosyaların üstüne yazar; sonra `--yapi` olmadan yeniden çalıştır). Pil uçlarında bip değil, gerilim kademesi kullanılır.

## Tablo nereden geliyor

Beklenen bağlantılar `elektrik/netlist.json`’dan üretilir, elle yazılmaz. Netlist ya da opsiyon değişince:

```bash
python3 kablo-testi/uret.py
```

Sonra kutunun yazılımını yeniden yükle; ekran eski tablolu kutunun sonucunu göstermez.

## Testler

```bash
kablo-testi/masaustu/calistir.sh
```
```bash
python3 -m unittest kablo-testi/test_kablo.py
```
```bash
node kablo-testi/masaustu/test_ekran.mjs
```

İlki her kabloda her teli koparır, her pim çiftini kısa devre eder ve yer değiştirir, fişi ters çevirir; üstüne 200.000 rastgele bozuk kablo dener. Direnç payı, kaçak, diyot, pil ve sallama ayrıca sınanır.

## Yalnız gerçek parçayla kapanacaklar

Satın alınan ESP32’nin pin yazıları · iç çekme dirençlerinin gerçek değeri · tarama hızı (sallama kaç ms’lik kopmayı yakalıyor) · başlıkların pim kalınlığı · eğelenmiş Nano-Fit başlığın üç anahtarı da alması · mV sınırları.
