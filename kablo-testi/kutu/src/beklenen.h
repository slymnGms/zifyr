// ÜRETİLDİ: python3 kablo-testi/uret.py (kaynak elektrik/netlist.json). Elle değiştirme.
#pragma once
#include "cekirdek.h"
namespace kt {
static const char TABLO_OZET[] = "2f78d676";
static const Kablo KABLOLAR[] = {
  {"X1", 8, {0, 1, 2, 3, 4, 5, 6, 7}, {"VBAT_F", "GND", "CANH", "PWR_BTN", "VBAT_F", "GND", "CANL", "DRIVE_EN"}, {"VBAT_F", "GND", "CANH", "PWR_BTN", "VBAT_F", "GND", "CANL", "DRIVE_EN"}, {6, 1, 2, 2, 6, 1, 2, 2}, {6, 1, 2, 2, 6, 1, 2, 2}},
  {"X2", 8, {0, 1, 2, 3, 4, 5, 6, 7}, {"VBAT_R", "GND", "CANH", "PWR_BTN", "VBAT_R", "GND", "CANL", "DRIVE_EN"}, {"VBAT_R", "GND", "CANH", "PWR_BTN", "VBAT_R", "GND", "CANL", "DRIVE_EN"}, {6, 1, 2, 2, 6, 1, 2, 2}, {6, 1, 2, 2, 6, 1, 2, 2}},
  {"X3L", 8, {0, 1, 2, 3, 4, 5, 6, 7}, {"V5_X3L", "GND", "LED_YL", "PARK_SFL", "V5_X3L", "GND", "VPARK_M", "PARK_SRL"}, {"V5_X3L", "GND", "LED_YL", "PARK_SFL", "V5_X3L", "GND", "VPARK_M", "PARK_SRL"}, {4, 1, 2, 2, 4, 1, 6, 2}, {4, 1, 2, 2, 4, 1, 6, 2}},
  {"X3R", 8, {0, 1, 2, 3, 4, 5, 6, 7}, {"V5_X3R", "GND", "LED_YR", "PARK_SRR", "V5_X3R", "GND", "VPARK_M", "PARK_SFR"}, {"V5_X3R", "GND", "LED_YR", "PARK_SRR", "V5_X3R", "GND", "VPARK_M", "PARK_SFR"}, {4, 1, 2, 2, 4, 1, 6, 2}, {4, 1, 2, 2, 4, 1, 6, 2}},
  {"X4L", 6, {-1, 1, -1, 3, 4, 5, -1, -1}, {"BOS", "GND", "BOS", "V5_X4L", "GND", "LED_FL", "", ""}, {"BOS", "GND", "BOS", "V5_X4L", "GND", "LED_FL", "", ""}, {0, 1, 0, 4, 1, 2, 0, 0}, {0, 1, 0, 4, 1, 2, 0, 0}},
  {"X4R", 6, {-1, 1, -1, 3, 4, 5, -1, -1}, {"BOS", "GND", "BOS", "V5_X4R", "GND", "LED_FR", "", ""}, {"BOS", "GND", "BOS", "V5_X4R", "GND", "LED_FR", "", ""}, {0, 1, 0, 4, 1, 2, 0, 0}, {0, 1, 0, 4, 1, 2, 0, 0}},
  {"X5", 8, {0, 1, 2, 3, 4, 5, -1, 7}, {"CHG_P", "BAL_BP", "BAL_B2", "BAL_B1", "BAL_BN", "CHG_N", "BOS", "CHG_PRESENT_N"}, {"CHG_P", "BAL_BP", "BAL_B2", "BAL_B1", "BAL_BN", "CHG_N", "BOS", "CHG_PRESENT_N"}, {6, 6, 6, 6, 1, 1, 0, 2}, {6, 6, 6, 6, 1, 1, 0, 2}},
  {"X7", 5, {0, 1, 2, 3, 4, -1, -1, -1}, {"V5_X7", "V5_X7", "GND", "GND", "LED_K", "", "", ""}, {"V5_X7", "V5_X7", "GND", "GND", "LED_K", "", "", ""}, {4, 4, 1, 1, 2, 0, 0, 0}, {4, 4, 1, 1, 2, 0, 0, 0}},
  {"F_L1", 5, {0, 1, 2, 3, 4, -1, -1, -1}, {"V5_F", "V5_F", "GND", "GND", "LED_V", "", "", ""}, {"V5_F", "V5_F", "GND", "GND", "LED_V", "", "", ""}, {4, 4, 1, 1, 2, 0, 0, 0}, {4, 4, 1, 1, 2, 0, 0, 0}},
  {"R_L4", 5, {0, 1, 2, 3, 4, -1, -1, -1}, {"V5_R", "V5_R", "GND", "GND", "LED_S", "", "", ""}, {"V5_R", "V5_R", "GND", "GND", "LED_S", "", "", ""}, {4, 4, 1, 1, 2, 0, 0, 0}, {4, 4, 1, 1, 2, 0, 0, 0}},
  {"F_E5", 6, {0, 1, 2, -1, -1, 5, -1, -1}, {"V5_NIS", "GND", "IR_TX", "BOS", "BOS", "AIM", "", ""}, {"V5_NIS", "GND", "IR_TX", "BOS", "BOS", "AIM", "", ""}, {4, 1, 2, 0, 0, 2, 0, 0}, {4, 1, 2, 0, 0, 2, 0, 0}},
  {"K_GPS", 4, {0, 1, 2, 3, -1, -1, -1, -1}, {"V3_ANA", "GND", "GNSS_TX", "GNSS_RX", "", "", "", ""}, {"V3_ANA", "GND", "GNSS_TX", "GNSS_RX", "", "", "", ""}, {3, 1, 2, 2, 0, 0, 0, 0}, {3, 1, 2, 2, 0, 0, 0, 0}},
  {"K_MOTOR", 8, {0, 1, 2, 3, 4, 5, 6, 7}, {"V3_ANA", "GND", "SDA", "SCL", "HALL", "GND", "ESC_PWM", "ESC_SG"}, {"V3_ANA", "GND", "SDA", "SCL", "HALL", "GND", "ESC_PWM", "ESC_SG"}, {3, 1, 2, 2, 2, 1, 2, 1}, {3, 1, 2, 2, 2, 1, 2, 1}},
  {"K_BEYIN", 6, {0, 1, 2, 3, 4, 5, -1, -1}, {"VBAT_PI", "KB_TX", "KB_RX", "GND", "KB_RST", "KB_BOOT", "", ""}, {"VBAT_PI", "KB_TX", "KB_RX", "GND", "KB_RST", "KB_BOOT", "", ""}, {6, 2, 2, 1, 2, 2, 0, 0}, {6, 2, 2, 1, 2, 2, 0, 0}},
  {"K_ON", 4, {0, 1, 2, 3, -1, -1, -1, -1}, {"ON_DP", "ON_DN", "GND", "V5_ON", "", "", "", ""}, {"ON_DP", "ON_DN", "GND", "V5_ON", "", "", "", ""}, {2, 2, 1, 4, 0, 0, 0, 0}, {2, 2, 1, 4, 0, 0, 0, 0}},
  {"K_SOL", 4, {0, 1, 2, 3, -1, -1, -1, -1}, {"SOL_DP", "SOL_DN", "GND", "V5_SOL", "", "", "", ""}, {"SOL_DP", "SOL_DN", "GND", "V5_SOL", "", "", "", ""}, {2, 2, 1, 4, 0, 0, 0, 0}, {2, 2, 1, 4, 0, 0, 0, 0}},
  {"K_SAG", 4, {0, 1, 2, 3, -1, -1, -1, -1}, {"SAG_DP", "SAG_DN", "GND", "V5_SAG", "", "", "", ""}, {"SAG_DP", "SAG_DN", "GND", "V5_SAG", "", "", "", ""}, {2, 2, 1, 4, 0, 0, 0, 0}, {2, 2, 1, 4, 0, 0, 0, 0}},
  {"K_ARKA", 4, {0, 1, 2, 3, -1, -1, -1, -1}, {"ARKA_DP", "ARKA_DN", "GND", "V5_ARKA", "", "", "", ""}, {"ARKA_DP", "ARKA_DN", "GND", "V5_ARKA", "", "", "", ""}, {2, 2, 1, 4, 0, 0, 0, 0}, {2, 2, 1, 4, 0, 0, 0, 0}},
  {"K_KAM", 8, {0, 1, 2, 3, 4, 5, 6, 7}, {"ON_DN", "GND", "V5_KY", "SOL_DP", "ON_DP", "GND", "V5_KY", "SOL_DN"}, {"ON_DN", "GND", "V5_KY", "SOL_DP", "ON_DP", "GND", "V5_KY", "SOL_DN"}, {2, 1, 4, 2, 2, 1, 4, 2}, {2, 1, 4, 2, 2, 1, 4, 2}},
  {"K_PI", 2, {0, 1, -1, -1, -1, -1, -1, -1}, {"VBAT_PI", "GND", "", "", "", "", "", ""}, {"VBAT_PI", "GND", "", "", "", "", "", ""}, {6, 1, 0, 0, 0, 0, 0, 0}, {6, 1, 0, 0, 0, 0, 0, 0}},
  {"F_EK", 8, {0, 1, 2, 3, 4, 5, 6, 7}, {"V5_EKF", "GND", "F_EKSDA", "VPARK_F", "PARK_F1", "PARK_F3", "F_EKSCL", "F_EKRX"}, {"V5_EKF", "GND", "F_EKSDA", "VPARK_F", "PARK_F1", "PARK_F3", "F_EKSCL", "F_EKRX"}, {4, 1, 2, 6, 2, 2, 2, 2}, {4, 1, 2, 6, 2, 2, 2, 2}},
  {"R_EK", 8, {0, 1, 2, 3, 4, 5, 6, 7}, {"V5_EKR", "GND", "R_EKSDA", "VPARK_R", "PARK_R1", "PARK_R3", "R_EKSCL", "R_EKRX"}, {"V5_EKR", "GND", "R_EKSDA", "VPARK_R", "PARK_R1", "PARK_R3", "R_EKSCL", "R_EKRX"}, {4, 1, 2, 6, 2, 2, 2, 2}, {4, 1, 2, 6, 2, 2, 2, 2}},
  {"YL_P1", 4, {0, 1, 2, 3, -1, -1, -1, -1}, {"VPARK_M", "GND", "PARK_SFL", "PARK_SRL", "", "", "", ""}, {"VPARK_M", "GND", "PARK_SFL", "PARK_SRL", "", "", "", ""}, {6, 1, 2, 2, 0, 0, 0, 0}, {6, 1, 2, 2, 0, 0, 0, 0}},
  {"YR_P1", 4, {0, 1, 2, 3, -1, -1, -1, -1}, {"VPARK_M", "GND", "PARK_SRR", "PARK_SFR", "", "", "", ""}, {"VPARK_M", "GND", "PARK_SRR", "PARK_SFR", "", "", "", ""}, {6, 1, 2, 2, 0, 0, 0, 0}, {6, 1, 2, 2, 0, 0, 0, 0}},
  {"J_HALL", 4, {0, 1, 2, 3, -1, -1, -1, -1}, {"V3_ANA", "GND", "HALL", "NTC_M", "", "", "", ""}, {"V3_ANA", "GND", "HALL", "NTC_M", "", "", "", ""}, {3, 1, 2, 2, 0, 0, 0, 0}, {3, 1, 2, 2, 0, 0, 0, 0}},
};
static const int KABLO_N = sizeof(KABLOLAR) / sizeof(KABLOLAR[0]);
}  // namespace kt
