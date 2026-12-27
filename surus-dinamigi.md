# Sürüş dinamiği

On dört ek özellik. Web panelinde **Araç → Sürüş karakteri → Sürüş dinamiği** altındadır; § 8–14 iPhone uygulamasında da **Araç → Sürüş dinamiği** satırındadır. Sürüşü değiştirenler kapalı başlar. İki istisna: çocuk ve misafir sürerken viraj sınırı en az Sakin’dir, takılı kit de sınırları yalnız güvenli yana çeker (§ 14). Ayar yalnız araç dururken değişir.

**Hiçbiri gerçek araçta denenmedi. Aşağıdaki sınırların hepsi hesapla seçilmiş tahmindir.**

Ortak kural: hiçbir özellik gazı artıramaz, STOP’un, kilidin ve sensör durdurmasının önüne geçemez. Yalnız § 2 fren ekleyebilir (§ 12’nin bırakma freni de odur). Direksiyona yalnız § 13 karışır, o da en çok %15. Sürücünün frenini yalnız § 11 azaltır; asistanın ve STOP’un frenine dokunamaz. Bir özellik hata verirse yalnız o kapanır, sürüş sürer. Kod: `pi/dinamik.py` ve her bölümün yanında yazan dosya. Ekran: `pi/static/surus-dinamik.js` ve `surus-kontrol.js` (§ 8–14), iPhone’da `SurusDinamigi.swift`.

| Hız güvenilir değilse (`koruma.md` § 9) | Ne olur |
|---|---|
| Viraj sınırı | Çalışmayı sürdürür: tavan ölçülen hızdan değil direksiyon açısından çıkar |
| Gazı bırakınca yavaşlama | Hemen biter, araç kendi hâlinde yuvarlanır |
| Enerji bütçesi | Harcama sürer, dolum durur |
| Sürücüye göre denge | Çalışır, hıza bakmaz |
| Slalom | Koşu geçersiz sayılır, yeni koşu başlamaz |
| Sarsıntı haritası, metre başına enerji | Ölçüm durur, uydurma nokta ya da yol yazılmaz |
| g çemberi | Yol sayılmaz, puan geri gelmez |
| Kayma puanı | Süren seri biter, yeni puan yazılmaz |
| Kalkış denemesi | Hazırlanmaz; koşu sürüyorsa iptal olur |
| Kayma kontrolü, savrulma düzeltmesi | Hemen bırakır |

## 1. Virajda hız sınırı (`viraj.py`)
Direksiyonun istediği yayda yanal ivme aşılacaksa gaz azalır. Fren yapmaz, direksiyona dokunmaz, yolu görmez. Sakin 2,5, Dengeli 4, Sert 6 m/sn². Zeminin tutuşu ölçülmüşse onun %80’i aşılmaz. Viraj ortasında tavan kademeli iner.

## 2. Gazı bırakınca yavaşlama (`birakma.py`)
Serbest, Yumuşak (+0,8 m/sn²), Tek pedal (+2 m/sn²). Fren gücü ölçülmemiş araçta açılmaz. Fren yalnız gazdan hemen sonra başlar, 0,30 m/sn altında biter ve yeniden gaz verilene kadar başlamaz: ESC duran araçta eksi sinyali geri vites sayar. Yokuşta aracı tutmaz. Menzil kazandırdığı ölçülmedi.

## 3. Madalyalı slalom (`slalom.py`)
10 numaralı işaret ilk koninin önüne, 13 numaralı işaret son koninin arkasına konur. İlk koşu ölçüttür. Sonra altın kendi en iyi süren, gümüş onun 1,05 katı, bronz 1,12 katıdır. Araç konileri görmez: devrilen her koni için düğmeye basılır, 2 saniye eklenir. Koşudan sonra da düzeltilebilir.

## 4. Enerji bütçesi (`butce.py`)
Oyundur, pille ilgisi yoktur; ekranda da böyle yazar. Tur başına 8, 15 ya da 25 saniye güçlü gaz. Bir alt hız modunun sınırını aşan gaz haktan yer, yumuşak sürüş doldurur. Hak bitince en yüksek hız bir kademe iner.

## 5. Sürücüye göre denge (`denge.py`)
Her profil için en yüksek hız (%100–%50) ve geç kalkış (0–5 sn). Yalnız tur oturumunda ya da kalkış ışığında geçerlidir, yarış başlayınca donar ve sürüş ekranında yazar. Profilin içinde değil ayrı dosyada durur. Zifyr Yarış’ta aynı iki değeri yarışı kuran kişi lobide verir (`yaris/kurallar.md`); araçtaki ayar orada karışmaz.

