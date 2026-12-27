# Operasyon, mürettebat ve sonar görüşü

Üç oyun kipi. Hiçbiri aracın bir sınırını açmaz: asistan, hız kipleri ve STOP her zamanki gibi çalışır.

> **Durum:** Yalnız benzetimde denendi. Gerçek araç yok; gürültü ve süre değerleri tahmindir.

## Operasyon

İşaret avının etiketleri (21–30) hedef olur. Beşlik takımın ilk dördü bütün görevlere yeter; yeni bir şey basmak gerekmez. Etiketleri eve koy, görevi seç, sür.

| Görev | Kit | Ne yapılır |
|---|---|---|
| Devriye | Hepsi | Üç noktayı istediğin sırayla gör |
| Kurye | Hız | Dört durağı söylenen sırayla, üç dakikada gör |
| Yol aç | Güç | Üç engelin önünde dur ve işaretle |
| Gözetleme | Gizlilik | Üç noktayı duyulmadan işaretle |
| Boş satır | Hepsi | Emrin sebebini oku, sonra karar ver |

- **Hedef okuma:** araç hedefe 1,5 m’den yakın olmalı ve kamera onu 0,6 saniyede üç kez görmeli. İşaret avıyla aynı kural.
- **Telsiz:** her görev üç satırla başlar: emir, “Sebep?” ve cevap. Sözler ekranda yazar; ses açıksa telefon okur. Aracın hoparlörü kullanılmaz.
- **Gürültü:** 0–100. %60’ı hızdan (2 m/sn’de dolar), %40’ı motor akımından (boştaki 0,9 A’in 10 A üstünde dolar) gelir. Mikrofon dinlenmez. Akım ölçülmüyorsa yük gazdan kestirilir.
- **Duyulma:** Gözetleme’de gürültü 35’i aşınca iz dolar, altındayken boşalır. İz 100 olursa görev biter.
- **Puan:** biten görev en az 60 alır. Kalan 40, Kurye’de artan süreden, öbürlerinde sessizlikten gelir. En iyi puan araçta saklanır.
- Kit çıkarılırsa, gizlilik perdesi kapanırsa ya da işaret avı başlarsa görev kapanır. Araç sürülmeye devam eder.

Görev aracı sürmez, durdurmaz. Buradaki bir yazılım hatası yalnız görevi kapatır.

## Mürettebat

Biri sürer, ikinci telefon enerjiyi, ışığı, radarı ve hedefi yönetir. Sürüş ekranından “Mürettebat” açılır, kare kod ikinci telefona okutulur. Davet bir kez kullanılır; koltuk tektir, bağlantı bir saat sürer. Sahibin ikinci telefonu davet olmadan oturabilir.

Altı enerji puanı üç yere dağıtılır:

| | Puan | Etkisi |
|---|---|---|
| Sürüş | 1–3 | Gazın %70’i, %85’i ya da tamamı |
| Işık | 0–2 | 1: far, 2: hedef işaretleme |
| Radar | 0–3 | Mürettebatın gördüğü uzaklık: yok, 0,5 m, 1 m, tamamı ve hedefin uzaklığı |

- İkinci telefon **süremez**, kilidi açamaz. **STOP** verebilir.
- Enerji yalnız gazı kısar, yavaşça. Frene ve direksiyona dokunmaz. Sürücünün asistanı radar puanından etkilenmez.
- Araç giderken far kapatılamaz.
- Mürettebat ayrılırsa enerji başlangıca döner, araç durmaz.
- Mürettebata kamera görüntüsü ve konum gitmez.

## Sonar görüşü

Ekranda kamera görüntüsü kapanır; dünya yalnız mesafe sensörlerinin ölçtüğüyle, arkadan üç boyutlu bakışla çizilir. Kurallar araçta denetlenir:

- Araç dururken, bütün park sensörleri ve teker hızı ölçülürken, asistan açıkken başlar. Misafir ve ilk deneme kipinde açılmaz.
- Hız 1 sınırı geçerlidir, turbo yoktur, asistan kapatılamaz.
- Bir sensör susarsa kamera hemen geri gelir ve araç frenle durur. Yeniden gitmek için gazı bırakıp yeniden basmak gerekir. Benzetimde 1,2 m/sn’den duruş 0,3–0,6 m.
- Hız ve Gizlilik kitleri park sensörlerini kapattığı için onlarla açılmaz.

- Gri zemin: araçtan “buraya kadar boş” görülen yer. Karanlık: o yöne bakılmadı ya da 20 saniyedir görülmedi; boş demek değildir.
- Dik yüzey: birbirine yakın noktaların birleşimi. Üst ucu solar, çünkü sensör yükseklik ölçmez. Dalga geçince parlar.
- Halka: araçtan 360° yayılır, yüzeyde durur ve geri döner. Görsel ritimdir; sensörler ondan bağımsız, sürekli ölçer. Hareketi azaltma açıksa çizilmez.
- Yoldaki en yakın engel dalgayı beklemez, uzaklığı üstünde yazar; 50 cm’nin altında kırmızıdır.

Harita yalnız çizimdir; aracı durduran yine asistandır. Tek tek sensörlerin durumu Tanılama → Sensörler’deki yakınlık ufkunda görünür: sütun yükseldikçe engel yakındır, soluk bant son 3 saniyedeki oynamadır.

## Dosyalar

| Yer | Dosya |
|---|---|
| Araç | `pi/operasyon.py`, `pi/murettebat.py`, `pi/sonar_gorus.py` |
| Sürüş paneli | `pi/static/surus-operasyon.js`, çizim `pi/static/surus-sonar.js`, yakınlık ufku `pi/static/surus-ufuk.js`; giriş “Tur ve oyunlar” sayfasında |
| İkinci telefon | `pi/static/murettebat.html`, davet `pi/static/murettebat-davet.html` |
| iPhone | `Operasyon.swift`, `SonarYuzeyi.swift`, `SonarCizimi.swift`; giriş araç sayfasında |
| Sınama | `pi/tests/test_operasyon.py`, `pi/tests/test_murettebat_web.py`, `simulasyon/tests/test_operasyon_ileti.py` |

Görüntü sonar görüşünde de akar, ekranda üstü örtülür; bu yüzden sensör susunca kamera beklemeden geri gelir. Veri bir saniye gelmezse örtü yine kalkar.
