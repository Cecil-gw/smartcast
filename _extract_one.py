# -*- coding: utf-8 -*-
import sys, re, subprocess, shutil
from pathlib import Path
from PySide6.QtCore import QCoreApplication
from PySide6.QtGui import QImage
app = QCoreApplication([])
import workers.app_icon_worker as w

ADB, SERIAL = 'resources/adb/adb.exe', '8PZXAMD6KVKBPZU4'
pkg = sys.argv[1]
OUT = Path('resources/app_icons'); OUT.mkdir(exist_ok=True)
TMP = Path('cache/_bulk2'); TMP.mkdir(parents=True, exist_ok=True)
dest = OUT / f'{pkg}.png'
if dest.exists():
    print('EXISTS'); sys.exit(0)

out = subprocess.run([ADB, '-s', SERIAL, 'shell', 'pm', 'path', pkg],
                     capture_output=True, text=True, timeout=60).stdout
m = re.search(r'package:(\S+\.apk)', out)
if not m:
    print('NO_PATH'); sys.exit(2)
apk = TMP / f'{pkg}.apk'
r = subprocess.run([ADB, '-s', SERIAL, 'pull', m.group(1), str(apk)],
                   capture_output=True, text=True, timeout=420)
if r.returncode != 0 or not apk.exists():
    print('PULL_FAIL'); sys.exit(3)
data = None
try:
    from pyaxmlparser import APK as ApkInfo
    data = ApkInfo(str(apk)).icon_data
except Exception:
    data = None
if not data:
    try:
        import zipfile
        zf = zipfile.ZipFile(apk)
        best, area = None, 0
        for n in zf.namelist():
            ln = n.lower()
            if ln.startswith(('res/mipmap', 'res/drawable')) and ln.endswith(('.png', '.webp')):
                img = QImage.fromData(zf.read(n))
                if img.isNull(): continue
                ww, hh = img.width(), img.height()
                if ww >= 96 and hh >= 96 and abs(ww-hh)/max(ww,hh) < 0.2 and ww*hh > area and w.transparent_ratio(img) < 0.5:
                    best, area = zf.read(n), ww*hh
        data = best
    except Exception:
        data = None
finally_ok = False
if data:
    img = QImage.fromData(data)
    if not img.isNull():
        img = w.normalize_adaptive_icon(img)
        img.save(str(dest), 'PNG')
        print('OK')
        finally_ok = True
apk.unlink(missing_ok=True)
sys.exit(0 if finally_ok else 4)
