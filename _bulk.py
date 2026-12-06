# -*- coding: utf-8 -*-
import re, subprocess, shutil, time
from pathlib import Path
from pyaxmlparser import APK as ApkInfo
from PySide6.QtCore import QCoreApplication
from PySide6.QtGui import QImage
app = QCoreApplication([])
import workers.app_icon_worker as w

ADB, SERIAL = 'resources/adb/adb.exe', '8PZXAMD6KVKBPZU4'
OUT = Path('resources/app_icons'); OUT.mkdir(exist_ok=True)
TMP = Path('cache/_bulk2'); TMP.mkdir(parents=True, exist_ok=True)

# 第三方全部 + 用户可见系统应用白名单
third = subprocess.run([ADB, '-s', SERIAL, 'shell', 'pm', 'list', 'packages', '-3'],
                       capture_output=True, text=True).stdout
third_pkgs = set(re.findall(r'package:(\S+)', third))
system_wanted = {
    'com.android.settings': '设置', 'com.android.contacts': '电话本', 'com.android.mms': '信息',
    'com.coloros.calculator': '计算器', 'com.coloros.calendar': '日历', 'com.coloros.alarmclock': '时钟',
    'com.coloros.filemanager': '文件管理', 'com.coloros.gallery3d': '相册', 'com.oplus.camera': '相机',
    'com.coloros.phonemanager': '手机管家', 'com.coloros.weather2': '天气', 'com.coloros.compass2': '指南针',
    'com.coloros.note': '便签', 'com.coloros.soundrecorder': '录音', 'com.coloros.translate': '翻译',
    'com.heytap.browser': '浏览器', 'com.heytap.cloud': '云服务', 'com.heytap.themestore': '主题商店',
    'com.heytap.music': '音乐', 'com.heytap.market': '软件商店', 'com.heytap.speechassist': '小布助手',
    'com.google.android.googlequicksearchbox': 'Google 搜索', 'com.android.vending': 'Play 商店',
    'com.google.android.documentsui': '文件', 'com.google.android.gm': 'Gmail',
    'com.google.android.youtube': 'YouTube', 'com.android.stk': 'SIM 卡工具包',
}
targets = sorted(third_pkgs) + [p for p in system_wanted if p in third_pkgs or True]
targets = [p for p in dict.fromkeys(targets) if (OUT / f'{p}.png').exists() is False]

def adb(*args, timeout=300):
    return subprocess.run([ADB, '-s', SERIAL, *args], capture_output=True, text=True, timeout=timeout)

ok = fail_nodata = fail_pull = 0
for idx, pkg in enumerate(targets, 1):
    dest = OUT / f'{pkg}.png'
    if dest.exists():
        continue
    label = system_wanted.get(pkg, '')
    try:
        out = adb('shell', 'pm', 'path', pkg).stdout
        m = re.search(r'package:(\S+\.apk)', out)
        if not m:
            print(f'[{idx}/{len(targets)}] no path: {pkg}', flush=True); continue
        apk_local = TMP / f'{pkg}.apk'
        if not apk_local.exists():
            r = adb('pull', m.group(1), str(apk_local), timeout=420)
            if r.returncode != 0:
                print(f'[{idx}/{len(targets)}] pull fail: {pkg}', flush=True); fail_pull += 1; continue
        data = None
        try:
            data = ApkInfo(str(apk_local)).icon_data
        except Exception:
            pass
        if not data:
            # 启发式兜底：mipmap/drawable 下最大的方形 PNG
            try:
                zf = zipfile.ZipFile(apk_local)
                cands = []
                for n in zf.namelist():
                    ln = n.lower()
                    if ln.startswith(('res/mipmap', 'res/drawable')) and ln.endswith(('.png', '.webp')):
                        cands.append(n)
                best, area = None, 0
                for n in cands[:400]:
                    img = QImage.fromData(zf.read(n))
                    if img.isNull(): continue
                    ww, hh = img.width(), img.height()
                    if ww >= 96 and hh >= 96 and abs(ww-hh)/max(ww,hh) < 0.2 and ww*hh > area:
                        if w.transparent_ratio(img) < 0.5:
                            best, area = zf.read(n), ww*hh
                data = best
            except Exception:
                pass
        if not data:
            print(f'[{idx}/{len(targets)}] no icon: {pkg}', flush=True); fail_nodata += 1; continue
        img = QImage.fromData(data)
        if img.isNull():
            print(f'[{idx}/{len(targets)}] decode fail: {pkg}', flush=True); fail_nodata += 1; continue
        img = w.normalize_adaptive_icon(img)
        img.save(str(dest), 'PNG')
        ok += 1
        print(f'[{idx}/{len(targets)}] OK {pkg} ({len(data)} bytes)', flush=True)
    finally:
        apk_local.unlink(missing_ok=True)

print(f'DONE ok={ok} no_icon={fail_nodata} pull_fail={fail_pull}')
