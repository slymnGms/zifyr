// Kablo test kutusunun çekirdeği: tarama ve karar. Arduino bilmez; masaüstünde de aynı kod derlenir (masaustu/).
// 16 hat: 0…7 = kutunun A yanı, 8…15 = B yanı. Her hat pime 3,3 kΩ üzerinden bağlıdır.
#pragma once
#include <stdint.h>
#include <stdio.h>
#include <string.h>
namespace kt {
enum { UC = 8, HAT = 16 };
enum Sinif { S_BOS, S_TOPRAK, S_SINYAL, S_V3, S_V5, S_V6, S_PIL };       // sıra uret.py → SINIFLAR ile aynı

struct Kablo {
  const char* ad;
  int8_t pim;
  int8_t esle[UC];                 // a pimi → b pimi; −1: boş pim
  const char* hat_a[UC];
  const char* hat_b[UC];
  uint8_t sa[UC], sb[UC];
};

struct Donanim {
  virtual void bosta(int hat, int cek) = 0;      // giriş; cek +1 yukarı, −1 aşağı (yonganın iç direnci)
  virtual void sur(int hat, int seviye) = 0;
  virtual int oku(int hat) = 0;
  virtual void bekle_us(int us) = 0;
};

struct Olcum {
  uint16_t yabanci;                // sürmeden önce gerilim ya da toprak görülen hatlar
  uint16_t bozuk;                  // kendi sürdüğü seviyeyi okumayan hatlar (kutu arızası)
  uint16_t var[HAT];               // dört ölçümün dördünde de bağlı
  uint16_t supheli[HAT];           // yalnız bir kısmında bağlı: zayıf temas, diyot, takılı parça
  bool bagliVar() const { for (int i = 0; i < HAT; i++) if (var[i] || supheli[i]) return true; return false; }
};

inline void hepsi(Donanim& d, int cek) { for (int i = 0; i < HAT; i++) d.bosta(i, cek); }

// Bir tam tarama. Önce dinler; gerilim görürse hiçbir hattı sürmez.
inline void tara(Donanim& d, Olcum& o) {
  memset(&o, 0, sizeof o);
  for (int yon = 1; yon >= 0; yon--) {           // aşağı çekiliyken yüksek, yukarı çekiliyken düşük okunan hat dışarıdan besleniyor
    hepsi(d, yon ? -1 : 1);
    d.bekle_us(60);
    for (int i = 0; i < HAT; i++) if (d.oku(i) == yon) o.yabanci |= 1u << i;
  }
  if (o.yabanci) { hepsi(d, -1); return; }
  uint16_t g[2][HAT];
  memset(g, 0, sizeof g);
  for (int yon = 0; yon < 2; yon++) {
    int cek = yon ? -1 : 1;
    hepsi(d, cek);
    d.bekle_us(60);
    for (int i = 0; i < HAT; i++) {
      d.sur(i, yon);
      d.bekle_us(40);
      if (d.oku(i) != yon) o.bozuk |= 1u << i;
      for (int j = 0; j < HAT; j++) if (j != i && d.oku(j) == yon) g[yon][i] |= 1u << j;
      d.bosta(i, cek);
      d.bekle_us(40);
    }
  }
  hepsi(d, -1);
  for (int i = 0; i < HAT; i++)
    for (int j = 0; j < HAT; j++) {
      if (i == j) continue;
      int n = 0;
      for (int y = 0; y < 2; y++) n += ((g[y][i] >> j) & 1) + ((g[y][j] >> i) & 1);
      if (n == 4) o.var[i] |= 1u << j;
      else if (n) o.supheli[i] |= 1u << j;
    }
}

// ---------------------------------------------------------------- karar
enum Karar { K_YOK, K_GECTI, K_UYARI, K_TAKMA, K_GERILIM, K_KUTU };
static const char* const KARAR_AD[] = {"YOK", "GECTI", "UYARI", "TAKMA", "GERILIM", "KUTU"};
enum Tur { T_KOPUK, T_KISA, T_YER, T_TERS, T_PIM, T_FAZLA, T_ZAYIF, T_AYNI };
static const char* const TUR_AD[] = {"kopuk", "kisa", "yer", "ters", "pim", "fazla", "zayif", "ayni"};
struct Bulgu { Tur tur; Karar siddet; uint16_t hatlar; char metin[240]; };
enum { BULGU_N = 20 };
struct Sonuc { Karar karar; int n; Bulgu b[BULGU_N]; };

inline const char* sinifAd(int s) {
  static const char* const a[] = {"boş pim", "toprak", "sinyal", "3,3 V", "5 V", "6 V", "pil gerilimi"};
  return a[s];
}
inline bool besleme(int s) { return s >= S_V3; }
// İki farklı hat birbirine değerse ne olur?
inline const char* etki(int s, int t) {
  if (s == S_BOS || t == S_BOS) return "O pim boş kalmalıydı.";
  if (besleme(s) && besleme(t)) return (s == S_PIL && t == S_PIL) ? "İki pil hattı birleşir; denge telleriyse hücre kısa devre olur." : "İki ayrı besleme birleşir, düşük gerilimli taraf yanabilir.";
  if ((besleme(s) && t == S_TOPRAK) || (besleme(t) && s == S_TOPRAK)) return "Besleme toprağa kısa devre: tel ısınır, sigorta atar.";
  if (besleme(s) || besleme(t)) {
    int g = besleme(s) ? s : t;
    return g == S_PIL ? "Sinyal pimine pil gerilimi gider, kart yanar." : g == S_V3 ? "Sinyal 3,3 V’a kilitlenir, hat çalışmaz." : "Sinyal pimine 5–6 V gider, kart yanabilir.";
  }
  if (s == S_TOPRAK && t == S_TOPRAK) return "İki ayrı dönüş hattı birleşir.";
  return "Kart yanması beklenmez ama bu hatlar çalışmaz.";
}

inline Bulgu* ekle(Sonuc& s, Tur t, Karar k, uint16_t hatlar) {
  if (k > s.karar) s.karar = k;
  if (s.n >= BULGU_N) return nullptr;
  Bulgu* b = &s.b[s.n++];
  b->tur = t; b->siddet = k; b->hatlar = hatlar; b->metin[0] = 0;
  return b;
}
#define KT_YAZ(b, ...) do { Bulgu* _b = (b); if (_b) snprintf(_b->metin, sizeof _b->metin, __VA_ARGS__); } while (0)

inline void pimListe(char* o, size_t n, uint16_t m) {              // "A1, A2, B2"
  size_t u = 0;
  o[0] = 0;
  for (int i = 0; i < HAT && u + 6 < n; i++) if ((m >> i) & 1) u += snprintf(o + u, n - u, "%s%c%d", u ? ", " : "", i < UC ? 'A' : 'B', i % UC + 1);
}

inline void karar(const Kablo& k, const Olcum& o, Sonuc& s) {
  s.karar = K_GECTI;
  s.n = 0;
  char l[80];
  if (o.yabanci) {
    pimListe(l, sizeof l, o.yabanci);
    KT_YAZ(ekle(s, T_KISA, K_GERILIM, o.yabanci), "%s hattında dışarıdan gerilim ya da toprak var. Kabloyu hemen çıkar: bir ucu araçta ya da pilde takılı.", l);
    return;
  }
  if (o.bozuk) {
    pimListe(l, sizeof l, o.bozuk);
    KT_YAZ(ekle(s, T_ZAYIF, K_KUTU, o.bozuk), "Kutunun %s hattı kendi sinyalini okumuyor. Kutuyu onarmadan sınama yapma.", l);
    return;
  }
  if (!o.bagliVar()) { s.karar = K_YOK; return; }

  auto ad = [&](int h) { return h % UC >= k.pim ? "" : h < UC ? k.hat_a[h] : k.hat_b[h - UC]; };
  auto sn = [&](int h) -> int { return h % UC >= k.pim ? S_BOS : h < UC ? k.sa[h] : k.sb[h - UC]; };

  // bağlı gruplar
  uint16_t grup[HAT];
  for (int i = 0; i < HAT; i++) grup[i] = 1u << i;
  for (int tur = 0; tur < HAT; tur++)
    for (int i = 0; i < HAT; i++) for (int j = 0; j < HAT; j++) if ((o.var[i] >> j) & 1) { grup[i] |= grup[j]; grup[j] = grup[i]; }

  // 1) bire bir giden teller
  int git[UC];
  for (int a = 0; a < UC; a++) {
    git[a] = -1;
    for (int b = 0; b < UC; b++) if (grup[a] == ((1u << a) | (1u << (UC + b)))) git[a] = b;
  }
  int tel = 0, ayna = 0, sira = 0, dogru = 0;
  for (int a = 0; a < k.pim; a++) {
    if (k.esle[a] < 0) continue;
    tel++;
    dogru += git[a] == k.esle[a];
    ayna += git[a] == k.pim - 1 - k.esle[a];
    sira += k.pim % 2 == 0 && git[a] == (k.esle[a] + k.pim / 2) % k.pim;
  }
  bool ters = tel > 1 && dogru < tel && (ayna == tel || (k.pim >= 6 && sira == tel));
  if (ters) {
    int kotu = 0;                               // en ağır sonucu yaz
    const char* e = "";
    for (int a = 0; a < k.pim; a++) {
      if (k.esle[a] < 0 || !strcmp(k.hat_a[a], k.hat_b[git[a]])) continue;
      int x = k.sa[a], y = k.sb[git[a]], puan = 1 + (besleme(x) || besleme(y)) + ((besleme(x) && y == S_TOPRAK) || (besleme(y) && x == S_TOPRAK)) * 2;
      if (puan > kotu) { kotu = puan; e = etki(x, y); }
    }
    KT_YAZ(ekle(s, T_TERS, K_TAKMA, 0xFFFF), ayna == tel ? "Fiş ters: bütün teller aynalı sırada (1 ↔ %d). %s" : "İki sıra yer değişmiş (1 ↔ %d). %s", ayna == tel ? k.pim : k.pim / 2 + 1, e);
  }
  uint16_t yazildi = 0;
  for (int a = 0; a < UC && !ters; a++) {
    int b = git[a];
    if (b < 0 || ((yazildi >> a) & 1)) continue;
    uint16_t m = (1u << a) | (1u << (UC + b));
    if (a >= k.pim || b >= k.pim) {
      KT_YAZ(ekle(s, T_PIM, K_TAKMA, m), "A%d → B%d: bu kabloda böyle bir pim yok. Yanlış kablo seçili ya da fiş kaymış.", a + 1, b + 1);
      continue;
    }
    if (k.esle[a] == b) continue;
    if (k.esle[a] < 0 && a == b) {
      KT_YAZ(ekle(s, T_FAZLA, K_UYARI, m), "%d. pim boş olmalıydı, tel var. Opsiyon için çekildiyse tabloyu o opsiyonla yeniden üret.", a + 1);
      continue;
    }
    if (!strcmp(k.hat_a[a], k.hat_b[b])) {
      KT_YAZ(ekle(s, T_AYNI, K_UYARI, m), "A%d → B%d: beklenen B%d. İkisi de %s, elektriksel olarak aynı; yine de teli yerine al.", a + 1, b + 1, k.esle[a] + 1, k.hat_a[a]);
      continue;
    }
    int c = -1;
    for (int x = a + 1; x < k.pim; x++) if (k.esle[a] >= 0 && k.esle[x] >= 0 && git[x] == k.esle[a] && b == k.esle[x]) c = x;
    if (c >= 0) {
      yazildi |= 1u << c;
      m |= grup[c];
      KT_YAZ(ekle(s, T_YER, K_TAKMA, m), "%d. ve %d. teller yer değişmiş: %s ile %s. %s", a + 1, c + 1, k.hat_a[a], k.hat_a[c], etki(k.sa[a], k.sb[b]));
    } else {
      KT_YAZ(ekle(s, T_PIM, K_TAKMA, m), "Yanlış pim: A%d (%s) → B%d (%s). %s", a + 1, k.sa[a] ? k.hat_a[a] : "boş", b + 1, k.sb[b] ? k.hat_b[b] : "boş", etki(k.sa[a], k.sb[b]));
    }
  }

  // 2) ikiden çok ucu birleşen ya da aynı yanda birleşen gruplar
  for (int i = 0; i < HAT; i++) {
    uint16_t g = grup[i];
    if (g == (1u << i) || (g & ((1u << i) - 1))) continue;           // tek pim ya da daha önce işlendi
    if (i < UC && git[i] >= 0) continue;
    int x = i, y = -1, puan = -1;
    for (int p = 0; p < HAT; p++) for (int q = p + 1; q < HAT; q++) {
      if (!((g >> p) & 1) || !((g >> q) & 1) || (sn(p) && sn(q) && !strcmp(ad(p), ad(q)))) continue;
      int v = (besleme(sn(p)) && sn(q) == S_TOPRAK) || (besleme(sn(q)) && sn(p) == S_TOPRAK) ? 3 : besleme(sn(p)) || besleme(sn(q)) ? 2 : 1;
      if (!sn(p) || !sn(q)) v = 0;
      if (v > puan) { puan = v; x = p; y = q; }
    }
    pimListe(l, sizeof l, g);
    if (y < 0) KT_YAZ(ekle(s, T_AYNI, K_UYARI, g), "%s kablo içinde birleşik. Hepsi %s, zarar vermez; ama tellerin ayrı ayrı sağlam olduğu görülemez.", l, ad(i));
    else KT_YAZ(ekle(s, T_KISA, K_TAKMA, g), "Kısa devre: %s. %s ile %s birleşik. %s", l, sn(x) ? ad(x) : "boş pim", sn(y) ? ad(y) : "boş pim", etki(sn(x), sn(y)));
  }

  // 3) zayıf ya da tek yönlü bağlar
  uint16_t zayif = 0;
  for (int i = 0; i < HAT; i++) for (int j = i + 1; j < HAT; j++) if (((o.supheli[i] >> j) & 1)) zayif |= (1u << i) | (1u << j);
  if (zayif) {
    pimListe(l, sizeof l, zayif);
    KT_YAZ(ekle(s, T_ZAYIF, K_TAKMA, zayif), "%s arasında zayıf ya da tek yönlü bağ var. Kötü temas, nem ya da kablonun ucunda takılı bir parça olabilir.", l);
  }

  // 4) kopuk teller
  for (int a = 0; a < k.pim && !ters; a++) {
    if (k.esle[a] < 0 || git[a] >= 0) continue;
    int hb = UC + k.esle[a];
    if ((grup[a] >> hb) & 1) continue;
    KT_YAZ(ekle(s, T_KOPUK, K_TAKMA, (1u << a) | (1u << hb)), "Kopuk: %d. tel (%s) öbür uca ulaşmıyor.", a + 1, k.hat_a[a]);
  }
}

// ---------------------------------------------------------------- sallama sınaması: anlık kopmayı ve anlık kısa devreyi yakalar
struct Sallama {
  bool acik;
  uint32_t bitis;
  uint32_t tarama;                 // yapılan tarama sayısı
  uint32_t olay;                   // temelden farklı çıkan tarama
  uint16_t hatlar;                 // olaylara karışan hatlar
  Olcum temel;
  void basla(const Olcum& t, uint32_t simdi, uint32_t sure) { acik = true; bitis = simdi + sure; tarama = olay = 0; hatlar = 0; temel = t; }
  void ekleTarama(const Olcum& o) {
    tarama++;
    uint16_t f = o.yabanci | o.bozuk;
    for (int i = 0; i < HAT; i++) { uint16_t x = (o.var[i] ^ temel.var[i]) | (o.supheli[i] ^ temel.supheli[i]); if (x) f |= x | (1u << i); }
    if (f) { olay++; hatlar |= f; }
  }
};
}  // namespace kt
