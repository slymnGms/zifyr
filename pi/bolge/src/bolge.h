// Bölge kartının çekirdeği: durum makinesi, CAN alma / gönderme, LED akışı ve Pi'siz desenler, servolar, girişler,
// sıcaklık / fan, arıza kodları, teşhis ekranı. Donanıma dokunmaz: bolge.ino pinleri okur, sonuçları yazar.
// Masaüstünde clang++ ile derlenir (masaustu/test_cekirdek.cpp, masaustu/bolge_sim.cpp).
//
// Durumlar:  WAIT  Pi ile eşleşmedi (açılış deseni)        RUN      Pi'nin kareleri ve komutları uygulanır
//            SAFE  eşleşmişti, Pi 600 ms sustu ya da Pi istedi: park / uyarı ışığı, servolar güvenli konumda,
//                  çıkışlar kapalı, sürüş izni hattı düşük
//            SERVICE  Pi servis modunda: kehribar nabız, servolar serbest
//            BLACKOUT Pi düzgün kapandı: ışıklar sönük   ESTOP  acil durdurma (Pi silene kadar kilitli)
#pragma once
#include "dtc.h"
#include "efekt.h"
#include "ekran.h"
#include "led_akis.h"
#include "park.h"
#include "radyo.h"
#include "sade.h"
#include "servo.h"
#include "termal.h"

namespace bm {

class Zone {
 public:
  explicit Zone(uint8_t zone) : zone_(zone), k_((uint8_t)(zone - 1)), leds_(zonePixels(zone)) {
    for (const ServoDef& s : SERVOS)
      if (s.zone == zone && s.ch < MAX_SERVOS) servo_[s.ch].init(s);
    memset(px_, 0, sizeof px_);
    memset(ring_px_, 0, sizeof ring_px_);
    park_.begin(zone);
    panel_present_ = zonePanelMask(zone);
  }

  void begin(uint32_t now, uint8_t reset_reason = 0) {
    boot_ms_ = last_step_ = now;
    reset_reason_ = reset_reason;
    state_ = ZS_WAIT;
    next_hello_ = now;
    next_hb_ = now + 20u * zone_;                // bölgeler aynı anda konuşmasın
    next_thermal_ = now + 300 + 100u * zone_;
    next_misc_ = now + 500 + 100u * zone_;
    next_servo_ = now + 250;
    next_lock_ = now + 400;
    next_dtc_ = now + 700 + 100u * zone_;
    next_render_ = now;
    next_panel_ = now + 600 + 100u * zone_;
    next_ring_ = now;
  }

