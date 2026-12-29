// Kablo test kutusunun masaüstü testleri. Çalıştır: masaustu/calistir.sh  (Arduino gerekmez)
// Kablo, kutunun dirençleri ve yonganın iç çekme dirençleri birer devre olarak çözülür; çekirdek bu devreyi gerçek pin gibi okur.
#include <cmath>
#include <functional>
#include <random>
#include <string>
#include <vector>
#include "../kutu/src/oturum.h"
using namespace kt;

static int hata = 0, sayi = 0;
#define CHECK(c) do { sayi++; if (!(c)) { hata++; if (hata < 40) printf("  HATA %d: %s\n", __LINE__, #c); } } while (0)
static std::mt19937 rng(7);

struct Bag { int p, q; double ohm; bool diyot; };                       // p, q: 0…15
struct Kaynak { int arti, eksi; double v; };                            // eksi −1: kutunun toprağı

// Devre: 16 pim + 16 yonga bacağı. Bacak–pim arası seri direnç, bacakta çekme direnci ve koruma diyotları.
struct Devre : Donanim {
  std::vector<Bag> bag;
  std::vector<Kaynak> kay;
  double seri = 3300, cekme = 45000, enAkim = 0;
  int belirsiz = 0, surus = 0;
  int mod[HAT], sev[HAT];
  double v[32];
  bool taze = false;
  std::function<void()> herBekleme;
  Devre() { for (int i = 0; i < HAT; i++) { mod[i] = 0; sev[i] = 0; } }
  void bosta(int h, int c) override { mod[h] = 0; sev[h] = c > 0; taze = false; }
  void sur(int h, int s) override { mod[h] = 1; sev[h] = s; taze = false; surus++; }
  void bekle_us(int) override { if (herBekleme) herBekleme(); taze = false; }
  int oku(int h) override {
    if (!taze) coz();
    double x = v[16 + h];
    if (x >= 0.75 * 3.3) return 1;
    if (x <= 0.25 * 3.3) return 0;
    belirsiz++;                                                          // veri sayfasının söz vermediği aralık: rastgele oku
    return rng() & 1;
  }
  void coz() {
    std::vector<char> dy(bag.size(), 0), ust(HAT, 0), alt(HAT, 0);
    for (int tur = 0; tur < 40; tur++) {
      double a[32][33] = {};
      auto g = [&](int i, int j, double G) { a[i][i] += G; a[j][j] += G; a[i][j] -= G; a[j][i] -= G; };
      auto t = [&](int i, double G, double V) { a[i][i] += G; a[i][32] += G * V; };
      for (int i = 0; i < HAT; i++) {
        t(i, 1e-9, 0);
        g(i, 16 + i, 1 / seri);
        if (mod[i]) t(16 + i, 1 / 40.0, sev[i] * 3.3); else t(16 + i, 1 / cekme, sev[i] * 3.3);
        if (ust[i]) t(16 + i, 1 / 10.0, 3.6);
        if (alt[i]) t(16 + i, 1 / 10.0, -0.3);
      }
      for (size_t k = 0; k < bag.size(); k++) {
        const Bag& b = bag[k];
        if (!b.diyot) g(b.p, b.q, 1 / b.ohm);
        else if (dy[k]) { double G = 1 / b.ohm; g(b.p, b.q, G); a[b.p][32] += G * 0.6; a[b.q][32] -= G * 0.6; }
      }
      for (auto& k : kay) {
        if (k.eksi < 0) { t(k.arti, 1, k.v); continue; }
        g(k.arti, k.eksi, 1);
        a[k.arti][32] += k.v; a[k.eksi][32] -= k.v;
      }
      for (int i = 0; i < 32; i++) {
        int m = i;
        for (int r = i + 1; r < 32; r++) if (fabs(a[r][i]) > fabs(a[m][i])) m = r;
        for (int c = 0; c < 33; c++) std::swap(a[i][c], a[m][c]);
        for (int r = i + 1; r < 32; r++) { double f = a[r][i] / a[i][i]; if (f != 0) for (int c = i; c < 33; c++) a[r][c] -= f * a[i][c]; }
      }
      for (int i = 31; i >= 0; i--) { double s = a[i][32]; for (int c = i + 1; c < 32; c++) s -= a[i][c] * v[c]; v[i] = s / a[i][i]; }
      bool degis = false;
      for (size_t k = 0; k < bag.size(); k++) if (bag[k].diyot) {
        char y = v[bag[k].p] - v[bag[k].q] > 0.6 - 1e-6;
        if (y != dy[k]) { dy[k] = y; degis = true; }
      }
      for (int i = 0; i < HAT; i++) {
        char u = v[16 + i] > 3.6 + 1e-9, l = v[16 + i] < -0.3 - 1e-9;
        if (u != ust[i]) { ust[i] = u; degis = true; }
        if (l != alt[i]) { alt[i] = l; degis = true; }
        enAkim = std::max(enAkim, fabs(v[i] - v[16 + i]) / seri);
      }
      if (!degis) break;
    }
    taze = true;
  }
};

