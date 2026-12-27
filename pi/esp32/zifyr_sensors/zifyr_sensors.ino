// Zifyr sensör kutusu: ESP32-C3 SuperMini
//   GPS  : u-blox NEO-6M / M8N  (UART1: GPS TX → GPIO 20, GPS RX → GPIO 21, 9600 baud)
//   IMU  : MPU-6050 GY-521      (I2C: SDA → GPIO 8, SCL → GPIO 9, 3,3 V)
//   Hız  : A3144 hall sensörü + orta diferansiyelin arka çıkış kupasında 2 mıknatıs (OUT → GPIO 3, 10 kΩ ile 3,3 V'a)
// USB kablosuyla Pi 5'e bağlanır; saniyede 20 kez tek satır JSON yollar.
//
// Arduino IDE: Kart "ESP32C3 Dev Module", "USB CDC On Boot: Enabled".
// Kütüphane: TinyGPSPlus (Mikal Hart). MPU-6050 için kütüphane gerekmez.

#include <Wire.h>
#include <TinyGPSPlus.h>

const int PIN_GPS_RX = 20, PIN_GPS_TX = 21, PIN_SDA = 8, PIN_SCL = 9, PIN_HALL = 3;
const float WHEEL_D_M = 0.068;          // tekerlek çapı
const float PULSES_PER_REV = 6.62f;    // teker turunda darbe: orta diferansiyelde 2 mıknatıs × 43/13
const uint8_t MPU = 0x68;

TinyGPSPlus gps;
HardwareSerial GPS(1);

volatile uint32_t pulses = 0, lastPulseUs = 0, periodUs = 0;
void IRAM_ATTR onHall() {
  uint32_t now = micros();
  if (now - lastPulseUs < 1500) return;  // titreşim süzgeci (≈ 45 km/sa üstü yok)
  periodUs = now - lastPulseUs;
  lastPulseUs = now;
  pulses++;
}

float gx0 = 0, gy0 = 0, gz0 = 0, pitch = 0, roll = 0;

void mpuWrite(uint8_t reg, uint8_t v) {
  Wire.beginTransmission(MPU); Wire.write(reg); Wire.write(v); Wire.endTransmission();
}
bool mpuRead(int16_t *out) {             // ax ay az temp gx gy gz
  Wire.beginTransmission(MPU); Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(MPU, (uint8_t)14) != 14) return false;
  for (int i = 0; i < 7; i++) out[i] = (Wire.read() << 8) | Wire.read();
  return true;
}

void setup() {
  Serial.begin(115200);
  GPS.begin(9600, SERIAL_8N1, PIN_GPS_RX, PIN_GPS_TX);
  Wire.begin(PIN_SDA, PIN_SCL, 400000);
  mpuWrite(0x6B, 0x00);                  // uyandır
  mpuWrite(0x1A, 0x03);                  // 44 Hz alçak geçiren süzgeç
  mpuWrite(0x1B, 0x08);                  // jiroskop ±500 °/sn
  mpuWrite(0x1C, 0x08);                  // ivme ±4 g
  pinMode(PIN_HALL, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_HALL), onHall, FALLING);

  // Açılışta 1 sn hareketsiz: jiroskop sıfırı
  int16_t r[7]; int n = 0;
  for (int i = 0; i < 200; i++) {
    if (mpuRead(r)) { gx0 += r[4]; gy0 += r[5]; gz0 += r[6]; n++; }
    delay(5);
  }
  if (n) { gx0 /= n; gy0 /= n; gz0 /= n; }
}

uint32_t lastOut = 0, lastImu = 0;

void loop() {
  while (GPS.available()) gps.encode(GPS.read());

  uint32_t now = millis();
  int16_t r[7];
  static float ax, ay, az, gz;
  static bool imuOk = false;
  if (now - lastImu >= 5) {               // 200 Hz IMU, tamamlayıcı süzgeç
    float dt = (now - lastImu) / 1000.0f;
    lastImu = now;
    imuOk = mpuRead(r);
    if (imuOk) {
      ax = r[0] / 8192.0f; ay = r[1] / 8192.0f; az = r[2] / 8192.0f;
      float gx = (r[4] - gx0) / 65.5f, gy = (r[5] - gy0) / 65.5f;
      gz = (r[6] - gz0) / 65.5f;
      // Kart düz, X ekseni araç burnuna bakacak şekilde yapıştırılır
      float accPitch = atan2f(-ax, sqrtf(ay * ay + az * az)) * 57.2958f;
      float accRoll = atan2f(ay, az) * 57.2958f;
      pitch = 0.98f * (pitch + gy * dt) + 0.02f * accPitch;
      roll = 0.98f * (roll + gx * dt) + 0.02f * accRoll;
    }
  }

  if (now - lastOut < 50) return;          // 20 Hz çıktı
  lastOut = now;

  noInterrupts();
  uint32_t p = pulses, per = periodUs, last = lastPulseUs;
  interrupts();
  float circ = PI * WHEEL_D_M;
  float ws = (per > 0 && micros() - last < 400000) ? circ / PULSES_PER_REV / (per / 1e6f) : 0;
  float odo = p * circ / PULSES_PER_REV;

  Serial.printf("{\"ws\":%.2f,\"odo\":%.1f", ws, odo);
  if (imuOk)
    Serial.printf(",\"ax\":%.2f,\"ay\":%.2f,\"az\":%.2f,\"gz\":%.0f,\"pitch\":%.1f,\"roll\":%.1f", ax, ay, az, gz, pitch, roll);
  bool fix = gps.location.isValid() && gps.location.age() < 2000;
  Serial.printf(",\"fix\":%d,\"sats\":%u", fix ? 1 : 0, gps.satellites.isValid() ? gps.satellites.value() : 0);
  if (fix)
    Serial.printf(",\"lat\":%.7f,\"lon\":%.7f,\"hdop\":%.1f,\"gspd\":%.2f,\"course\":%.0f",
                  gps.location.lat(), gps.location.lng(), gps.hdop.hdop(), gps.speed.mps(), gps.course.deg());
  Serial.println("}");
}
