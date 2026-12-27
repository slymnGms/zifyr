# -*- coding: utf-8 -*-
"""Arıza bulma oyunu (../egitim.md): bir parça gizlice "bozulur", öğrenci arıza kodlarından ve ölçümlerden bulur.

YALNIZ BENZETİMDE açılır. Araca hiçbir şey yazmaz: gösterdiği kodlar bu sınıfın içindedir; telemetriye, arıza geçmişine ve ayarlara dokunmaz.
Ölçüm değerleri öğretmek içindir, bu araçtan okunmaz. Gizli parça oyun bitene kadar telefona gönderilmez."""
import secrets

BEDAVA, OLCUM, YANLIS = 2, 8, 25         # ilk iki ölçüm bedava; sonraki her ölçüm ve her yanlış tahmin bu kadar puan götürür

OLC = {                                  # ölçüm: (adı, nasıl ölçülür, sağlam araçtaki değer)
    "pil": ("Pil gerilimi", "Güç kartının girişinde, voltmetreyle", "11,8 V"),
    "servo6": ("Servo hattı", "Servo fişinin kırmızı ve siyah telinde", "6,0 V"),
    "servo_sinyal": ("Servo sinyali", "Direksiyonu çevirirken sinyal telinde", "Darbe var, genişliği değişiyor"),
    "can": ("CAN direnci", "Güç kapalı, CANH ile CANL arasında", "60 Ω"),
    "kart_arka": ("Arka kartın beslemesi", "Arka kartın güç girişinde", "11,8 V"),
    "fan_v": ("Ön fan beslemesi", "Fan fişinde, fan açıkken", "11,7 V"),
    "fan_el": ("Ön fan elle", "Güç kapalı, pervaneyi parmağınla çevir", "Rahat dönüyor"),
    "f2_v": ("F2 sensörünün beslemesi", "Sensör fişinde", "5,0 V"),
    "f2_yer": ("F2 sensörünün yüzü", "Gözle bak", "Temiz ve kuru"),
    "hall": ("Hall sensörü", "Tekeri elle çevirirken çıkış telinde", "0 ile 3,3 V arasında gidip geliyor"),
    "motor": ("Motor sargısı", "Güç kapalı, motor telleri arasında", "Üçü de aynı, çok düşük direnç"),
}
ARIZA = {                                # parça: (adı, kodları, sağlamdan farklı ölçümler, açıklama)
    "pil": ("Pil boşalmış", ["P-010"], {"pil": "10,3 V", "kart_arka": "10,3 V", "fan_v": "10,2 V"}, "Üç hücreli pilde 10,5 V altı boş demektir. Pili şarj et."),
    "servo_guc": ("Servo güç hattı", ["P-052", "C-010"], {"servo6": "0 V"}, "Servoya sinyal gidiyor ama 6 V yok. Servo sağlam, güç hattı kesik."),
    "servo": ("Direksiyon servosu", ["C-010"], {}, "Servoya hem 6 V hem sinyal geliyor, yine de dönmüyor. Geriye servonun kendisi kalır."),
    "servo_kablo": ("Servo sinyal kablosu", ["C-010"], {"servo_sinyal": "Darbe yok"}, "Güç var, sinyal yok: servo ne yapacağını bilmiyor."),
    "can": ("Arka kartın CAN kablosu", ["U-033", "U-034"], {"can": "120 Ω"}, "Hattın iki ucunda 120 Ω direnç vardır, birlikte 60 Ω ölçülür. 120 Ω görüyorsan bir uç kopuktur."),
    "kart_guc": ("Arka kartın güç kablosu", ["U-033"], {"kart_arka": "0 V"}, "Kart susuyor ama CAN hattı sağlam. Karta güç gelmiyor."),
    "fan": ("Ön fan", ["P-061", "P-067"], {"fan_el": "Takılıyor, zor dönüyor"}, "Fana güç geliyor ama pervane sıkışmış. Fan dönmeyince ön kart ısınıyor."),
    "fan_kablo": ("Ön fanın kablosu", ["P-061", "P-067"], {"fan_v": "0 V"}, "Fan elle rahat dönüyor, fişinde ise gerilim yok."),
    "f2": ("F2 park sensörü", ["C-062"], {}, "Besleme var, yüzü temiz, yine de yanıt yok. Geriye sensörün kendisi kalır."),
    "f2_kablo": ("F2 sensörünün kablosu", ["C-062"], {"f2_v": "0 V"}, "Sensöre 5 V gelmiyor."),
    "f2_kir": ("F2 sensörünün yüzü kirli", ["C-062", "C-073"], {"f2_yer": "Çamur var"}, "Çamur sesi keser. Yumuşak bezle sil."),
    "hall": ("Hall sensörü", ["P-031"], {"hall": "Hep 0 V"}, "Kod “teker dönmüyor” der ama teker dönüyor; dönüşü sayan sensör susmuş."),
    "motor": ("Motor teli", ["P-031"], {"motor": "Biri kopuk, direnç sonsuz"}, "Üç telden biri kopunca motor titrer ama dönmez."),
}


class ArizaOyunu:
    def __init__(self, dtc, sec=secrets.choice):
        self.dtc, self.sec = dtc, sec
        self.gizli = self.once = None
        self.olculen, self.yanlis, self.sonuc = [], [], None

    @property
    def acik(self):
        return self.gizli is not None

    def basla(self):
        self.gizli = self.sec([k for k in ARIZA if k != self.once])
        self.once, self.olculen, self.yanlis, self.sonuc = self.gizli, [], [], None

    def kapat(self):
        self.gizli = self.sonuc = None
        self.olculen, self.yanlis = [], []

    def puan(self):
        return max(0, 100 - OLCUM * max(0, len(self.olculen) - BEDAVA) - YANLIS * len(self.yanlis))

    def olc(self, ne):
        if not self.acik or self.sonuc:
            return "Önce yeni bir arıza başlat."
        if not isinstance(ne, str) or ne not in OLC:
            return "Böyle bir ölçüm yok."
        if ne not in self.olculen:
            self.olculen.append(ne)

    def tahmin(self, ne):
        if not self.acik or self.sonuc:
            return "Önce yeni bir arıza başlat."
        if not isinstance(ne, str) or ne not in ARIZA:
            return "Böyle bir parça yok."
        if ne in self.yanlis:
            return "Bunu zaten denedin."
        if ne == self.gizli:
            self.sonuc = "buldu"
        else:
            self.yanlis.append(ne)

    def goster(self):
        """Öğrenci pes etti: yanıt açılır, puan sıfırdır."""
        if self.acik and not self.sonuc:
            self.sonuc = "gosterildi"

    def ozet(self):
        parcalar = [{"id": k, "ad": a[0]} for k, a in ARIZA.items()]
        if not self.acik:
            return {"acik": False}
        ad, kodlar, fark, neden = ARIZA[self.gizli]
        return {"acik": True, "kodlar": [{"kod": k, "metin": self.dtc[k][0]} for k in kodlar], "puan": 0 if self.sonuc == "gosterildi" else self.puan(), "bedava": max(0, BEDAVA - len(self.olculen)),
                "olcumler": [{"id": k, "ad": a, "nasil": n, **({"deger": fark.get(k, iyi), "saglam": iyi} if k in self.olculen else {})} for k, (a, n, iyi) in OLC.items()],
                "parcalar": parcalar, "yanlis": self.yanlis, "sonuc": self.sonuc and {"tur": self.sonuc, "id": self.gizli, "ad": ad, "neden": neden}}