  // ---- CAN girişi ---------------------------------------------------------
  void onCan(const CanFrame& f, uint32_t now) {
    const uint16_t base = idBase(f.id);
    const uint8_t node = idNode(f.id);
    const uint8_t* d = f.d;
    if (base == ID_ESTOP) { estop_ = true; hb_now_ = true; return; }
    if (base == ID_HEARTBEAT) { if (node == N_PI && f.len >= 8) onPiHeartbeat(d, now); return; }
    if (base == ID_THERMAL && node >= N_F && node <= N_R && node != zone_) {      // öbür kartların sıcaklığı: fan kararı için
      if (f.len >= 8) { Peer& p = peer_[node - 1]; p.board = (int16_t)rd16(d); p.air = (int16_t)rd16(d + 2); p.flags = d[7]; p.at = now; p.seen = true; }
      return;
    }
    if (node != zone_ && node != 0) return;      // başka bölgeye ya da başka bölgeden
    switch (base) {
      case ID_MODE_CMD:
        if (f.len < 1) break;
        if (f.len >= 2 && (d[1] & MCF_CLEAR_ESTOP)) estop_ = false;
        if (d[0] == MC_RUN) { forced_safe_ = service_ = blackout_ = false; }
        else if (d[0] == MC_SAFE) { forced_safe_ = true; service_ = false; }
        else if (d[0] == MC_BLACKOUT) blackout_ = true;
        else if (d[0] == MC_SERVICE) { service_ = true; forced_safe_ = false; }
        break;
      case ID_PAIR:
        if (f.len < 4) break;
        if (d[3] == PAIR_FORGET) { paired_ = false; next_hello_ = now; hb_now_ = true; break; }   // Pi (yeniden) başladı: tanış
        if (d[3] == 0 && d[0] == PROTO_MAJOR) { if (!paired_) pair_ms_ = now; paired_ = true; session_ = d[2]; setOptions(f.len >= 5 ? d[4] : 0); dusme_on_ = f.len >= 6 && (d[5] & OPT2_DUSME) && zone_ != N_M; }
        else paired_ = false;
        dtcs_.update(!paired_, DTC_PROTO, SEV_CRIT, (int16_t)((d[0] << 8) | d[1]), now);
        hb_now_ = true;
        break;
      case ID_LED_BEGIN: if (state_ == ZS_RUN) { bool k = leds_.needKey(); leds_.onBegin(d, f.len); if (!k && leds_.needKey()) hb_now_ = true; } break;
      case ID_LED_DATA: if (state_ == ZS_RUN) { bool k = leds_.needKey(); leds_.onData(d, f.len); if (!k && leds_.needKey()) hb_now_ = true; } break;
      case ID_LED_SYNC:
        if (state_ == ZS_RUN && f.len >= 1) {
          bool k = leds_.needKey();
          if (leds_.onSync(d[0])) { stream_valid_ = true; fps_count_++; }
          if (!k && leds_.needKey()) hb_now_ = true;
        }
        break;
      case ID_LED_FX:
        if (f.len >= 6) { fx_.type = d[0]; fx_.r = d[1]; fx_.g = d[2]; fx_.b = d[3]; fx_.speed = d[4]; fx_.arg = d[5]; }
        break;
      case ID_RADYO_CFG: radyo_.ayar(d, f.len); break;
      case ID_RADYO_YAY: if (state_ == ZS_RUN) radyo_.yay(d, f.len); break;
      case ID_ISIK_CFG: sade_.ayar(d, f.len); break;
      case ID_ISIK_CMD: if (state_ == ZS_RUN) sade_.komut(d, f.len, now); break;
      case ID_SERVO_CMD:
        if (f.len < 4 || d[0] >= MAX_SERVOS || !servoOn(d[0]) || !(state_ == ZS_RUN || state_ == ZS_SERVICE)) break;
        if (f.len >= 6) {                         // zaman damgası: bayat komut uygulanmaz
          int16_t age = (int16_t)((uint16_t)(pi_time_ + (now - pi_time_local_)) - rd16(d + 4));
          if (age > (int16_t)SERVO_STALE_MS || age < -200) { stale_++; break; }
        }
        servo_[d[0]].command(rd16(d + 1), d[3]);
        break;
      case ID_SERVO_CFG:
        if (f.len >= 8 && d[0] < MAX_SERVOS) servo_[d[0]].configure(rd16(d + 1), rd16(d + 3), rd16(d + 5), d[7]);
        break;
      case ID_OUTPUT_CMD:
        if (f.len < 4 || d[0] >= OUT_COUNT) break;
        if (d[0] == OUT_IR_GUN) { if (state_ == ZS_RUN) ir_shot_ = (uint16_t)(0x100 | d[1]); break; }
        out_val_[d[0]] = d[1];
        out_until_[d[0]] = rd16(d + 2) ? now + rd16(d + 2) : 0;
        if (d[0] == OUT_FAN) fan_.setOverride(d[1]);
        break;
      case ID_PARK_CMD:
        if (f.len >= 5) park_.command(d[0], d[1], d[2], d[3], d[4]);
        break;
      case ID_DTC_CMD:
        if (f.len < 1) break;
        if (d[0] == DC_REPORT) dtcs_.reportAll();
        else if (d[0] == DC_CLEAR_ONE && f.len >= 3) dtcs_.eraseStored(rd16(d + 1));
        else if (d[0] == DC_CLEAR_ALL) dtcs_.eraseStored();
        break;
      case ID_DISP_LINE: if (zone_ == N_F) display_.onLine(d, f.len, now); break;
      case ID_PARAM_SET:
        if (f.len < 4) break;
        if (d[0] == 1 && d[1] < 3) fan_.curve.t[d[1]] = (int16_t)rd16(d + 2);
        else if (d[0] == 2 && d[1] < 3) fan_.curve.duty[d[1]] = d[2];
        else if (d[0] == 3) fan_.curve.hyst = (int16_t)rd16(d + 2);
        else if (d[0] == 4 || d[0] == 5) park_param_[d[0] - 4] = rd16(d + 2);      // yankı eşiği yakın / uzak (donanım okur)
        else if (d[0] == 6) park_.setRingLimit((uint16_t)(rd16(d + 2) * 10u));       // çınlama sınırı (10 µs)
        break;
      case ID_RESET: if (f.len >= 2 && d[0] == 0xB7 && d[1] == 0x4D) reset_req_ = true; break;
      default: break;
    }
  }

