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
    arka akstaki hall sensörüyle gerçek hız ve kilometre.
  * Park modu: kuyruktaki füme camın arkasındaki kamera, rehber çizgileri ve mesafeye göre hızlanan bip.
  * http://zifyr.local:8080 adresinde gösterge paneli: ön/arka kamera, hız, batarya, tüketim,
    harita, park radarı, eğim göstergesi, şarj kartı (manyetik port: evre, sınır, port ışığı, kapak).
  * Başlat / Durdur (güç durumu: off / boot / on / shut): kapalıyken sürüş kilitli, ışıklar kilit nabzında.
  * Güvenlik: tarayıcı komutu 0,5 sn gelmezse, kol koparsa ya da kilit açıksa araç durur;
    açılışta ESC 2 sn nötrde bekler; batarya kesme geriliminin altına inince güç sınırlanır.

Komutlar:
  python3 zifyr.py                 sunucu (servis bunu çalıştırır)
  python3 zifyr.py --sim           donanımsız deneme: önde sanal duvar, asistan kademeleri günlüğe yazılır
  python3 zifyr.py --check         donanım öz testi
  python3 zifyr.py --center-servo  servoyu ortala (kolu takarken)
  python3 zifyr.py --calibrate-esc ESC'ye nötr / tam ileri / tam geri sinyali ver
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
import ssl
import subprocess
import threading
import time
from pathlib import Path

log = logging.getLogger("zifyr")
HERE = Path(__file__).resolve().parent

# --- Varsayılan ayarlar (config.json bunların üstüne yazar) -------------------
DEFAULTS = {
    # Başlangıçta takılmayan parçalar (mimari-tur3.md § 2b). Aynı adlar: elektrik/netlist.json, blender/v3/moduller.json.
    # false: bölge kartları o pimi okumaz / sürmez; panelde düğmesi, satırı, arıza kodu ve otomatik kuralı yoktur.
    "opsiyon": {"sht40": False, "su": False, "kapak_algi": False, "sarj_kapak_servo": False,
                "yuzgec_servo": False, "hava_freni": False, "kalkan": False, "ses": False},
    "drive": "car",                 # car: servo + ESC (1:8 GT şasi) | tank: TB6612 + 4 TT motor
    "modes": [                      # ileri güç sınırları; D-pad / 1-2-3 ile seçilir
        {"name": "Garaj", "limit": 0.15},
        {"name": "Sokak", "limit": 0.30},
        {"name": "Zifiri", "limit": 0.55},
    ],
    "default_mode": 0,
    "boost_extra": 0.15,            # turbo basılıyken eklenen güç
    "reverse_limit": 0.45,
    "steer_center_us": 1500, "steer_range_us": 400, "steer_invert": False,
    "steer_expo": 0.35,             # orta bölgede hassas direksiyon
    "steer_speed_reduction": 0.30,  # hızlanınca direksiyon açısını azalt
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
    # transport: esp32 = tek ESP32-S3 ışık denetleyicisi (USB) | can = üç bölge kartı (aşağıdaki "can" bölümü)
    "leds": {"port": "auto", "transport": "esp32",
             "lines": [{"name": "A", "chains": [0, 1], "max_amps": 8.0},
                       {"name": "B", "chains": [2, 3], "max_amps": 12.0}],
             "counts": {"v": 26, "intake": 18, "hood": [6, 6, 6, 6, 4], "gill": 6, "sill": 18, "fin": 20,
                        "tail_center": 21, "tail_chamfer": 4, "tail_tri": [0, 0]}},
    "lights": {"wake": True, "idle_after_s": 6.0, "drl": 0.35, "tail": 0.15},
    # Bölge kartları (leds.transport = can). interface: kopru = ANA KART'taki ESP32-S3 USB ↔ CAN köprüsü (bridge_port: auto ya da
    # /dev/serial/by-id/...); direksiyon, ESC, GPS, IMU, hall ve pil ölçümü de oradan gelir. socketcan = Pi'ye bağlı MCP2515 +
    # PCA9685 (yedek yol B). CAN 500 kbit/s. led_fps: hedef kare hızı;
    # led_budget: LED karelerinin kullanabileceği bant payı (aşılırsa kare atlanır); keyframe_s: tam kare yenileme aralığı;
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
    "park_sensors": {"range_m": 1.5, "slice_ms": 12.5, "timeout_s": 0.2, "timeout_locks_drive": True, "alternate": True, "jitter": True},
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
    "camera": "auto",               # auto | csi | usb
    "usb_device": "",               # boşsa ilk UVC kamera; sabit olsun diye /dev/v4l/by-path/... yaz
    "usb_copy": False,              # True: kameranın MJPEG'ini olduğu gibi aktar (daha az işlemci)
    "rear_camera": "auto",          # auto: ikinci UVC kamera | "" kapalı | /dev/v4l/by-path/...
    "rear_flip": False,
    # Park modu: arka kamera görüntüsüne çizilen yer çizgileri için kameranın konumu
    "park": {"auto": True, "reverse_limit": 0.12, "forward_limit": 0.15,
             "cam_height_m": 0.096, "cam_tilt_deg": 15, "cam_hfov_deg": 110, "beep": True},
    # ESP32 sensör kutusu: USB seri, satır başına bir JSON
    "esp32": {"port": "auto", "baud": 115200, "pulses_per_rev": 2, "wheel_d_m": 0.100},
    # Konum / eğim / tekerlek hızının geldiği yol. source: usb = ESP32 sensör kutusu | kart = ANA KART üstündeki ICM-42688-P
    # (I2C), MAX-M10S (UART) ve GÜÇ KARTI'ndan gelen hall hattı (GPIO) | kopru = ANA KART ESP32'si (MPU-6050, GPS, hall)
    # | auto = leds.transport "can" değilse usb; can.interface "kopru" ise kopru, değilse kart.
    # gnss_baud: sırayla denenir (modülün açılış hızı yazılım sürümüne göre değişebilir). hall_pin: BCM, düşen kenar.
    "nav": {"source": "auto", "imu_address": 104, "gnss_port": "/dev/ttyAMA0", "gnss_baud": [38400, 9600, 115200], "hall_pin": 17},
    "sound": True, "volume": 0.35,
    "battery_cells": 3, "low_cell_v": 3.5, "cutoff_cell_v": 3.3,
    # I2S pinleriyle çakışmasın diye: 4, 7–13, 20, 22, 25 (tank yapısında şarj fiş pimi 22'yi kullanma)
    "tank": {"pwma": 12, "ain1": 22, "ain2": 25, "pwmb": 13, "bin1": 20, "bin2": 4, "stby": 7,
             "head": 8, "brake": 9, "accent": 10, "max_duty": 0.6},
}
DEADZONE = 0.10
WS_TIMEOUT = 0.5
ARM_SECONDS = 2.0


def load_config(path):
    cfg = copy.deepcopy(DEFAULTS)
    if path and Path(path).exists():
        user = json.loads(Path(path).read_text(encoding="utf-8"))
        for k, v in user.items():
            if k.startswith("_"):
                continue
            if k == "assist" and isinstance(v, bool):        # eski config.json: "assist": true
                cfg[k]["enabled"] = v
            elif isinstance(v, dict) and isinstance(cfg.get(k), dict):
                _merge(cfg[k], v)
            else:
                cfg[k] = v
    if set(cfg["opsiyon"]) != set(OPSIYONLAR) or not all(isinstance(v, bool) for v in cfg["opsiyon"].values()):
        raise ValueError("config.json → opsiyon: yalnız " + ", ".join(OPSIYONLAR) + " (true / false)")
    if any("trig" in u or "zone" not in u for u in cfg["sonars"]):
        raise ValueError("config.json → sonars eski GPIO biçiminde (trig / echo). Yeni biçim: id, zone, ch, f, r, a "
                         "(park-sensorleri.md § 7); satırı silersen varsayılan 12 sensör kullanılır.")
    return cfg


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
        s = -s if c["steer_invert"] else s
        t = -t if c["esc_invert"] else t
        self.pca.pulse_us(self.ch["steer"], c["steer_center_us"] + s * c["steer_range_us"])
        self.pca.pulse_us(self.ch["esc"], c["esc_neutral_us"] + t * c["esc_range_us"])

    def neutral(self):
        self.pca.pulse_us(self.ch["steer"], self.cfg["steer_center_us"])
        self.pca.pulse_us(self.ch["esc"], self.cfg["esc_neutral_us"])

    def close(self):
        self.neutral()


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
    Viraj (yavaş): dönülen tarafın V kolu tam beyaz, ön ve arka pahta sıralı amber sinyal.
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

    def set_user(self, d):
        """Sürüş ekranından gelen ışık ayarı: doğrula, uygula, diske yaz."""
        was = self.user["power"]
        self.user = sanitize_led_user(d, set(self.keys))
        if self.user["power"] and not was:
            self.wake()
        try:
            tmp = self.user_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.user))
            tmp.replace(self.user_path)
        except OSError as exc:
            log.warning("Işık ayarı kaydedilemedi: %s", exc)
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
        cside = (1 if p["s"] > 0 else -1) if abs(p["s"]) > 0.55 and abs(p["v"]) < 1.2 else 0
        sig = (now * 1.4) % 1.0                 # sıralı sinyal evresi (0,7 sn)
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
                    if t <= V_SPLIT:
                        col = WHITE
                    else:
                        k = (t - V_SPLIT) / (1 - V_SPLIT)
                        col = AMBER if (sig < 0.8 and k < sig * 1.25) else _scale(WHITE, drl * 0.3)
            elif zone == "intake":
                urg = p["stage"] in ("brake", "stop", "slow") or p["battery"] in ("low", "cutoff")
                if p["stage"] in ("brake", "stop"):
                    col = _scale(AMBER, 1.0 if int(now * 10) % 2 else 0.15)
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
                                 (1.0 if b == 0 or (now % (b + 0.07)) < 0.07 + b * 0.4 else 0.2))
                else:
                    col = _scale(RED, tail)
                if rev and abs(u) < 0.25:
                    col = _scale(WHITE, 0.9)
                    urg = True
                if cside and side == cside and k >= 0:
                    col = AMBER if (sig < 0.8 and k < sig * 1.25) else _scale(RED, tail * 0.5)
                    urg = True
            if zone not in ("intake",) and not (zone == "tail" and (p["brake"] or flash)):
                col = _scale(col, dim)
            col = self._user_color(idx, zone, col, urg, now)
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
    paths += [str(p) for p in sorted(Path("/dev").glob("ttyACM*"))]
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
ZONE_IDS = {"F": 1, "M": 2, "R": 3}
ZONE_NAMES = {"F": "Ön", "M": "Orta", "R": "Arka"}
ID_ESTOP, ID_MODE_CMD, ID_DRIVE_LOCK = 0x000, 0x008, 0x010
ID_HEARTBEAT, ID_SERVO_CMD, ID_SERVO_CFG, ID_OUTPUT_CMD, ID_PARK_CMD = 0x100, 0x108, 0x110, 0x118, 0x120
ID_INPUT_EVT, ID_PARK_DIST = 0x200, 0x208
ID_LED_BEGIN, ID_LED_DATA, ID_LED_SYNC, ID_LED_FX = 0x300, 0x308, 0x310, 0x318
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


