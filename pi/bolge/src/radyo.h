// Kısa menzilli radyo (ESP-NOW): araçlar arası haber, oyun kutuları (hedef, kapı, trafik ışığı) ve cepteki STOP düğmesi.
// Saf C++: paket, kimlik doğrulama, tekrar koruması ve STOP kuralı burada; havaya yazıp okumayı bolge.ino ve kutular/kutu.ino yapar.
// Araç kartı, kutular ve masaüstü testleri aynı başlığı kullanır; Python eşi pi/radyo.py (test_radyo.py ikisini karşılaştırır).
// Belge: ../../../kapisma.md § 2
#pragma once
#include "protokol.h"

namespace bm {

constexpr uint8_t RD_IM = 0x5A, RD_SURUM = 1;
constexpr int RD_YUK = 5, RD_BOY = 25;             // im | sürüm << 4, tip | kimlik u16 | açılış u32 | sıra u32 | 5 bayt yük | 8 bayt özet
enum RadyoTip : uint8_t {
  RT_ARAC = 1,      // araç → araçlar: [hız 0,05 m/s][bayrak RadyoArac][yavaşlama 0,1 m/s²][işaret no][IR kodu]   10 Hz
  RT_DAVET = 2,     // araç → düğme (araç anahtarı): [taze sayı u32][STOP açık mı]   5 Hz
  RT_STOP = 3,      // düğme → araç (araç anahtarı): [taze sayı u32][bayrak: 1 basılı, 2 pil düşük]
  RT_HEDEF = 4,     // hedef → herkes: [vuruş no][vuranın IR kodu][0][0][0]   aynı vuruş birkaç kez yollanır
  RT_KAPI = 5,      // kapı → herkes: [geçiş no][kapı saati ms u32]             aynı geçiş birkaç kez yollanır
  RT_KUTU = 6,      // kutu → herkes: [KutuTur | bayrak << 4][kutu saati ms u32]   2 Hz
  RT_ISIK = 7,      // trafik ışığı → herkes: [renk][kalan 0,1 sn][sonraki renk][işaret no][0]   5 Hz
  RT_VURUS = 8,     // vurulan araç → araçlar: [vuruş no][vuranın IR kodu][kalan can][0][0]
};
enum RadyoArac : uint8_t { RA_FREN = 1, RA_SERT = 2, RA_STOP = 4, RA_GERI = 8 };
enum KutuTur : uint8_t { KT_HEDEF = 1, KT_KAPI = 2, KT_ISIK = 3, KT_STOP = 4 };
enum KutuBayrak : uint8_t { KB_PIL = 1, KB_ENGEL = 2 };                 // pil düşük; kapının ışını sürekli kapalı
enum IsikRenk : uint8_t { IR_KIRMIZI = 1, IR_SARI = 2, IR_YESIL = 3 };
enum StopKip : uint8_t { SK_KAPALI = 0, SK_DUGME = 1, SK_SINYAL = 2 };  // 1: yalnız basınca durur; 2: düğmenin sinyali kesilirse de durur
enum RadyoBayrak : uint8_t { RB_AYARLI = 1, RB_DUGME = 2, RB_BASILI = 4, RB_KESIK = 8, RB_PIL = 16 };
constexpr uint8_t ESTOP_RADYO = 0x52, ESTOP_KESIK = 0x53;               // ESTOP karesinin nedeni: düğme; düğmenin sinyali kesildi
constexpr uint32_t RD_KESIK_MS = 1000, RD_BASILI_MS = 500, RD_DAVET_MS = 200, RD_YAY_MS = 100, RD_PI_MS = 600;
constexpr uint32_t RD_TAZE = 6;                                         // düğme en çok bu kadar eski daveti yineleyebilir (≈ 1,2 sn)

inline uint32_t rd32(const uint8_t* p) { return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24; }
inline void wr32(uint8_t* p, uint32_t v) { for (int i = 0; i < 4; i++) p[i] = (uint8_t)(v >> (8 * i)); }

// SipHash-2-4 (Aumasson, Bernstein): 16 bayt anahtar → 8 bayt özet. Kısa paketler için yapılmış kimlik doğrulama işlevi.
inline uint64_t sipHash(const uint8_t k[16], const uint8_t* p, int n) {
  uint64_t k0 = (uint64_t)rd32(k) | (uint64_t)rd32(k + 4) << 32, k1 = (uint64_t)rd32(k + 8) | (uint64_t)rd32(k + 12) << 32;
  uint64_t v0 = k0 ^ 0x736f6d6570736575ULL, v1 = k1 ^ 0x646f72616e646f6dULL, v2 = k0 ^ 0x6c7967656e657261ULL, v3 = k1 ^ 0x7465646279746573ULL;
  auto rol = [](uint64_t x, int b) { return (x << b) | (x >> (64 - b)); };
  auto tur = [&](int kac) {
    while (kac--) {
      v0 += v1; v1 = rol(v1, 13); v1 ^= v0; v0 = rol(v0, 32);
      v2 += v3; v3 = rol(v3, 16); v3 ^= v2;
      v0 += v3; v3 = rol(v3, 21); v3 ^= v0;
      v2 += v1; v1 = rol(v1, 17); v1 ^= v2; v2 = rol(v2, 32);
    }
  };
  uint64_t m = 0;
  int i = 0;
  for (; i + 8 <= n; i += 8) {
    m = (uint64_t)rd32(p + i) | (uint64_t)rd32(p + i + 4) << 32;
    v3 ^= m; tur(2); v0 ^= m;
  }
  m = (uint64_t)(n & 0xFF) << 56;
  for (int j = 0; i + j < n; j++) m |= (uint64_t)p[i + j] << (8 * j);
  v3 ^= m; tur(2); v0 ^= m;
  v2 ^= 0xFF; tur(4);
  return v0 ^ v1 ^ v2 ^ v3;
}

struct RadyoPaket { uint8_t tip; uint16_t kimlik; uint32_t acilis, sira; uint8_t yuk[RD_YUK]; };

// Gönderen: açılış sayısı kalıcı bellekte her açılışta 1 artar, böylece (açılış, sıra) hiç geri gitmez
class Verici {
 public:
  void kur(uint16_t kimlik, uint32_t acilis) { kimlik_ = kimlik; acilis_ = acilis; }
  uint16_t kimlik() const { return kimlik_; }
  uint32_t acilis() const { return acilis_; }
  void yaz(const uint8_t anahtar[16], uint8_t tip, const uint8_t yuk[RD_YUK], uint8_t out[RD_BOY]) {
    out[0] = RD_IM; out[1] = (uint8_t)(RD_SURUM << 4 | tip);
    wr16(out + 2, kimlik_); wr32(out + 4, acilis_); wr32(out + 8, ++sira_);
    memcpy(out + 12, yuk, RD_YUK);
    const uint64_t h = sipHash(anahtar, out, RD_BOY - 8);
    for (int i = 0; i < 8; i++) out[RD_BOY - 8 + i] = (uint8_t)(h >> (8 * i));
  }

