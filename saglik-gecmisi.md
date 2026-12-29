# Sağlık geçmişi, arıza raporu ve viraj koçu

Sekiz özellik. Hepsi **benzetimde** denendi, araç henüz kurulmadı. Aşağıdaki eşiklerin (T) hepsi tahmindir. Hiçbiri aracı yürütmez, bir sınırı gevşetmez ya da internete çıkmaz.

Ekran: **Tanılama → Arızalar → Sağlık geçmişi** (iPhone) ya da **Bakım → Sınama → Sağlık geçmişi** (panel). Yalnız araç sahibi görür.

## 1. Soğutma eğilimi

Kart sıcaklığından hava sıcaklığı çıkarılır; son üç sürüş, **aynı yükte ve benzer havada** (±8 °C) yapılmış ilk üç sürüşle karşılaştırılır. Kartlar belirgin ısınmışsa ya da fan aynı güçte %80 devire düşmüşse uyarır.

- Hava sıcaklığı sensörü (SHT40) takılı değilse yalnız fan devri izlenir.
- Yeterli ya da benzer sürüş yoksa sonuç yazılmaz.
- Fan ya da filtre değişince **baştan başla**.

## 2. Pil etiketi ve geçmişi

Her pilin döngüsü, gördüğü en düşük hücre gerilimi, en yüksek sıcaklığı, iç direnci ve kapasitesi o pile yazılır.

1. **Piller → Etiketi göster → Yazdır**, etiketi pile yapıştır. NFC etiketi kullanıyorsan **Adresi kopyala** ile aynı adresi içine yaz.
2. Pili takınca etiketi telefonun kamerasıyla okut.
3. Çıkan soruyu **Evet, bu pili taktım** ile onayla. Etiketi okutmak tek başına pili değiştirmez.

Araç hangi pilin takılı olduğunu bilemez. Birden çok pil varsa ve araç açıldığından beri seçim yapılmadıysa ekran bunu söyler. Etiketteki adres sayfanın açıldığı adrestir: aracın adresi değişirse etiket açılmaz, o zaman etiketteki 8 haneli kod elle yazılır.

## 3. Direksiyon servosu

Servo akımı, tekerler dönerken ve araç yavaşken ölçülür. Ortalama akım artarsa sürtünme, tepe akımlar büyürse aşınmış ya da kırık dişli düşünülür.

**Ölçen parça GÜÇ KARTI’nda, kart üretilmedi.** Servo fişinin dibinde 10 mΩ şönt ve ikinci bir INA226 (I2C 0x40) var; ayrı kablo gerekmez. Adım 0,25 mA, üst sınır 8 A. Kart gelip okuma masada doğrulanınca araç profilinde `koruma.servo_akimi.takili` açılır; aynı anahtar servo arızasında durmayı da açar ([`koruma.md`](koruma.md) § 5). O zamana kadar ekranda “Takılı değil” yazar.

## 4. Lastik aşınması

GPS yolu ile tekerin saydığı yol karşılaştırılır; oran, lastiğin gerçek yuvarlanma çapını verir. Yalnız düz, sabit hızda, kaymadan ve en az 8 uyduyla giderken sayılır; bir sürüşte 300 m gerekir.

| Çaptaki küçülme (T) | Ekranda |
|---|---|
| %3 | Lastikler aşınıyor |
| %5 | Lastikler çok aşındı, değiştir |

Araç teker çevresi ayarını kendisi değiştirmez, yalnız yeni değeri önerir.

## 5. Arıza raporu

**Rapor → Raporu indir** tek zip verir: `rapor.txt`, İngilizcesi `report.txt`, `rapor.json` ve son olayın 30 saniye öncesi ile sonrasının ölçümleri (`olcum.csv`). Araç dosyayı hiçbir yere göndermez.

