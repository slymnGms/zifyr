import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import usb_kart  # noqa: E402


class UsbKart(unittest.TestCase):
    def kur(self, kok, ad, kimlik, ara=()):
        """sysfs düzeni: ttyACM'nin device'ı arayüz, ttyUSB'ninki onun altındaki kapıdır; idVendor aygıtın kendisindedir."""
        aygit = Path(kok) / "devices" / ad
        ic = aygit.joinpath("arayuz", *ara)
        ic.mkdir(parents=True)
        (aygit / "idVendor").write_text(kimlik + "\n")
        (Path(kok) / "tty" / ad).mkdir(parents=True)
        (Path(kok) / "tty" / ad / "device").symlink_to(ic)

    def test_modem_kart_sayilmaz(self):
        with tempfile.TemporaryDirectory() as k:
            self.kur(k, "ttyACM0", "2cb7")                   # D330'un dahili modemi
            self.kur(k, "ttyACM1", "303a")
            self.kur(k, "ttyUSB0", "10c4", ("ttyUSB0",))
            t = str(Path(k) / "tty")
            self.assertEqual([usb_kart.kart_olabilir("/dev/" + a, t) for a in ("ttyACM0", "ttyACM1", "ttyUSB0")], [False, True, True])
            self.assertEqual(usb_kart.uretici("/dev/ttyUSB0", t), "10c4")

    def test_okunamayan_kapi_elenmez(self):
        self.assertTrue(usb_kart.kart_olabilir("/dev/cu.usbmodem1", "/yok"))


if __name__ == "__main__":
    unittest.main()