 private:
  uint16_t kimlik_ = 0;
  uint32_t acilis_ = 0, sira_ = 0;
};

inline bool radyoBizim(const uint8_t* p, int n) { return n == RD_BOY && p[0] == RD_IM && p[1] >> 4 == RD_SURUM; }
inline bool radyoCoz(const uint8_t anahtar[16], const uint8_t* p, int n, RadyoPaket& o) {
  if (!radyoBizim(p, n)) return false;
  const uint64_t h = sipHash(anahtar, p, RD_BOY - 8);
  uint8_t fark = 0;
  for (int i = 0; i < 8; i++) fark |= (uint8_t)(p[RD_BOY - 8 + i] ^ (uint8_t)(h >> (8 * i)));
  if (fark) return false;
  o.tip = p[1] & 15; o.kimlik = rd16(p + 2); o.acilis = rd32(p + 4); o.sira = rd32(p + 8);
  memcpy(o.yuk, p + 12, RD_YUK);
  return true;
}
inline bool dahaYeni(uint32_t a1, uint32_t s1, uint32_t a0, uint32_t s0) { return a1 > a0 || (a1 == a0 && s1 > s0); }

// Gönderen başına son sayaç: aynı paket ikinci kez kabul edilmez
template <int N>
class TekrarKoruma {
 public:
  bool kabul(const RadyoPaket& p, uint32_t now) {
    int bos = -1;
    for (int i = 0; i < N; i++) {
      if (var_[i] && id_[i] == p.kimlik) {
        if (!dahaYeni(p.acilis, p.sira, ac_[i], si_[i])) return false;
        ac_[i] = p.acilis; si_[i] = p.sira; at_[i] = now;
        return true;
      }
      if (bos < 0 && (!var_[i] || now - at_[i] > 600000u)) bos = i;      // 10 dk susan gönderenin yeri boşalır
    }
    if (bos < 0) return false;
    var_[bos] = true; id_[bos] = p.kimlik; ac_[bos] = p.acilis; si_[bos] = p.sira; at_[bos] = now;
    return true;
  }
  void sil() { for (bool& v : var_) v = false; }