// Bire bir mantık: bağlı pimler aynı seviyeyi okur. Çok sayıda kabloyu hızlı denemek için.
struct Hizli : Donanim {
  int grup[HAT], mod[HAT], sev[HAT];
  Hizli() { for (int i = 0; i < HAT; i++) { grup[i] = i; mod[i] = sev[i] = 0; } }
  void birles(int p, int q) { int a = grup[p], b = grup[q]; for (int& g : grup) if (g == a) g = b; }
  void bosta(int h, int c) override { mod[h] = 0; sev[h] = c > 0; }
  void sur(int h, int s) override { mod[h] = 1; sev[h] = s; }
  int oku(int h) override { for (int i = 0; i < HAT; i++) if (mod[i] && grup[i] == grup[h]) return sev[i]; return sev[h]; }
  void bekle_us(int) override {}
};

static std::vector<Bag> saglam(const Kablo& k, double ohm = 0.2) {
  std::vector<Bag> b;
  for (int a = 0; a < k.pim; a++) if (k.esle[a] >= 0) b.push_back({a, UC + k.esle[a], ohm, false});
  return b;
}
static const Kablo& bul(const char* ad) { for (auto& k : KABLOLAR) if (!strcmp(k.ad, ad)) return k; printf("kablo yok: %s\n", ad); exit(2); }
static Sonuc sina(const Kablo& k, Donanim& d) { Olcum o; Sonuc s; tara(d, o); karar(k, o, s); return s; }
static Sonuc sinaH(const Kablo& k, const std::vector<Bag>& b) { Hizli d; for (auto& x : b) d.birles(x.p, x.q); return sina(k, d); }
static bool varTur(const Sonuc& s, Tur t) { for (int i = 0; i < s.n; i++) if (s.b[i].tur == t) return true; return false; }
static bool metinde(const Sonuc& s, const char* m) { for (int i = 0; i < s.n; i++) if (strstr(s.b[i].metin, m)) return true; return false; }
static bool ayniHat(const Kablo& k, int p, int q) {
  auto ad = [&](int h) { return std::string(h < UC ? k.hat_a[h] : k.hat_b[h - UC]); };
  return ad(p) == ad(q);
}