  // ---- Donanımdan gelenler ------------------------------------------------
  // active: düğme basılı / kapak AÇIK. 30 ms titreşim süzgeci çekirdekte.
  void setInput(uint8_t id, bool active, uint32_t now) {
    if (id >= IN_COUNT) return;
    if (active != in_raw_[id]) { in_raw_[id] = active; in_change_[id] = now; }
  }
  // Opsiyon değişince: kapanan girişler, hava ölçümü ve servo hemen bırakılır
  void setOptions(uint8_t ops) {
    options_ = ops;
    servo_on_ = servoMask(zone_, ops);
    for (const InputDef& def : INPUTS) if (def.zone == zone_ && def.ops && !(def.ops & ops)) in_[def.id] = in_raw_[def.id] = false;
    if (!(ops & OPT_SHT40)) temp_[2] = TEMP_NONE;
  }
  uint8_t options() const { return options_; }
  // ANA KART: sürüş bekçisinin (surus.h) DRIVE_EN'i gerçekten açıp açmadığı; bekçisiz kurulumda hep açık
  void setDriveGate(bool open) { drive_gate_ = open; }
  // idx 0: kart / düşürücü NTC'si (NTC0). idx 1: ikinci NTC (NTC1, isteğe bağlı; büyüğü kart sıcaklığı sayılır).
  // idx 2: hava sensörü (SHT40): orta kartta giriş havası, arka kartta çıkış havası (2. turda önden ortaya taşındı).
  void setTemp(uint8_t idx, int16_t deci_c) { if (idx < 2 || (idx == 2 && (options_ & OPT_SHT40))) temp_[idx] = deci_c; }
  void setFanRpm(uint8_t fan, uint16_t rpm) { if (fan < 2) fan_rpm_[fan] = rpm; }
  // Panel kontaklarının varlık pinleri (harita.h PANELS). known: varlık pini bağlı olan kontaklar; bağlı olmayan "takılı" sayılır.
  void setPanels(uint8_t present, uint8_t known) {
    uint8_t all = zonePanelMask(zone_), p = (uint8_t)((present | (uint8_t)~known) & all);
    known &= all;
    if (p != panel_present_ || known != panel_known_) { panel_present_ = p; panel_known_ = known; next_panel_ = last_step_; }
  }
  // Kit tanıma pedleri (yalnız arka kartın baskılı devresi, pinler.h PIN_KIT0/1). bits: bit 0 = A, bit 1 = B, kapalı anahtar = 1.
  // known = false: bu kartta ped yok, kit bildirilmez. Okuma KIT_KARAR_MS aynı kalınca kabul edilir; o ana kadar eski değer geçerlidir.
  void setKit(uint8_t bits, bool known) {
    bits &= 3;
    if (!known) { if (kit_ok_) next_panel_ = last_step_; kit_ok_ = kit_aday_var_ = false; kit_ = KIT_YOK; return; }
    if (!kit_aday_var_ || bits != kit_aday_) { kit_aday_ = bits; kit_aday_var_ = true; kit_since_ = last_step_; return; }
    if ((uint32_t)(last_step_ - kit_since_) < KIT_KARAR_MS) return;
    if (!kit_ok_ || kit_ != bits) { kit_ = bits; kit_ok_ = true; next_panel_ = last_step_; }
  }
  bool kitKnown() const { return kit_ok_; }
  uint8_t kit() const { return kit_; }
  void setParkVar(bool var) { park_var_ = var; }                          // ilk deneme: sensör hiç takılmadı (arıza değil, "takılı değil")
  // Park sensörleri: dilim başında ateşlenecek kanallar (bir kez okunur), darbe türü, kaydırma, dinleme süresi; sonuç parkEcho ile
  uint8_t popParkFire() { uint8_t m = park_fire_; park_fire_ = 0; return m; }
  bool parkShortPulse() const { return park_.shortPulse(); }
  uint16_t parkJitterUs() const { return park_.jitterUs(); }
  void setParkMesgul(bool m) { park_.setMesgul(m); }                      // telde yanıt bekleniyor
  uint16_t parkParam(uint8_t i) const { return i < 2 ? park_param_[i] : 0; }
  void parkEcho(uint8_t ch, uint32_t echo_us, uint32_t ring_us) { park_.onEcho(ch, echo_us, ring_us); }
  void parkYok(uint8_t ch, bool bozuk) { park_.onYok(ch, bozuk); }
  // Düşme sensörü (aşağı bakan, I2C): kart her ölçümde çağırır. mm < 0: yankı yok (boşluk). DUSME_ESKI_MS boyunca çağrılmazsa "arıza".
  bool dusmeOn() const { return dusme_on_; }
  void setDusme(int32_t mm, uint32_t now) { dusme_ = mm < 0 || mm > 2 * PD_MAX ? PD_NONE : (uint16_t)(mm / 2); dusme_at_ = now; dusme_var_ = true; }
  void setCanErrors(bool bus_off, uint8_t err) { can_bus_off_ = bus_off; can_err_ = err; }

