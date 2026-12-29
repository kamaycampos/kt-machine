#!/usr/bin/env python3
"""WEALTH MOMENTS, checked by eye (29 Dec 2026). Kamay, 28 Dec: "a library of images and short little
video moments of KT living his wealthy life to add to the clips". The moments come from the Telegram
gold videos (factory/TELEGRAM_GOLD.md), stored encrypted in 'sources'. This makes one contact sheet per
video (a frame every second, time stamped) so the cutaway spans in shared/kt_broll.py are picked from
what is really on screen. Manual only; never touches the queue. Sheets go to the 'previews' release.

    python factory/broll_preview.py sheets vtg53a0d45f vtge9dc4241 ...
"""
import os, subprocess, sys
from PIL import Image, ImageDraw

REPO = os.environ.get("GITHUB_REPOSITORY", "kamaycampos/kt-machine")
OUT = "/tmp/previews"


def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)


def fetch(vid):
    """The decrypted gold video at /tmp/broll/<id>.mp4 (None if it cannot be had)."""
    os.makedirs("/tmp/broll", exist_ok=True)
    mp4 = f"/tmp/broll/{vid}.mp4"
    if os.path.exists(mp4):
        return mp4
    if sh("gh", "release", "download", "sources", "-R", REPO, "-p", f"{vid}.mp4.enc", "-D", "/tmp/broll",
          "--clobber").returncode:
        return None
    r = sh("openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-d", "-pass", "env:FACTORY_KEY",
           "-in", f"/tmp/broll/{vid}.mp4.enc", "-out", mp4)
    os.remove(f"/tmp/broll/{vid}.mp4.enc")
    return mp4 if r.returncode == 0 else None


def duration(p):
    r = sh("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p)
    return float(r.stdout.strip() or 0)


def sheet(vid):
    mp4 = fetch(vid)
    if not mp4:
        print(f"{vid}: not available")
        return
    d = duration(mp4)
    n = min(32, max(1, int(d)))
    step = d / n
    tw, th, cols = 180, 320, 8
    rows = (n + cols - 1) // cols
    im = Image.new("RGB", (cols * tw, rows * th), "black")
    dr = ImageDraw.Draw(im)
    for i in range(n):
        t = i * step + 0.2
        f = f"/tmp/broll/{vid}_{i}.jpg"
        sh("ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", mp4, "-frames:v", "1",
           "-vf", f"scale={tw}:{th}:force_original_aspect_ratio=decrease,pad={tw}:{th}:(ow-iw)/2:(oh-ih)/2", f)
        if os.path.exists(f):
            im.paste(Image.open(f), ((i % cols) * tw, (i // cols) * th))
        x, y = (i % cols) * tw, (i // cols) * th
        dr.rectangle([x, y, x + 58, y + 22], fill="black")
        dr.text((x + 4, y + 4), f"{t:.1f}s", fill="yellow")
    os.makedirs(OUT, exist_ok=True)
    im.save(f"{OUT}/broll_sheet_{vid}.jpg", quality=80)
    print(f"{vid}: {d:.1f}s, {n} frames")


if __name__ == "__main__":
    if sys.argv[1] == "sheets":
        for v in sys.argv[2:]:
            sheet(v)
