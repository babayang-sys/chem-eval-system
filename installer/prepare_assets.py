# -*- coding: utf-8 -*-
"""准备安装包资源：图标(ico/png) + 离线化 index.html"""
import os
import re
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src")
APP = os.path.join(HERE, "app")

# 1) 图标：png -> 多尺寸 ico + 向导用 png
src_png = os.path.join(SRC, "app_icon.png")
img = Image.open(src_png).convert("RGBA")
ico_path = os.path.join(SRC, "app.ico")
img.save(ico_path, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("ico ->", ico_path, os.path.getsize(ico_path), "bytes")

for size, name in ((128, "logo_128.png"), (64, "logo_64.png")):
    out = os.path.join(SRC, name)
    img.resize((size, size), Image.LANCZOS).save(out)
    print("png ->", out, os.path.getsize(out), "bytes")

# 2) HTML 离线化：CDN 引用改为本地 assets
html_src = os.path.join(APP, "index_src.html")
html_out = os.path.join(APP, "index.html")
with open(html_src, "r", encoding="utf-8") as f:
    html = f.read()

replacements = [
    (r'src="https://cdn\.tailwindcss\.com"', 'src="assets/tailwind.js"'),
    (r'href="https://cdnjs\.cloudflare\.com/ajax/libs/font-awesome/6\.4\.0/css/all\.min\.css"',
     'href="assets/fontawesome/css/all.min.css"'),
    (r'src="https://cdn\.jsdelivr\.net/npm/xlsx@0\.18\.5/dist/xlsx\.full\.min\.js"',
     'src="assets/xlsx.full.min.js"'),
    (r'src="https://cdn\.jsdelivr\.net/npm/jszip@3\.10\.1/dist/jszip\.min\.js"',
     'src="assets/jszip.min.js"'),
    (r'src="https://cdn\.jsdelivr\.net/npm/chart\.js"', 'src="assets/chart.umd.js"'),
]
missing = []
for pattern, repl in replacements:
    html, n = re.subn(pattern, repl, html)
    if n == 0:
        missing.append(pattern)

with open(html_out, "w", encoding="utf-8") as f:
    f.write(html)

print("html ->", html_out, os.path.getsize(html_out), "bytes; missing patterns:", missing)
size = sum(os.path.getsize(os.path.join(dp, fn))
           for dp, _, fns in os.walk(APP) for fn in fns)
print("app folder total: %.1f KB" % (size / 1024))