def opsiyon_bit(ops):
    return sum(1 << i for i, ad in enumerate(OPSIYONLAR) if ops.get(ad))


CHARGE_TEXT = {"none": "takılı değil", "connected": "bağlandı", "charging": "şarj oluyor", "limit": "sınıra ulaşıldı, fişi çek",
               "full": "doldu", "fault": "şarj hatası"}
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
                    "absent": "panel takılı değil", "lost": "veri yok"}
# Panel kontakları (yaylı pim blokları): bölge → (bit, kontak, panel, o paneldeki park kanalları). harita.h PANELS ile aynı.
CAN_PANELS = {
    "F": ((0, "K_PFL", "ön tampon (ışık)", ()), (1, "K_PFR", "ön tampon (sensörler)", (0, 1, 2, 3))),
    "M": ((0, "K_L2", "kaput", ()), (1, "K_L3L", "sol yan panel", (0, 1)), (2, "K_L3R", "sağ yan panel", (2, 3)),
          (3, "K_FAN", "köprü kanalı (fan)", ())),
    "R": ((0, "K_L4", "arka taşıyıcı", ()), (1, "K_FL", "sol yüzgeç", ()), (2, "K_FR", "sağ yüzgeç", ()),
          (3, "K_RL", "arka tampon sol", (0, 1)), (4, "K_RR", "arka tampon sağ", (2, 3))),
}
# Şarj portu ışık halkası (ZONE_R LED3, 8 piksel; 288 piksellik sıranın dışında). OUTPUT_CMD çıkış 3'ün değeri.
CR_OFF, CR_DOOR, CR_CONNECTED, CR_CHARGING, CR_FULL, CR_FAULT = range(6)
RING_PX = 8
RING_TEXT = ("sönük", "beyaz", "mavi", "yeşil nabız", "sabit yeşil", "amber")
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
    "P-012": ("Pil sıcak (> 55 °C)", "U"),
    "P-021": ("Aşırı akım (sınırın üstünde 2 sn)", "U"), "P-030": ("Motor sürücüsü hazır değil", "K"),
    "P-031": ("Gaz var, teker dönmüyor", "K"), "P-040": ("Pi beslemesi düşük", "U"), "P-041": ("Pi sıcak (> 80 °C)", "U"),
    "P-050": ("LED hattı A akım sınırına takıldı", "B"), "P-051": ("LED hattı B akım sınırına takıldı", "B"),
    "P-052": ("Servo hattı 6 V yok", "K"),
    "P-061": ("Ön kart sıcak (> 60 °C)", "U"), "P-062": ("Orta kart sıcak (> 60 °C)", "U"), "P-063": ("Arka kart sıcak (> 60 °C)", "U"),
    "P-064": ("Ön kart çok sıcak (> 75 °C): sürüş kilitli", "K"), "P-065": ("Orta kart çok sıcak (> 75 °C): sürüş kilitli", "K"),
    "P-066": ("Arka kart çok sıcak (> 75 °C): sürüş kilitli", "K"),
    "P-067": ("Ön fan dönmüyor", "U"), "P-068": ("Orta fan dönmüyor", "U"), "P-069": ("Arka fan dönmüyor", "U"),
    "P-071": ("Şarj kablosu takılı: sürüş kilitli", "B"), "P-072": ("Çıkış havası sıcak (> 45 °C): LED parlaklığı kısıldı", "B"),
    "P-073": ("Şarj hatası: gerilim ya da sıcaklık sınır dışı, fişi çek", "U"),
    "P-080": ("Ön sıcaklık sensörü yok", "U"), "P-081": ("Orta sıcaklık sensörü yok", "U"), "P-082": ("Arka sıcaklık sensörü yok", "U"),
    "C-010": ("Direksiyon servosu yanıt vermiyor", "K"),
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
    "C-031": ("Sol yan mesafe sensörü yok", "U"), "C-032": ("Sağ yan mesafe sensörü yok", "U"), "C-040": ("LiDAR verisi yok", "U"),
    "C-051": ("Ön kamera yok", "U"), "C-052": ("Arka kamera yok", "U"), "C-053": ("Sol kamera yok", "U"), "C-054": ("Sağ kamera yok", "U"),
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
KP_MAX = 240
SURUS_TEXT = ("kapalı", "nötr bekleniyor", "açık")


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
    CELL_DIV = (2, 4, 5)                                     # ADS1115 bölücüleri: B1, B2, B+ (elektrik/kartlar.md)

    def __init__(self, cfg, clock=time.monotonic, thread=True):
        self.cfg, self.clock = cfg, clock
        self.ch, self.neutral_us = cfg["pca_channels"], int(cfg["esc_neutral_us"])
        self.shunt = cfg["shunt_ohm"]
        self.ser = self.port = None
        self.lock = threading.Lock()
        self.rx = collections.deque(maxlen=4096)             # kart → Pi CAN kareleri
        self.buf = bytearray()
        self.steer_us, self.seq = int(cfg["steer_center_us"]), 0
        self.on_nav = self.on_nmea = None
        self.power, self.status = None, None                 # (zaman, alanlar)
        self.bad = 0
        self.closing = False
        self.t0 = clock()
        if thread:
            threading.Thread(target=self._run, daemon=True).start()

    # ---- bağlantı ----
    @property
    def fault(self):
        """ZoneLink.error: bağlantı yoksa neden."""
        if self.status and self.clock() - self.status[0] < 1.0:
            return None
        return None if self.clock() - self.t0 < 2.0 else "ANA KART USB'de yok"

    def _run(self):
        try:
            import serial
        except ImportError:
            log.warning("pyserial yok (sudo apt install python3-serial): ANA KART köprüsü kapalı")
            return
        announced = False
        while not self.closing:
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
        real, ours = os.path.realpath(port), False
        try:
            # DTR / RTS'e dokunma: USB-JTAG arabiriminde bu hatlar kartı sıfırlar
            with serial.Serial(port, 115200, timeout=0.02, write_timeout=0.05, exclusive=True) as ser:
                ser.reset_input_buffer()
                self.buf.clear()
                ser.write(kp_packet(KP_KIM))
                t = self.clock()
                while not self.closing:
                    self.feed(ser.read(max(1, ser.in_waiting)))
                    if not ours and self.status and self.status[0] >= t:
                        ours, self.port, self.ser = True, port, ser
                        SERIAL_CLAIMS[real] = "kopru"
                        log.info("ANA KART bağlı: %s (yazılım %s)", port, self.status[1]["fw"])
                    if self.clock() - (self.status[0] if ours else t) > 1.5:
                        break                                # ses yok: bizim kart değil ya da takıldı
        except (OSError, ValueError, serial.SerialException) as exc:
            if ours:
                log.warning("ANA KART bağlantısı koptu (%s)", exc)
        finally:
            with self.lock:
                self.ser = self.port = None
            if ours:
                SERIAL_CLAIMS.pop(real, None)
        return ours

    def _write(self, pkt):
        with self.lock:
            if self.ser is None:
                return False
            try:
                self.ser.write(pkt)
                return True
            except (OSError, ValueError):                    # SerialTimeoutException da OSError'dır: kart okumuyor
                return False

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
            self.power = (now, p)
        elif kind == KP_DURUM and len(d) >= 12:
            if d[0] != KP_PROTO:
                if not self.status:
                    log.warning("ANA KART köprü sürümü %d, beklenen %d: kart yazılımını güncelle", d[0], KP_PROTO)
                return
            self.status = (now, {"fw": f"{d[1]}.{d[2]}.{d[3]}", "drive": min(d[4], 2), "seq": d[5], "reset": d[6],
                                 "dropped": d[7] | d[8] << 8, "bad": d[9] | d[10] << 8})

    # ---- CAN veri yolu (ZoneLink) ----
    @staticmethod
    def wire(cid):
        """Orta bölgenin kareleri USB'de biter, 500 kbit/s'lik hatta çıkmaz (sıcaklık karesi hariç: öbür kartlar dinler)."""
        return cid & 7 != ZONE_IDS["M"] or cid & 0x7F8 == ID_THERMAL

    def send(self, cid, data):
        data = bytes(data)
        return self._write(kp_packet(KP_CAN, (cid & 0x7FF | len(data) << 12).to_bytes(2, "little") + data))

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

    # ---- sürüş (CarDrive) ----
    def pulse_us(self, ch, us):
        """Direksiyon saklanır, gazla birlikte tek pakette gider."""
        us = int(round(us))
        if ch == self.ch["steer"]:
            self.steer_us = us
        elif ch == self.ch["esc"]:
            self.seq = (self.seq + 1) & 0xFF
            self._write(kp_packet(KP_SURUS, bytes([self.seq, 1]) + b"".join(v.to_bytes(2, "little") for v in (self.steer_us, us, self.neutral_us))))

    # ---- ölçüm (Battery, ChargeSense) ----
    def _p(self, key):
        return self.power[1][key] if self.power and self.clock() - self.power[0] < 1.0 else None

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

    def charge_present(self):
        return self._p("plugged")

    def charge_cut(self):
        return bool(self._p("cut"))

    # ---- kapanış ----
    def power_off(self, delay_s):
        """Kart delay_s sonra PWR_KILL_N'i çeker: Pi'nin kapanması bu sürede bitmiş olmalı."""
        return self._write(kp_packet(KP_KAPAT, bytes([0xB7, 0x4D, int(clamp(delay_s, 5, 120))])))

    def wait_ready(self, timeout):
        end = time.monotonic() + timeout
        while self.status is None and time.monotonic() < end:
            time.sleep(0.05)
        return self.status is not None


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
        self.n = zmap.count[zone]
        self.state, self.paired, self.session = ZS_WAIT, False, 0
        self.estop = self.blackout = self.forced_safe = self.service = False
        self.pi_hb = None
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
        self.park_mute = False                               # deneme: kart PARK_DIST göndermeyi kesti
        self.panel_all = sum(1 << b for b, *_ in CAN_PANELS[zone])
        self.panels, self.panels_known = self.panel_all, 0
        self.ring_cmd, self.ring_until = CR_OFF, 0.0
        self.dtc = {}                                        # kod → [önem, etkin]
        self.lines = {}                                      # ekran (ön): satır → metin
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

    # Deneme kolaylıkları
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
        return out + [PD_SKIP] * (PARK_SLOTS - PARK_CH)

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
            self.paired = data[3] == 0 and data[0] == CAN_PROTO[0]
            self.session = data[2] if self.paired else self.session
            if self.paired:
                self.ops = data[4] if len(data) >= 5 else 0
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
        st = (ZS_ESTOP if self.estop else ZS_BLACKOUT if self.blackout else ZS_WAIT if not self.paired
              else ZS_SAFE if not fresh or self.forced_safe else ZS_SERVICE if self.service else ZS_RUN)
        if st != self.state:
            if st == ZS_RUN:
                self.need_key, self.stream_valid, self.rx, self.staged = True, False, None, None
            self.state, self.hb_now = st, True
        live = self.state in (ZS_RUN, ZS_SERVICE)
        k = "FMR".index(self.zone)
        self._dtc("U-022", not fresh and not self.blackout and (self.paired or now - self.t_boot > 5.0))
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
            self._send(ID_HELLO, bytes([CAN_PROTO[0], CAN_PROTO[1], 0, 1, 0, 1, self.node, 0]))
            self._send(ID_CAPS, bytes([self.n, sum(1 for s in self.map.segments if s[0] == self.zone), sum(map(self.servo_on, self.servo)), 0])
                       + self.map.crc(self.zone).to_bytes(2, "little") + b"\0\0")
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
            self._send(ID_PANEL_STAT, bytes([self.panels, self.panels_known]))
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
        self.ops_bits = opsiyon_bit(self.ops)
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
                      "live": False, "live_at": None, "park": None, "park_at": None, "park_stat": None, "panels": None}
                  for z in ZONE_IDS}
        self.board = bus if isinstance(bus, EspBridge) else None      # pil hücreleri, pil sıcaklığı, şarj fişi
        self.wire = getattr(bus, "wire", lambda cid: True)            # kare CAN hattına çıkıyor mu (bant hesabı)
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
        self.latest = data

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

    def clear_dtcs(self):
        """Kayıtlı kodları siler; nedeni süren (etkin) kodlar kartta kalır ve yeniden bildirilir."""
        with self.lock:
            self._tx(ID_DTC_CMD, bytes([3, 0, 0]))
            for z in self.z.values():
                z["dtc"] = {c: d for c, d in z["dtc"].items() if d["active"]}

    def charge(self, now=None):
        """Şarj durumu (ChargeMonitor.status) ya da None (fiş pimi tanımlı değil)."""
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
                if z["live"] and now - max(z["park_at"] or -1e9, z["live_at"] + 0.3) > t]

    def park_snapshot(self, now=None):
        """Bölge başına son ölçüm: {"raw": [6 ham değer] ya da None (kart yok / veri bayat)}."""
        now = self.clock() if now is None else now
        t = self.pk.get("timeout_s", PARK_TIMEOUT_S)
        with self.lock:
            return {zl: {"raw": z["park"] if z["live"] and z["park_at"] is not None and now - z["park_at"] <= t else None}
                    for zl, z in self.z.items()}

    def panels_missing(self):
        """Takılı olmayan paneller: [(bölge, kontak, ad)]. Arıza değil: kontak bloğu boş."""
        out = []
        for zl, z in self.z.items():
            if z["online"] and z["panels"]:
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

    def drive_lock(self):
        """Sürüşü kilitleyen nedenler (boşsa serbest)."""
        out = []
        ch = self.charge()
        if ch and ch["plugged"]:
            out.append("şarj kablosu takılı")
        if self.error:
            return out + [DTC_TABLE["U-037"][0]]
        if self.pk.get("timeout_locks_drive", True):
            out += [f"park sensörü verisi yok ({ZONE_NAMES[zl].lower()})" for zl in self.park_lost()]
        with self.lock:
            if self.estop:
                out.append("acil durdurma")
            for zl, z in self.z.items():
                if not z["online"]:
                    if self.cc.get("offline_locks_drive", True):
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
            out += [{"code": park_dtc(zl, c), "zone": zl} for c in range(PARK_CH)]
        if self.ops["sht40"] and self.led_ceiling() < 1.0:
            out.append({"code": "P-072", "zone": "R"})
        if self.board is not None and (self.board.batt_temp() or 0) > 55:
            out.append({"code": "P-012", "zone": None})
        with self.lock:
            if self.error:
                out.append({"code": "U-037", "zone": None})
            for i, (zl, z) in enumerate(self.z.items()):
                if not z["online"] and self.error is None and self.clock() - self.t0 > 2.0:
                    out.append({"code": f"U-03{1 + i}", "zone": None})
                if z["reject"]:
                    out.append({"code": "U-035" if z["reject"] == "version" else "U-036", "zone": zl})
                if z["online"]:
                    out += [{"code": dtc_decode(c), "zone": zl, "sev": _SEV[d["sev"]]} for c, d in z["dtc"].items() if d["active"]]
        for d in out:
            text, sev = DTC_TABLE.get(d["code"], ("Bilinmeyen kod", "U"))
            d["text"], d["sev"] = text, d.get("sev", sev)
        return sorted(out, key=lambda d: (sev_rank[d["sev"]], d["code"]))

    def dtc_past(self):
        """Nedeni geçmiş ama silinmemiş kodlar (panelde "Geçmiş"; dtcClear bunları siler)."""
        with self.lock:
            return [{"code": k, "zone": zl, "text": DTC_TABLE.get(k, ("Bilinmeyen kod", "U"))[0]}
                    for zl, z in self.z.items() for k in sorted(dtc_decode(c) for c, d in z["dtc"].items() if not d["active"])]

    def summary(self):
        with self.lock:
            now = self.clock()
            zones = []
            for zl, z in self.z.items():
                zones.append({
                    "id": zl, "name": ZONE_NAMES[zl], "online": z["online"],
                    "state": ZONE_STATE_TEXT[z["state"]] if z["online"] and z["state"] < len(ZONE_STATE_TEXT) else None,
                    "temp": z["temp"], **({"air": z["air"]} if self.ops["sht40"] and zl in (AIR_IN_ZONE, AIR_OUT_ZONE) else {}), "fan": None if z["fan"] is None else round(100 * z["fan"] / 255),
                    "rpm": z["rpm"], "fan_fault": bool(z["th"] & (THF_STALL | THF_STALL1)),
                    "fw": z["fw"], "lock": [t for bit, t in LOCK_TEXT.items() if z["lock"] & bit] if z["online"] else [],
                    "fans": CAN_FANS[zl],
                    "missing": [name for bit, _k, name, _c in CAN_PANELS[zl] if not z["panels"][0] >> bit & 1] if z["online"] and z["panels"] else [],
                })
            self._trim(now)
            return {"ok": self.error is None, "kopru": self.board is not None, "bus": getattr(self.bus, "name", None), "error": self.error, "zones": zones,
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
                    log.warning("%s bölge kartı yanıt vermiyor", ZONE_NAMES[zl])
            if self.pi["state"] == PS_BOOT:
                self.pi["state"] = PS_RUN
            if self.t_hb is None or now - self.t_hb >= CAN_PI_HB_S:
                self.t_hb = now
                self._heartbeat(now)
            self._servos(now)
            self._display(now)
            self._park(now)
            self._ring(now)
            if self.fan_boost and now - self._t_fan >= 1.0:   # 3 sn ömürlü: Pi susarsa kartlar kendi eğrisine döner
                self._t_fan = now
                self._tx(ID_OUTPUT_CMD, bytes([OUT_FAN, 255]) + (3000).to_bytes(2, "little"))
            budget = self.cc["bitrate"] * self.cc["led_budget"]
            self.tokens = min(budget * 0.15, self.tokens + budget * (now - (self.t_tok if self.t_tok is not None else now)))
            self.t_tok = now
            if self.latest is not None and (force_led or self.t_led is None or now - self.t_led >= 1.0 / self.cc["led_fps"] - 1e-4):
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
            reject = "version" if proto[0] != CAN_PROTO[0] else "map" if (z["caps"]["crc"] != self.map.crc(zl) or d[0] != self.map.count[zl]) else None
            if reject and reject != z["reject"]:
                log.warning("%s bölge kartı uyumsuz (%s): protokol %d.%d, harita %04x / beklenen %04x", ZONE_NAMES[zl],
                            "sürüm" if reject == "version" else "LED haritası", proto[0], proto[1], z["caps"]["crc"], self.map.crc(zl))
            z["reject"] = reject
            # Harita uyuşmazlığında kart eşleşir (servo, giriş, telemetri çalışır) ama o bölgeye kare gönderilmez
            self._tx(ID_PAIR + node, bytes([CAN_PROTO[0], CAN_PROTO[1], self.session, 1 if reject == "version" else 0, self.ops_bits]))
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

    def _ring(self, now):
        """Şarj portu ışık halkası (arka kart, LED3): durum 3 sn ömürlü yazılır, sn'de bir yenilenir. Fiş yokken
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
    200 ms'dir veri yok). Bilinmeyen = skip / fault / absent / lost: asistan o yönü göremez."""
    UNKNOWN = ("skip", "fault", "absent", "lost")

    def __init__(self, cfg, link=None, sim=False):
        self.range = cfg["park_sensors"]["range_m"]
        self.units = {u["id"]: dict(u, g=park_group(u), d=None, st="lost") for u in cfg["sonars"]}
        self.link, self.sim = link, sim
        self.sim_pos = 0.0
        self.direction = 1
        self.lost = []                                       # verisi gelmeyen bölgeler

    @property
    def available(self):
        return self.sim or (self.link is not None and self.link.bus is not None)

    def update(self, now=None):
        """Bölge kartlarından gelen son ölçümleri sensörlere dağıtır."""
        if self.link is None:
            return
        snap = self.link.park_snapshot(now)
        self.lost = [zl for zl, s in snap.items() if s["raw"] is None]
        for u in self.units.values():
            raw = snap.get(u["zone"], {}).get("raw")
            if raw is None:
                u["d"], u["st"] = None, "lost"
            else:
                u["d"], u["st"] = park_value(raw[u["ch"]])

    def set(self, values):
        """Benzetim / deneme: {id: mesafe m | None (açık) | durum adı}. CAN benzetimi varsa kartın dönüştürücüsüne yazar."""
        zones = {z.zone: z for z in getattr(getattr(self.link, "bus", None), "zones", [])}
        for k, d in values.items():
            u = self.units[k]
            if not isinstance(d, str) and d is not None and d > self.range:
                d = None                                     # menzil dışı: yankı yok
            if u["zone"] in zones:
                zones[u["zone"]].park[u["ch"]] = d
            elif isinstance(d, str):
                u["d"], u["st"] = (None, d)
            else:
                u["d"], u["st"] = (None, "clear") if d is None or d > self.range else (round(d, 3), "ok")

    def sim_step(self, v, dt):
        """--sim: aracın burnunun 2,6 m önünde sanal duvar. Asistan durdurursa geri çekil, duvar yeniden gelir."""
        self.sim_pos += v * dt
        if self.sim_pos < -0.5 or self.sim_pos > 2.6:
            self.sim_pos = 0.0
        wall = 2.6 + 0.455 - self.sim_pos                    # duvarın arka aksa uzaklığı
        self.set({u["id"]: (wall - u["f"] if u["g"] == "front" else None) for u in self.units.values()})

    def unknown(self, group):
        """O yöne bakan sensörlerden ölçemeyenlerin adları."""
        return [u["id"] for u in self.units.values() if u["g"] == group and u["st"] in self.UNKNOWN]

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
        self.g, self.a = cfg["geometry"], cfg["assist"]
        a = self.a
        self.cap, self.brake, self.stage, self.d = 1.0, 0.0, "free", None
        self.near = None                                     # gidiş yönünde koridor dışındaki en yakın engel (m)
        self.side = None                                     # dönüşte iç yan uyarısı: {"id", "d", "side"}
        self.hits, self.points = [], []
        # Sensör menzili güvenli hızı belirler: o mesafede durabileceği hız (1,5 m → ≈ 3,5 m/sn ≈ 13 km/sa)
        room = max(0.1, a["range_m"] - a["stop_m"] - 0.2)
        self.v_safe = math.sqrt(2 * a["firm_mps2"] * room)
        self.v_safe_rev = math.sqrt(2 * a["coast_mps2"] * room)   # geri: fren yok, yalnız kendi yavaşlaması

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
        self.file = os.path.expanduser(c["state_file"]) if c.get("state_file") else None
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
            try:
                os.makedirs(os.path.dirname(self.file), exist_ok=True)
                with open(self.file, "w", encoding="utf-8") as f:
                    json.dump({"limit_pct": pct}, f)
            except OSError as exc:
                log.warning("Şarj sınırı kaydedilemedi (%s)", exc)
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
        self.v = None
        self.pct = None
        self.a = None                   # anlık akım (A), INA226 varsa
        self.a_avg = None               # son ~30 sn ortalaması: kalan süre tahmini için
        self.mah = 0.0                  # açılıştan beri harcanan
        self.state = "unknown"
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
            return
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
                "mah": round(self.mah), "minLeft": r(left, 0)}


