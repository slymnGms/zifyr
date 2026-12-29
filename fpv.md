# FPV: aracın gözünden sürüş

Durum: 27 Aralık 2026. iPhone’da koltuktan sürüş ve iki gözlü ekran **yazıldı**, yalnız simülatörde ve benzetimdeki araçla denendi. Gerçek telefonda, telefon gözlüğünde ve gerçek araçta **denenmedi**; hiçbir gecikme gerçek araçta ölçülmedi. (T) tahmin demektir.

**Karar:** önce bugünkü ön kamera ve telefon. Ayrı FPV takımı, gecikme yetmezse. Yan aynalar telefon yolunda aynı ekranda kalır.

| | Bugünkü kamera + telefon | Ayrı FPV takımı |
|---|---|---|
| Alınacak | elde: hiçbir şey. Başlıkta: telefon gözlüğü ve oyun kolu | kamera, verici, anten, gözlük |
| Bağlantı | değişmez | kendi regülatörü ve sigortası; Pi’ye bağlanmaz |
| Gecikme | 55–140 ms (T) | analog [10–20 ms](https://oscarliang.com/fpv-system/), DJI O4 ve N3 gözlükle [24 ms](https://www.dji.com/ae/o4-air-unit/specs) |
| Para | 0; başlıkla ≈ 750–950 TL, kol hariç | en az ≈ 5.660 TL (analog), DJI ≈ 17.400 TL; kargo ve gümrük hariç |
| Yan aynalar | aynı ekranda | gözlükte yok, yalnız telefonda |

## Sırası

1. Ön kamera takılınca uçtan uca gecikme ağır çekimle ölçülür. Ortanca 100 ms altı iyi, 150 ms’ye kadar olur, üstünde FPV yapılmaz.
2. Görüntü donarsa gazı kesen kural **yazıldı** (`pi/koruma.py`, `Goruntu`), yalnız benzetimde denendi. Kamera ekranında sürerken telefonun aldığı son kare 0,5 saniyeden eskiyse gaz kesilir (T); fren ve direksiyon çalışır. Yeni açılan yayına 1,5 saniye tanınır. Görüntü dönünce gaz bırakılıp yeniden basılır. Denemede kamera takılınca 0,5, telefon kareleri okumayı bırakınca 1,5 saniyede kesti: ağ belleği dolana kadar kareler alınmış sayılır. Telefonun kareyi çizerken takılması ölçülemez.
3. Önce telefon elde, kamera tam ekran sürülür.
4. Beğenilirse aynı görüntüyü iki göze veren başlık ekranına geçilir (yazıldı, aşağıda). Tek kamera derinlik vermez; baş çevirmek yalnız görüntünün içinde kaydırır.
5. 150 ms aşılırsa ayrı FPV takımı. H.264’e geçmek tek başına kurtarmayabilir: Pi 5’te donanım kodlayıcı yok, gecikmenin çoğu kameradan gelir.

## iPhone’da koltuktan sürüş

Kamera ekranındaki direksiyon düğmesi açar, ekran yana döner. Kurallar `KoltukHesabi.swift`, ekran `Koltuk.swift`, test `test_koltuk.py`.

- **Koltuk:** tam ekran ön kamera, gösterge çerçevesi, dikiz ve yan aynalar, her zamanki gaz, direksiyon ve STOP. Telefon oynadıkça görüntü çekilen karenin içinde hafifçe kayar; azaltılmış harekette kaymaz.
- **Telefon gözlüğü:** aynı görüntü iki gözde. Yalnız oyun koluyla sürülür, eğerek direksiyon ve Turbo kapalıdır, geri gidilmez. Göz aralığı 54–74 mm arasında ayarlanır. Mercek eğriliği düzeltilmez.
- **Gözlüğe geçiş koşulları:** sürücü kapalı alanı ve gözcüyü her seferinde onaylar. Uygulama da görüntünün aktığına, en çok 150 ms geriden geldiğine, oyun koluna, Sakin kademesine (en çok 5 km/sa, T) ve sürüş asistanına bakar. Biri sürerken bozulursa gaz kesilir, fren ve direksiyon çalışır; gaz bırakılıp yeniden basılır.
- 150 ms, karenin araçtan telefona gelme süresidir. Kameranın ve ekranın kendi gecikmesi içinde değildir: ağır çekim ölçümü yine gerekir.
- **Çıkış tek harekettir:** ekrana bir dokunuş ya da kimden gelirse gelsin STOP. Araç kilitlenir, koşullar yeniden sorulur.
- **Donan görüntü koruması** iki kipte de araçta çalışır: telefon hangi kameraya baktığını her komutta yazar.
- **Öne takılacak FPV kaput modülü** için yer hazır: araç `hello` iletisinde `"fpv": {"cam": "…", "goz": "…", "mercek": {…}}` yollarsa koltuk o görüntüyü kullanır, yollamazsa ön kamera sürer. Araç bunu `opsiyon.fpv_kaput` açıkken ve kamera kare yollarken yapar (`pi/fpv_kamera.py`). Görüntü donarsa gaz kesilir, kamera koparsa ön kameraya dönülür. Yalnız benzetimde denendi.

**Uyarılar yolu kapatmaz.** Koltukta yalnız en önemli uyarı tam boy durur, ekranın üst ortasında. Güvenlik uyarısı (çarpma, bağlantı, asistanın durdurması, boş pil) hep öne geçer; ötekilerin en çok ikisi tek satıra iner, kalanı sayıyla görünür (`KoltukUyarisi`).

## Güvenlik

- Başlıkla yalnız kapalı alanda, düşük hızda, STOP’u elinde tutan bir gözcüyle.
- Ayrı takımda araç gözlükteki görüntünün gittiğini bilemez; tek önlem gözcüdür.
- 5,8 GHz vericide Türkiye sınırı 25 mW e.i.r.p. görünüyor; resmî belge satır satır doğrulanamadı. Almadan önce BTK’dan bakılacak.

## Kaput modülü (koltuk kamerası)

Durum: modeli ve `pi` seçeneğinin yazılımı var. **YAPILMADI:** hiçbir parçası alınmadı, basılmadı, gerçek araçta denenmedi.

Ön kaput paneli çıkar, aynı derzden kabarık camlı kaput girer. Mıknatıslar, dil ve menteşe yeri aynıdır. Kamera panelde değil, iskeletin ön kirişine vidalı yatakta durur; kaput açılınca ya da sökülünce kablo çekilmez.

![Modül takılı](cizimler/fpv/takili-pi.jpg)
![Kaput sökülürken: kamera araçta kalır](cizimler/fpv/sokulurken-pi.jpg)
![Kameranın gördüğü](cizimler/fpv/koltuk-pi.jpg)
![Kesit](cizimler/fpv/kesit-pi.jpg)

`takim` seçeneği: [sökülürken](cizimler/fpv/sokulurken-takim.jpg), [kesit](cizimler/fpv/kesit-takim.jpg).

### İki seçenek

| | `pi`: ikinci Pi kamerası | `takim`: ayrı FPV takımı |
|---|---|---|
| Kamera | Raspberry Pi Camera Module 3 Wide, 102 × 67° | [DJI O4 Air Unit](https://www.dji.com/o4-air-unit/specs) sınıfı; [14 mm analog kamera](https://flywoo.net/products/caddx-ant-1200tvl-1-8mm-fpv-nano-camera-14x14) da sığar |
| Görüntü | telefona, Pi üzerinden | gözlüğe, doğrudan; Pi’ye bağlanmaz |
| Kablo | 50 cm şerit, CAM/DISP 1 | 26 cm besleme, `K_BEYIN` fişinin `VBAT` ucundan çatal |
| Besleme | Pi’den | ayrı 1 A sigorta ve 5 V düşürücü ([D24V22F5](https://www.pololu.com/product/2858/specs)) |
| Karşılığı | yok: Pi’nin kamera girişi boştur, yan aynalar USB’dir | yan aynalar gözlükte görünmez |

Ön USB kamera ikisinde de yerinde kalır ve çalışmayı sürdürür. Önce `pi` denenir: yeni verici, gözlük ve izin sorusu getirmez. Gecikme 150 ms’yi aşarsa `takim`.

### Koltuk hissi

- Göz yerden 12 cm yukarıda; gerçek boyda ≈ 0,96 m.
- Kaput karenin alt %10’unu doldurur, ucu ufkun 27–28° altında görünür. Karede camın kenarı ya da başka parça yoktur.
- Çıkıntı kaputtan **2,0 cm** yüksektir ve aracın tepesinin 2,2 cm altında kalır. Daha alçağı olmuyor: Pi kamerasının kartı 24 mm boyundadır, merceğin alt ışını da kaputun üstünden geçmelidir. Kart bu yüzden ön kirişin arkasındaki boşluğa indirildi.
- Arkası kaputun orta hattında uzun bir sırtla, ışık çizgilerinden önce sıfıra iner; yanları kaputun boyuna kırığında biter.
- Cam üç bölgedir: siyah çerçeve, çevrede füme film, ortada berrak akrilik. Kadraj yalnız berrak bölgeden geçer; ışık kaybı ≈ %8 (T), film görüntüyü karartmaz. İçerisi mat siyah olduğu için cam dışarıdan koyu görünür.

### Parçalar

| Parça | Seçenek | Kaynak |
|---|---|---|
| FPV kaputu | ikisi | baskı, PETG: `blender/v3/stl/fpv/` |
| Kamera yatağı, kablo oluğu | ikisi | baskı, PETG |
| 1 mm berrak akrilik cam, düz; çevresine füme film | ikisi | kesim |
| 2 × M3x12 bombe başlı vida | ikisi | ön kirişteki iki M3x10’un yerine |
| Camera Module 3 Wide, 50 cm şerit, 4 × M2 vida | `pi` | yan aynalar USB olduğu için ayrıca alınır |
| Kamera ve verici, anten | `takim` | kamera ve verici 8,2 g |
| D24V22F5, 1 A sigorta ve yuvası, 2 telli kablo, 2 × M2 vida | `takim` | düşürücü 2,3 g |

Mevcut kaputun mıknatısları ve menteşe dili yeni kaputa da gerekir; ikinci takım almak istemezsen eskisinden taşınır.

### Isı, anten, ağırlık

- Verici duruyorken ısınır. `takim` kaputunda hava yarıkları var; araç dururken vericinin ne kadar ısınacağı hesaplanmadı. İlk denemede sıcaklığını ölç.
- Anten kameranın arkasında, plastik kaputun altında; karbon borulardan ve Pi’den uzakta. Boyu tahmindir (T).
- Verici çalışırken antensiz bırakılmaz, yoksa yanabilir.

### Takma

1. Pili çıkar. Kaputu sök.
2. Ön kirişteki iki M3x10 vidayı çıkar, yatağı koy, iki M3x12 ile sık.
3. Kablo oluğunu iki kirişin üstüne tak, kabloyu yatır. `pi` şeridi kamera soketinden çıkınca üç kez düz katlanır; kâğıt şeritle önceden dene.
4. `pi`: şeridi Pi’nin CAM/DISP 1 girişine tak. `takim`: çatalı `K_BEYIN` fişine ekle.
5. FPV kaputunu aynı derzden tak.

### Yazılım

- `pi`: hazır, yalnız benzetimde denendi. Unity’de `calistir.py --unity --fpv` ile. `pi/araclar/zifyr.json` içinde `opsiyon.fpv_kaput` `true` yapılır. Kare gerçekten akınca koltuk bu kameraya geçer. Görüntü donarsa gaz kesilir, kamera koparsa ön kameraya dönülür.
- `takim`: araç bu görüntüyü hiç görmez, donarsa gazı kesemez. `opsiyon.fpv_kaput` kapalı kalır.

### Bakım

Hava filtresini değiştirmek için önce kamera yatağının iki vidası sökülür: yatak filtre kasetinin üstünden geçer.

Derleme ve denetim: `blender/v3/tools/fpv_kit.sh`. Olağan modele girmez.
