import re
from pathlib import Path
files = [Path('main.py')] + list(Path('ui').rglob('*.py'))
n = 0
for f in files:
    for i, l in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):
        if '.format()' in l and 'tr(' in l:
            n += 1
            print(f'{f.name}:{i}: {l.strip()[:110]}')
print('empty-format lines:', n)
