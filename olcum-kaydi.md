# Ölçüm kaydı, zemin tutuşu, pil karnesi, titreşim

Dördü de telefondaki **Ölçümler** penceresinde: Tanılama → Arızalar → Ölçümler. Araç yapılmadı; hepsi yalnız benzetimde denendi.

## 1. Bütün sürüşün ölçüm kaydı

Araç kıpırdayınca başlar, kapanınca ya da 5 dakika durunca biter. Görüntü ve **GPS konumu yazılmaz**. Telefondan kapatılır, tek tek ya da toplu silinir.

- Kod: [`pi/olcum_kaydi.py`](pi/olcum_kaydi.py). Sürüş döngüsü yalnız belleğe ekler; sıkıştırma ve yazma ayrı iş parçacığındadır. Yazıcı 30 saniyeden uzun takılırsa yeni satırlar atılır ve sayılır, sürüş beklemez.
- Diske 10 saniyede bir yazılır. Elektrik kesilirse en çok son 10 saniye kaybolur, öncesi okunur.
- En çok 200 MB yer kaplar ve diskte 500 MB boş bırakır; yer bitince en eski kayıt silinir. Ayar: `config.json` → `olcum_kaydi` (`acik`, `kota_mb`, `bos_birak_mb`, `yaz_s`, `dur_s`, `en_uzun_s`).

### Biçim (sürüm 1)

`<veri klasörü>/olcum/<sürüş kimliği>.jsonl.gz`: gzip içinde satır satır JSON. Veri klasörü `~/.config/zifyr` (başka araç profilinde `pi/veri/<araç>`, `--sim` ile `pi/veri-benzetim`; `ZIFYR_VERI` verilirse orası). Kimlik: `000012-20261225-143000` (sıra no, aracın saati). Sıralamada numaraya güven: Pi'nin saat pili yok, tarih yanlış olabilir.

İlk satır başlıktır:

```json
{"surum":1,"kimlik":"000012-20261225-143000","basla":1798205400.0,"arac":"zifyr","hz":20,"alan":["t","v","yol","donme","ax","ay","gaz","direksiyon","volt","akim","tur","x","y"]}
```

Sonraki her satır `alan` sırasında bir dizidir. **Ölçülmeyen değer `null`**, 0 değildir.

| Alan | Birim | Anlamı |
|---|---|---|
| `t` | sn | Kaydın başından beri. Ortalama 20 Hz; tek tek aralıklar 40–60 ms, bu yüzden satır numarası değil `t` kullan |
| `v` | m/sn | Teker hızı, geri giderken eksi. Gazdan tahmin edilen hız yazılmaz (`null`) |
| `yol` | m | Kaydın başından beri tekerin aldığı yol, hep artar |
| `donme` | °/sn | Jiroskop z, işareti sensörün verdiği gibi: sola dönüş artı |
| `ax`, `ay` | m/sn² | İvmeölçer, öne ve sola artı; yer çekiminin eğim payı çıkarılmamıştır |
| `gaz`, `direksiyon` | −1…1 | Araca giden değer (sınırlardan sonra); direksiyonda sağ artı |
| `volt`, `akim` | V, A | Yumuşatılmış pil ölçümü; şarjda akım eksi |
| `tur` | | Tur sayacı açıksa süren tur no, değilse `null` |
| `gor` | | Ön kamerada görülenler, etiket olarak: `kisi:yol,top:kenar`. Boş metin “bakıldı, bir şey yok”, `null` “bakılmadı”. CSV’de `gorulen` ([`nesne-tanima.md`](nesne-tanima.md)) |
| `x`, `y` | m | Teker + jiroskop izi: başlangıç 0, 0; x başlangıçtaki yön, y sol. Uzadıkça kayar, GPS değildir |

### Okumak

```python
import olcum_kaydi as ok
for yol in ok.dosyalar(ok.klasor()):          # eskiden yeniye
    baslik, satirlar = ok.oku(yol)            # yarım kalmış dosyada okunabilen yere kadar; başlık bozuksa ValueError
    i = {ad: n for n, ad in enumerate(baslik["alan"])}
```

Sütunu numarayla değil `alan` ile bul. Örnek dosya: [`pi/tests/veri/olcum-ornek.jsonl.gz`](pi/tests/veri/olcum-ornek.jsonl.gz): benzetimde 20 saniyelik, iki turlu bir daire.

