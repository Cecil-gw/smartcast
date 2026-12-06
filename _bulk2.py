import re, subprocess, sys
from pathlib import Path
ADB, SERIAL = 'resources/adb/adb.exe', '8PZXAMD6KVKBPZU4'
OUT = Path('resources/app_icons')
installed = subprocess.run([ADB, '-s', SERIAL, 'shell', 'pm', 'list', 'packages', '-3'],
                           capture_output=True, text=True).stdout
third = set(re.findall(r'package:(\S+)', installed))
system_wanted = ['com.android.settings','com.android.contacts','com.android.mms','com.coloros.calculator',
 'com.coloros.calendar','com.coloros.alarmclock','com.coloros.filemanager','com.coloros.gallery3d',
 'com.oplus.camera','com.coloros.phonemanager','com.coloros.weather2','com.coloros.compass2',
 'com.coloros.note','com.coloros.soundrecorder','com.coloros.translate','com.heytap.browser',
 'com.heytap.cloud','com.heytap.themestore','com.heytap.music','com.heytap.market','com.heytap.speechassist',
 'com.google.android.googlequicksearchbox','com.android.vending','com.google.android.documentsui',
 'com.google.android.gm','com.google.android.youtube','com.android.stk']
targets = sorted(third) + [p for p in system_wanted if p not in third]
targets = [p for p in dict.fromkeys(targets) if not (OUT / f'{p}.png').exists()]
print('to extract:', len(targets), flush=True)
ok = fail = skip = 0
for idx, pkg in enumerate(targets, 1):
    r = subprocess.run([sys.executable, '-X', 'utf8', '_extract_one.py', pkg],
                       capture_output=True, text=True, timeout=480)
    verdict = (r.stdout or '').strip().splitlines()
    verdict = verdict[-1] if verdict else f'CRASH({r.returncode})'
    if verdict == 'OK':
        ok += 1; tag = 'OK'
    elif verdict == 'EXISTS':
        skip += 1; tag = 'EXISTS'
    else:
        fail += 1; tag = f'FAIL({verdict})'
    print(f'[{idx}/{len(targets)}] {pkg}: {tag}', flush=True)
print(f'DONE ok={ok} skip={skip} fail={fail}')