İçinde **olmayanlar**: konum, görüntü, ağ adı ve adresi, araç ve kişi adı, PIN, anahtar, tarih. Rapor izin listesiyle kurulur: serbest metin hiç okunmaz, sözlükte olmayan tek bir yazı bile çıkarsa dosya üretilmez. `tests/test_saglik_gecmisi.py`, kaynağın her alanına kişisel bilgi koyup dosyada bulunmadığını sınar. `rapor.json` ile `olcum.csv` Türkçedir.

## 6. Parça fotoğrafları

Ayda bir ön ve arka lastik, dişli ve amortisör aynı açıdan çekilir; eskisiyle yan yana durur. Karşılaştırmayı sen yaparsın, araç yorumlamaz. Parça başına ilk fotoğraf ile son 12’si saklanır. Telefonun fotoğrafa yazdığı konum ve cihaz bilgisi hem telefonda hem araçta silinir. Fotoğraflar arıza raporuna girmez.

## 7. Kayıtlara bilgisayarda soru sorma

Kayıtları bilgisayara aktar (`kayit-tekrar.md`), sonra:

```bash
python3 pi/tools/kayit_sor.py zifyr-kayitlar.zip "hangi sürüşte pil en çok ısındı?"
```

- Sık sorulanların sorgusu hazırdır: en yüksek hız, akım ve sıcaklık, toplam yol, en hızlı tur, çarpmalar. Emin olmadığı soruyu yanıtlamaz. İngilizce sorulabilir (“which drive had the hottest battery?”); yanıt da İngilizce gelir.
- Öteki sorular için `--model <ad>`: bu bilgisayarda **zaten yüklü** bir Ollama modeli yalnız sorguyu yazar, sayı kayıtlardan okunur. Modele soru ve sütun adları gider, kayıtlar gitmez.
- Model indirilmez. Başka bilgisayardaki ya da buluttaki model reddedilir.
- Konum sütunları hiç okunmaz. Sorgu her yanıtta yazılır; modelin yazdığı sorgunun soruyla uyuştuğuna bak.

## 8. Viraj koçu

Tur sayacı açıkken, virajdan çıkınca tek cümle: “Daha erken fren yap”, “Gazı daha geç aç” gibi. Karşılaştırma, bu oturumdaki **kendi en iyi turunladır**. **Ayarlar → Ekran ve ses → Viraj koçu**; kapalı başlar.

- Virajın içinde susar; söz sürerken viraja girilirse söz kesilir. Sonraki viraja 1,4 saniyeden az varsa hiç konuşmaz (T).
- Güvenlik uyarısı koçu her zaman keser.
- 0,15 saniyeden az kaybedilen viraj için konuşmaz. İlk turda ve hız ölçülmüyorken de susar.
- En çok süre kaybedilen üç viraj tur ekranında durur.

Virajlar dönüş hızından bulunur, pist çizimi gerekmez. En uzun tur 300 metredir.

## Yalnız gerçek araçla kapanacaklar

- Bütün eşikler: ısınma, fan, servo, lastik ve viraj
- Servo akım sensörünün kendisi, parazitin ölçümü bozup bozmadığı
- GPS’in teker çapını %1–2 içinde verip vermediği
- Koçun sözünün motor sesinde duyulması ve virajdan sonra zamanında bitmesi
- Etiketin gerçek telefonla okunması, NFC etiketi, yazdırma ve iPhone’da raporu paylaşma
- `kayit_sor.py` ile gerçek bir dil modeli (sahte yerel sunucuyla sınandı)

## Dosyalar ve sınama

`pi/saglik_gecmisi.py` bağlar; `egilim.py`, `sogutma.py`, `servo_saglik.py`, `lastik_asinma.py`, `pil_saglik.py`, `ariza_raporu.py`, `parca_foto.py`, `viraj_koc.py`. Sayfa: `pi/static/saglik.html`.

Benzetimde arıza vermek için: `ZIFYR_SIM_SAGLIK="filtre:1.6,fan:0.7,servo:1.5,teker:0.95"`

```bash
cd pi && python3 -m unittest tests.test_saglik_gecmisi tests.test_viraj_koc tests.test_kayit_sor tests.test_ses
```
