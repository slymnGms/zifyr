/* Zifyr sürüş uygulaması: motor sesi bu telefonda ya da bilgisayarda. Sesin hesabı ses-motor.js; burası girdileri, ayarı ve ses çıkışını bağlar.
   Araca hiçbir komut gitmez. Panel http ile açıldığından AudioWorklet kullanılamaz (yalnız güvenli bağlantıda vardır): ScriptProcessor, 512 örnek = 23 ms.
   Durum her blokta yeniden okunur; STOP bir sonraki blokta sesi 3 ms'de keser. Belge: ../../arac-sesi.md */
import { HZ, GENIS, KUCUK, Tablo, MotorSesi } from './ses-motor.js';
const uyg = window.__zifyr, AYAR = window.ZIFYR || {}, AD = 'zifyr-motor-ses', BLOK = 512, EKRAN = { surus: 1, kamera: 1, park: 1 };
const KISIK = 0.25;                                           // telefon konuşurken motor geri çekilir: uyarı önce duyulur
export const MOTORLAR = [['v8', 'V8 Klasik', 'Derin homurtu, düzensiz rölanti'], ['v8_sokak', 'V8 Sokak', 'Susturuculu, yumuşak ve kalın'], ['v8_yaris', 'V8 Yarış', 'Düz krank, tiz ve sert'],
  ['s6_turbo', 'Sıralı 6 Turbo', 'Pürüzsüz, gaz kesince tu tu tu'], ['s6_cift', 'Sıralı 6 Çift Turbo', 'Yüksek devirde çığlık, gaz kesince pışt'], ['v8_kompresor', 'Kompresörlü V8', 'Kaba homurtu, üstünde tiz vınlama'], ['v10', 'V10', 'Aralıkları eşit değil, tok ve sert'], ['b4_turbo', 'Boksör 4 Turbo', 'Kesik kesik, tok gurultu']];
const ILK = { acik: false, motor: 'v8', duzey: 70, yol: 40, vites: true, kulaklik: false };
const oku = () => {
  try {
    const x = JSON.parse(localStorage.getItem(AD) || '{}'), v = { ...ILK }; for (const k in ILK) if (typeof x[k] === typeof ILK[k]) v[k] = x[k];
    if (!MOTORLAR.some(([k]) => k === v.motor)) v.motor = ILK.motor; for (const k of ['duzey', 'yol']) v[k] = Math.min(100, Math.max(0, v[k] || 0)); return v;
  } catch { return { ...ILK }; }
};

/* Lastik sesi için 0…1 (pi/arac_sesi.py → kayma); hoparlörsüz araçta kayma puanından */
const kayma = (t) => { const k = t?.dinamik?.kaymapuani; return t?.arabaSesi?.kayma ?? (k?.kayiyor ? Math.min(1, Math.max(0.3, k.aci / 30)) : 0); };

