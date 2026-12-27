// test_motor_ortak.py derler: MotorSesi.swift ile birlikte. Girdi ve çıktı motor_ortak.mjs ile aynıdır.
import Foundation
@main struct Dene {
    static func main() throws {
        let a = CommandLine.arguments, t = MotorTablosu(try Data(contentsOf: URL(fileURLWithPath: a[1])))!, n = 256
        let s = try String(contentsOfFile: a[2], encoding: .utf8).split(separator: "\n").map { $0.split(separator: " ").map { Double($0)! } }
        var d = Devir(t.motorlar[a[3]]!), out = [Float](repeating: 0, count: s.count * n), dev = ""
        let v = V8Ses(t, a[3], kucuk: a[4] == "1"), y = YolSes(t), t0 = clock()
        out.withUnsafeMutableBufferPointer { o in
            for (i, x) in s.enumerated() {
                let p = o.baseAddress! + i * n
                d.adim(Double(n) / MotorSesi.hz, gaz: x[0], hiz: x[1], vmax: x[2], vitesli: x[5] != 0, fren: x[3] != 0, bosta: x[4] != 0)
                v.al(p, n, devir: d.devir, yuk: d.yuk, ates: d.ates); y.ekle(p, n, hiz: x[1] / 8, kayma: x[6], duzey: 0.4)
                dev += "\(d.devir) \(d.yuk) \(d.no) \(d.ates ? 1 : 0)\n"
            }
        }
        FileHandle.standardError.write(Data("\(Double(clock() - t0) / Double(CLOCKS_PER_SEC) / (Double(s.count * n) / MotorSesi.hz))\n".utf8))
        try out.withUnsafeBytes { Data($0) }.write(to: URL(fileURLWithPath: a[5])); print(dev)
    }
}
