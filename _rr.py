import urllib.request
from pathlib import Path
OUT = Path('resources/app_icons')
jobs = [
    ('https://cdn.simpleicons.org/googlechrome', 'com.android.chrome'),
    ('https://cdn.simpleicons.org/youku', None),  # 占位不用
]
src = Path('cache/_site_icons')
pairs = [
    (src / 'youtubemusic.png', 'com.google.android.apps.youtube.music'),
    (src / 'google.png', 'com.google.android.googlequicksearchbox'),
]
for src_f, pkg in pairs:
    if src_f.exists():
        shutil.copyfile(src_f, OUT / f'{pkg}.png')
        print('restored:', pkg)
# chrome 用 simple-icons SVG 转 PNG
from PySide6.QtCore import QCoreApplication, QByteArray
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
app = QCoreApplication([])
req = urllib.request.Request('https://cdn.simpleicons.org/googlechrome', headers={'User-Agent': 'Mozilla/5.0'})
svg = urllib.request.urlopen(req, timeout=30).read()
renderer = QSvgRenderer(QByteArray(svg))
img = QImage(192, 192, QImage.Format_ARGB32)
img.fill(0)
painter = QPainter(img)
renderer.render(painter)
painter.end()
img.save(str(OUT / 'com.android.chrome.png'), 'PNG')
print('chrome restored')