 private:
  bool var_[N] = {};
  uint16_t id_[N] = {};
  uint32_t ac_[N] = {}, si_[N] = {}, at_[N] = {};
};

// Araçtaki radyo (ön kart). Ayar Pi'den parça parça gelir (RADYO_CFG); iki anahtar vardır:
//   araç anahtarı  yalnız bu araç ve onun düğmesi bilir, STOP yalnız bununla geçer
//   saha anahtarı  aynı alanda oynayan araçlar ve kutular paylaşır, hiçbir paketi aracı durduramaz
class RadyoKart {
 public:
  void basla(uint32_t acilis) { var_ = true; acilis_ = acilis; }
  bool var() const { return var_; }
  bool ayarli() const { return ayarli_; }
  uint8_t kanal() const { return ayarli_ ? kanal_ : 0; }
  // RADYO_CFG: [0 | kimlik u16 | kanal | STOP kipi]   [1…5 | 7 bayt]: araç anahtarı + saha anahtarı (32 bayt)   [15 | crc16]: uygula
  void ayar(const uint8_t* d, uint8_t n) {
    if (!var_ || n < 1) return;
    if (d[0] == 0 && n >= 5) memcpy(ham_, d + 1, 4);
    else if (d[0] >= 1 && d[0] <= 5) for (int i = 0; i < 7 && i + 1 < n; i++) { int k = (d[0] - 1) * 7 + i; if (k < 32) ham_[4 + k] = d[1 + i]; }
    else if (d[0] == 15 && n >= 3) {
      const uint16_t oz = crc16(ham_, sizeof ham_);
      if (oz != rd16(d + 1) || (ayarli_ && oz == ozet_)) return;                    // eksik parça ya da aynı ayar
      const bool ayni = ayarli_ && !memcmp(arac_, ham_ + 4, 16);
      verici_.kur(rd16(ham_), acilis_);
      kanal_ = ham_[2] >= 1 && ham_[2] <= 13 ? ham_[2] : 1;
      kip_ = ham_[3] <= SK_SINYAL ? ham_[3] : (uint8_t)SK_SINYAL;                   // bilinmeyen kip: sıkı olanı
      memcpy(arac_, ham_ + 4, 16); memcpy(saha_, ham_ + 20, 16);
      if (!ayni) { dugme_var_ = basili_ = pil_ = duyuldu_ = false; }
      ozet_ = oz; ayarli_ = bildir_ = true; kuruldu_ = now_;
    }
  }
  // Pi'nin yayın isteği (RADYO_YAY): [tip | 5 bayt]. ARAC Pi susunca 0,6 sn sonra kesilir, ötekiler bir kez gider.
  void yay(const uint8_t* d, uint8_t n) {
    if (!ayarli_ || n < 6) return;
    if (d[0] == RT_ARAC) { memcpy(haber_, d + 1, RD_YUK); haber_at_ = now_; haber_var_ = true; }
    else if (d[0] == RT_VURUS) { memcpy(vurus_, d + 1, RD_YUK); vurus_kac_ = 5; }
  }
  // Havadan gelen paket. true: Pi'ye çıkacak olay var (popOlay)
  void hava(const uint8_t* p, int n) {
    if (!ayarli_ || !radyoBizim(p, n)) return;
    const uint8_t tip = p[1] & 15;
    RadyoPaket q;
    if (tip == RT_STOP) {
      if (kip_ == SK_KAPALI || !radyoCoz(arac_, p, n, q)) { ret_++; return; }        // başkasının düğmesi burada elenir
      if (dugme_var_ && !dahaYeni(q.acilis, q.sira, d_acilis_, d_sira_)) { ret_++; return; }
      const bool taze = davet_ - rd32(q.yuk) < RD_TAZE;                             // bizim son davetlerimizden birine yanıt mı
      if (q.yuk[4] & 1) { basili_ = true; basili_at_ = now_; bildir_ = true; }       // bayat da olsa durdurmak güvenli taraf
      else if (!taze) { ret_++; return; }                                            // bayat "ben buradayım" sayılmaz
      else if (basili_) { basili_ = false; bildir_ = true; }
      dugme_var_ = true; d_acilis_ = q.acilis; d_sira_ = q.sira; al_++;
      if (taze) { if (!duyuldu_) bildir_ = true; duyuldu_ = true; duyuldu_at_ = now_; pil_ = (q.yuk[4] & 2) != 0; }
      return;
    }
    if (tip == RT_DAVET || !radyoCoz(saha_, p, n, q) || q.kimlik == verici_.kimlik() || !koruma_.kabul(q, now_)) { ret_++; return; }
    al_++;
    const int s = (oh_ + 1) % OLAY_N;
    if (s == ot_) return;                                                            // Pi yetişmiyor: haber eskir, atılır
    olay_[oh_][0] = q.tip; wr16(olay_[oh_] + 1, q.kimlik); memcpy(olay_[oh_] + 3, q.yuk, RD_YUK);
    oh_ = s;
  }
  void step(uint32_t now) {
    now_ = now;
    if (!ayarli_) return;
    if (duyuldu_ && now - duyuldu_at_ > RD_KESIK_MS) { duyuldu_ = false; bildir_ = true; }
    if (basili_ && now - basili_at_ > RD_BASILI_MS) { basili_ = false; bildir_ = true; }   // ESTOP yine kilitli kalır, panelden kaldırılır
    if (kip_ != SK_KAPALI && (int32_t)(now - next_davet_) >= 0) {
      next_davet_ = now + RD_DAVET_MS;
      davet_ = davet_ ? davet_ + 1 : (acilis_ << 16) + 1;
      uint8_t y[RD_YUK];
      wr32(y, davet_); y[4] = basili_ ? 1 : 0;
      gonder(arac_, RT_DAVET, y);
    }
    if (haber_var_ && now - haber_at_ > RD_PI_MS) haber_var_ = false;
    if (haber_var_ && (int32_t)(now - next_haber_) >= 0) { next_haber_ = now + RD_YAY_MS; gonder(saha_, RT_ARAC, haber_); }
    if (vurus_kac_ && (int32_t)(now - next_vurus_) >= 0) { next_vurus_ = now + 40; vurus_kac_--; gonder(saha_, RT_VURUS, vurus_); }
  }
  // STOP kuralı. 0: yok; yoksa ESTOP nedeni. Yeni ayardan sonra düğmenin bulunması için RD_KESIK_MS tanınır.
  uint8_t dur() const {
    if (!ayarli_ || kip_ == SK_KAPALI) return 0;
    if (basili_) return ESTOP_RADYO;
    return kip_ == SK_SINYAL && !duyuldu_ && now_ - kuruldu_ > RD_KESIK_MS ? ESTOP_KESIK : 0;
  }
  bool popHava(uint8_t out[RD_BOY]) {
    if (hh_ == ht_) return false;
    memcpy(out, hava_[ht_], RD_BOY);
    ht_ = (ht_ + 1) % HAVA_N;
    return true;
  }
  bool popOlay(uint8_t d[8]) {
    if (oh_ == ot_) return false;
    memcpy(d, olay_[ot_], 8);
    ot_ = (ot_ + 1) % OLAY_N;
    return true;
  }
  bool popBildir() { bool b = bildir_; bildir_ = false; return b; }
  // RADYO_DURUM: [RadyoBayrak][STOP kipi][düğmeden beri 10 ms, 255: hiç][ayar özeti u16][alınan][geri çevrilen]
  void durum(uint8_t d[7]) const {
    const uint32_t yas = duyuldu_ ? (now_ - duyuldu_at_) / 10 : 255;
    d[0] = (uint8_t)((ayarli_ ? RB_AYARLI : 0) | (duyuldu_ ? RB_DUGME : 0) | (basili_ ? RB_BASILI : 0) | (dur() == ESTOP_KESIK ? RB_KESIK : 0) | (pil_ ? RB_PIL : 0));
    d[1] = kip_; d[2] = (uint8_t)(yas > 255 ? 255 : yas); wr16(d + 3, ayarli_ ? ozet_ : 0); d[5] = al_; d[6] = ret_;
  }

