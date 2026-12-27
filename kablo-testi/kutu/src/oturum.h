// Komutlar ve çıktı: seri ekranda okunur satır, "makine 1" sonrası satır başına bir JSON (ekran.html bunu okur).
#pragma once
#include <stdlib.h>
#include "beklenen.h"
namespace kt {
typedef void (*Yaz)(const char*);

class Oturum {
 public:
  Oturum(Donanim& d, Yaz y) : d_(d), yaz_(y) {}

  void komut(const char* s, uint32_t simdi) {
    while (*s == ' ') s++;
    if (!strcmp(s, "liste")) return liste();
    if (!strncmp(s, "makine", 6)) { makine_ = strstr(s, "1") != nullptr; if (makine_) merhaba(); zorla_ = true; return; }
    if (!strcmp(s, "salla")) return salla(simdi);
    if (!strcmp(s, "dur")) { secili_ = -1; sal_.acik = false; bildir("durdu"); return; }
    if (!strncmp(s, "sec ", 4)) {
      sal_.acik = false;
      for (int i = 0; i < KABLO_N; i++)
        if (esit(KABLOLAR[i].ad, s + 4)) { secili_ = i; zorla_ = true; return; }
      secili_ = -1;                              // tanınmayan adda eski seçim kalmasın: yanlış tabloyla "geçti" denmez
      bildir("Bu ad kutunun tablosunda yok. Listeyi görmek için: liste");
      return;
    }
    if (*s) bildir("Komutlar: liste | sec X1 | salla | dur");
  }

  void adim(uint32_t simdi) {
    Olcum o;
    tara(d_, o);
    if (o.yabanci || o.bozuk) {
      sal_.acik = false;
      Sonuc s;
      karar(KABLOLAR[secili_ < 0 ? 0 : secili_], o, s);
      return cikar(s, o, simdi);
    }
    if (!bosGoruldu_) {                          // açılışta kutu boş olmalı: lehim köprüsü ya da takılı kablo böyle görülür
      if (o.bagliVar()) { Sonuc s; s.karar = K_KUTU; s.n = 0; KT_YAZ(ekle(s, T_KISA, K_KUTU, karisan(o)), "Kutu boş açılmalı. Kabloyu çıkar; boşken de bu yazı kalıyorsa kutuda lehim köprüsü var."); return cikar(s, o, simdi); }
      bosGoruldu_ = true;
      zorla_ = true;
    }
    if (secili_ < 0) {
      if (zorla_ || (makine_ && simdi - son_ >= 1000)) { son_ = simdi; zorla_ = false; yaz_(makine_ ? "{\"t\":\"hazir\"}" : "Kutu hazır. Kablo seç: sec X1"); }
      return;
    }
    if (sal_.acik) {
      sal_.ekleTarama(o);
      if ((int32_t)(simdi - sal_.bitis) >= 0) { sal_.acik = false; sallaBitti(); zorla_ = true; }
      return;
    }
    Sonuc s;
    karar(KABLOLAR[secili_], o, s);
    cikar(s, o, simdi);
  }
  bool sallaniyor() const { return sal_.acik; }

 private:
  Donanim& d_;
  Yaz yaz_;
  int secili_ = -1;
  bool makine_ = false, bosGoruldu_ = false, zorla_ = true;
  uint32_t son_ = 0;
  Olcum onceki_ = Olcum();
  Sallama sal_ = Sallama();
  char t_[400];

