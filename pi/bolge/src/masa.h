// Masa denemesi: gerçek kart, sahte sensör. Bilgisayar sensör değerlerini satır satır yollar, kart onları pinden okumuş gibi çekirdeğe verir
// ve istediği çıkışı satırla geri söyler. Yalnız -DMASA ile derlenen yazılımda vardır; araca YÜKLENMEZ. Belge: ../../../simulasyon/masa.md
// Saf C++: bolge.ino yalnız baytları taşır, sahte kart (simulasyon/kart/masa_kart.cpp) aynı dosyayı kullanır.
// Satır: <harf> <değerler>*<XOR, iki hex>\n. Harfler simulasyon/kart/arac_kart.cpp ile aynıdır: K N G E F M A C I; ek olarak
//   ?        kimlik sorusu → MASA <F|M|R> <sürüm>
//   H <sayı> ANA KART bu sayıyı USB kapısından da söyler: bilgisayar iki kablonun aynı karta gittiğini doğrular
//   R        kartı yeniden başlat: her dünya bağlantısı soğuk açılıştır, önceki sürüşün durumu kartta kalmaz
// Kart → bilgisayar:  S <arac_kart ile aynı 8 değer> <bozuk satır> <en uzun döngü turu ms>    V <bölge> <4 servo µs> <fan> <durum>
// Bilgisayar 250 ms susarsa bütün sensörler "yok" olur: eski değerle sürülmez.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include "anakart.h"

namespace bm {

constexpr int MASA_SURUM = 1, MASA_BOY = 200;
constexpr uint32_t MASA_SUS_MS = 250, MASA_HIZ = 230400;

inline uint8_t masaXor(const char* s, int n) {
  uint8_t x = 0;
  for (int i = 0; i < n; i++) x ^= (uint8_t)s[i];
  return x;
}
// s'nin sonuna denetim ve satır sonu ekler. Dönen: yeni boy, sığmazsa 0
inline int masaKapat(char* s, int n, int yer) {
  if (n <= 0 || n + 5 > yer) return 0;
  return n + snprintf(s + n, (size_t)(yer - n), "*%02X\n", masaXor(s, n));
}

class Masa {
 public:
  explicit Masa(uint8_t bolge) : b_(bolge) {}

  // Dönen: '?' ve 'H' cevap ister (kimlik / sayi), 'R' yeniden başlatma; yoksa 0
  char bayt(char c, uint32_t now) {
    if (c == '\r') return 0;
    if (c != '\n') {
      if (n_ < MASA_BOY - 1) s_[n_++] = c; else tasti_ = true;
      return 0;
    }
    const int n = n_;
    const bool tasti = tasti_;
    n_ = 0;
    tasti_ = false;
    if (!n && !tasti) return 0;
    if (tasti || n < 4 || s_[n - 3] != '*' || !hexMi(s_[n - 2]) || !hexMi(s_[n - 1])) { bozuk_++; return 0; }
    s_[n] = 0;
    if ((uint8_t)strtoul(s_ + n - 2, nullptr, 16) != masaXor(s_, n - 3)) { bozuk_++; return 0; }
    s_[n - 3] = 0;
    return satir(n - 3, now);
  }
  bool taze(uint32_t now) const { return var_ && now - son_ <= MASA_SUS_MS; }
  uint32_t bozuk() const { return bozuk_; }
  uint32_t sayi() const { return sayi_; }
  int kimlik(char* o, int yer) const { return masaKapat(o, snprintf(o, (size_t)yer, "MASA %c %d", "?FMR"[b_ & 3], MASA_SURUM), yer); }