  // ---- Periyodik adım (≥ 100 Hz) -----------------------------------------
  void step(uint32_t now) {
    uint32_t dt = now - last_step_;
    last_step_ = now;
    if (dt > 200) dt = 200;

    radyo_.step(now);
    if (const uint8_t neden = radyo_.dur()) {        // cepteki STOP düğmesi: Pi'yi beklemeden, nedeni sürdükçe yinelenir (radyo.h)
      if (!estop_ || (int32_t)(now - next_estop_) >= 0) {
        next_estop_ = now + 200;
        const uint8_t e[2] = {neden, 0};
        push(ID_ESTOP + zone_, e, 2);
      }
      estop_ = true;
    }

    const bool fresh = pi_seen_ && now - pi_hb_ms_ <= PI_TIMEOUT_MS;
    ZoneState st = estop_ ? ZS_ESTOP : blackout_ ? ZS_BLACKOUT : !paired_ ? ZS_WAIT
                 : (!fresh || forced_safe_) ? ZS_SAFE : service_ ? ZS_SERVICE : ZS_RUN;
    if (st != state_) {
      const bool live = st == ZS_RUN || st == ZS_SERVICE;
      if (st == ZS_RUN) { leds_.requestKey(); stream_valid_ = false; sade_.basla(now); }
      if (!live) { fx_ = Fx(); out_val_[OUT_LASER] = 0; ir_shot_ = 0; fan_.setOverride(0); out_val_[OUT_FAN] = 0; }
      state_ = st;
      hb_now_ = true;
      next_render_ = now;
    }
    const bool live = state_ == ZS_RUN || state_ == ZS_SERVICE;

    inputs(now);
    thermal(now);
    parking(now, live);
    panels(now);

    // Pi önce eşleşme, sonra kalp atışı yollar: yeni açılan kart ilk atışı da PI_TIMEOUT_MS bekler, o ana kadar SAFE'te kalır ama arıza yazmaz
    const bool sessiz = !fresh && (paired_ ? pi_seen_ || now - pair_ms_ > PI_TIMEOUT_MS : now - boot_ms_ > 5000);
    dtcs_.update(sessiz && !blackout_, DTC_PI_SILENT, SEV_CRIT, 0, now);
    dtcs_.update(can_bus_off_ || (can_err_ >= 128 && fresh), DTC_CAN_ERR, SEV_WARN, can_err_, now);

    uint8_t lock = (uint8_t)((in_[IN_NOSE_HOOD] ? LK_NOSE_HOOD : 0) |
                             (in_[IN_BODY_HOOD] ? LK_BODY_HOOD : 0) | (crit_.on ? LK_OVERTEMP : 0) | (estop_ ? LK_ESTOP : 0));
    if (lock != lock_) { lock_ = lock; next_lock_ = now; }

    for (uint8_t c = 0; c < MAX_SERVOS; c++) if (servoOn(c)) { servo_[c].setSafe(!live); servo_[c].step(dt, now); }
    for (int o = 0; o < OUT_COUNT; o++)
      if (out_until_[o] && (int32_t)(now - out_until_[o]) >= 0) { out_val_[o] = 0; out_until_[o] = 0; if (o == OUT_FAN) fan_.setOverride(0); }

    render(now);
    sade_.step(ledModeOf(), fx_, now);
    if (zone_ == N_R && (int32_t)(now - next_ring_) >= 0) {
      next_ring_ = now + 33;
      uint8_t tmp[3 * RING_PX];
      renderRing(ringState(), now, tmp);
      if (memcmp(ring_px_, tmp, sizeof tmp)) { memcpy(ring_px_, tmp, sizeof tmp); ring_dirty_ = true; }
    }
    if (zone_ == N_F && (int32_t)(now - next_disp_) >= 0) {
      next_disp_ = now + 250;
      if (display_.compose(state_, boardTemp(), fanDuty(), dtcs_, now)) disp_dirty_ = true;
    }
    transmit(now);
  }

  bool popTx(CanFrame& f) {
    if (tx_head_ == tx_tail_) return false;
    f = tx_[tx_tail_];
    tx_tail_ = (uint8_t)((tx_tail_ + 1) % TXQ);
    return true;
  }

  // ---- Donanıma gidenler --------------------------------------------------
  const uint8_t* pixels() const { return px_; }
  int pixelCount() const { return leds_.pixels(); }
  bool pixelsDirty() { bool d = px_dirty_; px_dirty_ = false; return d; }
  uint16_t servoUs(uint8_t ch) const { return servoOn(ch) ? servo_[ch].pulseUs() : 0; }        // 0: darbe yok
  bool servoOn(uint8_t ch) const { return ch < MAX_SERVOS && (servo_on_ & (1u << ch)); }
  uint8_t servoCount() const { return (uint8_t)zoneServos(zone_, options_); }
  uint8_t fanDuty() const { return zoneFans(zone_) ? fan_.duty() : 0; }   // fanı olmayan kart (ön) hep 0 bildirir
  bool live() const { return state_ == ZS_RUN || state_ == ZS_SERVICE; }
  bool driveEnable() const { return zone_ == N_M && live() && drive_gate_; }   // DRIVE_EN durumu (Pi'ye bayrak olarak gider)
  uint8_t output(uint8_t o) const { return o < OUT_COUNT ? out_val_[o] : 0; }
  uint16_t popIrShot() { uint16_t s = ir_shot_; ir_shot_ = 0; return s; }                           // 0: yok; 0x100 | kod
  // Şarj portu halkası (yalnız arka kart): 288 piksellik sıranın dışında, stop bandı zincirinin sonunda 8 piksel (harita.h fillChain)
  const uint8_t* ringPixels() const { return ring_px_; }
  bool ringDirty() { bool d = ring_dirty_; ring_dirty_ = false; return d; }
  uint8_t ringState() const {
    if (zone_ != N_R) return CR_OFF;
    uint8_t v = out_val_[OUT_CHG_RING];
    if (v && v < CR_COUNT) return v;                              // Pi'nin yazdığı durum (3 sn ömürlü, Pi yeniler)
    return in_[IN_CHARGE_DOOR] ? CR_DOOR : CR_OFF;                // Pi yoksa: kapak açıksa beyaz
  }
  // Radyo ve kızılötesi alıcı (kapisma.md): takılıysa donanım açar, yoksa kart bunları hiç bildirmez
  RadyoKart& radyo() { return radyo_; }
  void enableIrAlici() { ir_alici_ = true; }
  void irVurus(uint8_t kod, uint32_t now) {
    if (!ir_alici_ || !live()) return;
    const uint8_t d[4] = {kod, ++ir_say_, (uint8_t)(now & 0xFF), (uint8_t)((now >> 8) & 0xFF)};
    push(ID_IR_VURUS + zone_, d, 4);
  }
  // Sade ışık çıkışı (tek kartlı araç): donanım enableSade ile açar, pini ve görevi buradan okur
  void enableSade() { sade_.begin(); }
  const SadeIsik& sade() const { return sade_; }
  const Display& display() const { return display_; }
  bool displayDirty() { bool d = disp_dirty_; disp_dirty_ = false; return d; }
  bool resetRequested() const { return reset_req_; }