class Esp32Link:
    """ESP32 sensör kutusu: USB seriden saniyede 20 JSON satırı.
    GPS (konum, uydu, GPS hızı, rota), MPU-6050 (eğim, yalpa, ivme, dönüş hızı),
    hall sensörü (tekerlek hızı, kilometre). Veri 1 sn gelmezse eski sayılır."""

    def __init__(self, cfg, sim=False):
        self.cfg, self.sim = cfg["esp32"], sim
        self.d = {}
        self.t = -1e9                   # hiç veri gelmedi (0.0, süreç yeni açılmışken taze sayılıyordu)
        self.port = None
        self.track = []                 # son konumlar (harita izi), en fazla 600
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
                "pitch": r("pitch"), "roll": r("roll"), "ax": r("ax", 2), "ay": r("ay", 2), "yawRate": r("gz", 0)}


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
            d.update(fix=1, lat=lat, lon=lon, gspd=float(f[7] or 0) * 0.514444)
            if f[8]:
                d["course"] = float(f[8])
            return True
    except (ValueError, IndexError):
        return False
    return False


class HallCounter:
    """Akstaki mıknatısların darbeleri → hız (m/sn) ve yol (m). Zaman ns; sensör kutusundaki süzgecin aynısı."""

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

    def speed(self, now_ns):
        if self.period is None or now_ns - self.last > 400_000_000:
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

    def update(self, s, dt):
        ax, ay, az, *g = s
        if self.left:
            self.left -= 1
            self.zero = [z + v / self.n for z, v in zip(self.zero, g)]
            return None
        gx, gy, gz = (v - z for v, z in zip(g, self.zero))
        self.pitch = 0.98 * (self.pitch + gy * dt) + 0.02 * math.degrees(math.atan2(-ax, math.hypot(ay, az)))
        self.roll = 0.98 * (self.roll + gx * dt) + 0.02 * math.degrees(math.atan2(ay, az))
        return {"ax": ax, "ay": ay, "az": az, "gz": gz, "pitch": self.pitch, "roll": self.roll}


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
                    if v:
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
            d.update(ws=round(self.hall.speed(now_ns), 2), odo=round(self.hall.odo, 1))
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
            if imu is None:
                self.t_imu = None
                for k in ("ax", "ay", "az", "gz", "pitch", "roll"):
                    self.parts.pop(k, None)
            else:
                dt = 0.01 if self.t_imu is None else min(0.05, max(0.0, now - self.t_imu))
                self.t_imu = now
                v = self.att.update(tuple(x / 8192 for x in imu[:3]) + tuple(x / 65.5 for x in imu[3:]), dt)
                if v:
                    self.parts.update(v)
            n, period, age = hall
            if self.n_last is None or n < self.n_last:       # kart yeniden başladı: sayaç sıfırdan
                self.n_last = 0 if self.n_last is not None else n
            self.n_total += n - self.n_last
            self.n_last = n
            ws = 0.0 if n < 2 or not period or age > 400_000 else self.step / (max(period, age) / 1e6)
            self.parts.update(ws=round(ws, 2), odo=round(self.n_total * self.step, 1))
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


