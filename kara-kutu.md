# Kara kutu ve pil süresi uyarısı

> **Durum (23 Aralık 2026): benzetimde geçti, araçta denenmedi.** Algılama eşikleri tahmindir; gerçek araçta ölçülüp ayarlanacak.

## Kara kutu

Araç son saniyeleri sürekli bellekte (RAM) tutar. Bir olay olunca öncesindeki 20 saniye ve sonrasındaki 15 saniye kalıcı kayda geçer. Olay yoksa SD karta hiçbir şey yazılmaz.

| Olay | Ne zaman |
|---|---|
| Çarpma | Yatay ivme 2,5 g’yi geçince ya da teker frenin yapamayacağı kadar hızlı durup 0,15 sn öyle kalınca. İvmeölçer varsa gövdede en az 1,5 g da aranır: tek ölçümlük hız sıçraması ve frende kilitlenen teker çarpma sayılmaz |
| Devrilme | Eğim ya da yana yatma 0,5 sn boyunca 60°’nin üstünde |
| Acil durdurma | Kartların acil durdurması ya da araç giderken STOP. Dururken basılan STOP kayıt açmaz |
| Yeni hata kodu | Uyarı ya da kritik kod. Aynı kod 60 sn içinde yeniden kayıt açmaz; açılışın ilk 6 sn’sinde görünenler sayılmaz |
| Elle | Sürüş ekranında **Sakla** ya da klavyede R. Kendiliğinden yıldızlanır |
| Beklenmedik kapanma | Araç giderken güç kesildiyse, bir sonraki açılışta USB bellekten kurtarılır |

Çarpma ve devrilme iki yoldan gelir: kara kutunun kendi ölçümü ve iç olay yolu (`pi/olaylar.py`, konum ve hareket modülü yayınlar). Aynı olay bir kez yazılır; o modül durursa kara kutu kendi ölçümüyle sürer. Olay yolundaki öbür adlar (patinaj, yokuş, sınır…) kayıt açmaz.

Art arda gelen olaylar aynı kayda eklenir (en çok 120 sn). Saniyede 20 ölçüm (hız, gaz, fren, direksiyon, 12 mesafe, akım, gerilim, hücreler, sıcaklıklar, ivme, dönme, eğim, GPS, etkin kodlar), 5 ön ve 2 arka kamera karesi saklanır. Hepsi aynı saati kullanır.

### Nereye yazılır

1. **USB bellek**, takılıysa. exFAT ya da FAT32 olmalı, adı **ZIFYR** olmalı. Başka adlı belleğe dokunulmaz.
2. Yoksa **SD kart**: `~/.local/share/zifyr/kayit`.

Kayıt sırasında USB bellek çekilirse kayıt, öncesiyle birlikte SD karta baştan yazılır.

**Sınır:** Yalnız SD kart varken pil çarpmayla aynı anda koparsa o ana ait kayıt kalmaz, çünkü tampon RAM’dedir. USB bellek takılıyken araç hareket hâlindeyse son 30–40 saniye bellekte de döner; güç kesilince yalnız son 1–2 saniyenin kaybolması beklenir (araçta denenecek).

### Yer açma

Kota USB’de 8 GB, SD’de 512 MB. Yer gerekince önce hata kodu ve acil durdurma, sonra çarpma, devrilme ve beklenmedik kapanma kayıtları silinir; her grupta en eskiden başlanır. **Yıldızlı kayıtlar hiç silinmez.** Yalnız yıldızlılar kaldıysa ekran yer kalmadığını söyler.

### Ekranda

