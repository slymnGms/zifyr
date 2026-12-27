# Konum ve hareket

GPS, jiroskop / ivmeölçer ve teker hızının sürücüye ne kazandırdığı. **Araç henüz yapılmadı: buradaki her şey yalnız gürültülü sahte sensör verisiyle, benzetimde denendi.** Gürültü değerleri de tahmindir (`pi/konum_sim.py`).

Ekran: sürüş uygulamasında Tanılama → Arızalar → **Konum ve hareket** (`/konum`). Donanımsız denemek için `python3 pi/zifyr.py --sim --no-camera --port 8137`; Hareket sekmesinin altında devrilme, çarpma, yokuş, zayıf uydu ve kaçık direksiyon düğmeleri çıkar.

## Ne işe yarar

| Özellik | Ne yapar | Karar sınırı | Motora etkisi |
|---|---|---|---|
| Devrilme | Eğim jiroskoptan izlenir, ivmeölçerle düzelir; viraj ivmesi çıkarılır | 60° üstü 0,25 sn → 35° altı 1 sn | **Keser.** Araç düzelip gaz kolu bırakılınca açılır |
| Çarpma | 80 ms içindeki yatay hız değişimi | ≥ 1,1 m/sn ve tepe ≥ 2 g | ≥ 1,4 m/sn ise **gazı keser**, fren çalışır. En az 0,8 sn sonra kol bırakılınca açılır |
| Patinaj | Teker hızı ile gövde hızı farkı | 0,8 m/sn ya da %30, 0,15 sn | Yok, yalnız uyarı |
| Savrulma | Jiroskop ile direksiyondan beklenen dönüş farkı | 60 °/sn + %35, 0,15 sn, 1 m/sn üstü | Yok, yalnız uyarı |
| Yokuş, yan eğim | Uyarı | 20° (16’da biter), 25° (20’de biter) | Yok |
| g göstergesi | Anlık ve en yüksek g | 1,5 g üstü darbe sayılır, rekora girmez | Yok |
| Düz gitme desteği | Araç kendiliğinden dönerse ters yöne küçük direksiyon | **Varsayılan kapalı.** En çok %12, kodda aşılamayan tavan %20; yalnız ileri | Yok |
| Kendi ayarlanan direksiyon | Düz giderken tekerin orta kaçıklığını öğrenir | **Varsayılan kapalı.** En çok 1,9°, kodda aşılamayan tavan 2,4° | Yok, yalnız direksiyon |
| Otomatik dörtlü | Çarpma, devrilme ya da sürerken kopmada dört köşe amber yanıp söner | Dakikada 90; “Söndür” denene kadar | Yok |
| Yokuşta kayma | Durmuş araç gaz verilmeden yürürse “tekere takoz koy” der | Eğim > 4° ve teker dönüyor | Yok. **Aracı tutmaz**, aşağıya bak |
| Park alarmı | Araç kapalı ya da kilitliyken oynatılırsa öter | **Varsayılan kapalı.** 8° / 0,4 sn, 15 °/sn / 0,3 sn ya da teker dönmesi | Yok |
| Konum | GPS + jiroskop + teker; belirsizlik dairesi | Daire 8 m’yi geçerse ya da uydu < 5 / HDOP > 4 ise nokta çizilmez | Yok |
| Başlangıca yön | Ok, uzaklık, ± hata | Uzaklık hatadan küçükse ok yerine “Yakınında” | Yok, **araç kendi gitmez** |
| Sürüş sınırı | Başlangıç çevresinde 25 / 50 / 100 m daire | **Varsayılan kapalı.** %80’de uyarı, dışarıda 1 sn | Gazı 1,5 sn’de Hız 1 sınırına (%15) indirir, durdurmaz |
| Sürüş geçmişi | Son 30 sürüş: iz, yol, süre, hız, olaylar | 10 m’den kısa sürüş kaydedilmez | Yok |

Kurallar:

- Yardım gazı yalnız **azaltır**; işaretini değiştiremez, artıramaz (rastgele 5000 durumla sınandı). STOP ve Kapat’a dokunmaz.
- Yardım kodu hata verirse kendini kapatır ve ekrana yazar, sürüş sürer. O sırada motor kesikse yeniden başlatılana kadar kesik kalır.
- Eğim sensörü susarsa devrilme koruması olmadığı `/konum` ekranında yazar.
- Park alarmı yalnız `/konum` ekranı açık bir telefonda öter; araçta siren yoktur.
- Tanılama ekranındaki “Yana yatma” eski süzgeçten gelir ve uzun virajda fazla gösterir. Kararlar yeni süzgeci kullanır.

## Yokuş tutucu: kurulmadı, çünkü bu motor sürücüsü dururken tutamaz

