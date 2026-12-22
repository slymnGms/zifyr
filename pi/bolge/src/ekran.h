// Teşhis ekranı (ön bölge, 0,91" SSD1306 128 × 32): 4 satır metin, UTF-8; ekrana iki satır sığar, iki sayfa 3 sn'de bir
// dönüşümlü gösterilir (0–1: batarya + durum, 2–3: ayrıntı + arıza kodu). Pi yaşıyorken satırları o yazar (DISP_LINE, 3 sn ömür);
// satırın ömrü dolunca kart kendi bildiğini gösterir: durum, sıcaklık / fan, en önemli arıza kodu.
// Böylece Pi açılmasa da "U-022 Pİ YANIT VERMİYOR" ekranda okunur.
#pragma once
#include <stdio.h>
#include "dtc.h"

namespace bm {

constexpr int DISP_LINES = 4, DISP_BYTES = 28;   // 4 parça × 7 bayt
constexpr uint32_t DISP_PAGE_MS = 3000;

inline const char* dtcShort(uint16_t code) {
  if (code == DTC_PI_SILENT) return "Pİ YANIT VERMİYOR";
  if (code == DTC_CAN_ERR) return "VERİ YOLU HATASI";
  if (code == DTC_PROTO) return "SÜRÜM UYUŞMUYOR";
  if (code == DTC_NOSE_HOOD) return "BURUN KAPUTU AÇIK";
  if (code == DTC_BODY_HOOD) return "KAPUT AÇIK";
  if (code == DTC_DECK) return "GÜVERTE AÇIK";
  if (code == DTC_REAR_HATCH) return "ARKA KAPAK AÇIK";
  if (code == DTC_CHG_DOOR) return "ŞARJ KAPAĞI AÇIK";
  uint16_t n = code & 0x3FF;
  if ((code >> 10) == 0) {
    if (n >= 61 && n <= 63) return "KART SICAK";
    if (n >= 64 && n <= 66) return "KART ÇOK SICAK";
    if (n >= 67 && n <= 69) return "FAN DÖNMÜYOR";
    if (n >= 80 && n <= 82) return "ISI SENSÖRÜ YOK";
  }
  return "";
}

inline const char* stateText(uint8_t st) {
  switch (st) {
    case ZS_WAIT: return "Pİ BEKLENİYOR";
    case ZS_RUN: return "HAZIR";
    case ZS_SAFE: return "GÜVENLİ DURUM";
    case ZS_SERVICE: return "SERVİS MODU";
    case ZS_BLACKOUT: return "KAPALI";
    case ZS_ESTOP: return "ACİL DURDURMA";
    default: return "AÇILIYOR";
  }
}

class Display {
 public:
  void onLine(const uint8_t* d, uint8_t len, uint32_t now) {
    if (len < 1) return;
    int line = d[0] >> 4, part = d[0] & 15;
    if (line >= DISP_LINES || part > 3) return;
    if (part == 0) memset(rx_[line], 0, sizeof rx_[line]);
    else if (part != rx_part_[line] + 1) return;                    // parça atlandı: satır yenilenene kadar eskisi kalır
    rx_part_[line] = (uint8_t)part;
    int n = len - 1;
    memcpy(rx_[line] + 7 * part, d + 1, n);
    bool end = n < 7 || part == 3;
    for (int i = 0; i < n; i++) if (d[1 + i] == 0) end = true;
    if (end) {
      rx_[line][DISP_BYTES] = 0;
      memcpy(pi_[line], rx_[line], sizeof pi_[line]);
      pi_at_[line] = now ? now : 1;
    }
  }
  // Kartın kendi satırlarını üretir, ömrü dolmamış Pi satırlarını üstüne koyar. true: içerik değişti.
  bool compose(uint8_t zone_state, int16_t temp, uint8_t fan_duty, const DtcStore& dtcs, uint32_t now) {
    char next[DISP_LINES][DISP_BYTES + 1];
    snprintf(next[0], sizeof next[0], "ZIFYR  v%d.%d.%d", FW_MAJOR, FW_MINOR, FW_PATCH);
    snprintf(next[1], sizeof next[1], "%s", stateText(zone_state));
    if (temp == TEMP_NONE_) snprintf(next[2], sizeof next[2], "ISI --  FAN %%%d", fan_duty * 100 / 255);
    else snprintf(next[2], sizeof next[2], "%d,%d °C  FAN %%%d", temp / 10, temp < 0 ? -temp % 10 : temp % 10, fan_duty * 100 / 255);
    const DtcEntry* top = dtcs.top();
    if (top) {
      char code[6];
      dtcText(top->code, code);
      snprintf(next[3], sizeof next[3], "%s %s", code, dtcShort(top->code));
    } else snprintf(next[3], sizeof next[3], "KOD YOK");
    for (int i = 0; i < DISP_LINES; i++)
      if (pi_at_[i] && now - pi_at_[i] < DISP_TTL_MS) memcpy(next[i], pi_[i], sizeof next[i]);
    bool changed = memcmp(next, text_, sizeof next) != 0;
    if (changed) memcpy(text_, next, sizeof next);
    return changed;
  }
  const char* line(int i) const { return text_[i]; }
  // İki satırlık ekranda o an görünen sayfa (0: satır 0–1, 1: satır 2–3)
  static int page(uint32_t now) { return (int)((now / DISP_PAGE_MS) % 2); }

 private:
  static constexpr int16_t TEMP_NONE_ = 0x7FFF;
  char text_[DISP_LINES][DISP_BYTES + 1] = {};
  char pi_[DISP_LINES][DISP_BYTES + 1] = {};
  char rx_[DISP_LINES][DISP_BYTES + 1] = {};
  uint8_t rx_part_[DISP_LINES] = {};
  uint32_t pi_at_[DISP_LINES] = {};
};

}  // namespace bm
