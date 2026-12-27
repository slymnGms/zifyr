# Sürüş tekrarı, video, özet ve bilgisayara aktarma

> **Durum (23 Aralık 2026): benzetimde geçti, araçta denenmedi.** Gerçek telefon, gerçek kamera ve ev Wi-Fi’siyle de denenmedi.

Kayıtların ne zaman açıldığı ve nereye yazıldığı [`kara-kutu.md`](kara-kutu.md) içinde.

## Sürüş tekrarı

**Tanılama → Kayıtlar**, bir kayda dokun, **3D**.

- Araç kayıttaki hız, direksiyon, gaz ve frenle yeniden yürür. Engel gören sensörler aracın çevresinde yay olarak, olay anı yerde kırmızı halka olarak görünür.
- Zaman çizgisini sürükle ya da oynat. Yanındaki iki düğme önceki ve sonraki olaya atlar. **Görünüş** bakış yönünü değiştirir.
- Çizilen yol hızdan ve dönüşten hesaplanır, zamanla kayar; aracın haritadaki yeri değildir. Kayıtta boşluk varsa yol uydurulmaz.
- Yalnız izlenir. Kayıt açıkken bu ekran araca sürüş komutu olarak hep sıfır gönderir. Klavyedeki boşluk tuşu (STOP) çalışır.

## Videoda hız ve g

**Ön** ya da **Arka** görüntüde **Hız ve g** açılıp kapanır. **Videoyu indir** aynı yazıyı videoya da koyabilir. Yazı izleyen cihazda çizilir ve video orada hazırlanır; araç yalnız saklı kareleri gönderir. Bu yüzden hazırlama kayıt kadar sürer (yaklaşık 35 saniye) ve ekran açık kalmalıdır. Tarayıcıya göre MP4 ya da WebM çıkar. Araç yürürse kare alma bekler.

g değeri son 0,2 saniyenin en büyüğüdür; ortalama alınsa çarpma görünmezdi.

## Sürüş özeti

Kapat’a basınca ya da sürüş ekranından çıkınca, araç durunca bir kez açılır: yol, hareket süresi, en yüksek hız, harcanan pil ve olaylar. **Tamam** ile geçilir. Kaydı hazır olan olaya dokununca kayıt açılır.

- 5 saniyeden kısa yeni sürüşte açılmaz. Sayaç START’ta sıfırlanır.
- Yol yalnız teker sensöründen gelir. Sensör yoksa “Yol ölçülmedi” yazar. Gazdan tahmin edilen hız “Tahmini” diye işaretlenir.
- Koruma uyarısı (açık kalan araç, saklama) önce gelir; özet onu bekler, açık kayıt penceresi kapanır.
- Özet saklanmaz; araç yeniden başlayınca silinir.

## Bilgisayara aktarma

1. Aracı ve bilgisayarı aynı Wi-Fi’ye bağla, bilgisayarın tarayıcısında aracın adresini aç.
2. İlk seferde araçtaki düğmeyle kod açıp bilgisayarı eşleştir.
3. **Tanılama → Kayıtlar → Bilgisayara aktar**. Yeni kayıtlar ya da hepsi tek zip olarak iner.

Kayıtlara soru sormak için: [`saglik-gecmisi.md`](saglik-gecmisi.md) § 7.

Zip’i robot araçlarının okuduğu MCAP biçimine çevirmek için: [`program/mcap_aktar.md`](program/mcap_aktar.md).

**Neden bu yol:** Bilgisayara program, ortak klasör ya da araca bilgisayar parolası gerekmez. Var olan sahip girişi yeter, araç hiçbir yere kendisi bağlanmaz. SMB, SSH ya da kendiliğinden eşitleme yeni parola ve açık kapı isterdi.

- Yalnız sahip, yalnız yerel ağdan ve yalnız araç dururken başlatır. Misafir göremez.
- İndirme bağlantısı bir kez, bir dakika içinde ve yalnız isteyen oturumda çalışır.
- Araç yürürse, iptal edilirse ya da bilgisayar 30 saniye veri almazsa aktarma kesilir. Tarayıcı inişi başarısız gösterir; baştan başlatılır.
- Araçtaki kayıtlar silinmez. Hangi kayıtların alındığını o tarayıcı hatırlar. Araç dosyanın gönderildiğini bilir, diske kaydedildiğini bilemez: silmeden önce zip’i aç.
- Bağlantı `http`’dir, şifreli değildir. Güvendiğin ev ağında kullan; kayıtlarda konum ve görüntü vardır.

## Dosyalar

| Dosya | Görevi |
|---|---|
| `pi/surus_ozet.py` | Özet sayaçları |
| `pi/kayit_aktar.py` | Aktarma adresleri |
| `pi/static/surus-hesap.js` | Yol, ara değer, hız ve g hesabı |
| `pi/static/surus-tekrar.js` | 3D sahne |
| `pi/static/surus-video.js` | Videoyu tarayıcıda hazırlama |
| `pi/static/surus-aktar.js` | Video ve aktarma pencereleri |
| `pi/static/surus-ozet.js` | Özet ekranı |
| `pi/static/uc/` | three.js r170 (MIT) kopyası; araçta internet olmayabilir |

3D modelin araçtaki kopyası `pi/static/uc/model/` içindedir: güncelleme paketi yalnız `pi` klasörünü taşır. Aslı `assets/model`; model değişince `python3 -B panel/uret.py` kopyayı yeniler, test eski kalanı yakalar. Testler: `tests/test_kayit_tekrar.py`, `test_surus_ozet.py`, `test_kayit_aktar.py`.

## Araçta denenecekler

1. Dönüş ve ivme yönleri: araç sola dönünce tekrar da sola dönüyor mu?
2. iPhone ve Android’de 3D akıcılığı ve video hazırlama.
3. Ev Wi-Fi’sinde büyük aktarmanın hızı, Pi’nin yükü ve araç yürüyünce kesilmesi.
4. Yolun ve en yüksek hızın metreyle ölçülenle farkı.
