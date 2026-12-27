# Tur araçları

Dört küçük araç: iki turu karşılaştırma, bölüm süreleri, kalkış ışığı, işaret avı. Hepsi telefonda **Kamera** ekranındaki bayrak simgesinden açılır (“Tur ve oyunlar”). Hiçbiri aracı kendiliğinden sürmez; STOP hepsini keser. **Gerçek araçta denenmedi, yalnız benzetimde çalıştı.**

## Bölüm süreleri

Tur oturumu açıkken her tur 3 bölüme ayrılır. İki yöntem var, oturum kapalıyken seçilir:

- **Eşit yol:** her tur kendi teker yolunun üçte birlerine bölünür. Ek levha istemez. Teker kayarsa bölüm sınırı da kayar.
- **Levhayla:** pist kenarına 13–17 numaralı levhalar sürüş sırasıyla dikilir. Daha kesindir, 1–5 levhayla 2–6 bölüm olur.

“Olası en iyi” en hızlı bölümlerin toplamıdır. Bir bölüm hiç ölçülmediyse toplam gösterilmez. Eşit yolda bölüm sayısı `config.json` → `isaret.tur.bolum_sayisi`.

## İki turu karşılaştırma

Aynı sürüşten ya da iki ayrı sürüşten iki tur seçilir. Fark, hız, gaz çizgileri ve yol izi üst üste gelir; parmağı çizgide gezdirince o noktanın değerleri okunur. Yalnız araç dururken açılır.

- Turlar zamana göre değil **yola göre** hizalanır, her tur kendi uzunluğuna ölçeklenir. Uzunluklar %5’ten fazla ayrıysa ekran söyler.
- Tur sınırı, tur sayacının geçiş kaydıyla düzeltilir. O kayıt yoksa fark 0,2 saniyeye kadar yanılabilir, ekran bunu da yazar.
- Yol izi teker ve dönüş ölçümünden hesaplanır, uzadıkça gerçek çizgiden kayar.
- Kaydında yarım saniyeden uzun boşluk olan tur seçilemez.

Kayıtları `olcum_kaydi.py` yazar (20 Hz ölçüm kaydı). Bu dosya olmadan ekran “Bu araçta sürüş ölçüm kaydı yok” der. Bağ tek yerdedir: `tur_kiyas.oku`.

## Kalkış ışığı

Beş kırmızı 0,8 saniye arayla yanar, 0,6–3 saniye arası rastgele bir beklemeyle birden söner. Sönmeden basarsan “Erken kalktın” der ve ne kadar erken olduğunu yazar; 0,10 saniyenin altı da tepki sayılmaz.

Işıklar hem telefonda hem aracın ön bandında yanar. Fren, dörtlü, sinyal, pil ve arıza ışıkları her zaman önceliklidir. Bant kapalıysa ve tek kartlı araçta ışık yalnız telefondadır.

**Süre ne kadar doğru:** ölçümü araç yapar: ışığın sönmesi ile gaz haberinin gelişi arası. Telefon–araç gidiş dönüşünün yarısı düşülür ve ekranda ayrıca yazılır; ölçülemediyse düşülmez ve “gerçeği daha kısa” denir. Telefon ekranının ve dokunmanın kendi gecikmesi (telefona göre birkaç on milisaniye) ölçülemez, sürenin içinde kalır. Oyun kolunun gecikmesi de öyle. Bu yüzden “yaklaşık” yazar; aynı telefonla yapılan denemeler kendi arasında karşılaştırılabilir.

## İşaret avı

3–10 levha dağıtılır (21–30 numaralı işaretler, ekranda 1–10). İstenirse her birine kısa bir ipucu yazılır. Araç hangi numaranın sırada olduğunu söyler; istenen levhaya 1,5 metreye kadar yaklaşınca okunur, süre işler. Başka levhayı okutursan yanlış sayılır. Aynı sayı ve sıra türünde en iyi süre saklanır. 15 dakikada kendiliğinden biter.

## Levhalar

`isaretler/bolum-13…17` ve `isaretler/av-1…10` (PDF ve SVG). Yeniden üretmek: `python3 pi/tools/isaret_bas.py`. A4’e **%100 ölçekle**, mat kâğıda bas; siyah kare 16 cm olmalı.

## Bilgisayarda deneme

```bash
cd pi && python3 zifyr.py --sim --yetkisiz --isaret-sahne av --no-gamepad
```

`av` yerine `tur` yazılırsa 14 metrelik turu dönen sahne açılır. OpenCV ve aiohttp ister.

## Araçta denenecekler

1. Kalkış ışığının gün ışığında ön bantta görünmesi, telefonla aynı anda sönmesi (ağır çekim video ile bak).
2. Aynı videodan gerçek tepki süresi: ekrandaki sayı ne kadar fazla?
3. Levhaların hızlı sürüşte, titreşimde ve gölgede okunması; 1,5 metre sınırı av için uygun mu?
4. Eşit yolda teker kaymasının bölüm sınırını ne kadar oynattığı.
5. Yol izinin birkaç turda ne kadar kaydığı.

## Açık işler

- iPhone uygulamasında bu ekranlar yok, yalnız paneldedir.
- Kamerası olmayan araçta giriş yolu yok: simge Kamera ekranındadır.
- Levha yöntemi levhaların sırasını numaradan alır; ters dizilirse bölüm eksik kalır.