 private:
  static constexpr int HAVA_N = 8, OLAY_N = 16;
  void gonder(const uint8_t k[16], uint8_t tip, const uint8_t* y) {
    const int s = (hh_ + 1) % HAVA_N;
    if (s == ht_) return;
    verici_.yaz(k, tip, y, hava_[hh_]);
    hh_ = s;
  }
  bool var_ = false, ayarli_ = false, bildir_ = false;
  uint8_t ham_[36] = {}, arac_[16] = {}, saha_[16] = {}, kanal_ = 1, kip_ = 0, al_ = 0, ret_ = 0;
  uint16_t ozet_ = 0;
  uint32_t acilis_ = 0, now_ = 0, kuruldu_ = 0;
  Verici verici_;
  TekrarKoruma<16> koruma_;
  bool dugme_var_ = false, duyuldu_ = false, basili_ = false, pil_ = false;
  uint32_t d_acilis_ = 0, d_sira_ = 0, duyuldu_at_ = 0, basili_at_ = 0, davet_ = 0, next_davet_ = 0;
  uint8_t haber_[RD_YUK] = {}, vurus_[RD_YUK] = {}, vurus_kac_ = 0;
  bool haber_var_ = false;
  uint32_t haber_at_ = 0, next_haber_ = 0, next_vurus_ = 0;
  uint8_t hava_[HAVA_N][RD_BOY], olay_[OLAY_N][8];
  int hh_ = 0, ht_ = 0, oh_ = 0, ot_ = 0;
};

}  // namespace bm