# --- Türbin sesi (numpy + aplay, I2S amfiye) -----------------------------
class Turbine:
    RATE, BLOCK = 22050, 1024

    def __init__(self, cfg, enabled):
        self.volume = cfg["volume"]
        self.level, self.boost, self.on = 0.0, False, cfg["sound"]
        self.beep = None                # park: bip aralığı (sn); 0 = sürekli ton; None = sessiz
        self.available = False
        if not enabled or not shutil.which("aplay"):
            return
        try:
            import numpy  # noqa: F401  (picamera2 ile zaten gelir)
        except ImportError:
            return
        self.available = True
        threading.Thread(target=self._run, daemon=True).start()

    def set(self, level, boost):
        self.level, self.boost = clamp(level, 0, 1), bool(boost)

    def _run(self):
        import numpy as np
        try:
            proc = subprocess.Popen(["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-r", str(self.RATE), "-c", "1"],
                                    stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except OSError as exc:
            log.warning("Ses başlatılamadı: %s", exc)
            return
        phase, f_prev, a_prev, b_prev = 0.0, 140.0, 0.0, 0.0
        kernel = np.ones(8) / 8
        t_abs, beep_ph = 0.0, 0.0
        while True:
            lvl = self.level if self.on else 0.0
            f = f_prev + (140 + 650 * lvl - f_prev) * 0.2
            a = (0.12 + 0.4 * lvl) if self.on else 0.0
            b = 0.7 if (self.on and self.boost) else 0.0
            inc = 2 * np.pi * np.linspace(f_prev, f, self.BLOCK) / self.RATE
            ph = phase + np.cumsum(inc)
            phase = float(ph[-1] % (2 * np.pi))
            whine = 0.55 * np.sin(ph) + 0.25 * np.sin(2.01 * ph) + 0.1 * np.sign(np.sin(0.5 * ph))
            noise = np.convolve(np.random.uniform(-1, 1, self.BLOCK), kernel, mode="same")
            amp = np.linspace(a_prev, a, self.BLOCK)
            jet = np.linspace(b_prev, b, self.BLOCK)
            out = (whine * amp + noise * (0.25 * amp + jet)) * self.volume
            if self.beep is not None:
                # Park bipi: 1,9 kHz, 70 ms; aralık mesafeyle kısalır, en yakında sürekli ton
                tt = t_abs + np.arange(self.BLOCK) / self.RATE
                gate = np.ones(self.BLOCK) if self.beep <= 0 else ((tt % self.beep) < 0.07).astype(float)
                bp = beep_ph + 2 * np.pi * 1900 * np.arange(1, self.BLOCK + 1) / self.RATE
                beep_ph = float(bp[-1] % (2 * np.pi))
                out = out + 0.35 * np.sin(bp) * gate * max(self.volume, 0.25)
            t_abs += self.BLOCK / self.RATE
            f_prev, a_prev, b_prev = f, a, b
            try:
                proc.stdin.write((np.clip(out, -1, 1) * 32767).astype(np.int16).tobytes())
            except (BrokenPipeError, OSError):
                log.warning("Ses çıkışı kapandı")
                return


# --- Sürüş mantığı -----------------------------------------------------------
class Pilot:
    """Tüm girişler buraya gelir; sınırlar, asistan ve güvenlik burada uygulanır."""

    def __init__(self, cfg, drive, lights, sonar, battery, sound, esp=None):
        self.cfg, self.drive, self.lights, self.sonar, self.battery, self.sound = cfg, drive, lights, sonar, battery, sound
        self.esp = esp
        self.ops = cfg["opsiyon"]
        self.park = False               # park modu: arka kamera, düşük güç, bip
        self._park_auto = False         # geri vitese takılınca kendiliğinden açıldı mı
        self.speed_src = "model"
        self.inp = {"t": 0.0, "s": 0.0, "boost": False}
        self.source = None
        self.last_ws = 0.0
        self.mode_i = min(cfg["default_mode"], len(cfg["modes"]) - 1)
        self.assist = cfg["assist"]["enabled"]
        self.pa = PathAssist(cfg)
        self.v = 0.0                    # tahmini hız (m/sn): gaz çıkışından birinci dereceden model
        self.esc_fwd = True             # ESC ileri/fren/geri: ileri giderken eksi sinyal frendir
        self._rev_wait = 0.0
        self._shown, self._shown_at = "free", 0.0
        self.head = False
        self.locked = False
        self.out_t = self.out_s = 0.0
        self.armed_at = time.monotonic() + ARM_SECONDS
        self._brake_until = 0.0
        self.show = LightShow(cfg)
        self.zones = lights if isinstance(lights, ZoneLink) else None      # bölge kartları (CAN); yoksa None
        self.service = False            # servis modu: gaz gitmez, direksiyon ve eklentiler serbest
        self.zone_hold = []             # bölge kartlarından gelen sürüş kilidi nedenleri
        self._airbrake = False
        self.power = PowerState(cfg["power"], time.monotonic())      # Başlat / Durdur
        self.flap = False               # şarj kapağı açık mı (SRV3)
        self.blind = []                 # gidiş yönünde ölçemeyen park sensörleri (hız en düşük mod sınırına iner)
        self.charge = None              # son şarj durumu (ChargeMonitor.status)
        self.notice = None              # panele tek seferlik bildirim: (metin, zaman)
        self._drive_en = False
        self._disp_at = 0.0

    # Girişler
    def command(self, source, t, s, boost):
        self.source = source
        if source == "ws":
            self.last_ws = time.monotonic()
        self.inp = {"t": clamp(t), "s": clamp(s), "boost": bool(boost)}
        self.apply()

    def release(self, reason):
        if abs(self.out_t) > 0.02:
            log.warning("durdu: %s", reason)
        self.inp = {"t": 0.0, "s": 0.0, "boost": False}
        self.source = None
        self.apply()

    def toggle(self, what):
        if what == "head":
            self.head = not self.head
        elif what == "lock":
            self.locked = not self.locked
            if not self.locked:
                self.show.wake()
            log.warning("Araç %s", "KİLİTLİ" if self.locked else "kilidi açık")
        elif what == "assist":
            self.assist = not self.assist
        elif what == "sound" and self.ops["ses"]:
            self.sound.on = not self.sound.on
        elif what == "park":
            self.park, self._park_auto = not self.park, False
            log.info("Park modu %s", "açık" if self.park else "kapalı")
        elif what == "service":
            self.service = not self.service
            log.warning("Servis modu %s", "AÇIK: gaz kilitli" if self.service else "kapalı")
        elif what == "power":
            return self.power_press()
        elif what == "chargeFlap":
            return self.set_flap(not self.flap)
        self.apply()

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
        n = len(self.cfg["modes"])
        self.mode_i = max(0, min(n - 1, index if index is not None else self.mode_i + delta))
        log.info("mod: %s", self.cfg["modes"][self.mode_i]["name"])

    # Çıkış
    def _limit(self, boost):
        cfg = self.cfg
        limit = cfg["modes"][self.mode_i]["limit"] + (cfg["boost_extra"] if boost else 0.0)
        if self.battery.state == "cutoff":
            limit = min(limit, cfg["modes"][0]["limit"])
        return min(limit, 1.0)

    def _direction(self, t):
        return 1 if self.v > 0.05 else -1 if self.v < -0.05 else (-1 if t < 0 else 1)

    def apply(self):
        now, cfg, pa = time.monotonic(), self.cfg, self.pa
        t, s, boost = self.inp["t"], self.inp["s"], self.inp["boost"]
        if self.locked or not self.power.drive_ok:
            t, s, boost = 0.0, 0.0, False
        elif now < self.armed_at or self.service or self.zone_hold:
            t, boost = 0.0, False
        limit = self._limit(boost)
        direction = self._direction(t)
        rev = cfg["reverse_limit"]
        if self.park:
            limit, rev = min(limit, cfg["park"]["forward_limit"]), min(rev, cfg["park"]["reverse_limit"])
        if self.blind:                  # gidiş yönündeki sensörler ölçemiyor: asistan kör, en düşük mod sınırına in
            low = cfg["modes"][0]["limit"]
            limit, rev = (min(limit, low), rev) if direction > 0 else (limit, min(rev, low))
        out = t * limit if t > 0 else t * rev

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

        # ESC sırası: ileri → (eksi = fren) → dur → 0,15 sn nötr → eksi = geri vites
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

        steer = expo(s, cfg["steer_expo"]) * (1 - cfg["steer_speed_reduction"] * abs(out))
        self.out_t, self.out_s = out, steer
        self.drive.set(out, steer)
        self.sound.set(min(1.0, abs(self.v) / (cfg["geometry"]["v_full_mps"] * 0.85)), boost and out > 0.05)

    def _model_speed(self, dt):
        """Hız sensörü yok: ESC çıkışından hız tahmini (3D simülasyondaki fizikle aynı)."""
        out, v, vf = self.out_t, self.v, self.cfg["geometry"]["v_full_mps"]
        if out > 0.02:
            v += max(-3.5, min(4.5, (out * vf - v) / 0.45)) * dt
        elif out < -0.02 and self.esc_fwd:
            v = max(0.0, v + out * self.cfg["assist"]["esc_brake_mps2"] * dt) if v > 0 else v
        elif out < -0.02:
            v += max(-4.5, min(3.5, (out * vf - v) / 0.45)) * dt
        else:
            dv = (0.6 + 0.35 * abs(v)) * dt
            v = 0.0 if abs(v) <= dv else v - math.copysign(dv, v)
        self.v = v

    def tick(self, dt):
        cfg = self.cfg
        self._model_speed(dt)
        # Hall sensörü varsa gerçek hız: model yalnız yönü ve sensör kopunca yedeği verir
        ws = self.esp.wheel_speed() if self.esp and not self.esp.sim else None
        if ws is not None:
            self.v = ws if (self.esc_fwd or ws < 0.03) else -ws
            self.speed_src = "wheel"
        else:
            self.speed_src = "sim" if self.esp and self.esp.sim else "model"
        if self.esp and self.esp.sim:
            self.esp.sim_step(self.v, self.out_s * math.radians(cfg["geometry"]["max_steer_deg"]),
                              cfg["geometry"]["wheelbase_m"], dt)
        self.battery.load = abs(self.out_t)
        # Park: geri vites girince kendiliğinden aç, 1 m'den hızlı ileri gidince kapat
        pk = cfg["park"]
        if pk["auto"] and not self.esc_fwd and not self.park:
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
        self.sonar.update()
        on = self.assist and self.sonar.available
        self.blind = self.sonar.unknown("front" if direction > 0 else "rear") if on else []
        delta = self.out_s * math.radians(cfg["geometry"]["max_steer_deg"])
        # Asistanın karşılaştırdığı sınır geçerli olandır (park, geri vites, Garaj): gaz tavanı oradan aşağı iner
        limit = self._limit(self.inp["boost"]) if direction > 0 else cfg["reverse_limit"]
        if self.park:
            limit = min(limit, cfg["park"]["forward_limit" if direction > 0 else "reverse_limit"])
        if self.blind:
            limit = min(limit, cfg["modes"][0]["limit"])
        prev = self.pa.stage
        stage = self.pa.step(dt, list(self.sonar.units.values()), self.v, delta, direction, limit, on)
        if stage != prev and stage not in ("off", "warn") and prev not in ("warn",):
            log.info("asistan: %s (yolda engel %s, hız %.2f m/sn)", stage,
                     "yok" if self.pa.d is None else f"{self.pa.d:.2f} m", self.v)
        if stage != self._shown and now - self._shown_at > 0.3:   # ekranda titreşmesin
            self._shown, self._shown_at = stage, now
        self.sound.beep = self._beep() if self.park and cfg["park"]["beep"] else None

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
        }
        out = self.show.frame(now, p)
        data = self.show.encode(out)            # akım tahmini sim ve GPIO modunda da ekrana gitsin
        if isinstance(self.lights, (LedStrip, ZoneLink)):
            self.lights.show(data)
        elif isinstance(self.lights, GpioLights):
            self.lights.show_levels(self.show.level)

    def update_zones(self, now):
        """Bölge kartları: girişlerinden gelen olaylar, sürüş kilidi, eklenti servoları, teşhis ekranı."""
        z, cfg = self.zones, self.cfg
        for ev in z.pop_events():
            if ev["input"] == "master" and ev["value"] == 2 and not self.locked:   # ana anahtar düğmesi 2 sn: aracı kilitle
                self.toggle("lock")                                              # (kilidi açmak ve servis modu panelden)
            elif ev["input"] == "master" and ev["value"] == 1 and not self.locked:  # kısa basış: Başlat / Durdur
                self.power_press(now)
            elif ev["input"] == "estop":
                self.locked = True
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
        if now - self._disp_at >= 0.5:
            self._disp_at = now
            b = self.battery.summary()
            volt = "--,- V" if b.get("v") is None else f"{b['v']:.1f} V".replace(".", ",")
            pct = "" if b.get("pct") is None else f"  %{b['pct']}"
            dtcs = z.dtc_list()
            state = ("SERVİS MODU" if self.service else "KİLİTLİ" if self.locked else "KAPALI" if off
                     else "SÜRÜŞ KİLİTLİ" if hold else "PARK" if self.park
                     else cfg["modes"][self.mode_i]["name"].upper())
            z.display([f"{volt}{pct}", state, hold[0].upper() if hold else f"{abs(self.v) * 3.6:.1f} km/sa".replace(".", ","),
                       f"{dtcs[0]['code']} {dtcs[0]['text']}" if dtcs else "KOD YOK"])

    async def loop(self):
        while True:
            await asyncio.sleep(0.02)
            now = time.monotonic()
            dt, self._t_loop = min(0.1, now - getattr(self, "_t_loop", now)), now
            if self.source == "ws" and now - self.last_ws > WS_TIMEOUT:
                self.release("tarayıcıdan komut gelmiyor")
            self.tick(dt)
            self.battery.update(now)
            if self.zones:
                self.update_zones(now)
            self.apply()
            self.update_lights(now)

    def telemetry(self):
        b = self.battery
        return {
            "type": "telemetry",
            "throttle": round(self.out_t, 3), "steer": round(self.out_s, 3),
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
            "locked": self.locked, "armed": time.monotonic() >= self.armed_at,
            "head": self.head, **({"sound": self.sound.on, "soundAvailable": self.sound.available} if self.ops["ses"] else {}),
            "battery": b.summary(), "temp": cpu_temp(), "source": self.source,
            "lights": self.show.level, "ledAmps": self.show.amps, "ledLines": self.show.line_amps,
            "gear": "R" if not self.esc_fwd else ("D" if abs(self.v) > 0.05 or self.out_t > 0.02 else "N"),
            "park": self.park, "rearDist": None if (rd := self.rear_dist()) is None else round(rd, 2),
            "steerDeg": round(self.out_s * self.cfg["geometry"]["max_steer_deg"], 1),
            "nav": self.esp.summary() if self.esp else {"ok": False},
            "service": self.service, "zones": self.zones.summary() if self.zones else None,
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
    toggles = {e.BTN_SOUTH: "head", e.BTN_EAST: "lock", e.BTN_NORTH: "assist", e.BTN_WEST: "sound", e.BTN_SELECT: "park", e.BTN_START: "power"}
    if not pilot.ops["ses"]:
        del toggles[e.BTN_WEST]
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
        log.info("Oyun kolu bağlandı: %s", dev.name)
        norm = axis_normalizers(dev, e)
        axes, boost = {}, False
        try:
            async for ev in dev.async_read_loop():
                if debug:
                    log.info("olay %s", evdev.categorize(ev))
                if ev.type == e.EV_ABS:
                    if ev.code == e.ABS_HAT0Y and ev.value:
                        pilot.set_mode(delta=-ev.value)               # yukarı = -1 → üst mod
                    elif ev.code in norm:
                        axes[ev.code] = norm[ev.code](ev.value)
                elif ev.type == e.EV_KEY:
                    if ev.code in toggles and ev.value == 1:
                        pilot.toggle(toggles[ev.code])
                    elif ev.code == e.BTN_TR:
                        boost = ev.value != 0
                elif ev.type == e.EV_SYN:
                    gas = max(axes.get(e.ABS_RZ, 0.0), axes.get(e.ABS_GAS, 0.0))
                    brake = max(axes.get(e.ABS_Z, 0.0), axes.get(e.ABS_BRAKE, 0.0))
                    trig = gas - brake
                    stick = -axes.get(e.ABS_Y, 0.0)
                    throttle = trig if abs(trig) > abs(stick) else stick
                    steer = axes.get(e.ABS_X, 0.0) or axes.get(e.ABS_RX, 0.0)
                    if pilot.source == "pad" or abs(throttle) + abs(steer) > 0.02:
                        pilot.command("pad", throttle, steer, boost)
        except OSError:
            pass
        log.warning("Oyun kolu bağlantısı koptu")
        if pilot.source == "pad":
            pilot.release("oyun kolu koptu")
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


def find_uvc():
    found = find_uvcs()
    return found[0] if found else None


def csi_present():
    try:
        from picamera2 import Picamera2
        return bool(Picamera2.global_camera_info())
    except Exception:
        return False


def open_camera(cfg, size, fps, flip):
    kind = cfg["camera"]
    if kind == "csi" or (kind == "auto" and csi_present()):
        return Camera(size, fps, flip), "CSI"
    dev = cfg["usb_device"] or find_uvc()
    if not dev:
        raise OSError("ne CSI ne USB kamera bulundu")
    return UsbCamera(dev, size, fps, flip, cfg["usb_copy"]), f"USB {dev}"


def open_rear_camera(cfg, front_kind, size, fps):
    """Park kamerası: config'te yol yoksa ön kameranın kullanmadığı ilk UVC kamera."""
    want = cfg["rear_camera"]
    if not want:
        return None, None
    if want == "auto":
        used = Path(cfg["usb_device"]).resolve() if cfg["usb_device"] else None
        rest = [d for d in find_uvcs() if Path(d).resolve() != used]
        if front_kind and front_kind.startswith("USB") and not cfg["usb_device"]:
            rest = rest[1:]                       # ilki ön kamera oldu
        if not rest:
            return None, None
        want = rest[0]
    return UsbCamera(want, size, fps, cfg["rear_flip"], cfg["usb_copy"]), f"USB {want}"


class UsbCamera:
    """UVC web kamerası: ffmpeg MJPEG okur, kareleri JPEG başı/sonu (FFD8/FFD9) ile ayırır."""

    def __init__(self, dev, size, fps, flip, copy_stream):
        if not shutil.which("ffmpeg"):
            raise OSError("ffmpeg yok: sudo apt install ffmpeg")
        w, h = size
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "v4l2", "-input_format", "mjpeg",
               "-video_size", f"{w}x{h}", "-framerate", str(fps), "-i", dev]
        if copy_stream and not flip:
            cmd += ["-c:v", "copy"]
        else:
            cmd += (["-vf", "hflip,vflip"] if flip else []) + ["-c:v", "mjpeg", "-q:v", "6"]
        cmd += ["-f", "mjpeg", "pipe:1"]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
        self.frame = None
        self.cond = threading.Condition()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        buf = b""
        while True:
            chunk = self.proc.stdout.read(16384)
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
                    self.frame = buf[a:b + 2]
                    self.cond.notify_all()
                buf = buf[b + 2:]

    def wait(self, timeout=1.0):
        with self.cond:
            self.cond.wait(timeout)
            return self.frame

    def close(self):
        self.proc.terminate()


