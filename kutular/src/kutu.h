// Zifyr oyun kutuları ve cepteki STOP düğmesi: karar veren saf C++ çekirdek. Donanıma dokunmaz; kutu.ino pinleri okur ve paketi havaya verir.
// Masaüstünde sınanır: masaustu/calistir.sh. Paketler araç kartıyla aynı başlıktan gelir (pi/bolge/src/radyo.h). Belge: ../../kapisma.md
#pragma once
#include "radyo.h"
#include <stdio.h>
#include <stdlib.h>

namespace zk {
using namespace bm;

struct Renk { uint8_t r, g, b; };

// Ortak: anahtar, gönderim kuyruğu, "buradayım" paketi
class Kutu {
 public:
  explicit Kutu(uint8_t tur) : tur_(tur) {}
  void kur(uint16_t kimlik, uint32_t acilis, const uint8_t anahtar[16]) { v_.kur(kimlik, acilis); memcpy(k_, anahtar, 16); hazir_ = true; }
  bool hazir() const { return hazir_; }
  uint8_t tur() const { return tur_; }
  uint16_t kimlik() const { return v_.kimlik(); }
  void pilDusuk(bool d) { pil_ = d; }
  bool popHava(uint8_t out[RD_BOY]) {
    if (h_ == t_) return false;
    memcpy(out, q_[t_], RD_BOY);
    t_ = (t_ + 1) % N;
    return true;
  }

 protected:
  void gonder(uint8_t tip, const uint8_t y[RD_YUK]) {
    const int s = (h_ + 1) % N;
    if (!hazir_ || s == t_) return;
    v_.yaz(k_, tip, y, q_[h_]);
    h_ = s;
  }
  void buradayim(uint32_t now, uint8_t bayrak = 0) {
    if ((int32_t)(now - next_) < 0) return;
    next_ = now + 500;
    uint8_t y[RD_YUK];
    y[0] = (uint8_t)(tur_ | (bayrak | (pil_ ? KB_PIL : 0)) << 4);
    wr32(y + 1, now);
    gonder(RT_KUTU, y);
  }
  uint8_t k_[16] = {};
  bool pil_ = false;

 private:
  static constexpr int N = 8;
  const uint8_t tur_;
  bool hazir_ = false;
  Verici v_;
  uint8_t q_[N][RD_BOY];
  int h_ = 0, t_ = 0;
  uint32_t next_ = 0;
};

// Hedef: kızılötesi atış gelince ışığı yanar, vuruş no'su birkaç kez yayılır, 3 sn sonra yeniden kurulur
class HedefKutu : public Kutu {
 public:
  static constexpr uint32_t YANIK_MS = 3000;
  HedefKutu() : Kutu(KT_HEDEF) {}
  void vurus(uint8_t kod, uint32_t now) {
    if (!hazir() || !kod || yanik(now)) return;
    n_ = (uint8_t)(n_ == 255 ? 1 : n_ + 1);
    kod_ = kod; at_ = now; var_ = true; kac_ = 6; next_v_ = now;
  }
  void step(uint32_t now) {
    if (var_ && now - at_ >= YANIK_MS) var_ = false;
    if (kac_ && (int32_t)(now - next_v_) >= 0) {
      kac_--; next_v_ = now + 40;
      const uint8_t y[RD_YUK] = {n_, kod_, 0, 0, 0};
      gonder(RT_HEDEF, y);
    }
    buradayim(now);
  }
  bool yanik(uint32_t now) const { return var_ && now - at_ < YANIK_MS; }
  Renk isik(uint32_t now) const {                                       // hazır: kısık mavi; vuruldu: yanıp sönen kırmızı
    if (!hazir()) return Renk{20, 10, 0};
    if (!yanik(now)) return Renk{0, 0, 40};
    return ((now - at_) / 120) & 1 ? Renk{40, 0, 0} : Renk{255, 0, 0};
  }

 private:
  uint8_t n_ = 0, kod_ = 0, kac_ = 0;
  bool var_ = false;
  uint32_t at_ = 0, next_v_ = 0;
};

// Bitiş kapısı: ışın kesilince o anı KENDİ saatiyle damgalar. Tur süresi iki damganın farkıdır; paketin ne zaman ulaştığı önemsizdir.
class KapiKutu : public Kutu {
 public:
  static constexpr uint32_t ARA_MS = 400, ENGEL_MS = 2000;              // aynı aracın gövdesi ve tekerleri tek geçiştir
  KapiKutu() : Kutu(KT_KAPI) {}
  // kesik: ışın şimdi kapalı mı. at: kenarın kesmede okunan anı (döngü gecikmesi süreye girmesin)
  void isin(bool kesik, uint32_t at) {
    if (kesik == kesik_) return;
    kesik_ = kesik;
    if (!kesik) { acildi_ = at; return; }
    kesildi_ = at;
    if (!hazir() || (gecti_ && at - acildi_ < ARA_MS)) return;
    gecti_ = true;
    n_ = (uint8_t)(n_ == 255 ? 1 : n_ + 1);
    ms_ = at; kac_ = 8; next_v_ = at;
  }
  void step(uint32_t now) {
    if (kac_ && (int32_t)(now - next_v_) >= 0) {
      kac_--; next_v_ = now + 40;
      uint8_t y[RD_YUK];
      y[0] = n_; wr32(y + 1, ms_);
      gonder(RT_KAPI, y);
    }
    buradayim(now, engel(now) ? KB_ENGEL : 0);
  }
  bool engel(uint32_t now) const { return kesik_ && now - kesildi_ > ENGEL_MS; }
  Renk isik(uint32_t now) const {
    if (!hazir()) return Renk{20, 10, 0};
    if (engel(now)) return (now / 250) & 1 ? Renk{255, 60, 0} : Renk{0, 0, 0};      // hizalı değil ya da önü kapalı
    return gecti_ && now - ms_ < 600 ? Renk{255, 255, 255} : Renk{0, 40, 0};
  }

