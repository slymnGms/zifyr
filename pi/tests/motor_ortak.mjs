/* test_motor_ortak.py çağırır: motor.bin ve girdi satırlarından (dt gaz v vmax fren bosta vitesli kayma) devir satırları ve ham ses üretir. */
import { readFileSync, writeFileSync } from 'node:fs';
import { Devir, Tablo, V8Ses, YolSes, HZ } from '../static/ses-motor.js';
const [bin, girdi, ad, cikis, cikti] = process.argv.slice(2), b = readFileSync(bin), T = new Tablo(b.buffer.slice(b.byteOffset, b.byteOffset + b.length));
const D = new Devir(T.bas.motorlar[ad]), V = new V8Ses(T, ad, +cikis), Y = new YolSes(T), S = readFileSync(girdi, 'utf8').trim().split('\n').map((x) => x.split(' ').map(Number)), N = 256, out = new Float32Array(S.length * N), dev = [], blok = new Float32Array(N);
const t0 = process.cpuUsage();
S.forEach(([g, v, vm, fr, bo, vi, ky], i) => { D.adim(N / HZ, g, v, vm, true, { fren: !!fr, bosta: !!bo, vitesli: !!vi }); V.al(blok, D.devir, D.yuk, D.ates); Y.ekle(blok, v / 8, ky, 0.4); out.set(blok, i * N); dev.push([D.devir, D.yuk, D.no, D.ates].join(' ')); });
const c = process.cpuUsage(t0); writeFileSync(cikti, Buffer.from(out.buffer)); console.log(dev.join('\n')); console.error((c.user + c.system) / 1e6 / (S.length * N / HZ));