class Camera:
    def __init__(self, size, fps, flip):
        from picamera2 import Picamera2
        from picamera2.encoders import JpegEncoder
        from picamera2.outputs import FileOutput

        self.frame = None
        self.cond = threading.Condition()
        self.cam = Picamera2()
        kw = {}
        if flip:
            from libcamera import Transform
            kw["transform"] = Transform(hflip=1, vflip=1)
        cfg = self.cam.create_video_configuration(main={"size": size}, controls={"FrameRate": fps}, **kw)
        self.cam.configure(cfg)
        self.cam.start_recording(JpegEncoder(q=70), FileOutput(self))

    def write(self, buf):
        with self.cond:
            self.frame = bytes(buf)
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
    def __init__(self, cfg, sim):
        self.cfg, self.sim = cfg, sim
        self.pca = self.ina = self.bus = self.bridge = None
        lens = [len(c) for c in led_layout(cfg["leds"]["counts"])]
        can = cfg["leds"].get("transport", "esp32") == "can"
        if sim:                         # CAN seçiliyse üç bölge kartı da benzetilir (panelde Bölgeler kartı dolar)
            self.drive = SimDrive()
            self.lights = ZoneLink(cfg, lens, bus=LoopBus.with_zones(ZoneMap(cfg["can"].get("segments") or CAN_SEGMENTS, sum(lens)))) if can else NullLights()
            if can:
                self.lights.charge_sense.sim = {"present": False}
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
        self.sonar = ParkArray(cfg, link=self.lights if isinstance(self.lights, ZoneLink) else None, sim=sim)
        if not sim and self.sonar.link is None:
            log.warning("Park sensörleri bölge kartlarında (CAN): leds.transport \"can\" değil, çarpışma asistanı devre dışı")
        self.battery = Battery(self.ina, cfg, sim)
        self.esp = make_nav(cfg, sim=sim, bridge=self.bridge)

    def close(self):
        self.drive.close()
        if self.bridge is not None:
            self.bridge.off_all()                            # nötrden sonra DRIVE_EN kapalı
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
    cam = request.app["rear" if request.query.get("cam") == "rear" else "camera"]
    if cam is None:
        raise web.HTTPNotFound(text="Kamera yok")
    resp = web.StreamResponse(headers={
        "Content-Type": "multipart/x-mixed-replace; boundary=FRAME",
        "Cache-Control": "no-cache, private", "Pragma": "no-cache",
    })
    await resp.prepare(request)
    loop = asyncio.get_running_loop()
    try:
        while True:
            frame = await loop.run_in_executor(None, cam.wait)
            if frame is None:
                continue
            await resp.write(b"--FRAME\r\nContent-Type: image/jpeg\r\nContent-Length: "
                             + str(len(frame)).encode() + b"\r\n\r\n" + frame + b"\r\n")
    except (ConnectionResetError, asyncio.CancelledError):
        pass
    return resp