static void testSaglam() {
  for (auto& k : KABLOLAR) CHECK(sinaH(k, saglam(k)).karar == K_GECTI);
  // direnç ve iç çekme toleransı: sağlam kabloda hiçbir okuma belirsiz aralığa düşmemeli
  for (auto& k : KABLOLAR) for (double cek : {30e3, 45e3, 80e3}) for (double seri : {3300 * .95, 3300 * 1.05}) for (double r : {0.01, 50.0}) {
    Devre d; d.cekme = cek; d.seri = seri; d.bag = saglam(k, r);
    CHECK(sina(k, d).karar == K_GECTI);
    CHECK(d.belirsiz == 0);
  }
}
static void testKopuk() {
  for (auto& k : KABLOLAR) {
    auto b = saglam(k);
    for (size_t i = 0; i < b.size(); i++) {
      auto c = b; c.erase(c.begin() + i);
      Sonuc s = sinaH(k, c);
      if (c.empty()) { CHECK(s.karar == K_YOK); continue; }
      CHECK(s.karar == K_TAKMA && s.n == 1 && varTur(s, T_KOPUK));
      CHECK(s.b[0].hatlar == ((1u << b[i].p) | (1u << b[i].q)));
    }
    CHECK(sinaH(k, {}).karar == K_YOK);                                  // boş kutu asla "geçti" demez
  }
}
static void testKisa() {
  for (auto& k : KABLOLAR) for (int p = 0; p < k.pim; p++) for (int q = p + 1; q < k.pim; q++) for (int yan = 0; yan < 2; yan++) {
    auto b = saglam(k);
    b.push_back({p + yan * UC, q + yan * UC, 0.1, false});
    Sonuc s = sinaH(k, b);
    if (k.esle[p] >= 0 && k.esle[q] >= 0) CHECK(s.karar == (ayniHat(k, p, q) ? K_UYARI : K_TAKMA));
    else CHECK(s.karar == K_TAKMA || ayniHat(k, p, q));
    CHECK(varTur(s, ayniHat(k, p, q) ? T_AYNI : T_KISA) || k.esle[p] < 0);
    CHECK(!varTur(s, T_KOPUK));
  }
  Sonuc s = sinaH(bul("X5"), [] { auto b = saglam(bul("X5")); b.push_back({2, 3, .1, false}); return b; }());
  CHECK(metinde(s, "hücre kısa devre"));
}
static void testYer() {
  for (auto& k : KABLOLAR) for (int p = 0; p < k.pim; p++) for (int q = p + 1; q < k.pim; q++) {
    if (k.esle[p] < 0 || k.esle[q] < 0) continue;
    auto b = saglam(k);
    for (auto& x : b) if (x.p == p) x.q = UC + k.esle[q]; else if (x.p == q) x.q = UC + k.esle[p];
    Sonuc s = sinaH(k, b);
    CHECK(s.karar == (ayniHat(k, p, q) ? K_UYARI : K_TAKMA));
    CHECK(varTur(s, ayniHat(k, p, q) ? T_AYNI : T_YER) || varTur(s, T_TERS));
  }
}
static void testTers() {
  for (auto& k : KABLOLAR) {
    if (k.pim < 2) continue;
    std::vector<Bag> b, c;
    for (int a = 0; a < k.pim; a++) if (k.esle[a] >= 0) { b.push_back({a, UC + k.pim - 1 - a, .1, false}); c.push_back({a, UC + (a + k.pim / 2) % k.pim, .1, false}); }
    CHECK(sinaH(k, b).karar == K_TAKMA && varTur(sinaH(k, b), T_TERS));
    if (k.pim % 2 == 0 && k.pim >= 6) CHECK(sinaH(k, c).karar != K_GECTI);
  }
  // Micro-Fit'te iki sıranın yer değişmesi: X1'de besleme–toprak kısası yok ama düzen yanlış
  CHECK(metinde(sinaH(bul("X1"), [] { std::vector<Bag> b; for (int a = 0; a < 8; a++) b.push_back({a, UC + (a + 4) % 8, .1, false}); return b; }()), "İki sıra"));
}
static void testFazla() {
  auto b = saglam(bul("X5")); b.push_back({6, UC + 6, .1, false});
  Sonuc s = sinaH(bul("X5"), b);
  CHECK(s.karar == K_UYARI && varTur(s, T_FAZLA));
  CHECK(sinaH(bul("YL_P1"), saglam(bul("X1"))).karar == K_TAKMA);         // yanlış kablo seçili
  CHECK(sinaH(bul("X1"), saglam(bul("YL_P1"))).karar == K_TAKMA);
}
// Rastgele kablolar: "geçti" yalnız ve yalnız bağlantı kümesi beklenenle birebir aynıysa
static void testRastgele() {
  for (int n = 0; n < 200000; n++) {
    const Kablo& k = KABLOLAR[rng() % KABLO_N];
    auto b = saglam(k);
    int is = rng() % 4;
    for (int i = 0; i < is; i++) {
      int r = rng() % 3;
      if (r == 0 && !b.empty()) b.erase(b.begin() + rng() % b.size());
      else if (r == 1 && !b.empty()) b[rng() % b.size()].q = UC + rng() % UC;
      else { int p = rng() % HAT, q = rng() % HAT; if (p != q) b.push_back({p, q, .1, false}); }
    }
    Hizli x, y;
    for (auto& e : b) x.birles(e.p, e.q);
    for (auto& e : saglam(k)) y.birles(e.p, e.q);
    bool ayni = true;
    for (int p = 0; p < HAT; p++) for (int q = 0; q < HAT; q++) ayni &= (x.grup[p] == x.grup[q]) == (y.grup[p] == y.grup[q]);
    Sonuc s = sina(k, x);
    CHECK((s.karar == K_GECTI) == ayni);
    // tehlikeli birleşme hiçbir zaman yalnız "uyarı" olmaz
    bool farkli = false;
    for (int p = 0; p < HAT; p++) for (int q = p + 1; q < HAT; q++) if (x.grup[p] == x.grup[q] && !ayniHat(k, p, q)) farkli = true;
    if (farkli) CHECK(s.karar == K_TAKMA);
    for (int i = 0; i < s.n; i++) CHECK(s.b[i].metin[0] && strlen(s.b[i].metin) < sizeof s.b[i].metin - 1);
  }
}
static void testElektrik() {
  const Kablo& k = bul("X1");
  { Devre d; d.bag = saglam(k); d.bag[2].ohm = 1e6; CHECK(sina(k, d).karar == K_TAKMA); }                 // 1 MΩ = kopuk
  { Devre d; d.bag = saglam(k); d.bag.push_back({2, 6, 470, false}); CHECK(sina(k, d).karar == K_TAKMA); } // 470 Ω kaçak = kısa
  { Devre d; d.bag = saglam(k); d.bag[3].diyot = true; Sonuc s = sina(k, d); CHECK(s.karar == K_TAKMA); }
  { int yakalanan = 0;                                                     // 20 kΩ kaçak (nem, flux): okuma sınırda, çoğu taramada görülmeli
    for (int i = 0; i < 40; i++) { Devre d; d.bag = saglam(k); d.bag.push_back({2, 6, 20e3, false}); yakalanan += sina(k, d).karar == K_TAKMA; }
    CHECK(yakalanan >= 30); }
  // Bilinen sınır: 100 Ω'luk kötü krimp bu akımda sağlam tel gibi görünür. Belgede yazıyor; burada sabitleniyor.
  { Devre d; d.bag = saglam(k); d.bag[0].ohm = 100; CHECK(sina(k, d).karar == K_GECTI); }
  // Yanlışlıkla pil: kutu hiçbir hattı sürmeden durur, bacak akımı küçük kalır
  for (double v : {12.6, 9.9, 3.7}) for (int e : {1, -1}) {
    Devre d; d.kay.push_back({0, e, v});
    Sonuc s = sina(k, d);
    CHECK(s.karar == K_GERILIM);
    CHECK(d.surus == 0);                                                  // gerilim varken hiçbir hat sürülmez
    CHECK(d.enAkim < 0.004);
  }
  { Devre d; d.kay = {{1, 0, 4.2}, {2, 1, 4.2}, {3, 2, 4.2}}; CHECK(sina(k, d).karar == K_GERILIM); CHECK(d.enAkim < 0.004);  // 3S denge ucu
    printf("  denge ucu takılırsa bacak akımı ≤ %.2f mA\n", d.enAkim * 1000); }
  { Devre d; d.bag = saglam(k); d.kay.push_back({UC + 1, -1, 0}); CHECK(sina(k, d).karar == K_GERILIM); }  // öbür uç topraklı araçta
}

