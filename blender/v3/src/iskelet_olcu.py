"""Iskelet ana olculeri (bpy gerektirmez): iskelet.py ve tasiyici.py ortak kullanir."""
XL = 7.9                                    # boyuna kiris ekseni
TR = 0.30                                   # boru dis yaricapi
LON = ((9.0, 10.55), (16.5, 10.50), (33.8, 11.40), (47.4, 10.41))        # (s, z) kirilma noktalari
S_T0, S_T1, S_T2, S_T3 = 9.35, 16.45, 33.8, 44.3
ZB0 = 9.42                                  # T0 burun koprusu ekseni z
HOOPS = (19.95, 35.9)                       # on cember yan tasiyicinin (s 20.34) onunde
SILL_S = (20.0, 36.4)
SILL_Z = 2.88
ZF = dict(z=7.85, s=(5.1, 9.6), hw=3.5)     # ZONE_F (70 x 45 mm) ust yuzu: perdenin ustunde, kablo fisleri altta, burun paneli ustte (elektrik/burun-istif.md)
TABLA_Z = 2.80                              # on tasiyici tablasinin ust yuzu
# Ek yan sira: ana borunun dis altinda ikinci boru; iki cemberin ve orta kat askisinin icinden gecer, orgu parcasiyla (frame_sira) ana boruya baglanir.
# x, z: eksen; s: borunun iki ucu; bag: orgunun ana boruya oturdugu yerler; capraz: orgunun egik cubuklari (ana boruda s, ek boruda s)
SIRA = dict(x=9.4, z=9.9, s=(19.8, 38.3), bag=(23.1, 25.5, 27.9), capraz=((23.1, 24.3), (25.5, 24.3), (25.5, 26.7), (27.9, 26.7)))
KUY = (8.6, 48.97, 2.5)                     # kuyruk ayagi: x, alt somun s, somun alt z
KUY_V = 49.23                               # kuyruk alt paneli vidasi: panelin on kenarindan (s 48.75) 4.8 mm iceride, D6.6 tornavida kulesi tam sigar


def lon_z(s):
    for (s0, z0), (s1, z1) in zip(LON, LON[1:]):
        if s <= s1:
            return z0 + (z1 - z0) * (s - s0) / (s1 - s0)
    return LON[-1][1]


# Burun paneli (tasiyici.py cizer): 60 x 22 mm + arka sag (arac -x) kosede KULAK (60 x 24,5 mm; dikme deliginin cevresi), ZONE_F'nin uzerinde duz, X9 kart-kart basligi + 3 dikme
ARA_X9 = 1.105                              # kartlar arasi: Samtec SSW govdesi 8,51 + TSW yalitkani 2,54 mm
PANEL = dict(s=(6.4, 8.6), hw=3.0, z=ZF['z'] + ARA_X9 + .16)    # ust yuzu
PANEL_KULAK = (.75, .25)                                     # kulak: en (x), boy (s); kart ekseninde x -hw'den baslar, s[1]'in arkasinda
