// test_motor_ortak.py derler. Girdi ve çıktı motor_ortak.mjs ile aynıdır.
using System; using System.Diagnostics; using System.Globalization; using System.IO; using System.Text;
static class Dene
{
    static void Main(string[] a)
    {
        var t = new MotorTablosu(File.ReadAllBytes(a[0])); const int n = 256; var s = Array.ConvertAll(File.ReadAllText(a[1]).Trim().Split('\n'), x => Array.ConvertAll(x.Split(' '), v => double.Parse(v, CultureInfo.InvariantCulture)));
        var d = new Devir(t.Motorlar[a[2]]); var v8 = new V8Ses(t, a[2], a[3] == "1"); var y = new YolSes(t); var cik = new float[s.Length * n]; var dev = new StringBuilder(); var t0 = Process.GetCurrentProcess().TotalProcessorTime;
        for (int i = 0; i < s.Length; i++) { var x = s[i]; d.Adim(n / V8Ses.Hz, x[0], x[1], x[2], x[5] != 0, x[3] != 0, x[4] != 0); v8.Al(cik, i * n, n, d.Dev, d.Yuk, d.Ates); y.Ekle(cik, i * n, n, x[1] / 8, x[6], 0.4); dev.Append(FormattableString.Invariant($"{d.Dev} {d.Yuk} {d.No} {(d.Ates ? 1 : 0)}\n")); }
        Console.Error.WriteLine(((Process.GetCurrentProcess().TotalProcessorTime - t0).TotalSeconds / (s.Length * n / V8Ses.Hz)).ToString(CultureInfo.InvariantCulture));
        var b = new byte[cik.Length * 4]; Buffer.BlockCopy(cik, 0, b, 0, b.Length); File.WriteAllBytes(a[4], b); Console.Write(dev);
    }
}