static std::vector<std::string> cik;
static void topla(const char* s) { cik.push_back(s); }
static bool cikti(const char* m) { for (auto& s : cik) if (s.find(m) != std::string::npos) return true; return false; }
static void testOturum() {
  uint32_t t = 0;
  { // kutu kablo takılıyken açılırsa sınama yapmaz
    Hizli d; Oturum o(d, topla);
    for (auto& e : saglam(bul("X1"))) d.birles(e.p, e.q);
    cik.clear(); o.komut("sec X1", t); o.adim(t += 120);
    CHECK(cikti("Kutu boş açılmalı") && !cikti("GEÇTİ"));
    Hizli bos; for (int i = 0; i < HAT; i++) d.grup[i] = bos.grup[i];
    o.adim(t += 120);
    for (auto& e : saglam(bul("X1"))) d.birles(e.p, e.q);
    cik.clear(); o.adim(t += 120);
    CHECK(cikti("GEÇTİ"));
    cik.clear(); o.adim(t += 120); CHECK(cik.empty());                    // değişmeyen sonuç tekrar yazılmaz
    cik.clear(); o.komut("sec yok", t); o.adim(t += 120); o.adim(t += 120); CHECK(cikti("tablosunda yok") && !cikti("GEÇTİ"));
    cik.clear(); o.komut("sec x1 ", t); o.adim(t += 120); CHECK(cikti("X1: GEÇTİ"));
  }
  { // sallama: tek taramalık kopma yakalanır
    for (int kop = 0; kop < 2; kop++) {
      Hizli d; Oturum o(d, topla); t = 0;
      o.adim(t); o.komut("sec X5", t);
      for (auto& e : saglam(bul("X5"))) d.birles(e.p, e.q);
      o.adim(t += 120); cik.clear(); o.komut("salla", t);
      CHECK(o.sallaniyor());
      for (int i = 0; o.sallaniyor(); i++) {
        int g = d.grup[3];
        if (kop && i == 777) d.grup[3] = 99;
        o.adim(t += 5);
        d.grup[3] = g;
      }
      CHECK(cikti(kop ? "TAKMA. 2001" : "sallama: GEÇTİ") || (kop && cikti("sallama: TAKMA")));
      if (kop) CHECK(cikti("A4"));
    }
  }
  { // makine kipi: her satır tek JSON, sonuç satırı bulgu sayısını söyler
    Hizli d; Oturum o(d, topla); t = 0;
    o.adim(t); cik.clear(); o.komut("makine 1", t); o.komut("sec X1", t);
    for (auto& e : saglam(bul("X1"))) if (e.p != 2) d.birles(e.p, e.q);
    o.adim(t += 120);
    CHECK(cikti("\"t\":\"merhaba\"") && cikti(TABLO_OZET) && cikti("\"karar\":\"TAKMA\",\"bulgu\":1"));
    for (auto& s : cik) CHECK(s.front() == '{' && s.back() == '}');
  }
}