**Tanılama → Kayıtlar:** liste, bellek durumu ve **Güvenle çıkar**. Kayda dokununca görüntü, zaman çizgisi, olaylar ve o andaki değerler açılır. “Önde görülen” süzgeci ön kamerada kişi, hayvan, araç, bisiklet ya da top görülen kayıtları seçer; yalnız etiket yazılır ([`nesne-tanima.md`](nesne-tanima.md)). 3D tekrar, video ve bilgisayara aktarma: [`kayit-tekrar.md`](kayit-tekrar.md). **Ham veri** (kamera yoksa **Telefona indir**) bir zip verir: `olcum.csv`, `olaylar.txt` ve kareler. Silinen kayıt 10 saniye **Geri al** ile döner. Arızalar sekmesinde kaydı olan kodun yanında **Kaydı aç** çıkar.

Kayıtlarda konum ve kamera görüntüsü vardır; araç bunları hiçbir yere göndermez. Paneli açabilen herkes kayıtları da görebilir.

### Sürüşü etkilemez

Sürüş döngüsü yalnız RAM’e yazar; dosya işleri ayrı bir iş parçacığındadır. Bellek yavaşlarsa ya da donarsa eski kareler tampondan düşer, eksik kısım kayıtta belirtilir, sürüş sürer. Dosyalar yalnız sona eklenir ve her parçanın sağlama toplamı vardır; yarım kalan dosya açılışta sağlam yerine kadar kurtarılır.

## Pil süresi

Pilin yanında kalan süre yazar. Uyarı gelince renk ve yazı birlikte değişir, sürüş ekranının üstünde şerit çıkar.

| Kademe | Koşul (hangisi önce gelirse) |
|---|---|
| Dönüşe geç | 6 dakikadan az, %25’ten az ya da hücre 3,5 V altında |
| Hemen dur | 2 dakikadan az, %10’dan az ya da hücre 3,3 V altında |

- Süre, son sürüşün yaklaşık bir dakikalık ortalama tüketiminden hesaplanır. Araç dururken düşen akım süreyi şişirmez.
- İlk 20 saniyelik sürüşten önce, ölçüm yokken ve şarjda süre yazmaz. Akım ölçülmüyorsa uyarı yalnız yüzdeye bakar.
- Kademe koşul 4 sn sürerse değişir; geri dönmesi için eşiğin 2 dakika ve %5 üstünde 15 sn kalması gerekir.
- Bu yalnız bir göstergedir. Hücre 3,3 V’a inince gücün Hız 1’e sınırlanması aynen durur.

## Ayarlar ve kod

`pi/config.json` içinde `kayit`, `pi/araclar/zifyr.json` içinde `pil_sure`. Kaydı kapatmak için `kayit.acik: false`.

| Dosya | Görevi |
|---|---|
| `pi/kara_kutu.py` | Dosya biçimi, depolar, yazıcı |
| `pi/kara_kutu_bag.py` | Ölçüm alma, olay algılama, `/kayit/…` adresleri |
| `pi/pil_sure.py` | Kalan süre ve kademe |
| `pi/static/surus-kayit.js` | Kayıtlar sekmesi ve izleme ekranı (öbür parçalar `kayit-tekrar.md` içinde) |

`install.sh`, ZIFYR adlı belleği `/mnt/zifyr-kayit` klasörüne bağlayan satırı `/etc/fstab` dosyasına ekler.

Benzetimde kayıtlar geçici klasördeki `zifyr-benzetim-kayit/sd` içine yazılır; yanına `usb` klasörü açılırsa bellek takılmış sayılır.

## Araçta denenecekler

1. Çarpma eşiği: bozuk zeminde ve sert frende yanlış kayıt açıyor mu? Hafif çarpmayı kaçırıyor mu?
2. Pil kablosunu giderken çekmek: kayıt bir sonraki açılışta geliyor mu, dosya sağlam mı?
3. USB belleği takma, güvenle çıkarma ve giderken çekme.
4. Pi’nin işlemci yükü ve iki kamerayla kare hızı.
5. Pilin iç direnci (`ic_direnc_ohm`) ve tam boşalmaya kadar süre tahmininin sapması.
6. Pi’nin saati: ağ ve RTC pili yokken tarih yanlış olabilir.
