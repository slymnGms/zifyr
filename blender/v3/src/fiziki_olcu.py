"""Fiziksel eklerin olculeri (bpy gerektirmez): ekler.py, bosalt.py ve iskelet.py ortak kullanir. cm; x sol +, s burundan, z yukari."""
# Acil durdurma dugmesi: T2 kirisine vidali braket, guverte kapagindaki yuvarlak agizdan gorunur. Kapaga BAGLI DEGIL: kapak kablosuz acilir.
# Olculer secilen dugmenin cizimine gore degisir (fiziki-ekler.md, bolum 1); agiz = bas + 2 x pay.
ESTOP = dict(x=0.0, s=36.4,
             bas_r=1.45, bas_h=.85, boyun_r=.80, ust_h=2.06,      # IDEC XA1E-BV3U02R sinifi: bas O29, panel ustu 20,6 mm (bas kalinligi T)
             govde_r=.79, govde_h=1.50, uc_h=.45,                 # panel arkasi lehim uclariyla 19,5 mm
             gomme=.12, pay=.20)                                  # basin tepesi govde yuzeyinin 1,2 mm altinda; agiz cevresinde 2 mm
ESTOP_VIDA = [(1.75, 33.95, 11.70), (-1.75, 33.95, 11.70)]        # T2 kirisinin ust yuzu (11,68)

# Takip etiketi yuvasi: guverte kapaginin ic yuzune yapisik, kapagi alttan 2 x M2
ETIKET = dict(x=-4.0, s=39.6,
              yuvarlak=dict(r=1.60, h=.80, pay=.03),              # AirTag / Moto Tag sinifi O31,9 x 8,0 mm
              uzun=dict(boy=5.24, en=2.88, h=.80, pay=.05),       # SmartTag2 sinifi 52,44 x 28,8 x 8,0 mm (yalniz STL)
              et=.16, tavan=.12, kapak=.16)

# Yumusak tampon: on tampon panelinin ic yuzune yapisik TPU 95A katman. (x0, x1, z0, z1, derinlik) parcalari
TAMPON = dict(taban=.20, kanat=.12, pay=.02, adim=.90)

# Ceki kancasi yuvasi: sasi plakasinin arka ucunda, ustten yapisik somun plakasi; kanca alttan ayni 2 x M3 ile takilir
CEKI = dict(s=49.8, x=.70, en=2.4, boy=1.10, kal=.42)

# Burun dayamasi (basili, tek parca): iki kol, burundan gelen yuku on diferansiyel kutusuna verir. Kol 12 x 6,4 mm; ortasi (|x| < 0,6) on kamera kablosuna, disi park sensorlerine acik.
# on: yumusak tamponun 0,4 mm arkasi; arka: diferansiyel kutusunun 0,2 mm onu; tirnak: on tasiyicinin on duvarinin (s 4,75) 0,3 mm onu: govdenin ataleti de buradan gecer
DAYAMA = dict(x=(.62, 1.85), s=(1.98, 9.63), z=(1.95, 2.58), kafa=dict(x=(.50, 1.90), et=.30, z=(1.95, 3.05)), tirnak=dict(s=(4.32, 4.72), z=3.00), ayak=dict(s=(6.45, 8.5), z=1.605), vida=(1.2, 7.0))

# Alt kizak: sasinin on alt yuzunde degisen asinma parcasi (4 x M3 havsa, alttan). 2 mm: on kosede yaklasma ve bel acisini kotulestirmez
KIZAK = dict(s0=4.3, s1=19.8, en=5.6, kal=.20, rampa=1.0, vida_x=1.9, vida_s=(9.15, 18.4), somun=dict(en=4.9, boy=.80, kal=.40))

# Camur pacaligi: davlumbazin arka duvarinin teker yuzune yapisik TPU serit. s: duvarin teker yuzu; x_ust kabugun icinde kalan, x_alt taban altindaki genislik
PACALIK = dict(kal=.15, alt=.55, ust=3.05, bel=1.36,
               F=dict(s=19.38, x_ust=(10.2, 13.4), x_alt=(10.2, 15.0)), R=dict(s=51.15, x_ust=(10.2, 13.6), x_alt=(10.2, 15.0)))

# Kaldirma tutamaklari: esik kirisinin altinda, alt panelin agzindan parmak giren iki cep (yan basina). z: 1.22 panel yuzu, tavan 2.05
TUTAMAK = dict(x=(10.45, 12.85), et=.20, s=((21.95, 28.05), (29.15, 34.55)), z=(1.22, 2.05, 2.29, 2.612), kiris_x=11.727,
               vida_s=(22.9, 33.7), yastik=((21.95, 23.5), (33.1, 34.55)), kopru=((10.45, 11.15), (12.30, 12.85)), pay=.05)

# Kaput ici isigi: COB LED seridinin artan 8 pikseli (8 x 6,25 mm = 5 cm), orta kaputun ic yuzunde; kaput zincirinin son yariginin (on sag) yaninda
KAPUT_ISIK = dict(x=-5.2, s=(18.9, 23.9), en=.27, kal=.10)

