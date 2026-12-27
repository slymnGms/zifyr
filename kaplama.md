# Zifyr kapak ve kaplamaları

25 Aralık 2026. Dil: mat siyah, koyu gri, tek kırmızı, açık gri ZIFYR ve üç eğik çizgi. Kartların baskısıyla aynı harfler (`elektrik/kicad/tarz.py`). Başka markanın adı, logosu ya da biçimi yok.
Model: `blender/v3/src/kaplama.py`. Boşluk denetimi: `blender/v3/tools/kaplama_test.py`. **Hiçbir parça basılmadı, hiçbir sıcaklık ölçülmedi.**

![Önce ve sonra: ana kart, güç kartı, kat, pil ve motor](zifyr-tarz.jpg)

| Parça | Ne | Malzeme | Nasıl durur |
|---|---|---|---|
| `kapak_f0` | Güç kartındaki 60 A sigortanın ve iki saplamasının yalıtkan kapağı | Siyah polikarbonat (PC) baskı | Kartın arka kenarına iki sabit, sol kenarına bir yaylı tırnak. Alet ve vida yok |
| `pil_kilif` | Pilin üst yüzü ve iki yanı; altı ve iki ucu açık | 0,15 mm polyester film, lazer baskı, 99 × 127 mm | Pili beşiğe bağlayan iki cırt kemer bastırır. Yapıştırıcı yok |
| `sokum_kolu` | X0 söküm kolu: koyu gri, yalnız tutamağı kırmızı | PETG baskı; tutamak boya ya da bant | Yeri ve ölçüsü değişmedi |
| `kopru_kanali`, `fan_govdesi` | Mavi yerine koyu gri; üstünde ZIFYR ve kırmızı çizgi (`kanal_logo`) | PETG; kesme vinil 0,1 mm | Çıkartma |
| `dif_logo` | Orta diferansiyelin karbon üst plakasında ZIFYR | Kesme vinil 0,1 mm | Çıkartma |
| `motor_bant` | Motorun kanatsız arka ucunda 3 mm kırmızı şerit | Isıya dayanıklı silikon bant (≈ 200 °C) | Kendinden yapışır; kanatlardan 2,3 mm uzakta |

ESC’nin, motor kanatlarının, Pi fanının, ESP32 anteninin ve GPS’in üstüne hiçbir şey konmadı.

**5 V modüllerinin üstü bilerek açık.** Panjurlu kapak denemesinde modülün çevresindeki hava dörtte bire indi, ısınma 53’ten 133 °C’ye çıktı ([`havalandirma.md`](havalandirma.md) § 4). Kapak koyma.

Eklenen ağırlık ≈ 6 g (T): sigorta kapağı 3,1, pil ceketi 2,5, bant ve çıkartmalar < 1 g.

## 60 A sigorta kapağı

- **Ne işe yarar:** sigortanın iki ucu pil geriliminde, çıplak metaldir ve pil takılıyken hep canlıdır. Düşen vida ya da alet burada kısa devre yapar. Kapak iki saplamayı üstten ve yanlardan kapatır; 12 mm’lik parmak ucu metale değmiyor. Havalandırma yarıkları 2 mm ve yalnız sigortanın plastik gövdesinin üstünde.
- **Sigorta değiştirmek:** önce pilin XT60’ını çek. Güverte kapağını aç, kapağın sol yan duvarını dışa esnet, soldan kaldır, arka tırnaklardan çıkar. Takarken önce arka iki tırnak.
- **Açık kalanlar:** J_BAT fişi ve W1–W2 köprü teli. Tel sağ önde kapağın altından çıkar. Öndeki iki kapasitörün önünde duvar yok, orayı kapasitörler kapatır.
- **Kat levhasında** arka ağız 2,5 mm geriye uzadı: iskelet kalkarken levha kapağın arka duvarına takılmaz.
- **Isı (hesap, `elektrik/kicad/isi.py`):** kapağın altındaki alanın hava ve ışınım kaybı % 40’a indirildi (T). En kötü sütunda o alandan hiç ısı çıkmıyor.

| Akım, hava 45 °C | Kapaksız | Kapaklı | En kötü |
|---|---:|---:|---:|
| 25 A, fanlı (sürüşün en kötü toplamı) | 74 °C | 77 °C | 78 °C |
| 30 A, fanlı | 86 °C | 89 °C | 92 °C |
| 30 A, fansız | 96 °C | 99 °C | 102 °C |
| 40 A, fanlı | 117 °C | 122 °C | 126 °C |
| Kartı 105 °C’ye getiren sürekli akım | 36 A | 35 A | 34 A |

Kartın 30 A’lik sürekli sınırı değişmez. PC ≈ 140 °C’ye kadar biçimini korur (T, filamentin belgesine bak); PETG ≈ 75, ASA ≈ 100 °C’de yumuşar, bu yüzden kullanılmaz. Alev almaz sınıf (UL 94 V-0) PC bulunursa onu al. 20 A’lik masa sınamasında sıcaklığı bir kez kapaksız, bir kez kapaklı ölç.

## Pil ceketi

- **Üreticinin uyarı etiketini örtme.** Ceketin iç yanında 19 mm’lik pencere var; etiket başka yüzdeyse pencereyi orada aç. Etiket hiçbir yere sığmıyorsa ceketi takma.
- İki ucu ve altı açık: kablolar, denge ucu ve şişme görünür. Şişmiş pili takma, ceketi yeni pile geçirme alışkanlığı yerine her pilin kendi ceketi olsun.
- Kemerden önce geçir, kemerin altında kalsın. Şarjda pil çantasına ceketle girebilir; pil 45 °C’yi geçiyorsa ceketi çıkar.

## Söküm kolu neden bütünüyle kırmızı değil

Aracın acil durdurması arka güvertedeki kırmızı mantar düğmedir. Kaputun altında baştan başa kırmızı bir kol, telaşta “bunu çek” diye okunur. Oysa o kol motoru durdurmak için tasarlanmadı: X0’ı yük altında ayırır, ana kart söner, güç kartı pile bağlı kalır. Bu yüzden kol koyu gri, yalnız elin tuttuğu yer kırmızı. Üzerine “SÖKÜM: ÖNCE PİL” yazılı etiket yapıştır. Pilin iki sarı kolu sarı kaldı: günlük kullanılan tek kol odur.