async def ws_handler(request):
    from aiohttp import WSMsgType, web
    app, pilot = request.app, request.app["pilot"]
    ws = web.WebSocketResponse(heartbeat=5)
    await ws.prepare(request)
    app["clients"].add(ws)
    log.info("Sürüş ekranı bağlandı: %s", request.remote)
    await ws.send_json({"type": "hello", "camera": app["camera"] is not None, "rearCamera": app["rear"] is not None,
                        "park": app["cfg"]["park"], "geometry": app["cfg"]["geometry"], "sim": app["sim"],
                        "drive": app["cfg"]["drive"], "opsiyon": app["cfg"]["opsiyon"], "modes": [m["name"] for m in app["cfg"]["modes"]],
                        "leds": pilot.show.user, "ledPresets": LED_PRESETS, "ledLayout": pilot.show.layout_info(),
                        "zones": pilot.zones is not None, "sonars": pilot.sonar.layout(),
                        "sonarRange": app["cfg"]["park_sensors"]["range_m"], "sonarCone": app["cfg"]["assist"]["sensor_cone_deg"]})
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
            if kind == "drive":
                moving = abs(clamp(d.get("t"))) + abs(clamp(d.get("s"))) > 0.02
                if moving or pilot.source == "ws":      # Pi'deki kol sürerken sıfırlar onu ezmesin
                    pilot.command("ws", d.get("t"), d.get("s"), d.get("boost"))
            elif kind == "track":
                await ws.send_json({"type": "track", "pts": pilot.esp.track if pilot.esp else []})
            elif kind in ("head", "lock", "assist", "sound", "park", "service", "power", "chargeFlap"):
                pilot.toggle(kind)
            elif kind == "chargeLimit":
                pct = d.get("pct")
                if isinstance(pct, int) and not isinstance(pct, bool):
                    pilot.set_charge_limit(pct)
            elif kind == "chargeSim" and app["sim"] and pilot.zones:      # yalnız benzetimde: fişi tak / çek
                pilot.zones.charge_sense.sim = {"present": bool(d.get("plugged"))}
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
            elif kind == "ping":
                await ws.send_json({"type": "pong", "id": d.get("id")})
    finally:
        app["clients"].discard(ws)
        if pilot.source == "ws":
            pilot.release("sürüş ekranı kapandı")
        log.info("Sürüş ekranı ayrıldı: %s", request.remote)
    return ws


