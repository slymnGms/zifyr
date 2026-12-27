/* Çeviri katmanını sayfa olmadan çalıştırır (tests/test_dil.py kullanır): stdin'de ["metin", …] → stdout'ta [["çeviri", tanındı mı], …]
   Ek tablo dosyaları (yarış uygulamasınınki) bağımsız değişken olarak verilir. */
import fs from 'node:fs';
import vm from 'node:vm';
const yer = new URL('../static/', import.meta.url);
const w = { console, URL, navigator: { languages: ['en-US'] }, localStorage: { getItem: () => null, setItem() {} }, addEventListener() {}, MutationObserver: class { observe() {} disconnect() {} },
  document: { currentScript: { src: 'dil.js' }, documentElement: { nodeType: 0 }, write() {} } };
w.window = w; vm.createContext(w);
for (const f of ['dil.js', 'dil-en.js']) vm.runInContext(fs.readFileSync(new URL(f, yer), 'utf8'), w, { filename: f });
for (const f of process.argv.slice(2)) vm.runInContext(fs.readFileSync(f, 'utf8'), w, { filename: f });
const Z = w.ZDIL, once = new Map();      // katman çevirdiğini aklında tutar; aynı metin ikinci kez sorulursa ilk yanıt geçerli
const sor = (t) => { if (!once.has(t)) { Z.eksik.clear(); const y = Z.cevir(t); once.set(t, [y, Z.eksik.size === 0]); } return once.get(t); };
console.log(JSON.stringify(JSON.parse(fs.readFileSync(0, 'utf8')).map(sor)));