## 2. Zemin tutuşu

Telefondan başlar, **aracı sürücü sürer**: hızlan, sonra gaz kolunu sonuna kadar geri çek ve araç durana dek tut. Üç geçerli frenden sonra sonuç çıkar. Aynı pencerede `--olc yavaslama` ve `--olc hiz` ölçümleri de vardır (Yuvarlanma, Tam gaz hızı).

- Kod: [`pi/zemin.py`](pi/zemin.py). Araca **hiç komut vermez**, sınır değiştirmez. Alanın boş olduğu onaylanmadan başlamaz. STOP, kapanma, sensör kesilmesi ve 2 dakika hareketsizlik ölçümü bitirir.
- Yavaşlama ivmeölçerden okunur (dururkenki değeri çıkarılır), tekerle karşılaştırılır. Teker gövdeden belirgin yavaşsa lastik kaymıştır; o andaki yavaşlama zeminin sınırıdır. İvmeölçer ile teker tutmazsa o fren sayılmaz.
- Lastik kaymadıysa sınır bilinmez: ekranda "en az bu kadar" yazar, **karakter önerilmez**.
- Öneri, ölçülen değerden belirsizliği düşülünce karakterin asistan frenini (Normal 6,0, Halı 5,0, Kaygan 1,5 m/sn²) karşılayan en sert karakterdir. Yalnız önerilir; seçmek sahibin dokunuşudur.
- Ölçülen ESC fren değeri ancak hiçbir frende kayma yoksa ve sahibi "Araca yaz" derse araç profiline yazılır. Teker kilitlenirse bu değer olduğundan iyi çıkar, o yüzden teklif edilmez. Benzetimde hiç yazılmaz.
- Benzetimde zemin: `ZIFYR_SIM_TUTUS=0.2` (yazılmazsa 0,9).

Sınırı: fren gücü lastiği kaydırmaya yetmezse (yavaş hız modu, tutan zemin) sonuç hep "en az" kalır. Belirsizliğe burun dalışı için 0,35 m/sn² eklenir; bu bir tahmindir.

## 3. Pil karnesi

Sürerken kendiliğinden dolar. Kod: [`pi/pil_saglik.py`](pi/pil_saglik.py). Pil korumasına ve kalan süre hesabına **hiçbir değer vermez**.

| Karnede | Nasıl bulunur | Ne zaman görünür |
|---|---|---|
| İç direnç (mΩ) | Akım en az 4 A sıçrayınca gerilimin değişimi, R = −ΔV / ΔI, sürüşün ortancası | Üç geçerli sürüşten sonra. Sürüş başına en az 12 sıçrama, dağılım en çok %40 |
| Direnç değişimi | Son üç sürüş, benzer sıcaklıktaki (±7 °C) ilk üç sürüşe göre. %30: artıyor, %60: çok arttı | Altı sürüşten sonra |
| Kapasite | İki dinlenme arasında harcanan mAh ÷ doluluk farkı (en az %40) | İki ölçümden sonra, "yaklaşık" diye |
| Hücreler arası fark | 20 saniye dinlenince | Hücreler ölçülüyorsa |

Koşul tutmazsa sayı yerine "Yeterli ölçüm yok" yazar. Direnç kablo ve fişi de içerir, şarj cihazının gösterdiğinden büyük çıkar; değişimine bakılır. %30, %60 ve 30 mV sınırları tahmindir. Karne şişmeyi ve darbeyi göremez, ekranda da böyle yazar.

Araç hangi pilin takılı olduğunu bilemez: pil değişince telefondan seçilir ya da etiketi okutulur (en çok 10 pil): [`saglik-gecmisi.md`](saglik-gecmisi.md) § 2.

## 4. Titreşimden mekanik uyarı

Gevşek teker, dengesiz teker ya da eğik mil, tekerin **her turunda** aynı yerde bir sarsıntı yapar. Araç ilk beş sürüşte sağlam titreşim izini öğrenir, sonra her sürüşü ona göre karşılaştırır. Artış belirginse "Titreşim arttı, dur ve tekerleri kontrol et" der. Gaza, frene ve direksiyona karışmaz; neyin bozuk olduğunu bilmez.

