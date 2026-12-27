// ekran.html'i gerçek Chrome'da, sahte bir seri kutuyla dener.  node masaustu/test_ekran.mjs [görüntü klasörü]
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
const CHROME = process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
if (!existsSync(CHROME)) { console.log("ATLANDI: Chrome yok"); process.exit(0); }
const KOK = dirname(dirname(fileURLToPath(import.meta.url))), CIKTI = process.argv[2], prof = mkdtempSync(join(tmpdir(), "kt-"));
const c = spawn(CHROME, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${prof}`, "--no-first-run", "--hide-scrollbars", "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
const bekle = ms => new Promise(r => setTimeout(r, ms));
let hata = 0, sayi = 0;
const dogru = (k, ad) => { sayi++; if (!k) { hata++; console.log("  HATA:", ad); } };
try {
  const uc = await new Promise((r, x) => { let b = ""; c.stderr.on("data", d => { b += d; const m = b.match(/ws:\/\/[^\s]+/); if (m) r(m[0]); }); setTimeout(() => x(new Error("Chrome açılmadı")), 20000); });
  const port = new URL(uc).port, s = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: "PUT" })).json();
  const ws = new WebSocket(s.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
  let id = 0; const bek = {}, sorun = [];
  ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id) bek[m.id](m); else if (m.method === "Runtime.exceptionThrown") sorun.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); };
  const cdp = (method, params = {}) => new Promise(r => { bek[++id] = m => r(m.result); ws.send(JSON.stringify({ id, method, params })); });
  const js = async e => { const r = await cdp("Runtime.evaluate", { expression: e, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description); return r.result.value; };
  const boy = (w, h, koyu) => Promise.all([cdp("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile: w < 500 }), cdp("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: koyu ? "dark" : "light" }] })]);
  const resim = async ad => { if (CIKTI) writeFileSync(join(CIKTI, ad + ".png"), Buffer.from((await cdp("Page.captureScreenshot")).data, "base64")); };
  await cdp("Runtime.enable"); await cdp("Page.enable"); await boy(1200, 860, false);
  await cdp("Page.navigate", { url: pathToFileURL(join(KOK, "ekran.html")).href }); await bekle(900);
  const baslik = () => js(`document.querySelector("#karar strong").textContent`);
  dogru(await js(`"serial" in navigator && isSecureContext`), "dosyadan açılınca Web Serial var");
  dogru((await baslik()) === "Kablo seç", "boş durum");
  await resim("bos");
  const bekl = { saglam: "Bağlantılar doğru", kopuk: "Bu kabloyu takma", kisa: "Bu kabloyu takma", yer: "Bu kabloyu takma", ters: "Bu kabloyu takma", pil: "Kabloyu hemen çıkar" };
  await js(`document.getElementById("ornekAc").click()`);
  for (const [ad, b] of Object.entries(bekl)) { await js(`ornekGoster("${ad}")`); dogru((await baslik()) === b, "örnek " + ad); await resim("ornek-" + ad); }
  dogru(await js(`document.getElementById("salla").disabled && !Object.keys(kayit).length`), "örnek kipi kayıt tutmaz");
  await js(`document.getElementById("ornekKapat").click()`);
  // sahte kutu
  await js(`(() => { let k; const cik = [];
    window.kutuYaz = s => k.enqueue(new TextEncoder().encode(s + "\\r\\n")); window.kutuCik = cik; window.kutuKop = () => k.error(new Error("koptu"));
    const p = { open: async () => {}, writable: new WritableStream({ write(b) { cik.push(new TextDecoder().decode(b).trim()); } }), readable: new ReadableStream({ start(x) { k = x; } }) };
    Object.defineProperty(navigator, "serial", { value: { requestPort: async () => p }, configurable: true }); })()`);
  await js(`document.getElementById("baglan").click()`); await bekle(100);
  dogru(await js(`kutuCik.includes("makine 1")`), "makine kipi istendi");
  const satirlar = ad => js(`ORNEK.find(o => o.ad === "${ad}").satir.filter(m => m.t !== "merhaba").forEach(m => kutuYaz(JSON.stringify(m)))`);
  await js(`kutuYaz('{"t":"merhaba","ozet":"00000000","kablo":1}')`); await js(`sec("X1")`); await satirlar("saglam"); await bekle(80);
  dogru((await baslik()) === "Kablo bekleniyor" && (await js(`durum.textContent`)).includes("eski"), "eski tablolu kutunun sonucu gösterilmez");
  await js(`kutuYaz(JSON.stringify({t:"merhaba",ozet:TABLO.ozet,kablo:30}))`); await bekle(50);
  dogru(await js(`kutuCik.filter(x => x === "sec X1").length >= 2`), "kablo seçimi kutuya gitti");
  await satirlar("kisa"); await bekle(80); dogru((await baslik()) === "Bu kabloyu takma" && await js(`salla.disabled`), "kısa devre");
  await js(`kutuYaz('{"t":"sonuc","kablo":"X1","karar":"GECTI","bulgu":2,"bag":[]}')`); await bekle(50); dogru((await baslik()) === "Bu kabloyu takma", "satır kaybında eksik sonuç gösterilmez");
  await satirlar("saglam"); await bekle(80); dogru((await baslik()) === "Bağlantılar doğru" && !(await js(`salla.disabled`)), "sağlam");
  await js(`salla.click()`); await bekle(50); dogru(await js(`kutuCik.includes("salla")`) && (await baslik()) === "Kabloyu oynat", "sallama başladı");
  await js(`kutuYaz('{"t":"salla","kablo":"X1","iyi":true,"tarama":900,"olay":0,"hatlar":""}')`); await bekle(60);
  dogru((await baslik()) === "X1 geçti" && await js(`!!kayit.X1`), "sallama geçti, kayıt var"); await resim("gecti");
  await satirlar("saglam"); await bekle(60); dogru((await baslik()) === "X1 geçti", "yinelenen sonuç geçti yazısını silmez");
  await satirlar("kopuk"); await bekle(60); dogru((await baslik()) === "Bu kabloyu takma", "sonradan kopan tel görünür");
  await js(`kutuKop()`); await bekle(80); dogru((await js(`durum.textContent`)).includes("koptu") && (await baslik()) !== "Bu kabloyu takma", "kopunca eski sonuç kalmaz");
  await boy(390, 844, true); await js(`ornekAc("yer")`); await bekle(100);
  dogru(await js(`document.documentElement.scrollWidth <= innerWidth`), "telefonda yatay taşma yok"); await resim("telefon-koyu");
  dogru(sorun.length === 0, "konsol hatası: " + sorun.join(" | "));
} finally { c.kill(); await bekle(400); try { rmSync(prof, { recursive: true, force: true }); } catch { /* Chrome kapanıyor */ } }
console.log(`ekran: ${sayi} denetim, ${hata} hata`);
process.exit(hata ? 1 : 0);
