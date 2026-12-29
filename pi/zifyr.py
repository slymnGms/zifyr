#!/usr/bin/env python3
"""Zifyr: Raspberry Pi 5 kumanda sunucusu (1:8 GT şasi sürümü, Blender v3 ölçüleri).

Ne yapar:
  * Pi'ye Bluetooth ile eşleşmiş oyun kolunu okur (evdev).
  * Direksiyon servosu ve ESC'yi ANA KART (ESP32-S3, USB) üzerinden sürer (Ackermann, gerçek araba gibi); eski yol PCA9685.
    Bütçe yapısı için 4WD TT motor şasi + TB6612 ("drive": "tank") hâlâ desteklenir.
  * 12 park sensörüyle (4 ön, 4 yan, 4 arka; bölge kartlarından CAN ile) yol koridoruna bakan, kademeli frenleyen
    çarpışma asistanı (uyarı / yavaşla / fren / dur), dönüşte iç yan uyarısı,
    INA226 ile ana hatta gerilim / akım / güç / harcanan mAh, hoparlörden türbin sesi,
    PCA9685 kanallarından 12 ışık kanalı ve efektleri (uyanış, hız göstergesi, turbo, viraj, acil fren, park).
  * ANA KART'tan (ya da eski ESP32 sensör kutusundan): GPS konum, ivmeölçer + jiroskop (eğim, yalpa, g kuvveti),
    orta diferansiyeldeki hall sensörüyle gerçek hız ve kilometre.
  * Park modu: kuyruktaki füme camın arkasındaki kamera, rehber çizgileri ve mesafeye göre hızlanan bip.
  * http://zifyr.local:8080 adresinde gösterge paneli: ön/arka kamera, hız, batarya, tüketim,
    harita, park radarı, eğim göstergesi, şarj kartı (manyetik port: evre, sınır, port ışığı, kapak).
  * Başlat / Durdur (güç durumu: off / boot / on / shut): kapalıyken sürüş kilitli, ışıklar kilit nabzında.
  * Güvenlik: tarayıcı komutu 0,5 sn gelmezse, kol koparsa ya da kilit açıksa araç durur;
    açılışta ESC 3 sn nötrde bekler (süreyi kart tutar); batarya kesme geriliminin altına inince güç sınırlanır.

Komutlar:
  python3 zifyr.py                 sunucu (servis bunu çalıştırır)
  python3 zifyr.py --sim           donanımsız deneme: önde sanal duvar, asistan kademeleri günlüğe yazılır
  python3 zifyr.py --check         donanım öz testi
  python3 zifyr.py --center-servo  servoyu ortala (kolu takarken)
  python3 zifyr.py --calibrate-esc ESC'ye nötr / tam ileri / tam geri sinyali ver
  python3 zifyr.py --eslestir      yeni sahip telefonu için tek kullanımlık kod aç (düğme ve ekran yoksa; servis çalışırken)
  python3 zifyr.py --guc-kes 15    ANA KART'a "15 sn sonra gücü kes" der (kapanış betiği çağırır)
"""
import argparse
import asyncio
import collections
import colorsys
import copy
import json
import logging
import math
import os
import re
import shutil
import signal
import ssl
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))      # yan modüller, betik başka klasörden açılınca da bulunsun
import arac                                                   # noqa: E402  (araç profili: araclar/, beyin.md)
import arac_sesi                                              # noqa: E402  (motor sesi, korna, alarm: arac-sesi.md)
from arac_sesi import Turbine                                 # noqa: E402
import ozellik                                                # noqa: E402  (hangi özellik bu araçta var)
import gizlilik                                               # noqa: E402  (kameraların önündeki perde: cekimler.md)
import ag_kamera                                              # noqa: E402  (kameralar ağdan: kamera-modulu.md)
import fpv_kamera                                             # noqa: E402  (FPV kaputu: fpv.md)
import usb_kart                                                # noqa: E402  (laptopun modemi kart sayılmaz)
import yan_kamera                                             # noqa: E402  (yan aynalar: dikiz-ayna.md)
import kara_kutu_bag                                          # noqa: E402
import disk                                                   # noqa: E402  (küçük dosyaları kesintiye dayanıklı yazma: koruma.md § 12)
import dusme                                                  # noqa: E402  (düşme algılama: dusme-algilama.md)
import kamera_temiz                                           # noqa: E402  (kirli kamera: kamera-temizligi.md)
import nobet                                                  # noqa: E402  (nöbet: nobet-modu.md)
import surus_ozet                                             # noqa: E402
import duyu_kaybi                                             # noqa: E402  (sürerken kaybolan sensör: koruma.md § 9)
import karakter                                               # noqa: E402  (sürüş karakteri: surus-karakteri.md)
import yerler                                                 # noqa: E402
import titresim                                               # noqa: E402
import koruma as koruma_ayar                                  # noqa: E402  (koruma.ayar, kart_paketi: koruma.md)
import kurulum                                                # noqa: E402  (araç kurulumu ve durma sınamaları: araclar/README.md)
import kumanda                                                # noqa: E402  (profil, kol ataması, gecikme: kumanda-ve-ekran.md)
from pil_sure import PilSure                                  # noqa: E402
import dortlu                                                 # noqa: E402  (çarpma, devrilme, kopma: dörtlü)
import surucu_yardim                                          # noqa: E402  (devrilme, çarpma, konum: konum-ve-hareket.md)
import foto                                                   # noqa: E402
import isik_ek                                                # noqa: E402
import isik_karakter
import beyin_bagi                                             # noqa: E402  (beyin kartı: ESP32 Pi'nin 40'lı ucunda, UART; bolge/beyin-bagi.md)
import isik_sade                                              # noqa: E402  (tek kartlı araçta far, stop, sinyal, geri: bolge/sade-isik.md)
import konfor                                                 # noqa: E402  (hız sabitleme, otomatik far, ölçüm, fotoğraf: surus-konforu.md)

log = logging.getLogger("zifyr")
HERE = Path(__file__).resolve().parent

# --- Varsayılan ayarlar (öncelik: bunlar < araclar/<arac>.json < config.json) -------------------
DEFAULTS = {
    # Araç profili. donanim: takılı parçalar; yazan parça susarsa arıza, yazmayan parça "yok" (arıza, kilit ve kod üretmez).
    # Buradaki değerler Zifyr'indir; başka araçta donanım boş başlar, takılı olan profilde yazılır (arac.py).
    "arac": "zifyr",
    "kimlik": {"ad": "Zifyr", "sinif": "tam", "olcek": "1:8"},
    "donanim": {"kartlar": ["F", "M", "R"], "kamera": {"on": True, "arka": True}, "teker_hizi": True, "imu": True, "gps": True,
                "pil_olcumu": True, "sarj": True, "isik": ["far", "fren", "sinyal", "geri", "serit"]},
    "isik_cikis": {},                          # tek kartlı araçta lamba pinleri: {"far": {"pin": 7, "pwm": true}} (isik_sade.py)
    # Başlangıçta takılmayan parçalar (mimari-tur3.md § 2b). Aynı adlar: elektrik/netlist.json, blender/v3/moduller.json.
    # false: bölge kartları o pimi okumaz / sürmez; panelde düğmesi, satırı, arıza kodu ve otomatik kuralı yoktur.
    "opsiyon": {"sht40": False, "su": False, "kapak_algi": False, "sarj_kapak_servo": False,
                "yuzgec_servo": False, "hava_freni": False, "kalkan": False, "ses": False,
                "dusme": False, "yan_kamera": False, "fpv_kaput": False},    # fpv_kaput: ön kaputun yerine FPV kaputu, kamerası Pi'nin CSI girişinde (fpv_kamera.py) · yan_kamera: iki yan ayna (yan_kamera.py) · dusme: merdiven / masa kenarı (dusme.py); yerleşim ölçüleri isteğe bağlı "dusme" bölümünde
    # Oyun donanımı (../kapisma.md). radyo: ön kartta zone_f_oyun yazılımı var (ek parça istemez). ir_alici: iki kızılötesi alıcı takılı.
    "kapisma": {"radyo": False, "ir_alici": False},
    # İlk deneme kipi: gövde, sensör ve özel kart yokken aracı ilk kez sürmek için. Yalnız burada açılır (ya da --ilk-deneme).
    # ileri / geri: gaz tavanı (%15'ten yukarı yazılsa da %15 sayılır), turbo yok, asistan "yok" görünür.
    # kartlar: araçta gerçekten olan bölge kartları. Listedeki kart susarsa sürüş yine kilitlenir (can.offline_locks_drive);
    # listede olmayan kart "takılı değil" sayılır. M (ANA KART) her zaman şarttır.
    "ilk_deneme": {"acik": False, "ileri": 0.12, "geri": 0.12, "kartlar": ["F", "M", "R"]},
    "kit": "yok",                   # takılı kit (notlar/modlar.md): yok | guc | hiz | gizlilik | oto. Panelleri sensör kapatır: KIT_KAPALI.
                                    # oto: arka karttaki kit tanıma pedlerinden okunur (R_KIT; anahtarlar takılı olmalı), okunana kadar "yok" sayılır
    # Araçta ölçülmüş değerler: ad → tarih. --olc ve --yaz doldurur. Burada olmayan değerin yerine güvenli tarafı kullanılır
    # (OLCUM) ve gaz Garaj sınırını geçmez.
    "olculdu": {},
    "esc_ac": "role",               # role: ESC'yi GÜÇ KARTI'ndaki röle açar | elle: düğmesine sen basarsın
    "kol_sessizlik_s": 2.0,         # Pi'ye bağlı kol gaz basılıyken bu süre hiç olay yollamazsa gaz kesilir (Bluetooth kopması geç anlaşılır)
    "drive": "car",                 # car: servo + ESC (1:8 GT şasi) | tank: TB6612 + 4 TT motor | yok: yalnız kamera, motor çıkışı yok
    "modes": [                      # ileri güç sınırları; D-pad / 1-2-3 ile seçilir
        {"name": "Hız 1", "limit": 0.15},
        {"name": "Hız 2", "limit": 0.30},
        {"name": "Hız 3", "limit": 0.55},
    ],
    "default_mode": 0,
    "boost_extra": 0.15,            # turbo basılıyken eklenen güç
    "reverse_limit": 0.45,
    "steer_center_us": 1500, "steer_range_us": 400, "steer_invert": False,
    "steer_left_us": None, "steer_right_us": None,      # bakım ekranında ölçülen uçlar (ayar.py); null: steer_range_us
    "steer_expo": 0.35,             # orta bölgede hassas direksiyon
    "steer_speed_reduction": 0.30,  # hızlanınca direksiyon açısını azalt
    "steer_speed_kaynak": "hiz",    # hiz: gaz komutu ile ölçülen hızdan büyük olana bakar; gaz: yalnız gaz komutuna (25 Aralık öncesi)
    "esc_neutral_us": 1500, "esc_range_us": 500, "esc_invert": False,
    "pca_address": 64, "ina_address": 65, "i2c_bus": 1,
    "power_sensor": "ina226",       # ina226: ana hat (motor + elektronik), ina219: eski yapı, yalnız gerilim
    # GÜÇ KARTI'ndaki şönt (elektrik/kartlar.md): 0,5 mΩ, ± 164 A. IN+ pil tarafında: çekilen akım +, şarj −
    # (can.charge.current_sign −1). Şönt pil ile bütün hatların arasında: şarj akımını da görür. Eski 20 A modül: 0.002
    "shunt_ohm": 0.0005,
    "battery_mah": 5000,
    "pca_channels": {"steer": 0, "esc": 1},     # PCA9685 yalnız direksiyon ve ESC; ışıklar ESP32-S3'te
    # Işıklar: 5 V adreslenebilir COB şerit (WS2812B uyumlu, her piksel ayrı), 4 zincir, toplam 288 piksel
    # (70 + 56 + 112 + 50, Blender v3). counts şeritte kesilen piksel sayıları: V bandı yarısı, hava girişi,
    # kaput yarığı kolları (5 yarık), solungaç çıtası (3 çıta), eşik, yüzgeç (6 sabit + 14 bıçak), stop yarısı,
    # pah, köşe (sol, sağ). Modelle değişirse tools/web_model.sh'i de çalıştır; 3d.html veriyi oradan alır.
    # lines: iki ayrı 5 V hattı, sınır UBEC anma akımının %80'i; aşan hat yalnız kendi piksellerini kısar.
    # Eski tek "max_amps" anahtarı yalnız lines yoksa (lines: null) toplam sınır olarak okunur.
    # transport: can = üç bölge kartı (aşağıdaki "can" bölümü) | esp32 = eski tek ışık denetleyicisi (USB; PCA9685'li yapı)
    "leds": {"port": "auto", "transport": "can",
             "lines": [{"name": "A", "chains": [0, 1], "max_amps": 8.0},
                       {"name": "B", "chains": [2, 3], "max_amps": 12.0}],
             "counts": {"v": 26, "intake": 18, "hood": [6, 6, 6, 6, 4], "gill": 6, "sill": 18, "fin": 20,
                        "tail_center": 21, "tail_chamfer": 4, "tail_tri": [0, 0]}},
    "lights": {"wake": True, "idle_after_s": 6.0, "drl": 0.35, "tail": 0.15},
    # Bölge kartları (leds.transport = can). interface: kopru = ANA KART'taki ESP32-S3 USB ↔ CAN köprüsü (bridge_port: auto ya da
    # /dev/serial/by-id/...); direksiyon, ESC, GPS, IMU, hall ve pil ölçümü de oradan gelir. socketcan = Pi'ye bağlı MCP2515 +
    # PCA9685 (yedek yol B). CAN 500 kbit/s. led_fps: hedef kare hızı;
    # led_budget: LED karelerinin kullanabileceği bant payı (aşılırsa kare atlanır); keyframe_s: tam kare yenileme aralığı;
    # hat: yazılmaz = usb. "uart" = ESP32 Pi'nin seri hattında: tek kartlı araçta beyin kartı, üç kartlı araçta Pi şeridi (beyin_bagi.py, bolge/beyin-bagi.md).
    # offline_locks_drive: bir kart susarsa sürüş kilitlenir; segments: null = CAN_SEGMENTS (bolge/src/harita.h ile aynı).
    "can": {"channel": "can0", "interface": "kopru", "bridge_port": "auto", "bitrate": 500000, "led_fps": 30, "led_budget": 0.5,
            "keyframe_s": 2.0, "offline_locks_drive": True, "segments": None,
            # Şarj (Tesla tarzı manyetik port, araçta şarj devresi yok): present_pin = fişin "takılı" pimi (BCM, şaside;
            # null: bağlı değil → durum bilinmez, kilit çalışmaz). Durum INA226'dan: akım > charging_a = şarj ediyor
            # (gerilim < cv_v sabit akım, üstü sabit gerilim), akım < charging_a ve gerilim ≥ full_v = doldu,
            # gerilim > fault_v, hücre ortalaması < cell_min_v ya da sıcaklık temp_min_c…temp_max_c dışı = hata.
            # current_sign: şarj akımının INA226'daki yönü (−1: IN+ pil tarafında, şarj eksi okunur). limit_pct: şarj sınırı
            # (limits'ten biri); harici şarj cihazını Pi durduramaz, sınıra gelince "fişi çek" der. cell_max_v: tek hücre üst sınırı. r_int_ohm: paket iç direnci
            # (şarj sırasında gerilimden yüzde hesabı için). Köprüde fiş, hücreler ve pil sıcaklığı ANA KART'tan gelir;
            # temp_zone: pil NTC'si yoksa yerine okunan bölge havası (yalnız sht40 açıkken; null: yok).
            "charge": {"present_pin": None, "active_low": True, "current_sign": -1, "charging_a": 0.1, "cv_v": 12.45,
                       "full_v": 12.5, "fault_v": 12.65, "cell_min_v": 3.0, "cell_max_v": 4.25, "temp_min_c": 0.0, "temp_max_c": 45.0,
                       "limit_pct": 80, "limits": [55, 80, 100], "r_int_ohm": 0.03, "temp_zone": None, "settle_s": 2.0,
                       "state_file": "~/.config/zifyr/charge.json"}},
    # Park sensörleri (12): arka aks referanslı konum (m; f ileri, r sağa, z yerden), a açı (derece, 0 ileri, + sağa),
    # zone + ch: bağlı olduğu bölge kartı ve kanalı (park-sensorleri.md § 7; eski trig / echo GPIO yolu kalktı)
    "sonars": [
        {"id": "F1", "zone": "F", "ch": 0, "f": 0.408, "r": -0.126, "a": -35.0, "z": 0.033, "tilt": 3.1},
        {"id": "F2", "zone": "F", "ch": 1, "f": 0.449, "r": -0.049, "a": -15.0, "z": 0.031, "tilt": 3.1},
        {"id": "F3", "zone": "F", "ch": 2, "f": 0.449, "r": 0.049, "a": 15.0, "z": 0.031, "tilt": 3.1},
        {"id": "F4", "zone": "F", "ch": 3, "f": 0.408, "r": 0.126, "a": 35.0, "z": 0.033, "tilt": 3.1},
        {"id": "SFL", "zone": "M", "ch": 0, "f": 0.233, "r": -0.134, "a": -82.0, "z": 0.065, "tilt": -6.7},
        {"id": "SRL", "zone": "M", "ch": 1, "f": 0.120, "r": -0.133, "a": -105.0, "z": 0.065, "tilt": -5.1},
        {"id": "SRR", "zone": "M", "ch": 2, "f": 0.120, "r": 0.133, "a": 105.0, "z": 0.065, "tilt": -5.1},
        {"id": "SFR", "zone": "M", "ch": 3, "f": 0.233, "r": 0.134, "a": 82.0, "z": 0.065, "tilt": -6.7},
        {"id": "R1", "zone": "R", "ch": 0, "f": -0.072, "r": -0.132, "a": -152.3, "z": 0.057, "tilt": 0.8},
        {"id": "R2", "zone": "R", "ch": 1, "f": -0.077, "r": -0.070, "a": -170.0, "z": 0.057, "tilt": 0.9},
        {"id": "R3", "zone": "R", "ch": 2, "f": -0.077, "r": 0.070, "a": 170.0, "z": 0.057, "tilt": 0.9},
        {"id": "R4", "zone": "R", "ch": 3, "f": -0.072, "r": 0.132, "a": 152.3, "z": 0.057, "tilt": 0.8},
    ],
    # Ateşleme: 3 dilim × slice_ms; timeout_s: bir karttan bu süre PARK_DIST gelmezse sensörleri "bilinmiyor" (C-06x);
    # timeout_locks_drive: o durumda sürüş kilitlensin mi (false: yalnız o yönde en düşük mod sınırına inilir)
    "park_sensors": {"range_m": 1.5, "slice_ms": 12.5, "timeout_s": 0.2, "timeout_locks_drive": True, "alternate": True, "jitter": True,
                     # duzelt_m: her ölçümden düşülür. Süzgeç gecikmesi mesafeyi ≈ 1,7–3,4 cm fazla okutur (--olc mesafe ile ölç).
                     # ring_limit_us: çınlama sınırı; bundan uzun çınlama "çok yakın" sayılır (--olc cinlama; null: kartın 1800'ü)
                     "duzelt_m": 0.035, "ring_limit_us": None},
    # Hazır 1:8 GT şasi (Hobao Hyper GTS-e sınıfı), aks aralığı 329 mm, iz 265 mm, teker 100 mm (Blender v3).
    # Arka akstan: front_m burun ucuna, rear_m yüzgeç uçlarına; arka park sensörleri tamponda, uçların ≈ 4,5 cm önünde.
    # half_width_m: gövde yarı genişliği (body_half_m 16,3 cm) + 5 cm pay (yol koridoru; 3d.html AS.hw ile aynı)
    "geometry": {"wheelbase_m": 0.329, "front_m": 0.455, "rear_m": 0.121, "half_width_m": 0.213, "body_half_m": 0.163,
                 "max_steer_deg": 24, "v_full_mps": 8.0},
    # range_m: sensör menzili (park sensörleri 1,5 m; güvenli hızı bu belirler, ≈ 13 km/sa). sensor_cone_deg: sensörün
    # yatay yarı konisi. wall_tol_m: yön kestiriminde "aynı duvar" toleransı. warn_m: gidiş yönündeki engel bundan yakınsa
    # "uyarı" kademesi (fren yok). coast_mps2: geri viteste gaz kesilince aracın kendi yavaşlaması (ESC geri giderken fren
    # yapmaz; durma yolu v² / 2a baştan düşülür). side_warn_m: dönüşte iç yan uyarısı; turn_deg: "dönüş" eşiği.
    "assist": {"enabled": True, "stop_m": 0.25, "soft_mps2": 1.5, "firm_mps2": 6.0, "react_s": 0.12,
               "esc_brake_mps2": 9.0, "brake_max": 1.0, "range_m": 1.5, "sensor_cone_deg": 35.0, "wall_tol_m": 0.03,
               "warn_m": 1.2, "coast_mps2": 0.7, "side_warn_m": 0.35, "turn_deg": 4.0},
    # Güç (Başlat / Durdur; 3d.html ile aynı durumlar). start_locked: sunucu açılınca araç kapalı (kilitli) başlasın mı;
    # show: açılış ışık gösterisi (kapalıysa ışıklar 0,6 sn'de yumuşakça yanar); boot_s / shut_s: sekans süreleri.
    "power": {"start_locked": False, "show": True, "boot_s": 3.2, "wake_s": 0.5, "shut_s": 2.0},
    # Hava freni (3d.html mechAuto ile aynı): on_mps üstünde sert fren (gaz ≤ brake_t ya da asistan fren / dur) açar;
    # fren bırakılınca (gaz > release_t ve asistan freni yok) ya da off_mps altında kapanır.
    "airbrake": {"on_mps": 3.0, "off_mps": 1.0, "brake_t": -0.5, "release_t": -0.2},
    "camera": "auto",               # auto | csi | usb | ag (kamera modülü, ag_kamera.py; ön, arka ve yan kameralar ağ kablosundan)
    "usb_device": "",               # boşsa Pi'ye doğrudan bağlı ilk UVC kamera (kamera kartında ön kamera); sabit olsun diye /dev/v4l/by-path/... yaz
    "usb_copy": False,              # True: kameranın MJPEG'ini olduğu gibi aktar (daha az işlemci)
    "rear_camera": "auto",          # auto: kamera kartının arka portu, kart yoksa ikinci UVC kamera | "" kapalı | /dev/v4l/by-path/...
    "rear_flip": False,
    # Park modu: arka kamera görüntüsüne çizilen yer çizgileri için kameranın konumu
    "park": {"auto": True, "reverse_limit": 0.12, "forward_limit": 0.15,
             "cam_height_m": 0.096, "cam_tilt_deg": 15, "cam_hfov_deg": 110, "beep": True},
    # ESP32 sensör kutusu: USB seri, satır başına bir JSON
    "esp32": {"port": "auto", "baud": 115200, "pulses_per_rev": 6.62, "wheel_d_m": 0.100},
    # Konum / eğim / tekerlek hızının geldiği yol. source: usb = ESP32 sensör kutusu | kart = ANA KART üstündeki ICM-42688-P
    # (I2C), MAX-M10S (UART) ve GÜÇ KARTI'ndan gelen hall hattı (GPIO) | kopru = ANA KART ESP32'si (MPU-6050, GPS, hall)
    # | auto = leds.transport "can" değilse usb; can.interface "kopru" ise kopru, değilse kart.
    # gnss_baud: sırayla denenir (modülün açılış hızı yazılım sürümüne göre değişebilir). hall_pin: BCM, düşen kenar.
    "nav": {"source": "auto", "imu_address": 104, "gnss_port": "/dev/ttyAMA0", "gnss_baud": [38400, 9600, 115200], "hall_pin": 17},
    # Sürüş karakteri (karakter.py, surus-karakteri.md). ayar: ölçülen zemin sayıları, {"kaygan": {"asistan": {"firm_mps2": 1.2}}}
    "yaris": {"acik": True},         # Zifyr Yarış (yaris_bag.py): kod girilene kadar boşta; false: uçlar hiç açılmaz
    "karakter": {"ayar": {}, "state_file": "~/.config/zifyr/karakter.json", "titresim_file": "~/.config/zifyr/titresim.json"},
    # Sürücü profilleri ve kol ataması bu klasöre yazılır (kumanda.py)
    "kumanda": {"dizin": "~/.config/zifyr"},
    # Sürüş konforu: yalnız değiştirilecek sayılar yazılır; varsayılanlar ve açıklamaları konfor.py VARSAYILAN'da
    "konfor": {},
    "sound": True, "volume": 0.35,
    "battery_cells": 3, "low_cell_v": 3.5, "cutoff_cell_v": 3.3,
    # Hücre cutoff_cell_v altında stop_s kalırsa (ya da dip_cell_v altında 2 sn) motor durur; pil değişene kadar açılmaz.
    # 3 × 3,2 = 9,6 V: GÜÇ KARTI'nın donanım kesmesi (≈ 7,5 V, araç sürerken kapanır) son çaredir, yazılım ondan çok önce durur.
    # Pil temp_stop_c üstünde sürüş kilitlenir, 5 °C soğuyunca açılır.
    "battery_stop_s": 10.0, "dip_cell_v": 3.2, "battery_temp_stop_c": 60.0,
    # GÜÇ KARTI ısısı (elektrik/guc-karti-sema.md): pencere_s ortalaması surekli_a'yı ya da akım tepe_s boyunca tepe_a'yı aşarsa
    # gaz yavaşça kısılır; ortalama birak_a'nın altına inince yavaşça geri açılır. INA226 yoksa bu koruma çalışmaz.
    "akim_koruma": {"surekli_a": 30.0, "pencere_s": 30.0, "tepe_a": 50.0, "tepe_s": 15.0, "birak_a": 20.0},
    # I2S pinleriyle çakışmasın diye: 4, 7–13, 20, 22, 25 (tank yapısında şarj fiş pimi 22'yi kullanma)
    "tank": {"pwma": 12, "ain1": 22, "ain2": 25, "pwmb": 13, "bin1": 20, "bin2": 4, "stby": 7,
             "head": 8, "brake": 9, "accent": 10, "max_duty": 0.6},
}
DEADZONE = 0.10
WS_TIMEOUT = 0.5
KAPANIS_S = 3.0           # kapanışta açık istekler (kamera akışı, indirme) en çok bu kadar beklenir
ARM_SECONDS = 2.0


BIRAK_ESIK = 0.05                # bunun altındaki gaz "bırakıldı" sayılır
ILK_TAVAN = 0.15                 # ilk deneme kipinde gaz tavanı ayarla da bunu geçemez
KITLER = {"yok": "takılı kit yok", "guc": "Güç kiti", "hiz": "Hız kiti", "gizlilik": "Gizlilik kiti"}
# Kitin panelleri arkasında kalan sensör yönleri (notlar/modlar.md): ölçmüyor sayılır, asistan o yönü görmez
KIT_KAPALI = {"yok": (), "guc": (), "hiz": ("rear",), "gizlilik": ("front", "rear")}
# Arka kartın kit tanıma pedleri (bolge/src/protokol.h Kit): PANEL_STAT 3. bayt, alt 2 bit bu sıranın indeksi, bit 7 "okundu"
KIT_KOD = ("yok", "guc", "hiz", "gizlilik")
KITF_OKUNDU = 0x80
KIT_OTO = "oto"                  # config → kit: pedlerden oku
# Araçta ölçülecek değerler: ad → (config bölümü, en az, en çok, birim, ne, ölçülmemişken kullanılan güvenli değer)
OLCUM = {
    "v_full_mps": ("geometry", 3.0, 25.0, "m/sn", "tam gazdaki hız", lambda v: max(v, 14.0)),        # 18 dişle yüksüz 13,2
    "esc_brake_mps2": ("assist", 0.5, 12.0, "m/sn²", "ESC tam fren ivmesi", lambda v: min(v, 5.0)),
    "coast_mps2": ("assist", 0.1, 5.0, "m/sn²", "gaz kesilince yavaşlama", lambda v: min(v, 0.5)),
    "steer_center_us": (None, 1300, 1700, "µs", "direksiyon ortası", None),
    "ring_limit_us": ("park_sensors", 400, 4000, "µs", "park sensörü çınlama sınırı", None),
    "duzelt_m": ("park_sensors", 0.0, 0.10, "m", "park sensörü mesafe düzeltmesi", None),
}
HIZ_OLCUMLERI = ("v_full_mps", "esc_brake_mps2", "coast_mps2")


def olculmemis(cfg, adlar=tuple(OLCUM)):
    return [ad for ad in adlar if ad not in cfg["olculdu"]]


def etkin_ayar(cfg):
    """Sürüşte kullanılan kopya: ölçülmemiş değerlerin yerine güvenli tarafları (hız yüksek, fren zayıf varsayılır)."""
    out = dict(cfg, geometry=dict(cfg["geometry"]), assist=dict(cfg["assist"]))
    for ad in olculmemis(cfg):
        bolum, guvenli = OLCUM[ad][0], OLCUM[ad][5]
        if guvenli:
            out[bolum][ad] = guvenli(out[bolum][ad])
    return out


def mod_kmh(pilot, sim, turbo=False):
    """Her hız modunun en yüksek hızı (km/sa). Tam gaz hızı ölçülmediyse None: telefon tahmini sayı göstermez."""
    if not sim and "v_full_mps" in pilot.olculmemis:
        return None
    c, ust = pilot.cfg, pilot._ilk_tavan("ileri") if getattr(pilot, "algisiz", None) else 1.0
    return [round(min(ust, m["limit"] + (c["boost_extra"] if turbo else 0.0)) * c["geometry"]["v_full_mps"] * 3.6) for m in c["modes"]]


def _ayar_kat(cfg, user):
    for k, v in user.items():
        if k.startswith("_"):
            continue
        if k == "assist" and isinstance(v, bool):            # eski config.json: "assist": true
            cfg[k]["enabled"] = v
        elif isinstance(v, dict) and isinstance(cfg.get(k), dict):
            _merge(cfg[k], v)
        else:
            cfg[k] = copy.deepcopy(v)


def load_config(path, ad=None):
    """DEFAULTS < araç profili < config.json. ad: --arac bayrağı (config.json'daki "arac" yerine)."""
    cfg = copy.deepcopy(DEFAULTS)
    user = arac.oku(path) if path and Path(path).exists() else {}
    cfg["arac"], profil, dosya = arac.sec(user, path, ad)
    if dosya is None:                                        # eski sürümden güncellenen araç: profil dosyası daha yok
        log.info("araclar/%s.json yok, Zifyr'in yazılımdaki değerleri kullanılıyor", cfg["arac"])
    if cfg["arac"] != arac.ZIFYR:
        cfg["donanim"], cfg["sonars"] = copy.deepcopy(arac.BOS_DONANIM), []
    _ayar_kat(cfg, profil)
    _ayar_kat(cfg, {k: v for k, v in user.items() if k != "arac"})

    def yer(bolum):
        return "config.json" if bolum in user or dosya is None else f"araclar/{cfg['arac']}.json"
    if set(cfg["opsiyon"]) != set(OPSIYONLAR + OPSIYON_EK + OPSIYON_PI) or not all(isinstance(v, bool) for v in cfg["opsiyon"].values()):
        raise ValueError(f"{yer('opsiyon')} → opsiyon: yalnız " + ", ".join(OPSIYONLAR + OPSIYON_EK + OPSIYON_PI) + " (true / false)")
    dusme.ayarla(cfg)
    nobet.ayarla(cfg)
    if cfg["kit"] not in KITLER and cfg["kit"] != KIT_OTO:
        raise ValueError(f"{yer('kit')} → kit: " + ", ".join([*KITLER, KIT_OTO]))
    k = cfg["akim_koruma"]
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in k.values()) \
            or not (0 < k["birak_a"] < k["surekli_a"] < k["tepe_a"] and k["pencere_s"] > 0 and k["tepe_s"] > 0):
        raise ValueError(f"{yer('akim_koruma')} → akim_koruma: 0 < birak_a < surekli_a < tepe_a, süreler sıfırdan büyük olmalı")
    if cfg["esc_ac"] not in ("role", "elle"):
        raise ValueError(f"{yer('esc_ac')} → esc_ac: role ya da elle")
    k = cfg["ilk_deneme"].get("kartlar")
    if not isinstance(cfg["ilk_deneme"]["acik"], bool) or not isinstance(k, list) or "M" not in k or not set(k) <= {"F", "M", "R"}:
        raise ValueError("config.json → ilk_deneme: acik true / false; kartlar F, M, R'den seçilir, M şart")
    if not isinstance(cfg["olculdu"], dict) or not set(cfg["olculdu"]) <= set(OLCUM):
        raise ValueError(f"{yer('olculdu')} → olculdu: yalnız " + ", ".join(OLCUM))
    if any("trig" in u or "zone" not in u for u in cfg["sonars"]):
        raise ValueError(f"{yer('sonars')} → sonars eski GPIO biçiminde (trig / echo). Yeni biçim: id, zone, ch, f, r, a "
                         "(park-sensorleri.md § 7); satırı silersen varsayılan 12 sensör kullanılır.")
    arac.denetle(cfg, yer)
    return cfg


def config_yaz(path, degerler, tarih=None):
    """Ölçülen değerleri araç profiline (eski düzende config.json'a) yazar: önce yedek, sonra yalnız o sayılar değişir (açıklamalar ve düzen kalır).
    Dönüş: yedeğin yolu. Sınır dışı değer ya da beklenmeyen dosya düzeni: ValueError, dosya değişmez."""
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    user = json.loads(text)
    olculdu = dict(user.get("olculdu") or {})
    for ad, v in degerler.items():
        if ad not in OLCUM:
            raise ValueError(f"{ad} bilinmiyor. Yazılabilenler: {', '.join(OLCUM)}")
        bolum, lo, hi, birim = OLCUM[ad][:4]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            raise ValueError(f"{ad} = {v}: {lo}–{hi} {birim} arasında olmalı, yazılmadı")
        yeni = json.dumps(v)
        hedef = re.compile(r'("%s"\s*:\s*)(-?[\d.]+(?:[eE][-+]?\d+)?|null)' % ad)
        if len(hedef.findall(text)) == 1:
            text = hedef.sub(lambda m: m.group(1) + yeni, text)
        elif bolum and re.search(r'^  "%s"\s*:\s*\{' % bolum, text, re.M):
            text = re.sub(r'^(  "%s"\s*:\s*\{)' % bolum, lambda m: f'{m.group(1)}"{ad}": {yeni}, ', text, count=1, flags=re.M)
        else:
            text = text.replace("{", "{\n  " + (f'"{bolum}": {{"{ad}": {yeni}}},' if bolum else f'"{ad}": {yeni},'), 1)
        olculdu[ad] = tarih or time.strftime("%Y-%m-%d")
    satir = '"olculdu": ' + json.dumps(olculdu, ensure_ascii=False)
    text, n = re.subn(r'"olculdu"\s*:\s*\{[^{}]*\}', lambda m: satir, text)
    if not n:
        text = text.replace("{", "{\n  " + satir + ",", 1)
    son = json.loads(text)
    for ad, v in degerler.items():
        bolum = OLCUM[ad][0]
        if (son[bolum] if bolum else son)[ad] != v or son["olculdu"].get(ad) is None:
            raise ValueError(f"{ad} {path.name} dosyasına yazılamadı, dosya değişmedi")
    yedek = path.with_name(f"{path.name}.yedek-{time.strftime('%Y%m%d-%H%M%S')}")
    k = 1
    while yedek.exists():
        k += 1
        yedek = path.with_name(f"{path.name}.yedek-{time.strftime('%Y%m%d-%H%M%S')}-{k}")
    shutil.copy2(path, yedek)
    disk.yaz(path, text)
    return yedek


def _merge(base, over):
    """İç içe sözlükleri birleştirir (can.charge gibi alt bölümler kısmen yazılabilsin); liste ve değerler yerine geçer."""
    for k, v in over.items():
        if k.startswith("_"):
            continue
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = v


def clamp(v, lo=-1.0, hi=1.0):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return 0.0
    return max(lo, min(hi, float(v)))


def expo(x, e):
    return (1 - e) * x + e * x ** 3


# --- I2C aygıtları --------------------------------------------------------
def open_bus(n):
    try:
        from smbus2 import SMBus
    except ImportError:
        from smbus import SMBus  # python3-smbus
    return SMBus(n)


class PCA9685:
    """16 kanal PWM. Servo/ESC için µs, LED için 0..1 doluluk."""

    def __init__(self, bus, addr=0x40, freq=50):
        self.bus, self.addr = bus, addr
        self._w(0x00, 0x10)                                   # uyku
        prescale = round(25_000_000 / (4096 * freq)) - 1
        self._w(0xFE, prescale)
        self._w(0x00, 0x20)                                   # uyan + otomatik artış
        time.sleep(0.005)
        self._w(0x01, 0x04)                                   # totem-pole çıkış
        self.freq = 25_000_000 / (4096 * (prescale + 1))

    def _w(self, reg, val):
        self.bus.write_byte_data(self.addr, reg, val)

    def duty(self, ch, d):
        d = clamp(d, 0.0, 1.0)
        if d >= 0.999:
            data = [0x00, 0x10, 0x00, 0x00]                   # tam açık
        elif d <= 0.001:
            data = [0x00, 0x00, 0x00, 0x10]                   # tam kapalı
        else:
            off = int(d * 4095)
            data = [0x00, 0x00, off & 0xFF, off >> 8]
        self.bus.write_i2c_block_data(self.addr, 0x06 + 4 * ch, data)

    def pulse_us(self, ch, us):
        self.duty(ch, us * self.freq / 1_000_000)

    def off_all(self):
        self.bus.write_i2c_block_data(self.addr, 0xFA, [0x00, 0x00, 0x00, 0x10])


class INA219:
    def __init__(self, bus, addr=0x41):
        self.bus, self.addr = bus, addr

    def volts(self):
        raw = self.bus.read_word_data(self.addr, 0x02)
        raw = ((raw & 0xFF) << 8) | (raw >> 8)                # bayt sırası ters gelir
        return (raw >> 3) * 0.004


class INA226:
    """Ana hattaki şönt: gerilim, akım (motor dahil), güç. Ölçü sınırı ± 81,92 mV: 0,5 mΩ ile ± 164 A, adım 5 mA.
    İşaret: IN+ pil, IN− yük tarafında: pilden çekilen +, şarj −."""

    def __init__(self, bus, addr=0x41, shunt_ohm=0.0005):
        self.bus, self.addr, self.shunt = bus, addr, shunt_ohm
        # 16 örnek ortalama, 1,1 ms dönüşüm, sürekli şönt + hat ölçümü
        self.bus.write_word_data(self.addr, 0x00, self._swap(0x4527))

    @staticmethod
    def _swap(w):
        return ((w & 0xFF) << 8) | (w >> 8)

    def _read(self, reg):
        return self._swap(self.bus.read_word_data(self.addr, reg))

    def volts(self):
        return self._read(0x02) * 0.00125

    def amps(self):
        raw = self._read(0x01)
        raw = raw - 0x10000 if raw & 0x8000 else raw
        return raw * 2.5e-6 / self.shunt


# --- Sürüş arka uçları ----------------------------------------------------
class CarDrive:
    """Servo (direksiyon) + ESC (gaz). out_t, out_s: -1..1."""

    def __init__(self, pca, cfg):
        self.pca, self.cfg = pca, cfg
        self.ch = cfg["pca_channels"]
        self.neutral()

    def set(self, t, s):
        c = self.cfg
        yol = c["steer_right_us" if s >= 0 else "steer_left_us"] or c["steer_range_us"]
        s = -s if c["steer_invert"] else s
        t = -t if c["esc_invert"] else t
        self.pca.pulse_us(self.ch["steer"], c["steer_center_us"] + s * yol)
        self.pca.pulse_us(self.ch["esc"], c["esc_neutral_us"] + t * c["esc_range_us"])

    def neutral(self):
        self.pca.pulse_us(self.ch["steer"], self.cfg["steer_center_us"])
        self.pca.pulse_us(self.ch["esc"], self.cfg["esc_neutral_us"])

    def close(self):
        self.neutral()


class SurusYok:
    """Sürüş çıkışı olmayan araç (drive "yok"): araca hiçbir komut gitmez, araç kendi kumandasıyla sürülür."""

    def set(self, t, s):
        pass

    def neutral(self):
        pass

    def close(self):
        pass


class TankDrive:
    """4 TT motorlu şasi: aynı taraftaki iki motor birlikte, TB6612 ile."""

    def __init__(self, cfg):
        from gpiozero import DigitalOutputDevice, Motor
        p = cfg["tank"]
        self.max = p["max_duty"]
        self.stby = DigitalOutputDevice(p["stby"], initial_value=True)
        self.left = Motor(p["ain1"], p["ain2"], enable=p["pwma"], pwm=True)
        self.right = Motor(p["bin1"], p["bin2"], enable=p["pwmb"], pwm=True)

    def set(self, t, s):
        l, r = t + s * 0.45, t - s * 0.45
        m = max(1.0, abs(l), abs(r))
        for motor, v in ((self.left, l / m * self.max), (self.right, r / m * self.max)):
            if v > 0.02:
                motor.forward(v)
            elif v < -0.02:
                motor.backward(-v)
            else:
                motor.stop()

    def neutral(self):
        self.set(0, 0)

    def close(self):
        self.neutral()
        self.stby.off()


class SimDrive:
    def __init__(self):
        self._last = (None, 0.0)

    def set(self, t, s):
        cur, now = (round(t, 2), round(s, 2)), time.monotonic()
        if cur != self._last[0] and (now - self._last[1] > 0.25 or cur == (0.0, 0.0)):
            self._last = (cur, now)
            log.info("çıkış  gaz %+.2f  direksiyon %+.2f", t, s)

    def neutral(self):
        self.set(0, 0)

    def close(self):
        pass


# --- Işıklar: adreslenebilir COB şeritler ------------------------------------
# Her LED ayrı yönetilir. Şeritler 4 veri hattına (zincire) bölünür; ESP32-S3 ışık denetleyicisi
# Pi'den USB ile gelen piksel karelerini basar (esp32/zifyr_leds). Sağ = +z = direksiyonda s > 0.
CHAIN_NAMES = ("ön", "kaput", "yanlar", "arka")
V_SPLIT = 0.69                          # V bandında pahın başladığı |u| (Blender v3: dıştaki 8 piksel pahta)
TAIL_SPLIT = 0.8605                      # stopta orta bant / pah sınırı (orta 21, pah 3 piksel)
WHITE, RED, AMBER = (1.0, 0.9, 0.8), (1.0, 0.03, 0.01), (1.0, 0.38, 0.0)


def _centers(n):
    return [(k + 0.5) / n for k in range(n)]


def led_layout(c):
    """Şerit sırasıyla pikseller: zincir başına (bölge, taraf, sıra, t, u) listesi. Blender v3 modeliyle aynı
    (blender/v3/src/isiklar.py → LED_chain*, 3d.html bunu assets/model/zifyr_v3.json'dan okur).
    t: bölge içinde 0..1 (V bandı ve stop: ortadan dışa, kaput: uç→dış, solungaç: alt→üst, eşik: ön→arka,
    yüzgeç: ön→uç, ilk 6 piksel sabit kısımda, kalan 14 dönen bıçakta). u: soldan (-1) sağa (+1) konum."""
    ch = [[], [], [], []]
    # 0 ön: V bandı sağ pah ucundan ortaya, ortadan sol uca; sonra hava girişi soldan sağa
    us = _centers(c["v"])
    ch[0] += [("v", 1, 0, u, u) for u in reversed(us)] + [("v", -1, 0, u, -u) for u in us]
    ch[0] += [("intake", 0, 0, 0.0, -1 + 2 * x) for x in _centers(c["intake"])]
    # 1 kaput: beş yarık; her yarıkta sol kol dış→uç, sağ kol uç→dış (kol boyu yarığa göre)
    for i, n in enumerate(c["hood"]):
        ts = _centers(n)
        ch[1] += [("hood", -1, i, t, 0.0) for t in reversed(ts)] + [("hood", 1, i, t, 0.0) for t in ts]
    # 2 yanlar: sol solungaçlar, eşik, yüzgeç (sabit + bıçak); kuyruk altından geçip sağda tersi
    left = []
    for i in range(3):
        left += [("gill", -1, i, t, 0.0) for t in _centers(c["gill"])]
    left += [("sill", -1, 0, t, 0.0) for t in _centers(c["sill"])]
    left += [("fin", -1, 0, t, 0.0) for t in _centers(c["fin"])]
    ch[2] = left + [(z, 1, i, t, u) for (z, _, i, t, u) in reversed(left)]
    # 3 arka: sol köşe, sol pah, orta bant, sağ pah, sağ köşe
    tri = c["tail_tri"] if isinstance(c["tail_tri"], (list, tuple)) else (c["tail_tri"], c["tail_tri"])
    cham = [TAIL_SPLIT + (1 - TAIL_SPLIT) * x for x in _centers(c["tail_chamfer"])]
    mid = [TAIL_SPLIT * x for x in _centers(c["tail_center"])]
    ch[3] += [("tail", -1, 2, 1.0, -1.0)] * tri[0]
    for side in (-1, 1):
        us = sorted(cham + mid, reverse=side < 0)
        ch[3] += [("tail", side, 1 if u > TAIL_SPLIT else 0, u, side * u) for u in us]
    ch[3] += [("tail", 1, 2, 1.0, 1.0)] * tri[1]
    return ch


# --- Kullanıcı ışık ayarları: ana anahtar, hazır modlar, bölge ve piksel (3D sayfa ve sürüş ekranı aynı JSON) ---
LED_ZONES = ("v", "intake", "hood", "gill", "sill", "fin", "tail")
LED_FX = ("auto", "solid", "breath", "chase", "blink", "scan", "cycle")
_ZDEF = {"v": "#fff1e0", "intake": "#ff6000", "hood": "#fff1e0", "gill": "#fff1e0", "sill": "#ff1408", "fin": "#ff1408", "tail": "#ff1408"}


def _zs(fx, color, level=1.0, on=True):
    return {"on": on, "fx": fx, "color": color, "level": level}


LED_PRESETS = {
    "auto": {"name": "Otomatik", "note": "Işıklar sürüşe göre değişir: hız, gaz, fren, viraj, turbo, park.",
             "zones": {z: _zs("auto", _ZDEF[z]) for z in LED_ZONES}},
    "steady": {"name": "Sabit", "note": "Hepsi sabit ve kısık; sürüşte yalnız fren ve uyarılar değişir.",
               "zones": {"v": _zs("solid", "#fff1e0", 0.35), "intake": _zs("solid", "#ff6000", 0.3, False),
                         "hood": _zs("solid", "#fff1e0", 0.3), "gill": _zs("solid", "#fff1e0", 0.5),
                         "sill": _zs("solid", "#ff1408", 0.45), "fin": _zs("solid", "#ff1408", 0.45),
                         "tail": _zs("solid", "#ff1408", 0.3)}},
    "show": {"name": "Gösteri", "note": "Vitrin için: tarayıcılar, akışlar ve nefes, sürekli döner.",
             "zones": {"v": _zs("scan", "#fff1e0"), "intake": _zs("chase", "#ff6000", 0.8), "hood": _zs("chase", "#fff1e0"),
                       "gill": _zs("breath", "#fff1e0", 0.8), "sill": _zs("chase", "#ff1408"), "fin": _zs("chase", "#ff1408"),
                       "tail": _zs("scan", "#ff1408")}},
    "park": {"name": "Park", "note": "Eşikler zemine beyaz ışık verir, stop dörtlü flaşör gibi amber yanıp söner.",
             "zones": {"v": _zs("solid", "#fff1e0", 0.25), "intake": _zs("solid", "#ff6000", 1.0, False),
                       "hood": _zs("solid", "#fff1e0", 0.3, False), "gill": _zs("solid", "#fff1e0", 0.5, False),
                       "sill": _zs("solid", "#fff1e0", 0.8), "fin": _zs("breath", "#ff1408", 0.4), "tail": _zs("blink", "#ff6000")}},
    "stealth": {"name": "Gizli", "note": "Yalnız stop bandı kısık yanar; fren ve uyarılar yine çalışır.",
                "zones": {**{z: _zs("auto", _ZDEF[z], 1.0, False) for z in LED_ZONES}, "tail": _zs("auto", _ZDEF["tail"], 0.5)}},
}
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def default_led_user():
    return {"v": 1, "power": True, "bright": 1.0, "safety": True, "preset": "auto",
            "zones": copy.deepcopy(LED_PRESETS["auto"]["zones"]), "px": {}}


def sanitize_led_user(d, keys):
    """Tarayıcıdan gelen ayarı doğrular; tanınmayan alanları atar, bozuk değerde varsayılanı kullanır."""
    u = default_led_user()
    if not isinstance(d, dict):
        return u
    u["power"] = bool(d.get("power", True))
    u["safety"] = bool(d.get("safety", True))
    try:
        u["bright"] = clamp(float(d.get("bright", 1.0)), 0.05, 1.0)
    except (TypeError, ValueError):
        pass
    u["preset"] = d.get("preset") if d.get("preset") in LED_PRESETS else "custom"
    zones = d.get("zones") if isinstance(d.get("zones"), dict) else {}
    for z in LED_ZONES:
        src, dst = zones.get(z), u["zones"][z]
        if not isinstance(src, dict):
            continue
        dst["on"] = bool(src.get("on", True))
        if src.get("fx") in LED_FX:
            dst["fx"] = src["fx"]
        if isinstance(src.get("color"), str) and _HEX.match(src["color"]):
            dst["color"] = src["color"].lower()
        try:
            dst["level"] = clamp(float(src.get("level", 1.0)), 0.0, 1.0)
        except (TypeError, ValueError):
            pass
    px = d.get("px") if isinstance(d.get("px"), dict) else {}
    u["px"] = {k: (v if v == "off" else v.lower()) for k, v in px.items()
               if k in keys and isinstance(v, str) and (v == "off" or _HEX.match(v))}
    return u


def _hex_rgb(h):
    return (int(h[1:3], 16) / 255, int(h[3:5], 16) / 255, int(h[5:7], 16) / 255)


def _fx_level(fx, pos, now):
    if fx == "breath":
        return 0.15 + 0.85 * (0.5 + 0.5 * math.sin(now * math.tau / 3))
    if fx == "chase":
        return 1.0 if (pos * 2 - now * 0.9) % 1.0 < 0.3 else 0.12
    if fx == "blink":
        return 0.04 if int(now * 2) % 2 else 1.0
    if fx == "scan":
        x = 1 - abs(((now * 0.6) % 1.0) * 2 - 1)
        return 0.06 + 0.94 * math.exp(-((pos - x) / 0.09) ** 2)
    return 1.0


def _ease(x):
    x = clamp(x, 0.0, 1.0)
    return 1 - (1 - x) ** 3


def _scale(col, k):
    return (col[0] * k, col[1] * k, col[2] * k)


def _mix(a, b, k):
    return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k)


class LightShow:
    """Piksel efektleri (0..1 RGB). Donanımdan bağımsız; sim'de de çalışır. 3D sayfa aynı kuralları uygular.

    Uyanış: V bandı ortadan dışa yanar, kaput yarıkları önden arkaya ve uçtan dışa tutuşur, solungaçlar
    aşağıdan yukarı dolar, kırmızı eşik önden arkaya akar, yüzgeç kenarları uca koşar, stop ortadan açılır.
    Sürüş: kaput yarıkları hız göstergesi (uçtan dolar), eşikte hızla akan çizgiler, yüzgeçler gazla uca dolar.
    Turbo: yarıklarda önden arkaya ok akışı, solungaçlarda dalga, eşik ve yüzgeçlerde hızlı akış.
    Viraj (her mod, her hız): dönülen tarafın V kolu tam beyaz, ön ve arka pahta sıralı amber sinyal (isik_ek.Sinyal).
    Acil fren: stop ve kaput kırmızı üç çakış. Geri vites: stop bandının ortası beyaz.
    Park: kaput yarıkları mesafeyi beyaz→amber→kırmızı sayar, eşikler zemine beyaz ışık verir, stop bip ritminde.
    Bekleme: eşik ve yüzgeç nefes alır, eşikte yavaş bir kuyruklu yıldız geçer, kaputta dalga.
    Kilitli: V bandında kırmızı tarayıcı.
    """
    WAKE_S = 2.4

    def __init__(self, cfg):
        self.cfg, self.lc = cfg["lights"], cfg["leds"]
        self.chains = led_layout(self.lc["counts"])
        self.px = [p for c in self.chains for p in c]
        self.lens = [len(c) for c in self.chains]
        now = time.monotonic()
        self.wake_at = now if self.cfg["wake"] else now - 10
        self.idle_since = now
        self.flash_at = -10.0
        self.prev_stage = "free"
        self.level = {}
        self.amps = 0.0
        self.line_amps = []
        # piksel başına hat sırası; zincir hiçbir hatta yoksa sonuncusu
        lines = self.lc.get("lines")
        if not lines:                                       # eski config: tek toplam sınır
            lines = [{"name": "", "chains": list(range(len(self.chains))), "max_amps": float(self.lc.get("max_amps", 3.0))}]
        self.lines = lines
        hat_of = lambda c: next((h for h, ln in enumerate(lines) if c in ln["chains"]), len(lines) - 1)
        self.px_line = [hat_of(c) for c, n in enumerate(self.lens) for _ in range(n)]
        # Piksel anahtarı "bölge:taraf:sıra:n" (n: aynı gruptaki t sırası) ve efekt konumu (0..1), 3D sayfayla aynı
        groups = {}
        for idx, (zone, side, i, t, u) in enumerate(self.px):
            groups.setdefault(f"{zone}:{side}:{i}", []).append((t, u, idx))
        self.keys = [None] * len(self.px)
        for g, arr in groups.items():
            for n, (_, _, idx) in enumerate(sorted(arr, key=lambda a: (a[0], a[1]))):
                self.keys[idx] = f"{g}:{n}"
        self.pos = [(u + 1) / 2 if zone in ("v", "intake", "tail") else ((4 - i) + t) / 5 if zone == "hood"
                    else (i + t) / 3 if zone == "gill" else t for zone, side, i, t, u in self.px]
        self.user_path = Path(self.lc.get("user_file") or Path(__file__).with_name("leds_user.json"))
        self.user = default_led_user()
        try:
            self.user = sanitize_led_user(json.loads(self.user_path.read_text()), set(self.keys))
        except (OSError, ValueError):
            pass

    HAZIR, RENK = LED_PRESETS, _ZDEF                         # isik_paket.py kullanır

    def temizle(self, d):
        return sanitize_led_user(d, set(self.keys))

    def set_user(self, d):
        """Sürüş ekranından gelen ışık ayarı: doğrula, uygula, diske yaz."""
        was = self.user["power"]
        self.user = sanitize_led_user(d, set(self.keys))
        if self.user["power"] and not was:
            self.wake()
        disk.arkada(self.user_path, json.dumps(self.user), lambda exc: log.warning("Işık ayarı kaydedilemedi: %s", exc))
        return self.user

    def layout_info(self):
        return [[k, z, s] for k, (z, s, *_rest) in zip(self.keys, self.px)]

    def _user_color(self, idx, zone, col, urgent, now):
        u = self.user
        if not u["power"]:
            return (0.0, 0.0, 0.0)
        if urgent and u["safety"]:
            return _scale(col, u["bright"])
        zc, ov = u["zones"][zone], u["px"].get(self.keys[idx])
        if not zc["on"] or ov == "off":
            return (0.0, 0.0, 0.0)
        fx, pos = zc["fx"], self.pos[idx]
        if fx == "cycle":
            col = colorsys.hls_to_rgb((pos * 0.6 + now * 0.15) % 1.0, 0.5, 1.0)
        elif fx != "auto":
            col = _scale(_hex_rgb(zc["color"]), _fx_level(fx, pos, now))
        if ov:
            col = _scale(_hex_rgb(ov), 1.0 if fx in ("auto", "cycle") else _fx_level(fx, pos, now))
        return _scale(col, zc["level"] * u["bright"])

    def wake(self):
        self.wake_at = time.monotonic()

    @staticmethod
    def _ignite(zone, i, t, u):
        if zone == "v":
            return abs(u) * 0.35
        if zone == "hood":
            return 0.4 + (4 - i) * 0.1 + t * 0.06
        if zone == "gill":
            return 0.95 + i * 0.07 + t * 0.05
        if zone == "sill":
            return 1.1 + t * 0.35
        if zone == "fin":
            return 1.3 + t * 0.3
        if zone == "tail":
            return 1.55 + min(1.0, abs(u)) * 0.3
        return 99.0

    def frame(self, now, p):
        c = self.cfg
        moving = abs(p["v"]) > 0.05 or abs(p["t"]) > 0.02
        if moving or p["locked"]:
            self.idle_since = now
        idle = now - self.idle_since > c["idle_after_s"]
        if p["stage"] in ("brake", "stop") and self.prev_stage not in ("brake", "stop"):
            self.flash_at = now
        self.prev_stage = p["stage"]
        flash = now - self.flash_at < 0.6
        strobe = 1.0 if int((now - self.flash_at) * 10) % 2 == 0 else 0.0
        dim = 0.6 if p["battery"] in ("low", "cutoff") else 1.0
        turbo = p["boost"] and p["t"] > 0.05
        drl = 1.0 if p["head"] else c["drl"]
        rev = p["v"] < -0.05 or p["t"] < -0.05
        cside, selam, bul = p.get("sinyal", 0), p.get("selam"), p.get("bul")
        sig = isik_ek.evre(now, p.get("sinyal_t0"))      # sıralı sinyal evresi (0,7 sn)
        breath = 0.12 + 0.3 * (0.5 + 0.5 * math.sin(now * math.tau / 4.0))
        comet = ((now - self.idle_since) % 4.0) / 4.0 * 1.4 - 0.2
        speed = clamp(abs(p["v"]) / max(0.1, p["vmax"]), 0.0, 1.0) * 5
        thr = max(0.0, p["t"])
        tail = 0.35 if p["head"] else c["tail"]
        tw = now - self.wake_at
        out = []
        for idx, (zone, side, i, t, u) in enumerate(self.px):
            col = (0.0, 0.0, 0.0)
            urg = False
            if p["locked"]:
                if zone == "v":
                    pos = math.sin(now * 2.2) * 0.9
                    col = _scale(RED, 0.03 + 0.9 * math.exp(-((u - pos) / 0.16) ** 2))
                elif zone == "tail":
                    col = _scale(RED, 0.06)
            elif zone == "v":
                col = _scale(WHITE, 1.0 if turbo else drl)
                if cside and side == cside:
                    urg = True                  # seçilen ışık efekti ya da kapalı bölge sinyali örtmesin (stop bandındaki gibi)
                    if t <= V_SPLIT:
                        col = WHITE
                    else:
                        k = (t - V_SPLIT) / (1 - V_SPLIT)
                        col = AMBER if (sig < 0.8 and k < sig * 1.25) else _scale(WHITE, drl * 0.3)
            elif zone == "intake":
                urg = p["stage"] in ("brake", "stop", "slow") or p["battery"] in ("low", "cutoff")
                if p["stage"] in ("brake", "stop"):
                    col = _scale(AMBER, 1.0 if int(now * 5) % 2 else 0.15)
                elif p["stage"] == "slow":
                    col = _scale(AMBER, 1.0 if abs(u) < (now * 4) % 1.0 else 0.15)
                elif p["battery"] in ("low", "cutoff"):
                    col = _scale(AMBER, 1.0 if abs(u) < 0.33 and int(now * 2) % 2 else 0.0)
                elif turbo:
                    col = _scale(RED, 0.2 + 0.15 * math.sin(now * 37 + u * 9))
            elif zone == "hood":
                urg = flash or p["park"]
                if flash:
                    col = _scale(RED, strobe)
                elif p["park"]:
                    d = p["rear_dist"]
                    n = 5 if d is None else clamp(d / 0.5, 0.0, 1.0) * 5
                    tint = WHITE if d is None or d > 0.3 else (AMBER if d > 0.15 else RED)
                    col = _scale(tint, 0.75 if i < n else 0.08)
                elif turbo:
                    pos = (now * 14) % 7 - 1
                    col = _scale(WHITE, 0.15 + 0.85 * max(0.0, 1 - abs((4 - i) + t * 0.6 - pos)))
                elif moving:
                    a = clamp(speed - i, 0.0, 1.0)
                    col = _scale(WHITE, 0.12 + 0.88 * clamp((a - t) * 4 + 1, 0.0, 1.0) * (a > 0))
                elif idle:
                    pos = ((now - self.idle_since) % 3.2) / 3.2 * 8 - 1.5
                    col = _scale(WHITE, 0.1 + 0.55 * max(0.0, 1 - abs((4 - i) + t * 0.5 - pos) / 1.2))
                else:
                    col = _scale(WHITE, 0.3)
            elif zone == "gill":
                if turbo:
                    col = _scale(WHITE, 0.35 + 0.65 * (0.5 + 0.5 * math.sin(now * 30 - i * 1.6 - t * 2)))
                elif p["park"]:
                    col = _scale(WHITE, 0.6)
                else:
                    col = _scale(WHITE, 0.8 * drl + 0.2)
            elif zone == "sill":
                if p["park"]:
                    col = _scale(WHITE, 0.35)
                elif turbo:
                    col = _scale(RED, 1.0 if (t * 5 - now * 8) % 1.0 < 0.35 else 0.5)
                elif moving:
                    streak = 0.3 if (t * 4 - now * abs(p["v"]) * 1.5) % 1.0 < 0.3 else 0.0
                    col = _scale(RED, (0.3 + 0.6 * thr) * 0.7 + streak)
                else:
                    col = _scale(RED, breath + (0.8 * math.exp(-((t - comet) / 0.06) ** 2) if idle else 0.0))
            elif zone == "fin":
                if turbo:
                    col = _scale(RED, 1.0 if (t * 3 - now * 6) % 1.0 < 0.4 else 0.45)
                elif moving:
                    col = _scale(RED, 0.85 if t < 0.2 + 0.8 * thr else 0.15)
                else:
                    col = _scale(RED, breath + 0.4 * t ** 4)
            elif zone == "tail":
                k = (abs(u) - TAIL_SPLIT) / (1 - TAIL_SPLIT) if i == 1 else (1.0 if i == 2 else -1.0)
                urg = flash or p["brake"] or p["park"]
                if flash:
                    col = _scale(RED, strobe)
                elif p["brake"]:
                    col = RED
                elif p["park"]:
                    b = p["beep"]
                    col = _scale(RED, 0.35 if b is None else
                                 (1.0 if now - self.flash_at < isik_ek.SUS_S or isik_ek.bip_isik(now, b) else 0.2))
                else:
                    col = _scale(RED, tail)
                if rev and abs(u) < 0.25:
                    col = _scale(WHITE, 0.9)
                    urg = True
                if cside and side == cside and k >= 0 and not flash:      # acil fren çakışı sinyalden üstün
                    col = AMBER if (sig < 0.8 and k < sig * 1.25) else _scale(RED, 1.0 if p["brake"] else tail * 0.5)
                    urg = True
            if zone not in ("intake",) and not (zone == "tail" and (p["brake"] or flash)):
                col = _scale(col, dim)
            if p.get("dortlu") and dortlu.kosede(zone, i, t, u, V_SPLIT, TAIL_SPLIT):
                col, urg = dortlu.AMBER if dortlu.yanik(now) else (0.0, 0.0, 0.0), True
            col = self._user_color(idx, zone, col, urg, now)
            if selam is not None and not urg and self.user["power"] and self.user["zones"][zone]["on"]:
                e = isik_karakter.selam(selam, zone, i, t, u) * self.user["bright"]
                col = tuple(max(a, b * e) for a, b in zip(col, isik_karakter.renk(zone)))
            if bul is not None and not urg and self.user["power"] and self.user["zones"][zone]["on"]:
                e = isik_ek.bul_parlaklik(bul, zone) * self.user["bright"]
                col = tuple(max(a, b * e) for a, b in zip(col, WHITE if zone == "v" else RED))
            if tw < self.WAKE_S:
                ti = self._ignite(zone, i, t, u)
                if tw < ti:
                    col = (0.0, 0.0, 0.0)
                elif tw < ti + 0.45 and sum(col) > 0.01:
                    e = _ease((tw - ti) / 0.45)
                    wc = _scale(WHITE if zone in ("v", "hood", "gill") else RED, self.user["bright"])
                    col = tuple(max(col[j], wc[j] * (1 - e) + col[j] * e) for j in range(3))
            out.append(col)
        self._levels(out)
        return out

    def _levels(self, out):
        acc = {}
        for (zone, *_), col in zip(self.px, out):
            a = acc.setdefault(zone, [0.0, 0.0, 0.0, 0])
            a[0] += col[0]; a[1] += col[1]; a[2] += col[2]; a[3] += 1
        self.level = {z: "#%02x%02x%02x" % tuple(int(255 * clamp(a[j] / a[3], 0, 1)) for j in range(3))
                      for z, a in acc.items()}

    def encode(self, out, fade=1.0):
        """Gamma (2,2) + hat başına güç sınırı: piksel başına renk kanalı tam açıkken ≈ 20 mA sayılır.
        Her 5 V hattı (UBEC) kendi sınırına göre yalnız kendi piksellerini kısar."""
        duty = [tuple(clamp(c * fade, 0.0, 1.0) ** 2.2 for c in col) for col in out]
        raw = [0.0] * len(self.lines)
        for d, h in zip(duty, self.px_line):
            raw[h] += d[0] + d[1] + d[2]
        ks, self.line_amps = [], []
        for h, ln in enumerate(self.lines):
            a = raw[h] * 0.02
            k = min(1.0, ln["max_amps"] / a) if a > 0 else 1.0
            ks.append(k)
            self.line_amps.append({"name": ln.get("name", ""), "amps": round(a * k, 2), "max": ln["max_amps"], "limited": k < 1.0})
        self.amps = round(sum(x["amps"] for x in self.line_amps), 2)
        return bytes(int(round(255 * v * ks[h])) for d, h in zip(duty, self.px_line) for v in d)


SERIAL_CLAIMS = {}                       # gerçek yol → "esp" | "leds" | "kopru" (iki ESP32 aynı USB adlarıyla görünür)


def serial_candidates():
    byid = sorted(Path("/dev/serial/by-id").glob("*")) if Path("/dev/serial/by-id").exists() else []
    paths = [str(p) for p in byid if any(k in p.name for k in ("Espressif", "USB_JTAG", "CP210", "CH34", "CH910"))]
    paths += [str(p) for p in sorted(Path("/dev").glob("ttyACM*")) if usb_kart.kart_olabilir(p)]
    seen, out = set(), []
    for p in paths:
        r = os.path.realpath(p)
        if r not in seen:
            seen.add(r)
            out.append(p)
    return out


class LedStrip:
    """ESP32-S3 ışık denetleyicisi: USB üzerinden piksel kareleri.
    Kare: 'B' 'M' 0x01 zincir_sayısı, her zincir için uint16 piksel sayısı, RGB baytları, toplam (mod 256).
    Denetleyici '?' sorusuna 'ZFRLEDS' diye cevap verir; kare gelmezse kendi güvenli desenine geçer."""

    def __init__(self, cfg, lens):
        self.cfg, self.lens = cfg["leds"], lens
        self.port, self.ser = None, None
        self.latest, self.sent = None, None
        self.closing = False
        self.cond = threading.Condition()
        threading.Thread(target=self._run, daemon=True).start()

    def show(self, data):
        with self.cond:
            self.latest = data
            self.cond.notify()

    def _probe(self, serial, port):
        try:
            ser = serial.Serial(port, 115200, timeout=0.3, write_timeout=0.5, exclusive=True)
        except (OSError, ValueError, serial.SerialException):
            return None
        try:
            ser.reset_input_buffer()
            ser.write(b"?\n")
            end = time.monotonic() + 1.5
            while time.monotonic() < end:
                if ser.readline().startswith(b"ZFRLEDS"):
                    return ser
            ser.close()
        except (OSError, serial.SerialException):
            ser.close()
        return None

    def _run(self):
        try:
            import serial
        except ImportError:
            log.warning("pyserial yok (sudo apt install python3-serial): LED denetleyicisi kapalı")
            return
        announced = False
        while True:
            want = self.cfg["port"]
            ports = [want] if want and want != "auto" else serial_candidates()
            ser = None
            for port in ports:
                if SERIAL_CLAIMS.get(os.path.realpath(port)) in ("esp", "kopru"):
                    continue
                ser = self._probe(serial, port)
                if ser:
                    self.port = port
                    SERIAL_CLAIMS[os.path.realpath(port)] = "leds"
                    break
            if not ser:
                if not announced:
                    log.info("LED denetleyicisi (ESP32-S3) bekleniyor…")
                    announced = True
                time.sleep(2)
                continue
            log.info("LED denetleyicisi bağlı: %s (%d piksel)", self.port, sum(self.lens))
            announced = False
            self.ser = ser
            try:
                while True:
                    with self.cond:
                        while not self.closing and (self.latest is None or self.latest is self.sent):
                            self.cond.wait(1.0)
                        if self.closing:
                            return
                        data = self.sent = self.latest
                    self._write(data)
                    if ser.in_waiting:
                        ser.read(ser.in_waiting)
            except (OSError, serial.SerialException) as exc:
                log.warning("LED denetleyicisi koptu (%s)", exc)
                SERIAL_CLAIMS.pop(os.path.realpath(self.port), None)
                self.port, self.ser = None, None
                ser.close()
                time.sleep(1)

    def _write(self, data):
        head = b"BM\x01" + bytes([len(self.lens)]) + b"".join(n.to_bytes(2, "little") for n in self.lens)
        self.ser.write(head + data + bytes([sum(data) & 0xFF]))

    def wait_ready(self, timeout):
        end = time.monotonic() + timeout
        while self.ser is None and time.monotonic() < end:
            time.sleep(0.1)
        return self.ser is not None

    def close(self):
        """Kapanış: 0,5 sn'de söner, sonra denetleyiciye 'karart ve bekle' der (yoksa güvenli desene geçerdi)."""
        with self.cond:
            self.closing = True
            self.cond.notify()
        ser, data = self.ser, self.sent
        if ser is None:
            return
        try:
            if data:
                for k in range(9, -1, -1):
                    self._write(bytes(b * k // 10 for b in data))
                    time.sleep(0.05)
            ser.write(b"BM\x02")
            ser.flush()
        except OSError:
            pass


class GpioLights:
    """Tank sürüşü: üç GPIO LED'i (far, stop, vurgu); piksel karesinin bölge ortalamalarını gösterir."""

    def __init__(self, cfg):
        from gpiozero import PWMLED
        p = cfg["tank"]
        self.leds = {"v": PWMLED(p["head"]), "tail": PWMLED(p["brake"]), "sill": PWMLED(p["accent"])}

    def show_levels(self, level):
        for zone, led in self.leds.items():
            h = level.get(zone, "#000000")
            led.value = max(int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)) / 255

    def close(self):
        for led in self.leds.values():
            led.off()


class NullLights:
    def close(self):
        pass


# --- Bölge kartları: CAN 2.0B, 500 kbit/s ------------------------------------
# Üç bölge kartı (ön F, orta M, arka R) kendi LED segmentlerini, servolarını, girişlerini, fanını sürer;
# Pi kareyi aynı encode() çıktısından bölgelere böler. Protokol: can_protokol.md, aygıt yazılımı: bolge/.
# Sabitler bolge/src/protokol.h ve harita.h ile aynı olmalı (tests/test_can_protokol.py başlıkları okuyup karşılaştırır).
CAN_PROTO = (1, 1)
KART_EN_AZ = tuple(int(x) for x in json.loads((HERE / "surum.json").read_text(encoding="utf-8"))["kart_en_az"].split("."))    # bundan eski kart yazılımı: U-035, sürüş kilitli
ZONE_IDS = {"F": 1, "M": 2, "R": 3}
ZONE_NAMES = {"F": "Ön", "M": "Orta", "R": "Arka"}
ID_ESTOP, ID_MODE_CMD, ID_DRIVE_LOCK = 0x000, 0x008, 0x010
ID_HEARTBEAT, ID_SERVO_CMD, ID_SERVO_CFG, ID_OUTPUT_CMD, ID_PARK_CMD = 0x100, 0x108, 0x110, 0x118, 0x120
ID_INPUT_EVT, ID_PARK_DIST = 0x200, 0x208
ID_LED_BEGIN, ID_LED_DATA, ID_LED_SYNC, ID_LED_FX = 0x300, 0x308, 0x310, 0x318
ID_ISIK_CMD, ID_ISIK_CFG, ID_ISIK_STAT = 0x320, 0x328, 0x438
ID_RADYO_YAY, ID_RADYO, ID_IR_VURUS, ID_RADYO_DURUM, ID_RADYO_CFG = 0x128, 0x210, 0x218, 0x440, 0x628      # ../kapisma.md; radyo.py
ID_THERMAL, ID_CHARGE, ID_SERVO_STATE, ID_INPUT_STATE, ID_LED_STAT = 0x400, 0x408, 0x410, 0x418, 0x420
ID_PARK_STAT, ID_PANEL_STAT = 0x428, 0x430
ID_DTC_EVT, ID_DTC_CMD, ID_DISP_LINE = 0x500, 0x508, 0x510
ID_HELLO, ID_CAPS, ID_PAIR, ID_PARAM_SET, ID_RESET = 0x600, 0x608, 0x610, 0x618, 0x620
ZS_BOOT, ZS_WAIT, ZS_RUN, ZS_SAFE, ZS_SERVICE, ZS_BLACKOUT, ZS_ESTOP = range(7)
ZONE_STATE_TEXT = ("açılıyor", "eşleşiyor", "hazır", "güvenli durum", "servis", "kapalı", "acil durdurma")
PS_BOOT, PS_RUN, PS_SERVICE, PS_SHUTDOWN = range(4)
PF_ARMED, PF_LOCKED, PF_PARK, PF_ESTOP = 1, 2, 4, 8
ZF_NEED_KEY, ZF_DTC, ZF_PAIRED, ZF_ESTOP, ZF_DRIVE_EN, ZF_LED_LOCAL = 1, 2, 4, 8, 16, 32
MC_RUN, MC_SAFE, MC_BLACKOUT, MC_SERVICE = range(4)
LOCK_TEXT = {2: "burun kaputu açık", 4: "kaput açık", 32: "kart çok sıcak", 128: "acil durdurma"}
INPUT_NAMES = ("master", "service", "nose_hood", "body_hood", "deck", "rear_hatch", "charge_door", "chg_stat", "chg_full",
               "wet_l", "wet_r")
# Opsiyon bitleri (PAIR 5. bayt; protokol.h enum Opsiyon ile aynı sıra)
OPSIYONLAR = ("sht40", "su", "kapak_algi", "sarj_kapak_servo", "yuzgec_servo", "hava_freni", "kalkan", "ses")
OPSIYON_EK = ("dusme",)                        # ikinci opsiyon baytı (PAIR 6. bayt); yalnız biri açıksa yollanır
OPSIYON_PI = ("yan_kamera", "fpv_kaput")                   # Pi'ye takılan parça: kartlara bildirilmez


def opsiyon_bit(ops):
    return sum(1 << i for i, ad in enumerate(OPSIYONLAR) if ops.get(ad))


def opsiyon_ek(ops):
    """PAIR'in 6. baytı: [bit maskesi] ya da hiçbiri açık değilse []."""
    m = sum(1 << i for i, ad in enumerate(OPSIYON_EK) if ops.get(ad))
    return [m] if m else []


CHARGE_TEXT = {"none": "takılı değil", "connected": "bağlandı", "charging": "şarj oluyor", "limit": "sınıra ulaşıldı, fişi çek",
               "full": "doldu", "fault": "şarj hatası"}
# ESC durumu (bolge/src/escac.h → EscDurum ile aynı sıra). Kilit metni: None → sürüş serbest.
ED_OKUNMUYOR, ED_ELEKTRIK_YOK, ED_KAPALI, ED_BASIYOR, ED_BEKLIYOR, ED_ACIK, ED_HATA, ED_KAPANDI = range(8)
ESC_TEXT = ("okunmuyor", "elektrik gelmiyor", "kapalı", "düğmesine basılıyor", "açılması bekleniyor", "açık", "açılmadı", "kendi kapandı")
ESC_DENEME = 3
ESC_KILIT = {ED_ELEKTRIK_YOK: "motor sürücüsüne elektrik gelmiyor", ED_KAPALI: "motor sürücüsü açılıyor", ED_BASIYOR: "motor sürücüsü açılıyor",
             ED_BEKLIYOR: "motor sürücüsü açılıyor", ED_HATA: f"motor sürücüsü {ESC_DENEME} denemede açılmadı",
             ED_KAPANDI: "motor sürücüsü kendi kapandı"}
SB_IZIN, SB_ESC_AC, SB_ESC_DENE, SB_FREN = 1, 2, 4, 8     # SURUS paketinin bayrakları (surus.h)
DD_OLCULMUYOR, DD_YANITSIZ, DD_SIKISTI = 1, 4, 5          # direksiyon servosu akımının durumu (direksiyon.h)
DIR_KOD = {DD_YANITSIZ: ("C-010", "direksiyon servosu yanıt vermiyor"), DD_SIKISTI: ("C-011", "direksiyon sıkıştı")}
TG_6V, TG_ESC_P, TG_SARJ_P, TG_ESC_ACIK = 0x04, 0x08, 0x10, 0x40   # GÜÇ KARTI TCA9534 girişleri (escac.h)
CAN_PI_HB_S, CAN_ZONE_HB_S, CAN_PI_TIMEOUT_S, CAN_ZONE_TIMEOUT_S = 0.1, 0.2, 0.6, 1.0
# Park sensörleri (bolge/src/park.h ile aynı): PARK_DIST 6 × 10 bit mesafe (2 mm adım) + 4 bit sıra no.
# Özel değerler: 1023 arıza, 1022 yankı yok, 1021 çok yakın (mesafe yok), 1020 ölçülmedi, 1019 panel takılı değil.
PARK_CH, PARK_SLOTS, PARK_SLICE_COUNT, PARK_TIMEOUT_S = 4, 6, 3, 0.2
PD_MAX, PD_ABSENT, PD_SKIP, PD_NEAR, PD_NONE, PD_FAULT = 1000, 1019, 1020, 1021, 1022, 1023
PM_OFF, PM_ON, PM_NEAR = range(3)
PKF_ALTERNATE, PKF_JITTER = 1, 2
PARK_NEAR_M = 0.03                             # "çok yakın" (çınlama uzadı, mesafe yok): asistan bu mesafeyi varsayar
# Ateşleme dilimleri: aynı dilimdekilerin konileri kesişmez (kablo-demeti.md → Park sensörleri)
PARK_SLICES = (("F1", "F4", "R1", "R4"), ("F3", "R2", "SFL", "SRR"), ("F2", "R3", "SFR", "SRL"))
PARK_STATUS_TEXT = {"ok": "ölçüyor", "clear": "açık", "near": "çok yakın", "skip": "ölçülmedi", "fault": "yanıt vermiyor",
                    "absent": "takılı değil", "lost": "veri yok", "kit": "kitin paneli önünde"}
# Panel kontakları (yaylı pim blokları): bölge → (bit, kontak, panel, o paneldeki park kanalları). harita.h PANELS ile aynı.
CAN_PANELS = {
    "F": ((0, "K_PFL", "ön tampon (ışık)", ()), (1, "K_PFR", "ön tampon (sensörler)", (0, 1, 2, 3))),
    "M": ((0, "K_L2", "kaput", ()), (1, "K_L3L", "sol yan panel", (0, 1)), (2, "K_L3R", "sağ yan panel", (2, 3)),
          (3, "K_FAN", "köprü kanalı (fan)", ())),
    "R": ((0, "K_L4", "arka taşıyıcı", ()), (1, "K_FL", "sol yüzgeç", ()), (2, "K_FR", "sağ yüzgeç", ()),
          (3, "K_RL", "arka tampon sol", (0, 1)), (4, "K_RR", "arka tampon sağ", (2, 3))),
}
# Şarj portu ışık halkası (ZONE_R, stop zincirinin son 8 pikseli; 288 piksellik sıranın dışında). OUTPUT_CMD çıkış 3'ün değeri.
CR_OFF, CR_DOOR, CR_CONNECTED, CR_CHARGING, CR_FULL, CR_FAULT = range(6)
RING_PX = 8
RING_TEXT = ("sönük", "yarım halka beyaz", "aralıklı mavi", "yeşil nabız", "sabit yeşil", "yanıp sönen amber")
# Mantıksal 288 piksel sırasının bölgelere dağılımı: (bölge, veri çıkışı, çıkıştaki sıra, ilk piksel, adet, ters, rol)
# Kaynak: kablo-demeti.md → "Bölge kartları" → LED çıkışları (LED0…LED2 = çıkış 0…2). bolge/src/harita.h ile aynı olmalı.
CAN_SEGMENTS = (
    ("F", 0, 0, 0, 52, False, "v"), ("F", 0, 52, 52, 18, False, "intake"),
    ("M", 0, 0, 70, 56, False, "hood"), ("M", 1, 0, 126, 36, False, "side"), ("M", 2, 0, 202, 36, True, "side"),
    ("R", 0, 0, 238, 50, False, "tail"), ("R", 1, 0, 162, 20, False, "fin"), ("R", 2, 0, 182, 20, True, "fin"),
)
CAN_SERVOS = {"shield": (("F", 0),), "airbrake": (("R", 0),), "fin": (("R", 1), ("R", 2)), "charge_flap": (("R", 3),)}
CAN_SERVO_OPT = {"shield": "kalkan", "airbrake": "hava_freni", "fin": "yuzgec_servo", "charge_flap": "sarj_kapak_servo"}
CAN_SERVO_HOLD = {("R", 3)}                    # güvenli durumda olduğu yerde kalan servolar (şarj kapağı: fişe çarpmasın)
CAN_FANS = {"F": 0, "M": 1, "R": 1}            # fan çıkışı: emiş fanı orta kartta (2. tur), arkadaki yedek
AIR_IN_ZONE, AIR_OUT_ZONE = "M", "R"           # SHT40: giriş havası orta kartta, çıkış havası arka kartta
# Kartlardaki girişler (INPUT_NAMES'teki öbür adlar ileride eklenecek donanım için ayrılmış numaralardır)
CAN_INPUTS = {"F": ("master", "nose_hood"), "M": ("body_hood", "deck", "wet_l", "wet_r"), "R": ("rear_hatch", "charge_door")}
CAN_INPUT_OPT = {"nose_hood": "kapak_algi", "body_hood": "kapak_algi", "deck": "kapak_algi", "rear_hatch": "kapak_algi",
                 "charge_door": "kapak_algi", "wet_l": "su", "wet_r": "su"}        # listede olmayan (master) her zaman var
THF_STALL, THF_SENSOR, THF_OVERRIDE, THF_HOT, THF_CRIT, THF_STALL1 = 1, 2, 4, 8, 16, 32
OUT_LASER, OUT_IR_GUN, OUT_FAN, OUT_CHG_RING = 0, 1, 2, 3
LED_DERATE_C, LED_DERATE_MIN = 45.0, 0.4       # çıkış havası (sht40) bu sıcaklığın üstünde: her 1 °C için parlaklık tavanı %10 iner
LED_DERATE_KART_C = 62.0                       # sht40 yoksa: en sıcak bölge kartının NTC'si bunun üstünde, her 1 °C için %5

# Arıza kodları (kapaklar.md § 6 + bölge kartlarıyla gelenler). Önem: K kritik (araç durur), U uyarı, B bilgi.
DTC_TABLE = {
    "P-010": ("Batarya düşük (< 10,5 V)", "U"), "P-011": ("Batarya kritik (< 9,9 V): motor kesilir", "K"),
    "P-012": ("Pil sıcak (> 55 °C)", "U"), "P-013": ("Pil çok sıcak (> 60 °C): sürüş kilitli", "K"),
    "P-021": ("Aşırı akım: güç kartı ısınmasın diye gaz kısıldı", "U"), "P-030": ("Motor sürücüsü hazır değil", "K"),
    "P-031": ("Gaz var, teker dönmüyor", "K"), "P-040": ("Pi beslemesi düşük", "U"), "P-041": ("Pi sıcak (> 80 °C)", "U"),
    "P-050": ("LED hattı A akım sınırına takıldı", "B"), "P-051": ("LED hattı B akım sınırına takıldı", "B"),
    "P-052": ("Servo hattı 6 V yok", "K"),
    "P-053": ("Motor güç anahtarı kapanmıyor: pili ayır", "K"),
    "P-054": ("Sürüş kapalıyken motor akım çekti: güç kesiliyor", "K"),
    "P-055": ("Motorun gücü sürüş kapanınca kesilmiyor: acil durdurmanın ikinci yolu çalışmıyor", "K"),
    "P-061": ("Ön kart sıcak (> 60 °C)", "U"), "P-062": ("Orta kart sıcak (> 60 °C)", "U"), "P-063": ("Arka kart sıcak (> 60 °C)", "U"),
    "P-064": ("Ön kart çok sıcak (> 75 °C): sürüş kilitli", "K"), "P-065": ("Orta kart çok sıcak (> 75 °C): sürüş kilitli", "K"),
    "P-066": ("Arka kart çok sıcak (> 75 °C): sürüş kilitli", "K"),
    "P-067": ("Ön fan dönmüyor", "U"), "P-068": ("Orta fan dönmüyor", "U"), "P-069": ("Arka fan dönmüyor", "U"),
    "P-071": ("Şarj kablosu takılı: sürüş kilitli", "B"), "P-072": ("Çıkış havası sıcak (> 45 °C): LED parlaklığı kısıldı", "B"),
    "P-073": ("Şarj hatası: gerilim ya da sıcaklık sınır dışı, fişi çek", "U"),
    "P-080": ("Ön sıcaklık sensörü yok", "U"), "P-081": ("Orta sıcaklık sensörü yok", "U"), "P-082": ("Arka sıcaklık sensörü yok", "U"),
    "C-010": ("Direksiyon servosu yanıt vermiyor", "K"), "C-011": ("Direksiyon sıkıştı: servo zorlanıyor", "K"),
    # C-021…024: eski 4 HC-SR04 sonar (2026-12-22'de kalktı; kapaklar.md § 6 tablosunda durduğu için burada da duruyor, üretilmez)
    "C-021": ("Ön sol sonar yanıt vermiyor (kullanım dışı)", "U"), "C-022": ("Ön orta sonar yanıt vermiyor (kullanım dışı)", "U"),
    "C-023": ("Ön sağ sonar yanıt vermiyor (kullanım dışı)", "U"), "C-024": ("Arka sonar yanıt vermiyor (kullanım dışı)", "U"),
    "C-061": ("Ön park sensörü F1 yanıt vermiyor", "U"), "C-062": ("Ön park sensörü F2 yanıt vermiyor", "U"),
    "C-063": ("Ön park sensörü F3 yanıt vermiyor", "U"), "C-064": ("Ön park sensörü F4 yanıt vermiyor", "U"),
    "C-065": ("Yan park sensörü SFL yanıt vermiyor", "U"), "C-066": ("Yan park sensörü SRL yanıt vermiyor", "U"),
    "C-067": ("Yan park sensörü SRR yanıt vermiyor", "U"), "C-068": ("Yan park sensörü SFR yanıt vermiyor", "U"),
    "C-069": ("Arka park sensörü R1 yanıt vermiyor", "U"), "C-070": ("Arka park sensörü R2 yanıt vermiyor", "U"),
    "C-071": ("Arka park sensörü R3 yanıt vermiyor", "U"), "C-072": ("Arka park sensörü R4 yanıt vermiyor", "U"),
    "C-073": ("Tampon park sensörü kirli ya da ıslak", "B"), "C-074": ("Yan park sensörü kirli ya da ıslak", "B"),
    "C-081": ("Ön düşme sensörü ölçmüyor: hız düşük", "U"), "C-082": ("Arka düşme sensörü ölçmüyor: hız düşük", "U"),
    "C-031": ("Sol yan mesafe sensörü yok", "U"), "C-032": ("Sağ yan mesafe sensörü yok", "U"), "C-040": ("LiDAR verisi yok", "U"),
    "C-051": ("Ön kamera yok", "U"), "C-052": ("Arka kamera yok", "U"), "C-053": ("Sol kamera yok", "U"), "C-054": ("Sağ kamera yok", "U"),
    "C-055": ("Ön kameranın camı kirli", "B"), "C-056": ("Park kamerasının camı kirli", "B"),
    "B-021": ("Sol yüzgeç konuma ulaşmadı", "B"), "B-022": ("Sağ yüzgeç konuma ulaşmadı", "B"),
    "B-030": ("Hava freni konuma ulaşmadı", "B"), "B-040": ("Burun kalkanı konuma ulaşmadı", "B"),
    "B-050": ("Sol yan bölme kapağı açılmadı", "U"), "B-051": ("Sağ yan bölme kapağı açılmadı", "U"),
    "B-060": ("Kaput açık: sürüş kilitli", "U"), "B-061": ("Güverte kapağı yerinde değil", "U"),
    "B-062": ("Burun kaputu açık: sürüş kilitli", "U"), "B-063": ("Arka servis kapağı açık", "U"), "B-064": ("Şarj kapağı açık", "B"),
    "B-065": ("Ön panel takılı değil", "B"), "B-066": ("Orta panel takılı değil", "B"), "B-067": ("Arka panel takılı değil", "B"),
    "B-070": ("Sol alt tabanda su", "U"), "B-071": ("Sağ alt tabanda su", "U"),
    "U-001": ("I2C veri yolu kilitli", "K"), "U-010": ("Servo kartı yanıt vermiyor", "K"),
    "U-011": ("Akım / gerilim sensörü yanıt vermiyor", "U"), "U-020": ("USB dağıtıcı yok", "U"),
    "U-021": ("Işık denetleyicisi yanıt vermiyor", "U"), "U-022": ("Pi yanıt vermiyor", "K"),
    "U-030": ("Kumanda bağlantısı koptu (> 0,5 sn): araç durur", "K"),
    "U-031": ("Ön bölge kartı yanıt vermiyor", "K"), "U-032": ("Orta bölge kartı yanıt vermiyor", "K"),
    "U-033": ("Arka bölge kartı yanıt vermiyor", "K"), "U-034": ("CAN veri yolu hatası", "U"),
    "U-035": ("Bölge kartı protokol sürümü uyuşmuyor", "K"), "U-036": ("Bölge LED haritası uyuşmuyor", "U"),
    "U-037": ("ANA KART / CAN bağlantısı yok", "K"),
    "U-038": ("Işık çıkışı kurulamadı: lambalar yanmaz", "U"),
}
_DTC_LETTERS = "PCBU"
_SEV = "BUK"                             # bölge kartındaki önem sayısı (0 bilgi, 1 uyarı, 2 kritik) → harf


def dtc_encode(text):
    """'U-022' → 16 bit: üst 2 bit harf (P 0, C 1, B 2, U 3), alt 10 bit sayı."""
    m = re.match(r"^([PCBU])-(\d{3})$", text)
    if not m:
        raise ValueError(f"arıza kodu biçimi H-NNN olmalı: {text!r}")
    return _DTC_LETTERS.index(m.group(1)) << 10 | int(m.group(2))


def dtc_decode(code):
    return f"{_DTC_LETTERS[(code >> 10) & 3]}-{code & 0x3FF:03d}"


def can_id(cls, fn, node=0):
    """11 bit kimlik: sınıf (3 bit, küçük = öncelikli) | işlev (5 bit) | düğüm (3 bit)."""
    return (cls & 7) << 8 | (fn & 31) << 3 | (node & 7)


def crc16(data, crc=0xFFFF):
    """CRC-16/CCITT-FALSE."""
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def park_dtc(zone, ch):
    """Sensör başına arıza kodu: C-061…064 ön, C-065…068 yan, C-069…072 arka (bolge/src/park.h dtcPark ile aynı)."""
    return f"C-{61 + 4 * (ZONE_IDS[zone] - 1) + ch:03d}"


# Zifyr'in gövdesine ait kodlar (LED hatları, fanlar, kart sıcaklık sensörleri, paneller): hazır araçta bu parçalar yoktur
GOVDE_KOD = {"P-050", "P-051", "P-067", "P-068", "P-069", "P-080", "P-081", "P-082", "B-065", "B-066", "B-067"}


def park_pack(dist, seq):
    """6 adet 10 bit mesafe + 4 bit sıra no → 8 bayt (küçük uç, 64 bit tek sayı)."""
    v = (seq & 15) << 60
    for i in range(PARK_SLOTS):
        v |= (dist[i] & 0x3FF) << (10 * i)
    return v.to_bytes(8, "little")


def park_unpack(data):
    """PARK_DIST yükü → ([6 mesafe], sıra no)."""
    v = int.from_bytes(bytes(data[:8]).ljust(8, b"\0"), "little")
    return [(v >> (10 * i)) & 0x3FF for i in range(PARK_SLOTS)], v >> 60


def park_value(raw):
    """10 bit ham değer → (mesafe m ya da None, durum). Durumlar: ok, clear (yankı yok), near, skip, fault, absent."""
    if raw <= PD_MAX:
        return round(raw * 0.002, 3), "ok"
    return None, {PD_NONE: "clear", PD_NEAR: "near", PD_SKIP: "skip", PD_FAULT: "fault", PD_ABSENT: "absent"}.get(raw, "skip")


def park_raw(d):
    """Mesafe (m) ya da durum adı → 10 bit ham değer (benzetim)."""
    if isinstance(d, str):
        return {"clear": PD_NONE, "near": PD_NEAR, "skip": PD_SKIP, "fault": PD_FAULT, "absent": PD_ABSENT}[d]
    return PD_NONE if d is None else max(0, min(PD_MAX, int(round(d / 0.002))))


def park_slice(sensor_id):
    """Sensörün ateşlendiği dilim (0…2)."""
    return next(i for i, ids in enumerate(PARK_SLICES) if sensor_id in ids)


def park_slice_no(pi_ms, slice_01ms=125):
    """Pi saatinden (ms) dilim sayacı: n % 3 = dilim, n // 3 = çevrim (bolge/src/park.h parkSliceNo ile aynı)."""
    return pi_ms * 10 // (slice_01ms or 125)


def can_frame_bits(n):
    """11 bit kimlikli karenin hattaki en kötü uzunluğu (bit): 44 + 8n sabit alan, en çok (34 + 8n − 1) / 4 doldurma biti, 3 bit ara."""
    return 47 + 8 * n + (34 + 8 * n - 1) // 4


class ZoneMap:
    """Mantıksal piksel sırası ↔ bölge içi sıra. Bölge içi sıra = segment tablosundaki sıra."""

    def __init__(self, segments=CAN_SEGMENTS, total=288):
        self.segments = [tuple(s) for s in segments]
        self.total = total
        self.idx = {z: [] for z in ZONE_IDS}
        for z, port, off, start, n, rev, role in self.segments:
            if z not in self.idx:
                raise ValueError(f"bilinmeyen bölge: {z}")
            self.idx[z] += range(start, start + n)
        seen = sorted(i for arr in self.idx.values() for i in arr)
        if seen != list(range(total)):
            raise ValueError(f"segmentler {total} pikseli tam bir kez kaplamıyor")
        self.count = {z: len(a) for z, a in self.idx.items()}

    def split(self, data):
        """864 baytlık kareyi (encode çıktısı) bölge içi sıralı parçalara böler."""
        return {z: b"".join(data[3 * i:3 * i + 3] for i in arr) for z, arr in self.idx.items()}

    def join(self, parts):
        out = bytearray(3 * self.total)
        for z, arr in self.idx.items():
            for k, i in enumerate(arr):
                out[3 * i:3 * i + 3] = parts[z][3 * k:3 * k + 3]
        return bytes(out)

    def crc(self, zone):
        """Bölge kartının mapCrc() değeri: eşleşmede karşılaştırılır."""
        crc = 0xFFFF
        for z, port, off, start, n, rev, role in self.segments:
            if z == zone:
                crc = crc16(bytes([port]) + off.to_bytes(2, "little") + start.to_bytes(2, "little") + n.to_bytes(2, "little")
                            + bytes([1 if rev else 0]), crc)
        return crc

    def ports(self, zone, local):
        """Bölge içi parçayı veri çıkışlarının şerit sırasına dizer: {çıkış: bayt}."""
        out, k = {}, 0
        for z, port, off, start, n, rev, role in self.segments:
            if z != zone:
                continue
            buf = out.setdefault(port, bytearray())
            if len(buf) < 3 * (off + n):
                buf.extend(bytes(3 * (off + n) - len(buf)))
            for j in range(n):
                dst = off + (n - 1 - j if rev else j)
                buf[3 * dst:3 * dst + 3] = local[3 * (k + j):3 * (k + j) + 3]
            k += n
        return {p: bytes(b) for p, b in out.items()}


def led_runs(prev, cur):
    """Kareyi koşu listesine çevirir: [başlangıç, başlık, veri]; başlık bit 7 = dolgu (tek renk), bit 0–6 = adet − 1.
    prev None: anahtar kare (siyahtan başlar), yoksa yalnız prev'e göre değişen pikseller."""
    n = len(cur) // 3
    base = prev if prev is not None else bytes(len(cur))
    out, i = bytearray(), 0
    px = lambda k: cur[3 * k:3 * k + 3]                     # noqa: E731
    while i < n:
        if px(i) == base[3 * i:3 * i + 3]:
            i += 1
            continue
        j = i
        while j < n and px(j) != base[3 * j:3 * j + 3]:
            j += 1
        lit = i                                              # [lit, k): bekleyen düz veri
        k = i
        while k < j:
            e = k + 1
            while e < j and px(e) == px(k) and e - k < 128:
                e += 1
            if e - k >= 3:                                   # 3 ve üstü aynı renk: dolgu daha kısa
                while lit < k:
                    m = min(128, k - lit)
                    out += bytes([lit, m - 1]) + cur[3 * lit:3 * (lit + m)]
                    lit += m
                out += bytes([k, 0x80 | (e - k - 1)]) + px(k)
                lit = e
            k = e
        while lit < j:
            m = min(128, j - lit)
            out += bytes([lit, m - 1]) + cur[3 * lit:3 * (lit + m)]
            lit += m
        i = j
    return bytes(out)


def led_runs_apply(base, payload):
    """Koşuları base üzerine uygular (bölge kartındaki applyRuns ile aynı). Bozuksa None."""
    px, n, i = bytearray(base), len(base) // 3, 0
    while i < len(payload):
        if i + 2 > len(payload):
            return None
        start, count, fill = payload[i], (payload[i + 1] & 0x7F) + 1, payload[i + 1] & 0x80
        i += 2
        size = 3 if fill else 3 * count
        if start + count > n or i + size > len(payload):
            return None
        px[3 * start:3 * (start + count)] = payload[i:i + 3] * count if fill else payload[i:i + size]
        i += size
    return bytes(px)


def led_transfer(node, no, key, base_no, payload):
    """Bir bölgenin kare aktarımı: BEGIN + DATA kareleri [(kimlik, veri)]."""
    frames = [(ID_LED_BEGIN + node, bytes([no, 1 if key else 0, base_no]) + len(payload).to_bytes(2, "little")
               + crc16(payload).to_bytes(2, "little"))]
    for seq, i in enumerate(range(0, len(payload), 7)):
        frames.append((ID_LED_DATA + node, bytes([seq & 0xFF]) + payload[i:i + 7]))
    return frames


class SocketCanBus:
    """Ham SocketCAN (python-can yoksa). Yalnız Linux."""
    FMT = "<IB3x8s"

    def __init__(self, channel):
        import socket
        if not hasattr(socket, "AF_CAN"):
            raise OSError("bu sistemde SocketCAN yok")
        self.sock = socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW)
        self.sock.bind((channel,))
        self.sock.setblocking(False)
        self.name = channel

    def send(self, cid, data):
        import struct
        pkt = struct.pack(self.FMT, cid, len(data), bytes(data).ljust(8, b"\0"))
        for _ in range(20):                                  # gönderim kuyruğu dolduysa (txqueuelen) kısa bekle
            try:
                self.sock.send(pkt)
                return True
            except (BlockingIOError, OSError) as exc:
                if getattr(exc, "errno", None) not in (11, 105):      # EAGAIN, ENOBUFS
                    raise
                time.sleep(0.001)
        return False

    def recv(self, timeout=0.0):
        import select
        import struct
        if timeout and not select.select([self.sock], [], [], timeout)[0]:
            return None
        try:
            pkt = self.sock.recv(16)
        except (BlockingIOError, InterruptedError):
            return None
        cid, n, data = struct.unpack(self.FMT, pkt)
        if cid & 0xE0000000:                                 # uzun kimlik, RTR ya da hata karesi
            return None
        return cid & 0x7FF, data[:min(n, 8)]

    def close(self):
        self.sock.close()


class PythonCanBus:
    def __init__(self, can, cc):
        self.can = can
        self.bus = can.Bus(interface=cc.get("interface", "socketcan"), channel=cc["channel"], bitrate=cc["bitrate"])
        self.name = cc["channel"]

    def send(self, cid, data):
        try:
            self.bus.send(self.can.Message(arbitration_id=cid, data=bytes(data), is_extended_id=False), timeout=0.02)
            return True
        except self.can.CanError:
            return False

    def recv(self, timeout=0.0):
        m = self.bus.recv(timeout)
        if m is None or m.is_extended_id or m.is_remote_frame or m.is_error_frame:
            return None
        return m.arbitration_id, bytes(m.data)

    def close(self):
        self.bus.shutdown()


# --- ANA KART köprüsü (USB, ESP32-S3) ----------------------------------------
# Paket: COBS(tip | yük | crc16) + 0x00. Sabitler bolge/src/kopru.h ile aynı (tests/test_kopru.py karşılaştırır).
KP_PROTO = 1
KP_CAN, KP_SURUS, KP_KAPAT, KP_KIM, KP_CAN_UP, KP_NAV, KP_NMEA, KP_GUC, KP_DURUM = 0x01, 0x02, 0x03, 0x04, 0x81, 0x82, 0x83, 0x84, 0x85
KP_SAVRULMA, KP_SAV_DURUM = 0x05, 0x86                    # savrulma düzeltmesinin ayarı ve durumu (savrulma.h)
KP_KORUMA = 0x06                                          # direksiyon akımı ve motor kaçağı eşikleri (direksiyon.h, kacak.h)
KP_MAX = 240
SURUS_TEXT = ("kapalı", "nötr bekleniyor", "açık")
SURUS_ACIK = 2                                            # surus.h SD_ACIK: kart Pi'nin istediği gazı geçiriyor


def cobs_encode(data):
    out = bytearray()
    for part in bytes(data).split(b"\0"):
        while len(part) >= 254:
            out += b"\xff" + part[:254]
            part = part[254:]
        out += bytes([len(part) + 1]) + part
    return bytes(out)


def cobs_decode(data):
    """Ayraçsız gövde → veri; bozuksa None."""
    out, i, n = bytearray(), 0, len(data)
    while i < n:
        run = data[i]
        if not run or i + run > n:
            return None
        out += data[i + 1:i + run]
        i += run
        if run < 0xFF and i < n:
            out.append(0)
    return bytes(out)


def kp_packet(kind, payload=b""):
    body = bytes([kind]) + bytes(payload)
    return cobs_encode(body + crc16(body).to_bytes(2, "little")) + b"\0"


def ntc_c(ratio, beta=3950.0):
    """10 kΩ NTC toprağa, 10 kΩ yukarı: gerilim oranı (0…1) → °C; kopuk ya da kısa devrede None."""
    if not 0.01 < ratio < 0.99:
        return None
    return 1 / (1 / 298.15 + math.log(ratio / (1 - ratio)) / beta) - 273.15


class EspBridge:
    """ANA KART (ESP32-S3, ZONE_M) ile USB bağlantısı. Aynı nesne:
      ZoneLink'e CAN veri yolu (send / recv / close / wire), CarDrive'a darbe çıkışı (pulse_us), Battery'ye ölçüm (volts / amps /
      cells / batt_temp), şarj izlemeye fiş durumu, BridgeNav'a ham IMU / hall / GPS.
    Sürüş paketi yalnız Pilot'un her çevriminde gider, burada yinelenmez: çevrim takılırsa kart 300 ms'de gazı nötre alır,
    600 ms'de DRIVE_EN'i kapatır (bolge/src/surus.h)."""
    name = "ANA KART (USB)"
    # Seri hatta gönderim sırası (yalnız uart). Bir LED karesi 3 kB, hatta 30 ms sürer; Pi'nin sürücü kuyruğuna bırakılsa sürüş komutu arkasında beklerdi.
    # Bu yüzden sürüş, kalp atışı ve acil durdurma hemen yazılır, kalanı hatta en çok SIRA_ONDE_S iş kalınca parça parça verilir. Ölçen: tests/test_hat_gecikme.py
    SIRA_ONDE_S = 0.001
    SIRA_PAKET = 44                                          # bir pakette en çok bu kadar bayt CAN karesi: hatta ≈ 0,5 ms
    SIRA_HIZ = 0.95                                          # hat bu kadar yavaş sayılır: baud payı
    DUYMA_S = 2.0                                            # uart: kart konuşuyor ama bu süre bize hiç cevap vermediyse bizi duymuyor
    CELL_DIV = (2, 4, 5)                                     # ADS1115 bölücüleri: B1, B2, B+ (elektrik/kartlar.md)

    def __init__(self, cfg, clock=time.monotonic, thread=True):
        self.cfg, self.clock = cfg, clock
        self.ch, self.neutral_us = cfg["pca_channels"], int(cfg["esc_neutral_us"])
        self.shunt = cfg["shunt_ohm"]
        self.ser = self.port = None
        self.lock = threading.Lock()
        self.sira_var = threading.Condition(self.lock)
        self.sira = (collections.deque(), collections.deque())       # uart: komutlar, LED (kopru.h'deki iki kuyruk gibi)
        self.hat_bos = 0.0                                   # uart: yazılanların hattan çıkmış olacağı an
        self.rx = collections.deque(maxlen=4096)             # kart → Pi CAN kareleri
        self.buf = bytearray()
        self.steer_us, self.seq = int(cfg["steer_center_us"]), 0
        self.on_nav = self.on_nmea = None
        self.power, self.status, self.sav = None, None, None      # (zaman, alanlar)
        self.uyumsuz = False                                 # kart başka köprü sürümü konuşuyor
        self.acil_tut = False                                # acil durdurma düğmesi ya da kesilen ESC gücü: sürücü yeniden açana kadar izin biti gitmez (acil.h)
        self.esc_ac = False                                  # Pilot: ESC açılsın mı (araç açık, kilitsiz, pil iyi)
        self.esc_dene_t = -10.0                              # "yeniden dene" bayrağının bittiği an
        self.korum = koruma_ayar.kart_paketi(koruma_ayar.ayar(cfg), self.shunt)      # KP_KORUMA yükü; karta 1 sn'de bir gider
        self.korum_t, self.dir_sil_t = -10.0, -10.0          # son gönderim · "arızayı sil" bayrağının bittiği an
        self.fren = False                                    # Pilot: sıradaki gaz değeri frendir. Her pakette sıfırlanır
        self.i2c_son, self.i2c_t = None, -100.0              # kartın I2C hata sayısı ve son uyarının anı
        self.bad = 0
        self.closing = False
        # Beyin kartı (can.hat uart): kapı hep durur, kart sıfırlanınca kaybolmaz. Kopmayı ve sıfırlanmayı buradaki alanlar söyler.
        self.uart = beyin_bagi.hat(cfg) == "uart"
        if self.uart:
            self.kart = beyin_bagi.kart(cfg)
            self.name = self.kart.ad
        self.hiz = beyin_bagi.HIZ if self.uart else 115200
        self.sorun = None                                    # uart: beyin_bagi.SORUN anahtarı
        self.yeni = None                                     # uart: son DURUM "yeni açıldım" diyor mu
        self.sus_t = 0.0                                     # uart: bu ana kadar kalp atışı ve sürüş paketi gitmez (kurulumdaki kopma sınaması)
        self.yarim = False                                   # uart: son yazma yarım kaldı, sıradaki paket ayraçla başlasın
        self.kim_t = self.duydu_t = clock()                  # uart: son kimlik sorusu; kartın bizi duyduğunun son kanıtı
        self.duydu = False                                   # uart: bu bağlantıda en az bir kez duydu mu
        self.arac_kapali, self.gaz_t, self.hall = False, clock(), None      # uart: kart_yukle.py'nin sorduğu durum
        self.t0 = clock()
        if thread:
            threading.Thread(target=self._run, daemon=True).start()

    # ---- bağlantı ----
    @property
    def fault(self):
        """ZoneLink.error: bağlantı yoksa neden."""
        if self.status and self.clock() - self.status[0] < 1.0:
            return self.kart.sorun["sagir"] if self.sagir() else None
        if self.uart:
            return self.kart.sorun["uyumsuz"] if self.uyumsuz else None if self.clock() - self.t0 < 2.0 else self.kart.sorun[self.sorun or "sessiz"]
        if self.uyumsuz:
            return "ANA KART yazılımı uyumsuz"
        return None if self.clock() - self.t0 < 2.0 else "ANA KART USB'de yok"

    def _run(self):
        try:
            import serial
        except ImportError:
            log.warning("pyserial yok (sudo apt install python3-serial): ANA KART köprüsü kapalı")
            return
        announced = False
        if self.uart:
            threading.Thread(target=self._sira_yurut, daemon=True).start()
        while not self.closing:
            if self.uart:                                    # tek kapı: USB'deki başka bir ESP32 hiç denenmez
                if self._session(serial, beyin_bagi.kapi(self.cfg)):
                    announced = False
                elif announced != self.sorun and not self.closing:
                    log.warning("%s (%s): %s", self.kart.sorun[self.sorun], beyin_bagi.kapi(self.cfg), self.kart.ne[self.sorun])
                    announced = self.sorun
                self._durum_birak()
                time.sleep(0.5)
                continue
            want = self.cfg["can"].get("bridge_port", "auto")
            for port in [want] if want and want != "auto" else serial_candidates():
                if SERIAL_CLAIMS.get(os.path.realpath(port)) in ("esp", "leds"):
                    continue
                if self._session(serial, port):
                    announced = False
                    break
            if not announced and not self.closing:
                log.info("ANA KART bekleniyor (USB)…")
                announced = True
            time.sleep(0.5)

    def _session(self, serial, port):
        """Portu açar, DURUM gelirse kopana kadar okur. Dönüş: bizim kart mıydı."""
        real, ours, gelen, t_durum, sagir = os.path.realpath(port), False, 0, 0.0, False
        self.yeni, self.duydu, self.kim_t, self.duydu_t = None, False, self.clock(), self.clock()
        try:
            # DTR / RTS'e dokunma: USB-JTAG arabiriminde bu hatlar kartı sıfırlar
            with serial.Serial(port, self.hiz, timeout=0.02, write_timeout=0.05, exclusive=True) as ser:
                ser.reset_input_buffer()
                self.buf.clear()
                ser.write((b"\0" if self.uart else b"") + kp_packet(KP_KIM))
                t = self.clock()
                bozuk = self.bad
                while not self.closing:
                    veri = ser.read(max(1, ser.in_waiting))
                    eski = self.yeni
                    self.feed(veri)
                    if self.uart:
                        gelen += len(veri)
                        if ours and eski is False and self.yeni:
                            log.warning("%s sürüş ortasında yeniden başladı (açılış nedeni %s)", self.name, self.status[1]["reset"])
                            break                            # USB'de kapı kaybolurdu: aynı yoldan geç, kart yeniden 3 sn nötr ister
                        self._yokla(ser.write)
                        if ours and self.sagir() != sagir:
                            sagir = not sagir
                            log.warning("%s: %s", self.kart.sorun["sagir"], self.kart.ne["sagir"]) if sagir else log.info("%s Pi'yi duyuyor", self.name)
                        if self.clock() - t_durum >= 0.5:
                            t_durum = self.clock()
                            self._durum_birak()
                    if not ours and self.status and self.status[0] >= t:
                        ours, self.port, self.ser = True, port, ser
                        SERIAL_CLAIMS[real] = "kopru"
                        self.sorun = None
                        log.info("%s bağlı: %s (yazılım %s)", self.kart.ad if self.uart else "ANA KART", port, self.status[1]["fw"])
                    if self.clock() - (self.status[0] if ours else t) > 1.5:
                        if self.uart:
                            self.sorun = "konsol" if beyin_bagi.konsol_acik() else "cozulmez" if not ours and (self.bad > bozuk or gelen > 64) else "sessiz"
                        break                                # ses yok: bizim kart değil ya da takıldı
        except (OSError, ValueError, serial.SerialException) as exc:
            if self.uart:
                self.sorun = beyin_bagi.acma_sorunu(exc, port)
            if ours:
                log.warning("%s bağlantısı koptu (%s)", self.kart.ad if self.uart else "ANA KART", exc)
        finally:
            with self.lock:
                self.ser = self.port = None
                self._sira_bosalt()
            if ours:
                SERIAL_CLAIMS.pop(real, None)
        return ours

    def _durum_birak(self):
        """kart_yukle.py için: araç duruyor mu (beyin_bagi.durum_oku)."""
        now = self.clock()
        st = self.status[1] if self.status and now - self.status[0] < 1.0 else None
        beyin_bagi.durum_yaz({"bagli": st is not None, "kapali": bool(self.arac_kapali), "notr_s": round(now - self.gaz_t, 2), "drive": st and st["drive"],
                              "teker_s": round(self.hall[1] + now - self.hall[0], 2) if self.hall else None})

    def sus(self, sure_s):
        """Kurulumdaki kopma sınaması (yalnız uart): Pi susar, kart gazı kendisi kesmeli. Acil durdurma ve kapanış yine gider."""
        self.sus_t = self.clock() + sure_s if self.uart else 0.0
        with self.lock:
            self._sira_bosalt()                              # sıradaki LED kareleri de gitmesin

    def susuyor(self):
        return self.clock() < self.sus_t

    def _yokla(self, yaz):
        """Kartın Pi'yi duyduğunun kanıtı (yalnız uart). DURUM 0,2 sn'de bir kendiliğinden de gelir; iki DURUM arasında sorulan KIM'e hemen cevap
        geliyorsa kart duyuyordur. Yalnız Pi → kart yönü kopuksa (şeritte modülün R7 direnci) kart konuşmayı sürdürür, kopma başka yerden görülmez."""
        now = self.clock()
        if self.susuyor():
            self.duydu_t = now
        elif self.status and (not self.duydu or now - self.duydu_t > 0.5) and now - self.status[0] >= 0.05 and self.kim_t <= self.status[0]:
            self.kim_t = now
            with self.lock:
                yaz(b"\0" + kp_packet(KP_KIM))

    def sagir(self):
        """Kart konuşuyor ama Pi'yi duymuyor mu (yalnız uart, bağlantı açıkken)?"""
        return self.uart and self.port is not None and self.clock() - self.duydu_t > self.DUYMA_S

    def _yaz(self, pkt):
        """Kilit çağıranda."""
        if self.ser is None:
            return False
        try:
            self.ser.write(b"\0" + pkt if self.yarim else pkt)
            self.yarim = False
        except (OSError, ValueError):                        # SerialTimeoutException da OSError'dır: kart okumuyor
            self.yarim = self.uart
            return False
        self.hat_bos = max(self.clock(), self.hat_bos) + 10 * len(pkt) / (beyin_bagi.HIZ * self.SIRA_HIZ)
        return True

    def _write(self, pkt):
        """Sırasız: sürüş, kapanış ve bekletilmeyen CAN kareleri. USB'de her şey."""
        with self.lock:
            return self._yaz(pkt)

    # ---- seri hatta sıra ----
    def _sira_bosalt(self):
        for q in self.sira:
            q.clear()

    def led_dolu(self):
        """Önceki LED karesi hâlâ sırada mı? ZoneLink yenisini üretmeden bekler: sıra birikmez, gösterilen kare bayatlamaz."""
        return bool(self.sira[1])

    def _akit(self):
        """Hatta yer varsa sıradan bir paket yazar. Dönüş: sonraki deneme için beklenecek süre (sn), sıra boşsa None."""
        with self.lock:
            while q := self.sira[0] or self.sira[1]:
                if (bekle := self.hat_bos - self.clock() - self.SIRA_ONDE_S) > 0:
                    return bekle
                yuk = bytearray()
                while q and len(yuk) + len(q[0]) <= self.SIRA_PAKET:
                    yuk += q.popleft()
                if not self._yaz(kp_packet(KP_CAN, yuk)):
                    self._sira_bosalt()                      # yarım LED karesini kart zaten atar ve yenisini ister
            return None

    def _sira_yurut(self):
        while not self.closing:
            bekle = self._akit()
            if bekle is None:
                with self.sira_var:
                    if not any(self.sira):
                        self.sira_var.wait(0.5)
            else:
                time.sleep(max(bekle, 0.0002))

    # ---- karttan gelen ----
    def feed(self, data):
        self.buf += data
        *parts, rest = self.buf.split(b"\0")
        self.buf = bytearray(rest[-2 * KP_MAX:])
        for p in parts:
            if not p:
                continue
            body = cobs_decode(p)
            if body is None or len(body) < 3 or crc16(body[:-2]) != int.from_bytes(body[-2:], "little"):
                self.bad += 1
                continue
            self._packet(body[0], body[1:-2])

    def _packet(self, kind, d):
        now = self.clock()
        i16 = lambda k: int.from_bytes(d[k:k + 2], "little", signed=True)    # noqa: E731
        u32 = lambda k: int.from_bytes(d[k:k + 4], "little")                 # noqa: E731
        if kind == KP_CAN_UP:
            i = 0
            while i + 2 <= len(d):
                h = d[i] | d[i + 1] << 8
                n = h >> 12
                if n > 8 or i + 2 + n > len(d):
                    break
                self.rx.append((h & 0x7FF, d[i + 2:i + 2 + n]))
                i += 2 + n
        elif kind == KP_NAV and len(d) >= 25:
            if self.uart:
                self.hall = (now, u32(21) / 1e6) if u32(13) else None
            if self.on_nav:
                self.on_nav([i16(1 + 2 * k) for k in range(6)] if d[0] & 1 else None, (u32(13), u32(17), u32(21)), now)
        elif kind == KP_NMEA:
            if self.on_nmea:
                self.on_nmea(d.decode("ascii", "ignore"))
        elif kind == KP_GUC and len(d) >= 13:
            p = {"plugged": bool(d[0] & 4), "cut": bool(d[0] & 8), "v": None, "a": None, "cells": None, "temp": None}
            if d[0] & 1:
                p["v"], p["a"] = int.from_bytes(d[3:5], "little") * 0.00125, i16(1) * 2.5e-6 / self.shunt
            if d[0] & 2:
                taps = [0.0] + [i16(5 + 2 * k) * m / 8000 for k, m in enumerate(self.CELL_DIV)]
                p["cells"] = [b - a for a, b in zip(taps, taps[1:])]
                p["temp"] = ntc_c(i16(11) / 26400)
            if d[0] & 16 and len(d) >= 17:                   # motor bölge kartı (koruma.md § 3, bolge/src/isi.h): motor ve ESC NTC'leri
                p["motor"], p["esc"] = ntc_c(i16(13) / 26400), ntc_c(i16(15) / 26400)
                if len(d) >= 19:                             # direksiyon servosunun şöntü, V (GÜÇ KARTI U11; saglik-gecmisi.md § 3)
                    p["servo"] = None if i16(17) == 0x7FFF else i16(17) * 2.5e-6
            self.power = (now, p)
        elif kind == KP_SAV_DURUM and len(d) >= 3 and d[0] <= 5:
            self.sav = (now, (d[0], int.from_bytes(d[1:2], "little", signed=True), d[2]))
        elif kind == KP_DURUM and len(d) >= 12:
            self.uyumsuz = d[0] != KP_PROTO
            if self.uyumsuz:
                if not self.status:
                    log.warning("%s köprü sürümü %d, beklenen %d: kart yazılımını güncelle", self.kart.ad if self.uart else "ANA KART", d[0], KP_PROTO)
                return
            if self.uart:
                self.yeni = bool(d[11] & 2)
                if (e := self.status) and (e[0] < self.kim_t and now - e[0] < 0.13 or now - e[0] < 0.5 and d[5] != e[1]["seq"]):
                    self.duydu, self.duydu_t = True, now     # sorumuza sırası gelmeden cevap ya da yeni sürüş paketimizin numarası
            i2c = d[16] | d[17] << 8 if len(d) >= 18 else None
            if i2c is not None:
                if self.i2c_son is not None and i2c > self.i2c_son and now - self.i2c_t >= 60:
                    self.i2c_t = now
                    log.warning("ANA KART'ın I2C hattında hata: açılıştan beri %d. Sensör kablolarını kontrol et", i2c)
                self.i2c_son = i2c
            self.status = (now, {"fw": f"{d[1]}.{d[2]}.{d[3]}", "drive": min(d[4], 2), "seq": d[5], "reset": d[6],
                                 "dropped": d[7] | d[8] << 8, "bad": d[9] | d[10] << 8,
                                 "esc": min(d[12] & 15, ED_KAPANDI) if len(d) >= 14 else ED_OKUNMUYOR, "esc_n": d[12] >> 4 if len(d) >= 14 else 0,
                                 "tca": d[13] & 0x7F if len(d) >= 14 and d[13] & 0x80 else None, "tur_ms": d[14] if len(d) >= 15 else None,
                                 "kapanis": bool(d[11] & 1), "kapanis_red": bool(d[11] & 4), "kacak": bool(d[11] & 8), "acil": d[11] & 112,
                                 "dir": d[15] if len(d) >= 18 else None, "i2c": i2c})
            if d[11] & 48:
                self.acil_tut = True

    # ---- CAN veri yolu (ZoneLink) ----
    @staticmethod
    def wire(cid):
        """Orta bölgenin kareleri USB'de biter, 500 kbit/s'lik hatta çıkmaz (sıcaklık karesi hariç: öbür kartlar dinler)."""
        return cid & 7 != ZONE_IDS["M"] or cid & 0x7F8 == ID_THERMAL

    def send(self, cid, data):
        data = bytes(data)
        if self.susuyor() and cid != ID_ESTOP:
            return True                                      # yalnız sus(): ZoneLink hata saymasın
        kare = (cid & 0x7FF | len(data) << 12).to_bytes(2, "little") + data
        if not self.uart or cid >> 8 == 0 or cid & 0x7F8 == ID_HEARTBEAT:     # sınıf 0: acil durdurma, kip
            return self._write(kp_packet(KP_CAN, kare))
        with self.sira_var:
            if self.ser is None:
                return False
            self.sira[ID_LED_BEGIN <= cid < ID_ISIK_CMD].append(kare)
            self.sira_var.notify()
            return True

    def recv(self, timeout=0.0):
        try:
            return self.rx.popleft()
        except IndexError:
            return None

    def close(self):
        self.closing = True

    def off_all(self):
        """CarDrive kapanışı: izin biti 0 → kart DRIVE_EN'i hemen kapatır (susma süresini beklemez)."""
        self._write(kp_packet(KP_SURUS, bytes([self.seq, 0]) + self.neutral_us.to_bytes(2, "little") * 3))

    def savrulma(self, yuk):
        """Savrulma düzeltmesinin ayarı (savrulma.py). Eski kart yazılımı bu paketi yok sayar."""
        if not self.susuyor():
            self._write(kp_packet(KP_SAVRULMA, yuk))

    def koruma_yolla(self):
        """Direksiyon ve motor kaçağı eşikleri: saniyede bir, "arızayı sil" sürerken 0,1 sn'de bir. Pilot'un çevriminden, sürüş paketinden ayrı."""
        now = self.clock()
        sil = now < self.dir_sil_t
        if not self.susuyor() and now - self.korum_t >= (0.1 if sil else 1.0):
            self.korum_t = now
            self._write(kp_packet(KP_KORUMA, bytes([self.korum[0] | (2 if sil else 0)]) + self.korum[1:]))

    def sav_durum(self, now):
        """Karttan (durum, düzeltme %, düzeltme sayısı); 0,5 sn'dir gelmediyse None."""
        return self.sav[1] if self.sav and self.clock() - self.sav[0] < 0.5 else None

    # ---- sürüş (CarDrive) ----
    def pulse_us(self, ch, us):
        """Direksiyon saklanır, gazla birlikte tek pakette gider."""
        us = int(round(us))
        if ch == self.ch["steer"]:
            self.steer_us = us
        elif ch == self.ch["esc"]:
            self.seq = (self.seq + 1) & 0xFF
            if us != self.neutral_us:
                self.gaz_t = self.clock()
            if self.susuyor():
                return
            now = self.clock()
            flags = SB_IZIN | (SB_ESC_AC if self.esc_ac else 0) | (SB_ESC_DENE if now < self.esc_dene_t else 0) | (SB_FREN if self.fren else 0)
            if self.acil_tut:
                flags = 0                                    # kart bunu görünce tutmayı bırakır; izin ancak sürücünün komutuyla döner
            self.fren = False
            self._write(kp_packet(KP_SURUS, bytes([self.seq, flags]) + b"".join(v.to_bytes(2, "little") for v in (self.steer_us, us, self.neutral_us))))

    def esc_yeniden(self):
        """ESC açılmadıysa ya da kendi kapandıysa kart üç hak daha kullansın (bayrak 0,3 sn yinelenir: paket kaybolabilir)."""
        self.esc_dene_t = self.clock() + 0.3

    def direksiyon(self):
        """Kartın direksiyon servosu akımından çıkardığı durum (direksiyon.h DirDurum); bağlantı yoksa ya da kart yazılımı eskiyse None."""
        return self.status[1].get("dir") if self.status and self.clock() - self.status[0] < 1.0 else None

    def direksiyon_sil(self):
        """Kart arızayı unutsun (bayrak 0,5 sn yinelenir). Kart bunu yalnız gaz nötrde ve teker dururken kabul eder."""
        self.dir_sil_t, self.korum_t = self.clock() + 0.5, -10.0

    def kacak(self):
        """Kart, sürüş kapalıyken motor akımı görüp gücü kesmeye mi karar verdi (kacak.h)?"""
        return bool(self.status and self.clock() - self.status[0] < 1.0 and self.status[1].get("kacak"))

    def acil(self):
        """Acil durdurma bayrakları (acil.h): 16 düğme basılı, 32 kart yeniden açma komutu bekliyor, 64 ESC'nin gücü kesilemiyor. Eski kartta 0."""
        return self.status[1].get("acil", 0) if self.status and self.clock() - self.status[0] < 1.0 else 0

    def acil_ac(self):
        """Sürücü aracı yeniden açtı. Düğme bırakılmadıysa ya da kart hâlâ tutuyorsa False: tutma sürer."""
        if self.acil_tut and self.status and self.clock() - self.status[0] < 0.5 and not self.status[1].get("acil", 0) & 48:
            self.acil_tut = False
        return not self.acil_tut

    def esc(self):
        """ESC durumu (ED_*); bağlantı yoksa None."""
        return self.status[1]["esc"] if self.status and self.clock() - self.status[0] < 1.0 else None

    def gaz_kapali(self):
        """Kartın bekçisi gazı geçirmiyor mu (surus.h: çıkış kapalı ya da 3 sn'lik nötr beklemesi)? Bağlantı yoksa False: onu drive_lock söyler."""
        return bool(self.status and self.clock() - self.status[0] < 1.0 and self.status[1]["drive"] != SURUS_ACIK)

    def surus_kapali(self):
        """Kart sürüş çıkışını kapattığını söyledi mi (taze DURUM, surus.h SD_KAPALI)?"""
        return bool(self.status and self.clock() - self.status[0] < 0.5 and self.status[1]["drive"] == 0)

    def guc_giris(self):
        """GÜÇ KARTI'nın TCA9534 girişleri (TG_*); kart yoksa None."""
        return self.status[1]["tca"] if self.status and self.clock() - self.status[0] < 1.0 else None

    # ---- ölçüm (Battery, ChargeSense) ----
    def _p(self, key):
        return self.power[1].get(key) if self.power and self.clock() - self.power[0] < 1.0 else None

    def volts(self):
        v = self._p("v")
        if v is None:
            raise OSError("INA226 verisi yok")
        return v

    def amps(self):
        return self._p("a")

    def cells(self):
        return self._p("cells")

    def batt_temp(self):
        return self._p("temp")

    def motor_isi(self, ad):
        """Motor ya da ESC sıcaklığı (°C); sensör yoksa, kopuksa ya da veri bayatsa None."""
        return self._p(ad)

    def servo_volt(self):
        """Direksiyon servosunun şöntündeki gerilim (V); ölçülmüyorsa None. Amper: servo_saglik.py."""
        return self._p("servo")

    def charge_present(self):
        return self._p("plugged")

    def charge_cut(self):
        return bool(self._p("cut"))

    # ---- kapanış ----
    def power_off(self, delay_s):
        """Kart delay_s sonra PWR_KILL_N'i çeker: Pi'nin kapanması bu sürede bitmiş olmalı. Sürüş çıkışı açıkken ya da teker dönerken
        kart reddeder; sonuç DURUM'dadır (kapanis, kapanis_red)."""
        return self._write(kp_packet(KP_KAPAT, bytes([0xB7, 0x4D, int(clamp(delay_s, 5, 120))])))

    def wait_ready(self, timeout):
        end = time.monotonic() + timeout
        hazir = lambda: self.status is not None and (self.duydu or not self.uart)     # noqa: E731
        while not hazir() and time.monotonic() < end:
            time.sleep(0.05)
        return hazir()


def kart_yok_metni(b):
    """Uçbirim araçları: seri hattaki kart neden yok, ne yapmalı. USB'li kartta None (cümle eskisi gibi kalır)."""
    if not b.uart:
        return None
    k = "uyumsuz" if b.uyumsuz else "sagir" if b.port and not b.duydu else b.sorun or "sessiz"
    return f"{b.kart.sorun[k]} ({beyin_bagi.kapi(b.cfg)}): {b.kart.ne[k]}"


def open_can_bus(cc):
    """python-can varsa onu, yoksa ham SocketCAN'i açar. Açılamazsa OSError."""
    if cc.get("interface") == "kopru":
        raise OSError("ANA KART köprüsü açılmadı")            # EspBridge'i Hardware açar ve ZoneLink'e verir
    try:
        import can
    except ImportError:
        return SocketCanBus(cc["channel"])
    try:
        return PythonCanBus(can, cc)
    except Exception as exc:                                 # arayüz yok, izin yok…
        raise OSError(str(exc))


class SimZone:
    """Bölge kartının Python benzetimi (--sim ve sunucusuz testler). Aygıt yazılımının çekirdeğiyle aynı kurallar:
    eşleşme, kalp atışı, LED aktarımı + ortak gösterim, Pi 600 ms susunca güvenli durum, servo güvenli konumu,
    sıcaklık / fan / şarj telemetrisi, arıza kodları. Asıl çekirdek bolge/src (C++); tests/test_can_cekirdek.py ikisini karşılaştırır."""
    SAFE_SERVO = 0

    def __init__(self, zone, zmap, temp=38.0):
        self.zone, self.node, self.map = zone, ZONE_IDS[zone], zmap
        self.fw = (0, 6, 0)                                  # bolge/src/protokol.h FW_* ile aynı
        self.n = zmap.count[zone]
        self.state, self.paired, self.session = ZS_WAIT, False, 0
        self.estop = self.blackout = self.forced_safe = self.service = False
        self.pi_hb, self.pair_t = None, 0.0
        self.shown, self.shown_no, self.need_key, self.stream_valid = bytes(3 * self.n), 0, True, False
        self.rx, self.staged = None, None
        self.ok = self.bad = 0
        self.servo = {ch: {"pos": 0.0, "target": 0.0, "speed": 3000.0} for names in CAN_SERVOS.values() for z, ch in names if z == zone}
        self._inputs = set()                                 # etkin girişler (pim düzeyi); inputs: yalnız açık opsiyonlar
        self.ops = 0                                         # Pi'nin PAIR ile bildirdiği opsiyonlar
        self.temp, self.air, self.fan, self.fan_override = temp, None, 0, 0   # kart °C, hava °C (orta giriş / arka çıkış), fan 0…255
        self.fans = CAN_FANS[zone]
        self.stalled = 0                                     # deneme: duran fanların bit maskesi
        # Park sensörleri: kanal → mesafe (m) | None (yankı yok) | "near" | "fault". Panel maskeleri: takılı, izlenen.
        self.park = [None] * PARK_CH
        self.park_mode, self.park_mask, self.park_seq, self.park_cycles, self.t_park = PM_ON, 0x0F, 0, 0, None
        self.dusme, self.ops_ek = 0.07, 0                    # aşağı bakan sensörün okuması: m | None (yankı yok) | "fault"; opsiyon biti
        self.park_mute = False                               # deneme: kart PARK_DIST göndermeyi kesti
        self.panel_all = sum(1 << b for b, *_ in CAN_PANELS[zone])
        self.panels, self.panels_known = self.panel_all, 0
        self.kit = None                                      # kit tanıma pedleri (arka kart): None = ped yok, yoksa KIT_KOD'dan ad
        self.ring_cmd, self.ring_until = CR_OFF, 0.0
        self.dtc = {}                                        # kod → [önem, etkin]
        self.lines = {}                                      # ekran (ön): satır → metin
        self.sade = None                                     # sade ışık çıkışı (zone_m_tek): None ya da isik_sade_ac() sözlüğü
        self.radyo, self.ir_alici, self._ir_say, self.t_radyo, self.t_estop = None, False, 0, 0.0, -1.0      # radyo: radyo.SimKart (zone_f_oyun)
        self._parts = {}
        self.tx, self.seq = [], 0
        self.t_hb = self.t_hello = self.t_slow = self.t_dtc = 0.0
        self.t_last = None
        self.hb_now = False
        self.stale = 0
        self.pi_ms = self.pi_ms_at = 0

    def has(self, ops):
        """ops: opsiyon adı ya da None (her zaman var)."""
        return ops is None or bool(self.ops >> OPSIYONLAR.index(ops) & 1)

    @property
    def inputs(self):
        return {n for n in self._inputs if self.has(CAN_INPUT_OPT.get(n))}

    def servo_on(self, ch):
        return any(self.has(CAN_SERVO_OPT[ad]) for ad, yer in CAN_SERVOS.items() if (self.zone, ch) in yer)

    def isik_sade_ac(self):
        """Kart zone_m_tek yazılımıyla derlenmiş gibi: sade.h'nin eşi."""
        self.sade = {"cfg": None, "takili": 0, "istenen": 0, "hata": 0, "ozet": 0, "istek": bytes(5), "at": 0.0, "bildir": False, "t": 0.0}

    def _isik_ayar(self, d):
        s, oz = self.sade, crc16(d[:7])
        if s["ozet"] == oz and s["cfg"]:
            return
        pin, takili, hata = {}, 0, 0
        for i, k in enumerate(isik_sade.KANAL):
            if d[0] >> i & 1:
                p = d[2 + i] or isik_sade.VARSAYILAN[k]
                if p not in isik_sade.PINLER or p in pin.values():
                    hata = 2 if p in pin.values() else 1
                    continue
                pin[k], takili = p, takili | 1 << i
        s.update(cfg=bytes(d[:7]), pin=pin, takili=takili, istenen=d[0] & 31, hata=hata, ozet=oz, bildir=True)

    def lambalar(self, now):
        """{kanal: 0…255}: kartın pinlere yazdığı (yalnız takılı kanallar). Desenler sade.h ile aynı."""
        s = self.sade
        if not s or not s["cfg"]:
            return {}
        ms, st = int(now * 1000), self.state
        bir, iki, d = 255 * (ms // 500 % 2), 255 * (ms // 250 % 2), [0] * 5
        if st == ZS_RUN and now - s["at"] <= CAN_PI_TIMEOUT_S:
            d = list(s["istek"])
        elif st in (ZS_RUN, ZS_SAFE):
            d = [38, 64, bir, bir, 0]
        elif st == ZS_ESTOP:
            d = [38, iki, iki, iki, 0]
        elif st == ZS_WAIT:
            d = [9, 10, 0, 0, 0]
        elif st == ZS_SERVICE:
            d = [0, 0, 128, 128, 0]
        return {k: (d[i] if s["cfg"][1] >> i & 1 else 255 if d[i] >= 64 else 0) for i, k in enumerate(isik_sade.KANAL) if s["takili"] >> i & 1}

    # Deneme kolaylıkları
    def ir_vurus(self, kod, now):
        """Kızılötesi alıcı bir atış çözdü."""
        if self.ir_alici and self.state in (ZS_RUN, ZS_SERVICE):
            self._ir_say = (self._ir_say + 1) & 255
            self._send(ID_IR_VURUS, bytes([kod, self._ir_say]) + (int(now * 1000) & 0xFFFF).to_bytes(2, "little"))

    def _radyo_adim(self, now):
        r = self.radyo
        r.adim(now)
        if neden := r.dur():                                 # Pi'yi beklemeden, nedeni sürdükçe yinelenir
            if not self.estop or now >= self.t_estop:
                self.t_estop = now + 0.2
                self._send(ID_ESTOP, bytes([neden, 0]))
            self.estop = True
        if r.bildir or now >= self.t_radyo:
            r.bildir, self.t_radyo = False, now + 0.25
            self._send(ID_RADYO_DURUM, r.durum())
        for _ in range(min(4, len(r.olay))):
            self._send(ID_RADYO, r.olay.pop(0))

    def set_input(self, name, active, now=None):
        if name not in CAN_INPUTS[self.zone]:
            raise ValueError(f"{name}: {self.zone} kartında böyle bir giriş yok")
        (self._inputs.add if active else self._inputs.discard)(name)
        if not self.has(CAN_INPUT_OPT.get(name)):
            return
        self._send(ID_INPUT_EVT, bytes([INPUT_NAMES.index(name), 1 if active else 0, 0, 0, 0, 0]))

    def press(self, name, long=False):
        self._send(ID_INPUT_EVT, bytes([INPUT_NAMES.index(name), 2 if long else 1, 0, 0, 0, 0]))

    @property
    def drive_en(self):
        return self.zone == "M" and self.state in (ZS_RUN, ZS_SERVICE)

    @property
    def led_mode(self):
        return {ZS_RUN: "stream", ZS_SAFE: "safe", ZS_SERVICE: "service", ZS_BLACKOUT: "off", ZS_ESTOP: "estop"}.get(self.state, "wait")

    def set_panels(self, present, known):
        """Panel kontaklarının varlık pinleri (bit maskesi); izlenmeyen kontak takılı sayılır."""
        self.panels, self.panels_known = (present | ~known) & self.panel_all, known & self.panel_all

    def panel_park_mask(self):
        m = 0x0F
        for bit, _k, _ad, chans in CAN_PANELS[self.zone]:
            if not self.panels >> bit & 1:
                for ch in chans:
                    m &= ~(1 << ch)
        return m

    def park_raw(self):
        """PARK_DIST'te gidecek 6 ham değer (çekirdekteki closeCycle ile aynı öncelik)."""
        present, out = self.panel_park_mask(), []
        for ch in range(PARK_CH):
            if not present >> ch & 1:
                out.append(PD_ABSENT)
            elif not self.park_mask >> ch & 1 or (self.zone == "R" and ch in (1, 2) and "rear_hatch" in self.inputs):
                out.append(PD_SKIP)
            else:
                out.append(park_raw(self.park[ch]))
        asagi = park_raw(self.dusme) if self.ops_ek & 1 and self.zone in "FR" else PD_SKIP
        return out + [asagi] + [PD_SKIP] * (PARK_SLOTS - PARK_CH - 1)

    @property
    def ring(self):
        """Şarj portu halkasının durumu (yalnız arka kart): Pi'nin yazdığı, yoksa kapak açıkken beyaz."""
        if self.zone != "R":
            return CR_OFF
        return self.ring_cmd if self.ring_cmd else (CR_DOOR if "charge_door" in self.inputs else CR_OFF)

    def lock_mask(self):
        return ((2 if "nose_hood" in self.inputs else 0) | (4 if "body_hood" in self.inputs else 0)
                | (32 if self.temp is not None and self.temp >= 75 else 0) | (128 if self.estop else 0))

    def _send(self, base, data):
        self.tx.append((base + self.node, bytes(data)))

    def _fail(self):
        self.bad += 1
        self.rx = None
        if not self.need_key:
            self.need_key = self.hb_now = True

    def on_frame(self, cid, data, now):
        base, node = cid & 0x7F8, cid & 7
        if base == ID_ESTOP:
            self.estop = self.hb_now = True
            return
        if base == ID_HEARTBEAT:
            if node == 0 and len(data) >= 8:
                self.pi_hb = now
                self.pi_ms, self.pi_ms_at = int.from_bytes(data[5:8], "little"), now
                if self.paired and data[4] != self.session:
                    self.paired = False
                if data[1] in (PS_RUN, PS_SERVICE):
                    self.blackout, self.service = False, data[1] == PS_SERVICE
                if data[2] & PF_ESTOP:
                    self.estop = True
            return
        if node not in (0, self.node):
            return
        if base == ID_MODE_CMD and data:
            if len(data) > 1 and data[1] & 1:
                self.estop = False
            if data[0] == MC_RUN:
                self.forced_safe = self.service = self.blackout = False
            elif data[0] == MC_SAFE:
                self.forced_safe, self.service = True, False
            elif data[0] == MC_BLACKOUT:
                self.blackout = True
            elif data[0] == MC_SERVICE:
                self.service, self.forced_safe = True, False
        elif base == ID_PAIR and len(data) >= 4:
            if data[3] == 2:                                 # Pi (yeniden) başladı: tanış
                self.paired, self.t_hello = False, -1.0
                return
            once, self.paired = self.paired, data[3] == 0 and data[0] == CAN_PROTO[0]
            if self.paired and not once:
                self.pair_t = now
            self.session = data[2] if self.paired else self.session
            if self.paired:
                self.ops = data[4] if len(data) >= 5 else 0
                self.ops_ek = data[5] if len(data) >= 6 else 0
            self._dtc("U-035", not self.paired)
            self.hb_now = True
        elif base == ID_LED_BEGIN and self.state == ZS_RUN and len(data) >= 7:
            self.rx = None
            if not data[1] & 1 and (data[2] != self.shown_no or self.need_key):
                return self._fail()
            self.rx = {"no": data[0], "key": bool(data[1] & 1), "len": int.from_bytes(data[3:5], "little"),
                       "crc": int.from_bytes(data[5:7], "little"), "buf": bytearray(), "seq": 0}
            if self.rx["len"] == 0:
                self._finish()
        elif base == ID_LED_DATA and self.state == ZS_RUN and self.rx:
            if len(data) < 2 or data[0] != self.rx["seq"]:
                return self._fail()
            self.rx["buf"] += data[1:]
            self.rx["seq"] += 1
            if len(self.rx["buf"]) >= self.rx["len"]:
                self._finish()
        elif base == ID_RADYO_CFG and self.radyo and data:
            self.radyo.ayar(data, crc16)
        elif base == ID_RADYO_YAY and self.radyo and self.state == ZS_RUN:
            self.radyo.yay(data)
        elif base == ID_ISIK_CFG and self.sade and len(data) >= 7:
            self._isik_ayar(data)
        elif base == ID_ISIK_CMD and self.sade and self.state == ZS_RUN and len(data) >= 5:
            self.sade.update(istek=bytes(data[:5]), at=now)
        elif base == ID_LED_SYNC and self.state == ZS_RUN and data and self.staged:
            st, self.staged = self.staged, None
            if st["no"] != data[0]:
                return self._fail()
            self.shown, self.shown_no, self.stream_valid = st["px"], st["no"], True
            self.ok += 1
            if st["key"]:
                self.need_key = False
        elif base == ID_OUTPUT_CMD and len(data) >= 4 and data[0] == OUT_FAN:
            self.fan_override, self.fan_override_until = data[1], now + int.from_bytes(data[2:4], "little") / 1000
        elif base == ID_OUTPUT_CMD and len(data) >= 4 and data[0] == OUT_CHG_RING:
            ttl = int.from_bytes(data[2:4], "little") / 1000
            self.ring_cmd, self.ring_until = (data[1] if data[1] <= CR_FAULT else CR_OFF), (now + ttl if ttl else math.inf)
        elif base == ID_PARK_CMD and len(data) >= 5:
            self.park_mode, self.park_mask = min(data[0], PM_NEAR), data[1] & 0x0F
        elif base == ID_SERVO_CMD and len(data) >= 4 and data[0] in self.servo and self.servo_on(data[0]) and self.state in (ZS_RUN, ZS_SERVICE):
            if len(data) >= 6:
                pi_now = (self.pi_ms + int((now - self.pi_ms_at) * 1000)) & 0xFFFF
                age = ((pi_now - int.from_bytes(data[4:6], "little") + 0x8000) & 0xFFFF) - 0x8000
                if age > 500 or age < -200:
                    self.stale += 1
                    return
            s = self.servo[data[0]]
            s["target"] = min(1000, int.from_bytes(data[1:3], "little"))
            s["speed"] = data[3] * 10.0 if data[3] else 3000.0
        elif base == ID_DTC_CMD and data:
            if data[0] in (2, 3):
                code = dtc_decode(int.from_bytes(data[1:3], "little")) if data[0] == 2 and len(data) >= 3 else None
                self.dtc = {c: v for c, v in self.dtc.items() if v[1] or (code and c != code)}
            elif data[0] == 1:
                for c in self.dtc:
                    self._dtc_evt(c)
        elif base == ID_DISP_LINE and self.zone == "F" and data:
            line, part = data[0] >> 4, data[0] & 15
            if part == 0:
                self._parts[line] = b""
            self._parts[line] = self._parts.get(line, b"") + bytes(data[1:])
            if len(data) < 8 or b"\0" in data[1:] or part == 3:
                self.lines[line] = self._parts[line].split(b"\0")[0].decode("utf-8", "replace")

    def _finish(self):
        rx, self.rx = self.rx, None
        payload = bytes(rx["buf"][:rx["len"]])
        if crc16(payload) != rx["crc"]:
            return self._fail()
        px = led_runs_apply(bytes(3 * self.n) if rx["key"] else self.shown, payload)
        if px is None:
            return self._fail()
        self.staged = {"no": rx["no"], "key": rx["key"], "px": px}

    def _dtc(self, code, active):
        cur = self.dtc.get(code)
        if active and not (cur and cur[1]):
            self.dtc[code] = [_SEV.index(DTC_TABLE[code][1]), True]
            self._dtc_evt(code)
        elif not active and cur and cur[1]:
            cur[1] = False
            self._dtc_evt(code)

    def _dtc_evt(self, code):
        sev, active = self.dtc[code]
        self._send(ID_DTC_EVT, dtc_encode(code).to_bytes(2, "little") + bytes([(1 if active else 0) | 2 | sev << 2, 1, 0, 0, 0, 0]))

    def tick(self, now):
        if self.t_last is None:
            self.t_boot = now
        dt, self.t_last = (0.0 if self.t_last is None else min(0.2, now - self.t_last)), now
        fresh = self.pi_hb is not None and now - self.pi_hb <= CAN_PI_TIMEOUT_S
        if self.radyo:
            self._radyo_adim(now)
        st = (ZS_ESTOP if self.estop else ZS_BLACKOUT if self.blackout else ZS_WAIT if not self.paired
              else ZS_SAFE if not fresh or self.forced_safe else ZS_SERVICE if self.service else ZS_RUN)
        if st != self.state:
            if st == ZS_RUN:
                self.need_key, self.stream_valid, self.rx, self.staged = True, False, None, None
                if self.sade:
                    self.sade.update(istek=bytes(5), at=now)
            self.state, self.hb_now = st, True
        live = self.state in (ZS_RUN, ZS_SERVICE)
        k = "FMR".index(self.zone)
        sessiz = self.pi_hb is not None or now - self.pair_t > CAN_PI_TIMEOUT_S if self.paired else now - self.t_boot > 5.0     # bolge.h ile aynı
        self._dtc("U-022", not fresh and not self.blackout and sessiz)
        if self.fan_override and (now >= getattr(self, "fan_override_until", 0) or not live):
            self.fan_override = 0
        if self.ring_cmd and now >= self.ring_until:
            self.ring_cmd = CR_OFF
        # Park: çevrim başına (37,5 ms) bir PARK_DIST; yalnız RUN / SERVICE'te. Arızalı kanal C-06x, takılı olmayan panel bilgi kodu.
        present = self.panel_park_mask()
        for ch in range(PARK_CH):
            self._dtc(park_dtc(self.zone, ch), live and self.park[ch] == "fault" and bool(present >> ch & 1))
        self._dtc(f"B-06{4 + self.node}", self.panels != self.panel_all)
        if not live or self.park_mode == PM_OFF:
            self.t_park = None
        elif self.t_park is None:
            self.t_park = now
        elif now - self.t_park >= 0.0375 - 1e-6:
            self.t_park += 0.0375 * max(1, int((now - self.t_park + 1e-6) / 0.0375))
            self.park_cycles += 1
            if not self.park_mute:
                self._send(ID_PARK_DIST, park_pack(self.park_raw(), self.park_seq))
            self.park_seq = (self.park_seq + 1) & 15
        if self.temp is not None:
            self._dtc(f"P-06{1 + k}", 60 <= self.temp < 75)
            self._dtc(f"P-06{4 + k}", self.temp >= 75)
            self.fan = self.fan_override or (0 if self.temp < 45 else min(255, int(77 + (self.temp - 45) * 7.1)))
        if not self.fans:
            self.fan = 0                                     # fanı olmayan kart (ön) hep 0 bildirir
        self._dtc(f"P-06{7 + k}", bool(self.stalled))
        if self.zone == "F":
            self._dtc("B-062", "nose_hood" in self.inputs)
        elif self.zone == "M":
            self._dtc("B-060", "body_hood" in self.inputs)
            self._dtc("B-061", "deck" in self.inputs)
            self._dtc("B-070", "wet_l" in self.inputs)
            self._dtc("B-071", "wet_r" in self.inputs)
        else:
            self._dtc("B-063", "rear_hatch" in self.inputs)
            self._dtc("B-064", "charge_door" in self.inputs)
        for ch, s in self.servo.items():
            if not live:
                s["target"], s["speed"] = (s["pos"] if (self.zone, ch) in CAN_SERVO_HOLD else self.SAFE_SERVO), 1500.0
            d, lim = s["target"] - s["pos"], s["speed"] * dt
            s["pos"] = s["target"] if abs(d) <= lim else s["pos"] + math.copysign(lim, d)
        if self.hb_now or now - self.t_hb >= CAN_ZONE_HB_S:
            self.hb_now, self.t_hb = False, now
            flags = ((ZF_NEED_KEY if self.need_key else 0) | (ZF_DTC if any(v[1] for v in self.dtc.values()) else 0)
                     | (ZF_PAIRED if self.paired else 0) | (ZF_ESTOP if self.estop else 0) | (ZF_DRIVE_EN if self.drive_en else 0)
                     | (0 if self.state == ZS_RUN and self.stream_valid else ZF_LED_LOCAL))
            self._send(ID_HEARTBEAT, bytes([self.seq & 0xFF, self.state, flags, self.lock_mask(), self.shown_no, self.session, 0, min(255, int(now))]))
            self.seq += 1
        if not self.paired and now - self.t_hello >= 0.5:
            self.t_hello = now
            self._send(ID_HELLO, bytes([CAN_PROTO[0], CAN_PROTO[1], *self.fw, 1, self.node, 0]))
            self._send(ID_CAPS, bytes([self.n, sum(1 for s in self.map.segments if s[0] == self.zone), sum(map(self.servo_on, self.servo)), 0])
                       + self.map.crc(self.zone).to_bytes(2, "little") + ((isik_sade.FT_SADE if self.sade else 0) | (256 if self.radyo else 0) | (512 if self.ir_alici else 0)).to_bytes(2, "little"))
        if self.sade and (self.sade["bildir"] or now - self.sade["t"] >= 1.0):
            s = self.sade
            s.update(bildir=False, t=now)
            self._send(ID_ISIK_STAT, bytes([s["takili"], s["istenen"], s["hata"]]) + s["ozet"].to_bytes(2, "little"))
        if now - self.t_slow >= 1.0:
            self.t_slow = now
            t = 0x7FFF if self.temp is None else int(round(self.temp * 10))
            air = 0x7FFF if self.air is None or not self.has("sht40") else int(round(self.air * 10))
            rpm = [0 if self.stalled >> i & 1 or i >= self.fans else min(255, self.fan * 20 // 30) for i in range(2)]
            self._send(ID_THERMAL, t.to_bytes(2, "little", signed=True) + air.to_bytes(2, "little", signed=True) + bytes([self.fan, rpm[0], rpm[1]])
                       + bytes([(THF_STALL if self.stalled & 1 else 0) | (THF_STALL1 if self.stalled & 2 else 0) | (THF_SENSOR if self.temp is None else 0)
                                | (THF_OVERRIDE if self.fan_override else 0)
                                | (THF_HOT if self.temp is not None and self.temp >= 60 else 0) | (THF_CRIT if self.temp is not None and self.temp >= 75 else 0)]))
            self._send(ID_DRIVE_LOCK, bytes([self.lock_mask(), 0]))
            self._send(ID_PANEL_STAT, bytes([self.panels, self.panels_known, 0 if self.kit is None else KITF_OKUNDU | KIT_KOD.index(self.kit)]))
            if live:
                ok = sum(1 << ch for ch in range(PARK_CH) if self.park[ch] != "fault") & present
                self._send(ID_PARK_STAT, bytes([ok, 0, 0, 70]) + (self.park_cycles & 0xFFFF).to_bytes(2, "little") + bytes([0, present]))
            for ch, s in self.servo.items():
                if not self.servo_on(ch):
                    continue
                self._send(ID_SERVO_STATE, bytes([ch]) + int(s["pos"]).to_bytes(2, "little") + int(s["target"]).to_bytes(2, "little")
                           + bytes([(1 if s["pos"] != s["target"] else 0) | (0 if live else 2)]))
            for c, v in self.dtc.items():                    # etkin kodlar yeniden bildirilir
                if v[1]:
                    self._dtc_evt(c)


class LoopBus:
    """Süreç içi sahte CAN: SimZone'ları taşır. Mac'te vcan yok; --sim ve testler bunu kullanır."""
    name = "benzetim"

    def __init__(self, zones=()):
        self.zones = list(zones)
        self.rx = []                                         # Pi'nin alacağı kareler
        self.sent = []                                       # Pi'nin gönderdiği kareler (testler bakar)
        self.drop = None                                     # f(kimlik, veri) → True ise kare hatta kaybolur
        self.now = 0.0
        self.keep = False

    @classmethod
    def with_zones(cls, zmap):
        zones = [SimZone(z, zmap, temp=t) for z, t in (("F", 36.0), ("M", 48.0), ("R", 39.0))]
        zones[1].air, zones[2].air = 27.0, 31.0              # giriş havası (orta kart) ve çıkış havası (arka kart)
        return cls(zones)

    def send(self, cid, data):
        data = bytes(data)
        if self.keep:
            self.sent.append((cid, data))
        if self.drop and self.drop(cid, data):
            return True
        for z in self.zones:
            z.on_frame(cid, data, self.now)
        return True

    def tick(self, now):
        self.now = now
        for z in self.zones:
            z.tick(now)
            for cid, data in z.tx:
                self.rx.append((cid, data))
                for o in self.zones:                         # bölgeler birbirinin karelerini de duyar (acil durdurma)
                    if o is not z:
                        o.on_frame(cid, data, now)
            z.tx.clear()

    def recv(self, timeout=0.0):
        return self.rx.pop(0) if self.rx else None

    def close(self):
        pass


class ChargeSense:
    """Şarj fişinin "takılı" pimi (port → GÜÇ KARTI → ANA KART ESP32'si; yol B'de Pi GPIO). Araçta şarj devresi
    yok: evre ve doluluk INA226'dan çıkarılır (ChargeMonitor). Pin verilmemişse ya da GPIO açılamazsa durum bilinmez
    (None): kilit de uyarı da üretilmez."""

    def __init__(self, cc, board=None):
        """board: ANA KART köprüsü; varsa fişi o okur (present_pin kullanılmaz)."""
        self.c, self.board = cc.get("charge") or {}, board
        self.sim = None                                      # deneme / benzetim: {"present": bool}
        self.lg = self.h = None
        self.error = None
        if board is not None or self.c.get("present_pin") is None:
            return
        try:
            import lgpio
            self.lg, self.h = lgpio, open_gpiochip(lgpio)
            pull = lgpio.SET_PULL_UP if self.c.get("active_low", True) else lgpio.SET_PULL_DOWN
            lgpio.gpio_claim_input(self.h, self.c["present_pin"], pull)
        except Exception as exc:                             # lgpio yok, pin dolu, Pi değil…
            self.error, self.h = str(exc), None
            log.warning("Şarj fiş pimi okunamıyor (%s): şarjda sürüş kilidi devre dışı", exc)

    def read(self):
        """Fiş takılı mı? None: bilinmiyor."""
        if self.sim is not None:                             # yalnız benzetim ve deneme
            return bool(self.sim.get("present")) if isinstance(self.sim, dict) else bool(self.sim)
        if self.board is not None:
            return self.board.charge_present()
        if self.h is None:
            return None
        try:
            level = self.lg.gpio_read(self.h, self.c["present_pin"])
        except Exception:
            return None
        return (level == 0) if self.c.get("active_low", True) else (level == 1)

    def close(self):
        if self.h is not None:
            try:
                self.lg.gpiochip_close(self.h)
            except Exception:
                pass
            self.h = None


class ZoneLink:
    """Pi ↔ üç bölge kartı. LedStrip ile aynı arayüz (show, wait_ready, close) + servo, durum, ekran, telemetri.
    Kare: aynı encode() çıktısı (hat başına akım sınırı uygulanmış) bölgelere bölünür; her bölgeye yalnız değişen
    pikseller koşu listesi olarak gider, hepsi tek SYNC ile gösterir. Bant bütçesi dolarsa kare atlanır, en yenisi beklenir."""
    FPS_WINDOW = 1.0

    def __init__(self, cfg, lens, bus=None, clock=time.monotonic, thread=True):
        self.cc = cc = cfg["can"]
        self.map = ZoneMap(cc.get("segments") or CAN_SEGMENTS, sum(lens))
        self.clock = clock
        self.lock = threading.RLock()
        self.session = 1 + os.urandom(1)[0] % 255
        self.t0 = clock()
        self.ops = {ad: bool(cfg.get("opsiyon", {}).get(ad)) for ad in OPSIYONLAR}
        self.ops_bits, self.ops_ek = opsiyon_bit(self.ops), opsiyon_ek(cfg.get("opsiyon", {}))
        self._error = None
        self.bus = bus
        if bus is None:
            try:
                self.bus = open_can_bus(cc)
                log.info("CAN açık: %s, %d kbit/s", cc["channel"], cc["bitrate"] // 1000)
            except OSError as exc:
                self._error = str(exc)
                log.warning("CAN açılamadı (%s): bölge kartları kapalı. Kur: sudo ip link set %s up type can bitrate %d",
                            exc, cc["channel"], cc["bitrate"])
        self.z = {z: {"online": False, "last": None, "state": ZS_BOOT, "flags": 0, "lock": 0, "paired": False, "reject": None,
                      "fw": None, "caps": None, "temp": None, "air": None, "fan": None, "rpm": [], "th": 0, "servo": {},
                      "inputs": 0, "dtc": {}, "led": None, "shadow": None, "no": 0, "need_key": True,
                      "key_at": None, "sent_at": -10.0, "proto": (0, 0),
                      "live": False, "live_at": None, "park": None, "park_at": None, "park_stat": None, "panels": None, "kit": None}
                  for z in ZONE_IDS}
        self.board = bus if isinstance(bus, EspBridge) else None      # pil hücreleri, pil sıcaklığı, şarj fişi
        self.wire = getattr(bus, "wire", lambda cid: True)            # kare CAN hattına çıkıyor mu (bant hesabı)
        self.led_dolu = getattr(bus, "led_dolu", lambda: False)       # önceki kare seri hatta mı bekliyor
        self.charge_sense = ChargeSense(cc, self.board)
        self.charge_mon = ChargeMonitor(cc.get("charge") or {}, cfg.get("battery_cells", 3))
        self.power_va = (None, None)                         # Pilot'un yazdığı son INA226 gerilimi / akımı
        self._ring_sent = (CR_OFF, -10.0)
        self.pk = cfg.get("park_sensors") or {}
        self.park_mode = PM_ON
        self._park_sent = (None, -10.0)
        self.fan_boost = False                               # Pi sıcak: kartlardan fanları tam güce almaları istenir
        self._t_fan = -10.0
        self._derate = (1.0, None)
        self.pi = {"state": PS_BOOT, "flags": 0, "mode": 0}
        self.estop = False
        self.latest = None
        self.frame_no = 0
        self.targets, self.sent_servo = {}, {}
        ilk, don = cfg["ilk_deneme"], cfg["donanim"]
        self.beklenen = [z for z in ZONE_IDS if z in don["kartlar"] and (not ilk["acik"] or z in ilk["kartlar"])]   # araçta olması gereken kartlar
        self.sarj_var, self.pil_var = don["sarj"], don["pil_olcumu"]
        sade = isik_sade.kanallar(cfg)
        self.sade = isik_sade.Baglanti(sade) if sade else None               # tek kartlı araç: lamba başına çıkış, şerit yok
        self.isik_var = bool(don["isik"]) and not sade                       # şerit karesi gönderilsin mi
        self.radyo = None                                                    # radyo.Baglanti (saha.py takar): kutular, öbür araçlar, cepteki STOP
        # Profilde yazmayan parça "yok"tur: kodu, kilidi ve uyarısı da olmaz
        self.park_var = {(u["zone"], u["ch"]) for u in cfg["sonars"]}
        self.yok_kod = {park_dtc(zl, c) for zl in ZONE_IDS for c in range(PARK_CH) if (zl, c) not in self.park_var}
        self.govde = cfg["kimlik"]["sinif"] == "tam"         # Zifyr'in panelleri, fanları ve kart sıcaklık sensörleri
        if not self.govde:
            self.yok_kod |= GOVDE_KOD
        if not self.park_var:
            self.park_mode = PM_OFF
        self.esc_elle = cfg["esc_ac"] == "elle"
        self.kodlar = []                                     # Pilot'un bulduğu arıza kodları (pil, Pi sıcaklığı)
        self.dir_kod = None                                  # direksiyon arızası (DIR_KOD): sürücü silene kadar kalır
        self.acil_vardi = False
        self.dir_sil_t = -10.0
        self._guc_t = {}                                     # GÜÇ KARTI girişinin yanlış olduğu ilk an
        self._ring_param = {}                                # bölge → çınlama sınırı en son ne zaman yazıldı
        self.disp, self.disp_sent, self.disp_at = [], {}, -10.0
        self.events = []
        self.tokens = cc["bitrate"] * cc["led_budget"] * 0.15
        self.t_tok = self.t_hb = self.t_led = None
        self.hb_seq = 0
        self.stats = {"frames": 0, "skipped": 0, "bits": 0, "tx": 0, "key": 0, "delta": 0}
        self._win = collections.deque()                      # (zaman, bit, kare mi) son 1 sn
        self.hello_sent = False
        self.closing = False
        self.thread = None
        if thread and self.bus is not None:
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

    @property
    def error(self):
        return self._error or getattr(self.bus, "fault", None)

    # ---- Pilot'un çağırdıkları ------------------------------------------------
    def show(self, data):
        if self.isik_var:
            self.latest = data

    def isik(self, duzey):
        """Sade ışık çıkışı: beş düzey (isik_sade.duzeyler)."""
        if self.sade:
            self.sade.yaz(duzey, self.clock())

    def wait_ready(self, timeout):
        end = time.monotonic() + timeout
        while time.monotonic() < end and not any(z["online"] for z in self.z.values()):
            time.sleep(0.1)
        return any(z["online"] for z in self.z.values())

    def set_state(self, armed=False, locked=False, park=False, service=False, mode=0):
        with self.lock:
            self.pi["state"] = PS_SERVICE if service else PS_RUN
            self.pi["flags"] = (PF_ARMED if armed else 0) | (PF_LOCKED if locked else 0) | (PF_PARK if park else 0) | (PF_ESTOP if self.estop else 0)
            self.pi["mode"] = mode & 0xFF

    def servo(self, name, value):
        """Eklenti servosu hedefi, 0…1 (fin, airbrake, shield)."""
        if self.ops[CAN_SERVO_OPT[name]]:                     # takılı olmayan servoya komut gitmez
            self.targets[name] = int(round(1000 * clamp(value, 0.0, 1.0)))

    def display(self, lines):
        """Ön bölgedeki teşhis ekranı: en çok 4 satır, satır başına 28 bayt UTF-8."""
        self.disp = [str(s) for s in lines][:4]

    def pop_events(self):
        with self.lock:
            ev, self.events = self.events, []
        return ev

    def emergency_stop(self, reason=0):
        with self.lock:
            self.estop = True
            self.pi["flags"] |= PF_ESTOP
            for _ in range(2):
                self._tx(ID_ESTOP, bytes([reason & 0xFF, 0]))

    def clear_estop(self):
        with self.lock:
            self.estop = False
            self.pi["flags"] &= ~PF_ESTOP
            self._tx(ID_MODE_CMD, bytes([MC_RUN, 1]))

    def direksiyon_bak(self):
        """Kartın direksiyon arızasını tutar. Dönüş: arıza bu çağrıda mı çıktı (Pilot STOP yolunu çalıştırır).
        Kart da tutar; ikisi ayrı ayrı: kart ya da Pi yeniden başlasa arıza kaybolmaz."""
        if self.board is None:
            return False
        self.board.koruma_yolla()
        st, now = self.board.direksiyon(), self.clock()
        if st in DIR_KOD:
            if self.dir_kod is None:
                self.dir_kod = DIR_KOD[st]
                log.error("Direksiyon arızası: %s", self.dir_kod[1])
                return True
        elif self.dir_kod and st is not None and now < self.dir_sil_t:
            self.dir_kod = None
            log.warning("Direksiyon arızası silindi")
        return False

    def acil_bak(self):
        """Acil durdurma düğmesine basıldı ya da ESC'nin gücü sürerken kesildi mi? Dönüş: bu çağrıda mı çıktı (Pilot aracı kilitler)."""
        tut = bool(self.board and self.board.acil_tut)
        yeni, self.acil_vardi = tut and not self.acil_vardi, tut
        if yeni:
            log.warning("Acil durdurma: %s. Yeniden sürmek için sürücü aracı açmalı", "düğmeye basıldı ya da fişi çıktı" if self.board.acil() & 16 else "motorun gücü kesildi")
        return yeni

    def direksiyon_sil(self):
        """Sürücü arızayı sildi. Kart kabul edene (araç durana) kadar kilit sürer; neden sürüyorsa ilk direksiyon hareketinde yeniden çıkar."""
        if self.dir_kod:
            self.dir_sil_t = self.clock() + 1.0
            self.board.direksiyon_sil()

    def clear_dtcs(self):
        """Kayıtlı kodları siler; nedeni süren (etkin) kodlar kartta kalır ve yeniden bildirilir."""
        self.direksiyon_sil()
        with self.lock:
            self._tx(ID_DTC_CMD, bytes([3, 0, 0]))
            for z in self.z.values():
                z["dtc"] = {c: d for c, d in z["dtc"].items() if d["active"]}

    def charge(self, now=None):
        """Şarj durumu (ChargeMonitor.status) ya da None (fiş pimi tanımlı değil, araçta şarj girişi yok)."""
        if not self.sarj_var:
            return None
        zc = self.cc.get("charge") or {}
        z = self.z.get(zc.get("temp_zone") or "")
        temp = z["air"] if z and z["online"] else None
        b, kw = self.board, {}
        if b is not None:
            temp, kw = b.batt_temp(), {"cells": b.cells(), "cut": b.charge_cut()}
        return self.charge_mon.update(self.clock() if now is None else now, self.charge_sense.read(), *self.power_va, temp=temp, **kw)

    def feed_power(self, v, a):
        """Batarya gerilimi ve akımı (INA226): şarj evresi bunlardan çıkarılır."""
        self.power_va = (v, a)

    def park_lost(self, now=None):
        """PARK_DIST'i zaman aşımına uğrayan bölgeler (kart çalışıyor ama ölçüm gelmiyor)."""
        now = self.clock() if now is None else now
        if self.park_mode == PM_OFF:
            return []
        t = self.pk.get("timeout_s", PARK_TIMEOUT_S)
        return [zl for zl, z in self.z.items()
                if any(k[0] == zl for k in self.park_var) and z["live"] and now - max(z["park_at"] or -1e9, z["live_at"] + 0.3) > t]

    def park_snapshot(self, now=None):
        """Bölge başına son ölçüm: {"raw": [6 ham değer] ya da None (kart yok / veri bayat)}."""
        now = self.clock() if now is None else now
        t = self.pk.get("timeout_s", PARK_TIMEOUT_S)
        with self.lock:
            return {zl: {"raw": z["park"] if z["live"] and z["park_at"] is not None and now - z["park_at"] <= t else None}
                    for zl, z in self.z.items()}

    def kit_okunan(self):
        """Arka kartın pedlerinden okunan kit adı; None: kart yok, eski yazılım ya da o kartta ped yok (hazır kart)."""
        z = self.z.get("R")
        return z["kit"] if z and z["online"] else None

    def panels_missing(self):
        """Takılı olmayan paneller: [(bölge, kontak, ad)]. Arıza değil: kontak bloğu boş."""
        out = []
        for zl, z in self.z.items():
            if z["online"] and z["panels"] and self.govde:
                present, _known = z["panels"]
                out += [(zl, k, name) for bit, k, name, _ch in CAN_PANELS[zl] if not present >> bit & 1]
        return out

    def led_ceiling(self):
        """Parlaklık tavanı 0,4…1: arka karttaki çıkış havası 45 °C'yi geçince her 1 °C için %10 iner (havalandirma.md § 6).
        sht40 yoksa en sıcak bölge kartının NTC'sinden: 62 °C üstünde her 1 °C için %5 (kart 75 °C'de sürüşü kilitler)."""
        if not self.ops["sht40"]:
            t = max((z["temp"] for z in self.z.values() if z["online"] and z["temp"] is not None), default=None)
            return 1.0 if t is None or t <= LED_DERATE_KART_C else max(LED_DERATE_MIN, round(1.0 - 0.05 * (t - LED_DERATE_KART_C), 2))
        z = self.z["R"]
        t = z["air"] if z["online"] else None
        return 1.0 if t is None or t <= LED_DERATE_C else max(LED_DERATE_MIN, round(1.0 - 0.1 * (t - LED_DERATE_C), 2))

    def ir(self, kod):
        """IR tabancası: tek atış (NEC, bolge/src/ir.h). Kart yalnız çalışırken ve en çok 0,2 sn'de bir atar."""
        with self.lock:
            return self._tx(ID_OUTPUT_CMD + ZONE_IDS["F"], bytes([OUT_IR_GUN, kod & 0xFF, 0, 0]))

    def nisan(self, deger, sure_ms=1000):
        """Nişan LED'i 0…1; komut yinelenmezse sure_ms sonra söner."""
        with self.lock:
            return self._tx(ID_OUTPUT_CMD + ZONE_IDS["F"], bytes([OUT_LASER, int(255 * clamp(deger, 0.0, 1.0))]) + int(sure_ms).to_bytes(2, "little"))

    def _guc_sorun(self):
        """GÜÇ KARTI'nın kendi girişlerinden bulunan arızalar: [(kod, kilit metni)]. 1,5 sn sürerse sayılır (açılışta 6 V gecikir)."""
        g = self.board.guc_giris() if self.board is not None else None
        now, out = self.clock(), []
        plugged = bool(self.board is not None and self.sarj_var and self.board.charge_present())
        for kod, kotu, bekle, metin in (("P-052", g is not None and not g & TG_6V, 1.5, "direksiyonun 6 V beslemesi yok"),
                                        ("P-053", g is not None and plugged and bool(g & TG_ESC_P), 5.0, "motor güç anahtarı kapanmıyor, pili ayır")):
            if not kotu:
                self._guc_t.pop(kod, None)
            elif now - self._guc_t.setdefault(kod, now) >= bekle:
                out.append((kod, metin))
        return out

    def drive_lock(self):
        """Sürüşü kilitleyen nedenler (boşsa serbest)."""
        out = []
        ch = self.charge()
        if ch and ch["plugged"]:
            out.append("şarj kablosu takılı")
        if self.error:
            return out + [DTC_TABLE["U-037"][0]]
        if self.dir_kod:
            out.append(self.dir_kod[1])
        if self.board is not None:
            if self.board.kacak():
                out.append("motor sürüş kapalıyken akım çekti")
            acil = self.board.acil()
            if acil & 16:
                out.append("acil durdurma düğmesi basılı ya da fişi çıkık")
            elif self.board.acil_tut:
                out.append("acil durdurmadan sonra aracı yeniden aç")
            if acil & 64:
                out.append("motorun gücü kesilemiyor")
            out += [m for _k, m in self._guc_sorun()]
            esc = ESC_KILIT.get(self.board.esc())
            if self.esc_elle and self.board.esc() in (ED_KAPALI, ED_KAPANDI):
                esc = "motor sürücüsü kapalı, düğmesine bas"
            if esc:
                out.append(esc)
        if self.radyo and (m := self.radyo.kilit(self.clock())):
            out.append(m)
        if self.pk.get("timeout_locks_drive", True):
            out += [f"park sensörü verisi yok ({ZONE_NAMES[zl].lower()})" for zl in self.park_lost()]
        with self.lock:
            if self.estop:
                out.append("acil durdurma")
            for zl, z in self.z.items():
                if not z["online"]:
                    if self.cc.get("offline_locks_drive", True) and zl in self.beklenen:
                        out.append(f"{ZONE_NAMES[zl].lower()} bölge kartı yok")
                    continue
                out += [f"{t} ({ZONE_NAMES[zl].lower()})" for bit, t in LOCK_TEXT.items() if z["lock"] & bit and not (bit == 128 and self.estop)]
                if z["reject"]:
                    out.append(f"{ZONE_NAMES[zl].lower()} kart uyumsuz")
        return out

    def drive_enabled(self):
        """ANA KART'ın sürüş izni hattı (DRIVE_EN) açık mı?"""
        z = self.z["M"]
        return bool(z["online"] and z["flags"] & ZF_DRIVE_EN)

    def dtc_list(self):
        sev_rank = {"K": 0, "U": 1, "B": 2}
        out = []
        ch = self.charge()
        if ch and ch["plugged"]:
            out.append({"code": "P-071", "zone": None})
        if ch and ch["state"] == "fault":
            out.append({"code": "P-073", "zone": None})
        for zl in self.park_lost():                          # kart çalışıyor ama ölçüm gelmiyor: dört sensörü de bilinmiyor
            out += [{"code": park_dtc(zl, c), "zone": zl} for c in range(PARK_CH) if (zl, c) in self.park_var]
        if self.ops["sht40"] and self.led_ceiling() < 1.0:
            out.append({"code": "P-072", "zone": "R"})
        if self.board is not None and self.pil_var and (self.board.batt_temp() or 0) > 55:
            out.append({"code": "P-012", "zone": None})
        if self.dir_kod:
            out.append({"code": self.dir_kod[0], "zone": None})
        if self.board is not None:
            if self.board.kacak():
                out.append({"code": "P-054", "zone": None})
            if self.board.acil() & 64:
                out.append({"code": "P-055", "zone": None})
            out += [{"code": k, "zone": None} for k, _m in self._guc_sorun()]
            if self.board.esc() in (ED_HATA, ED_KAPANDI):
                out.append({"code": "P-030", "zone": None})
        out += [{"code": k, "zone": None} for k in self.kodlar]
        with self.lock:
            if self.error:
                out.append({"code": "U-037", "zone": None})
            for i, (zl, z) in enumerate(self.z.items()):
                if not z["online"] and zl in self.beklenen and self.error is None and self.clock() - self.t0 > 2.0:
                    out.append({"code": f"U-03{1 + i}", "zone": None})
                if z["reject"]:
                    out.append({"code": "U-035" if z["reject"] == "version" else "U-036", "zone": zl})
                if zl == "M" and self.sade and z["online"] and self.sade.sorun(self.clock(), (z["caps"] or {}).get("features"), crc16):
                    out.append({"code": "U-038", "zone": None})
                if z["online"]:
                    out += [{"code": dtc_decode(c), "zone": zl, "sev": _SEV[d["sev"]]} for c, d in z["dtc"].items() if d["active"]]
        out = [d for d in out if d["code"] not in self.yok_kod]
        for d in out:
            text, sev = DTC_TABLE.get(d["code"], ("Bilinmeyen kod", "U"))
            d["text"], d["sev"] = text, d.get("sev", sev)
        return sorted(out, key=lambda d: (sev_rank[d["sev"]], d["code"]))

    def dtc_past(self):
        """Nedeni geçmiş ama silinmemiş kodlar (panelde "Geçmiş"; dtcClear bunları siler)."""
        with self.lock:
            return [{"code": k, "zone": zl, "text": DTC_TABLE.get(k, ("Bilinmeyen kod", "U"))[0]}
                    for zl, z in self.z.items() for k in sorted(dtc_decode(c) for c, d in z["dtc"].items() if not d["active"]) if k not in self.yok_kod]

    def summary(self):
        with self.lock:
            now = self.clock()
            zones = []
            for zl, z in self.z.items():
                zones.append({
                    "id": zl, "name": ZONE_NAMES[zl], "online": z["online"], "takili": zl in self.beklenen,
                    "state": ZONE_STATE_TEXT[z["state"]] if z["online"] and z["state"] < len(ZONE_STATE_TEXT) else None,
                    "temp": z["temp"], **({"air": z["air"]} if self.ops["sht40"] and zl in (AIR_IN_ZONE, AIR_OUT_ZONE) else {}), "fan": None if z["fan"] is None else round(100 * z["fan"] / 255),
                    "rpm": z["rpm"], "fan_fault": bool(z["th"] & (THF_STALL | THF_STALL1)),
                    "fw": z["fw"], "lock": [t for bit, t in LOCK_TEXT.items() if z["lock"] & bit] if z["online"] else [],
                    "fans": CAN_FANS[zl],
                    "missing": [name for bit, _k, name, _c in CAN_PANELS[zl] if not z["panels"][0] >> bit & 1] if z["online"] and z["panels"] and self.govde else [],
                })
            self._trim(now)
            e = self.board.esc() if self.board is not None else None
            return {"esc": None if e is None else {"durum": e, "text": ESC_TEXT[e], "yeniden": e in (ED_HATA, ED_KAPANDI)},
                    "ok": self.error is None, "kopru": self.board is not None, "bus": getattr(self.bus, "name", None), "error": self.error, "zones": zones,
                    **({"hat": "uart", "tur": self.board.kart.tur} if self.board is not None and self.board.uart else {}),
                    "charge": self.charge(), "led_ceiling": round(100 * self.led_ceiling()), "park_lost": self.park_lost(),
                    "dtc": self.dtc_list(), "dtc_past": self.dtc_past(), "lock": self.drive_lock(),
                    "load": round(100 * sum(w[1] for w in self._win) / self.cc["bitrate"] / self.FPS_WINDOW),
                    "fps": sum(1 for w in self._win if w[2]), "skipped": self.stats["skipped"]}

    def close(self):
        """Kapanış: 0,5 sn'de söner, sonra kartlara 'karart ve bekle' der (yoksa güvenli desene geçerlerdi)."""
        self.closing = True
        if self.thread:
            self.thread.join(1.5)
        elif self.bus is not None:
            self._shutdown(sleep=lambda s: None)
        self.charge_sense.close()

    # ---- İç işleyiş -----------------------------------------------------------
    def _run(self):
        while not self.closing:
            try:
                self.step(self.clock())
            except OSError as exc:
                log.warning("CAN hatası (%s)", exc)
                time.sleep(0.5)
            time.sleep(0.004)
        try:
            self._shutdown(sleep=time.sleep)
            self.bus.close()
        except OSError:
            pass

    def _shutdown(self, sleep):
        data = self.latest
        if data:
            for k in range(9, -1, -1):
                self.latest = bytes(b * k // 10 for b in data)
                self.step(self.clock(), force_led=True)
                sleep(0.05)
        with self.lock:
            self.pi["state"] = PS_SHUTDOWN
            self._heartbeat(self.clock())
            for _ in range(2):
                self._tx(ID_MODE_CMD, bytes([MC_BLACKOUT, 0]))

    def _trim(self, now):
        while self._win and now - self._win[0][0] > self.FPS_WINDOW:
            self._win.popleft()

    def _tx(self, cid, data):
        bits = can_frame_bits(len(data))
        if self.wire(cid):
            self.stats["tx"] += 1
            self.stats["bits"] += bits
            self._win.append((self.clock(), bits, False))
        return self.bus.send(cid, data) if self.bus is not None else False

    def _heartbeat(self, now):
        ms = int((now - self.t0) * 1000) & 0xFFFFFF
        self._tx(ID_HEARTBEAT, bytes([self.hb_seq & 0xFF, self.pi["state"], self.pi["flags"], self.pi["mode"], self.session]) + ms.to_bytes(3, "little"))
        self.hb_seq += 1

    def step(self, now, force_led=False):
        """Bir tur: gelenleri işle, zaman aşımlarına bak, kalp atışı, servo, ekran, LED. Testler doğrudan çağırır."""
        if self.bus is None:
            return
        with self.lock:
            self._trim(now)
            if not self.hello_sent:                          # açılış: kartlar kendini yeniden tanıtsın
                self.hello_sent = True
                self._tx(ID_PAIR, bytes([CAN_PROTO[0], CAN_PROTO[1], self.session, 2, 0]))
            if hasattr(self.bus, "tick"):
                self.bus.tick(now)
            for _ in range(400):
                got = self.bus.recv(0.0)
                if got is None:
                    break
                if self.wire(got[0]):
                    self._win.append((now, can_frame_bits(len(got[1])), False))
                self._on_frame(got[0], got[1], now)
            for zl, z in self.z.items():
                if z["online"] and now - z["last"] > CAN_ZONE_TIMEOUT_S:
                    z.update(online=False, paired=False, need_key=True, shadow=None, dtc={}, live=False, park=None, park_at=None, panels=None)
                    if zl in self.beklenen:      # benzetimde takılı olmayan kart da bir an görünür
                        log.warning("%s bölge kartı yanıt vermiyor", ZONE_NAMES[zl])
            if self.pi["state"] == PS_BOOT:
                self.pi["state"] = PS_RUN
            if self.t_hb is None or now - self.t_hb >= CAN_PI_HB_S:
                self.t_hb = now
                self._heartbeat(now)
            self._servos(now)
            self._display(now)
            self._park(now)
            self._cinlama(now)
            self._ring(now)
            if self.sade:
                z = self.z["M"]
                for ne, veri in self.sade.adim(now, z["online"] and z["paired"], crc16):
                    self._tx((ID_ISIK_CFG if ne == "cfg" else ID_ISIK_CMD) + ZONE_IDS["M"], veri)
            if self.radyo:
                z = self.z["F"]
                for ne, veri in self.radyo.adim(now, (z["caps"] or {}).get("features", 0) if z["online"] and z["paired"] else None):
                    self._tx((ID_RADYO_CFG if ne == "cfg" else ID_RADYO_YAY) + ZONE_IDS["F"], veri)
            if self.fan_boost and now - self._t_fan >= 1.0:   # 3 sn ömürlü: Pi susarsa kartlar kendi eğrisine döner
                self._t_fan = now
                self._tx(ID_OUTPUT_CMD, bytes([OUT_FAN, 255]) + (3000).to_bytes(2, "little"))
            budget = self.cc["bitrate"] * self.cc["led_budget"]
            self.tokens = min(budget * 0.15, self.tokens + budget * (now - (self.t_tok if self.t_tok is not None else now)))
            self.t_tok = now
            if self.latest is not None and not self.led_dolu() and (force_led or self.t_led is None or now - self.t_led >= 1.0 / self.cc["led_fps"] - 1e-4):
                if self._leds(now, force_led):               # kare aralığı birikimli tutulur: adım 4–5 ms olsa da ortalama led_fps
                    period = 1.0 / self.cc["led_fps"]
                    self.t_led = now if self.t_led is None else max(self.t_led + period, now - period)

    def _on_frame(self, cid, d, now):
        base, node = cid & 0x7F8, cid & 7
        zl = next((k for k, v in ZONE_IDS.items() if v == node), None)
        if base == ID_ESTOP:
            if not self.estop:
                log.warning("ACİL DURDURMA (%s)", ZONE_NAMES.get(zl, "bilinmeyen düğüm"))
            self.estop = True
            self.pi["flags"] |= PF_ESTOP
            self.events.append({"zone": zl, "input": "estop", "value": 1, "extra": d[0] if d else 0})
            return
        if zl is None:
            return
        z = self.z[zl]
        if base == ID_HEARTBEAT and len(d) >= 8:
            if not z["online"]:
                log.info("%s bölge kartı çevrimiçi", ZONE_NAMES[zl])
            z.update(online=True, last=now, state=d[1], flags=d[2], lock=d[3])
            paired = bool(d[2] & ZF_PAIRED) and d[5] == self.session and z["reject"] != "version"
            if paired and not z["paired"]:
                z.update(need_key=True, shadow=None)
            z["paired"] = paired
            live = paired and d[1] in (ZS_RUN, ZS_SERVICE)       # kart ölçüm yapıyor olmalı (park sensörleri yalnız bu durumlarda)
            if live and not z["live"]:
                z["live_at"] = now
            z["live"] = live
            # Kart anahtar kare istiyor ya da gösterdiği kare bizim son gönderdiğimiz değil (SYNC kayboldu)
            if now - z["sent_at"] > 0.05 and (d[2] & ZF_NEED_KEY or (z["shadow"] is not None and d[4] != z["no"])):
                z["need_key"] = True
        elif base == ID_HELLO and len(d) >= 8:
            z["fw"] = f"{d[2]}.{d[3]}.{d[4]}"
            z["proto"] = (d[0], d[1])
            z["caps"] = None
        elif base == ID_CAPS and len(d) >= 8:
            z["caps"] = {"px": d[0], "seg": d[1], "servo": d[2], "inputs": d[3], "crc": int.from_bytes(d[4:6], "little"),
                         "features": int.from_bytes(d[6:8], "little")}
            proto = z["proto"]
            eski = z["fw"] is not None and tuple(int(x) for x in z["fw"].split(".")) < KART_EN_AZ
            reject = "version" if proto[0] != CAN_PROTO[0] or eski else "map" if (z["caps"]["crc"] != self.map.crc(zl) or d[0] != self.map.count[zl]) else None
            if reject and reject != z["reject"]:
                log.warning("%s bölge kartı uyumsuz (%s): protokol %d.%d, harita %04x / beklenen %04x", ZONE_NAMES[zl],
                            "sürüm" if reject == "version" else "LED haritası", proto[0], proto[1], z["caps"]["crc"], self.map.crc(zl))
            z["reject"] = reject
            # Harita uyuşmazlığında kart eşleşir (servo, giriş, telemetri çalışır) ama o bölgeye kare gönderilmez
            self._tx(ID_PAIR + node, bytes([CAN_PROTO[0], CAN_PROTO[1], self.session, 1 if reject == "version" else 0, self.ops_bits, *self.ops_ek]))
        elif base == ID_DRIVE_LOCK and d:
            z["lock"] = d[0]
        elif base == ID_THERMAL and len(d) >= 8:
            t0, t1 = int.from_bytes(d[0:2], "little", signed=True), int.from_bytes(d[2:4], "little", signed=True)
            fans = CAN_FANS[zl]
            z.update(temp=None if t0 == 0x7FFF else t0 / 10, air=None if t1 == 0x7FFF else t1 / 10, fan=d[4],
                     rpm=[30 * v for v in d[5:5 + fans]], th=d[7])
        elif base == ID_SERVO_STATE and len(d) >= 6:
            z["servo"][d[0]] = {"pos": int.from_bytes(d[1:3], "little"), "target": int.from_bytes(d[3:5], "little"), "flags": d[5]}
        elif base == ID_INPUT_STATE and len(d) >= 3:
            z["inputs"] = int.from_bytes(d[0:2], "little")
        elif base == ID_PARK_DIST and len(d) >= 8:
            z["park"], z["park_seq"] = park_unpack(d)
            z["park_at"] = now
        elif base == ID_PARK_STAT and len(d) >= 8:
            z["park_stat"] = {"ok": d[0], "dirty": d[1], "noise": d[2], "ring_us": d[3] * 10,
                              "cycles": int.from_bytes(d[4:6], "little"), "rejected": d[6], "present": d[7]}
        elif base == ID_PANEL_STAT and len(d) >= 2:
            z["panels"] = (d[0], d[1])
            z["kit"] = KIT_KOD[d[2] & 3] if len(d) >= 3 and d[2] & KITF_OKUNDU and zl == "R" else None
        elif base in (ID_RADYO, ID_IR_VURUS, ID_RADYO_DURUM):
            if self.radyo:
                self.radyo.kare(base, zl, d, now)
        elif base == ID_ISIK_STAT and self.sade and zl == "M":
            self.sade.bildirim(d)
        elif base == ID_LED_STAT and len(d) >= 6:
            z["led"] = {"no": d[0], "mode": d[1], "ok": int.from_bytes(d[2:4], "little"), "bad": int.from_bytes(d[4:6], "little")}
        elif base == ID_INPUT_EVT and len(d) >= 2:
            name = INPUT_NAMES[d[0]] if d[0] < len(INPUT_NAMES) else str(d[0])
            self.events.append({"zone": zl, "input": name, "value": d[1], "extra": int.from_bytes(d[4:6], "little") if len(d) >= 6 else 0})
        elif base == ID_DTC_EVT and len(d) >= 4:
            code = int.from_bytes(d[0:2], "little")
            active = bool(d[2] & 1)
            was = z["dtc"].get(code, {}).get("active")
            z["dtc"][code] = {"active": active, "sev": min(2, (d[2] >> 2) & 3), "count": d[3], "at": now,
                              "value": int.from_bytes(d[4:6], "little", signed=True) if len(d) >= 6 else 0}
            if active and not was:
                log.warning("arıza kodu %s (%s): %s", dtc_decode(code), ZONE_NAMES[zl], DTC_TABLE.get(dtc_decode(code), ("?",))[0])
        # 15 sn yeniden bildirilmeyen etkin kod düşer (silme olayı kaybolduysa)
        for code in [c for c, v in z["dtc"].items() if v["active"] and now - v["at"] > 15.0]:
            z["dtc"][code]["active"] = False

    def _servos(self, now):
        ts = int((now - self.t0) * 1000) & 0xFFFF
        for name, value in list(self.targets.items()):
            for zl, ch in CAN_SERVOS.get(name, ()):
                z = self.z[zl]
                if not (z["online"] and z["paired"] and z["state"] in (ZS_RUN, ZS_SERVICE)):
                    self.sent_servo.pop((zl, ch), None)
                    continue
                last = self.sent_servo.get((zl, ch))
                if last is None or abs(last[0] - value) >= 3 or (last[0] != value and now - last[1] > 0.1) or now - last[1] > 1.0:
                    self._tx(ID_SERVO_CMD + ZONE_IDS[zl], bytes([ch]) + value.to_bytes(2, "little") + bytes([0]) + ts.to_bytes(2, "little"))
                    self.sent_servo[(zl, ch)] = (value, now)

    def _park(self, now):
        """PARK_CMD (yayın): kip, kanal maskesi, menzil (cm), dilim (0,1 ms), bayraklar. Değişince ve sn'de bir."""
        pk = self.pk
        flags = (PKF_ALTERNATE if pk.get("alternate", True) else 0) | (PKF_JITTER if pk.get("jitter", True) else 0)
        frame = bytes([self.park_mode, 0x0F, min(255, int(round(100 * pk.get("range_m", 1.5)))),
                       min(255, int(round(10 * pk.get("slice_ms", 12.5)))), flags])
        if frame != self._park_sent[0] or now - self._park_sent[1] >= 1.0:
            self._park_sent = (frame, now)
            self._tx(ID_PARK_CMD, frame)

    def _cinlama(self, now):
        """Ölçülmüş çınlama sınırı (PARAM_SET 6, × 10 µs): eşleşen karta hemen, sonra 10 sn'de bir (kart yeniden başlamış olabilir)."""
        us = self.pk.get("ring_limit_us")
        if not us:
            return
        for zl, z in self.z.items():
            if not (z["online"] and z["paired"]):
                self._ring_param.pop(zl, None)
            elif now - self._ring_param.get(zl, -1e9) >= 10.0:
                self._ring_param[zl] = now
                self._tx(ID_PARAM_SET + ZONE_IDS[zl], bytes([6, 0]) + int(us // 10).to_bytes(2, "little"))

    def _ring(self, now):
        """Şarj portu ışık halkası (arka kart, stop zincirinin ucu): durum 3 sn ömürlü yazılır, sn'de bir yenilenir. Fiş yokken
        kart kendi karar verir (kapak açıksa beyaz)."""
        z = self.z["R"]
        if not (z["online"] and z["paired"]):
            self._ring_sent = (CR_OFF, -10.0)
            return
        if now - self._ring_sent[1] < 0.25:
            return
        ch = self.charge(now)
        want = self.charge_mon.ring if ch else CR_OFF
        last, at = self._ring_sent
        if want != last or (want != CR_OFF and now - at >= 1.0):
            self._ring_sent = (want, now)
            self._tx(ID_OUTPUT_CMD + ZONE_IDS["R"], bytes([OUT_CHG_RING, want]) + (3000 if want else 0).to_bytes(2, "little"))

    def _display(self, now):
        z = self.z["F"]
        if not (z["online"] and z["paired"]):
            self.disp_sent = {}
            return
        refresh = now - self.disp_at > 2.0
        if refresh:
            self.disp_at = now
        for i, text in enumerate(self.disp):
            raw = text.encode("utf-8")[:28].decode("utf-8", "ignore").encode("utf-8")    # yarım harf bırakma
            if not refresh and self.disp_sent.get(i) == raw:
                continue
            self.disp_sent[i] = raw
            parts = [raw[k:k + 7] for k in range(0, len(raw), 7)] or [b""]
            if len(parts[-1]) == 7 and len(parts) < 4:
                parts.append(b"")                            # tam 7'ye bölünen satırın bittiğini bildir
            for p, chunk in enumerate(parts):
                self._tx(ID_DISP_LINE + ZONE_IDS["F"], bytes([i << 4 | p]) + chunk)

    def _leds(self, now, force=False):
        frame, ceil = self.latest, self.led_ceiling()
        if ceil < 1.0:                                      # ısıl kısma: encode() çıktısı (akım sınırı uygulanmış) orantılı kısılır
            if self._derate[0] != ceil:
                self._derate = (ceil, bytes(int(v * ceil) for v in range(256)))
            frame = frame.translate(self._derate[1])
        parts = self.map.split(frame)
        no = self.frame_no % 255 + 1
        plan, cost = [], can_frame_bits(1)
        for zl, z in self.z.items():
            if not (z["online"] and z["paired"] and z["state"] == ZS_RUN and z["reject"] is None):
                z["shadow"] = None
                continue
            cur = parts[zl]
            key = z["need_key"] or z["shadow"] is None or z["key_at"] is None or now - z["key_at"] >= self.cc["keyframe_s"]
            if not key and cur == z["shadow"]:
                continue
            payload = led_runs(None, cur)
            if not key:
                delta = led_runs(z["shadow"], cur)
                if len(delta) < len(payload):
                    payload = delta
                else:
                    key = True
            frames = led_transfer(ZONE_IDS[zl], no, key, z["no"], payload)
            plan.append((zl, z, key, cur, frames))
            cost += sum(can_frame_bits(len(f[1])) for f in frames if self.wire(f[0]))
        if not plan:
            return True
        if cost > self.tokens and not force:
            self.stats["skipped"] += 1                       # bant bütçesi doldu: bu kare atlanır, sıradaki en yenisiyle denenir
            return False
        self.tokens -= cost
        for zl, z, key, cur, frames in plan:
            for cid, data in frames:
                self._tx(cid, data)
            z.update(shadow=cur, no=no, need_key=False, sent_at=now)
            if key:                                         # düzenli anahtar kareler bölgeler arasında kaydırılır
                first = z["key_at"] is None
                z["key_at"] = now - (self.cc["keyframe_s"] * list(self.z).index(zl) / 3 if first else 0.0)
                self.stats["key"] += 1
            else:
                self.stats["delta"] += 1
        self._tx(ID_LED_SYNC, bytes([no]))
        self.frame_no = no
        self.stats["frames"] += 1
        self._win.append((now, 0, True))
        return True


# --- Sensörler -------------------------------------------------------------
def open_gpiochip(lgpio):
    """Pi 5'te başlık pinleri RP1 yongasında (yeni çekirdekte gpiochip0, eskide 4); Pi 4'te bcm2711."""
    first = None
    for n in range(8):
        try:
            h = lgpio.gpiochip_open(n)
        except Exception:
            continue
        try:
            label = lgpio.gpio_get_chip_info(h)[3]
        except Exception:
            label = ""
        if "rp1" in label or "bcm2" in label:
            if first is not None:
                lgpio.gpiochip_close(first)
            return h
        if first is None:
            first = h
        else:
            lgpio.gpiochip_close(h)
    if first is None:
        raise OSError("gpiochip bulunamadı")
    return first


def park_group(u):
    """Sensörün baktığı yön, açısından: front (öne), rear (arkaya), left / right (yana). Sayıdan ve addan bağımsız."""
    c = math.cos(math.radians(u["a"]))
    if c >= 0.5:
        return "front"
    if c <= -0.5:
        return "rear"
    return "right" if math.sin(math.radians(u["a"])) > 0 else "left"


class ParkArray:
    """12 park sensörü (4 ön, 4 yan, 4 arka). Ölçümü bölge kartları yapar (ateşleme dilimi, yankı süresi, süzgeç:
    bolge/src/park.h); buraya CAN ile PARK_DIST olarak gelir. Her sensörün durumu (st): ok (mesafe var), clear (yankı yok),
    near (çok yakın, mesafe yok), skip (ölçülmedi), fault (yanıt vermiyor), absent (panel takılı değil), lost (karttan
    200 ms'dir veri yok), kit (takılı kitin paneli önünü kapatıyor). Bilinmeyen = skip / fault / absent / lost / kit: asistan o yönü göremez."""
    UNKNOWN = ("skip", "fault", "absent", "lost", "kit")

    def __init__(self, cfg, link=None, sim=False):
        self.range, self.burun = cfg["park_sensors"]["range_m"], cfg["geometry"]["front_m"]
        self.units = {u["id"]: dict(u, g=park_group(u), d=None, st="lost") for u in cfg["sonars"]}
        self.link, self.sim = link, sim
        self.duzelt = cfg["park_sensors"].get("duzelt_m") or 0.0
        self.kapali = ()                                     # kitin panelleriyle kapanan yönler
        self.kit_ayarla(KIT_KAPALI.get(cfg["kit"], ()))      # oto: okunana kadar hiçbir yön kapalı sayılmaz (sensörler ölçer)
        self.sim_pos = 0.0
        self.direction = 1
        self.lost = []                                       # verisi gelmeyen bölgeler
        self.duzelt_sensor = cfg["park_sensors"].setdefault("duzelt_sensor_m", {})   # sensör başına mesafe düzeltmesi (ayar.py)

    def kit_ayarla(self, kapali):
        """Takılı kit değişti: panelin arkasında kalan yönler. Açılan yön ilk ölçüm gelene kadar "veri yok" sayılır (bilinmiyor)."""
        if tuple(kapali) == self.kapali:
            return
        self.kapali = tuple(kapali)
        for u in self.units.values():
            if u["g"] in self.kapali:
                u["d"], u["st"] = None, "kit"
            elif u["st"] == "kit":
                u["d"], u["st"] = None, "lost"

    @property
    def available(self):
        return bool(self.units) and (self.sim or (self.link is not None and self.link.bus is not None))

    def var(self, group):
        """O yöne bakan sensör takılı mı? Takılı olmayan yön arıza değildir ama o yönde asistan da yoktur."""
        return any(u["g"] == group for u in self.units.values())

    def update(self, now=None):
        """Bölge kartlarından gelen son ölçümleri sensörlere dağıtır."""
        if self.link is None:
            return
        snap = self.link.park_snapshot(now)
        self.lost = [zl for zl, s in snap.items() if s["raw"] is None]
        for u in self.units.values():
            if u["g"] in self.kapali:
                continue
            raw = snap.get(u["zone"], {}).get("raw")
            if raw is None:
                u["d"], u["st"] = None, "lost"
            else:
                u["d"], u["st"] = park_value(raw[u["ch"]])
                if u["d"] is not None:                       # süzgeç gecikmesi mesafeyi fazla okutur: güvenli tarafa düzelt; + bu sensörün kendi payı
                    pay = self.duzelt_sensor.get(u["id"], 0.0) if u["st"] == "ok" else 0.0
                    u["d"] = round(max(PARK_NEAR_M, u["d"] - self.duzelt + pay), 3)

    def set(self, values):
        """Benzetim / deneme: {id: mesafe m | None (açık) | durum adı}. CAN benzetimi varsa kartın dönüştürücüsüne yazar."""
        zones = {z.zone: z for z in getattr(getattr(self.link, "bus", None), "zones", [])}
        for k, d in values.items():
            u = self.units[k]
            if not isinstance(d, str) and d is not None and d > self.range:
                d = None                                     # menzil dışı: yankı yok
            if u["zone"] in zones:
                zones[u["zone"]].park[u["ch"]] = d
            elif u["g"] in self.kapali:
                continue
            elif isinstance(d, str):
                u["d"], u["st"] = (None, d)
            else:
                u["d"], u["st"] = (None, "clear") if d is None or d > self.range else (round(d, 3), "ok")

    def sim_step(self, v, dt):
        """--sim: aracın burnunun 2,6 m önünde sanal duvar. Asistan durdurursa geri çekil, duvar yeniden gelir."""
        self.sim_pos += v * dt
        if self.sim_pos < -0.5 or self.sim_pos > 2.6:
            self.sim_pos = 0.0
        wall = 2.6 + self.burun - self.sim_pos                    # duvarın arka aksa uzaklığı
        self.set({u["id"]: (wall - u["f"] if u["g"] == "front" else None) for u in self.units.values()})

    def unknown(self, group):
        """O yöne bakan sensörlerden ölçemeyenlerin adları."""
        return [u["id"] for u in self.units.values() if u["g"] == group and u["st"] in self.UNKNOWN]

    def hic_yok(self):
        """Ön ve arka sensörlerin (kitin kapattıkları hariç) hiçbiri ölçmüyor mu? Takılmamış araç böyle görünür."""
        g = [u for u in self.units.values() if u["g"] in ("front", "rear") and u["g"] not in self.kapali]
        return bool(g) and all(u["st"] in self.UNKNOWN for u in g)

    def list(self):
        return [{"id": u["id"], "d": u["d"], "st": u["st"]} for u in self.units.values()]

    def layout(self):
        """Paneldeki radarın çizimi için sensörlerin yeri ve yönü (sayıdan bağımsız)."""
        return [{"id": u["id"], "f": u["f"], "r": u["r"], "a": u["a"], "g": u["g"]} for u in self.units.values()]

    def close(self):
        pass


class PathAssist:
    """Çarpışma asistanı; 3d.html'deki assistStep ile aynı kurallar (uyarı → yavaşla → fren → dur).
    1) Gidiş yönündeki sensör grubuna bakılır (ileri: öne bakanlar, geri: arkaya bakanlar); yan sensörler fren yaptırmaz.
    2) Yön kestirimi: sensör yalnız mesafe verir (± 35° koni). Yankının yeri komşu sensörlerle bulunur (locate):
       duvar uyumu → üçgenleme → tek sensör (kendi ekseni). Ayrıntı: can_protokol.md § 11.
    3) Yol koridoru: direksiyon açısından aracın gideceği yay; kestirilen nokta koridordaysa fren kademeleri işler,
       dışındaysa yalnız uyarı.
    4) Geri viteste ESC fren yapmaz, yalnız gaz kesilir: aracın kendi kendine duracağı yol baştan düşülür."""

    def __init__(self, cfg):
        self.g = cfg["geometry"]
        self.cap, self.brake, self.stage, self.d = 1.0, 0.0, "free", None
        self.near = None                                     # gidiş yönünde koridor dışındaki en yakın engel (m)
        self.side = None                                     # dönüşte iç yan uyarısı: {"id", "d", "side"}
        self.hits, self.points = [], []
        self.haric = None                                    # Garaj modu: gözün kendi yankıları (garaj_hat.fren_haric); başka hiçbir yerden yazılmaz
        self.zemin(cfg["assist"])

    def zemin(self, a):
        """Asistan ayarını değiştirir (karakter.py seçili zeminin güvenli değerlerini verir)."""
        self.a = a
        self.v_safe = self.guvenli_hiz()
        self.v_safe_rev = math.sqrt(2 * a["coast_mps2"] * self._yer())   # geri: fren yok, yalnız kendi yavaşlaması

    def _yer(self):
        return max(0.1, self.a["range_m"] - self.a["stop_m"] - 0.2)

    def guvenli_hiz(self):
        """Sensör menzili güvenli hızı belirler: o mesafede durabileceği hız (1,5 m → ≈ 3,5 m/sn ≈ 13 km/sa)."""
        return math.sqrt(2 * self.a["firm_mps2"] * self._yer())

    @staticmethod
    def _frame(u, direction):
        """Sensör, gidiş yönü + x olacak çerçevede: (x ileri, y sağa, eksen açısı derece)."""
        if direction > 0:
            return u["f"], u["r"], u["a"]
        return -u["f"], u["r"], (180.0 - u["a"] + 180.0) % 360.0 - 180.0

    def locate(self, units, direction):
        """Gidiş yönündeki grubun yankılarının kestirilen yeri: [{"id", "x", "y", "kind"}], gidiş çerçevesinde.
        kind: wall (yola paralel yüzey, koninin dış kenarından görülüyor), point (iki sensör aynı yankıyı görüyor,
        çemberlerin kesişimi), axis (tek sensör: kendi ekseni varsayılır, yeri belirsiz)."""
        a, cone, tol = self.a, self.a["sensor_cone_deg"], self.a["wall_tol_m"]
        body = self.g.get("body_half_m", self.g["half_width_m"] - 0.05)
        group = "front" if direction > 0 else "rear"
        S = []
        for u in units:
            if u.get("g", park_group(u)) != group:
                continue
            d = u["d"] if u["st"] == "ok" else PARK_NEAR_M if u["st"] == "near" else None
            if d is None:
                continue
            x, y, ax = self._frame(u, direction)
            S.append({"id": u["id"], "x": x, "y": y, "ax": ax, "d": d, "wall": None, "pts": []})
        S.sort(key=lambda s: s["y"])

        def at(s, off):
            t = math.radians(s["ax"] + off)
            return s["x"] + s["d"] * math.cos(t), s["y"] + s["d"] * math.sin(t)

        # 1) Duvar uyumu: yola paralel yüzeyi her sensör konisinin o yandaki kenarıyla görür. Komşu iki sensörün kenar
        #    noktaları aynı yan mesafeye düşüyorsa (± wall_tol_m) ve bu mesafe gövdenin dışındaysa yüzey yanda bir duvardır.
        for side in (-1, 1):
            for i in range(len(S) - 1):
                p, q = at(S[i], side * cone), at(S[i + 1], side * cone)
                outer, inner = (S[i + 1], S[i]) if side > 0 else (S[i], S[i + 1])
                if abs(p[1] - q[1]) > tol or min(side * p[1], side * q[1]) <= body or outer["d"] > inner["d"] + tol:
                    continue
                wy = (p[1] + q[1]) / 2
                for s in S:                                  # aynı duvarı gören öbür sensörler de katılır
                    e = at(s, side * cone)
                    if abs(e[1] - wy) <= tol and s["wall"] is None:
                        s["wall"] = e
        # 2) Üçgenleme: iki sensörün mesafe çemberleri iki koninin de içinde kesişiyorsa yankı o noktadadır
        free = [s for s in S if s["wall"] is None]
        for i, s in enumerate(free):
            for t in free[i + 1:]:
                dx, dy = t["x"] - s["x"], t["y"] - s["y"]
                L = math.hypot(dx, dy)
                if L < 1e-6 or L > s["d"] + t["d"] or L < abs(s["d"] - t["d"]):
                    continue
                k = (s["d"] ** 2 - t["d"] ** 2 + L * L) / (2 * L)
                h = math.sqrt(max(0.0, s["d"] ** 2 - k * k))
                mx, my = s["x"] + k * dx / L, s["y"] + k * dy / L
                best = None
                for px, py in ((mx - h * dy / L, my + h * dx / L), (mx + h * dy / L, my - h * dx / L)):
                    ok = all(abs((math.degrees(math.atan2(py - w["y"], px - w["x"])) - w["ax"] + 180) % 360 - 180) <= cone + 4
                             for w in (s, t))
                    if ok and (best is None or px > best[0]):
                        best = (px, py)
                if best:
                    s["pts"].append(best)
                    t["pts"].append(best)
        # 3) Kalanlar: tek sensör görüyor, kendi ekseni kabul edilir
        out = []
        for s in S:
            if s["wall"] is not None:
                out.append({"id": s["id"], "x": s["wall"][0], "y": s["wall"][1], "kind": "wall", "d": s["d"]})
            elif s["pts"]:
                out += [{"id": s["id"], "x": p[0], "y": p[1], "kind": "point", "d": s["d"]} for p in s["pts"]]
            else:
                p = at(s, 0.0)
                out.append({"id": s["id"], "x": p[0], "y": p[1], "kind": "axis", "d": s["d"]})
        return out

    def path_dist(self, units, delta, direction):
        """Yoldaki en yakın engele, burundan (geri giderken kuyruktan) kalan mesafe (m); yol boşsa None.
        Koridor dışında kalan en yakın yankı self.near'a yazılır (yalnız uyarı)."""
        g = self.g
        kappa = math.tan(delta) / g["wheelbase_m"]
        R = math.inf if abs(kappa) < 1e-5 else 1 / kappa
        Lx = g["front_m"] if direction > 0 else g["rear_m"]
        hw = g["half_width_m"] + ((Lx * Lx) / (2 * abs(R)) * 0.6 if math.isfinite(R) else 0.0)
        best, near, hits = None, None, []
        self.points = self.locate(units, direction)
        for p in self.points:
            pf, pr = p["x"], p["y"]
            if self.haric and self.haric(p):
                continue
            if not math.isfinite(R):
                arc, e = pf, abs(pr)
            else:
                phi = math.atan2(pf, (R - pr) * math.copysign(1, R))
                arc = abs(R) * phi
                e = abs(math.hypot(pf, pr - R) - abs(R))
            if e > hw or arc <= 0:
                near = p["d"] if near is None else min(near, p["d"])
                continue
            hits.append(p["id"])
            free = arc - Lx
            if best is None or free < best:
                best = free
        self.near, self.hits = near, sorted(set(hits))
        return best

    def side_warn(self, units, delta, v):
        """Dönüşte iç yandaki sensörlerden en yakını (fren yaptırmaz, yalnız gösterilir)."""
        a = self.a
        if abs(delta) < math.radians(a["turn_deg"]) or abs(v) < 0.05:
            return None
        inner = "right" if delta > 0 else "left"
        best = None
        for u in units:
            if u.get("g", park_group(u)) != inner:
                continue
            d = u["d"] if u["st"] == "ok" else PARK_NEAR_M if u["st"] == "near" else None
            if d is not None and d < a["side_warn_m"] and (best is None or d < best["d"]):
                best = {"id": u["id"], "d": round(d, 3), "side": inner}
        return best

    def step(self, dt, units, v, delta, direction, limit, enabled):
        a, vf = self.a, self.g["v_full_mps"]
        sp = abs(v)
        d = self.path_dist(units, delta, direction) if enabled else None
        self.d = d
        self.side = self.side_warn(units, delta, v) if enabled else None
        if not enabled:
            self.near, self.hits, self.points = None, [], []
        # Geri viteste ESC fren yapmaz: asistan yalnız gazı keser, aracın kendi kendine duracağı yol (v² / 2a) baştan düşülür
        coast = sp * sp / (2 * a["coast_mps2"]) if direction < 0 else 0.0
        D = math.inf if d is None else d - a["stop_m"] - sp * a["react_s"] - coast
        v_allow = math.sqrt(2 * a["soft_mps2"] * max(0.0, D))
        stage = "free"
        if d is not None and v_allow < limit * vf:
            stage = "stop" if D <= 0 else ("brake" if sp > v_allow + 0.1 else "slow")
        elif (d is not None and d < a["warn_m"]) or (self.near is not None and self.near < a["warn_m"]) or self.side:
            stage = "warn"                                   # engel var ama yolu kesmiyor: yalnız uyarı
        cap_t = 1.0 if stage in ("free", "warn") else min(1.0, v_allow / vf)
        if cap_t < self.cap:
            # Tavan geçerli sınırdan (park, geri vites, Garaj) aşağı iner: 1'den başlasaydı düşük hızda etkisi geç gelirdi
            self.cap = max(cap_t, min(self.cap, limit) - 1.6 * dt)
        else:
            self.cap = min(cap_t, self.cap + 0.8 * dt)
        b_t = 0.0
        if stage in ("brake", "stop") and sp > 0.08 and math.copysign(1, v) == direction:
            a_req = sp * sp / (2 * max(D + a["stop_m"] * 0.6, 0.03))
            b_t = min(a["brake_max"], max(0.12, a_req / a["esc_brake_mps2"]))
        rate = (5.0 if b_t > 0.6 else 2.5) * dt if b_t > self.brake else 4.0 * dt
        self.brake += max(-rate, min(rate, b_t - self.brake))
        self.stage = stage if enabled else "off"
        return self.stage


def airbrake_rule(is_open, gas, stage, v, c):
    """Hava freni (3d.html mechAuto ile aynı): on_mps üstünde sert fren (gaz ≤ brake_t ya da asistan fren / dur) açar;
    hız off_mps altına inince ya da fren bırakılınca (gaz > release_t ve asistan freni yok) kapanır. v: ileri hız (m/sn)."""
    braking = stage in ("brake", "stop")
    if (gas <= c["brake_t"] or braking) and v > c["on_mps"]:
        return True
    if v < c["off_mps"] or (gas > c["release_t"] and not braking):
        return False
    return is_open


class PowerState:
    """Başlat / Durdur (3d.html ile aynı durumlar): off → boot → on → (stopping →) shut → off.
    off: sürüş kilitli, ışıklar kilit nabzında. boot: açılış gösterisi (show kapalıysa atlanır); gaz verilirse atlanır.
    stopping: hareket hâlinde Durdur'a basıldı, araç önce durdurulur. shut: kapanış, shut_s sonra off."""
    TEXT = {"off": "Araç kapalı", "boot": "Açılıyor", "on": "Açık", "stopping": "Duruyor", "shut": "Kapanıyor"}
    ACTION = {"off": "Başlat", "boot": "Atla", "on": "Durdur", "stopping": "Kapat", "shut": "Başlat"}

    def __init__(self, c, now=0.0):
        self.c = c
        self.state = "off" if c.get("start_locked") else "on"
        self.t0, self.woke = now, self.state == "on"

    def _set(self, state, now):
        self.state, self.t0, self.woke = state, now, False
        return state

    def press(self, now, v=0.0):
        """Başlat / Durdur düğmesi (panel, oyun kolu ya da burun kaputundaki ana düğme). Yeni durumu döndürür."""
        s = self.state
        if s in ("off", "shut"):
            if not self.c.get("show", True):
                self._set("on", now)
                self.woke = True
                return "on"
            return self._set("boot", now)
        if s == "boot":
            return self._set("on", now)
        if s == "on" and abs(v) > 0.05:
            return self._set("stopping", now)
        return self._set("shut", now)

    def tick(self, now, v=0.0, gas=0.0):
        """Zamanla ilerleyen geçişler. Dönüş: bu turda olan olay ("wake", "on", "shut", "off") ya da None."""
        t, c = now - self.t0, self.c
        if self.state == "boot":
            if gas > 0.3 or t >= c.get("boot_s", 3.2):
                woke = self.woke
                self._set("on", now)
                self.woke = woke
                return "on"
            if not self.woke and t >= c.get("wake_s", 0.5):
                self.woke = True
                return "wake"
        elif self.state == "stopping" and abs(v) < 0.03:
            self._set("shut", now)
            return "shut"
        elif self.state == "shut" and t >= c.get("shut_s", 2.0):
            self._set("off", now)
            return "off"
        return None

    @property
    def drive_ok(self):
        return self.state == "on"

    @property
    def dark(self):
        """Işıklar kilit görünümünde mi (kapalı, kapanıyor ya da açılışın ilk yarım saniyesi)?"""
        return self.state in ("off", "shut") or (self.state == "boot" and not self.woke)

    def summary(self):
        return {"state": self.state, "text": self.TEXT[self.state], "action": self.ACTION[self.state],
                "show": bool(self.c.get("show", True)), "startLocked": bool(self.c.get("start_locked"))}


def cell_percent(cell):
    """Hücre gerilimi (V, yüksüz) → doluluk yüzdesi (LiPo eğrisi)."""
    pts = Battery.CURVE
    if cell <= pts[0][0]:
        return 0.0
    if cell >= pts[-1][0]:
        return 100.0
    for (v0, p0), (v1, p1) in zip(pts, pts[1:]):
        if v0 <= cell <= v1:
            return p0 + (p1 - p0) * (cell - v0) / (v1 - v0)
    return 0.0


class ChargeMonitor:
    """Şarj durumu (Tesla tarzı manyetik port; araçta şarj devresi yok, harici 3S dengeli şarj cihazı).
    Girdi: fiş pimi (takılı mı) + INA226 gerilimi ve akımı + sıcaklık. Çıkış durumu:
      none      takılı değil
      connected takılı, akım yok (mavi)
      charging  akım > charging_a; evre: gerilim < cv_v sabit akım (CC), üstü sabit gerilim (CV) (yeşil nabız)
      limit     şarj sınırına (55 / 80) gelindi: Pi harici şarj cihazını durduramaz, "fişi çek" der (sabit yeşil)
      full      akım < charging_a ve gerilim ≥ full_v (sabit yeşil)
      fault     gerilim > fault_v, hücre ortalaması < cell_min_v ya da sıcaklık sınır dışı (amber)
    Durum değişikliği settle_s boyunca sürerse geçerli olur (akım dalgalanmasında renk titremesin)."""
    RING = {"none": CR_OFF, "connected": CR_CONNECTED, "charging": CR_CHARGING, "limit": CR_FULL, "full": CR_FULL, "fault": CR_FAULT}

    def __init__(self, c, cells=3):
        self.c, self.cells = c, cells
        self.limits = list(c.get("limits") or [55, 80, 100])
        self.limit = c.get("limit_pct", 80)
        self.file = yerler.yol(c["state_file"]) if c.get("state_file") else None
        if self.file:
            try:
                with open(self.file, encoding="utf-8") as f:
                    saved = json.load(f).get("limit_pct")
                if saved in self.limits:
                    self.limit = saved
            except (OSError, ValueError, AttributeError):
                pass
        self.state, self.phase, self.reason, self.pct = "none", None, None, None
        self.v = self.a = None
        self.hucre, self.cut = None, False                    # ANA KART: hücre gerilimleri, kart şarjı kesti mi
        self.limit_hit = False
        self._cand = (None, 0.0)

    def set_limit(self, pct):
        """Şarj sınırı (limits'ten biri). Kalıcıdır (state_file)."""
        if pct not in self.limits:
            return False
        self.limit, self.limit_hit = pct, False
        if self.file:
            disk.arkada(self.file, json.dumps({"limit_pct": pct}), lambda exc: log.warning("Şarj sınırı kaydedilemedi (%s)", exc))
        return True

    def _raw(self, v, i, temp):
        c = self.c
        if v is not None:
            ocv = v - (i or 0.0) * c.get("r_int_ohm", 0.03)          # şarj akımının iç dirençte yükselttiği gerilim düşülür
            self.pct = round(cell_percent(ocv / self.cells))
            if v > c.get("fault_v", 12.65):
                return "fault", None, f"gerilim yüksek ({v:.2f} V)".replace(".", ",")
            if ocv / self.cells < c.get("cell_min_v", 3.0):
                return "fault", None, f"hücre gerilimi düşük ({ocv / self.cells:.2f} V)".replace(".", ",")
        if self.hucre:
            if max(self.hucre) > c.get("cell_max_v", 4.25) or min(self.hucre) < c.get("cell_min_v", 3.0):
                return "fault", None, ("hücre gerilimi sınır dışı (" + " / ".join(f"{x:.2f}" for x in self.hucre) + " V)").replace(".", ",")
        if temp is not None and not c.get("temp_min_c", 0.0) <= temp <= c.get("temp_max_c", 45.0):
            return "fault", None, f"sıcaklık sınır dışı ({temp:.0f} °C)"
        if self.cut:                                         # pil NTC'si okunamıyor ya da kesme payı henüz dolmadı
            return "fault", None, "ANA KART şarjı kesti"
        if v is None or i is None:
            return "connected", None, "akım ölçülemiyor"
        if i > c.get("charging_a", 0.1):
            return "charging", ("cc" if v < c.get("cv_v", 12.45) else "cv"), None
        if v >= c.get("full_v", 12.5):
            return "full", None, None
        return "connected", None, None

    def update(self, now, present, v=None, a=None, temp=None, cells=None, cut=False):
        """present: fiş pimi (None: bilinmiyor). v, a: INA226 (a'nın yönü current_sign ile çevrilir). Dönüş: status()."""
        self.hucre, self.cut = cells, bool(cut)
        if present is None:
            self.state = "none"
            return None
        if not present:
            self.state, self.phase, self.reason, self.limit_hit, self._cand = "none", None, None, False, (None, 0.0)
            self.v, self.a = v, None
            return self.status()
        i = None if a is None else self.c.get("current_sign", -1) * a
        self.v, self.a = v, i
        raw, phase, reason = self._raw(v, i, temp)
        if self.limit < 100 and raw == "charging" and self.pct is not None and self.pct >= self.limit:
            self.limit_hit = True
        if self.limit_hit and raw in ("charging", "connected"):
            raw, phase = "limit", None
        if self.state == "none":                             # fiş yeni takıldı: ilk değerlendirme beklemeden geçerli
            self.state, self._cand = raw, (None, 0.0)
        elif raw != self.state:
            if self._cand[0] != raw:
                self._cand = (raw, now)
            if now - self._cand[1] >= self.c.get("settle_s", 2.0):
                self.state, self._cand = raw, (None, 0.0)
        else:
            self._cand = (None, 0.0)
        if self.state == raw:
            self.phase, self.reason = phase, reason
        return self.status()

    @property
    def ring(self):
        return self.RING[self.state]

    def status(self):
        st = self.state
        text = CHARGE_TEXT[st]
        if st == "charging":
            text = "şarj oluyor · " + ("sabit akım" if self.phase == "cc" else "sabit gerilim")
        elif st == "fault" and self.reason:
            text = f"şarj hatası: {self.reason}"
        r = lambda x, n: None if x is None else round(x, n)   # noqa: E731
        return {"state": st, "text": text, "plugged": st != "none", "phase": self.phase if st == "charging" else None,
                "limit": self.limit, "limits": self.limits, "pct": self.pct if st != "none" else None,
                "a": r(self.a, 2) if st != "none" else None, "v": r(self.v, 2), "note": self.reason if st == "connected" else None,
                "ring": RING_TEXT[self.ring]}


class Battery:
    CURVE = [(3.3, 0), (3.5, 5), (3.6, 12), (3.7, 28), (3.75, 40), (3.8, 55), (3.9, 70), (4.0, 82), (4.1, 92), (4.2, 100)]

    def __init__(self, ina, cfg, sim):
        self.ina, self.cfg, self.sim = ina, cfg, sim
        self.takili = cfg["donanim"]["pil_olcumu"]          # false: bu araçta ölçüm yok; kilit ve arıza kodu da yok
        self.v = None
        self.pct = None
        self.a = None                   # anlık akım (A), INA226 varsa
        self.a_ham = self.v_ham = None  # yumuşatılmamış son akım ve gerilim; ölçüm yoksa None (AkimKoruma, pil_saglik.py)
        self.a_avg = None               # son ~30 sn ortalaması: kalan süre tahmini için
        self.mah = 0.0                  # açılıştan beri harcanan
        self.state = "unknown"
        self.stop = False               # pil bitti: motor durur, pil değişene (hücre ≥ 3,6 V) kadar açılmaz
        self._alt = self._dip = None    # cutoff / dip gerilimin altına inilen an
        self._veri = None               # son geçerli ölçüm
        self.load = 0.0                 # simülasyon: gaz çıkışı
        self.cells = None               # hücre gerilimleri (ANA KART'taki ADS1115)
        self.sim_charge = False         # simülasyon: şarj fişi takılı
        self._t0 = self._t_prev = time.monotonic()
        self._next = 0.0

    def update(self, now):
        if now < self._next:
            return
        self._next = now + 0.25
        a = None
        try:
            if self.sim:
                cells = self.cfg["battery_cells"]
                a = 0.9 + 14.0 * self.load ** 1.5                   # elektronik ≈ 0,9 A + motor
                ocv = cells * (4.125 - 0.5 * self.mah / self.cfg["battery_mah"])
                if self.sim_charge:                                  # benzetim: fiş takılı, 2 A sabit akım → 12,6 V'ta sabit gerilim
                    a = -max(0.0, min(2.0, (cells * 4.2 - ocv) / 0.03))
                    self.mah = max(0.0, self.mah + a * (now - self._t_prev) / 3.6 * 200)   # benzetimde 200 kat hızlı dolar
                v = ocv - a * 0.012 * cells / 2
            elif self.ina:
                v = self.ina.volts()
                a = self.ina.amps() if hasattr(self.ina, "amps") else None
            else:
                return
        except OSError:
            self.a_ham = None
            if self._veri is not None and now - self._veri > 2.0 and self.state != "unknown":     # ölçüm kesildi: eski "iyi" durumu yaşatma
                log.warning("Batarya ölçümü kesildi")
                self.state, self.v, self.a, self.pct, self.cells = "unknown", None, None, None, None
                self._alt = self._dip = None
            return
        self._veri, self.a_ham, self.v_ham = now, a, v
        dt, self._t_prev = now - self._t_prev, now
        if a is not None:
            self.a = a if self.a is None else self.a * 0.6 + a * 0.4
            self.a_avg = a if self.a_avg is None else self.a_avg + (a - self.a_avg) * min(1.0, dt / 30)
            self.mah += max(0.0, a) * dt / 3.6
        self.v = v if self.v is None else self.v * 0.8 + v * 0.2     # yük dalgalanmasını yumuşat
        cell = self.v / self.cfg["battery_cells"]
        c = self.ina.cells() if hasattr(self.ina, "cells") and not self.sim else None
        self.cells = None if c is None else c if self.cells is None else [0.8 * x + 0.2 * y for x, y in zip(self.cells, c)]
        if self.cells:
            cell = min(cell, *self.cells)                            # en zayıf hücre belirler
        self.pct = round(cell_percent(cell))
        prev = self.state
        if cell < self.cfg["cutoff_cell_v"]:
            self.state = "cutoff"
        elif cell < self.cfg["low_cell_v"]:
            self.state = "low"
        else:
            self.state = "ok"
        c = self.cfg
        self._alt = (now if self._alt is None else self._alt) if self.state == "cutoff" else None
        self._dip = (now if self._dip is None else self._dip) if cell < c["dip_cell_v"] else None
        if not self.stop and ((self._alt is not None and now - self._alt >= c["battery_stop_s"]) or (self._dip is not None and now - self._dip >= 2.0)):
            self.stop = True
            log.critical("Pil bitti (%.2f V): motor durduruldu", self.v)
        elif self.stop and cell >= 3.6:
            self.stop = False
        if self.state != prev and self.state in ("low", "cutoff"):
            log.warning("Batarya %s: %.2f V", "zayıf" if self.state == "low" else "KRİTİK, güç sınırlandı", self.v)

    def summary(self):
        left = None
        if self.pct is not None and self.a_avg and self.a_avg > 0.3:
            # gerilime göre kalan yüzde × kapasite / ortalama akım; 3,5 V/hücre (%5) altını sayma
            left = max(0.0, (self.pct - 5) / 100 * self.cfg["battery_mah"] / 1000 / self.a_avg * 60)
        r = lambda x, n: None if x is None else round(x, n)    # noqa: E731
        t = self.ina.batt_temp() if hasattr(self.ina, "batt_temp") and not self.sim else None
        return {**({"cells": [round(x, 2) for x in self.cells]} if self.cells else {}), **({"temp": r(t, 0)} if t is not None else {}),
                "v": r(self.v, 2), "pct": self.pct, "state": self.state, "a": r(self.a, 2),
                "w": r(self.a * self.v, 1) if self.a is not None and self.v else None,
                "mah": round(self.mah), "minLeft": r(left, 0), "stop": self.stop, "takili": self.takili}


class AkimKoruma:
    """GÜÇ KARTI'nın ısı sınırı: aşırı akım sürerse gaz tavanını yavaşça indirir, kart soğuyunca yavaşça açar.
    Ölçüm sürüşte kesilirse kısma olduğu gibi kalır (pil de "ölçülmüyor" olur, Garaj sınırı ayrıca işler)."""
    HIZ = 0.2                           # tavanın saniyede değişimi: çekiş birden kesilmez, geri gelirken atılmaz

    def __init__(self, cfg):
        self.k, self.taban = cfg["akim_koruma"], cfg["modes"][0]["limit"]
        self.w, self.top = collections.deque(), 0.0          # (an, süre, |A|) ve A·sn toplamı
        self.ort, self.tepe, self.kisik, self.tavan, self._t = 0.0, 0.0, False, 1.0, None

    def tick(self, now, a, out):
        dt, self._t = 0.0 if self._t is None else min(now - self._t, 0.5), now
        if a is None:
            return
        k, a = self.k, abs(a)
        self.w.append((now, dt, a))
        self.top += dt * a
        while self.w and now - self.w[0][0] >= k["pencere_s"]:
            _t, d, x = self.w.popleft()
            self.top -= d * x
        self.ort = max(0.0, self.top) / k["pencere_s"]       # açılıştan önceki süre 0 A sayılır
        self.tepe = self.tepe + dt if a > k["tepe_a"] else 0.0
        if not self.kisik and (self.ort > k["surekli_a"] or self.tepe >= k["tepe_s"]):
            self.kisik, self.tavan = True, min(1.0, abs(out))
            log.warning("Güç kartı akımı yüksek (30 sn ortalama %.0f A, şimdi %.0f A): gaz kısılıyor", self.ort, a)
        elif self.kisik and self.ort < k["birak_a"]:
            self.kisik = False
            log.info("Güç kartı akımı düştü (ortalama %.0f A): gaz açılıyor", self.ort)
        if not self.kisik:
            self.tavan = min(1.0, self.tavan + self.HIZ * dt)
        elif a > k["surekli_a"]:                             # Garaj gücünde bile akım yüksekse (sıkışmış teker) sıfıra kadar iner
            self.tavan = max(0.0, self.tavan - self.HIZ * dt)
        else:                                                # akım indi ama kart sıcak: Garaj gücünde bekler
            self.tavan = max(self.taban, self.tavan - self.HIZ * dt) if self.tavan > self.taban else min(self.taban, self.tavan + self.HIZ * dt)


NAV_ALAN = {"teker_hizi": ("ws", "odo"), "imu": ("ax", "ay", "az", "gx", "gy", "gz", "gt", "pitch", "roll"),
            "gps": ("fix", "lat", "lon", "sats", "hdop", "gspd", "course", "gn")}


class Esp32Link:
    """ESP32 sensör kutusu: USB seriden saniyede 20 JSON satırı.
    GPS (konum, uydu, GPS hızı, rota), MPU-6050 (eğim, yalpa, ivme, dönüş hızı),
    hall sensörü (tekerlek hızı, kilometre). Veri 1 sn gelmezse eski sayılır."""

    def __init__(self, cfg, sim=False):
        self.cfg, self.sim = cfg["esp32"], sim
        d = cfg["donanim"]
        self.teker_var, self.imu_var = d["teker_hizi"], d["imu"]
        self.yok = {k for ad, alan in NAV_ALAN.items() if not d[ad] for k in alan}      # profilde olmayan sensörün alanları: boş giriş "duruyor" sanılmasın
        self.sifir = cfg["nav"].setdefault("egim_sifir", {"pitch": 0.0, "roll": 0.0})      # düz zeminde ölçülen sıfır (ayar.py); yalnız gösterge
        self.d = {}
        self.t = -1e9                   # hiç veri gelmedi (0.0, süreç yeni açılmışken taze sayılıyordu)
        self.port = None
        self.darbe_s = DARBE_S          # son teker darbesi bu kadar eskiyince hız sıfır (Pilot gaz verirken uzatır)
        self.track = []                 # son konumlar (harita izi), en fazla 600
        self.ornekler = collections.deque(maxlen=300)        # (zaman, IMU örneği): surucu_yardim.py her çevrimde boşaltır
        self._sim = {"x": 0.0, "y": 0.0, "yaw": 0.3, "odo": 0.0, "v": 0.0}
        if sim:
            return
        threading.Thread(target=self._run, daemon=True).start()

    @property
    def fresh(self):
        return time.monotonic() - self.t < 1.0

    def _ports(self):
        want = self.cfg["port"]
        if want and want != "auto":
            return [want]
        return [p for p in serial_candidates() if SERIAL_CLAIMS.get(os.path.realpath(p)) not in ("leds", "kopru")]

    def _run(self):
        try:
            import serial
        except ImportError:
            log.warning("pyserial yok (sudo apt install python3-serial): ESP32 sensörleri kapalı")
            return
        announced = False
        while True:
            got = False
            for port in self._ports():
                try:
                    with serial.Serial(port, self.cfg["baud"], timeout=1, exclusive=True) as ser:
                        quiet = time.monotonic()
                        while True:
                            line = ser.readline()
                            if line.startswith(b"ZFRLEDS"):           # ışık denetleyicisi: ona bırak
                                SERIAL_CLAIMS[os.path.realpath(port)] = "leds"
                                break
                            if not line:
                                if not got and time.monotonic() - quiet > 3:
                                    break
                                continue
                            try:
                                d = json.loads(line)
                            except ValueError:
                                continue                    # açılış mesajları, yarım satır
                            if isinstance(d, dict):
                                if not got:
                                    got, self.port, announced = True, port, False
                                    SERIAL_CLAIMS[os.path.realpath(port)] = "esp"
                                    log.info("ESP32 sensör kutusu bağlı: %s", port)
                                self._take(d)
                                if "ax" in d and self.imu_var:
                                    self.ornekler.append((self.t, d))
                except (OSError, ValueError, serial.SerialException) as exc:
                    if got:
                        log.warning("ESP32 bağlantısı koptu (%s)", exc)
                        SERIAL_CLAIMS.pop(os.path.realpath(port), None)
                        self.port, got = None, False
                        break
            if not announced:
                log.info("ESP32 sensör kutusu bekleniyor (USB)…")
                announced = True
            time.sleep(2)

    def _take(self, d):
        if self.yok:
            d = {k: v for k, v in d.items() if k not in self.yok}
        self.d, self.t = d, time.monotonic()
        if d.get("fix") and isinstance(d.get("lat"), (int, float)) and isinstance(d.get("lon"), (int, float)):
            last = self.track[-1] if self.track else None
            if last is None or abs(last[0] - d["lat"]) + abs(last[1] - d["lon"]) > 4e-6:   # ≈ 40 cm
                self.track.append((round(d["lat"], 7), round(d["lon"], 7)))
                del self.track[:-600]

    def wheel_speed(self):
        """Hall sensöründen hız (m/sn, işaretsiz); yoksa None."""
        v = self.d.get("ws")
        return v if self.fresh and isinstance(v, (int, float)) else None

    def sim_step(self, v, steer_rad, wheelbase, dt):
        st = self._sim
        yaw_rate = v * math.tan(steer_rad) / wheelbase
        st["yaw"] -= yaw_rate * dt
        st["x"] += math.cos(st["yaw"]) * v * dt
        st["y"] += math.sin(st["yaw"]) * v * dt
        st["odo"] += abs(v) * dt
        acc, st["v"] = (v - st["v"]) / max(dt, 1e-3), v
        lat0, lon0 = 41.0090, 28.9800                  # örnek başlangıç noktası (sim)
        lat = lat0 + st["y"] * 10 / 111320             # simülasyonda iz görünsün diye 10× ölçek
        lon = lon0 + st["x"] * 10 / (111320 * math.cos(math.radians(lat0)))
        g = 9.81
        self._take({"ws": abs(v), "odo": st["odo"], "fix": 1, "lat": lat, "lon": lon, "sats": 9, "hdop": 0.9,
                    "gspd": abs(v) * 10, "course": (90 - math.degrees(st["yaw"])) % 360,
                    "ax": acc / g, "ay": -v * yaw_rate / g, "az": 1.0, "gz": -math.degrees(yaw_rate),
                    "pitch": 0.6 * acc / g * 10, "roll": 2.5 * v * yaw_rate / g * 10})

    def summary(self):
        d, fresh = self.d, self.fresh
        if not fresh:
            return {"ok": False, "port": self.port}
        r = lambda k, n=1: round(d[k], n) if isinstance(d.get(k), (int, float)) else None   # noqa: E731
        return {"ok": True, "fix": bool(d.get("fix")), "lat": r("lat", 7), "lon": r("lon", 7), "sats": d.get("sats"),
                "hdop": r("hdop"), "course": r("course", 0), "gspd": r("gspd", 2), "odo": r("odo", 1),
                **{k: None if r(k) is None else round(d[k] - self.sifir[k], 1) for k in ("pitch", "roll")}, "ax": r("ax", 2), "ay": r("ay", 2), "yawRate": r("gz", 0)}


# --- ANA KART üstü IMU / GNSS / hall (USB sensör kutusunun yerine) ---------
def nmea_fields(line):
    """Denetim toplamı doğru NMEA satırının alanları, değilse None. '$GNRMC,...*5A' → ['GNRMC', ...]"""
    try:
        body, _, check = line.strip().lstrip("$").partition("*")
        x = 0
        for ch in body.encode("ascii"):
            x ^= ch
        return body.split(",") if line.lstrip().startswith("$") and int(check[:2], 16) == x else None
    except (ValueError, UnicodeEncodeError):
        return None


def _nmea_deg(v, hemi):
    """ddmm.mmmm / dddmm.mmmm + yön → derece."""
    dot = v.index(".")
    d = int(v[:dot - 2]) + float(v[dot - 2:]) / 60
    return -d if hemi in ("S", "W") else d


def nmea_update(d, line):
    """GGA ve RMC satırlarını Esp32Link sözlüğüne işler (fix, lat, lon, sats, hdop, gspd, course). Dönüş: satır kullanıldı mı."""
    f = nmea_fields(line)
    if not f or len(f[0]) != 5:
        return False
    try:
        if f[0].endswith("GGA") and len(f) >= 9:
            d["sats"] = int(f[7] or 0)
            d["hdop"] = float(f[8]) if f[8] else None
            return True
        if f[0].endswith("RMC") and len(f) >= 9:
            if f[2] != "A":
                d["fix"] = 0
                return True
            lat, lon = _nmea_deg(f[3], f[4]), _nmea_deg(f[5], f[6])
            d.update(fix=1, lat=lat, lon=lon, gspd=float(f[7] or 0) * 0.514444, gn=d.get("gn", 0) + 1)      # gn: yeni konum sayacı
            if f[8]:
                d["course"] = float(f[8])
            return True
    except (ValueError, IndexError):
        return False
    return False


# Teker darbesi eskime süresi. Orta diferansiyelde 2 mıknatıs (teker turunda 2 × 43/13 = 6,62 darbe): darbe arası 4,7 cm;
# 0,4 sn → 0,12 m/sn, 1,5 sn → 0,03 m/sn altı sıfır okunur.
# Uzun süre yalnız motor tekeri iterken geçerlidir: gaz kesikken ya da frende duran araç geç "durdu" görünmesin (geri vites bunu bekler).
DARBE_S, DARBE_GAZ_S = 0.4, 1.5
DARBE_YAVAS_MPS = 0.45                                       # bunun altında tek darbe "yürüyor" demeye yetmez (0,12 + bol pay)


class HallCounter:
    """Orta diferansiyel milindeki mıknatısların darbeleri → hız (m/sn) ve yol (m). Zaman ns; sensör kutusundaki süzgecin aynısı."""

    def __init__(self, wheel_d_m, pulses_per_rev):
        self.step = math.pi * wheel_d_m / pulses_per_rev
        self.n, self.last, self.period = 0, None, None

    def pulse(self, t_ns):
        if self.last is not None:
            if t_ns - self.last < 1_500_000:                 # < 1,5 ms: titreşim
                return
            self.period = t_ns - self.last
        self.last = t_ns
        self.n += 1

    def speed(self, now_ns, darbe_s=DARBE_S):
        if self.period is None or now_ns - self.last > darbe_s * 1e9:
            return 0.0
        return self.step / (max(self.period, now_ns - self.last) / 1e9)

    @property
    def odo(self):
        return self.n * self.step


class ICM42688:
    """ICM-42688-P: ± 4 g, ± 500 °/sn, 100 Hz. Kartta X ekseni burna bakar."""

    def __init__(self, bus, addr=0x68):
        self.bus, self.addr = bus, addr
        if self.bus.read_byte_data(addr, 0x75) != 0x47:
            raise OSError("ICM-42688-P kimliği okunamadı")
        self.bus.write_byte_data(addr, 0x4F, 0x48)           # GYRO_CONFIG0: ± 500 °/sn, 100 Hz
        self.bus.write_byte_data(addr, 0x50, 0x48)           # ACCEL_CONFIG0: ± 4 g, 100 Hz
        self.bus.write_byte_data(addr, 0x4E, 0x0F)           # PWR_MGMT0: ikisi de düşük gürültü kipinde
        time.sleep(0.05)

    @staticmethod
    def decode(b):
        """0x1F…0x2A, 12 bayt (üst bayt önce) → (ax, ay, az [g], gx, gy, gz [°/sn])"""
        w = [int.from_bytes(bytes(b[i:i + 2]), "big", signed=True) for i in range(0, 12, 2)]
        return tuple(v / 8192 for v in w[:3]) + tuple(v / 65.5 for v in w[3:])

    def read(self):
        return self.decode(self.bus.read_i2c_block_data(self.addr, 0x1F, 12))


class Attitude:
    """Tamamlayıcı süzgeç: eğim ve yalpa (sensör kutusundaki ile aynı katsayı). İlk hareketsiz n örnek jiroskop sıfırıdır."""

    def __init__(self, n=100):
        self.left, self.n, self.zero = n, n, [0.0, 0.0, 0.0]
        self.pitch = self.roll = 0.0
        self.tepe = collections.deque(maxlen=8)              # yatay ivme, son 80 ms: 20 Hz'lik yayın kısa darbeyi kaçırmasın

    def update(self, s, dt):
        ax, ay, az, *g = s
        if self.left:
            self.left -= 1
            self.zero = [z + v / self.n for z, v in zip(self.zero, g)]
            return None
        gx, gy, gz = (v - z for v, z in zip(g, self.zero))
        self.pitch = 0.98 * (self.pitch + gy * dt) + 0.02 * math.degrees(math.atan2(-ax, math.hypot(ay, az)))
        self.roll = 0.98 * (self.roll + gx * dt) + 0.02 * math.degrees(math.atan2(ay, az))
        self.tepe.append(math.hypot(ax, ay))
        return {"ax": ax, "ay": ay, "az": az, "gx": gx, "gy": gy, "gz": gz, "pitch": self.pitch, "roll": self.roll, "gt": max(self.tepe)}


class BoardNav(Esp32Link):
    """ANA KART üstündeki sensörler; Esp32Link ile aynı veri sözlüğü ve arayüz. Bir sensör yoksa ötekiler çalışır."""

    def __init__(self, cfg, sim=False):
        self.nav, self.i2c_bus = cfg["nav"], cfg["i2c_bus"]
        self.lock = threading.Lock()
        self.parts = {}                                      # imu / gnss alanları
        self.hall = HallCounter(cfg["esp32"]["wheel_d_m"], cfg["esp32"]["pulses_per_rev"])
        self.hall_ok = False
        super().__init__(cfg, sim)

    def _run(self):
        self.port = "ANA KART"
        self._hall_begin()
        threading.Thread(target=self._gnss, daemon=True).start()
        att, imu, t_prev, t_out, retry = None, None, time.monotonic(), 0.0, 0.0
        while True:
            now = time.monotonic()
            if imu is None and now >= retry:
                try:
                    imu, att = ICM42688(open_bus(self.i2c_bus), self.nav["imu_address"]), Attitude()
                except Exception as exc:                     # smbus yok, yonga yok, hat kilitli…
                    log.warning("IMU okunamıyor (%s): eğim ve yalpa yok", exc)
                    retry = now + 30
            if imu is not None:
                try:
                    v = att.update(imu.read(), now - t_prev)
                    if v and self.imu_var:
                        self.ornekler.append((now, v))
                        with self.lock:
                            self.parts.update(v)
                except OSError:
                    imu, retry = None, now + 2
                    with self.lock:
                        for k in ("ax", "ay", "az", "gz", "pitch", "roll"):
                            self.parts.pop(k, None)
            t_prev = now
            if now - t_out >= 0.05:
                t_out = now
                self.publish(time.monotonic_ns())
            time.sleep(0.01)

    def publish(self, now_ns):
        """Eldeki alanları tek kayıtta birleştirir; hiçbir sensör yoksa veri eski kalır (summary ok: false)."""
        with self.lock:
            d = dict(self.parts)
        if self.hall_ok:
            d.update(ws=round(self.hall.speed(now_ns, self.darbe_s), 2), odo=round(self.hall.odo, 3))
        if d:
            self._take(d)

    def _hall_begin(self):
        if self.nav.get("hall_pin") is None:
            return
        try:
            import lgpio
            h = open_gpiochip(lgpio)
            lgpio.gpio_claim_alert(h, self.nav["hall_pin"], lgpio.FALLING_EDGE, lgpio.SET_PULL_UP)
            self._hall_cb = lgpio.callback(h, self.nav["hall_pin"], lgpio.FALLING_EDGE, lambda c, g, lv, t: self.hall.pulse(t))
            self.hall_ok = True
        except Exception as exc:
            log.warning("Hall hattı açılamadı (%s): hız modelden", exc)

    def _gnss(self):
        try:
            import serial
        except ImportError:
            log.warning("pyserial yok (sudo apt install python3-serial): GNSS kapalı")
            return
        bauds, k = list(self.nav["gnss_baud"]), 0
        while True:
            try:
                with serial.Serial(self.nav["gnss_port"], bauds[k % len(bauds)], timeout=1) as ser:
                    good = time.monotonic()
                    while time.monotonic() - good < 4:       # 4 sn geçerli satır yok: öbür hızı dene
                        line = ser.readline().decode("ascii", "ignore")
                        with self.lock:
                            used = nmea_update(self.parts, line)
                        if used or nmea_fields(line):
                            good = time.monotonic()
            except (OSError, ValueError, serial.SerialException) as exc:
                log.info("GNSS bekleniyor (%s)", exc)
                time.sleep(5)
            with self.lock:
                for f in ("fix", "lat", "lon", "sats", "hdop", "gspd", "course"):
                    self.parts.pop(f, None)
            k += 1


def uses_bridge(cfg):
    """Başlangıç sürümü: Pi'nin bütün kart bağlantısı ANA KART'taki ESP32-S3'ün USB'si mi?"""
    return cfg["drive"] == "car" and cfg["leds"].get("transport") == "can" and cfg["can"].get("interface") == "kopru"


class BridgeNav(Esp32Link):
    """ANA KART ESP32'sinden köprüyle gelen ham IMU (MPU-6050), hall ve GPS; süzgeç ve hesap burada."""

    def __init__(self, cfg, bridge):
        super().__init__(cfg, sim=True)                      # sim=True: USB sensör kutusu iş parçacığı başlamasın
        self.sim, self.port = False, "ANA KART"
        self.lock, self.parts = threading.Lock(), {}
        self.att, self.t_imu, self.t_out = Attitude(), None, 0.0
        self.step = math.pi * cfg["esp32"]["wheel_d_m"] / cfg["esp32"]["pulses_per_rev"]
        self.n_last, self.n_total = None, 0
        bridge.on_nav, bridge.on_nmea = self.nav, self.nmea

    def nmea(self, line):
        with self.lock:
            nmea_update(self.parts, line)

    def nav(self, imu, hall, now):
        """imu: 6 ham değer ya da None; hall: (darbe sayacı, son aralık µs, son darbeden beri µs)."""
        with self.lock:
            if imu is None or not self.imu_var:
                self.t_imu = None
                for k in ("ax", "ay", "az", "gz", "pitch", "roll"):
                    self.parts.pop(k, None)
            else:
                dt = 0.01 if self.t_imu is None else min(0.05, max(0.0, now - self.t_imu))
                self.t_imu = now
                v = self.att.update(tuple(x / 8192 for x in imu[:3]) + tuple(x / 65.5 for x in imu[3:]), dt)
                if v:
                    self.ornekler.append((now, v))
                    self.parts.update(v)
            n, period, age = hall
            if self.n_last is None or n < self.n_last:       # kart yeniden başladı: sayaç sıfırdan
                self.n_last = 0 if self.n_last is not None else n
            self.n_total += n - self.n_last
            self.n_last = n
            ws = 0.0 if n < 2 or not period or age > self.darbe_s * 1e6 else self.step / (max(period, age) / 1e6)
            self.parts.update(ws=round(ws, 2), odo=round(self.n_total * self.step, 3))
            d = dict(self.parts)
        if now - self.t_out >= 0.05:
            self.t_out = now
            self._take(d)


def nav_source(cfg):
    """usb (ESP32 sensör kutusu) | kart (Pi'ye bağlı sensörler) | kopru (ANA KART ESP32'si). auto: yapıya göre."""
    want = cfg["nav"].get("source", "auto")
    if want not in ("auto", "usb", "kart", "kopru"):
        raise ValueError(f"config.json → nav.source: {want!r} (auto, usb, kart ya da kopru)")
    if want != "auto":
        return want
    return "usb" if cfg["leds"].get("transport") != "can" else "kopru" if cfg["can"].get("interface") == "kopru" else "kart"


def make_nav(cfg, sim=False, bridge=None):
    src = nav_source(cfg)
    if src == "kopru" and not sim:
        if bridge is None:
            raise ValueError("nav.source kopru: ANA KART köprüsü açık değil (leds.transport can, can.interface kopru olmalı)")
        return BridgeNav(cfg, bridge)
    return (BoardNav if src == "kart" else Esp32Link)(cfg, sim=sim)


def cpu_temp():
    try:
        return round(int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000, 1)
    except (OSError, ValueError):
        return None


# --- Sürüş mantığı -----------------------------------------------------------
class Pilot:
    """Tüm girişler buraya gelir; sınırlar, asistan ve güvenlik burada uygulanır."""

    def __init__(self, cfg, drive, lights, sonar, battery, sound, esp=None, ariza=None):
        # Araç kurulumu (kurulum.py): bölümü olmayan profilde None. Kopyaya değil asıl ayara bakar: Bakım'daki değişiklik kaydı düşürsün
        self.kurulum = kurulum.olustur(cfg, isinstance(drive, SimDrive) and not ariza)
        cfg = etkin_ayar(cfg)           # ölçülmemiş hız / fren değerlerinin yerine güvenli tarafları
        self.ariza = ariza              # donanım açılamadı: araç bu süreçte hiç sürülemez (metin)
        self.ilk = cfg["ilk_deneme"]["acik"]
        self.surussuz = cfg["drive"] == "yok"                # yalnız kamera: hangi komut gelirse gelsin çıkış yok
        # Araçta algı eksikse (takılı değil, arıza değil) gaz iki yönde de ilk deneme tavanında kalır, turbo yok. Metin: neden
        self.algisiz = None if self.surussuz else ("ön mesafe sensörü yok" if not sonar.var("front") else
                                                   "teker hızı sensörü yok" if not cfg["donanim"]["teker_hizi"] else None)
        self.arkasiz = not self.surussuz and not sonar.var("rear")       # arkayı gören sensör yok: geri vites aynı tavanda
        self.olculmemis = olculmemis(cfg, HIZ_OLCUMLERI) if cfg["drive"] == "car" else []
        self.birak = False              # gaz basılı kaldı: bırakılana kadar gitmez
        self.notr = set()               # bağlandığından beri gazı bırakılmış görülen kumandalar
        self.engel = None               # gazın kapalı olma nedeni (metin) ya da None
        self.kapaniyor = False          # sunucu kapanıyor: çıkış kapatıldı, bir daha açılmaz
        self.kol_t = 0.0                # Pi'ye bağlı koldan son olay
        self.isi_kilit = self.pi_sicak = False
        self.akim = AkimKoruma(cfg)
        self.sensorsuz = False          # normal kipte ön ve arka sensörlerin hiçbiri ölçmüyor: sürüş kilitli
        self.olcucu = None              # --olc hiz / yavaslama / fren: sürüşü izleyen ölçücü
        self.cfg, self.drive, self.lights, self.sonar, self.battery, self.sound = cfg, drive, lights, sonar, battery, sound
        self.esp = esp
        self.ops = cfg["opsiyon"]
        self.oz = ozellik.ozellikler(cfg)                    # bu araçta hangi özellik var (beyin.md): kapalı olanın isteği uygulanmaz
        self.park = False               # park modu: arka kamera, düşük güç, bip
        self._park_auto = False         # geri vitese takılınca kendiliğinden açıldı mı
        self.speed_src = "model"
        self.inp = {"t": 0.0, "s": 0.0, "boost": False}
        self.source = None
        self.last_ws = 0.0
        self.mode_i = min(cfg["default_mode"], len(cfg["modes"]) - 1)
        self._izin, self._izin_t = 1.0, 0.0                  # _yumusak_limit: son çevrimde izin verilen tavan
        self.assist = cfg["assist"]["enabled"]
        self.pa = PathAssist(cfg)
        self.karakter = karakter.Karakter(cfg, self.pa)      # zemin / eco: var olan sınırların yalnız altına iner
        self.titresim = titresim.Titresim(cfg)
        self.kumanda = kumanda.Kumanda(self)                 # profil, hassasiyet, kol ataması: yalnız tercih, sınır yükseltmez
        self.dusme = dusme.Dusme(cfg)   # merdiven / masa kenarı (opsiyon.dusme)
        self.kayip = duyu_kaybi.DuyuKaybi(math.pi * cfg["esp32"]["wheel_d_m"] / cfg["esp32"]["pulses_per_rev"])                  # sürerken susan sensör: kör kalınca dur, darbe gelmezse hız bilinmiyor
        self.nobet = self.kamera_temiz = None                # build_app bağlar
        self.v = 0.0                    # tahmini hız (m/sn): gaz çıkışından birinci dereceden model
        self.esc_fwd = True             # ESC ileri/fren/geri: ileri giderken eksi sinyal frendir
        self._rev_wait = 0.0
        self._notr_t = 0.0              # duruyor görünen araçta gazın nötre indiği an (0: yok); ESC o andan sonra eksiyi geri vites sayar
        self._shown, self._shown_at = "free", 0.0
        self.head = False
        self.locked = False
        self.out_t = self.out_s = 0.0
        self.armed_at = time.monotonic() + ARM_SECONDS
        self._brake_until = 0.0
        self.show = LightShow(cfg)
        self.zones = lights if isinstance(lights, ZoneLink) else None      # bölge kartları (CAN); yoksa None
        self.kit = "yok" if cfg["kit"] == KIT_OTO else cfg["kit"]          # geçerli kit; oto: arka kartın pedlerinden (_kit_adim)
        self.kit_okunan, self.kit_uyusmaz = None, False
        self.service = False            # bakım modu (bakim.py): gaz gitmez, direksiyon ve eklentiler serbest
        self.bakim = None               # bakim.Bakim: sayaç, açılış kontrolü, sınamalar
        self.kol = None                 # Pi'ye bağlı oyun kolunun adı
        self.kol_tetik = None           # kolun iki tetiği (gaz, fren), 0…1
        self.zone_hold = []             # bölge kartlarından gelen sürüş kilidi nedenleri
        self._airbrake = False
        self.power = PowerState(cfg["power"], time.monotonic())      # Başlat / Durdur
        self.flap = False               # şarj kapağı açık mı (SRV3)
        self.blind = []                 # gidiş yönünde ölçemeyen park sensörleri (hız en düşük mod sınırına iner)
        self.charge = None              # son şarj durumu (ChargeMonitor.status)
        self.notice = None              # panele tek seferlik bildirim: (metin, zaman)
        self._drive_en = False
        self._disp_at = 0.0
        self.tavan = None               # misafir hız sınırı (güç payı, 0…1); None: yalnız mod sınırı
        self.yumusak = 0.0              # yumuşak duruşun son anı (sn); 0: yok
        self.surus_pin = None           # surus_pin.SurusPin: sürüşten önce PIN; build_app takar
        self.yetki = None               # yetki.Yetki: kim sürüyor, süre, eşleştirme kodu
        self.pil = PilSure(cfg, cell_percent)      # kalan süre ve uyarı kademesi (yalnız gösterge)
        self.kayit = None               # kara kutu (kara_kutu_bag.KayitBag); build_app takar
        self.teshis = None              # yuvarlanma, park sensörü sınaması, kayıt sağlığı, güvenlik günlüğü (arac_sagligi.py); build_app takar
        self.yardim = surucu_yardim.Yardim(cfg, esp)         # devrilme, çarpma, konum, sınır (yalnız gazı azaltır)
        self.birakan = None             # son bırakmanın nedeni
        self.isaret = None              # işaret tanıma: tur sayacı ve "beni takip et" (isaret_kip.py); yoksa None
        self.geri_iz = None             # geldiği yoldan geri çıkma (geri_iz.py); build_app takar
        self.otonom = None              # işarete park, levhalar, oda konumu, çıkış oku (otonom.py); build_app takar
        self.isik_merkez = None         # durum ışıkları, araç adı, kamp lambası (isik_merkez.py); build_app takar
        self.koruma = None              # koruma.Koruma: bağlantı, sıcaklık, unutma, güncelleme kilidi. Yalnız kısar
        self.konfor = konfor.Konfor(cfg, self)
        self.arac_sesi = None           # motor sesi, korna, nöbet alarmı, bas-konuş (arac_sesi.py); build_app takar
        self.asistan = None             # kendi giden sürüş: gezinti, rota, yer bulup park, yasak bölge… (asistan.py); build_app takar
        self.garaj = None               # garaja geri geri yanaşma ve garajla hat (garaj_hat.py); build_app takar
        self.saha = None                # öbür araçlar, kutular, düello, cepteki STOP (saha.py); build_app takar
        self.sonar_gorus = self.operasyon = self.murettebat = None      # sonar görüşü, görevler, ikinci telefon (../operasyon.md); build_app takar
        self.nesne = self.on_goz = None  # kameradan nesne tanıma ve canlı görünce hız tavanı (nesne.py, on_goz.py); build_app takar
        self.erisim = None              # yavaş tepki, anahtarla ve başla sürüş, sesli komut, rutinler (erisim.py); build_app takar
        self.dinamik = None             # viraj sınırı ve arkadaşları (dinamik.py); build_app takar
        self.surus = None               # sürüş özeti (surus_ozet.SurusOzet); build_app takar
        self.carpma = self.defter = None  # çarpma sonrası kontrol, hayat defteri; build_app takar
        self.olcumler = None            # sürüş kaydı, zemin ölçümü, pil karnesi (olcumler.py); build_app takar
        self.gizlilik = None            # gizlilik.Gizlilik: kameraların önündeki perde; build_app takar, kamera yoksa None
        self.cekim = None               # az önceki an, zaman atlama, yol videosu ve öbür çekimler (cekim_bag.py); build_app takar

    # Girişler
    def command(self, source, t, s, boost, kim=None):
        """kim: komutu veren ekran (websocket); hız sabitlemenin sahibi onunla tanınır."""
        if self.isaret:
            self.isaret.komut_geldi(source)              # sürücünün her komutu takibi bitirir
        if self.geri_iz:
            self.geri_iz.komut_geldi(source)
        if self.cekim and self.cekim.hareket:
            self.cekim.hareket.komut_geldi(source)
        t = clamp(t)
        if self.isaret:
            self.isaret.ek.komut(time.monotonic(), source, t)      # kalkış ışığı: gazın geldiği an (yalnız ölçer)
        if source == "pad" and self.yetki:
            self.yetki.kol_aldi()
        if abs(t) <= 0.3:
            self.notr.add(source)
        elif source not in self.notr:   # kumanda basılı gazla bağlandı (ya da kopup döndü): önce bıraksın
            self.birak = True
            self.notr.add(source)
        self.konfor.girdi(kim or source, t, clamp(s))
        self.source = source
        if abs(clamp(t)) > 0.02:
            self.yumusak = 0.0
        if source == "ws":
            self.last_ws = time.monotonic()
        else:
            self.kol_t = time.monotonic()
        if self.koruma:
            self.koruma.komut(source)
        self.inp = {"t": t, "s": clamp(s), "boost": bool(boost)}
        self.apply()

    def bosta(self, source):
        """Kumandadan nötr geldi ama aracı başka kaynak (ya da hiç kimse) sürüyor: gazı bırakık olduğu bilinir."""
        self.notr.add(source)

    def release(self, reason, yumusak=False):
        """Sürücü gitti. yumusak: direksiyonu olduğu gibi tutup hafif frenle dur (misafir süresi, kopma, geri alma)."""
        if abs(self.out_t) > 0.02:
            log.warning("durdu: %s", reason)
        self.birakan = reason           # dörtlü yalnız kopmada yanar (dortlu.py)
        self.yumusak = time.monotonic() + 4.0 if yumusak else 0.0
        self.inp = {"t": 0.0, "s": self.inp["s"] if yumusak else 0.0, "boost": False}
        self.notr.discard(self.source)
        self.source = None
        self.konfor.koptu()
        self.apply()

    def yok(self, tur, d=None):
        """İstek bu araçta olmayan bir özelliğinse ekranda gösterilecek cümle, yoksa None (ozellik.ISTEK)."""
        return ozellik.ret(self.oz, tur, d)

    def toggle(self, what):
        if self.yok(what):
            return self.apply()
        if what == "head":
            self.konfor.far_elle()
            self.head = not self.head
        elif what == "cruise":
            self.konfor.sabitle(None, "pad")
        elif what == "lock":
            return self.set_lock(not self.locked)
        elif what == "assist":
            if self.sonar_gorus and self.sonar_gorus.acik:
                self.notice = ("Sonar görüşünde asistan açık kalır", time.monotonic())
            else:
                self.assist = not self.assist
        elif what == "sound" and self.ops["ses"]:
            self.sound.on = not self.sound.on
        elif what == "park":
            self.park, self._park_auto = not self.park, False
            log.info("Park modu %s", "açık" if self.park else "kapalı")
        elif what == "service":
            self.service, self.birak = not self.service, True
            log.warning("Bakım modu %s", "AÇIK: gaz kilitli" if self.service else "kapalı")
        elif what == "power":
            return self.power_press()
        elif what == "chargeFlap":
            return self.set_flap(not self.flap)
        self.apply()

    def set_lock(self, on):
        """STOP (on=True) ve kilidi açma. Değer açıkça verilir: yinelenen ya da geç gelen STOP kilidi AÇMAZ. Gücü değiştirmez."""
        if not on and self.zones and self.zones.board is not None and not self.zones.board.acil_ac():
            self.notice = ("Acil durdurma düğmesini bırak, sonra yeniden aç", time.monotonic())
            return self.apply()
        if bool(on) != self.locked:
            self.locked = bool(on)
            if not self.locked:
                self.show.wake()
                if self.zones:
                    self.zones.direksiyon_sil()              # kilidi açmak, sürücünün "gördüm" demesidir
            log.warning("Araç %s", "KİLİTLİ" if self.locked else "kilidi açık")
        self.apply()

    def set_power(self, on):
        """Başlat (True) / Kapat (False). İstenen durumdaysa bir şey yapmaz; STOP kilidine dokunmaz."""
        if bool(on) != (self.power.state in ("on", "boot")):
            if self.power.state == "stopping" and not on:
                return self.power.state
            return self.power_press()
        if not on and self.power.state == "boot":
            return self.power_press()
        return self.power.state

    def power_press(self, now=None):
        """Başlat / Durdur: panel düğmesi, oyun kolu (Start) ve burun kaputundaki ana düğme aynı durumu yönetir."""
        now = time.monotonic() if now is None else now
        st = self.power.press(now, self.v)
        if st == "on":
            self._woke()
            self.armed_at = max(self.armed_at, now + 0.3)
        log.warning("Güç: %s", PowerState.TEXT[st])
        self.apply()
        return st

    def _woke(self):
        if not self.power.woke:
            self.power.woke = True
            self.show.wake()

    def set_flap(self, open_):
        """Şarj kapağı servosu. Fiş takılıyken kapanmaz (kapak fişe çarpar). Servo yoksa kapak elle açılır."""
        if not self.ops["sarj_kapak_servo"]:
            return False
        if not open_ and self.charge and self.charge["plugged"]:
            self.notice = ("Fiş takılıyken şarj kapağı kapanmaz", time.monotonic())
            return False
        self.flap = bool(open_)
        return True

    def set_charge_limit(self, pct):
        return bool(self.zones) and self.zones.charge_mon.set_limit(pct)

    def set_mode(self, delta=0, index=None):
        if self.yok("mode"):
            return
        n = len(self.cfg["modes"])
        self.mode_i = max(0, min(n - 1, index if index is not None else self.mode_i + delta))
        log.info("mod: %s", self.cfg["modes"][self.mode_i]["name"])

    # Çıkış
    def _limit(self, boost):
        cfg = self.cfg
        limit = cfg["modes"][self.mode_i]["limit"] + (cfg["boost_extra"] if boost else 0.0)
        if self._garaj_nedeni():
            limit = min(limit, cfg["modes"][0]["limit"])
        if self.isaret:
            limit = self.isaret.limit(limit)
        if self.cekim:
            limit = self.cekim.limit(limit)                  # ışıkla yazı ve altı bakış: yalnız düşürür
        if self.ilk or self.algisiz:
            limit = min(limit, self._ilk_tavan("ileri"))
        if self.tavan is not None:
            limit = min(limit, self.tavan)
        return min(limit, 1.0)

    def _yumusak_limit(self, limit, now):
        """Sürerken mod yükselir ya da turbo gelirse tavan bir anda değil, sn'de GECIS_IVME kadar açılır. Yalnız geciktirir; düşüş hemen geçerlidir."""
        dt, self._izin_t = min(0.1, max(0.0, now - self._izin_t)), now
        if limit > self._izin and self.out_t > 0:
            limit = min(limit, self._izin + karakter.GECIS_IVME / self.cfg["geometry"]["v_full_mps"] * dt)
        self._izin = limit
        return limit

    def _kit_adim(self):
        """Takılı kit. Ayarda elle yazılıysa o geçerlidir (pedlere anahtar takılmamış araçta pedler hep "yok" okur).
        Ayar "oto" ise arka kartın okuduğu geçerlidir; kart susarsa ya da okuma yoksa "yok": sensörler ölçer, paneli engel görür."""
        self.kit_okunan = self.zones.kit_okunan() if self.zones is not None else None
        if self.cfg["kit"] == KIT_OTO:
            yeni = self.kit_okunan or "yok"
            # Giderken gelen bir okuma (gevşek mıknatıs) sensörleri kör etmesin: yön kapatan kit ancak dururken geçerli olur
            if yeni != self.kit and (abs(self.v) < 0.05 or not KIT_KAPALI[yeni]):
                log.info("Takılı kit: %s", KITLER[yeni])
                self.kit = yeni
                self.sonar.kit_ayarla(KIT_KAPALI[yeni])
        self.kit_uyusmaz = self.kit_okunan not in (None, "yok", self.kit)

    def gaz_tavani(self):
        """Algısı eksik araçta gazın üst sınırı (%), ekranda bir kez yazılır; yoksa None."""
        return {"ileri": round(100 * self._ilk_tavan("ileri")), "geri": round(100 * self._ilk_tavan("geri"))} if self.algisiz else None

    def _ilk_tavan(self, yon):
        return clamp(self.cfg["ilk_deneme"].get(yon, 0.12), 0.0, ILK_TAVAN)

    def _garaj_nedeni(self):
        """Gazı Garaj sınırında tutan neden (metin) ya da None. Sensör körlüğü ayrıca uygulanır (blind)."""
        if self.battery.state == "cutoff":
            return "pil çok düşük"
        if self.olculmemis:
            return "hız ve fren ölçülmedi"
        if self.battery.state == "unknown" and not self.battery.sim and self.cfg["drive"] == "car":
            return "pil ölçülmüyor"
        if self.pi_sicak:
            return "Pi çok sıcak"
        if self.kayip.kopuk:
            return "teker hızı ölçülmüyor"
        if self.sonar_gorus and self.sonar_gorus.acik:
            return "sonar görüşü açık"
        return None

    def engel_nedeni(self, now, kurulum=True):
        """Gaz neden gitmez: ilk geçerli neden, yoksa None. Direksiyon yalnız kilitli / kapalı / arızalıyken ortalanır.
        kurulum=False: sihirbazın kendi denemesi sorar; öbür bütün nedenler onun için de geçerlidir."""
        if self.ariza:
            return "donanım açılmadı: " + self.ariza
        if self.surussuz:
            return "bu araçta sürüş yok"
        if self.locked:
            return "kilitli"
        if not self.power.drive_ok:
            return "araç kapalı"
        if self.battery.stop:
            return "pil bitti, şarj et"
        if self.isi_kilit:
            return "pil çok sıcak"
        if self.nobet and self.nobet.acik:
            return "nöbet açık"
        if self.zone_hold:
            return self.zone_hold[0]
        if self.sensorsuz:
            return "park sensörleri ölçmüyor"
        if self.service:
            return "bakım modu açık"
        if self.koruma and self.koruma.kilitler:             # güncelleme kuruluyor ya da yeni sürüm sınanıyor
            return next(iter(self.koruma.kilitler.values()))
        if self.kapaniyor:
            return "sunucu kapanıyor"
        if kurulum and self.kurulum and (m := self.kurulum.engel()):
            return m
        if not self.hazir(now):
            return "motor sürücüsü hazırlanıyor"
        return None

    def hazir(self, now):
        """ESC'nin nötr beklemesi bitti mi: hem buradaki süre hem kartın kendi beklemesi (ESC açılınca 3 sn, kart basılı gazla bitirmez)."""
        return now >= self.armed_at and not (self.zones and self.zones.board is not None and self.zones.board.gaz_kapali())

    @property
    def asistan_durum(self):
        """kapali | yok (gidiş yönünde hiçbir sensör ölçmüyor) | eksik (bir bölümü ölçmüyor) | acik"""
        if not self.assist:
            return "kapali"
        if not self.sonar.available:
            return "yok"
        yon = "front" if self._direction(self.inp["t"]) > 0 else "rear"
        n = sum(1 for u in self.sonar.units.values() if u["g"] == yon)
        return "yok" if len(self.blind) >= n else "eksik" if self.blind else "acik"

    def _direction(self, t):
        return 1 if self.v > 0.05 else -1 if self.v < -0.05 else (-1 if t < 0 else 1)

    def _bakim_cikis(self):
        """Bakım modu: gaz çıkışı her durumda tam nötr. Direksiyon sürücüden ya da sınamadan; STOP ve kapalı araçta o da ortada."""
        serbest = self.power.drive_ok and not self.locked and not self.ariza
        s = expo(self.inp["s"], self.cfg["steer_expo"]) if serbest else 0.0
        if self.bakim and serbest:
            s = self.bakim.direksiyon(s)
        self.out_t, self.out_s, self._rev_wait = 0.0, s, 0.0
        self.drive.set(0.0, s)
        self.sound.set(0.0, False)

    def _kurulum_cikis(self, now):
        """Kurulumu bitmemiş araç: çıkışa yalnız sihirbazın basılı tutulan denemesi yazar, gaz ilk deneme tavanını geçmez."""
        t, s = self.kurulum.cikis(self, now)
        tavan = min(kurulum.GAZ, self._ilk_tavan("ileri"), self.akim.tavan)
        if self.koruma:
            tavan = min(tavan, self.koruma.sinir(tavan))
        self.out_t, self.out_s, self._rev_wait, self.yumusak = clamp(t, 0.0, tavan), clamp(s), 0.0, 0.0
        self.drive.set(self.out_t, self.out_s)
        self.sound.set(0.0, False)

    def apply(self):
        now, cfg, pa = time.monotonic(), self.cfg, self.pa
        t, s, boost = self.inp["t"], self.inp["s"], self.inp["boost"]
        self.engel = self.engel_nedeni(now)
        if self.kurulum and (self.kapaniyor or self.service or self.nobet and self.nobet.acik):
            self.kurulum.bitir("engel", now)                 # aşağıda çıkışa hiç uğranmayacak: deneme askıda kalmasın
        if self.kapaniyor:              # hiçbir şey yazılmaz: yazılan her paket kartın DRIVE_EN'ini yeniden açardı
            self.out_t = 0.0
            return
        if self.surussuz:               # sürüş çıkışına hiç uğranmaz
            self.out_t = self.out_s = self._rev_wait = 0.0
            return
        if self.engel:                  # engel kalkınca basılı duran gazla fırlamasın: önce bırakılmalı
            self.birak = True
        elif abs(t) <= BIRAK_ESIK:
            self.birak = False
        if self.nobet and self.nobet.acik:                   # nöbette motor asla dönmez: hiçbir hesap yapılmadan nötr
            self.out_t = self.out_s = self._rev_wait = 0.0
            self.drive.set(0.0, 0.0)
            return self.sound.set(0.0, False)
        if self.service:
            self.konfor.denetle(now)    # aşağıdaki gaz adımına inilmiyor: hız sabitleme burada bırakır
            return self._bakim_cikis()
        if self.kurulum and self.kurulum.eksik():
            self.konfor.denetle(now)
            return self._kurulum_cikis(now)
        if self.locked or not self.power.drive_ok or self.ariza:
            s = 0.0
        if self.engel or self.birak:
            t, boost = 0.0, False
        elif self.source == "pad" and abs(t) > BIRAK_ESIK and 0 < cfg["kol_sessizlik_s"] < now - self.kol_t:
            t, boost = 0.0, False       # kol sustu: kopmuş olabilir; ilk olayda sürer
            self.notice = ("Koldan ses gelmiyor, gaz kesildi", now)
        t, s = self.kumanda.girdi(t, s)                      # hassasiyet eğrisi: komutu yalnız küçültür, fren olduğu gibi geçer
        if self.ilk or self.algisiz or self._garaj_nedeni():
            boost = False
        limit = self._yumusak_limit(self._limit(boost), now)
        direction = self._direction(t)
        rev = cfg["reverse_limit"] if self.tavan is None else min(cfg["reverse_limit"], self.tavan)
        if self.cekim:
            rev = self.cekim.limit(rev)
        if self.ilk or self.algisiz or self.arkasiz:
            rev = min(rev, self._ilk_tavan("geri"))
        if self._garaj_nedeni():
            rev = min(rev, cfg["modes"][0]["limit"])
        if self.park:
            limit, rev = min(limit, cfg["park"]["forward_limit"]), min(rev, cfg["park"]["reverse_limit"])
        if self.blind:                  # gidiş yönündeki sensörler ölçemiyor: asistan kör, en düşük mod sınırına in
            low = cfg["modes"][0]["limit"]
            limit, rev = (min(limit, low), rev) if direction > 0 else (limit, min(rev, low))
        limit, rev = min(limit, self.akim.tavan), min(rev, self.akim.tavan)
        limit, rev = self.dusme.sinir(limit, rev, self)
        if t < 0 and self.esc_fwd and self.v > 0.3:   # ileri giderken eksi gaz frendir: geri vites tavanı freni zayıflatmasın
            rev = cfg["reverse_limit"]
        if self.koruma:                 # yalnız burada: asistana (tick) kısılmamış sınır gider, yoksa hızlı araçta geç frenlerdi
            limit = min(limit, self.koruma.sinir(limit))
            if not (self.esc_fwd and self.v > 0.05):                 # ileri giderken eksi gaz frendir: fren gücü kısılmaz
                rev = min(rev, self.koruma.sinir(rev))
        if self.on_goz:                 # canlı görünce hız tavanı: yalnız ileri gazı indirir; koruma gibi asistana söylenmez
            limit = min(limit, self.on_goz.sinir(limit, now))
        out = t * limit if t > 0 else t * rev
        out, t, boost = self.konfor.gaz(out, t, boost, limit, now)      # hız sabitleme; asistan aşağıda, her zaman üstün
        out, s = self.karakter.surus(out, t, s, limit if t > 0 else rev, now, self)

        if self.assist and pa.stage != "off":
            vf = cfg["geometry"]["v_full_mps"]
            if direction > 0 and out > 0:
                out = min(out, pa.cap, pa.v_safe / vf)
            if direction < 0 and out < 0:
                out = max(out, -pa.cap, -pa.v_safe_rev / vf)
            if pa.brake > 0.02:
                # İleri giderken: ESC freni (eksi sinyal). Geri giderken: yalnız gaz kesilir.
                out = min(out, -pa.brake) if direction > 0 and self.esc_fwd else (min(out, 0.0) if direction < 0 else out)
        if self.power.state == "stopping":   # hareket hâlinde Durdur: önce aracı durdur (ileri: ESC freni, geri: gaz kesik)
            out = -0.5 if self.v > 0.05 and self.esc_fwd else 0.0
        elif self.locked and self.v > 0.3 and self.esc_fwd and not self.ariza and "esc_brake_mps2" not in self.olculmemis:
            out = -0.5                       # STOP: fren (ESC'nin "ileri / fren / geri" kipinde olduğu fren ölçümüyle görülmüş olmalı)
        elif self.yumusak:
            if abs(self.v) < 0.05 or now > self.yumusak:
                self.yumusak, self.inp["s"] = 0.0, 0.0
            fren = self.v > 0.05 and self.esc_fwd and not self.ariza and "esc_brake_mps2" not in self.olculmemis
            out = min(out, -0.25) if fren else min(out, 0.0) if self.esc_fwd and "esc_brake_mps2" not in self.olculmemis else 0.0
        out = self.dusme.uygula(out, self, now)       # kenar: asistandan ve duruşlardan sonra, yalnız azaltır

        out = self.yardim.gaz(out, self)
        if self.algisiz:
            # Son söz: hız ölçülmeden eksi gazın fren mi geri vites mi olduğu bilinemez, o da tavanda kalır. Yalnız ön sensörün
            # gördüğü engele karşı asistan freni kısılmaz (ön sensör yoksa pa.brake hep sıfırdır).
            fren = pa.brake if self.assist and direction > 0 and self.esc_fwd else 0.0
            out = clamp(out, -max(fren, self._ilk_tavan("geri")), self._ilk_tavan("ileri"))
        # ESC sırası: ileri → (eksi = fren) → dur → 0,15 sn nötr → eksi = geri vites
        # Seyrek teker darbesi hızı bir an sıfır okutabilir: o arada nötr gören ESC, asistanın ya da duruşun geç gelen "fren"ini
        # geri vites sayar ve araç geri kaçar. Bu yüzden yavaş araçta nötrden sonra yeniden fren istenmez.
        if out > 0.02 or self.v > DARBE_YAVAS_MPS:
            self._notr_t = 0.0
        elif out >= -0.02 and self.v < 0.1:
            self._notr_t = self._notr_t or now
        elif out < -0.02 and self.esc_fwd and self._notr_t and now - self._notr_t > 0.05 and self.v >= 0.03:
            out = 0.0
        if out > 0.02:
            self.esc_fwd, self._rev_wait = True, 0.0
        elif out < -0.02 and self.esc_fwd and abs(self.v) < 0.03 and pa.brake <= 0.02:
            self._rev_wait = self._rev_wait or now
            if now - self._rev_wait > 0.15:
                self.esc_fwd, self._rev_wait = False, 0.0
            else:
                out = 0.0
        elif out >= -0.02:
            self._rev_wait = 0.0
        if (out < -0.02 and self.esc_fwd) or pa.brake > 0.05:
            self._brake_until = now + 0.35

        if self.koruma:
            if out > 0 or out < 0 and not (self.esc_fwd and self.v > 0.05):      # fren (ileri giderken eksi) yavaşlatılmaz
                out = self.koruma.gaz(out)
            s = self.koruma.dir(s)
        steer = expo(s, cfg["steer_expo"]) * self.dir_oran(out)
        steer = self.yardim.direksiyon(steer)
        self.out_t, self.out_s = out, steer
        if self.zones and self.zones.board is not None:
            self.zones.board.fren = out < -0.02 and self.esc_fwd and self.v > 0.05       # direksiyon arızasında kart yalnız bunu geçirir
        self.drive.set(out, steer)
        self.sound.set(min(1.0, abs(self.v) / (cfg["geometry"]["v_full_mps"] * 0.85)), boost and out > 0.05)

    def dir_oran(self, gaz=None):
        """Hızlanınca direksiyonu kısan çarpan (1 = tam açı). Gaz komutu ile ölçülen hızın tam hıza oranından büyük olana bakar:
        gaz bırakılıp araç hâlâ hızlı giderken direksiyon tam açılmaz. Yalnız gaza bakan eski hâlinden hiçbir zaman büyük değildir."""
        cfg, k = self.cfg, abs(self.out_t if gaz is None else gaz)
        if cfg.get("steer_speed_kaynak", "hiz") != "gaz":
            k = max(k, min(1.0, abs(self.v) / cfg["geometry"]["v_full_mps"]))
        return 1 - cfg["steer_speed_reduction"] * k

    def _model_speed(self, dt, v):
        """Hız sensörü yok: ESC çıkışından hız tahmini (3D simülasyondaki fizikle aynı). Dönüş: dt sonraki hız."""
        out, vf = self.out_t, self.cfg["geometry"]["v_full_mps"]
        if out > 0.02:
            v += max(-3.5, min(4.5, (out * vf - v) / 0.45)) * dt
        elif out < -0.02 and self.esc_fwd:
            v = max(0.0, v + out * self.cfg["assist"]["esc_brake_mps2"] * dt) if v > 0 else v
        elif out < -0.02:
            v += max(-4.5, min(3.5, (out * vf - v) / 0.45)) * dt
        else:
            dv = (0.6 + 0.35 * abs(v)) * dt
            v = 0.0 if abs(v) <= dv else v - math.copysign(dv, v)
        return v

    def tick(self, dt):
        cfg = self.cfg
        self.v = self._model_speed(dt, self.v)
        # Hall sensörü varsa gerçek hız: model yalnız yönü ve sensör kopunca yedeği verir
        if self.esp:
            self.esp.darbe_s = DARBE_GAZ_S if self.out_t > 0.02 or self.out_t < -0.02 and not self.esc_fwd else DARBE_S
        ws = self.esp.wheel_speed() if self.esp and not self.esp.sim else None
        if ws is None:
            self.kayip.teker_yok()
        guvenilir = ws is not None and self.kayip.teker(dt, ws, (getattr(self.esp, "d", None) or {}).get("odo"), lambda v: self._model_speed(dt, v), self.out_t, not self.esc_fwd)
        if ws is not None and not guvenilir:                 # gaz var, darbe yok: sıfır okumak yerine gazdan kestirilen hız
            self.v, self.speed_src = self.kayip.v, "model"
        elif ws is not None:
            self.v = ws if (self.esc_fwd or ws < 0.03) else -ws
            self.speed_src = "wheel"
        else:
            self.speed_src = "sim" if self.esp and self.esp.sim and self.esp.teker_var else "model"
        if self.esp and self.esp.sim:
            self.esp.sim_step(self.v, self.out_s * math.radians(cfg["geometry"]["max_steer_deg"]),
                              cfg["geometry"]["wheelbase_m"], dt)
        self.battery.load = abs(self.out_t)
        # Park: geri vites girince kendiliğinden aç, 1 m'den hızlı ileri gidince kapat
        pk = cfg["park"]
        if pk["auto"] and self.oz["park_modu"]["acik"] and not self.esc_fwd and not self.park:
            self.park, self._park_auto = True, True
        elif self._park_auto and self.esc_fwd and self.v > 0.4:
            self.park, self._park_auto = False, False
        now = time.monotonic()
        ev = self.power.tick(now, self.v, self.inp["t"])
        if ev in ("wake", "on"):
            self._woke()
        if ev == "on":
            self.armed_at = max(self.armed_at, now + 0.3)
        direction = self._direction(self.inp["t"])
        self.sonar.direction = direction
        if self.sonar.sim:
            self.sonar.sim_step(self.v, dt)
        self._kit_adim()
        self.sonar.update()
        self.dusme.adim(now, self)
        # Sensörsüz sürüş yalnız ilk deneme kipinde; asistanı panelden kapatmak bu kilidi açmaz
        self.sensorsuz = self.zones is not None and not self.ilk and self.sonar.hic_yok()
        on = self.assist and self.sonar.available
        self.blind = self.sonar.unknown("front" if direction > 0 else "rear") if on else []
        if self.asistan_durum == "yok":      # hiçbir şey ölçülmüyor: "yol açık" gibi görünme (hız sınırı blind'dan gelir)
            on = False
        if self.kayip.kor(dt, direction, self.assist and self.asistan_durum == "yok", abs(self.v) > 0.05 or abs(self.out_t) > 0.02):
            self.yumusak, self.birak = now + 4.0, True       # dur; gaz bırakılıp yeniden basılınca Garaj sınırında (blind) sürülür
            self.notice = ("Mesafe sensörleri sustu, araç durdu. Gazı bırakıp yeniden basarsan yavaş gider", now)
        delta = self.out_s * math.radians(cfg["geometry"]["max_steer_deg"])
        # Asistanın karşılaştırdığı sınır geçerli olandır (park, geri vites, Garaj): gaz tavanı oradan aşağı iner
        limit = self._limit(self.inp["boost"]) if direction > 0 else min(cfg["reverse_limit"], 1.0 if self.tavan is None else self.tavan)
        if direction < 0 and (self.algisiz or self.arkasiz):
            limit = min(limit, self._ilk_tavan("geri"))
        if self.park:
            limit = min(limit, cfg["park"]["forward_limit" if direction > 0 else "reverse_limit"])
        if self.blind:
            limit = min(limit, cfg["modes"][0]["limit"])
        self.karakter.adim(now, dt, self)
        limit = self.karakter.sinir(limit)
        prev = self.pa.stage
        self.pa.haric = self.garaj.fren_haric(now) if self.garaj else None
        stage = self.pa.step(dt, list(self.sonar.units.values()), self.v, delta, direction, limit, on)
        if stage != prev and stage not in ("off", "warn") and prev not in ("warn",):
            log.info("asistan: %s (yolda engel %s, hız %.2f m/sn)", stage,
                     "yok" if self.pa.d is None else f"{self.pa.d:.2f} m", self.v)
        if stage != self._shown and now - self._shown_at > 0.3:   # ekranda titreşmesin
            self._shown, self._shown_at = stage, now
        self._isi()
        if self.olcucu:
            self.olcucu.tick(now, self)
        self.sound.beep = self._beep() if self.park and cfg["park"]["beep"] else None
        self.yardim.adim(now, dt, self)

    def _isi(self):
        """Pil ve Pi sıcaklığı: pil 60 °C'de sürüş kilidi (55'te açılır), Pi 85 °C'de Garaj sınırı (75'te kalkar)."""
        ina, now, once = self.battery.ina, time.monotonic(), self.akim.kisik
        self.akim.tick(now, self.battery.a_ham, self.out_t)
        if self.akim.kisik and not once:
            self.notice = ("Akım yüksek: güç kartı ısınmasın diye gaz kısıldı", now)
        t = ina.batt_temp() if hasattr(ina, "batt_temp") and not self.battery.sim else None
        dur = self.cfg["battery_temp_stop_c"]
        if t is not None:
            self.isi_kilit = t >= (dur - 5.0 if self.isi_kilit else dur)
        t = cpu_temp()
        if t is not None:
            self.pi_sicak = t >= (75.0 if self.pi_sicak else 85.0)

    def kodlar(self):
        """Pi'nin kendi bulduğu arıza kodları; bölge kartlarınınkilerin yanına eklenir."""
        t, b = cpu_temp(), self.battery
        out = ["P-011"] if b.state == "cutoff" or b.stop else ["P-010"] if b.state == "low" else []
        out += self.kayip.kodlar()
        if self.akim.kisik:
            out.append("P-021")
        if self.isi_kilit:
            out.append("P-013")
        if t is not None and t > 80:
            out.append("P-041")
        if b.state == "unknown" and not b.sim and not self.ilk and b.takili:
            out.append("U-011")
        return out + self.dusme.kodlar(time.monotonic()) + (self.kamera_temiz.kodlar() if self.kamera_temiz else [])

    def eksikler(self):
        """Araçta olmayan ya da ölçülmeyen şeyler, sade cümlelerle (panel → Tanılama, --check)."""
        out, z = [], self.zones
        if self.ariza:
            out.append("Donanım açılmadı: " + self.ariza)
        if self.surussuz:                                    # yalnız kamera: aşağıdakilerin hiçbiri bu araçta yok
            return out
        if self.kurulum and self.kurulum.eksik():
            out.append("Araç kurulumu bitmedi: Bakım ekranından sürdür")
        if self.algisiz or self.arkasiz:
            on, geri = self.sonar.var("front"), round(100 * self._ilk_tavan("geri"))
            if not on:
                out.append("Ön mesafe sensörü yok: araç engeli görmez, durdurmak sana kalır")
            if self.arkasiz:
                out.append("Arka mesafe sensörü yok: geri giderken araç engeli görmez")
            out.append(f"Gaz düşük tutuluyor: ileride en çok %{round(100 * self._ilk_tavan('ileri'))}, geride %{geri}" if self.algisiz
                       else f"Geri giderken gaz düşük tutuluyor: en çok %{geri}")
        if z:
            yok = [ZONE_NAMES[k] for k in ZONE_IDS if k not in z.beklenen and k in self.cfg["donanim"]["kartlar"]]
            if yok:
                out.append(" ve ".join([yok[0]] + [y.lower() for y in yok[1:]]) + " kart takılı değil: o bölümün ışığı ve sensörü yok")
        n = {}
        for u in self.sonar.units.values():
            if u["st"] in ("absent", "fault", "lost"):
                n[u["g"]] = n.get(u["g"], 0) + 1
        if self.sonar.kapali:
            out.append(f"{KITLER[self.kit]} takılı: " + ("ön ve arka" if len(self.sonar.kapali) > 1 else "arka") + " park sensörleri panelin arkasında")
        if self.kit_uyusmaz:
            out.append(f"Araç {KITLER[self.kit_okunan]} görüyor ama ayarda “{KITLER[self.kit]}” yazıyor: ayardaki geçerli")
        if n and self.sonar.hic_yok():
            out.append("Park sensörleri ölçmüyor: araç engeli görmez, durdurmak sana kalır")
        elif n:
            out.append(f"{sum(n.values())} park sensörü ölçmüyor")
        if self.battery.state == "unknown" and not self.battery.sim:
            out.append("Pil ölçülmüyor: denge fişine hücre alarmı tak")
        if self.battery.a_ham is None and not self.battery.sim and self.cfg["drive"] == "car":
            out.append("Akım ölçülmüyor: aşırı akımda gaz kendiliğinden kısılmaz")
        if not self.cfg["donanim"]["teker_hizi"] or self.esp and not self.esp.sim and self.esp.wheel_speed() is None:
            out.append("Teker hızı ölçülmüyor: gösterilen hız tahmindir")
        if z and z.board is not None and z.board.esc() == ED_OKUNMUYOR:
            out.append("Motor sürücüsünün açık olduğu okunmuyor: düğmesine elle bas")
        if self.koruma and (m := self.koruma.eksik()):
            out.append(m)
        if self.koruma and (m := self.koruma.direksiyon_eksik()):
            out.append(m)
        if self.olculmemis:
            out.append("Ölçülmedi: " + ", ".join(OLCUM[a][4] for a in self.olculmemis) + ". Gaz %15'i geçmez")
        return out

    def clearance(self, group):
        """O yöne bakan sensörlerin en yakın ölçümünden gövdeye kalan mesafe (m): ön → burun ucu, arka → yüzgeç uçları,
        yan → gövde kenarı. Ölçüm yoksa None. "Çok yakın" (mesafe verilemedi) 0 sayılır."""
        g, best = self.cfg["geometry"], None
        for u in self.sonar.units.values():
            if u["g"] != group or u["st"] not in ("ok", "near"):
                continue
            d = u["d"] if u["st"] == "ok" else 0.0
            over = (g["front_m"] - u["f"] if group == "front" else g["rear_m"] + u["f"] if group == "rear"
                    else max(0.0, g.get("body_half_m", 0.163) - abs(u["r"])))
            c = max(0.0, d - over)
            best = c if best is None else min(best, c)
        return best

    def rear_dist(self):
        """Arka park sensörlerinin en yakın ölçümünden yüzgeç uçlarına kalan mesafe (m)."""
        return self.clearance("rear")

    def park_dist(self):
        """Park bipinin baktığı mesafe: gidiş yönündeki tampon (dururken ve geri giderken arka, ileri giderken ön) ile
        iki yanın en yakını. Yan sensörlerde eşikler yarı mesafededir (araç yana gitmez): ölçüm iki katı sayılır."""
        ds = [self.clearance("front" if self.esc_fwd and self.v > 0.05 else "rear")]
        ds += [None if (c := self.clearance(side)) is None else 2 * c for side in ("left", "right")]
        ds = [d for d in ds if d is not None]
        return min(ds) if ds else None

    def _beep(self):
        d = self.park_dist()
        d = None if d is None else d - self.karakter.pay      # kaygan zeminde bip erken başlar
        if d is None or d > 0.5:
            return None
        return 0 if d < 0.1 else 0.12 + (d - 0.1) * 1.2      # 50 cm: 0,6 sn aralık; 10 cm: sürekli ton

    def update_lights(self, now):
        cfg = self.cfg
        p = {
            "v": self.v, "t": self.out_t, "s": self.out_s, "boost": self.inp["boost"], "head": self.head,
            "locked": self.locked or self.power.dark, "stage": self._shown, "battery": self.battery.state, "park": self.park,
            "brake": now < self._brake_until, "rear_dist": self.park_dist() if self.park else None,
            "beep": self._beep() if self.park else None,
            "vmax": cfg["geometry"]["v_full_mps"] * cfg["modes"][self.mode_i]["limit"],
            "dortlu": bool(self.yardim.dortlu.neden),
        }
        p.update(self.konfor.isik(now))         # dönüş sinyali ve karşılama ışığı
        out = self.show.frame(now, p)
        if self.isik_merkez:
            out = self.isik_merkez.isik(out, self.show, p, now)  # durum ışıkları: fren, sinyal ve dörtlünün altında
        if self.isaret:
            out = self.isaret.ek.isik(out, self.show, p, now)    # kalkış ışığı: yalnız ön bant, uyarıların altında
        if self.cekim:
            out = self.cekim.isik(out, self.show, p, now)    # ışıkla yazı: yan ışıklar, uyarıların altında
        if self.koruma:
            out = self.koruma.isik(out, self.show.px, now, self.show.user["power"])
        if self.nobet:
            out = self.nobet.isik(out, self.show.px)         # nöbette yalnız kamera ışığı yanar
        if self.gizlilik:
            out = self.gizlilik.isik(out, self.show.px, bool(self.cekim and self.cekim.video.acik))
        if getattr(self.lights, "sade", None):               # tek kartlı araç: şerit yok, lamba başına düzey
            uyari = self.koruma.unutma.isik(now) if self.koruma else None
            self.lights.isik(isik_sade.duzeyler(now, p, self.show, bool(self.nobet and self.nobet.acik), uyari))
        data = self.show.encode(out)            # akım tahmini sim ve GPIO modunda da ekrana gitsin
        if isinstance(self.lights, (LedStrip, ZoneLink)):
            self.lights.show(data)
        elif isinstance(self.lights, GpioLights):
            self.lights.show_levels(self.show.level)

    def update_zones(self, now):
        """Bölge kartları: girişlerinden gelen olaylar, sürüş kilidi, eklenti servoları, teşhis ekranı."""
        z, cfg = self.zones, self.cfg
        for ev in z.pop_events():
            if ev["input"] == "master" and ev["value"] == 2 and self.locked and self.yetki:   # kilitliyken 2 sn: eşleştirme kodu
                self.yetki.kod_ac()
            elif ev["input"] == "master" and ev["value"] == 2 and not self.locked:   # ana anahtar düğmesi 2 sn: aracı kilitle
                self.toggle("lock")                                              # (kilidi açmak ve servis modu panelden)
            elif ev["input"] == "master" and ev["value"] == 1 and not self.locked:  # kısa basış: Başlat / Durdur
                self.power_press(now)
            elif ev["input"] == "estop":
                self.locked = True
        z.kodlar = self.kodlar()
        if z.board is not None:                              # ESC açılsın mı: kilitli, kapalı ya da pili bitmiş araçta açılmaz
            z.board.arac_kapali = self.locked or not self.power.drive_ok
            z.board.esc_ac = (cfg["esc_ac"] == "role" and self.power.drive_ok and not self.locked and not self.service
                              and not self.battery.stop and not self.ariza and not (self.nobet and self.nobet.acik))
        if z.acil_bak():
            self.set_lock(True)
        if z.direksiyon_bak():                               # STOP'un aynısı: gaz kesilir, ileri gidiyorsa frenler. Kart gazı zaten nötre aldı
            self.set_lock(True)
        hold = z.drive_lock()
        if hold != self.zone_hold:
            if hold:
                log.warning("Sürüş kilitli: %s", ", ".join(hold))
            self.zone_hold = hold
        en = z.drive_enabled()
        if en and not self._drive_en:                                    # servo kartı çıkışları yeni açıldı: ESC yeniden nötrde beklesin
            self.armed_at = max(self.armed_at, now + ARM_SECONDS)
        self._drive_en = en
        off = not self.power.drive_ok
        z.set_state(armed=now >= self.armed_at and not off, locked=self.locked or off, park=self.park, service=self.service, mode=self.mode_i)
        # Şarj: evre INA226'dan; fiş takılınca kapak açık kalır. Benzetimde fiş durumu bataryaya da yansır.
        z.feed_power(self.battery.v, self.battery.a)
        self.charge = z.charge()
        plugged = bool(self.charge and self.charge["plugged"])
        self.battery.sim_charge = plugged
        if plugged and self.ops["sarj_kapak_servo"]:
            self.flap = True
        z.servo("charge_flap", 1.0 if self.flap else 0.0)
        # Pi 70 °C'yi geçerse kartlardan fanları tam güce almaları istenir (65 °C'de bırakılır)
        t_pi = cpu_temp()
        if t_pi is not None:
            z.fan_boost = t_pi > (65.0 if z.fan_boost else 70.0)
        # Eklentiler (eklentiler.md A1–A3; 3d.html mechAuto ile aynı kurallar). Opsiyonu kapalı servoya ZoneLink komut yollamaz.
        v = abs(self.v)
        z.servo("fin", v / cfg["geometry"]["v_full_mps"])
        z.servo("shield", 1.0 if self.park or self.locked or off else 0.0)
        if self.ops["hava_freni"]:
            self._airbrake = airbrake_rule(self._airbrake, self.inp["t"], self.pa.stage, self.v, cfg["airbrake"])
            z.servo("airbrake", 1.0 if self._airbrake else 0.0)
        if self.bakim:
            self.bakim.servolar(z, now)
        if now - self._disp_at >= 0.5:
            self._disp_at = now
            b = self.battery.summary()
            volt = "--,- V" if b.get("v") is None else f"{b['v']:.1f} V".replace(".", ",")
            pct = "" if b.get("pct") is None else f"  %{b['pct']}"
            dtcs = z.dtc_list()
            hold = [self.engel] if self.engel and not self.locked and not off and now >= self.armed_at else hold
            state = ("BAKIM MODU" if self.service else "KİLİTLİ" if self.locked else "KAPALI" if off
                     else "SÜRÜŞ KİLİTLİ" if hold else "İLK DENEME" if self.ilk else "PARK" if self.park
                     else cfg["modes"][self.mode_i]["name"].upper())
            z.display((self.yetki and self.yetki.ekran()) or (self.isik_merkez and self.isik_merkez.ekran(now)) or [f"{volt}{pct}", state, hold[0].upper() if hold else f"{abs(self.v) * 3.6:.1f} km/sa".replace(".", ","),
                       f"{dtcs[0]['code']} {dtcs[0]['text']}" if dtcs else "KOD YOK"])

    async def loop(self):
        """50 Hz sürüş çevrimi. Beklenmeyen hata sessizce geçilmez: gaz nötre alınır, süreç kapanır, systemd yeniden başlatır.
        (Kart da kendi başına 300 ms'de nötre, 600 ms'de çıkış kapalıya geçer.)"""
        try:
            await self._loop()
        except asyncio.CancelledError:
            raise
        except Exception:
            log.critical("Sürüş çevrimi durdu: gaz kesildi, sunucu yeniden başlayacak", exc_info=True)
            self.ariza = "sürüş yazılımı hata verdi"
            try:
                self.drive.neutral()
            except Exception:
                log.exception("nötr yazılamadı")
            raise

    async def _loop(self):
        while True:
            await asyncio.sleep(0.02)
            now = time.monotonic()
            dt, self._t_loop = min(0.1, now - getattr(self, "_t_loop", now)), now
            if self.yetki:
                try:
                    self.yetki.tick()
                except Exception:                       # denetim çökerse sürüş sürmesin
                    log.exception("yetki denetimi hata verdi: araç kilitlendi")
                    self.release("yetki hatası")
                    self.locked = True
            if self.source == "ws" and now - self.last_ws > WS_TIMEOUT:
                self.release("tarayıcıdan komut gelmiyor")
            self.tick(dt)
            self.battery.update(now)
            self.pil.adim(now, self.battery, abs(self.v) > 0.1 or abs(self.out_t) > 0.02)
            if self.zones:
                self.update_zones(now)
            if self.nobet:
                self.nobet.adim(now, self)
            if self.otonom:
                self.otonom.adim(now, dt)
            if self.asistan:
                self.asistan.adim(now, dt)
            if self.garaj:
                self.garaj.adim(now, dt)
            if self.isaret:
                self.isaret.adim(now, dt)
            if self.geri_iz:
                self.geri_iz.adim(now, dt)
            if self.cekim and self.cekim.hareket:
                self.cekim.hareket.adim(now, dt)
            if self.koruma:
                self.koruma.tik(now)
            self.apply()
            self.konfor.adim(now)
            if self.isik_merkez:
                self.isik_merkez.adim(now)
            if self.kayit:
                self.kayit.adim(now, self)
            if self.surus:
                self.surus.adim(now, self)
            if self.olcumler:
                self.olcumler.adim(now, self)
            if self.teshis:
                self.teshis.adim(now, self)
            if self.cekim:
                self.cekim.adim(now, self)
            self.update_lights(now)

    def telemetry(self):
        b = self.battery
        return {
            "type": "telemetry", **(self.bakim.telemetri() if self.bakim else {}),
            # block: gazın gitmeme nedeni; release: gaz basılı kaldı, bırakılmalı; cap: gazı düşük tutan neden
            "block": self.engel, "release": self.birak and not self.engel and abs(self.inp["t"]) > BIRAK_ESIK,
            "cap": "güç kartı akımı yüksek" if self.akim.tavan < 1.0 else "ilk deneme kipi" if self.ilk else self.algisiz or self.dusme.neden(self) or (self.koruma.kisan() if self.koruma else None) or (self.on_goz.kisan() if self.on_goz else None) or self._garaj_nedeni(), "dusme": self.dusme.ozet(self),
            "nobet": self.nobet.ozet() if self.nobet else None, "kameraTemiz": self.kamera_temiz.ozet() if self.kamera_temiz else None, "firstRun": self.ilk, "kit": self.kit, "kitOkunan": self.kit_okunan,
            "assistState": self.asistan_durum, "missing": self.eksikler(), "unmeasured": self.olculmemis,
            "throttle": round(self.out_t, 3), "steer": round(self.out_s, 3), "steerScale": round(self.dir_oran(), 3),
            "mode": self.mode_i, "assist": self.assist, "stage": self._shown,
            "pathDist": None if self.pa.d is None else round(max(0.0, self.pa.d), 2),
            "speed": round(self.v, 2), "speedSrc": self.speed_src,
            "sonars": self.sonar.list(), "sonarOk": self.sonar.available, "pathHits": self.pa.hits,
            "sideWarn": self.pa.side, "blind": self.blind, "parkDist": None if (pd := self.park_dist()) is None else round(pd, 2),
            "frontDist": None if (fd := self.clearance("front")) is None else round(fd, 2),
            "power": self.power.summary(), "charge": self.charge,
            **({"chargeFlap": self.flap} if self.ops["sarj_kapak_servo"] else {}),
            **({"airbrake": self._airbrake} if self.ops["hava_freni"] else {}),
            "notice": self.notice[0] if self.notice and time.monotonic() - self.notice[1] < 4.0 else None,
            "locked": self.locked, "armed": self.hazir(time.monotonic()),
            "misafir": self.yetki.misafir_durum() if self.yetki else None,
            "head": self.head, **({"sound": self.sound.on, "soundAvailable": self.sound.available} if self.ops["ses"] else {}),
            "battery": {**b.summary(), **self.pil.ozet()}, "temp": cpu_temp(), "source": self.source,
            "lights": self.show.level, "ledAmps": self.show.amps, "ledLines": self.show.line_amps,
            "gear": "R" if not self.esc_fwd else ("D" if abs(self.v) > 0.05 or self.out_t > 0.02 else "N"),
            "park": self.park, "rearDist": None if (rd := self.rear_dist()) is None else round(rd, 2),
            "steerDeg": round(self.out_s * self.cfg["geometry"]["max_steer_deg"], 1),
            "nav": self.esp.summary() if self.esp else {"ok": False},
            "service": self.service, "zones": self.zones.summary() if self.zones else None,
            "kayit": self.kayit.kutu.durum() if self.kayit else None,
            "surusOzet": self.surus.ozet(self) if self.surus else None,
            "karakter": self.karakter.ozet(), "titresim": self.titresim.ozet(),
            "yardim": self.yardim.ozet(),
            **(self.isaret.telemetri() if self.isaret else {}),
            **(self.geri_iz.telemetri() if self.geri_iz else {}),
            **(self.otonom.telemetri() if self.otonom else {}),
            **(self.asistan.telemetri() if self.asistan else {}),
            **(self.garaj.telemetri() if self.garaj else {}),
            **(self.isik_merkez.telemetri() if self.isik_merkez else {}),
            **({"koruma": self.koruma.ozet()} if self.koruma else {}),
            "konfor": self.konfor.ozet(),
            "olcumler": self.olcumler.ozet() if self.olcumler else None,
            "cekim": self.cekim.ozet() if self.cekim else None, "gizli": self.gizlilik.acik if self.gizlilik else None,
        }


# --- Pi'ye bağlı oyun kolu (evdev) ---------------------------------------
def find_gamepad(evdev, e):
    for path in evdev.list_devices():
        try:
            dev = evdev.InputDevice(path)
            caps = dev.capabilities()
        except OSError:
            continue
        if e.EV_ABS in caps and e.BTN_SOUTH in caps.get(e.EV_KEY, []):
            return dev
        dev.close()
    return None


def axis_normalizers(dev, e):
    out = {}
    sticks = (e.ABS_X, e.ABS_Y, e.ABS_RX)
    triggers = (e.ABS_Z, e.ABS_RZ, e.ABS_GAS, e.ABS_BRAKE)
    for code in sticks + triggers:
        try:
            info = dev.absinfo(code)
        except (OSError, KeyError):
            continue
        lo, hi = info.min, info.max
        if hi <= lo:
            continue
        if code in sticks:
            def f(v, lo=lo, hi=hi):
                x = (v - lo) / (hi - lo) * 2 - 1
                return 0.0 if abs(x) < DEADZONE else (x - math.copysign(DEADZONE, x)) / (1 - DEADZONE)
        else:
            def f(v, lo=lo, hi=hi):
                return max(0.0, min(1.0, (v - lo) / (hi - lo)))
        out[code] = f
    return out


async def gamepad_loop(pilot, debug=False):
    try:
        import evdev
        from evdev import ecodes as e
    except ImportError:
        log.warning("evdev yok: Pi'ye bağlı oyun kolu okunmayacak (tarayıcıdan sürüş çalışır)")
        return
    announced = False
    while True:
        dev = find_gamepad(evdev, e)
        if dev is None:
            if not announced:
                log.info("Oyun kolu bekleniyor… (bluetoothctl ile eşleştir ve bağla)")
                announced = True
            await asyncio.sleep(2)
            continue
        announced = False
        pilot.kol = dev.name
        log.info("Oyun kolu bağlandı: %s", dev.name)
        pilot.titresim.takildi(dev, e)
        norm = axis_normalizers(dev, e)
        axes, tus = {}, pilot.kumanda.kol(dev, e)            # tuşların işlevi: kol_atama.py
        try:
            async for ev in dev.async_read_loop():
                if debug:
                    log.info("olay %s", evdev.categorize(ev))
                if tus.olay(ev):
                    continue
                if ev.type == e.EV_ABS:
                    if ev.code in norm:
                        axes[ev.code] = norm[ev.code](ev.value)
                elif ev.type == e.EV_SYN:
                    gas = max(axes.get(e.ABS_RZ, 0.0), axes.get(e.ABS_GAS, 0.0))
                    brake = max(axes.get(e.ABS_Z, 0.0), axes.get(e.ABS_BRAKE, 0.0))
                    trig, pilot.kol_tetik = gas - brake, (gas, brake)      # kalkis_kipi.py iki tetiği ayrı okur
                    stick = -axes.get(e.ABS_Y, 0.0)
                    throttle = trig if abs(trig) > abs(stick) else stick
                    steer = axes.get(e.ABS_X, 0.0) or axes.get(e.ABS_RX, 0.0)
                    if pilot.source == "pad" or abs(throttle) + abs(steer) > 0.02:
                        pilot.command("pad", throttle, steer, tus.turbo)
                    else:
                        pilot.bosta("pad")
        except OSError:
            pass
        except Exception:                                    # kol okuyucu takılsa da gaz basılı kalmasın
            log.exception("Oyun kolu okunamadı")
        finally:
            pilot.kol = pilot.kol_tetik = None
            pilot.titresim.cikti()
            pilot.notr.discard("pad")
            if pilot.source == "pad":
                pilot.release("oyun kolu koptu")
        log.warning("Oyun kolu bağlantısı koptu")
        await asyncio.sleep(1)


# --- Kamera: CSI (picamera2) ya da USB web kamerası (ffmpeg), ikisi de MJPEG ----------
def find_uvcs():
    """Pi 5'te /dev/video* arasında ISP düğümleri de var; uvcvideo sürücülü görüntü düğümlerini sırayla bul."""
    base, out = Path("/sys/class/video4linux"), []
    for node in sorted(base.glob("video*"), key=lambda p: int(p.name[5:]) if p.name[5:].isdigit() else 999):
        try:
            drv = (node / "device" / "driver").resolve().name
            idx = (node / "index").read_text().strip() if (node / "index").exists() else "0"
        except OSError:
            continue
        if drv == "uvcvideo" and idx == "0":
            out.append(f"/dev/{node.name}")
    return out


def find_uvc(cfg):
    """Ön USB kamera: ayarda yazan ya da kendi hattından gelen; yan ve park kamerası ön görüntü diye açılmaz."""
    return yan_kamera.on_arka(cfg, find_uvcs())[0]


def csi_present(cfg):
    """Ön kameranın kullanabileceği CSI kamera numaraları (FPV kaputununki hariç)."""
    return fpv_kamera.on_icin(cfg)


def open_camera(cfg, size, fps, flip):
    kind = cfg["camera"]
    if ag_kamera.secili(cfg):
        return ag_kamera.ac(cfg, "on", flip), "ağ"
    csi = csi_present(cfg) if kind == "auto" or kind == "csi" else []
    if kind == "csi" and not csi and fpv_kamera.takili(cfg):
        raise OSError("CSI girişi FPV kaputunda: ön kamera USB olmalı")
    if kind == "csi" or csi:
        return Camera(size, fps, flip, csi[0] if csi else 0), "CSI"
    dev = find_uvc(cfg)
    if not dev:
        raise OSError("ne CSI ne USB kamera bulundu")
    return UsbCamera(dev, size, fps, flip, cfg["usb_copy"], ham=True), f"USB {dev}"


def open_rear_camera(cfg, front_kind, size, fps):
    """Park kamerası: ayarda yazan, yoksa kamera kartının arka portu, o da yoksa ön kameranın kullanmadığı ilk UVC kamera."""
    if ag_kamera.secili(cfg) and cfg["rear_camera"] == "auto":
        return ag_kamera.ac(cfg, "arka", cfg["rear_flip"]), "ağ"
    uvc = find_uvcs()
    on, want = yan_kamera.on_arka(cfg, uvc)
    if want is None and cfg["rear_camera"] == "auto" and on and not (front_kind or "").startswith("USB"):
        want = on                                 # ön kamera CSI: tek USB kamera park kamerasıdır
    if not want:
        return None, None
    return UsbCamera(want, size, fps, cfg["rear_flip"], cfg["usb_copy"]), f"USB {want}"


def usb_komut(giris, fps, flip, copy_stream, ham_fd=None):
    """ffmpeg komutu. giris: -i dahil giriş seçenekleri. ham_fd: kameranın kendi sıkıştırdığı kareler ayrıca buraya, dokunulmadan (video.py).
    Canlı görüntü fps'te kalır: Wi-Fi ve STOP gecikmesi artmasın."""
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", *giris]
    if copy_stream and not flip:
        cmd += ["-c:v", "copy"]
    else:
        cmd += (["-vf", "hflip,vflip"] if flip else []) + (["-r", str(fps)] if ham_fd is not None else []) + ["-c:v", "mjpeg", "-q:v", "6"]
    cmd += ["-f", "mjpeg", "pipe:1"]
    if ham_fd is not None:                                   # mjpeg2jpeg: UVC karelerinde Huffman tablosu yoktur, tarayıcı açamaz
        cmd += ["-map", "0:v", "-c:v", "copy", "-bsf:v", "mjpeg2jpeg", "-f", "mjpeg", f"pipe:{ham_fd}"]
    return cmd


class KareOkur:
    """Boru hattından gelen MJPEG'i karelere ayırır; ikinci akışın da frame / wait yüzü."""

    def __init__(self, boru):
        self.boru, self.frame, self.kare_t = boru, None, 0.0
        self.cond = threading.Condition()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        buf = b""
        while True:
            chunk = self.boru.read1(65536)
            if not chunk:
                log.warning("USB kamera akışı durdu")
                return
            buf += chunk
            while True:
                a = buf.find(b"\xff\xd8")
                b = buf.find(b"\xff\xd9", a + 2) if a >= 0 else -1
                if b < 0:
                    buf = buf[a:] if a > 0 else buf
                    if len(buf) > 4_000_000:
                        buf = b""
                    break
                with self.cond:
                    self.frame, self.kare_t = buf[a:b + 2], time.monotonic()
                    self.cond.notify_all()
                buf = buf[b + 2:]

    def wait(self, timeout=1.0):
        with self.cond:
            self.cond.wait(timeout)
            return self.frame


class UsbCamera(KareOkur):
    """UVC web kamerası: ffmpeg MJPEG okur, kareleri JPEG başı/sonu (FFD8/FFD9) ile ayırır.
    MJPEG vermeyen kamera sıkıştırılmamış YUYV ile, en çok 640x480 açılır (USB 2.0 fazlasını taşımaz); JPEG'i ffmpeg yapar."""
    HAM_FPS, YUYV_EN_COK = 30, (640, 480)

    @staticmethod
    def yalniz_yuyv(dev):
        """Kamera YUYV veriyor, MJPEG vermiyor mu? Liste okunamazsa False: MJPEG istenir."""
        try:
            f = subprocess.run(["v4l2-ctl", "-d", dev, "--list-formats"], capture_output=True, text=True, timeout=5).stdout
        except (OSError, subprocess.SubprocessError):
            return False
        return "'YUYV'" in f and "'MJPG'" not in f

    def __init__(self, dev, size, fps, flip, copy_stream, ham=False, giris=None):
        """ham: sürüş videosu için ikinci, 30 kare/sn akış (ters takılı kamerada yok: çevirmek yeniden sıkıştırmak ister)."""
        if not shutil.which("ffmpeg"):
            raise OSError("ffmpeg yok: sudo apt install ffmpeg")
        yuyv = giris is None and self.yalniz_yuyv(dev)
        if yuyv:
            copy_stream, ham = False, False                  # kameranın kendi JPEG'i yok: olduğu gibi aktarılacak akış da yok
            size = size if size[0] * size[1] <= self.YUYV_EN_COK[0] * self.YUYV_EN_COK[1] else self.YUYV_EN_COK
            log.warning("USB kamera %s MJPEG vermiyor: sıkıştırılmamış %dx%d açılıyor", dev, *size)
        ham = ham and not flip and not copy_stream
        w, h = size
        giris = giris or ["-f", "v4l2", "-input_format", "yuyv422" if yuyv else "mjpeg", "-video_size", f"{w}x{h}", "-framerate", str(max(fps, self.HAM_FPS) if ham else fps), "-i", dev]
        r = w_ = None
        if ham:
            r, w_ = os.pipe()
        try:
            self.proc = subprocess.Popen(usb_komut(giris, fps, flip, copy_stream, w_), stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, pass_fds=(w_,) if ham else ())
        finally:
            if ham:
                os.close(w_)
        self.ham = KareOkur(os.fdopen(r, "rb")) if ham else None
        super().__init__(self.proc.stdout)

    def close(self):
        self.proc.terminate()


class Camera:
    def __init__(self, size, fps, flip, no=0):
        from picamera2 import Picamera2
        from picamera2.encoders import JpegEncoder
        from picamera2.outputs import FileOutput

        self.frame = None
        self.cond = threading.Condition()
        self.cam = Picamera2(no)
        kw = {}
        if flip:
            from libcamera import Transform
            kw["transform"] = Transform(hflip=1, vflip=1)
        tek = self.cam.create_video_configuration(main={"size": size}, controls={"FrameRate": fps}, **kw)
        self.meta, self._n = None, 0                         # son karenin pozlama bilgisi (otomatik far)
        self.cam.post_callback = self._kare_bilgisi
        cift = foto.csi_ayar(self.cam, size, fps, kw)        # canlı akışın yanında fotoğraf için büyük akış
        for cfg in ([cift] if cift else []) + [tek]:
            self.cam.configure(cfg)
            self.cam.start_recording(JpegEncoder(q=70), FileOutput(self))
            if cfg is tek or self.wait(3.0) is not None:
                break
            log.warning("İki akışlı kamera kare vermedi, tek akışa dönülüyor")
            self.cam.stop_recording()

    pozlama_var = True

    def _kare_bilgisi(self, request):
        self._n += 1
        if self._n % 12 == 0:                                # saniyede iki kez yeter
            self.meta = request.get_metadata()

    def foto(self):
        return foto.csi_kare(self.cam)

    def write(self, buf):
        with self.cond:
            self.frame, self.kare_t = bytes(buf), time.monotonic()
            self.cond.notify_all()

    def flush(self):
        pass

    def wait(self, timeout=1.0):
        with self.cond:
            self.cond.wait(timeout)
            return self.frame

    def close(self):
        self.cam.stop_recording()


# --- Donanımı kur -----------------------------------------------------------
class Hardware:
    def __init__(self, cfg, sim, ariza=False):
        """ariza=True: gerçek araçta donanım açılamadı. Hiçbir çıkış yok, hiçbir ölçüm uydurulmaz; panel nedeni gösterir."""
        self.cfg, self.sim = cfg, sim
        if ariza:
            self.pca = self.ina = self.bus = self.bridge = self.esp = None
            self.drive, self.lights, self.sonar = SimDrive(), NullLights(), ParkArray(cfg)
            self.battery = Battery(None, cfg, False)
            return
        self.pca = self.ina = self.bus = self.bridge = None
        don = cfg["donanim"]
        if cfg["drive"] == "yok":       # yalnız kamera: kart, veri yolu ve seri port hiç açılmaz (benzetimde de)
            self.drive, self.lights, self.sonar = SurusYok(), NullLights(), ParkArray(cfg)
            self.battery, self.esp = Battery(None, cfg, False), None
            return
        lens = [len(c) for c in led_layout(cfg["leds"]["counts"])]
        can = cfg["leds"].get("transport", "esp32") == "can"
        if sim:                         # CAN seçiliyse üç bölge kartı da benzetilir (panelde Bölgeler kartı dolar)
            self.drive = SimDrive()
            bus = LoopBus.with_zones(ZoneMap(cfg["can"].get("segments") or CAN_SEGMENTS, sum(lens)))
            if isik_sade.kanallar(cfg):                      # kart özelliğini tanışırken bildirir: ZoneLink'in iş parçacığından önce açılmalı
                next(z for z in bus.zones if z.zone == "M").isik_sade_ac()
            self.lights = ZoneLink(cfg, lens, bus=bus) if can else NullLights()
            if can:
                self.lights.charge_sense.sim = {"present": False}
                self.lights.bus.zones[:] = [z for z in self.lights.bus.zones if z.zone in don["kartlar"]]      # takılı olmayan kart ve sensör benzetilmez
                for z in self.lights.bus.zones:
                    z.park = [v if (z.zone, c) in self.lights.park_var else "absent" for c, v in enumerate(z.park)]
                if cfg["ilk_deneme"]["acik"]:                # ilk denemenin benzetimi: yalnız listedeki kartlar, sensör yok
                    self.lights.bus.zones[:] = [z for z in self.lights.bus.zones if z.zone in cfg["ilk_deneme"]["kartlar"]]
                    for z in self.lights.bus.zones:
                        z.park = ["absent"] * PARK_CH
        elif cfg["drive"] == "tank":
            self.drive, self.lights = TankDrive(cfg), GpioLights(cfg)
        elif uses_bridge(cfg):      # başlangıç sürümü: her şey ANA KART'ın USB'sinden
            self.bridge = self.ina = EspBridge(cfg)
            self.drive = CarDrive(self.bridge, cfg)
            self.lights = ZoneLink(cfg, lens, bus=self.bridge)
        else:
            self.bus = open_bus(cfg["i2c_bus"])
            self.pca = PCA9685(self.bus, cfg["pca_address"])
            self.drive = CarDrive(self.pca, cfg)
            self.lights = ZoneLink(cfg, lens) if can else LedStrip(cfg, lens)
        if not sim and self.bridge is None:
            try:
                self.bus = self.bus or open_bus(cfg["i2c_bus"])
                if cfg["power_sensor"] == "ina226":
                    self.ina = INA226(self.bus, cfg["ina_address"], cfg["shunt_ohm"])
                else:
                    self.ina = INA219(self.bus, cfg["ina_address"])
                self.ina.volts()
            except Exception as exc:
                log.warning("%s okunamadı (%s): batarya takibi kapalı", cfg["power_sensor"].upper(), exc)
                self.ina = None
        # Park sensörleri bölge kartlarından (CAN) gelir: leds.transport "can" değilse ölçüm yoktur, asistan kapalı kalır
        self.sonar = ParkArray(cfg, link=self.lights if isinstance(self.lights, ZoneLink) else None, sim=sim and not cfg["ilk_deneme"]["acik"])
        if not sim and self.sonar.link is None:
            log.warning("Park sensörleri bölge kartlarında (CAN): leds.transport \"can\" değil, çarpışma asistanı devre dışı")
        self.battery = Battery(self.ina, cfg, sim and not cfg["ilk_deneme"]["acik"]) if don["pil_olcumu"] else Battery(None, cfg, False)
        self.esp = make_nav(cfg, sim=sim, bridge=self.bridge) if don["teker_hizi"] or don["imu"] or don["gps"] else None

    def gaz_kes(self):
        self.drive.neutral()
        if self.bridge is not None:
            self.bridge.off_all()                            # nötrden sonra DRIVE_EN kapalı

    def close(self):
        self.drive.close()
        if self.bridge is not None:
            self.bridge.off_all()
        self.lights.close()
        self.sonar.close()


# --- Web --------------------------------------------------------------------
async def index(request):
    from aiohttp import web
    return web.FileResponse(HERE / "static" / "index.html", headers={"Cache-Control": "no-cache"})


async def detailed(request):
    """Eski ayrıntılı panel: LED piksel düzenleyici, harita, bölge kartları, servis modu."""
    from aiohttp import web
    return web.FileResponse(HERE / "static" / "ayrintili.html", headers={"Cache-Control": "no-cache"})


async def stream(request):
    from aiohttp import web
    yon, olcum = {"rear": "arka", "sol": "sol", "sag": "sag", "fpv": "fpv"}.get(request.query.get("cam"), "on"), request.app["pilot"].kumanda.gecikme
    fpv = request.app["fpv"]
    cam = (fpv if fpv and fpv.yayinda else None) if yon == "fpv" else request.app["yan"].get(yon) if yon in ("sol", "sag") else request.app["rear" if yon == "arka" else "camera"]
    if cam is None:
        raise web.HTTPNotFound(text="Kamera yok")
    resp = web.StreamResponse(headers={
        "Content-Type": "multipart/x-mixed-replace; boundary=FRAME",
        "Cache-Control": "no-cache, private", "Pragma": "no-cache",
    })
    await resp.prepare(request)
    loop, akis = asyncio.get_running_loop(), olcum.ac(request, yon)
    try:
        while not request.app["pilot"].kapaniyor:
            frame = await loop.run_in_executor(yan_kamera.IS if yon in ("sol", "sag", "fpv") else None, cam.wait)
            if frame is None:
                if request.transport is None or request.transport.is_closing():      # kare gelmeyen kamerada yazma yoktur: kapanan telefon buradan anlaşılır
                    break
                if not getattr(cam, "gizli", False):
                    continue
                frame = gizlilik.YER_TUTUCU                  # son görüntü ekranda donup kalmasın
                await asyncio.sleep(0.8)
            await resp.write(b"--FRAME\r\nContent-Type: image/jpeg\r\nContent-Length: "
                             + str(len(frame)).encode() + b"\r\n\r\n" + frame + b"\r\n")
            akis.yazildi(len(frame) + 80, getattr(cam, "kare_t", None))
    except (ConnectionResetError, asyncio.CancelledError):
        pass
    finally:
        olcum.kapat(akis)
    return resp


def selam(app):
    """Sürüş ekranının ilk iletisi: aracın ölçüleri, kipleri, takılı parçaları."""
    pilot = app["pilot"]
    return {"type": "hello", "camera": app["camera"] is not None, "rearCamera": app["rear"] is not None, "yanKamera": {y: y in app["yan"] for y in yan_kamera.YANLAR} if yan_kamera.takili(app["cfg"]) else None,
            **({"fpv": f} if (f := app["fpv"] and app["fpv"].selam()) else {}),      # yalnız kare akarken; yoksa koltuk ön kamerayla sürer
            "park": app["cfg"]["park"], "geometry": app["cfg"]["geometry"], "sim": app["sim"],
            "drive": app["cfg"]["drive"], "opsiyon": app["cfg"]["opsiyon"], "modes": [m["name"] for m in app["cfg"]["modes"]],
            "modeKmh": mod_kmh(pilot, app["sim"]), "modeKmhTurbo": mod_kmh(pilot, app["sim"], True),
            "leds": pilot.show.user, "ledPresets": LED_PRESETS, "ledLayout": pilot.show.layout_info(),
            "zones": pilot.zones is not None, "sonars": pilot.sonar.layout(),
            "sonarRange": app["cfg"]["park_sensors"]["range_m"], "sonarCone": app["cfg"]["assist"]["sensor_cone_deg"],
            "konfor": pilot.konfor.hello(), "arac": {**ozellik.ozet(app["cfg"]), "tavan": pilot.gaz_tavani(), "tekerCap": app["cfg"]["esp32"]["wheel_d_m"]}}


async def ws_handler(request):
    from aiohttp import WSMsgType, web
    from bakim_web import servis_mesaji
    app, pilot, kapi = request.app, request.app["pilot"], request.app["kapi"]
    ws = web.WebSocketResponse(heartbeat=5, max_msg_size=256 * 1024)
    await ws.prepare(request)
    bag = kapi.baglandi(request, ws)
    app["clients"].add(ws)
    app["koruma"].baglandi(ws, request.remote or "")
    log.info("Sürüş ekranı bağlandı: %s", request.remote)
    await ws.send_json(app["selam"]())
    pilot.konfor.baglandi()
    try:
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            try:
                d = json.loads(msg.data)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            kind = d.get("type")
            if app["koruma"].mesaj(ws, kind, d):            # sahip_mesaj'dan önce: bağlantı ölçüsü süren ekranı görsün
                continue
            if await kapi.sahip_mesaj(bag, kind, d):     # izin, sürüş ve kilit: yetki.py
                continue
            if kind in ("ses", "korna") and pilot.arac_sesi and not pilot.yok(kind, d):
                yanit = pilot.arac_sesi.mesaj(d, id(ws)) if kind == "ses" else pilot.arac_sesi.korna(id(ws), "sahip", d.get("on") is True, time.monotonic())
                if yanit is not None:
                    await ws.send_json(yanit if kind == "ses" else {"type": "uyari", "metin": yanit})
                continue
            if neden := pilot.yok(kind, d):                  # özellik bu araçta yok: ekran göstermez, gelirse de uygulanmaz
                await ws.send_json({"type": "uyari", "metin": neden})
                continue
            if kind == "power" and isinstance(d.get("on"), bool):    # açık değer: yinelenen mesaj ters çevirmez
                pilot.set_power(d["on"])
            elif kind == "escRetry" and pilot.zones and pilot.zones.board is not None:
                pilot.zones.board.esc_yeniden()
            elif kind == "aim" and pilot.zones:
                pilot.zones.nisan(1.0 if d.get("on") else 0.0, 3000)
            elif kind == "fire" and pilot.zones and not pilot.locked:
                pilot.saha.ates() if pilot.saha else pilot.zones.ir(1)
            elif kind == "saha" and pilot.saha:
                if (yanit := pilot.saha.mesaj(d, id(ws))) is not None:
                    await ws.send_json(yanit)
            elif kind == "goz" and pilot.on_goz:
                await ws.send_json(pilot.on_goz.mesaj(d))
            elif kind == "sonar" and pilot.sonar_gorus:
                await ws.send_json(pilot.sonar_gorus.mesaj(d))
            elif kind == "operasyon" and pilot.operasyon:
                await ws.send_json(pilot.operasyon.mesaj(d))
            elif kind == "erisim" and pilot.erisim:
                if (yanit := pilot.erisim.mesaj(d, id(ws))) is not None:
                    await ws.send_json(yanit)
            elif kind == "track":
                await ws.send_json({"type": "track", "pts": pilot.esp.track if pilot.esp else []})
            elif kind in ("head", "lock", "assist", "sound", "park", "power", "chargeFlap"):
                pilot.toggle(kind)
            elif kind == "service":
                servis_mesaji(request, pilot)                # yalnız sahip (bakim_web.sahip_mi)
            elif kind == "chargeLimit":
                pct = d.get("pct")
                if isinstance(pct, int) and not isinstance(pct, bool):
                    pilot.set_charge_limit(pct)
            elif kind == "chargeSim" and app["sim"] and pilot.zones:      # yalnız benzetimde: fişi tak / çek
                pilot.zones.charge_sense.sim = {"present": bool(d.get("plugged"))}
            elif kind == "dusmeSim" and app["sim"] and pilot.zones:       # yalnız benzetimde: kenar ya da arıza dene
                for z in pilot.zones.bus.zones:
                    if z.zone == {"on": "F", "arka": "R"}.get(d.get("yon")):
                        z.dusme = {"bosluk": None, "ariza": "fault"}.get(d.get("durum"), 0.07)
            elif kind == "fpvSim" and app["sim"]:                         # yalnız benzetimde: koltuk kamerası donsun ya da kopsun
                fpv_kamera.sim_mesaj(d)
            elif kind == "nobetSim" and app["sim"]:                       # yalnız benzetimde: araca dokun
                pilot.nobet.sim_ek = (time.monotonic() + 1.5, {"egim": {"ax": 0.2}, "donus": {"gz": 40.0}}.get(d.get("ne"), {"ay": 0.6}))
            elif kind == "kameraSim" and app["sim"] and app.get("rear" if d.get("kam") == "arka" else "camera"):
                k = app["rear" if d.get("kam") == "arka" else "camera"]
                if not hasattr(k, "kir"):                          # --kir-sahne değil
                    continue
                k.kir, k.gece = str(d.get("kir", "temiz")), bool(d.get("gece"))
                k.yol += 0.8 * int(clamp(d.get("sahne") or 0, 0, 100))
            elif kind == "dtcClear" and pilot.zones:
                pilot.zones.clear_dtcs()
            elif kind == "estopClear" and pilot.zones:
                pilot.zones.clear_estop()
            elif kind == "mode":
                idx = d.get("index")
                pilot.set_mode(delta=int(clamp(d.get("delta"), -1, 1)),
                               index=idx if isinstance(idx, int) and not isinstance(idx, bool) else None)
            elif kind == "leds":
                state = pilot.show.set_user(d.get("state"))
                msg2 = json.dumps({"type": "leds", "state": state})
                for other in list(app["clients"]):
                    if other is not ws:
                        try:
                            await other.send_str(msg2)
                        except (ConnectionResetError, RuntimeError):
                            app["clients"].discard(other)
            elif kind == "karakter":
                pilot.karakter.sec(d.get("ad"), time.monotonic())
            elif kind == "titresim":
                if d.get("dene"):
                    pilot.titresim.bildir("kayma", time.monotonic(), dene=True)
                else:
                    pilot.titresim.ayarla(d.get("siddet"))
            elif kind == "isaret" and pilot.isaret:
                if (yanit := pilot.isaret.mesaj(d, id(ws))) is not None:
                    await ws.send_json(yanit)
            elif kind == "geriIz" and pilot.geri_iz:
                if (yanit := pilot.geri_iz.mesaj(d, id(ws))) is not None:
                    await ws.send_json(yanit)
            elif kind == "cekimHareket" and pilot.cekim and pilot.cekim.hareket:
                if (yanit := pilot.cekim.hareket.mesaj(d, id(ws))) is not None:
                    await ws.send_json(yanit)
            elif kind == "asistan" and pilot.asistan:
                if (yanit := pilot.asistan.mesaj(d, id(ws))) is not None:
                    await ws.send_json(yanit)
            elif kind == "garaj" and pilot.garaj:
                if (yanit := pilot.garaj.mesaj(d, id(ws))) is not None:
                    await ws.send_json(yanit)
            elif kind == "otonom" and pilot.otonom:
                if (yanit := pilot.otonom.mesaj(d, id(ws))) is not None:
                    await ws.send_json(yanit)
            elif kind == "isik" and pilot.isik_merkez:
                if (yanit := pilot.isik_merkez.mesaj(d)) is not None:
                    await ws.send_json(yanit)
            elif kind == "konfor":
                await pilot.konfor.mesaj(d, id(ws), ws.send_json)
            elif kind == "ping":
                if pilot.koruma and not pilot.oz["surus"]["acik"]:      # sürülmeyen araçta kullanmak izlemektir: bakılırken "unutuldu" diye kapanmasın
                    pilot.koruma.unutma.etkin(pilot.koruma.saat())
                await ws.send_json({"type": "pong", "id": d.get("id"), "goruntu": pilot.kumanda.gecikme.ozet(request.remote)})
            elif kind == "kumanda":
                await pilot.kumanda.mesaj(d, ws)
    finally:
        app["clients"].discard(ws)
        app["koruma"].ayrildi(ws)
        kapi.ayrildi(bag)
        log.info("Sürüş ekranı ayrıldı: %s", request.remote)
    return ws


async def broadcast(app):
    while True:
        await asyncio.sleep(0.2)
        p, f = app["pilot"], app["fpv"]
        if f and f.adim(abs(p.v) < 0.05 and abs(p.out_t) < 0.01):      # koltuk kamerası geldi ya da gitti: bağlı bütün ekranlara yeni karşılama
            m = json.dumps(app["selam"]())
            for ws in {*app["clients"], *(b.ws for b in app["kapi"].baglar if b.ws is not None and b.oturum.rol == "misafir")}:
                try:
                    await ws.send_str(m)
                except (ConnectionResetError, RuntimeError):
                    pass
        if not app["clients"]:
            continue
        data = json.dumps(app["pilot"].telemetry())
        for ws in list(app["clients"]):
            try:
                await ws.send_str(data)
            except (ConnectionResetError, RuntimeError):
                app["clients"].discard(ws)


def build_app(args, cfg):
    from aiohttp import web
    import bakim_web
    from bakim import Bakim
    from misafir import Kapi
    import geri_iz
    import olcum_kaydi
    import isaret_kip
    import asistan
    import garaj_hat
    import otonom
    import tur_ek
    sim, ariza = args.sim, None
    bakim = Bakim(cfg, sim, teker=cfg["donanim"]["teker_hizi"] and (sim or nav_source(cfg) != "usb"))      # donanımdan önce: direksiyon ortası ve düzeltmeler cfg'ye işlensin
    try:
        hw = Hardware(cfg, sim)
    except Exception as exc:
        if sim:
            raise
        # Benzetime GEÇİLMEZ: sahte duvar ve sahte pil gerçek araçta "her şey yolunda" gibi görünürdü
        log.critical("Donanım açılamadı (%s): araç kilitli kalacak. Denetim: python3 zifyr.py --check", exc)
        ariza = str(exc) or type(exc).__name__
        hw = Hardware(cfg, False, ariza=True)

    camera = rear = kind = None
    if not args.no_camera and not sim:
        w, h = (int(x) for x in args.size.lower().split("x"))
        try:
            if cfg["donanim"]["kamera"]["on"]:
                camera, kind = open_camera(cfg, (w, h), args.fps, args.flip)
                log.info("Kamera açık (%s): %dx%d @ %d kare/sn", kind, w, h, args.fps)
        except Exception as exc:
            log.warning("Kamera açılamadı (%s): yalnız sürüş", exc)
        try:
            rear, rkind = open_rear_camera(cfg, kind, (w, h), min(args.fps, 20)) if cfg["donanim"]["kamera"]["arka"] else (None, None)
            if rear:
                log.info("Park kamerası açık (%s)", rkind)
        except Exception as exc:
            log.warning("Park kamerası açılamadı (%s): park modu yalnız sonarla", exc)

    yan, fpv = {}, None
    if not args.no_camera and not sim:
        try:
            fpv = fpv_kamera.ac(cfg)
        except Exception as exc:
            log.warning("FPV kamerası açılamadı (%s): koltuk ön kamerayla", exc)
        try:
            yan = ag_kamera.yanlar(cfg) if ag_kamera.secili(cfg) else yan_kamera.ac(cfg, lambda yol, size, fps: UsbCamera(yol, size, fps, False, cfg["usb_copy"]))
        except Exception as exc:
            log.warning("Yan kameralar açılamadı (%s): yan ayna yok", exc)

    sound = Turbine(cfg, enabled=cfg["opsiyon"]["ses"] and not args.no_sound)
    pilot = Pilot(cfg, hw.drive, hw.lights, hw.sonar, hw.battery, sound, hw.esp, ariza=ariza)
    if sim and getattr(args, "kir_sahne", False):                               # deneme: kirletilebilen çizilmiş sahne (Nöbet ve kirli kamera)
        from sim_kamera import SimKamera
        camera, rear = SimKamera("on"), SimKamera("arka")
        camera.hiz = rear.hiz = lambda: pilot.v
    if sim and getattr(args, "isaret_sahne", None):                            # deneme: işaretli yapay kamera görüntüsü (yalnız benzetim)
        import isaret_sahne
        camera = isaret_sahne.SahneKamera(args.isaret_sahne, isaret_kip.ayarla(cfg)[0], cfg["geometry"])
        camera.bagla(pilot)
    if sim and getattr(args, "sim_kamera", False):                              # deneme: yapay ön kamera (otomatik far ve fotoğraf için)
        import konfor_sim
        camera, rear = konfor_sim.YapayKamera(pilot), konfor_sim.YapayKamera(pilot, arka=True)
        fpv = fpv_kamera.sahte(cfg, pilot)
    kam = cfg["donanim"]["kamera"]
    camera, rear = camera if kam["on"] else None, rear if kam["arka"] else None      # yapay görüntü de yalnız takılı kameraya
    perde = {**yan, **({"fpv": fpv} if fpv else {})}
    camera, rear = gizlilik.kur(pilot, camera, rear, str(olcum_kaydi.klasor(sim).parent), perde)
    fpv = perde.pop("fpv", None)
    yan = perde
    pilot.kayit = kayit = kara_kutu_bag.kur(cfg, sim)
    if kayit and pilot.gizlilik:
        gizlilik.kutuya_bagla(pilot.gizlilik, kayit.kutu)
    surus_ozet.kur(pilot, kara_kutu_bag.OLAYLAR)
    if kayit:
        kayit.kamera("on", camera, kayit.c["kare_on"])
        kayit.kamera("arka", rear, kayit.c["kare_arka"])
    pilot.nobet = nobet.Nobet(cfg, sim)
    pilot.nobet.kam = {k: c for k, c in (("on", camera), ("arka", rear)) if c}
    pilot.kamera_temiz = kamera_temiz.KameraTemiz({"on": camera, "arka": rear})
    pilot.karakter.dosya_ac(cfg["karakter"]["state_file"])
    pilot.titresim.dosya_ac(cfg["karakter"]["titresim_file"])
    pilot.isaret = isaret_kip.IsaretMerkezi(pilot, camera, cfg)
    pilot.geri_iz = geri_iz.GeriIz(pilot, cfg)
    pilot.otonom = otonom.Otonom(pilot, cfg, pilot.isaret)
    pilot.asistan = asistan.Asistan(pilot, cfg, pilot.isaret)
    pilot.garaj = garaj_hat.Garaj(pilot, cfg, pilot.isaret, pilot.asistan, rear)
    if getattr(args, "olc", None) and not sim:
        pilot.olcucu = SurusOlcer(args.olc, lambda ad, v: (config_kaydet(args.config, ad, v, cfg["arac"]), print("  Bitti: Ctrl+C ile kapat")))
        print(f"\nÖLÇÜM: {OLCUM[SurusOlcer.AD[args.olc]][4]}\n  {OLC_ANLAT[args.olc]}\n  Aracı her zamanki gibi panelden ya da kolla sür; "
              "teker hızı (hall) gelmezse örnek alınmaz.\n")
    if pilot.ilk:
        log.warning("İLK DENEME KİPİ: gaz en çok %%%d, araç engeli görmez", round(100 * pilot._ilk_tavan("ileri")))
    for m in pilot.eksikler():
        log.info("eksik: %s", m)
    # Büyük çerezli tarayıcılar 8 KB başlık sınırına takılmasın
    app = web.Application(handler_args={"max_field_size": 32768, "max_line_size": 32768})
    app.update(pilot=pilot, camera=camera, rear=rear, yan=yan, fpv=fpv, cfg=cfg, sim=sim, clients=set())
    tur_ek.kur(app, pilot)
    pilot.kumanda.dosya_ac(yerler.yol(cfg["kumanda"]["dizin"]), app["clients"])
    app.router.add_get("/", index)
    app.router.add_get("/ayrintili", detailed)
    app.router.add_static("/s/", HERE / "static")
    app.router.add_get("/stream.mjpg", stream)
    app["selam"] = lambda: selam(app)
    app.router.add_get("/ws", ws_handler)
    app["kapi"] = Kapi(app, pilot, cfg, args)            # sahip girişi, misafir daveti, uçların izinleri
    if kayit:
        kara_kutu_bag.web_kur(app, kayit)
    nobet.web_kur(app, pilot.nobet)
    garaj_hat.kur(app, pilot)                            # garajla konuşma: izin gelir, gaz gelmez (garaj-sozlesme.md)
    if pilot.gizlilik:
        gizlilik.web_kur(app, pilot.gizlilik)
    kamera_temiz.web_kur(app, pilot.kamera_temiz)
    surucu_yardim.web_kur(app, pilot)
    from koruma_web import kur as koruma_kur
    koruma_kur(app, pilot, cfg, args)
    konfor.kur(app, pilot, camera, sim, getattr(args, "size", "640x480"))
    import olcumler
    olcumler.kur(app, pilot, cfg, sim, SurusOlcer, cell_percent, lambda ad, v: config_kaydet(args.config, ad, v, cfg["arac"]))
    import cekim_bag
    cekim_bag.kur(app, pilot, cfg, camera, rear, sim)
    import yaris_bag
    yaris_bag.kur(app, pilot, cfg, args)                 # Zifyr Yarış: kod girilene kadar boşta durur
    import cocuk
    import isik_merkez
    import ortak
    import surus_pin
    import tanima
    isik_merkez.kur(app, pilot, cfg, sim)                # durum ışıkları, araç adı, kamp lambası
    cocuk.kur(app, pilot, cfg)                           # çocuk modu: yalnız kısar
    surus_pin.kur(app, pilot)                            # sürüşten önce PIN: START'ı ve gazı kilitler, STOP'a dokunmaz
    tanima.kur(app, pilot, yerler.yol(cfg["kumanda"]["dizin"]))      # bağlanan telefon ya da kol kendi profilini seçer; yetki vermez
    ortak.kur(app, pilot)                                # ortak sürüş: yardımcı yalnız yavaşlatır, durdurur, az düzeltir
    import dinamik
    arac_sesi.kur(app, pilot, cfg, sim)                  # motor sesi, yapay vites, korna, nöbet alarmı, bas-konuş: gazı yalnız azaltır
    dinamik.kur(app, pilot, cfg, sim)                    # viraj sınırı ve arkadaşları: yalnız kısar ya da hafifçe frenler
    import izle
    import yaris_gunu
    yaris_gunu.kur(app, pilot, cfg, sim)                 # pit durağı, sanal pist, kayıtlı rakip: yalnız pit kısar
    izle.kur(app, pilot)                                 # kenardaki pit ekranı: yalnız izler ve STOP
    import saha
    saha.kur(app, pilot, cfg, sim, crc16, lambda: [p for p in serial_candidates() if os.path.realpath(p) not in SERIAL_CLAIMS])                       # öbür araçlar, kutular, düello, cepteki STOP (../kapisma.md): gazı yalnız kısar
    import murettebat
    import operasyon
    import sonar_gorus
    sonar_gorus.kur(app, pilot, cfg)                     # kamerasız sürüş: Hız 1 tavanı, sensör susunca frenle durur (../operasyon.md)
    operasyon.kur(app, pilot, sim)                       # görevler ve gürültü puanı: araca dokunmaz
    import erisim
    erisim.kur(app, pilot, cfg)                          # erişilebilir sürüş ve sesli komut: yalnız kısar, basılı tutunca gider (../erisim.md)
    import arka_goz
    import nesne
    import on_goz
    nesne.kur(app, pilot, cfg)                            # kameraların ortak tanıma işçisi: ayrı süreç, sürüş beklemez (../nesne-tanima.md)
    on_goz.kur(app, pilot, cfg, camera)                   # öndeki kişi, hayvan, araç: çerçeve, kayıt etiketi, isteğe bağlı hız tavanı
    arka_goz.kur(app, pilot, cfg, rear, yan)                  # dikiz aynasında arkadan gelen: yalnız bilgi (../dikiz-ayna.md)
    murettebat.kur(app, pilot)                           # ikinci telefon: süremez, gazı yalnız kısar, STOP verebilir

    async def start_tasks(app):
        surus = asyncio.create_task(pilot.loop())
        pilot.kamera_temiz.basla(pilot)

        def bitti(t):
            if not t.cancelled() and t.exception() is not None:
                os.kill(os.getpid(), signal.SIGTERM)         # düzgün kapanış (çıkışlar kapatılır), systemd yeniden başlatır
        surus.add_done_callback(bitti)
        app["tasks"] = [surus, asyncio.create_task(broadcast(app)), asyncio.create_task(pilot.titresim.dongu(pilot))]
        if not args.no_gamepad:
            app["tasks"].append(asyncio.create_task(gamepad_loop(pilot, args.debug_gamepad)))
        log.info("ESC hazırlanıyor (%.0f sn nötr)…", ARM_SECONDS)

    async def gaz_kes(app):
        """Kapanışın ilk işi. stop_all açık istekler (kamera akışı, websocket) bitince çalışır; motor onu beklemez."""
        pilot.kapaniyor = True
        hw.gaz_kes()
        if app["clients"]:                                   # ekran "bağlı" görünmesin; yanıt vermeyen telefon bekletmez
            await asyncio.wait([asyncio.ensure_future(ws.close(code=1001)) for ws in list(app["clients"])], timeout=1.0)

    async def stop_all(app):
        for t in app.get("tasks", []):
            t.cancel()
        hw.close()                                           # önce motor nötre, sonra kayıt kapanır
        pilot.nobet.bitir()
        pilot.kamera_temiz.bitir()
        pilot.isaret.close()
        pilot.otonom.close()
        pilot.asistan.close()
        if kayit:
            kayit.kutu.kapat()
        pilot.olcumler.kapat()
        pilot.kumanda.kapat()
        for c in (camera, rear, fpv, *yan.values()):
            if c:
                c.close()

    app.on_startup.append(start_tasks)
    app.on_shutdown.append(gaz_kes)
    app.on_cleanup.append(stop_all)
    kapali = "kapali" if args.no_camera or args.sim else "var"
    bakim.bagla(pilot, ([("Ön kamera", camera, kapali)] if kam["on"] else []) + ([("Park kamerası", rear, kapali)] if cfg["rear_camera"] and kam["arka"] else []),
                kumanda_acik=not args.no_gamepad, donanim_yok=bool(ariza))
    import kurulum_web
    kurulum_web.kur(app, pilot, cfg, args, load_config)
    bakim_web.kur(app, bakim, yerel=args.sim)            # stop_all'dan sonra eklenir: kapanışta önce motor nötre, sonra kayıt
    import arac_sagligi
    arac_sagligi.kur(app, pilot, cfg, args)
    import saglik_gecmisi
    saglik_gecmisi.kur(app, pilot, cfg, args.sim, DTC_TABLE)
    import carpma_kontrol
    import hayat_defteri
    carpma_kontrol.kur(app, pilot, cfg, args.sim, DTC_TABLE)      # çarpınca durur; üç adım temiz çıkmadan gaz açılmaz
    import studyo
    studyo.kur(app, pilot, args.sim)                     # sanal garaj ve kaplama: yalnız hesap, araca komut göndermez
    hayat_defteri.kur(app, pilot, cfg, args.sim)         # yol, ilkler, en iyi tur, onarımlar: yalnız var olan kayıtları okur
    import egitim
    egitim.kur(app, pilot, DTC_TABLE)                    # blok kodlama, komut kartları, dersler, sınıf: program yolundan, en düşük hızla
    import belge
    import duyuru
    import kisayol
    belge.kur(app, DTC_TABLE)                            # aracın belgelerinde arama
    duyuru.kur(app, cfg, args)                           # araç kendini yerel ağda adıyla tanıtır
    kisayol.kur(app, pilot, cfg)                         # Siri ve kestirmeler: yalnız okur, nöbet açar, aracı buldurur
    import disari
    import ev_bagi
    ev_bagi.kur(app, pilot, cfg)                         # Home Assistant: kapalı gelir, yalnız durum yollar (../ev.md)
    import tani
    tani.kur(app, pilot, cfg, sim)                       # Zifyr Tanı: tablet için canlı tanılama; yalnız okur ve STOP (../tani.md)
    disari.kur(app, pilot)                               # dışarıdan nöbet izleme: kapalı gelir; tünelden gelen istek buraya giremez
    return app


# --- Atölye komutları --------------------------------------------------------
def tool_check(cfg):
    ok = lambda m: print("  ✓ " + m)          # noqa: E731
    bad = lambda m: print("  ✗ " + m)         # noqa: E731
    print("Zifyr donanım testi\n")
    ilk, don = cfg["ilk_deneme"]["acik"], cfg["donanim"]
    print(f"  Araç: {cfg['kimlik']['ad']} (araclar/{cfg['arac']}.json)")
    if ilk:
        print(f"  İLK DENEME KİPİ: gaz en çok %{100 * clamp(cfg['ilk_deneme']['ileri'], 0, ILK_TAVAN):.0f}, araç engeli görmez. Beklenen kartlar: "
              + ", ".join(ZONE_NAMES[z].lower() for z in cfg["ilk_deneme"]["kartlar"]))
    if cfg["kit"] == KIT_OTO:
        print("  Takılı kit arka kartın pedlerinden okunur")
    elif cfg["kit"] != "yok":
        print(f"  {KITLER[cfg['kit']]} takılı")
    bus = pca = bridge = None
    if uses_bridge(cfg):
        bridge = EspBridge(cfg)
        if bridge.wait_ready(5):
            st = bridge.status[1]
            ok(f"{bridge.name if bridge.uart else 'ANA KART'} {bridge.port}: yazılım {st['fw']}, sürüş çıkışı {SURUS_TEXT[st['drive']]}")
            time.sleep(0.8)
            st = bridge.status[1]
            if st["tur_ms"] is not None:
                (ok if st["tur_ms"] < 110 else bad)(f"kartın en uzun döngü turu {st['tur_ms']} ms (110 ms'yi geçerse bekçi sürüş çıkışını keser)")
            if st["i2c"] is not None:
                (ok if not st["i2c"] else bad)(f"kartın I2C hattında {st['i2c']} hata" + (": sensör kablolarını kontrol et" if st["i2c"] else ""))
            if st["dir"] is not None and koruma_ayar.ayar(cfg)["servo_akimi"]["takili"]:
                (bad if st["dir"] == DD_OLCULMUYOR else ok)("direksiyon servosu akımı " + ("okunmuyor: GÜÇ KARTI kablosunu kontrol et" if st["dir"] == DD_OLCULMUYOR else "ölçülüyor"))
            guc = bool(bridge.power and (bridge.power[1]["v"] is not None or bridge.power[1]["cells"])) or st["tca"] is not None
            if not guc:
                (print if ilk or not don["pil_olcumu"] else bad)(("    " if ilk or not don["pil_olcumu"] else "") + "GÜÇ KARTI yok: pil, akım ve şarj fişi ölçülmüyor, aşırı akım koruması çalışmaz. Denge fişine hücre alarmı tak, "
                                        "motor sürücüsünü düğmesinden elle aç")
            else:
                if st["esc"] == ED_ACIK:
                    ok("motor sürücüsü (ESC) açık")
                else:
                    print(f"    motor sürücüsü (ESC): {ESC_TEXT[st['esc']]}. Bu denetim onu açmaz")
                try:
                    ok(f"INA226: batarya {bridge.volts():.2f} V, {bridge.amps():.2f} A")
                except OSError:
                    bad("INA226 yanıt vermiyor: GÜÇ KARTI – ANA KART kablosunu (SDA / SCL) kontrol et")
            cells, temp = bridge.cells(), bridge.batt_temp()
            if guc:
                (ok if cells else bad)("hücreler: " + " / ".join(f"{c:.2f}" for c in cells) + " V" if cells else "hücre gerilimi yok (ADS1115): denge fişi takılı mı?")
                (ok if temp is not None else bad)(f"pil {temp:.0f} °C" if temp is not None else "pil NTC'si okunmuyor: bu durumda kart şarjı keser")
            from koruma import isi_denetim
            for iyi, metin in isi_denetim(cfg, bridge.motor_isi):
                (ok if iyi else bad)(metin)
        else:
            bad(kart_yok_metni(bridge) or "ANA KART USB'de yok: K_USB kablosu, V5 beslemesi, kartta ZONE_M yazılımı yüklü mü?")
    elif cfg["drive"] == "yok":
        print("    bu araçta sürüş çıkışı yok: kart ve veri yolu denenmedi")
    else:
        try:
            bus = open_bus(cfg["i2c_bus"])
            ok("I2C veri yolu açık")
        except Exception as exc:
            bad(f"I2C açılamadı: {exc} (install.sh --kart-b I2C'yi açar; yeniden başlattın mı?)")
    if bus:
        try:
            pca = PCA9685(bus, cfg["pca_address"])
            ok(f"PCA9685 0x{cfg['pca_address']:02x} adresinde, {pca.freq:.1f} Hz")
        except OSError:
            bad(f"PCA9685 0x{cfg['pca_address']:02x} yanıt vermiyor: SDA/SCL ve 3,3 V'u kontrol et")
        name = cfg["power_sensor"].upper()
        try:
            if cfg["power_sensor"] == "ina226":
                ina = INA226(bus, cfg["ina_address"], cfg["shunt_ohm"])
                ok(f"{name} 0x{cfg['ina_address']:02x}: batarya {ina.volts():.2f} V, {ina.amps():.2f} A")
            else:
                ok(f"{name} 0x{cfg['ina_address']:02x}: batarya {INA219(bus, cfg['ina_address']).volts():.2f} V")
        except OSError:
            bad(f"{name} 0x{cfg['ina_address']:02x} yanıt vermiyor: A0 köprüsü lehimli mi? (0x40 PCA ile çakışır)")
    nav = don["teker_hizi"] or don["imu"] or don["gps"]
    esp, board = make_nav(cfg, bridge=bridge) if nav else None, nav_source(cfg) in ("kart", "kopru")
    time.sleep(3 if nav else 0)
    if esp is None:
        print("    teker, eğim ve GPS sensörü bu araçta yok")
    elif esp.fresh:
        sm = esp.summary()
        ok(f"{'Sensörler (ANA KART)' if board else f'ESP32 {esp.port}'}: eğim {sm['pitch']}°, yalpa {sm['roll']}°, "
           + (f"GPS {sm['sats']} uydu" if sm["fix"] else f"GPS konum bekliyor ({sm['sats'] or 0} uydu; açık havada 1–2 dk)"))
    elif board:
        (print if ilk else bad)(("    " if ilk else "") + "ANA KART sensörlerinden veri yok: IMU (I2C 0x68), K_GPS ve hall fişini kontrol et")
    else:
        bad("ESP32'den veri yok: USB kablosu veri kablosu mu? Arduino'da 'USB CDC On Boot: Enabled' seçili mi?")
    ag = ag_kamera.secili(cfg)
    if ag:
        gerek = [("on", "ön")] + ([("arka", "arka")] if cfg["rear_camera"] == "auto" else []) + ([("sol", "sol"), ("sag", "sağ")] if yan_kamera.takili(cfg) else [])
        try:
            var = ag_kamera.durum(ag_kamera.ayar(cfg))["kameralar"]
            for k, ad in gerek:
                ok(f"Kamera modülünde {ad} kamera tanımlı") if k in var else bad(f"Kamera modülünün ayarında {ad} kamera yok")
        except (OSError, KeyError, TypeError) as exc:
            bad(f"Kamera modülüne ulaşılamadı ({exc}): ağ kablosuna, modülün beslemesine ve iki ucun adresine bak")
    else:
        uvcs = find_uvcs()
        (ok if len(uvcs) >= 2 or not cfg["rear_camera"] else bad)(
            f"{len(uvcs)} USB kamera: {', '.join(uvcs) or 'yok'}" + ("" if len(uvcs) >= 2 else " · park kamerası için ikincisini tak"))
        if yan_kamera.takili(cfg):
            bulunan = yan_kamera.esle(yan_kamera.ayar(cfg), yan_kamera.usb_portlari())
            for y, ad in (("sol", "sol"), ("sag", "sağ")):
                ok(f"Yan kamera {ad}") if y in bulunan else bad(f"Yan kamera {ad} yok: {yan_kamera.KABLO[y]} kablosunun iki ucuna ve kamera kartının ışığına bak")
    if fpv_kamera.takili(cfg):
        ok("FPV kaputu kamerası (CAM1)") if fpv_kamera.bul(fpv_kamera.ayar(cfg), fpv_kamera.csi_listesi()) is not None else bad("FPV kaputunun kamerası yok (CAM1): CSI kablosunun yönünü ve kilidini kontrol et")
    if ag:
        pass                                                 # yukarıda bakıldı
    elif cfg["camera"] in ("auto", "csi") and (csi := csi_present(cfg)):
        ok(f"CSI kamera: {next((q['Model'] for i, q in enumerate(fpv_kamera.csi_listesi()) if q.get('Num', i) == csi[0]), '')}")
    elif cfg["camera"] in ("auto", "usb") and (dev := find_uvc(cfg)):
        fmts = subprocess.run(["v4l2-ctl", "-d", dev, "--list-formats"], capture_output=True, text=True).stdout \
            if shutil.which("v4l2-ctl") else ""
        (ok if "MJPG" in fmts or not fmts else bad)(
            f"USB kamera {dev}" + ("" if not fmts else (", MJPEG destekli" if "MJPG" in fmts else ": MJPEG yok, sıkıştırılmamış görüntüyle en çok 640x480 açılır")))
        (ok if shutil.which("ffmpeg") else bad)("ffmpeg kurulu" if shutil.which("ffmpeg") else "ffmpeg yok: sudo apt install ffmpeg")
    else:
        bad("Kamera bulunamadı: USB kamerayı tak ya da CSI kablosunun yönünü kontrol et")
    if cfg["opsiyon"]["ses"] and shutil.which("aplay"):
        cards = subprocess.run(["aplay", "-l"], capture_output=True, text=True).stdout
        (ok if "card" in cards else bad)("Ses kartı görünüyor" if "card" in cards else "Ses kartı yok: I2S satırı config.txt'de mi?")
    if cfg["drive"] == "car" and cfg["leds"].get("transport") == "can":
        lens = [len(c) for c in led_layout(cfg["leds"]["counts"])]
        link = ZoneLink(cfg, lens, bus=bridge)
        if link.error and bridge is None:
            bad(f"CAN açılamadı ({link.error}): sudo ip link set {cfg['can']['channel']} up type can bitrate {cfg['can']['bitrate']}")
        else:
            link.set_state(locked=True)
            link.wait_ready(3)
            time.sleep(1.5)                                  # eşleşme + ilk telemetri
            s = link.summary()
            for z in s["zones"]:
                if z["online"]:
                    ok(f"{z['name']} bölge kartı: yazılım {z['fw'] or '?'}, {z['state']}, "
                       + ("sıcaklık sensörü yok" if z["temp"] is None else f"{z['temp']:.1f} °C, fan %{z['fan']}"))
                elif not z["takili"]:
                    print(f"    {z['name']} bölge kartı: ayarda takılı değil (araç profili ya da ilk_deneme.kartlar)")
                else:
                    bad(f"{z['name']} bölge kartı yanıt vermiyor: besleme, CAN-H / CAN-L ve 120 Ω sonlandırma")
            for d in s["dtc"]:
                print(f"    kod {d['code']} ({d['sev']}): {d['text']}")
            for zl, contact, name in link.panels_missing():
                print(f"    {name} takılı değil ({contact}, {ZONE_NAMES[zl].lower()} kart): arıza değil, kontak bloğu boş")
            park = ParkArray(cfg, link=link)
            park.update()
            for u in park.units.values():                    # park sensörleri: bölge kartları ölçer
                label = f"Park sensörü {u['id']} ({ZONE_NAMES[u['zone']].lower()} kart, kanal {u['ch']})"
                if u["st"] == "ok":
                    ok(f"{label}: {u['d']:.2f} m")
                elif u["st"] == "clear":
                    ok(f"{label}: {park.range:.1f} m içinde yankı yok. Elini 30 cm önüne tutup tekrar dene")
                elif u["st"] in ("absent", "kit") or (ilk and u["st"] in ("lost", "fault")):
                    print(f"    {label}: {PARK_STATUS_TEXT['kit' if u['st'] == 'kit' else 'absent']}")
                else:
                    bad(f"{label}: {PARK_STATUS_TEXT[u['st']]}")
            if park.hic_yok():
                print("    Ön ve arka park sensörlerinin hiçbiri ölçmüyor: " + ("araç engeli GÖRMEZ, durdurmak sana kalır" if ilk
                      else "sürüş kilitli kalır (sensörsüz sürüş yalnız ilk_deneme.acik true iken)"))
            lock = [x for x in link.drive_lock() if not x.startswith("motor sürücüsü")]
            (bad if lock else ok)("sürüş kilidi: " + ("; ".join(lock) if lock else "yok"))
            ch = s["charge"]
            print("    şarj: " + ("fiş durumu okunamıyor" if ch is None else ch["text"]))
            if link.sade:
                if link.sade.sorun(link.clock(), (link.z["M"]["caps"] or {}).get("features"), crc16):
                    bad("Işık çıkışı kurulamadı: kartta zone_m_tek yazılımı yüklü mü, isik_cikis pinleri listede mi?")
                else:
                    ok("Işık çıkışı: " + ", ".join(f"{k} GPIO {p}" for k, (p, _) in link.sade.kanal.items()))
                    print("  … lambalar sırayla yanar")
                    for k in link.sade.kanal:
                        son = time.monotonic() + 0.8
                        while time.monotonic() < son:
                            link.isik(bytes(255 if x == k else 0 for x in isik_sade.KANAL))
                            time.sleep(0.1)
                    link.isik(bytes(5))
            if link.isik_var:
                print("  … bölgeler sırayla yanar: ön, orta, arka")
            for zl in ZONE_IDS if link.isik_var else ():
                link.show(link.map.join({k: (bytes((60, 54, 48)) if k == zl else bytes(3)) * link.map.count[k] for k in ZONE_IDS}))
                time.sleep(0.8)
            link.show(bytes(3 * sum(lens)))
            time.sleep(0.2)
        link.close()
    elif cfg["drive"] == "car":
        bad("Park sensörleri, şarj portu ve eklenti servoları bölge kartlarında: leds.transport \"can\" değil, denenmedi")
        chains = led_layout(cfg["leds"]["counts"])
        lens = [len(c) for c in chains]
        strip = LedStrip(cfg, lens)
        if not strip.wait_ready(5):
            bad("LED denetleyicisi yok: ESP32-S3'ü USB'ye tak, esp32/zifyr_leds yazılımı yüklü mü?")
        else:
            ok(f"LED denetleyicisi {strip.port}: {sum(lens)} piksel, {len(lens)} zincir")
            print("  … her zincirde tek piksel baştan sona koşar, sonra bölgeler sırayla yanar")
            frame = lambda px: b"".join(bytes(px.get(k, (0, 0, 0))) for k in range(sum(lens)))
            off = 0
            for name, chain in zip(CHAIN_NAMES, chains):
                print(f"    zincir {name}: {len(chain)} piksel")
                for k in range(len(chain)):
                    strip._write(frame({off + k: (90, 90, 90)}))
                    time.sleep(0.025)
                off += len(chain)
            flat = [p for c in chains for p in c]
            for zone in ("v", "intake", "hood", "gill", "sill", "fin", "tail"):
                print(f"    bölge {zone}")
                strip._write(frame({k: (120, 0, 0) if p[0] in ("sill", "fin", "tail") else (100, 90, 80)
                                    for k, p in enumerate(flat) if p[0] == zone}))
                time.sleep(0.6)
            strip.close()
            ok("Işık testi bitti: koşan piksel her zincirin sonuna vardıysa ve bölgeler doğru yerde yandıysa bağlantılar doğru")
    for ad in olculmemis(cfg):
        print(f"  ! ölçülmedi: {OLCUM[ad][4]} ({ad})" + (", güvenli değer kullanılıyor" if ad in HIZ_OLCUMLERI else ""))
    print("\nTekerlekler havadayken 'python3 zifyr.py' ile sürüş testine geç.")


class BridgeTool:
    """Atölye araçlarının köprüsü: kart yalnız orta bölge "çalışıyor" iken darbe verir. Kalp atışını ZoneLink'in iş parçacığı,
    sürüş paketini buradaki yineler (Pilot yok). Araç Ctrl+C / hata ile biterse paket kesilir, kart 600 ms'de çıkışı kapatır."""

    def __init__(self, cfg):
        self.bridge = EspBridge(cfg)
        if not self.bridge.wait_ready(8):
            sys.exit(kart_yok_metni(self.bridge) or "ANA KART USB'de yok: K_USB kablosunu ve beslemeyi kontrol et")
        self.link = ZoneLink(cfg, [len(c) for c in led_layout(cfg["leds"]["counts"])], bus=self.bridge)
        self.link.set_state(armed=True)
        self.bridge.esc_ac = cfg["esc_ac"] == "role"
        self.esc, self.us = cfg["pca_channels"]["esc"], cfg["esc_neutral_us"]
        self.dur = False
        threading.Thread(target=self._run, daemon=True).start()
        end = time.monotonic() + 20                          # ESC'yi açma 3 denemeye kadar sürebilir
        while self.bridge.status[1]["drive"] != 2:           # kart, ESC açık ve 3 sn aralıksız nötr görünce açar
            if time.monotonic() > end:
                self.dur = True
                self.link.close()
                sys.exit("Kart sürüş çıkışını açmadı (" + (", ".join(self.link.drive_lock()) or SURUS_TEXT[self.bridge.status[1]["drive"]])
                         + "): şarj fişini çek, ANA KART'ı ve motor sürücüsünü kontrol et")
            time.sleep(0.1)

    def _run(self):
        while not self.dur:
            self.bridge.pulse_us(self.esc, self.us)
            time.sleep(0.02)

    def pulse_us(self, ch, us):
        if ch == self.esc:
            self.us = us
        else:
            self.bridge.pulse_us(ch, us)


def tool_pwm(cfg):
    return BridgeTool(cfg) if uses_bridge(cfg) else PCA9685(open_bus(cfg["i2c_bus"]), cfg["pca_address"])


KAPAT_BEKLE_S = 20.0


def tool_power_off(cfg, delay_s):
    """Kapanış betiği çağırır (install.sh): gerçek portu dener, ağ ve sunucu gerekmez. Bu anda sürüş yazılımı ölmüştür, kart sürüş çıkışını
    en geç 0,6 sn'de kapatır. Teker dönüyorsa kart reddeder: KAPAT_BEKLE_S boyunca yeniden istenir."""
    if not uses_bridge(cfg):
        return 0
    b = EspBridge(cfg)
    var, ok, son = b.wait_ready(4), False, time.monotonic() + KAPAT_BEKLE_S
    while var and not ok:
        b.power_off(delay_s)
        time.sleep(0.3)
        ok = b.status[1]["kapanis"]
        if time.monotonic() > son:
            break
    print("ANA KART gücü %d sn sonra kesecek" % delay_s if ok else
          "ANA KART gücü kesmedi: araç hareket ediyor. Aracı durdur, düğmeyi 5 sn basılı tut" if var and b.status[1]["kapanis_red"] else
          "ANA KART yok: güç kesilmeyecek, düğmeyi 5 sn basılı tut")
    return 0 if ok else 1


def tool_center_servo(cfg):
    pca = tool_pwm(cfg)
    drive = CarDrive(pca, cfg)
    print(f"Servo {cfg['steer_center_us']} µs'de, ESC nötrde. Servo kolunu tekerlekler düzken tak.")
    print("Ctrl+C ile çık. Hâlâ hafif yamuksa: python3 zifyr.py --olc direksiyon")
    try:
        while True:
            drive.neutral()
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass


class SurusOlcer:
    """--olc hiz / yavaslama / fren: sen panelden ya da kolla sürersin, bu izler. Araca kendisi hiç komut vermez.
      hiz        sabit gazda sabitlenen tam gaz hızı. ESC'nin ölü bölgesi yüzünden hız ÷ gaz düşük gazda gerçeğin ALTINDA kalır
                 (tehlikeli yön): örnekler en az 0,03 farklı iki gazda olmalı, doğru uydurulup tam gaza uzatılır
      yavaslama  gaz bırakılınca (gaz = 0) ivme; en küçüğü
      fren       ileri giderken fren ivmesi ÷ fren gücü; en küçüğü
    Teker (hall) hızı şarttır: gazdan tahmin edilen hızla ölçüm yapılmaz. Her değer 3 örnekten."""
    AD = {"hiz": "v_full_mps", "yavaslama": "coast_mps2", "fren": "esc_brake_mps2"}
    N = 3

    def __init__(self, tur, kaydet):
        self.tur, self.kaydet, self.ornek, self.bitti, self.w = tur, kaydet, [], False, collections.deque()
        self.gaz = []
        self.kilit = False                                   # aynı sürüşten bir örnek: hız düşene kadar yenisi alınmaz

    def tick(self, now, p):
        if self.bitti or p.speed_src not in ("wheel", "sim"):      # sim: yalnız telefondan başlatılan ölçümde (zemin.py); --olc benzetimde açılmaz
            return
        v, out = p.v, p.out_t
        faz = self._faz(v, out, p.esc_fwd)
        if not faz:
            self._kapat()
            if abs(v) < 0.15:
                self.kilit = False
            return
        if self.w and abs(out - self.w[-1][2]) > 0.03:       # gaz oynadı: baştan
            self._kapat()
        self.w.append((now, v, out))
        if self.tur == "hiz" and not self.kilit:
            while now - self.w[0][0] > 1.0:
                self.w.popleft()
            vs = [x[1] for x in self.w]
            if now - self.w[0][0] > 0.95 and max(vs) - min(vs) < 0.06 * max(vs) + 0.03:
                self.gaz.append(out)
                self._ekle(sum(vs) / len(vs) / out)
                self.kilit = True

    def _faz(self, v, out, ileri):
        if not ileri:
            return False
        return out >= 0.06 and v > 0.3 if self.tur == "hiz" else abs(out) < 0.005 and v > 0.25 if self.tur == "yavaslama" else out < -0.1 and v > 0.25

    def _kapat(self):
        w, self.w = list(self.w), collections.deque()
        if self.tur == "hiz" or len(w) < 6 or w[0][1] < 0.8 or w[0][1] - w[-1][1] < 0.4:
            return
        w = [x for x in w if x[0] - w[0][0] >= 0.1] or w     # hall ve ESC gecikmesi: ilk 0,1 sn sayılmaz
        dt = w[-1][0] - w[0][0]
        if dt >= 0.08:
            self._ekle((w[0][1] - w[-1][1]) / dt / (1.0 if self.tur == "yavaslama" else abs(sum(x[2] for x in w) / len(w))))

    def _ekle(self, x):
        self.ornek.append(x)
        ad = self.AD[self.tur]
        print(f"  örnek {len(self.ornek)}/{self.N}: {x:.2f} {OLCUM[ad][3]}")
        if len(self.ornek) < self.N:
            return
        if self.tur == "hiz" and max(self.gaz) - min(self.gaz) < 0.03:
            print("  bir kez de belirgin farklı gazla sür (ör. çubuk yarıda)")
            return
        self.bitti = True
        self.kaydet(ad, round(self._tam_gaz() if self.tur == "hiz" else min(self.ornek), 2))

    def _tam_gaz(self):
        n, vs = len(self.gaz), [o * g for o, g in zip(self.ornek, self.gaz)]
        go, vo = sum(self.gaz) / n, sum(vs) / n
        egim = sum((g - go) * (v - vo) for g, v in zip(self.gaz, vs)) / sum((g - go) ** 2 for g in self.gaz)
        return max(max(self.ornek), vo + egim * (1 - go))


OLC_ANLAT = {
    "hiz": "En az 15 m boş, düz yol. Gazı sabit tut (hız oturunca 1 sn daha), dur. En az üç kez; biri belirgin farklı gazla (ör. çubuk yarıda).",
    "yavaslama": "Araç en az 1 m/sn'ye (yürüyüş hızı) çıksın, gazı tamamen bırak, kendi dursun. Üç kez, düz zeminde.",
    "fren": "Önce tekerler havada ESC'nin 'ileri / fren / geri' kipinde olduğunu gör. Araç en az 1 m/sn'ye çıksın, gazı tam geri çek, dursun. Üç kez.",
}


def config_kaydet(path, ad, v, profil=None):
    """Ölçülen değer araca aittir: araclar/<ad>.json'a yazılır (arac.olcum_yeri). path: config.json, profil: araç adı."""
    try:
        if ad not in OLCUM:
            raise ValueError(f"{ad} bilinmiyor. Yazılabilenler: {', '.join(OLCUM)}")
        path = arac.olcum_yeri(path, ad, OLCUM[ad][0], profil)
        yedek = config_yaz(path, {ad: v})
    except (OSError, ValueError) as exc:
        print(f"  ✗ kaydedilmedi: {exc}")
        return False
    print(f"  ✓ {OLCUM[ad][4]}: {v} {OLCUM[ad][3]} → {path.name} (yedek: {yedek.name}). Sunucu yeniden başlayınca geçerli olur")
    return True


def tool_yaz(path, metin, profil=None):
    """--yaz ad=değer: başka yolla (telefon kronometresi, video) ölçülmüş değeri sınır denetiminden geçirip yazar."""
    ad, _, v = metin.partition("=")
    try:
        x = float(v.replace(",", "."))
    except ValueError:
        print("Biçim: --yaz ad=değer. Adlar: " + ", ".join(f"{k} ({o[4]}, {o[3]})" for k, o in OLCUM.items()))
        return 1
    return 0 if config_kaydet(path, ad.strip(), int(x) if x == int(x) and OLCUM.get(ad.strip(), (0, 0, 0, ""))[3] == "µs" else x, profil) else 1


def tool_olc_direksiyon(cfg, path):
    """Direksiyonu canlı ortalar: gaz hep nötr."""
    pca = tool_pwm(cfg)
    ch, us = cfg["pca_channels"]["steer"], int(cfg["steer_center_us"])
    lo, hi = OLCUM["steer_center_us"][1:3]
    pca.pulse_us(cfg["pca_channels"]["esc"], cfg["esc_neutral_us"])
    print("Tekerler havada. Sayı yaz: 10 sağa, -10 sola kaydırır (µs). k: kaydet, q: kaydetmeden çık.")
    while True:
        pca.pulse_us(ch, us)
        x = input(f"  orta {us} µs > ").strip().lower().replace(",", ".")
        if x == "k":
            return 0 if config_kaydet(path, "steer_center_us", us, cfg["arac"]) else 1
        if x == "q":
            return 0
        try:
            us = int(max(lo, min(hi, us + max(-50, min(50, int(float(x)))))))
        except ValueError:
            print("  Sayı, k ya da q yaz")


def tool_olc_park(cfg, path, tur):
    """cinlama: önü boşken en uzun ortalama çınlama × 1,3 → ring_limit_us. mesafe: bilinen uzaklıkta fazla okuma → duzelt_m."""
    if not uses_bridge(cfg):
        sys.exit("Park sensörleri ANA KART köprüsü ister (leds.transport can, can.interface kopru)")
    b = EspBridge(cfg)
    if not b.wait_ready(8):
        sys.exit(kart_yok_metni(b) or "ANA KART USB'de yok: kabloyu ve beslemeyi kontrol et")
    ham = copy.deepcopy(cfg)
    ham["park_sensors"]["duzelt_m"] = 0.0
    link = ZoneLink(ham, [len(c) for c in led_layout(cfg["leds"]["counts"])], bus=b)
    link.set_state(locked=True)
    try:
        if tur == "cinlama":
            input("Bütün park sensörlerinin önü en az 1,5 m boş ve kuru olsun, sonra Enter… ")
            en = {}
            end = time.monotonic() + 10
            while time.monotonic() < end:
                for zl, z in link.z.items():
                    if z["online"] and z["park_stat"] and z["park_stat"]["ok"] and z["park_stat"]["ring_us"]:
                        en[zl] = max(en.get(zl, 0), z["park_stat"]["ring_us"])
                time.sleep(0.1)
            if not en:
                print("  ✗ hiçbir sensör çınlama bildirmedi: sensörler takılı mı?")
                return 1
            print("  en uzun ortalama çınlama: " + ", ".join(f"{ZONE_NAMES[z]} {v} µs" for z, v in en.items()))
            if max(en.values()) >= 2550:
                print("  ✗ çınlama ölçü aralığının üstünde: sensör ıslak, kirli ya da önü kapalı olabilir. Kaydedilmedi")
                return 1
            return 0 if config_kaydet(path, "ring_limit_us", int(round(max(en.values()) * 1.3, -1)), cfg["arac"]) else 1
        sid = input("Sensörün adı (ör. F2): ").strip().upper()
        dizi = ParkArray(ham, link=link)
        if sid not in dizi.units:
            print("  ✗ böyle bir sensör yok: " + ", ".join(dizi.units))
            return 1
        fark = []
        for cm in (50, 100):
            input(f"Sensör yüzünden tam {cm} cm uzağa, karşısına düz levha koy, sonra Enter… ")
            xs = []
            for _ in range(30):
                dizi.update()
                if dizi.units[sid]["st"] == "ok":
                    xs.append(dizi.units[sid]["d"])
                time.sleep(0.05)
            if len(xs) < 20:
                print("  ✗ ölçüm kararsız: levhayı dik tut, yeniden dene")
                return 1
            fark.append(sorted(xs)[len(xs) // 2] - cm / 100)
            print(f"  okunan {100 * (cm / 100 + fark[-1]):.1f} cm, fark {100 * fark[-1]:+.1f} cm")
        if max(fark) > 0.10 or min(fark) < -0.05:
            print("  ✗ fark beklenenden büyük: mesafeyi ve sensörü kontrol et. Kaydedilmedi")
            return 1
        return 0 if config_kaydet(path, "duzelt_m", round(max(0.0, max(fark)) + 0.005, 3), cfg["arac"]) else 1   # 5 mm pay
    except (KeyboardInterrupt, EOFError):
        return 1
    finally:
        link.close()


def tool_calibrate_esc(cfg):
    pca = tool_pwm(cfg)
    ch, n, r = cfg["pca_channels"]["esc"], cfg["esc_neutral_us"], cfg["esc_range_us"]
    print("ESC kalibrasyonu. Tekerlekler HAVADA olmalı.\n")
    pca.pulse_us(ch, n)
    input(f"1) Nötr ({n} µs) veriliyor. ESC'yi kendi kılavuzundaki kalibrasyon moduna al, sonra Enter… ")
    pca.pulse_us(ch, n + r)
    input(f"2) Tam ileri ({n + r} µs). ESC bip/ışıkla onaylayınca Enter… ")
    pca.pulse_us(ch, n - r)
    input(f"3) Tam geri ({n - r} µs). ESC onaylayınca Enter… ")
    pca.pulse_us(ch, n)
    print("4) Nötre döndü. Kalibrasyon bitti.")
    print("   ESC'nin çalışma modu 'ileri/fren/geri' olmalı: asistan ileri giderken eksi sinyalle frenler.")


def main():
    ap = argparse.ArgumentParser(description="Zifyr kumanda sunucusu")
    ap.add_argument("--config", default=str(HERE / "config.json"))
    ap.add_argument("--arac", metavar="AD", help="araç profili: araclar/AD.json (config.json'daki \"arac\" yerine)")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--sim", action="store_true", help="donanım yok: çıkışları ekrana yaz")
    ap.add_argument("--no-camera", action="store_true")
    ap.add_argument("--kir-sahne", action="store_true", help="--sim ile: kirletilebilen çizilmiş kamera görüntüsü (Pillow ister)")
    ap.add_argument("--isaret-sahne", choices=("takip", "tur", "cizgi", "av", "bahce", "park", "levha", "oda", "slalom", "pit", "kapi"), help="--sim ile: işaretli yapay kamera görüntüsü")
    ap.add_argument("--sim-kamera", action="store_true", help="--sim ile: yapay ön ve arka kamera (Pillow ister)")
    ap.add_argument("--no-gamepad", action="store_true")
    ap.add_argument("--no-sound", action="store_true")
    ap.add_argument("--sim-ses", action="store_true", help="--sim ile: hoparlör takılı sayılır, sesi telefon çalar (numpy ister)")
    ap.add_argument("--debug-gamepad", action="store_true", help="kolun ham olaylarını yaz")
    ap.add_argument("--size", default="640x480")
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--flip", action="store_true", help="kamera ters takıldıysa 180° çevir")
    ap.add_argument("--cert")
    ap.add_argument("--key")
    ap.add_argument("--check", action="store_true", help="donanım öz testi")
    ap.add_argument("--center-servo", action="store_true", help="servoyu ortada tut")
    ap.add_argument("--calibrate-esc", action="store_true", help="ESC kalibrasyon sinyalleri")
    ap.add_argument("--ilk-deneme", action="store_true", help="ilk deneme kipi: gaz en çok %%15, park sensörü şart değil (config: ilk_deneme.acik)")
    ap.add_argument("--olc", choices=["direksiyon", "hiz", "yavaslama", "fren", "cinlama", "mesafe"], help="ölç ve araç profiline yaz (yedek alınır)")
    ap.add_argument("--yaz", metavar="AD=DEĞER", help="ölçülmüş değeri araç profiline yaz, ör. v_full_mps=9.4")
    ap.add_argument("--eslestir", action="store_true", help="yeni sahip telefonu için tek kullanımlık kod aç")
    ap.add_argument("--yetkisiz", action="store_true", help="yalnız --sim ile: giriş istemez, yalnız bu bilgisayardan açılır")
    ap.add_argument("--guc-kes", type=int, metavar="SN", help="ANA KART SN sonra gücü kessin (kapanış betiği)")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    if args.yaz:
        return sys.exit(tool_yaz(args.config, args.yaz, args.arac))
    try:
        cfg = load_config(args.config, args.arac)
    except ValueError as exc:
        sys.exit(f"Ayar hatası: {exc}")
    log.info("Araç: %s (araclar/%s.json)", cfg["kimlik"]["ad"], cfg["arac"])
    if args.sim or arac.alt_klasor(cfg):                     # benzetimin ve her aracın öğrendikleri gerçek Zifyr'inkine karışmasın
        os.environ.setdefault("ZIFYR_VERI", str(HERE / ("veri-benzetim" if args.sim else "veri") / arac.alt_klasor(cfg)))
    if args.sim and args.sim_ses:
        cfg["opsiyon"]["ses"] = True
    if args.sim:
        cfg["kapisma"].update(radyo=True, ir_alici=True)     # benzetimin ön kartı oyun yazılımıyla gelir
    if args.sim:                                             # benzetimin fiziği config'teki değerlerle kurulu: ölçülmüş sayılır
        cfg["olculdu"], cfg["ilk_deneme"]["acik"] = {ad: "benzetim" for ad in OLCUM}, False
    if args.ilk_deneme:
        cfg["ilk_deneme"]["acik"] = True
    if cfg["drive"] == "yok" and (args.olc or args.center_servo or args.calibrate_esc):
        sys.exit(f"{cfg['kimlik']['ad']}: bu araçta sürüş çıkışı yok, ölçülecek ya da ayarlanacak bir şey yok")
    if args.olc == "direksiyon":
        return sys.exit(tool_olc_direksiyon(cfg, args.config))
    if args.olc in ("cinlama", "mesafe"):
        return sys.exit(tool_olc_park(cfg, args.config, args.olc))
    if args.guc_kes is not None:
        return sys.exit(tool_power_off(cfg, args.guc_kes))
    if args.check:
        return tool_check(cfg)
    if args.center_servo:
        return tool_center_servo(cfg)
    if args.calibrate_esc:
        return tool_calibrate_esc(cfg)

    if args.eslestir:
        from misafir import kod_iste
        return kod_iste()
    if args.yetkisiz and not args.sim:
        ap.error("--yetkisiz yalnız --sim ile kullanılır")

    from aiohttp import web
    ssl_ctx = None
    if args.cert and args.key:
        ssl_ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        ssl_ctx.load_cert_chain(args.cert, args.key)
    log.info("Sürüş ekranı: %s://zifyr.local:%d", "https" if ssl_ctx else "http", args.port)
    web.run_app(build_app(args, cfg), host="127.0.0.1" if args.yetkisiz else None, port=args.port, ssl_context=ssl_ctx, print=None,
                shutdown_timeout=KAPANIS_S)


if __name__ == "__main__":
    main()