export const motorSes = {
  v: oku(), hata: '', yukleniyor: false, basili: false, kuyruk: 0, hiz: 0, g0: 0,
  yaz(ek) { Object.assign(this.v, ek); try { localStorage.setItem(AD, JSON.stringify(this.v)); } catch { /* bu oturumda geçerli */ } this.m?.sec(this.v.motor, this.v.kulaklik ? GENIS : KUCUK); },
  /** Ses yalnız dokunuşla başlatılabilir: çağıran bir düğmedir. */
  async ac() {
    if (this.a) { await this.a.resume(); return true; }
    if (this.yukleniyor) return false;
    this.yukleniyor = true; this.hata = '';
    let a = null;
    try {
      a = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: HZ }); if (a.sampleRate !== HZ) throw new Error('hz');
      const izin = a.resume(), r = await fetch(`${AYAR.taban}ses/motor.bin`); if (!r.ok) throw new Error('dosya');
      this.m = new MotorSesi(new Tablo(await r.arrayBuffer())); this.yaz({}); await izin;
      const d = this.d = a.createScriptProcessor(BLOK, 1, 1); d.onaudioprocess = (e) => { this.gir(BLOK / HZ); this.m.uret(e.outputBuffer.getChannelData(0)); }; d.connect(a.destination); this.a = a;
    } catch { a?.close().catch(() => {}); this.hata = 'Motor sesi bu tarayıcıda açılamadı. Sayfayı yenileyip yeniden dene.'; }
    this.yukleniyor = false; return !!this.a;
  },
  kapat() { this.basili = false; this.kuyruk = 0; this.d?.disconnect(); this.a?.close().catch(() => {}); this.a = this.d = this.m = null; },
  dinlenebilir() { return Math.abs(uyg.arka.veri?.hiz || 0) < 0.3 && !uyg.state.g; },
  gazVer(on) { if (on && (!this.m || !this.dinlenebilir())) return false; if (this.basili && !on) { this.kuyruk = 2.5; clearTimeout(this.bz); this.bz = setTimeout(() => { if (!this.basili && !this.v.acik) this.kapat(); }, 3200); } this.basili = on; return true; },
  get devir() { return this.m?.k ? Math.round(this.m.devir.devir / 50) * 50 : null; },
  gir(dt) {
    const s = uyg.state, V = uyg.arka.veri || {}, t = uyg.arka.son, g = this.m.gir, dur = s.dur || !!t?.locked || !!uyg.arka.durma?.bekler;
    if (dur && !this.dur) { this.m.kes(); this.basili = false; this.kuyruk = 0; } this.dur = dur;
    const dinle = (this.basili || this.kuyruk > 0) && !document.hidden, surus = !dinle && !dur && this.v.acik && !!EKRAN[s.ekran] && s.on && !!t && !document.hidden;
    if (!this.basili) this.kuyruk = Math.max(0, this.kuyruk - dt);
    this.hiz += ((V.hiz || 0) / 3.6 - this.hiz) * (1 - Math.exp(-dt / 0.12));                                          // hız saniyede beş kez gelir: arası yumuşatılır
    /* Panel gazı 0,3 sn'de artırır; ses pedalın gidişini 0,15 sn önden izler ki parmakla birlikte duyulsun */
    const egim = Math.max(-4, Math.min(4, (s.g - this.g0) / dt)); this.g0 = s.g; const gaz = s.g * (s.g + egim * 0.15) < 0 ? 0 : Math.max(-1, Math.min(1, s.g + egim * 0.15));
    const engelli = V.servis || t?.block || t?.release, ust = ((s.turbo && V.modKmhTurbo) || V.modKmh || [])[s.mode] || 16, tam = Math.max(...(V.modKmhTurbo || V.modKmh || [16]));
    g.calis = surus || dinle; g.bosta = dinle; g.gaz = dinle ? +this.basili : engelli || V.fren ? 0 : gaz >= 0 ? gaz : Math.min(0.4, -gaz);
    g.hiz = dinle ? 0 : Math.abs(this.hiz); g.vmax = ust / 3.6; g.tam = tam / 3.6; g.fren = !dinle && (!!V.fren || s.g * this.hiz < -0.01);
    g.kayma = dinle ? 0 : kayma(t); g.vitesli = this.v.vites; g.motor = this.v.duzey / 100; g.yolDuzey = this.v.yol / 100; g.kis = uyg.ses?.konusan ? KISIK : 1;
  },
};
/* Açık bırakıldıysa ilk dokunuşta yeniden başlar: tarayıcı dokunulmadan ses çıkarmaz */
addEventListener('pointerup', () => { if (motorSes.v.acik) motorSes.ac(); }, { once: true });
/* Arama ya da başka uygulama sesi askıya aldıysa dönüşte sürer */
document.addEventListener('visibilitychange', () => { if (!document.hidden && motorSes.v.acik && motorSes.a?.state !== 'running') motorSes.a?.resume().catch(() => {}); });