  static bool esit(const char* a, const char* b) {             // büyük / küçük harf ve sondaki boşluk önemsiz
    for (; *a && *b; a++, b++) { char x = *b >= 'a' && *b <= 'z' ? *b - 32 : *b; if (*a != x) return false; }
    while (*b == ' ' || *b == '\r') b++;
    return !*a && !*b;
  }
  static uint16_t karisan(const Olcum& o) { uint16_t m = 0; for (int i = 0; i < HAT; i++) if (o.var[i] | o.supheli[i]) m |= 1u << i; return m; }
  void bildir(const char* m) {
    if (makine_) { snprintf(t_, sizeof t_, "{\"t\":\"bilgi\",\"m\":\"%s\"}", m); yaz_(t_); } else yaz_(m);
  }
  void merhaba() { snprintf(t_, sizeof t_, "{\"t\":\"merhaba\",\"ozet\":\"%s\",\"kablo\":%d}", TABLO_OZET, KABLO_N); yaz_(t_); }
  void liste() {
    for (int i = 0; i < KABLO_N; i++) {
      snprintf(t_, sizeof t_, makine_ ? "{\"t\":\"kablo\",\"ad\":\"%s\",\"pim\":%d}" : "%s  (%d pim)", KABLOLAR[i].ad, KABLOLAR[i].pim);
      yaz_(t_);
    }
  }
  void salla(uint32_t simdi) {
    Olcum o;
    Sonuc s;
    if (secili_ < 0 || !bosGoruldu_) return bildir("Önce kablo seç.");
    tara(d_, o);
    karar(KABLOLAR[secili_], o, s);
    if (s.karar != K_GECTI && s.karar != K_UYARI) return bildir("Önce durağan sınama geçmeli.");
    sal_.basla(o, simdi, 10000);
    bildir("Kabloyu 10 saniye boyunca fiş diplerinden oynat.");
  }
  void sallaBitti() {
    char l[80];
    pimListe(l, sizeof l, sal_.hatlar);
    bool iyi = sal_.olay == 0 && sal_.tarama >= 100;           // az tarama = sınama yapılmamış sayılır
    if (makine_) snprintf(t_, sizeof t_, "{\"t\":\"salla\",\"kablo\":\"%s\",\"iyi\":%s,\"tarama\":%lu,\"olay\":%lu,\"hatlar\":\"%s\"}", KABLOLAR[secili_].ad, iyi ? "true" : "false",
                          (unsigned long)sal_.tarama, (unsigned long)sal_.olay, l);
    else if (iyi) snprintf(t_, sizeof t_, "%s sallama: GEÇTİ (%lu tarama)", KABLOLAR[secili_].ad, (unsigned long)sal_.tarama);
    else snprintf(t_, sizeof t_, "%s sallama: TAKMA. %lu taramanın %lu tanesinde bağlantı değişti. Hatlar: %s", KABLOLAR[secili_].ad, (unsigned long)sal_.tarama, (unsigned long)sal_.olay, l);
    yaz_(t_);
  }
  void cikar(const Sonuc& s, const Olcum& o, uint32_t simdi) {
    bool ayni = !memcmp(&o, &onceki_, sizeof o);
    if (ayni && !zorla_ && !(makine_ && simdi - son_ >= 1000)) return;
    onceki_ = o;
    zorla_ = false;
    son_ = simdi;
    const char* ad = secili_ < 0 ? "" : KABLOLAR[secili_].ad;
    if (!makine_) {
      static const char* const TR[] = {"bağlantı yok (kablo takılı değil ya da bütün teller kopuk)", "GEÇTİ. Şimdi salla komutunu ver.", "UYARI", "TAKMA", "GERİLİM VAR", "KUTU HAZIR DEĞİL"};
      snprintf(t_, sizeof t_, "%s: %s", *ad ? ad : "Kutu", TR[s.karar]);
      yaz_(t_);
      for (int i = 0; i < s.n; i++) { snprintf(t_, sizeof t_, "  - %s", s.b[i].metin); yaz_(t_); }
      return;
    }
    // JSON parça parça yazılmaz; her bulgu kendi satırında, "sonuc" satırı kaç bulgu geldiğini söyler
    for (int i = 0; i < s.n; i++) {
      snprintf(t_, sizeof t_, "{\"t\":\"bulgu\",\"i\":%d,\"tur\":\"%s\",\"s\":\"%s\",\"hat\":%u,\"m\":\"%s\"}", i, TUR_AD[s.b[i].tur], KARAR_AD[s.b[i].siddet], (unsigned)s.b[i].hatlar, s.b[i].metin);
      yaz_(t_);
    }
    int u = snprintf(t_, sizeof t_, "{\"t\":\"sonuc\",\"kablo\":\"%s\",\"karar\":\"%s\",\"bulgu\":%d,\"bag\":[", ad, KARAR_AD[s.karar], s.n);
    for (int i = 0; i < HAT; i++) u += snprintf(t_ + u, sizeof t_ - u, "%s%u", i ? "," : "", (unsigned)(o.var[i] | o.supheli[i]));
    snprintf(t_ + u, sizeof t_ - u, "]}");
    yaz_(t_);
  }
};
}  // namespace kt