  // ---- Durum (testler ve benzetim) ---------------------------------------
  ZoneState state() const { return state_; }
  uint8_t lockMask() const { return lock_; }
  uint8_t flags() const {
    return (uint8_t)((leds_.needKey() ? ZF_NEED_KEY : 0) | (dtcs_.anyActive() ? ZF_DTC : 0) | (paired_ ? ZF_PAIRED : 0) |
                     (estop_ ? ZF_ESTOP : 0) | (driveEnable() ? ZF_DRIVE_EN : 0) | (led_mode_ != LM_STREAM ? ZF_LED_LOCAL : 0));
  }
  const LedStream& leds() const { return leds_; }
  const DtcStore& dtcs() const { return dtcs_; }
  const ServoCh& servo(uint8_t ch) const { return servo_[ch]; }
  const Fan& fan() const { return fan_; }
  uint8_t stalledFans() const { return stalled_; }
  const ParkDriver& park() const { return park_; }
  uint8_t panelsPresent() const { return panel_present_; }
  uint8_t panelsMissing() const { return (uint8_t)(zonePanelMask(zone_) & (uint8_t)~panel_present_); }
  LedMode ledMode() const { return led_mode_; }
  uint16_t staleCount() const { return stale_; }
  uint8_t zone() const { return zone_; }

 private:
  static constexpr int TXQ = 48;

  void push(uint16_t id, const uint8_t* d, uint8_t len) {
    uint8_t next = (uint8_t)((tx_head_ + 1) % TXQ);
    if (next == tx_tail_) { tx_drop_++; return; }
    tx_[tx_head_].id = id;
    tx_[tx_head_].len = len;
    memset(tx_[tx_head_].d, 0, 8);
    memcpy(tx_[tx_head_].d, d, len);
    tx_head_ = next;
  }
  void event(uint8_t id, uint8_t value, uint32_t now, uint16_t extra = 0) {
    uint8_t d[6] = {id, value, (uint8_t)(now & 0xFF), (uint8_t)((now >> 8) & 0xFF), (uint8_t)(extra & 0xFF), (uint8_t)(extra >> 8)};
    push(ID_INPUT_EVT + zone_, d, 6);
  }
  // Kartın kendi sıcaklığı: iki NTC'nin büyüğü (ikincisi isteğe bağlı)
  int16_t boardTemp() const {
    if (temp_[1] == TEMP_NONE) return temp_[0];
    return temp_[0] == TEMP_NONE || temp_[1] > temp_[0] ? temp_[1] : temp_[0];
  }
  bool peerFresh(uint8_t node, uint32_t now) const { return peer_[node - 1].seen && now - peer_[node - 1].at <= 5000; }
  int16_t airOf(uint8_t node, uint32_t now) const {
    if (node == zone_) return temp_[2];
    return peerFresh(node, now) ? peer_[node - 1].air : TEMP_NONE;
  }
  uint32_t piNow(uint32_t now) const { return pi_time_ + (now - pi_time_local_); }

  // Park sensörleri: dilim çizelgesi Pi saatinden; yalnız RUN / SERVICE'te ölçülür ve gönderilir
  void parking(uint32_t now, bool live) {
    park_.setPresent(park_var_ ? panelParkMask(zone_, panel_present_) : 0);
    park_.setSkip(zone_ == N_R && in_[IN_REAR_HATCH] ? 0x06 : 0);          // arka servis kapağı açık: R2 / R3 kapağı görür
    park_.setTemp(airOf(AIR_IN_NODE, now));
    uint8_t fire = park_.tick(piNow(now), live && pi_seen_);
    if (fire) park_fire_ = fire;
    uint8_t d[8];
    park_.setAsagi(!dusme_on_ ? PD_SKIP : dusme_var_ && now - dusme_at_ <= DUSME_ESKI_MS ? dusme_ : PD_FAULT);
    if (park_.popDist(d) && live) push(ID_PARK_DIST + zone_, d, 8);
    const uint8_t fault = live ? park_.faultMask() : 0, dirty = live ? park_.dirtyMask() : 0;
    for (uint8_t c = 0; c < PARK_CH; c++) dtcs_.update((fault >> c) & 1, dtcPark(zone_, c), SEV_WARN, c, now);
    dtcs_.update(dirty != 0, dtcParkDirty(zone_), SEV_INFO, dirty, now);
  }
  // Panel kontakları: takılı olmayan panel arıza değildir (bilgi kodu); o paneldeki sensör ve fan kodları üretilmez
  void panels(uint32_t now) {
    const uint8_t missing = panelsMissing();
    dtcs_.update(missing != 0, dtcPanel(k_), SEV_INFO, missing, now);     // hangi panel: PANEL_STAT maskesinde
  }
  bool fanPanel() const { return zone_ != N_M || (panel_present_ & (1u << PNL_FAN_BIT)); }