  // Çekirdeğe her döngüde, step'ten ÖNCE. Park cevabı step'ten SONRA: park()
  void bolge(Zone& z, uint32_t now) {
    const bool t = taze(now);
    z.setTemp(0, t ? isi_ : TEMP_NONE);
    z.setFanRpm(0, (uint16_t)(z.fanDuty() * 12));                 // fan takılı değil: çalışıyor say
    if (dusme_yeni_ && t && z.dusmeOn()) z.setDusme(dusme_, now);
    dusme_yeni_ = false;
    for (int i = 0; i < 8; i++)
      if (giris_var_ & (1u << i)) z.setInput((uint8_t)i, t && (giris_ & (1u << i)), now);
  }
  void park(Zone& z, uint32_t now) {
    const uint8_t m = z.popParkFire();
    for (uint8_t c = 0; c < PARK_CH; c++) if (m & (1u << c)) z.parkEcho(c, taze(now) ? yanki_[c] : 0, taze(now) ? cinlama_[c] : 0);
  }
  void ana(AnaKart& a, uint32_t now) {
    const bool t = taze(now);
    a.sarjFisi(t && fis_);
    a.gucGiris(t && tca_var_, tca_, now);
    if (now - nav_at_ >= 10) {                                     // gerçek kart gibi 100 Hz; bilgisayar susunca IMU yok, darbe yok
      nav_at_ = now;
      ImuHam i = imu_;
      HallHam h = hall_;
      if (!t) i.var = false;
      if (h.yas_us != 0xFFFFFFFFu) h.yas_us += (now - hall_at_) * 1000u;
      a.nav(i, h);
    }
    if (guc_yeni_ && t) a.guc(guc_);
    guc_yeni_ = false;
    if (nmea_n_ && t) a.nmea(nmea_, nmea_n_);
    nmea_n_ = 0;
  }
  // Çıkış değişince hemen, yoksa 50 ms'de bir (S) ve 200 ms'de bir (V). Dönen: yazılacak bayt
  int rapor(char* o, int yer, const Zone& z, const AnaKart* a, uint32_t tur_ms, uint32_t now) {
    if (tur_ms > tur_) tur_ = tur_ms;
    int n = 0;
    if (a) {
      char s[MASA_BOY];
      int k = snprintf(s, sizeof s, "S %d %d %d %d %d %d %d %d", (int)a->surus.durum(), (int)a->surus.acik(), (int)a->surus.direksiyonUs(), (int)a->surus.gazUs(),
                       (int)a->sarjKes(), (int)a->gucKes(now), (int)a->esc.durum(), (int)a->tcaCikis());
      if (strcmp(s, sonS_) || now - s_at_ >= 50) {
        strcpy(sonS_, s);
        s_at_ = now;
        k += snprintf(s + k, sizeof s - (size_t)k, " %lu %lu", (unsigned long)bozuk_, (unsigned long)tur_);
        tur_ = 0;
        n += ekle(o, n, yer, s, k);
      }
    }
    char v[MASA_BOY];
    int k = snprintf(v, sizeof v, "V %d %d %d %d %d %d %d", (int)b_, (int)z.servoUs(0), (int)z.servoUs(1), (int)z.servoUs(2), (int)z.servoUs(3), (int)z.fanDuty(), (int)z.state());
    if (strcmp(v, sonV_) || now - v_at_ >= 200) {
      strcpy(sonV_, v);
      v_at_ = now;
      n += ekle(o, n, yer, v, k);
    }
    return n;
  }

