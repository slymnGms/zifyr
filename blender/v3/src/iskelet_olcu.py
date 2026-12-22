"""Iskelet ana olculeri (bpy gerektirmez): iskelet.py ve tasiyici.py ortak kullanir."""
XL = 7.9                                    # boyuna kiris ekseni
TR = 0.30                                   # boru dis yaricapi
LON = ((9.0, 10.55), (16.5, 10.50), (33.8, 11.40), (47.4, 10.41))        # (s, z) kirilma noktalari
S_T0, S_T1, S_T2, S_T3 = 9.35, 16.45, 33.8, 44.3
ZB0 = 9.42                                  # T0 burun koprusu ekseni z
HOOPS = (19.95, 35.9)                       # on cember yan tasiyicinin (s 20.34) onunde
SILL_S = (20.0, 36.4)
SILL_Z = 2.88
ZF = dict(z=3.3, s=(5.35, 9.85), hw=3.5)    # ZONE_F (70 x 45 mm) ust yuzu, on tasiyici tablasinda
KUY = (8.6, 48.97, 2.5)                     # kuyruk ayagi: x, alt somun s, somun alt z
KUY_V = 49.23                               # kuyruk alt paneli vidasi: panelin on kenarindan (s 48.75) 4.8 mm iceride, D6.6 tornavida kulesi tam sigar


def lon_z(s):
    for (s0, z0), (s1, z1) in zip(LON, LON[1:]):
        if s <= s1:
            return z0 + (z1 - z0) * (s - s0) / (s1 - s0)
    return LON[-1][1]
