"""USB seri kapısı Zifyr kartı olabilir mi? Laptopların dahili 4G modemi de /dev/ttyACM* olarak görünür; ona yazılım yüklenmez, soru sorulmaz.
    python3 usb_kart.py      kart olabilecek kapıları yazar (laptop/zifyr.sh)"""
import glob
from pathlib import Path

URETICI = {"303a": "Espressif", "10c4": "CP210x", "1a86": "CH34x", "0403": "FTDI"}      # kartların USB'si ve USB-UART çeviriciler


def uretici(yol, sys_tty="/sys/class/tty"):
    """USB üretici kimliği; okunamazsa None (Linux değil ya da USB değil)."""
    d = Path(sys_tty) / Path(yol).resolve().name / "device"
    try:
        d = d.resolve(strict=True)
        for k in (d, *list(d.parents)[:3]):
            if (k / "idVendor").exists():
                return (k / "idVendor").read_text().strip().lower()
    except OSError:
        pass
    return None


def kart_olabilir(yol, sys_tty="/sys/class/tty"):
    u = uretici(yol, sys_tty)
    return u is None or u in URETICI


def kartlar(desen="/dev/serial/by-id/*"):
    return [y for y in sorted(glob.glob(desen)) if kart_olabilir(y)]


if __name__ == "__main__":
    print("\n".join(kartlar()))