- Kod: [`pi/mekanik.py`](pi/mekanik.py). Ölçüm, düz ve sabit hızda tekerin 12 turudur (3,8 m). Virajda, hızlanırken, patinajda ve çarpma sonrasında ölçmez.
- Bozuk zemin bütün frekansları birlikte artırır, dönen parça yalnız kendi frekansını. Bu yüzden komşu frekansların gücü çıkarılır. Zemin ölçümü örtecek kadar bozuksa sonuç "Belirsiz" kalır.
- Hız 1 m/sn'lik dilimlere ayrılır (2–10 m/sn). İzi öğrenilmemiş dilimde karşılaştırma yapılmaz. Bir dilimin izi 40, karar en az 12 ölçüm ister.
- Uyarı sınırı: sağlam izin iki katı **ve** en az 0,03 g fazlası, üstüne ölçüm belirsizliğinin dört katı pay. Hepsi **tahmin**.
- Orta milin izi yaklaşık 3 m/sn altında görülür; daha hızlıda frekansı sensörün 44 Hz süzgecinde kalır. Motor, dişli ve rulman frekansları hiç görülmez.
- 20 Hz'lik USB sensör kutusuyla "Bu araçta ölçülemiyor" yazar; ANA KART'ın 100 Hz örnekleri gerekir.
- Telefonda Ölçümler → Titreşim. "Kontrol ettim" uyarıyı kaldırır, sarsıntı sürerse yeniden uyarır. Teker, lastik ya da mil değişince "Teker ya da lastik değiştirdim" ile iz baştan öğrenilir.
- Benzetimde dengesiz teker: `ZIFYR_SIM_DENGESIZ=0.15` (5 m/sn'de g).

Bilinen sınırları:

- Araç ilk beş sürüşte zaten bozuksa o hâli sağlam sanır. İlk sürüşlerden önce tekerleri elle kontrol et.
- Derz aralığı teker çevresine (31 cm) yakın karo, dengesiz teker gibi görünür. 20 ve 60 cm'lik karo benzetimde yanıltmadı.
- Sürüş ortasında başlayan sarsıntı benzetimde yaklaşık 40 saniyelik düz sürüşte kesinleşti. Aniden çıkan tekeri önceden haber vermez.
- Teker dişlileri arasındaki oran (43/13) Zifyr'e özeldir; başka araç profilinde yalnız teker izi izlenir.

## 5. Yalnız gerçek araçta denenebilecekler

- İvmeölçerin fren titreşimi ve burun dalışındaki davranışı; 0,35 m/sn² payının yetip yetmediği.
- Kilitlenen tekerin yeniden dönme süresi ve ölçümün bunu yakalayıp yakalamadığı.
- Gerçek ESC freninin lastiği hangi zeminde kaydırdığı.
- Güç kartının gerilim ve akımı ne kadar eş zamanlı okuduğu: arada gecikme varsa direnç yanlış çıkar. İlk pilde şarj cihazının ölçtüğü iç dirençle karşılaştır.
- Pi'nin hafıza kartında 20 Hz kaydın sürüş döngüsüne etkisi.

- Sağlam aracın titreşim izi, sürüşten sürüşe ne kadar oynadığı ve 0,03 g sınırının uygun olup olmadığı. Denemesi: beş sürüşlük iz alındıktan sonra bir tekerin jantına 5 g denge ağırlığı yapıştır, düz sür, uyarıyı bekle; sonra ağırlığı sök. **Somunu gevşetip deneme**, teker çıkabilir.

## 6. Web uçları (yalnız araç sahibi)

`GET /olcumler/kayit | zemin | pil | titresim`, `GET /olcumler/kayit/<kimlik>/indir` (CSV; `?bicim=ham` ile `.jsonl.gz`), `POST /olcumler/kayit/ayar | sil`, `POST /olcumler/zemin/basla | iptal | sil | geri | araca-yaz`, `POST /olcumler/pil/yeni | sec | sil`, `POST /olcumler/titresim/kontrol | yeni`. POST `X-Zifyr: 1` başlığı ister. Bağlantı: [`pi/olcumler.py`](pi/olcumler.py).

Testler: `test_olcum_kaydi`, `test_zemin`, `test_pil_saglik`, `test_mekanik`, `test_olcumler`.
