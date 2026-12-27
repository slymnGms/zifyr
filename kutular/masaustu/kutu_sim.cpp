// Kutunun gerçek çekirdeğini bilgisayarda çalıştırır; Python testleri ve kutular/sahte.py buna satır yollar, her yanıt "." ile biter.
//   kutu_sim hedef|kapi|isik|stop
//   E <ESLE satırı> <kimlik> <açılış>  eşle     T <ms>  saati ilerlet (5 ms adım); çıkan paketler "A <hex>"
//   H <hex>  havadan paket (yalnız STOP düğmesi dinler)     V <kod>  hedefe atış     I <0|1>  kapı ışını kesik mi
//   B <0|1>  düğme     S <yeşil> <sarı> <kırmızı> <işaret>  0,1 sn     Q  ışık rengi "Q r g b", trafik ışığında "Q <renk>"
#include "../../pi/bolge/src/ir.h"
#include "../src/kutu.h"
#include <iostream>
#include <sstream>
#include <string>
using namespace zk;

static HedefKutu hedef;
static KapiKutu kapi;
static IsikKutu isik;
static StopDugme stop;
int main(int argc, char** argv) {
  const std::string tur = argc > 1 ? argv[1] : "";
  Kutu* k = tur == "hedef" ? (Kutu*)&hedef : tur == "kapi" ? (Kutu*)&kapi : tur == "isik" ? (Kutu*)&isik : tur == "stop" ? (Kutu*)&stop : nullptr;
  if (!k) { fprintf(stderr, "kutu_sim hedef|kapi|isik|stop\n"); return 2; }
  uint32_t now = 0;
  auto adim = [&]() { if (k == &hedef) hedef.step(now); else if (k == &kapi) kapi.step(now); else if (k == &isik) isik.step(now); else stop.step(now); };
  auto bosalt = [&]() { uint8_t p[RD_BOY]; while (k->popHava(p)) { printf("A "); for (uint8_t b : p) printf("%02x", b); printf("\n"); } };
  std::string s;
  while (std::getline(std::cin, s)) {
    std::istringstream in(s.size() > 1 ? s.substr(2) : "");
    const char c = s.empty() ? 0 : s[0];
    if (c == 'E') {
      std::string a, b, kn;
      unsigned kim = 0; unsigned long ac = 0;
      in >> a >> b >> kn >> kim >> ac;
      uint8_t an[16], kanal;
      if (esleCoz((a + " " + b + " " + kn).c_str(), an, kanal)) { k->kur((uint16_t)kim, (uint32_t)ac, an); printf("TAMAM\n"); } else printf("OLMADI\n");
    } else if (c == 'T') { uint32_t son = 0; in >> son; while (now < son) { now += son - now < 5 ? son - now : 5; adim(); bosalt(); } }
    else if (c == 'H') { std::string h; in >> h; uint8_t p[64]; int n = 0; for (; n < 64 && 2 * n + 1 < (int)h.size(); n++) p[n] = (uint8_t)strtoul(h.substr(2 * n, 2).c_str(), nullptr, 16); if (k == &stop) stop.hava(p, n); }
    else if (c == 'V') { int v = 0; in >> v; IrDarbe d[IR_DARBE]; IrCoz cz; irKare((uint8_t)v, d); for (const IrDarbe& a : d) { cz.darbe(true, a.acik_us); if (cz.darbe(false, a.kapali_us)) hedef.vurus(cz.kod(), now); } }
    else if (c == 'I') { int v = 0; in >> v; kapi.isin(v != 0, now); }
    else if (c == 'B') { int v = 0; in >> v; stop.bas(v != 0); }
    else if (c == 'S') { unsigned y = 0, sa = 0, ki = 0, is = 0; in >> y >> sa >> ki >> is; isik.sure((uint16_t)y, (uint16_t)sa, (uint16_t)ki, (uint8_t)is); }
    else if (c == 'Q') {
      if (k == &isik) printf("Q %d\n", isik.renk());
      else { const Renk r = k == &hedef ? hedef.isik(now) : k == &kapi ? kapi.isik(now) : stop.isik(now); printf("Q %d %d %d\n", r.r, r.g, r.b); }
    }
    printf(".\n");
    fflush(stdout);
  }
  return 0;
}
