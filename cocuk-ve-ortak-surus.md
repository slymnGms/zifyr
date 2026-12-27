# Çocuk modu ve ortak sürüş

> **Durum (25 Aralık 2026): benzetimde geçti, araçta denenmedi.** Hızlar tahmindir: tam güçte 8 m/sn varsayıldı. Aracın en düşük ayarda kalkıp kalkmadığı bilinmiyor.

İkisi de Misafir sayfasından açılır (araç ekranının sağ üstündeki kişi simgesi). Kurallar araçta uygulanır, telefon yalnız ister. Kod: `pi/cocuk.py`, `pi/ortak.py`.

## Çocuk modu

1. **Çocuk modu**na dokun. Hızı (yaklaşık 3, 4 ya da 6 km/sa), gaz tepkisini ve süreyi (5, 10, 20 dakika) seç.
2. Telefonu seç. **Bu telefon:** ekran hemen çocuk ekranına döner. **Kendi telefonu:** çocuk, Misafir sayfasındaki davetle katılır.
3. İlk seferde 4 haneli bir PIN belirle. 1234 gibi kolay olanlar kabul edilmez.

Çocuk ekranında dört büyük ok, büyük STOP ve kalan süre vardır. Çıkmak ya da süre eklemek için sağ üstteki kilide dokunup PIN’i yaz.

- **Sınır araçtadır.** Mod açıkken telefon, oyun kolu ve kendi giden modlar aynı tavana uyar. Mod yalnız kısar; freni ve öbür güvenlik sınırlarını değiştirmez.
- **Verilen telefon sahip sayılmaz.** Mod bitene kadar misafir yetkisiyle çalışır: ayarlar, konum, davet ve kamera kapalıdır.
- **Süre bitince** araç yumuşakça durur ve kilitlenir. Aracı kapatıp açmak süreyi yenilemez.
- **Yanlış PIN:** her 5 yanlışta bekleme uzar (1, 2, 5, 15 dakika).
- **PIN unutulursa** araçtaki düğmeyle açılan 6 haneli kod PIN’i siler, modu kapatır. Sürüş PIN’i de aynı PIN’dir ve birlikte kapanır ([`surus-pini.md`](surus-pini.md)).
- **Kayıt okunamazsa** (iki kopya da bozuksa) sürüş kilitli açılır ve yalnız araçtaki kodla açılır. Çocuğa hangi telefonun verildiği de kaybolduğundan o telefon sahip ekranına döner; yine de süremez.

Telefonun kendisini bu sayfa kilitleyemez. Çocuk tarayıcıdan çıkıp Zifyr uygulamasını açabilir; hız ve süre sınırı orada da geçerlidir ama ayarlar açılır. Telefonu verirken ekranı uygulamaya kilitle (iPhone’da Güdümlü Erişim, Android’de uygulama sabitleme).

## Ortak sürüş

Bir kişi sürer, bir kişi yardım eder. Yardımcı ya araç sahibidir (**Yardıma başla**) ya da kare kodla davet edilen kişidir (davet 10 dakika içinde ve bir kez kullanılır, giriş 60 dakika sürer).

| | Birleşme kuralı |
|---|---|
| Gaz | sürücünün gazı × (1 − yardımcının freni) |
| Tam yavaşlatma (%95 üstü) | gaz sıfır; araç ileri gidiyorsa hafif fren (%25) |
| Fren | sürücünün, asistanın ve STOP’un freni aynen kalır, yardımcı azaltamaz |
| Direksiyon | sürücünün direksiyonu + yardımcının düzeltmesi; düzeltme tam açının en çok beşte biri. Araç kendi giderken (geri çıkma, takip, çizgi) düzeltme çalışmaz |
| STOP | herkeste, her zaman en üstün |

- Yardımcı gaz veremez, hızı artıramaz, STOP’u kaldıramaz ve tek başına süremez.
- **Yardımcı koparsa** (0,5 saniye ses yoksa) araç yumuşakça durur, iki ekranda da yazar. Sürüş, yardımcı dönünce ya da sahip **Yardımı bitir**’e basınca, gaz bırakılıp yeniden basılarak sürer.
- **Sahip** yardımı tek dokunuşla bitirir, yardımcının yerine geçer ya da misafirden kontrolü alır. Davetli yardımcı sahibin yerini alamaz.
- Kimin sürdüğü ve kimin yardım ettiği iki ekranda da yazar.

İkisi birlikte çalışır: çocuk kendi telefonuyla sürerken sen kendi telefonundan yavaşlatırsın.

## Yalnız araçta denenecekler

- En düşük ayarda aracın kalkması, gerçek hızlar ve yumuşak gazın hissi.
- Tam yavaşlatmada durma mesafesi, düzeltmenin yeterli ama ürkütmeyen büyüklükte olması.
- İki telefonla: Wi-Fi zayıflayınca 0,5 saniyelik sınırın gereksiz durdurup durdurmadığı, aynı anda iki düğmeye basma.

## Eksikler

- Sürüş alanı sınırı (belli bir alanın dışına çıkmama) yok.
- Yardımcı kamera görüntüsü görmez, aracı gözüyle izler.
- Yarış ekranında yardımcı görünmez. Aynı iki özelliğin iPhone ekranı var; iki gerçek telefonla denenmedi.

Testler: `cd pi && python3 -B -m unittest tests.test_cocuk`
