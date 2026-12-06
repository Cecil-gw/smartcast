import re, subprocess
from pathlib import Path
installed = subprocess.run(['resources/adb/adb.exe', '-s', '8PZXAMD6KVKBPZU4', 'shell', 'pm', 'list', 'packages'],
                           capture_output=True, text=True).stdout
pkgs = set(re.findall(r'package:(\S+)', installed))
have = {f.stem for f in Path('resources/app_icons').glob('*.png')}
have |= {f.stem for f in Path('resources/app_icons').glob('*.jpg')}
missing = sorted(pkgs - have)
print(len(missing), 'missing:')
for p in missing:
    print(' ', p)