 private:
  static bool hexMi(char c) { return (c >= '0' && c <= '9') || (c >= 'A' && c <= 'F'); }
  static int ekle(char* o, int n, int yer, char* s, int k) {
    k = masaKapat(s, k, MASA_BOY);
    if (!k || n + k > yer) return 0;
    memcpy(o + n, s, (size_t)k);
    return k;
  }
  // s_ + 1'den en çok `en` tam sayı okur; taban: 10 ya da 16. Eksik ya da fazla değer varsa 0 döner, satır atılır
  int oku(long* v, int en, int taban = 10) {
    char* p = s_ + 1;
    int k = 0;
    while (k < en) {
      char* q;
      v[k] = strtol(p, &q, taban);
      if (q == p) break;
      p = q;
      k++;
    }
    while (*p == ' ') p++;
    return *p ? 0 : k;
  }
  char satir(int n, uint32_t now) {
    long v[10];
    bool tamam = true;
    switch (s_[0]) {
      case '?': return '?';
      case 'R': return 'R';
      case 'H': if (oku(v, 1) != 1) break; sayi_ = (uint32_t)v[0]; return 'H';
      case 'K':
        if (oku(v, 4) != 4 || v[1] < 0 || v[1] >= PARK_CH || v[2] < 0 || v[3] < 0) { tamam = false; break; }
        if (v[0] == b_) { yanki_[v[1]] = (uint32_t)v[2]; cinlama_[v[1]] = (uint32_t)v[3]; }
        break;
      case 'N': {
        char* p = s_ + 1;
        unsigned long u[10] = {};
        int k = 0;
        for (; k < 10; k++) { char* q; u[k] = strtoul(p, &q, 10); if (q == p) break; p = q; }     // eksi sayı da işler (ikiye tümleyen)
        if (k != 10) { tamam = false; break; }
        imu_.var = u[0] != 0;
        for (int i = 0; i < 6; i++) imu_.v[i] = (int16_t)(long)u[1 + i];
        hall_ = {(uint32_t)u[7], (uint32_t)u[8], (uint32_t)u[9]};
        hall_at_ = now;
        break;
      }
      case 'G':
        if (oku(v, 8) != 8) { tamam = false; break; }
        guc_ = {v[0] != 0, v[1] != 0, (int16_t)v[2], (uint16_t)v[3], {(int16_t)v[4], (int16_t)v[5], (int16_t)v[6], (int16_t)v[7]}};
        guc_yeni_ = true;
        break;
      case 'E': if (oku(v, 2, 16) != 2) { tamam = false; break; } tca_var_ = v[0] != 0; tca_ = (uint8_t)v[1]; break;
      case 'F': if (oku(v, 1) != 1) { tamam = false; break; } fis_ = v[0] != 0; break;
      case 'M':
        if (n < 9 || s_[2] != '$') { tamam = false; break; }
        nmea_n_ = n - 2;
        memcpy(nmea_, s_ + 2, (size_t)nmea_n_);
        break;
      case 'A': if (oku(v, 2) != 2) { tamam = false; break; } if (v[0] == b_) { dusme_ = (int)v[1]; dusme_yeni_ = true; } break;
      case 'C': if (oku(v, 2) != 2) { tamam = false; break; } if (v[0] == b_) isi_ = (int16_t)v[1]; break;
      case 'I':
        if (oku(v, 3) != 3 || v[1] < 0 || v[1] > 7) { tamam = false; break; }
        if (v[0] == b_) { giris_var_ |= (uint8_t)(1u << v[1]); giris_ = (uint8_t)(v[2] ? giris_ | (1u << v[1]) : giris_ & ~(1u << v[1])); }
        break;
      case 'T': break;                                             // yalnız "buradayım": ön ve arka karta her satırda değer gitmez
      default: tamam = false;
    }
    if (tamam) { son_ = now; var_ = true; } else bozuk_++;
    return 0;
  }

  const uint8_t b_;
  char s_[MASA_BOY] = {}, sonS_[MASA_BOY] = {}, sonV_[MASA_BOY] = {}, nmea_[MASA_BOY] = {};
  int n_ = 0, nmea_n_ = 0, dusme_ = -1;
  bool tasti_ = false, var_ = false, fis_ = false, tca_var_ = false, guc_yeni_ = false, dusme_yeni_ = false;
  uint8_t tca_ = 0, giris_ = 0, giris_var_ = 0;
  int16_t isi_ = 300;
  uint32_t son_ = 0, bozuk_ = 0, sayi_ = 0, nav_at_ = 0, hall_at_ = 0, s_at_ = 0, v_at_ = 0, tur_ = 0;
  uint32_t yanki_[PARK_CH] = {}, cinlama_[PARK_CH] = {};
  ImuHam imu_ = {false, {0, 0, 0, 0, 0, 0}};
  HallHam hall_ = {0, 0, 0xFFFFFFFFu};
  GucHam guc_ = {};
};

}  // namespace bm