// Ekranın örnek kipi için gerçek çekirdek çıktısı
static void ornekYaz(const char* yol) {
  struct Or { const char *ad, *baslik, *kablo; std::function<void(Devre&)> boz; };
  std::vector<Or> v = {
    {"saglam", "Sağlam kablo", "X1", [](Devre&) {}},
    {"kopuk", "Kopuk CANH teli", "X1", [](Devre& d) { d.bag.erase(d.bag.begin() + 2); }},
    {"kisa", "Besleme toprağa değiyor", "X1", [](Devre& d) { d.bag.push_back({0, 1, .1, false}); }},
    {"yer", "İki tel yer değişmiş", "X3L", [](Devre& d) { std::swap(d.bag[0].q, d.bag[2].q); }},
    {"ters", "Fiş ters krimplenmiş", "X5", [](Devre& d) { for (auto& b : d.bag) b.q = UC + 7 - b.p; }},
    {"pil", "Uçta gerilim var", "X5", [](Devre& d) { d.bag.clear(); d.kay = {{4, 5, 0.1}, {3, 4, 4.2}, {2, 3, 4.2}, {1, 2, 4.2}}; }},
  };
  FILE* f = fopen(yol, "w");
  fprintf(f, "// ÜRETİLDİ: masaustu/calistir.sh. Benzetilmiş kablolar, gerçek ölçüm değil.\nwindow.ORNEK = [\n");
  for (auto& x : v) {
    Devre d; Oturum o(d, topla);
    o.adim(0); cik.clear();
    o.komut("makine 1", 0); o.komut((std::string("sec ") + x.kablo).c_str(), 0);
    d.bag = saglam(bul(x.kablo)); x.boz(d);
    o.adim(200);
    fprintf(f, " {\"ad\":\"%s\",\"baslik\":\"%s\",\"kablo\":\"%s\",\"satir\":[", x.ad, x.baslik, x.kablo);
    for (size_t i = 0; i < cik.size(); i++) fprintf(f, "%s\n  %s", i ? "," : "", cik[i].c_str());
    fprintf(f, "]},\n");
  }
  fprintf(f, "];\n");
  fclose(f);
}

int main(int n, char** a) {
  testSaglam(); testKopuk(); testKisa(); testYer(); testTers(); testFazla(); testRastgele(); testElektrik(); testOturum();
  if (n > 1) ornekYaz(a[1]);
  printf("%d kablo, %d denetim, %d hata\n", KABLO_N, sayi, hata);
  return hata ? 1 : 0;
}