## 6. Yol sarsıntı haritası (`sarsinti.py`)
`mekanik.py`’nin titreşim ölçümünü kullanır. 1,5 m/sn üstünde çalışır, son 10 sürüşü saklar. 0,6 mm altı düzgün, 1,5 mm üstü bozuk sayılır. Yer tekerden hesaplanır, yol uzadıkça kayar.

## 7. Metre başına enerji (`metre_enerji.py`)
Hız modu, karakter ve lastiğe göre Wh/km (1 Wh/km = metre başına 1 mWh). 200 metreden kısa yolun sonucu verilmez. Motor ve elektronik ayrıdır; elektroniğin gücü araç dururken ölçülür, sürerken aynı kaldığı varsayılır. Lastiği araç bilemez, elle seçilir.

## 8. g çemberi ve sürüş puanı (`gcember.py`)
Hızlanma, fren ve viraj ivmesi bir dairede nokta olur; dış halka 0,6 g. Puan 100’den başlar. Sürücünün 0,35 g’yi 0,12 sn aşan freni 6, kolun 0,2 sn’de 0,7’den çok kayması 4 puan düşürür; 10 metre yumuşak yol 1 puan geri getirir. Hız puan kazandırmaz. Asistanın ve STOP’un freni sayılmaz: sayılsaydı asistanı kapatmak kazandırırdı.

Yumuşak sürüş hedefi 50 metre ve en az 80 puandır. Çocuk ve misafir sürerken hep açıktır, onların ekranında tek satır görünür. Sıralama yoktur.

## 9. Kayma puanı (`kayma_puan.py`)
Kayma açısı jiroskoptan tahmin edilir: tan(α) = Δω · dingil / hız. 10° üstünde başlar, 6° altında biter. Açı, hız (en çok 4 m/sn sayılır) ve süre puan olur; art arda kaymalar en çok 5 katı verir. 1,5 saniye ara verilince seri puana yazılır.

Çarpma ya da kendi çevresinde dönme süren seriyi siler. Asistan kapalıyken puan yazılmaz.

## 10. Kalkış denemesi (`kalkis_kipi.py`)
0–10 km/sa süresini ölçer. Yalnız sahibi kullanır; asistan açık, araç duruyor, önü 1,4 m açık olmalı ve sahip “önüm ve çevrem boş” demelidir. Hız sınırı değişmez: Hız 1’in tavanı 10 km/sa’in altındaysa orada açılmaz.

1. Sayfada zemini seç, **Kalkışı hazırla**.
2. Sürüş ekranında **Tut**’a bas, basılıyken tam gaz ver. Araç yerinde bekler. Oyun kolunda Tut yerine fren tetiği.
3. Tut’u bırak. Araç gazı zemine göre açar: Kaygan 1,5, Normal 3, Tutan 4,5 m/sn². Tutuş ölçülmüşse onun %80’i aşılmaz.

Beklerken frene basılmaz, motor nötrdedir: ESC duran araçta eksi sinyali geri vites sayar. Tut’un sinyali 0,5 sn kesilirse, gaz bırakılırsa, asistan ya da STOP girerse kalkış iptal olur; gaz bırakılmadan araç yürümez. Teker kaydıysa süre en iyi sayılmaz.

## 11. Kayma kontrolü (`kayma_kontrol.py`)
Patinajda gazı, frende kilitlenmede sürücünün frenini kısa aralıklarla azaltır. **Bugünkü araçta açılmaz** ve nedenini yazar: teker sensörü 4,7 cm’de bir ölçüyor, en çok 1,25 cm gerekir. Orta mile 8–12 mıknatıs takılınca bu koşul sağlanır; o zaman da gerçek araçta kapalı kalır (`YALNIZ_SIM`), yalnız benzetimde açılır.

Benzetimde, yeterli sensörle: ortalama patinaj 2,17 → 0,40 m/sn; frende kilitli süre 21 → 8 adım, durma yolu 1,43 → 1,35 m. Asistanın ve STOP’un durma yolu değişmedi. Sayaç 1,5 ms’den sık darbeyi titreşim sayar: sık mıknatısla ölçülebilen hız yaklaşık 8 m/sn’de biter.

## 12. Kendi karakterin (`kendi_karakter.py`)
Hızlanma, direksiyon hızı, savrulma düzeltmesi ve bırakma freni; adla en çok 6 karakter. 100 hızlanma ve 100 direksiyon Normal’in kendisidir, daha hızlısı yoktur. Savrulma ve bırakma kaydırıcısı kendi bölümünün koşullarına uyar. Hazır bir karakter seçilince bırakılır.