async def broadcast(app):
    while True:
        await asyncio.sleep(0.2)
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
    sim = args.sim
    try:
        hw = Hardware(cfg, sim)
    except Exception as exc:
        log.warning("Donanım açılamadı (%s): simülasyon moduna geçiliyor", exc)
        sim = True
        hw = Hardware(cfg, True)

    camera = rear = kind = None
    if not args.no_camera and not sim:
        w, h = (int(x) for x in args.size.lower().split("x"))
        try:
            camera, kind = open_camera(cfg, (w, h), args.fps, args.flip)
            log.info("Kamera açık (%s): %dx%d @ %d kare/sn", kind, w, h, args.fps)
        except Exception as exc:
            log.warning("Kamera açılamadı (%s): yalnız sürüş", exc)
        try:
            rear, rkind = open_rear_camera(cfg, kind, (w, h), min(args.fps, 20))
            if rear:
                log.info("Park kamerası açık (%s)", rkind)
        except Exception as exc:
            log.warning("Park kamerası açılamadı (%s): park modu yalnız sonarla", exc)

    sound = Turbine(cfg, enabled=cfg["opsiyon"]["ses"] and not args.no_sound)
    pilot = Pilot(cfg, hw.drive, hw.lights, hw.sonar, hw.battery, sound, hw.esp)
    # Büyük çerezli tarayıcılar 8 KB başlık sınırına takılmasın
    app = web.Application(handler_args={"max_field_size": 32768, "max_line_size": 32768})
    app.update(pilot=pilot, camera=camera, rear=rear, cfg=cfg, sim=sim, clients=set())
    app.router.add_get("/", index)
    app.router.add_get("/ayrintili", detailed)
    app.router.add_static("/s/", HERE / "static")
    app.router.add_get("/stream.mjpg", stream)
    app.router.add_get("/ws", ws_handler)

    async def start_tasks(app):
        app["tasks"] = [asyncio.create_task(pilot.loop()), asyncio.create_task(broadcast(app))]
        if not args.no_gamepad:
            app["tasks"].append(asyncio.create_task(gamepad_loop(pilot, args.debug_gamepad)))
        log.info("ESC hazırlanıyor (%.0f sn nötr)…", ARM_SECONDS)

    async def stop_all(app):
        for t in app.get("tasks", []):
            t.cancel()
        hw.close()
        for c in (camera, rear):
            if c:
                c.close()

    app.on_startup.append(start_tasks)
    app.on_cleanup.append(stop_all)
    return app