- **Neden:** Seçilen Hobbywing QuicRun WP 8BL150 G2 sensörlü motoru bile [yalnız sensörsüz sürer](https://www.hobbywing.com/en/products/quicrun-wp-8bl150-g2285). Rotorun yerini dönerken oluşan gerilimden bilir; dururken bilmez, o yüzden belli bir yerde tutamaz.
- **Sürükleme freni tutmaz, yavaşlatır.** Fren akımını dönen motorun kendi gerilimi doğurur ve bu gerilim [hızla orantılıdır](https://roboteq.freshdesk.com/support/solutions/articles/70000648025-calculating-the-motor-s-short-circuit-current): hız sıfırsa fren de sıfırdır.
- **Hesap (T):** 5,7 kg, 13 dişli pinyon, tam sürükleme freni, 12–30 mΩ sargı + sürücü direnci (varsayım). Araç 10°’de saniyede ≈ 7–18 cm, 20°’de ≈ 15–38 cm kayar. Hafif eğimde dişli sürtünmesi zaten tutabilir; araçta ölçülecek.
- **Küçük ileri gazla tutmak yapılmadı.** Sensörsüz sürücü dururken kalkış darbeleri verir: araç titrer ya da fırlar, akım duran motorun aynı sargısından geçip ısıtır. STOP motoru kestiği an araç yine kayar, yani güvenlik de sağlamaz.
- **Eksi sinyalle fren de yapılmadı.** Aynı fizik geçerli; ayrıca sürücü duran araçta eksi sinyali geri vites sayabilir.
- **Gerçekten isteniyorsa donanım gerekir:** sensörlü motor ile tutma özellikli paletli / kaya aracı sürücüsü ya da servolu disk fren. Bazı üreticiler tutma özelliğinin [motoru ve sürücüyü ek ısıttığını](https://www.manualslib.com/manual/401725/Novak-Goat-2s.html) da yazar. Şimdilik takoz.
- **Okunamayan:** G2 kılavuzunun ayar tablosunu birinci elden göremedim. Sürükleme freni kademeleri ve sinyal kaybı davranışı kutudaki kılavuzdan doğrulanacak.

## Kendi ayarlanan direksiyon

- Jiroskopun gördüğü dönüş ile servoya giden komut karşılaştırılır. Sürücü direksiyonu tutarak düz gidiyorsa da doğru öğrenir.
- **Öğrenmediği anlar:** 1 m/sn altı ve 6 m/sn üstü, geri vites, viraj, kol oynarken, hızlanma ve fren, yan eğim > 3°, yokuş > 6°, patinaj, savrulma, STOP, bakım / servis modu; jiroskop sıfırı 5 sn dururken oturmadan da başlamaz.
- Saniyede en çok 0,1° değişir. Benzetimde 1,2°’lik kaçıklığın %80’i 30 saniyede, neredeyse tamamı 2 dakikada bulundu; kaçıklık yokken karışık sürüşte 0,3°’den az oynadı.
- **Bakımdaki elle orta ayarı üstündür.** Ona yazmaz, ayrı bir pay ekler. Servis modunda pay uygulanmaz; elle ayar değişirse sıfırlanır.
- Kapatınca araç elle yapılan ayara yumuşakça döner. “Öğrenileni sıfırla” geri alınabilir. Sınıra gelirse ekran bakımdan ayar ister.
- Kayıt: `~/.config/zifyr/direksiyon-orta.json`. Benzetim bu dosyayı ne okur ne yazar.

## Otomatik dörtlü

- V bandının dış uçları ve stop bandının köşeleri yanar. Işık düzeninin var olan **acil** yolunu kullanır: fren, geri vites ve kilit ışığı ortada görünmeye devam eder. Işıklar tamamen kapatıldıysa dörtlü de yanmaz.
- **Söndüren üç şey:** sürüş ya da Konum ekranındaki “Söndür”, STOP kilidini açmak, aracı kapatmak. Yeniden bağlanmak tek başına söndürmez. Araç hâlâ devrikse ya da gaz bırakılmadıysa ekran nedenini söyler.
- **Kopma**, araç son 3 saniyede hareket ettiyse sayılır; dururken ekranı kapatmak dörtlü yakmaz. Oyun kolu susunca (kopmadan) yalnız gaz kesilir, dörtlü yanmaz.
- Pi’nin kendisi durursa dörtlü yanmaz; kartlar kendi güvenli ışık desenine geçer (önde amber 1 Hz, arkada kırmızı).

## GPS hatası bu araçta ne demek

Seçilen GPS açık havada tipik olarak **birkaç metre** şaşar. Araç 0,58 m boyunda ve 0,33 m eninde: hata, aracın 5–10 katı. Yani:

- Kaldırımda mı yolda mı olduğunu, hangi şeritten gittiğini **bilemez**. Otomatik sürüş ve “başlangıca kendi dönsün” bu yüzden yok.
- Ok seni başlangıcın birkaç metre yakınına getirir, gerisini gözle bulursun.
- Sınır bir güvenlik duvarı değildir. Yola, suya ya da merdivene yakın sürüyorsan sınıra güvenme; dairenin kenarı metrelerce kayar.
- Birleştirme izi **düzgünleştirir**, ama GPS’in dakikalarca aynı yöne kayan hatasını düzeltemez. Bu yüzden daire ± 4 m’nin altına ancak çok iyi uyduda iner.
- Bina yanında, ağaç altında ve kapalı otoparkta daire büyür. Uydu kesilince araç yerini bir süre teker ve jiroskopla sürdürür; daire 20 m’yi geçince “Konum kayıp” yazar.

## Harita ve gizlilik

Varsayılan harita arka plansızdır: iz, başlangıç, sınır ve ölçek. İnternet gerekmez.

**İsteğe bağlı çevrimdışı harita.** `pi/harita/alan.geojson` varsa yollar, binalar ve su izin altına çizilir, köşede “© OpenStreetMap katkıcıları” görünür. Dosya indirilmedi; gerçek OSM dosyasıyla da denenmedi, yalnız elle yazılmış küçük bir örnekle denendi. Öneri: sürüş yaptığın yerin yaklaşık 1 km²’si, GeoJSON olarak **1–3 MB (tahmin)**; openstreetmap.org → Dışa Aktar, sonra GeoJSON’a çevir. Sınır 8 MB. Dosya evinin çevresini gösterebilir, bu yüzden depoya girmez (`.gitignore`).

Karo (hazır harita resmi) kullanılmadı: [OSM karo kuralları](https://operations.osmfoundation.org/policies/tiles/) toplu ve çevrimdışı indirmeyi yasaklar. Veri kullanımı serbesttir, atıf ister ([lisans](https://www.openstreetmap.org/copyright)).

Konum araçtan çıkmaz: sayfanın dışarı bağlanması tarayıcı düzeyinde yasak (CSP), izler `~/.config/zifyr/surusler` içinde yalnız araç kullanıcısının okuyabileceği dosyalardadır ve ekrandan silinir. Aynı ağda sayfayı açabilen herkes konumu ve geçmişi görür; bunu misafir girişi işi sınırlamalı.

## Olay arayüzü

Tek kaynak `pi/olaylar.py`; alanlar ve şiddetin anlamı dosyanın başında.

```python
from olaylar import OLAYLAR
OLAYLAR.abone(fn)   # fn({"sira", "ad", "evre", "t", "saat", "siddet", "ek"})
```

`ad`: `carpma`, `devrilme`, `patinaj`, `savrulma`, `dik_yokus`, `yan_egim`, `kurcalama`, `yokusta_kayma`, `sinir_uyari`, `sinir_asildi`. `evre`: `an`, `basladi`, `bitti`. `siddet`: 0–1.

## Dosyalar ve testler

| Dosya | İçerik |
|---|---|
| `pi/hareket.py` | Eğim süzgeci, bütün hareket kararları, düz gitme, park alarmı |
| `pi/direksiyon_orta.py` | Kendi ayarlanan direksiyon |
| `pi/dortlu.py`, `pi/static/dortlu.js` | Otomatik dörtlü ve “Söndür” şeridi |
| `pi/konum.py` | Konum birleştirme, başlangıca yön, sınır, geçmiş |
| `pi/surucu_yardim.py` | `Pilot` bağlantısı ve `/konum` uçları |
| `pi/konum_sim.py` | Gürültülü sahte sensörler |
| `pi/static/konum.*` | Ekran |

Ayarlar `config.json` içinde `"hareket"`, `"konum"` ve `"direksiyon_orta"` bölümleridir; yazılmayan değer modülün başındaki `VARSAYILAN`’dan gelir.

```bash
cd pi && python3 -m unittest tests.test_hareket tests.test_konum tests.test_yardim_ek
```

Web uçlarının testi `aiohttp` ister, yoksa atlanır.

## Yalnız gerçek araçla ayarlanacaklar

1. **IMU yönü:** X burna, Y sola, Z yukarı. Ters takılırsa araç kendini devrik sanır ve motoru keser. İlk iş: elle yana yatır, ekrandaki yönü doğrula.
2. **Titreşim:** benzetimde 0,25 g kabul edildi. 0,5 g’de motor kesilmedi, ama seyrek yanlış “çarpma” kaydı çıkabiliyor. Gerçek değeri ölçüp `carpma` eşiklerini ona göre ayarla.
3. **Çarpma ölçeği:** IMU ± 4 g’de doyar, sert çarpmanın şiddeti olduğundan küçük görünür. Kart yazılımında ± 8 g denenebilir; Pi’deki çarpanlar da aynı anda değişmeli.
4. **Devrilme açısı:** modelden ağırlık merkezi yerden ≈ 58 mm (T), yana devrilme hesabı ≈ 66°. Yazılımdaki 60° bunun altında kaldığı için değişmedi. Tartınca doğrula ([Ağırlık](#ağırlık)).
5. **Beklenen dönüş:** 24° direksiyon, servo gecikmesi ve lastik tutuşu ölçülmedi. Savrulma eşiği ve düz gitme kazancı bunlara bağlı. Desteği ilk kez Hız 1’de, geniş alanda aç.
6. **GPS:** gerçek yonga, uydu sayısı ve gövde içindeki çekim. Bilinen bir noktada 10 dakika bekletip dairenin gerçek yeri içerdiğine bak.
7. **Teker hızı:** teker turunda 6,6 darbe (orta diferansiyelde 2 mıknatıs); gaz kesikken 0,12 m/sn’nin altını göremez. Patinaj ve park alarmının teker koşulu yavaş harekette geç kalır.
8. **Eski USB sensör kutusu:** saniyede 20 örnek verir, x ve y jiroskopunu yollamaz. Devrilme geç, çarpma güvenilmez algılanır; esas yol ANA KART’tır.
9. **Kendi ayarlanan direksiyon:** servo boşluğu, önden kayma payı ve IMU’nun yatay takılması benzetimde yok. İlk kez Hız 1’de düz zeminde aç; önce elle orta ayarını yap.
10. **Yokuşta kayma:** darbeler 4,7 cm arayla geldiği için uyarı araç ≈ 5–10 cm (hesap) kaydıktan sonra gelir. Hangi eğimde kaydığını ölç.
11. **Dörtlü:** köşe piksellerinin gün ışığında görünürlüğü.

## Ağırlık

Araç yapılmadı; sayılar modelden hesaplandı (T). Satın alınan parçaların ağırlığı tek tabloda: `blender/v3/tools/kutle.py`.

| | Hesap (T) |
|---|---|
| Toplam | ≈ 5,7 kg (önceki tahmin 5,2 kg) |
| Sol / sağ | % 51 / 49 |
| Ön / arka | % 49 / 51 |
| Ağırlık merkezi | ortadan ≈ 3 mm sola, yerden ≈ 58 mm |

Denge için ağırlık eklemek gerekmez.

**Gerçek araçta ölç:** dört eş mutfak terazisini (her biri ≥ 3 kg) düz zeminde birer tekerin altına koy, pil takılı ve direksiyon düz olsun, dört sayıyı yaz. Toplamı ağırlıktır; sol iki tekerin payı sol / sağ, ön iki tekerin payı ön / arka dengesidir. Yükseklik için aracı yan yatır: kendiliğinden devrildiği açı α ise yükseklik = 133 mm / tan α. Araç kapalıyken, iki kişiyle.

## Denenip vazgeçilenler

**Yazıp ölçtüklerim**

- **Ham ivmeölçerden eğim:** 1 g’lik virajda düz araca 45° der. Viraj ivmesi çıkarılıyor.
- **Çarpma için yavaş bileşeni süzmek:** sert slalomda sağdan sola geçişi çarpma sandı. Yerine jiroskop ve tekerin açıkladığı ivme çıkarılıyor.
- **Sabit kazançlı düz gitme:** 3 m/sn’de sapmanın yalnız %22’sini giderdi, hız arttıkça salınım payı azalıyordu. Kazanç artık hıza bölünüyor.
- **Süzgecin kendi verdiği belirsizlik (2 m tabanla):** gerçek yer dairenin içinde yalnız %59 kalıyordu. Taban 4 m olunca %95’i geçti.

**Hesapla elenenler**

- **Yokuş tutucu:** yukarıda ayrı bölümde.
- **GPS’le otomatik sürüş ya da eve dönüş:** yukarıdaki hata yüzünden tehlikeli.
- **Çekiş kontrolü (patinajda gaz kısma):** teker turunda 6,6 darbeyle hâlâ kaba. Sensör gerçek araçta ölçülünce yeniden düşünülür.
- **Sınırda durdurmak:** araç yolun ortasında kalabilir, geri de dönemez.
- **Konumu ivmeden hesaplamak:** 0,01 g sıfır hatası 10 sn’de 5 m eder.
- **Pusula eklemek:** motor ve akım kabloları yanında güvenilmez. Yön, 1 m/sn üstünde GPS rotasından geliyor.
- **Çokgen sınır çizmek:** metrelik hatada daireden daha doğru değil, telefonda çizmesi zor.
