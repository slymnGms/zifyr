# Gerçek sürüş

Zifyr’i uzaktan sürerken gerçek bir arabadaki işleri sana bırakan kip. İlk parçası sinyaldir: dönmeden önce sen verirsin. **Araç henüz yapılmadı**, burada yazanlar benzetimde ve telefon demosunda denendi.

Sürüş ekleri → Ayarlar → **Gerçek sürüş** ile açılır. Varsayılan kapalıdır; kapalıyken sinyali araç direksiyondan kendi yakar ([`surus-konforu.md`](surus-konforu.md) § 7). Kip araçta saklanır, bağlanan her telefonda aynıdır.

| Parça | Ne yapar |
|---|---|
| Elle sinyal | STOP’un altındaki iki ok (yatayda hızın iki yanı, tek elde STOP’un yanı) |
| Sinyal sesi | Telefonda tık tık, oyun kolunda her yanışta hafif bir vuruş |
| Sinyalle açılan ayna | Sinyal verilen yanın aynası dönmeden önce tam açılır |
| Kör nokta uyarısı | Sinyal verilen yanda bir şey varsa kırmızı kutuda yazar, oyun kolunda iki vuruş yapar |

Her parça ayrı ayrı kapatılır.

## Sinyal nasıl çalışır

- **Kısa dokunuş** üç kez yakar, söner. Şerit değiştirir gibi.
- **Basılı tutmak** (0,35 sn) ya da o yana gerçekten dönmek sinyali açık tutar; direksiyon toplanınca kendiliğinden söner.
- Aynı yana yeniden basmak açık sinyali söndürür. Öteki yana basmak yerine geçer.
- **Vermeden dönersen sinyal yanmaz.** Sürüş özetinde “Sinyal verilen dönüş 7 / 9” diye yazar.
- STOP, kapatma ve bağlantının kopması sinyali söndürür. Dörtlü yanarken sinyal görünmez.
- **Misafir ya da çocuk sürerken ve araç kendi giderken** sinyali yine araç verir; oklar gizlenir.

## Kör nokta

Sinyal verince araç o yana bakan park sensörlerini okur. Gövdeye 45 cm’den yakın bir şey varsa (1:8’de bir şerit) o yanın aynasının altında “Sağda 24 cm” yazar. Yan kamera takılıysa oradan yaklaşan da sayılır. **Uyarının çıkmaması yanın boş olduğunu göstermez**: sensör ölçmüyor ya da göremiyor olabilir. Direksiyona ve frene dokunmaz. 45 cm masada seçildi, araçta denenecek.

## Dörtlü ve selektör

İkisi Gerçek sürüş kapalıyken de çalışır.

- **Dörtlü:** Işıklar sayfasındaki anahtar ya da kolda atadığın tuş. Gerçek sürüşte iki sinyale birden basmak da yakar. Elle yakılan dörtlü STOP’ta ve kilit açılınca sönmez; aynı yerden ya da şeritteki “Söndür” ile söner. Çarpma, devrilme ve kopmada kendiliğinden yananı bu anahtar söndürmez.
- **Selektör:** Far düğmesini ya da kolun Far tuşunu basılı tut (0,35 sn): ön ışık o sürece tam yanar. Far zaten açıksa bir an kısılıp yeniden parlar. Kısa basış eskisi gibi farı açıp kapatır. En çok 3 saniye sürer; bırakma haberi yolda kaybolsa da söner.
- **Korna** oyun kolunda da basılı tuttukça çalar.

## Klavye ve oyun kolu

Klavyede **Q** sol, **E** sağdır. Oyun kolunda kip açıkken **LB sol, RB sağ** sinyaldir; o iki tuştaki işler (hız sabitle, turbo) çubuklara basmaya geçer. Sinyali kendin başka tuşlara atadıysan ([`kumanda-ve-ekran.md`](kumanda-ve-ekran.md)) kol senin atadığın gibi kalır.

Sinyal yalnız ışıktır: direksiyona, motora ve frene dokunmaz. Açılan ayna da bir ölçüm değildir, arkada kimse olmadığını söylemez.

## Kodda nerede

Kurallar `pi/isik_ek.py` (`ElleSinyal`, `Selektor`), `pi/kor_nokta.py`, `pi/dortlu.py` ve `pi/kol_atama.py` (`etkin`), kip ve iletiler `pi/konfor.py`, panel `pi/static/surus-gercek.js`, iPhone `GercekSurus.swift` ve `SinyalKurali.swift`. Özellik anahtarı `elle_sinyal`. Sınamalar: `pi/tests/test_gercek_surus.py`, `simulasyon/tests/test_sinyal_kurali.py`, `simulasyon/tests/test_kol_kurali.py`.