# --- Atölye komutları --------------------------------------------------------
def tool_check(cfg):
    ok = lambda m: print("  ✓ " + m)          # noqa: E731
    bad = lambda m: print("  ✗ " + m)         # noqa: E731
    print("Zifyr donanım testi\n")
    bus = pca = bridge = None
    if uses_bridge(cfg):
        bridge = EspBridge(cfg)
        if bridge.wait_ready(5):
            st = bridge.status[1]
            ok(f"ANA KART {bridge.port}: yazılım {st['fw']}, sürüş çıkışı {SURUS_TEXT[st['drive']]}")
            time.sleep(0.5)
            try:
                ok(f"INA226: batarya {bridge.volts():.2f} V, {bridge.amps():.2f} A")
            except OSError:
                bad("INA226 yanıt vermiyor: GÜÇ KARTI – ANA KART kablosunu (SDA / SCL) kontrol et")
            cells, temp = bridge.cells(), bridge.batt_temp()
            (ok if cells else bad)("hücreler: " + " / ".join(f"{c:.2f}" for c in cells) + " V" if cells else "hücre gerilimi yok (ADS1115): denge fişi takılı mı?")
            (ok if temp is not None else bad)(f"pil {temp:.0f} °C" if temp is not None else "pil NTC'si okunmuyor: bu durumda kart şarjı keser")
        else:
            bad("ANA KART USB'de yok: K_USB kablosu, V5 beslemesi, kartta ZONE_M yazılımı yüklü mü?")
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
    esp, board = make_nav(cfg, bridge=bridge), nav_source(cfg) in ("kart", "kopru")
    time.sleep(3)
    if esp.fresh:
        sm = esp.summary()
        ok(f"{'Sensörler (ANA KART)' if board else f'ESP32 {esp.port}'}: eğim {sm['pitch']}°, yalpa {sm['roll']}°, "
           + (f"GPS {sm['sats']} uydu" if sm["fix"] else f"GPS konum bekliyor ({sm['sats'] or 0} uydu; açık havada 1–2 dk)"))
    elif board:
        bad("ANA KART sensörlerinden veri yok: IMU (I2C 0x68), K_GPS ve hall fişini kontrol et")
    else:
        bad("ESP32'den veri yok: USB kablosu veri kablosu mu? Arduino'da 'USB CDC On Boot: Enabled' seçili mi?")
    uvcs = find_uvcs()
    (ok if len(uvcs) >= 2 or not cfg["rear_camera"] else bad)(
        f"{len(uvcs)} USB kamera: {', '.join(uvcs) or 'yok'}" + ("" if len(uvcs) >= 2 else " · park kamerası için ikincisini tak"))
    if cfg["camera"] in ("auto", "csi") and csi_present():
        from picamera2 import Picamera2
        ok(f"CSI kamera: {Picamera2.global_camera_info()[0]['Model']}")
    elif cfg["camera"] in ("auto", "usb") and (cfg["usb_device"] or find_uvc()):
        dev = cfg["usb_device"] or find_uvc()
        fmts = subprocess.run(["v4l2-ctl", "-d", dev, "--list-formats"], capture_output=True, text=True).stdout \
            if shutil.which("v4l2-ctl") else ""
        (ok if "MJPG" in fmts or not fmts else bad)(
            f"USB kamera {dev}" + ("" if not fmts else (", MJPEG destekli" if "MJPG" in fmts else ": MJPEG yok, başka kamera dene")))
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
                elif u["st"] == "absent":
                    print(f"    {label}: panel takılı değil")
                else:
                    bad(f"{label}: {PARK_STATUS_TEXT[u['st']]}")
            ch = s["charge"]
            print("    şarj: " + ("fiş durumu okunamıyor" if ch is None else ch["text"]))
            print("  … bölgeler sırayla yanar: ön, orta, arka")
            for zl in ZONE_IDS:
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
    print("\nTekerlekler havadayken 'python3 zifyr.py' ile sürüş testine geç.")


class BridgeTool:
    """Atölye araçlarının köprüsü: kart yalnız orta bölge "çalışıyor" iken darbe verir. Kalp atışını ZoneLink'in iş parçacığı,
    sürüş paketini buradaki yineler (Pilot yok). Araç Ctrl+C / hata ile biterse paket kesilir, kart 600 ms'de çıkışı kapatır."""

    def __init__(self, cfg):
        self.bridge = EspBridge(cfg)
        if not self.bridge.wait_ready(8):
            sys.exit("ANA KART USB'de yok: K_USB kablosunu ve beslemeyi kontrol et")
        self.link = ZoneLink(cfg, [len(c) for c in led_layout(cfg["leds"]["counts"])], bus=self.bridge)
        self.link.set_state(armed=True)
        self.esc, self.us = cfg["pca_channels"]["esc"], cfg["esc_neutral_us"]
        threading.Thread(target=self._run, daemon=True).start()
        end = time.monotonic() + 10
        while self.bridge.status[1]["drive"] != 2:           # kart 2 sn aralıksız nötr görünce açar
            if time.monotonic() > end:
                sys.exit("Kart sürüş çıkışını açmadı (" + (", ".join(self.link.lock_reasons()) or SURUS_TEXT[self.bridge.status[1]["drive"]])
                         + "): şarj fişi çekili, üç bölge kartı da bağlı olmalı")
            time.sleep(0.1)

    def _run(self):
        while True:
            self.bridge.pulse_us(self.esc, self.us)
            time.sleep(0.02)

    def pulse_us(self, ch, us):
        if ch == self.esc:
            self.us = us
        else:
            self.bridge.pulse_us(ch, us)


def tool_pwm(cfg):
    return BridgeTool(cfg) if uses_bridge(cfg) else PCA9685(open_bus(cfg["i2c_bus"]), cfg["pca_address"])


def tool_power_off(cfg, delay_s):
    """Kapanış betiği çağırır (install.sh): gerçek portu dener, ağ ve sunucu gerekmez."""
    if not uses_bridge(cfg):
        return 0
    b = EspBridge(cfg)
    ok = b.wait_ready(4) and b.power_off(delay_s)
    time.sleep(0.1)
    print("ANA KART gücü %d sn sonra kesecek" % delay_s if ok else "ANA KART yok: güç kesilmeyecek, düğmeyi 5 sn basılı tut")
    return 0 if ok else 1


def tool_center_servo(cfg):
    pca = tool_pwm(cfg)
    drive = CarDrive(pca, cfg)
    print(f"Servo {cfg['steer_center_us']} µs'de, ESC nötrde. Servo kolunu tekerlekler düzken tak.")
    print("Ctrl+C ile çık. Hâlâ hafif yamuksa config.json'da steer_center_us değerini 10'ar µs değiştir.")
    try:
        while True:
            drive.neutral()
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass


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
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--sim", action="store_true", help="donanım yok: çıkışları ekrana yaz")
    ap.add_argument("--no-camera", action="store_true")
    ap.add_argument("--no-gamepad", action="store_true")
    ap.add_argument("--no-sound", action="store_true")
    ap.add_argument("--debug-gamepad", action="store_true", help="kolun ham olaylarını yaz")
    ap.add_argument("--size", default="640x480")
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--flip", action="store_true", help="kamera ters takıldıysa 180° çevir")
    ap.add_argument("--cert")
    ap.add_argument("--key")
    ap.add_argument("--check", action="store_true", help="donanım öz testi")
    ap.add_argument("--center-servo", action="store_true", help="servoyu ortada tut")
    ap.add_argument("--calibrate-esc", action="store_true", help="ESC kalibrasyon sinyalleri")
    ap.add_argument("--guc-kes", type=int, metavar="SN", help="ANA KART SN sonra gücü kessin (kapanış betiği)")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    cfg = load_config(args.config)
    if args.guc_kes is not None:
        return sys.exit(tool_power_off(cfg, args.guc_kes))
    if args.check:
        return tool_check(cfg)
    if args.center_servo:
        return tool_center_servo(cfg)
    if args.calibrate_esc:
        return tool_calibrate_esc(cfg)

    from aiohttp import web
    ssl_ctx = None
    if args.cert and args.key:
        ssl_ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        ssl_ctx.load_cert_chain(args.cert, args.key)
    log.info("Sürüş ekranı: %s://zifyr.local:%d", "https" if ssl_ctx else "http", args.port)
    web.run_app(build_app(args, cfg), port=args.port, ssl_context=ssl_ctx, print=None)


if __name__ == "__main__":
    main()
