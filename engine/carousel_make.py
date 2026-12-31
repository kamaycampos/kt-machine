#!/usr/bin/env python3
"""Draws a KT carousel in the look Kamay approved (dark navy, gold, one line a slide). Mac only (system font, Pillow).
   python3 engine/carousel_make.py            every set in SETS -> docs/carousel/<name>/slide_1..8.jpg
Every line in quotes is Kevin's own words, checked against the show's transcript (source in SETS)."""
import os, sys
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT, PRO = os.path.join(ROOT, "docs/carousel"), os.path.join(ROOT, "factory/assets/kt_pro")
W, H, BG, GOLD, WHITE, GREY = 1080, 1350, (4, 6, 15), (247, 181, 45), (255, 255, 255), (178, 184, 196)
FONT = "/System/Library/Fonts/SFNS.ttf"; ITAL = "/System/Library/Fonts/SFNSItalic.ttf"


def font(size, weight=900, path=FONT):
    f = ImageFont.truetype(path, size)
    ax = f.get_variation_axes()
    f.set_variation_by_axes([{b"Width": 100, b"Optical Size": 96 if size > 60 else 28, b"GRAD": 400, b"Weight": weight}.get(a["name"], a["default"]) for a in ax])
    return f


def wrap(d, text, f, wide):
    out, cur = [], ""
    for w in text.split():
        if d.textlength((cur + " " + w).strip(), font=f) > wide and cur:
            out.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    return out + [cur]


def photo(im, spec, bottom):
    name, cx, cy, zoom = spec
    p = Image.open(os.path.join(PRO, name)).convert("RGB")
    s = max(W / p.width, bottom / p.height) * zoom
    p = p.resize((round(p.width * s), round(p.height * s)), Image.LANCZOS)
    x = min(max(int(p.width * cx - W / 2), 0), p.width - W); y = min(max(int(p.height * cy - bottom / 2), 0), p.height - bottom)
    im.paste(p.crop((x, y, x + W, y + bottom)), (0, 0))
    g = Image.new("L", (1, bottom), 0)
    for k in range(bottom):
        g.putpixel((0, k), int(255 * min(1, max(0, (k - bottom * .62) / (bottom * .36))) ** 1.1))
    im.paste(Image.new("RGB", (W, bottom), BG), (0, 0), g.resize((W, bottom)))


def slide(n, s):
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    lines = s["big"]                                   # [(text, gold?)]
    size = s.get("size", 150)
    while max(d.textlength(t, font=font(size)) for t, _ in lines) > W - 110:
        size -= 2
    f, lh = font(size), int(size * 1.02)
    sub = wrap(d, s["sub"], font(44, 500), W - 200) if s.get("sub") else []
    block = lh * len(lines) + (30 + 56 * len(sub) if sub else 0)
    if s.get("photo"):
        photo(im, s["photo"], 960); y = 1235 - block
        if s.get("pill"):
            y = max(y, 780)
    else:
        glow = Image.new("L", (W, H), 0); gd = ImageDraw.Draw(glow)
        for r in range(560, 0, -8):
            gd.ellipse((W/2 - r, 480 - r, W/2 + r, 480 + r), fill=int(26 * (1 - r / 560)))
        im.paste(Image.new("RGB", (W, H), (150, 105, 30)), (0, 0), glow); y = (H - block) // 2 - 40
    if s.get("pill"):
        pf = font(34, 800); w = d.textlength(s["pill"], font=pf) + 56
        d.rounded_rectangle((W/2 - w/2, y - 84, W/2 + w/2, y - 18), 33, fill=GOLD); d.text((W/2, y - 51), s["pill"], font=pf, fill=BG, anchor="mm")
    for t, gold in lines:
        d.text((W/2, y + lh / 2), t, font=f, fill=GOLD if gold else WHITE, anchor="mm"); y += lh
    y += 30
    for t in sub:
        d.text((W/2, y + 26), t, font=font(44, 500), fill=GREY, anchor="mm"); y += 56
    d.text((W/2, 1292), s.get("foot", "SWIPE →"), font=font(36, 700, ITAL), fill=GREY, anchor="mm")
    counter(d, n); return im


def counter(d, n):
    d.rounded_rectangle((W - 118, 36, W - 38, 92), 28, fill=(16, 19, 28)); d.text((W - 78, 64), f"{n}/8", font=font(30, 700), fill=WHITE, anchor="mm")


def closing(name, n, last):
    im = Image.open(os.path.join(OUT, "evergreen", name, f"slide_{n}.jpg")).convert("RGB").resize((W, H))
    if last:                                          # the sharing line is each carousel's own
        d = ImageDraw.Draw(im); d.rectangle((0, 1255, W, 1325), fill=im.getpixel((20, 1290)))
        d.text((W/2, 1290), last, font=font(34, 700, ITAL), fill=GOLD, anchor="mm")
    return im