  void onPiHeartbeat(const uint8_t* d, uint32_t now) {
    pi_seen_ = true;
    pi_hb_ms_ = now;
    pi_state_ = d[1];
    pi_flags_ = d[2];
    pi_time_ = (uint32_t)d[5] | ((uint32_t)d[6] << 8) | ((uint32_t)d[7] << 16);
    pi_time_local_ = now;
    if (paired_ && d[4] != session_) paired_ = false;             // Pi yeniden başladı: yeniden eşleş
    if (pi_state_ == PS_RUN || pi_state_ == PS_SERVICE) { blackout_ = false; service_ = pi_state_ == PS_SERVICE; }
    if (pi_flags_ & PF_ESTOP) estop_ = true;
  }

  void inputs(uint32_t now) {
    for (const InputDef& def : INPUTS) {
      if (def.zone != zone_ || (def.ops && !(def.ops & options_))) continue;
      const uint8_t id = def.id;
      if (in_raw_[id] != in_[id] && now - in_change_[id] >= 30) {
        in_[id] = in_raw_[id];
        if (def.kind == IK_SENSOR) event(id, in_[id] ? EV_ON : EV_OFF, now);
        else if (in_[id]) { press_ms_[id] = now ? now : 1; long_sent_[id] = false; }
        else { if (press_ms_[id] && !long_sent_[id]) event(id, EV_ON, now); press_ms_[id] = 0; }
      }
      if (def.kind == IK_BUTTON && in_[id] && press_ms_[id] && !long_sent_[id] && now - press_ms_[id] >= 2000) {
        long_sent_[id] = true;
        event(id, EV_LONG, now);
      }
    }
    if (zone_ == N_F) dtcs_.update(in_[IN_NOSE_HOOD], DTC_NOSE_HOOD, SEV_WARN, 0, now);
    if (zone_ == N_M) {
      dtcs_.update(in_[IN_BODY_HOOD], DTC_BODY_HOOD, SEV_WARN, 0, now);
      dtcs_.update(in_[IN_DECK], DTC_DECK, SEV_WARN, 0, now);
      dtcs_.update(in_[IN_WET_L], DTC_WET_L, SEV_WARN, 0, now);
      dtcs_.update(in_[IN_WET_R], DTC_WET_R, SEV_WARN, 0, now);
    }
    if (zone_ == N_R) {
      dtcs_.update(in_[IN_REAR_HATCH], DTC_REAR_HATCH, SEV_WARN, 0, now);
      dtcs_.update(in_[IN_CHARGE_DOOR], DTC_CHG_DOOR, SEV_INFO, 0, now);
    }
  }

  void thermal(uint32_t now) {
    const int16_t t = boardTemp();
    // Fan tabanı: hava farkı (arka çıkış − ön giriş), herhangi bir kart ≥ 70 °C ya da duran bir fan → %100
    uint8_t floor = delta_.update(airOf(AIR_IN_NODE, now), airOf(AIR_OUT_NODE, now));
    bool full = false;
    for (uint8_t n = N_F; n <= N_R; n++) {
      if (n == zone_ || !peerFresh(n, now)) continue;
      const Peer& p = peer_[n - 1];
      if ((p.board != TEMP_NONE && p.board >= FAN_FULL_AT) || (p.flags & (THF_STALL | THF_STALL1))) full = true;
    }
    const bool tach = (zoneFeatures(zone_) & FT_FAN_TACH) && has_tach_ && fanPanel();   // köprü kanalı takılı değilse fan da yok
    uint8_t stalled = 0;
    for (int i = 0; i < zoneFans(zone_); i++)
      if (tach && stall_[i].update(fan_.duty(), fan_rpm_[i], now)) stalled |= (uint8_t)(1 << i);
    if (full || stalled) floor = 255;
    stalled_ = stalled;
    fan_.step(t, now, floor);
    hot_.update(t, HOT_ON, HOT_OFF);
    crit_.update(t, CRIT_ON, CRIT_OFF);
    dtcs_.update(hot_.on && !crit_.on, dtcHot(k_), SEV_WARN, t, now);
    dtcs_.update(crit_.on, dtcCrit(k_), SEV_CRIT, t, now);
    dtcs_.update(stalled != 0, dtcFan(k_), SEV_WARN, stalled, now);          // ayrıntı: duran fanların bit maskesi
    dtcs_.update(temp_[0] == TEMP_NONE && now - boot_ms_ > 3000, dtcSensor(k_), SEV_WARN, 0, now);
  }