## 13. Savrulma düzeltmesi (`savrulma.py`, `bolge/src/savrulma.h`)
Arka kayınca direksiyona kaymaya karşı küçük bir pay ekler. Hesap ana karttadır: jiroskop 250 Hz okunur, sonuç 20 ms’lik servo karesiyle çıkar. Pi yalnız ayarı yollar (`pi/can_protokol.md` § 13).

| Güç | En çok pay |
|---|---|
| Düşük | %6 |
| Orta | %10 |
| Yüksek | %15 |

- Kapalıyken yalnız Düşük seçilebilir. Hız 1 dışında çalışması ayrı bir anahtardır. İleri gazı %40 azaltma da ayrıdır, freni değiştirmez.
- 0,8 m/sn altında, geri viteste, kilitte, STOP’ta ve Pi’nin paketi 300 ms kesilince sıfırdır.
- Sensör donarsa, sınıra dayanırsa ya da seyrek okunursa sıfırlanır; 1 saniye sağlam veri gelmeden dönmez.
- 1 saniyeden çok sınırda kalırsa bırakır: ya sensör yanlıştır ya da sürücü bilerek dönüyordur.
- Düz gitme desteği açıkken açılmaz: iki düzeltme birbirini iterdi.

Benzetimde 0,6 sn’lik yan itmede savrulma açısı: Hız 3’te düz yolda 86° → 63°, virajda 136° → 113° (Yüksek). Hız 1’de 86° → 81° (Orta), 78° (Yüksek): Hız 1’in tavanı 0,8 m/sn sınırına yakın olduğundan etkisi küçüktür.

## 14. Takılı kite göre davranış (`kit_davranis.py`)
Kiti arka karttaki manyetik anahtarlar tanır (`pi/can_protokol.md` § 12) ya da ayarda elle yazılır. Işık, karakter, ölçü ve uyarılar yalnız araç kilitli ve dururken değişir; park sensörünün panel arkasında sayılması da ancak araç durunca olur.

| Kit | Işık | Karakter | Ölçü ve sınır |
|---|---|---|---|
| Güç | Standart | Halı | Devrilme eşiği 6°, yan eğim uyarısı 4° erken; yarı genişlik + 1 cm; viraj en çok 5 m/sn² |
| Hız | Kuyruk | değişmez | değişmez, **en yüksek hız artmaz** |
| Gizlilik | Gizli | Eco | değişmez |

Kit çıkınca önceki ışık ve karakter geri gelir; arada elle değiştirildiyse o seçim kalır. Kitin teker çapı 80–120 mm arasında yazılabilir. Gizlilik kitinin burnundaki ince kırmızı çizgi yapılmadı: önde beyaz, arkada kırmızı kuralı korunur.

## Benzetimde deneme

```bash
cd pi && python3 zifyr.py --sim --yetkisiz --no-gamepad --isaret-sahne slalom
```

Benzetilen yolda pürüzlü ve bozuk bölgeler vardır. `slalom` sahnesinde başlangıç işareti 4 m’de, bitiş işareti 11 m’dedir; araç 14 metrede bir başa döner.

## Gerçek araçta ölçülecekler
1. Viraj sınırları: her lastikle, geniş ve boş alanda, Sakin’den başlayarak.
2. Fren gücü ölçümü, ardından iki yavaşlama seviyesinin hissi; geri vitese hiç geçmediği.
3. Sarsıntı eşikleri: düz asfalt, parke ve toprakta aynı hızla birer sürüş.
4. Elektroniğin gücü: motor bağlı değilken pil akımıyla karşılaştır.
5. Slalom süresi: elde kronometreyle on koşu.
6. Savrulma düzeltmesinin yönü: teker boşta, araç elde çevrilerek; ters yöne düzeltiyorsa açılmaz. Sonra Düşük ve Hız 1, boş alanda.
7. Kalkış eğrisi: her zeminde Kaygan’dan başlayarak; süre videoyla karşılaştırılır.
8. Sert fren ve ani direksiyon eşikleri: sakin ve sert birer sürüş.
9. Kayma açısı: üstten çekilmiş videoyla karşılaştır.
10. Kayma kontrolü: önce 8–12 mıknatıs, sonra durma yolu kontrol açık ve kapalıyken onar fren. Kısalmıyorsa `YALNIZ_SIM` açık kalır.
11. Kitli ağırlık, genişlik ve duragan devrilme açısı; her kitte park sensörlerinin ne gördüğü.
