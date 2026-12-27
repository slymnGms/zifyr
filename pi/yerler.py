"""Kalıcı küçük kayıtların yeri. Benzetim ve testler ZIFYR_VERI ile kendi klasörünü kullanır; gerçek aracın kayıtlarına dokunmaz."""
import os

KOK = "~/.config/zifyr"


def yol(y):
    y, veri = str(y), os.environ.get("ZIFYR_VERI")
    return os.path.expanduser(veri + y[len(KOK):] if veri and y.startswith(KOK) else y)