  LedMode ledModeOf() const {
    return state_ == ZS_RUN ? (fx_.type ? LM_FX : LM_STREAM)
         : state_ == ZS_SERVICE ? (fx_.type == FX_TEST ? LM_FX : LM_SERVICE)
         : state_ == ZS_SAFE ? LM_SAFE : state_ == ZS_BLACKOUT ? LM_BLACKOUT : state_ == ZS_ESTOP ? LM_ESTOP : LM_WAIT;
  }
  void render(uint32_t now) {
    const LedMode m = ledModeOf();
    if (m == LM_STREAM) {
      if (!stream_valid_) return;                 // ilk anahtar kare gelene kadar eldeki görüntü kalır
      led_mode_ = m;
      if (memcmp(px_, leds_.shown(), 3 * leds_.pixels())) { memcpy(px_, leds_.shown(), 3 * leds_.pixels()); px_dirty_ = true; }
      return;
    }
    led_mode_ = m;
    if ((int32_t)(now - next_render_) < 0) return;
    next_render_ = now + 33;
    uint8_t tmp[3 * MAX_ZONE_PX];
    renderLocal(zone_, m, now, fx_, tmp);
    if (memcmp(px_, tmp, 3 * leds_.pixels())) { memcpy(px_, tmp, 3 * leds_.pixels()); px_dirty_ = true; }
  }

  void transmit(uint32_t now) {
    uint8_t d[8];
    if (hb_now_ || (int32_t)(now - next_hb_) >= 0) {
      hb_now_ = false;
      next_hb_ = now + ZONE_HB_MS;
      uint32_t up = (now - boot_ms_) / 1000;
      d[0] = hb_seq_++; d[1] = state_; d[2] = flags(); d[3] = lock_; d[4] = leds_.shownNo(); d[5] = session_;
      d[6] = can_err_; d[7] = (uint8_t)(up > 255 ? 255 : up);
      push(ID_HEARTBEAT + zone_, d, 8);
    }
    if (!paired_ && (int32_t)(now - next_hello_) >= 0) {
      next_hello_ = now + HELLO_MS;
      d[0] = PROTO_MAJOR; d[1] = PROTO_MINOR; d[2] = FW_MAJOR; d[3] = FW_MINOR; d[4] = FW_PATCH; d[5] = 1; d[6] = zone_; d[7] = reset_reason_;
      push(ID_HELLO + zone_, d, 8);
      d[0] = (uint8_t)leds_.pixels(); d[1] = (uint8_t)zoneSegments(zone_); d[2] = servoCount(); d[3] = (uint8_t)zoneInputs(zone_, options_);
      wr16(d + 4, mapCrc(zone_)); wr16(d + 6, (uint16_t)(zoneFeatures(zone_) | (sade_.var() ? FT_SADE_ISIK : 0) | (radyo_.var() ? FT_RADYO : 0) | (ir_alici_ ? FT_IR_ALICI : 0)));
      push(ID_CAPS + zone_, d, 8);
    }
    if ((int32_t)(now - next_lock_) >= 0) {
      next_lock_ = now + 1000;
      d[0] = lock_; d[1] = 0;
      push(ID_DRIVE_LOCK + zone_, d, 2);
    }
    if ((int32_t)(now - next_thermal_) >= 0) {
      next_thermal_ = now + 1000;
      wr16(d, (uint16_t)boardTemp()); wr16(d + 2, (uint16_t)temp_[2]); d[4] = fanDuty();
      d[5] = (uint8_t)(fan_rpm_[0] / 30 > 255 ? 255 : fan_rpm_[0] / 30);     // devir / 30: 0…7650 d/dk
      d[6] = (uint8_t)(fan_rpm_[1] / 30 > 255 ? 255 : fan_rpm_[1] / 30);
      d[7] = (uint8_t)(((stalled_ & 1) ? THF_STALL : 0) | ((stalled_ & 2) ? THF_STALL1 : 0) | (temp_[0] == TEMP_NONE ? THF_SENSOR : 0) |
                       (fan_.overridden() ? THF_OVERRIDE : 0) | (hot_.on ? THF_HOT : 0) | (crit_.on ? THF_CRIT : 0));
      push(ID_THERMAL + zone_, d, 8);
    }
    if (servo_on_ && (int32_t)(now - next_servo_) >= 0) {
      next_servo_ = now + 500 / servoCount();
      do servo_rr_ = (uint8_t)((servo_rr_ + 1) % MAX_SERVOS); while (!servoOn(servo_rr_));
      const ServoCh& s = servo_[servo_rr_];
      d[0] = servo_rr_; wr16(d + 1, s.pos()); wr16(d + 3, s.target()); d[5] = s.state();
      push(ID_SERVO_STATE + zone_, d, 6);
    }
    if ((int32_t)(now - next_misc_) >= 0) {
      next_misc_ = now + 1000;
      uint16_t bits = 0;
      for (int i = 0; i < IN_COUNT; i++) if (in_[i]) bits |= (uint16_t)(1u << i);
      wr16(d, bits); d[2] = lock_;
      push(ID_INPUT_STATE + zone_, d, 3);
      d[0] = leds_.shownNo(); d[1] = led_mode_; wr16(d + 2, leds_.okCount()); wr16(d + 4, leds_.badCount()); d[6] = fps_count_; d[7] = (uint8_t)(tx_drop_ > 255 ? 255 : tx_drop_);
      fps_count_ = 0;
      push(ID_LED_STAT + zone_, d, 8);
      if (state_ == ZS_RUN || state_ == ZS_SERVICE) { park_.stat(d); push(ID_PARK_STAT + zone_, d, 8); }
    }
    if (sade_.var() && (sade_.popBildir() || (int32_t)(now - next_sade_) >= 0)) {
      next_sade_ = now + 1000;
      sade_.stat(d);
      push(ID_ISIK_STAT + zone_, d, 5);
    }
    if (radyo_.var()) {
      if (radyo_.popBildir() || (int32_t)(now - next_radyo_) >= 0) { next_radyo_ = now + 250; radyo_.durum(d); push(ID_RADYO_DURUM + zone_, d, 7); }
      for (int i = 0; i < 4 && radyo_.popOlay(d); i++) push(ID_RADYO + zone_, d, 8);
    }
    if ((int32_t)(now - next_panel_) >= 0) {
      next_panel_ = now + 1000;
      d[0] = panel_present_; d[1] = panel_known_; d[2] = kit_ok_ ? (uint8_t)(KITF_OKUNDU | kit_) : 0;
      push(ID_PANEL_STAT + zone_, d, 3);
    }
    DtcEntry e;
    CanFrame f;
    for (int i = 0; i < 2 && dtcs_.popPending(e); i++) { dtcFrame(e, zone_, f); push(f.id, f.d, f.len); }
    if ((int32_t)(now - next_dtc_) >= 0) {
      next_dtc_ = now + 1000;
      if (dtcs_.nextActive(e)) { dtcFrame(e, zone_, f); push(f.id, f.d, f.len); }
    }
  }