# Degisebilir kamera cami: cam yatagina icten duser, iki yandaki donen mandal tutar (M2x4 mil; yarim tur gevset, mandali dik cevir). x: mandal mili cam ortasindan
CAM_MANDAL = dict(x=dict(cam_glass_front=1.90, cam_glass_rear=2.25), z=.20, kal=.10, uc=.62, en=.44, r=.25, basi=.16)

# Kit tanima (elektrik/bolge-kartlari-sema.md § 10): iki cam govdeli manyetik anahtar ARAC tarafinda, orta arka tamponun ic yuzune paralel ve x boyunca yatik.
# Miknatis yalniz kit panelinde. x / s / z: anahtarin ortasi (A solda +x, B sagda -x). n: tampon ic yuzunun iceri bakan normali, d: yuzeyde yukari.
# kay: miknatis anahtarin DIS ucunun ustunde (ortadan kacik); aralik: miknatis yuzu - anahtar ekseni. mik / cam: (yaricap, boy).
KIT_YUVA = dict(x=2.70, s=51.03, z=2.40, n=(0.0, -.769, .639), d=(0.0, .639, .769), kay=.50, aralik=.33, mik=(.30, .20), cam=(.11, 1.40), bacak=.55,
                oluk=dict(boy=2.20, ic=.13, on=.25, arka=.17, taban=.10, kenar=.30),        # U oluk: agzi iceri (n) bakar; panel tarafinda 1 mm taban
                kopru=dict(x=4.05, s=(50.45, 51.13), z=(3.50, 3.70)),                       # govde: kamera kablosu (U2) ustunden gecer, bu yuzden alcak
                yastik=dict(x=((-.47, .25), (3.20, 4.05), (-4.05, -2.80)), z=(3.92, 3.82)),  # uc tampon kolunun ALTINA yapisan yuzler; ustleri kollar gibi arkaya alcalir (on, arka)
                dikme=dict(x=(1.75, 3.65), s=(50.45, 50.72), z0=2.33),                      # olugun on duvarindan kopruye
                tirnak=dict(x=((-.47, -.27), (3.90, 4.05)), z1=4.10),                       # orta kolun sagina ve sol kolun disina dayanir (x konumu)
                dayama=dict(x=.20, s=(51.12, 51.28), z1=3.72),                              # orta pim gobeginin onune dayanir (s konumu). On yuz duz: baski bu yuzden yapilir
                tel=dict(x=.66, s=50.35, z=3.38, r=.11, r2=.07))                            # 3 x 28 AWG: pedlerden asagi, rayin altindan, koprunun ON yuzu boyunca iki yana (onden gelir, oluga ve dikmeye takilmaz)
KIT_KOD = dict(guc=('A',), hiz=('B',), gizlilik=('A', 'B'))                                  # hangi kitte hangi miknatis var (protokol.h: bit 0 = A, bit 1 = B)
KIT_PED = dict(A='KIT_A', B='KIT_B', toprak='GND')

# Fis kolu modulunun BAGLANTI YUZU (stand.py: yatak + kol + uc + tutamak). Ayni modul standa da garajin arka duvarina da takilir; YUZ DEGISMEZ, yukseklik farkini ara parca karsilar.
# s: yuzun yeri (montaj.blend y = s - 29,05), z: yuzun ortasi, LASTIGIN BASTIGI yerden. x, w: yuz uzerinde ortadan yana ve yukari. Yuz duseydir, arkaya (+s) bakar.
# erkek = ara parca (stand_direk, kol_duvar): iki pim + somun yarigi. disi = modul (stand_yatak): iki yuva + iki delik. Vida ONDEN girer.
KOL_YUZ = dict(s=60.45, z=3.60, en=6.80, boy=4.40, kirik=.50,
               flans=.70, erkek_kal=1.60,                                                    # modul flansi; ara parcanin yuz arkasindaki en az kalinligi
               vida=dict(x=2.65, w=1.10, r=.22, boy=2.0),                                    # 2 x M4x20
               somun=dict(d0=.85, d1=1.20, yari=.36),                                        # M4 somun yarigi (yandan surulur): yuzden derinlik, yari yukseklik
               pim=dict(x=2.65, w=-1.10, yari=.40, boy=.30, pay=.02),                        # 8 x 8 x 3 mm; yuva her yanda 0,2 mm genis, 0,5 mm derin
               pencere=dict(x=.90, w=(-1.90, -.85)),                                         # kablo penceresi 18 x 10,5 mm
               mil=dict(ds=-2.80, dz=2.00),                                                  # kol mili, yuzun ortasindan
               yuk=dict(stand=4.00, garaj=0.00, garaj_guc=2.00),                             # aracin zeminden kalkmasi: ara parca bunu karsilar
               pay=dict(x=.20, s=.20, z=(-.20, .275)))                                        # fisin kabul ettigi arac kaymasi (z: arac alcak / yuksek)
# Garaj ara parcasi kol_duvar: 2020 profil kirisin on yuzune (s) 2 x M5 + T somun. z: kirisin ekseni, garaj zemininden. ayar: yarigin +- payi. guc: Guc kitinde parca bir alt delikten asilir, 20 mm yukselir
KOL_DUVAR = dict(s=64.60, z=12.50, en=9.20, vida=dict(x=3.60, r=.27), ayar=.40, guc=2.00)