 private:
  bool kesik_ = false, gecti_ = false;
  uint8_t n_ = 0, kac_ = 0;
  uint32_t ms_ = 0, acildi_ = 0, kesildi_ = 0, next_v_ = 0;
};

// Trafik ışığı: yeşil → sarı → kırmızı döngüsü, rengi ve kalan süreyi yayar
class IsikKutu : public Kutu {
 public:
  IsikKutu() : Kutu(KT_ISIK) {}
  void sure(uint16_t yesil_ds, uint16_t sari_ds, uint16_t kirmizi_ds, uint8_t isaret) {
    s_[IR_YESIL] = sinir(yesil_ds); s_[IR_SARI] = sinir(sari_ds); s_[IR_KIRMIZI] = sinir(kirmizi_ds); isaret_ = isaret;
  }
  void step(uint32_t now) {
    if (!basladi_) { basladi_ = true; at_ = now; renk_ = IR_KIRMIZI; next_y_ = now; }
    while (now - at_ >= 100u * s_[renk_]) { at_ += 100u * s_[renk_]; renk_ = sonraki(renk_); next_y_ = now; }
    if ((int32_t)(now - next_y_) >= 0) {
      next_y_ = now + 200;
      const uint32_t kalan = s_[renk_] - (now - at_) / 100;
      const uint8_t y[RD_YUK] = {renk_, (uint8_t)kalan, sonraki(renk_), isaret_, 0};
      gonder(RT_ISIK, y);
    }
    buradayim(now);
  }
  uint8_t renk() const { return renk_; }
  static uint8_t sonraki(uint8_t r) { return r == IR_YESIL ? IR_SARI : r == IR_SARI ? IR_KIRMIZI : IR_YESIL; }

 private:
  static uint16_t sinir(uint16_t d) { return d < 10 ? 10 : d > 250 ? 250 : d; }      // 1 … 25 sn: kalan süre bir bayta sığar
  uint16_t s_[4] = {0, 60, 20, 80};
  uint8_t renk_ = IR_KIRMIZI, isaret_ = 0;
  bool basladi_ = false;
  uint32_t at_ = 0, next_y_ = 0;
};

// Cepteki STOP düğmesi. Yalnız durdurur: yollayabildiği tek şey "basılı" ve "buradayım"dır, durmayı kaldıran bir paket yoktur.
class StopDugme : public Kutu {
 public:
  StopDugme() : Kutu(KT_STOP) {}
  void bas(bool b) { if (b && !basili_) next_s_ = son_; basili_ = b; }    // ilk paket hemen
  void hava(const uint8_t* p, int n) {
    RadyoPaket q;
    if (!hazir() || !radyoCoz(k_, p, n, q) || q.tip != RT_DAVET) return;
    if (var_ && !dahaYeni(q.acilis, q.sira, acilis_, sira_)) return;
    var_ = true; acilis_ = q.acilis; sira_ = q.sira;
    taze_ = rd32(q.yuk); duyuldu_ = son_;
  }
  void step(uint32_t now) {
    son_ = now;
    if ((int32_t)(now - next_s_) < 0) return;
    next_s_ = now + (basili_ ? 30 : 100);
    if (!basili_ && !bagli(now)) return;                                 // araç yoksa boşuna yollama; basılıysa yine de yolla
    uint8_t y[RD_YUK];
    wr32(y, taze_); y[4] = (uint8_t)((basili_ ? 1 : 0) | (pil_ ? 2 : 0));
    gonder(RT_STOP, y);
  }
  bool bagli(uint32_t now) const { return var_ && now - duyuldu_ < 1000; }
  Renk isik(uint32_t now) const {
    if (!hazir()) return Renk{20, 10, 0};
    if (basili_) return Renk{255, 0, 0};
    if (!bagli(now)) return (now / 300) & 1 ? Renk{120, 0, 0} : Renk{0, 0, 0};       // araca ulaşmıyor: güvenme
    return pil_ ? Renk{80, 40, 0} : Renk{0, 40, 0};
  }

 private:
  bool basili_ = false, var_ = false;
  uint32_t acilis_ = 0, sira_ = 0, taze_ = 0, duyuldu_ = 0, son_ = 0, next_s_ = 0;
};

// Eşleme satırı, yalnız USB kablosundan: "ESLE <32 onaltılık hane> <kanal>\n". Havadan anahtar gelmez.
inline bool esleCoz(const char* s, uint8_t anahtar[16], uint8_t& kanal) {
  if (strncmp(s, "ESLE ", 5)) return false;
  s += 5;
  uint8_t top = 0;
  for (int i = 0; i < 16; i++) {
    int v = 0;
    for (int j = 0; j < 2; j++) {
      const char c = *s++;
      const int h = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1;
      if (h < 0) return false;
      v = v * 16 + h;
    }
    anahtar[i] = (uint8_t)v; top |= anahtar[i];
  }
  if (*s++ != ' ') return false;
  const int k = atoi(s);
  if (!top || k < 1 || k > 13) return false;
  kanal = (uint8_t)k;
  return true;
}
inline const char* turAdi(uint8_t t) { return t == KT_HEDEF ? "hedef" : t == KT_KAPI ? "kapi" : t == KT_ISIK ? "isik" : "stop"; }

}  // namespace zk