  const uint8_t zone_, k_;
  ZoneState state_ = ZS_BOOT;
  LedStream leds_;
  LedMode led_mode_ = LM_WAIT;
  Fx fx_;
  SadeIsik sade_;
  RadyoKart radyo_;
  bool ir_alici_ = false;
  uint8_t ir_say_ = 0;
  uint32_t next_estop_ = 0, next_radyo_ = 0;
  uint32_t next_sade_ = 0;
  DtcStore dtcs_;
  Display display_;
  ServoCh servo_[MAX_SERVOS];
  Fan fan_;
  Threshold hot_, crit_;
  uint8_t px_[3 * MAX_ZONE_PX];
  bool px_dirty_ = false, disp_dirty_ = false, stream_valid_ = false;
  // Pi
  bool pi_seen_ = false, paired_ = false, estop_ = false, blackout_ = false, forced_safe_ = false, service_ = false, reset_req_ = false;
  uint8_t session_ = 0, pi_state_ = 0, pi_flags_ = 0, reset_reason_ = 0;
  uint32_t pi_hb_ms_ = 0, pair_ms_ = 0, pi_time_ = 0, pi_time_local_ = 0, boot_ms_ = 0, last_step_ = 0;
  // girişler
  bool in_raw_[IN_COUNT] = {}, in_[IN_COUNT] = {}, long_sent_[IN_COUNT] = {};
  uint32_t in_change_[IN_COUNT] = {}, press_ms_[IN_COUNT] = {};
  // sıcaklık, fan
  struct Peer { int16_t board = TEMP_NONE, air = TEMP_NONE; uint8_t flags = 0; uint32_t at = 0; bool seen = false; };
  Peer peer_[3];
  DeltaDemand delta_;
  StallWatch stall_[2];
  int16_t temp_[3] = {TEMP_NONE, TEMP_NONE, TEMP_NONE};
  // park sensörleri, panel kontakları, şarj halkası
  ParkDriver park_;
  uint8_t park_fire_ = 0, panel_present_ = 0, panel_known_ = 0;
  uint16_t park_param_[2] = {0, 0};
  uint8_t ring_px_[3 * RING_PX];
  bool ring_dirty_ = false;
  uint32_t next_panel_ = 0, next_ring_ = 0, kit_since_ = 0;
  uint8_t kit_ = KIT_YOK, kit_aday_ = 0;
  bool kit_ok_ = false, kit_aday_var_ = false;
  uint16_t fan_rpm_[2] = {0, 0};
  bool has_tach_ = false, can_bus_off_ = false;
  uint8_t can_err_ = 0, lock_ = 0, stalled_ = 0;
  // çıkışlar
  uint8_t options_ = 0;
  static constexpr uint32_t DUSME_ESKI_MS = 150;
  bool dusme_on_ = false, dusme_var_ = false;
  uint16_t dusme_ = PD_NONE;
  uint32_t dusme_at_ = 0;
  bool drive_gate_ = true;
  uint8_t servo_on_ = 0, servo_rr_ = 0, out_val_[OUT_COUNT] = {};
  uint32_t out_until_[OUT_COUNT] = {};
  bool park_var_ = true;
  uint16_t ir_shot_ = 0, stale_ = 0, tx_drop_ = 0;
  // gönderim
  CanFrame tx_[TXQ];
  uint8_t tx_head_ = 0, tx_tail_ = 0, hb_seq_ = 0, fps_count_ = 0;
  bool hb_now_ = false;
  uint32_t next_hb_ = 0, next_hello_ = 0, next_lock_ = 0, next_thermal_ = 0, next_servo_ = 0, next_misc_ = 0,
           next_dtc_ = 0, next_render_ = 0, next_disp_ = 0;

 public:
  void setHasTach(bool v) { has_tach_ = v; }      // takometre teli bağlı değilse fan durma kodu üretilmez
};

}  // namespace bm
