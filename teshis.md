# Araç sağlığı ve güvenliği

Beş denetim tek sayfada: **Bakım → Sınama → Araç sağlığı** (`/teshis`). Yalnız araç sahibine açıktır, Türkçe ve İngilizcedir. Araç henüz yapılmadı: hepsi **benzetimde** denendi. **(T)**: seçilmiş başlangıç değeri, araçta ölçülüp düzeltilecek.

Ortak kural: buradaki hiçbir şey araca gaz vermez, sınır gevşetmez ya da bir ayarı kendiliğinden değiştirmez. Bir bölümde hata çıkarsa sürüş sürer, hata günlüğe bir kez yazılır.

## 1. Yuvarlanma (`pi/yuvarlanma.py`)

Araç 3,6 km/sa hızdan boşa bırakılınca kaç metre gidiyor? Yol aydan aya kısalıyorsa bir yer sürtüyordur: rulman, fren ya da dişli boşluğu.

1. Zemini seç, önünde 6 metre boş yer olduğunu onayla, sınamayı başlat.
2. Sürüş ekranında 4 km/sa hızı geç, gazı bırak, araç kendiliğinden durana kadar bekle. Dön, ters yöne sür. Toplam dört sürüş.

- Gaz hep sürücüdedir. Durana kadar gaz, fren ya da belirgin direksiyon verilirse o sürüş sayılmaz ve nedeni ekranda yazar. STOP sınamayı bitirir.
- İki yönün ortalaması hafif eğimi siler. Eğim 1,5°’yi geçerse, sürüşler %25’ten çok ayrılırsa ya da hepsi aynı yöndeyse sonuç “güvenilir değil” sayılır, karşılaştırmaya girmez (T).
- Aynı zeminde, en az 14 gün önceki ve 30 güne en yakın ölçümle karşılaştırılır. Sürtünme artışı %15’i geçince “artmış”, %35’i geçince “çok artmış” (T).
- Pil doluluğu kaydedilmez; benzer dolulukta ölçmek sürücüye bırakıldı.

`pi/zemin.py` içindeki “Yuvarlanma” başka bir iştir: fren hesabı için yavaşlama ivmesini bulur.

## 2. Park sensörü sınaması (`pi/park_sina.py`)

Araç düz bir duvara 50 cm kala durur; o yöndeki sensörler üç saniye dinlenir, beklenen uzaklıkla ve birbirleriyle karşılaştırılır. Yan sensörler için araç elle çevrilir.

- Yalnız STOP basılıyken, bakım modunda ya da araç kapalıyken başlar: motor dönmez. Kilit açılırsa sınama biter.
- 3 cm’den çok sapan sensör “sapıyor”, duvara eğik bakanlarda sınır 5 cm (T). Ölçümü oynayan ya da duvarı görmeyen “kirli olabilir”, yanıt vermeyen “kablosuna bak” diye yazılır.
- Bütün sensörler birlikte kaymışsa suç araçtaki yerdedir, tek sensör suçlanmaz. Kayma 10 cm’yi geçerse araç yeniden yerleştirilir.
- Sayfa yalnız sayı önerir; düzeltmeyi sahibi Bakım → Ayarlar’dan girer. **Oradaki −5 / +2 cm sınırı aynen geçerlidir**: dışına düşen değer hiç önerilmez, çünkü fazla artı düzeltme engeli uzak gösterir. Önerilen sayı, eskisinin üstüne eklenmez, yerine yazılır.
- Sol ve sağda ikişer sensör var. İkisi ayrışırsa hangisinin doğru olduğu ancak 50 cm’nin doğru ölçülmesiyle bilinir.

Benzetimde bozuk sensör denemek için: `ZIFYR_SIM_PARK="F3:0.045,R1:fault,SRL:clear" python3 zifyr.py --sim --yetkisiz`

## 3. Hafıza kartı (`pi/kayit_saglik.py`)

Yarım dakikada bir bakılır: boş yer, araçtaki kayıtların yazma hatası, çekirdeğin saydığı dosya sistemi hatası, kartın salt okunur olması, düşük gerilim. Sayılar son yedekten beri birikir.

| Sonuç | Neden |
|---|---|
| Şimdi yedek al, kartı değiştir | Dosya sistemi hatası, salt okunur kart, süren ya da üç kez olmuş yazma hatası |
| Bakman gereken bir şey var | Boş yer 1,5 GB’ın altında, tek yazma hatası, üç kez düşük gerilim (T) |

- “Yedek al” durumunda araç dururken sürüş ekranına bir kez haber düşer.
- Sıradan SD kart kalan ömrünü bildirmez. “İyi görünüyor” yazısı yalnız belirti olmadığını söyler.
- İndirilen yedek **ayarlardır**; videolar ve sürüş kayıtları içinde yoktur.

## 4. Güvenlik günlüğü (`pi/guvenlik_gunlugu.py`)

Eşleşme, geçersiz kod, PIN ve davet denemesi, davet ve misafir, sürüş (kim, kaç dakika), STOP ve START, ayar değişikliği, güncelleme, çocuk modu.

- Kod, PIN, parola, davet anahtarı ve çerez **hiç yazılmaz**: satırın alanları sabittir, isteğin gövdesi okunmaz. Testler kayıt dosyasında bunları arar.
- 30 gün ve en çok 300 satır. Yer kalmazsa önce sıradan satırlar düşer; deneme yağmuru eşleşme satırını silemez.
- Adres yalnız eşleşme ve hatalı denemelerde yazılır. Telefon adı tarayıcının söylediğidir, kanıt değildir.
- Araç saatini bilmiyorsa satırda “Tarih bilinmiyor” yazar. Sahibi günlüğü silebilir; silme de satır olarak kalır.
- Sürüş satırı, araç bir dakika hareketsiz kalınca eklenir. Araçtaki düğme ile oyun kolu ayırt edilmez.

## 5. Kurulum denetimi (`pi/kurulum_denet.py`)

Düğmeye basınca çalışır. **Yalnız okur**: ayar değiştirmez, dosya yazmaz, ağa çıkmaz. Her bulguda tek çözüm, gerekiyorsa kopyalanacak komut yazar.

| Bakılan | “Düzelt” ne zaman |
|---|---|
| Wi-Fi parolası | Açık ya da WEP ağ; kısa, tek tür karakterli ya da bilinen sözcüklü parola |
| Şifreli bağlantı | Sunucu http ile açılmış |
| SSH | Parolayla giriş açık |
| Sistem güncellemesi | Son `upgrade` 60 günden eski (T) |
| Kart yazılımı | Kartın sürümü gerekenden eski |
| Gizli dosyalar | Eşleşme dosyasını ya da sertifika anahtarını başkaları okuyabiliyor |

Wi-Fi parolası okunabiliyorsa bellekte ölçülür ve atılır; sonuçta ve günlükte geçmez. Okunamayan şeye “iyi” değil “bilinmiyor” denir.

## Araçta denenecekler

1. Yuvarlanma: teker sensörünün 0,2 km/sa altını görüp görmediği, dört sürüşün ne kadar ayrıştığı, eşikler.
2. Park: her yönde 50 cm’de gerçek yankı; oynaklık (1,5 cm) ve sapma (3 / 5 cm) eşikleri.
3. Hafıza: Pi 5’te `vcgencmd get_throttled` ve `/sys/fs/ext4/*/errors_count` okunuyor mu.
4. Kurulum: servis kullanıcısı `nmcli -s` ile parolayı ve `sshd_config`’i okuyabiliyor mu. Okuyamazsa “bilinmiyor” görünür.

Testler: `python3 -m unittest tests.test_arac_sagligi`
