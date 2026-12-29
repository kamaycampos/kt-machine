#!/usr/bin/env python3
"""28 Dec 2026: one 'pro' cover per professional Kevin photo (factory/assets/kt_pro), on a sheet,
so the cover test's new arm can be checked by eye before any clip uses it. Uploads to 'previews'."""
import os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "shared"))
import kt_cover
from PIL import Image
out = "/tmp/coverprev"; os.makedirs(out, exist_ok=True)
tiles = []
for i, p in enumerate(kt_cover.pro_photos()):
    c, t = kt_cover.pro(["THE SECRET TO", "attracting wealth"], f"{out}/p{i}", "preview", photo=p)
    if c:
        tiles.append(Image.open(c).resize((270, 480)))
sheet = Image.new("RGB", (7 * 270, 2 * 480), "white")
for n, im in enumerate(tiles):
    sheet.paste(im, ((n % 7) * 270, (n // 7) * 480))
sheet.save(f"{out}/cover_pro_sheet.jpg", quality=85)
print(len(tiles), "covers")
subprocess.run(["gh", "release", "upload", "previews", f"{out}/cover_pro_sheet.jpg", "--clobber"], check=True)