SETS = {
 "god": {"src": "v64x4f4 (Kevin on enlightenment)", "share": "Save this. Send it to someone who is still searching.", "book": "energy", "slides": [
  dict(photo=("kt_pro_18.jpg", .42, .33, 1.0), pill="SOMEBODY ASKED KEVIN", big=[("“SHOW ME", 0), ("WHERE", 0), ("GOD IS.”", 1)], size=140, foot="HIS ANSWER →"),
  dict(big=[("“SHOW ME", 0), ("WHERE GOD", 0), ("IS NOT.”", 1)], size=170),
  dict(photo=("kt_pro_24.jpg", .58, .4, 1.0), pill="WHO YOU REALLY ARE", big=[("“A SPIRITUAL", 0), ("ESSENCE.”", 1)], size=128, sub="“...an expression and extension of God.”"),
  dict(big=[("“THE WORLD", 0), ("WE LIVE IN", 0), ("IS SIMPLY AN", 0), ("ILLUSION.”", 1)]),
  dict(photo=("kt_pro_31.jpg", .7, .42, 1.0), big=[("“WE'RE LIVING IN", 0), ("THE MATRIX.”", 1)], size=112),
  dict(big=[("“IT'S NOT REAL,", 0), ("BUT YOU CAN", 0), ("STILL ENJOY IT.”", 1)], sub="“You can still play the game.”")]},
 "play": {"src": "v76xweu (Kevin on the Brotherhood)", "share": "Save this. Send it to someone going through a hard time.", "book": "decision", "slides": [
  dict(photo=("kt_pro_25.jpg", .4, .4, 1.0), pill="READ THIS ON YOUR WORST DAY", big=[("“LIFE HAS NO", 0), ("ADVERSITY.”", 1)], size=128, foot="WHAT IS IT, THEN? →"),
  dict(big=[("“LIFE IS", 0), ("SIMPLY", 0), ("A PLAY.”", 1)], size=170),
  dict(photo=("kt_pro_28.jpg", .72, .5, 1.0), pill="IMAGINE THIS IS YOUR ROLE", big=[("“I GET STABBED,", 0), ("I GET ROBBED.”", 1)], size=112, sub="“...tragedy after tragedy after tragedy.”"),
  dict(big=[("“I'M DOING A", 0), ("GREAT JOB", 1), ("PLAYING A ROLE", 0), ("IN THIS PLAY.”", 0)]),
  dict(photo=("kt_pro_16.jpg", .55, .3, 1.0), pill="AND WHEN IT ENDS", big=[("“I'M GOING TO", 0), ("TAKE THE", 0), ("COSTUME OFF.”", 1)], size=112),
  dict(big=[("“MOST PEOPLE", 0), ("DON'T UNDERSTAND", 0), ("THAT THEY'RE", 0), ("PLAYING A ROLE.”", 1)])]},
 "wanting": {"src": "v5183x3 (Kevin on manifesting)", "share": "Save this. Send it to someone who has been wanting for years.", "book": "decision", "slides": [
  dict(photo=("kt_pro_28.jpg", .72, .5, 1.0), pill="WHY YOU STILL DON'T HAVE IT", big=[("“YOU CAN'T", 0), ("WANT", 1), ("SOMETHING.”", 1)], size=128, foot="WHY NOT? →"),
  dict(big=[("“THAT'S PUTTING", 0), ("OUT THE FEELING", 0), ("OF LACK.”", 1)]),
  dict(photo=("kt_pro_24.jpg", .58, .4, 1.0), pill="SO THE UNIVERSE KEEPS YOU", big=[("“ALWAYS WANTING", 0), ("BUT NEVER", 1), ("HAVING.”", 1)], size=112),
  dict(big=[("“SEE YOURSELF", 0), ("IN POSSESSION", 1), ("OF IT.”", 1)], sub="“And then you feel now as if you were actually in attainment of it.”"),
  dict(photo=("kt_pro_18.jpg", .42, .33, 1.0), pill="THEN LET GO", big=[("“AND IT'S OKAY", 0), ("IF IT NEVER", 0), ("HAPPENS.”", 1)], size=116),
  dict(big=[("“THAT'S WHEN", 0), ("THE WINDOWS", 0), ("OF HEAVEN", 1), ("OPEN.”", 1)])]},
 "enemies": {"src": "v6r8c9a (Kevin on prayer)", "share": "Save this. Send it to someone you need to forgive.", "book": "energy", "slides": [
  dict(photo=("kt_pro_31.jpg", .7, .42, 1.0), pill="WHY YOUR PRAYERS GO UNANSWERED", big=[("“IF YOU DON'T", 0), ("FORGIVE,", 1), ("PRAYERS DON'T WORK.”", 0)], size=112, foot="WHO TO PRAY FOR →"),
  dict(big=[("“INCLUDE", 0), ("YOUR", 0), ("ENEMIES.”", 1)], size=170),
  dict(photo=("kt_pro_16.jpg", .55, .3, 1.0), pill="YES, EVEN THEM", big=[("“THE LOVER THAT", 0), ("CHEATED ON YOU.”", 1)], size=112, sub="“...the guy who's suing you.”"),
  dict(big=[("“OPEN YOUR HEART", 0), ("AND ASK GOD TO", 0), ("BLESS THEM.”", 1)]),
  dict(photo=("kt_pro_25.jpg", .4, .4, 1.0), pill="WHY?", big=[("“THE SAME DIVINITY", 0), ("THAT'S IN YOU.”", 1)], size=112),
  dict(big=[("“GOD DWELLS", 0), ("WITHIN YOU", 0), ("AS YOU.”", 1)], size=165)]},
}

if __name__ == "__main__":
    for name, c in SETS.items():
        if sys.argv[1:] and name not in sys.argv[1:]:
            continue
        os.makedirs(os.path.join(OUT, name), exist_ok=True)
        ims = [slide(k + 1, s) for k, s in enumerate(c["slides"])] + [closing(c["book"], 7, ""), closing("energy", 8, c["share"])]
        for k, im in enumerate(ims):
            im.save(os.path.join(OUT, name, f"slide_{k + 1}.jpg"), quality=92)
        print(name, len(ims), "slides")
