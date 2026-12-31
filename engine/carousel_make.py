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
 "bruce": {"src": "v7k00rg 8:50-10:15", "share": "Save this. Send it to someone with a big goal.", "book": "decision", "slides": [
  dict(photo=("kt_pro_28.jpg", .72, .5, 1.0), pill="BRUCE LEE, 1969", big=[("“HE WROTE THAT", 0), ("WHEN HE WAS", 0), ("WASHING DISHES.”", 1)], size=118, foot="WHAT DID HE WRITE? →"),
  dict(big=[("“I WILL HAVE", 0), ("IN MY POSSESSION", 0), ("$10 MILLION.”", 1)]),
  dict(photo=("kt_pro_31.jpg", .7, .42, 1.0), pill="THE PART MOST PEOPLE SKIP", big=[("“HERE'S WHAT I'M", 0), ("WILLING TO GIVE.”", 1)], size=112),
  dict(big=[("“THE MOST", 0), ("EXCITING", 1), ("PERFORMANCES.”", 1)], sub="“...and render the best of quality in the capacity of an actor.”"),
  dict(photo=("kt_pro_16.jpg", .55, .3, 1.0), pill="KEVIN'S POINT", big=[("“HE KNEW EXACTLY", 0), ("WHAT HE WANTED.”", 1)], size=112, sub="“He put a time date on it.”"),
  dict(big=[("“HE SIGNED IT", 0), ("AND DATED IT.”", 1)], sub="“It's not very long, but it's very specific.”")]},
 "mind": {"src": "v6xt8s2 23:30-24:10 (the 490,717-view clip)", "share": "Save this. Send it to someone who can't switch off.", "book": "energy", "slides": [
  dict(photo=("kt_pro_18.jpg", .42, .33, 1.0), pill="YOU KNOW THIS ONE", big=[("“THAT LITTLE", 0), ("VOICE IN", 0), ("YOUR HEAD...”", 1)], size=124, foot="IT NEVER STOPS →"),
  dict(big=[("“HOW DO YOU", 0), ("SHUT THAT", 1), ("OFF?”", 1)], sub="“Most people have no idea.”"),
  dict(photo=("kt_pro_25.jpg", .4, .4, 1.0), pill="THE USUAL ADVICE", big=[("“QUIET THE MIND.”", 0)], size=128, sub="“Great. How do I quiet the mind?”"),
  dict(big=[("“THEY DON'T", 0), ("KNOW HOW.”", 1)]),
  dict(photo=("kt_pro_24.jpg", .58, .4, 1.0), pill="START HERE", big=[("“HAVE AN IMAGE", 0), ("OF YOURSELF...”", 1)], size=112),
  dict(big=[("“...IN ALIGNMENT", 0), ("WITH WHO YOU", 0), ("WANT TO BECOME.”", 1)])]},
 "buttons": {"src": "v6xt8s2 26:05-28:00", "share": "Save this. Send it to someone who gets under your skin.", "book": "decision", "slides": [
  dict(photo=("kt_pro_25.jpg", .4, .4, 1.0), pill="EVER SAID THIS?", big=[("“HE REALLY", 0), ("PUSHES MY", 0), ("BUTTONS.”", 1)], size=128, foot="HERE'S WHAT IT MEANS →"),
  dict(big=[("“SOMEBODY ELSE", 0), ("HAS COMPLETE", 0), ("CONTROL", 1), ("OVER YOU.”", 1)]),
  dict(photo=("kt_pro_28.jpg", .72, .5, 1.0), big=[("“YOU'RE LIKE", 0), ("A PUPPET", 1), ("ON A STRING.”", 1)], size=118),
  dict(big=[("“IT'S A", 0), ("MEMORY.”", 1)], sub="“...where there's emotion attached.”"),
  dict(photo=("kt_pro_31.jpg", .7, .42, 1.0), pill="CAN YOU GET RID OF IT?", big=[("“YOU CAN.”", 1)], size=170),
  dict(big=[("“THE MEMORY IS", 0), ("STILL THERE.", 0), ("BUT IT DOESN'T HAVE", 1), ("A REACTION.”", 1)])]},
 "attitude": {"src": "v7h6jyi 9:30-14:20", "share": "Save this. Send it to someone stuck on the facts.", "book": "energy", "slides": [
  dict(photo=("kt_pro_13.jpg", .55, .5, 1.0), pill="HIS MENTOR GAVE HIM ONE PHRASE", big=[("“HUGE MONEY.”", 1), ("FOR ONE LINE.", 0)], size=124, foot="THE LINE →"),
  dict(big=[("“WHEN YOUR", 0), ("ATTITUDE'S RIGHT,", 1), ("THE FACTS", 0), ("DON'T COUNT.”", 1)]),
  dict(photo=("kt_pro_18.jpg", .42, .33, 1.0), pill="HIS FIRST THOUGHT", big=[("“THAT'S A STUPID", 0), ("STATEMENT.”", 1)], size=112),
  dict(big=[("“HOW CAN", 0), ("FACTS NOT", 1), ("COUNT?”", 1)]),
  dict(photo=("kt_pro_16.jpg", .55, .3, 1.0), pill="WHY HE LISTENED", big=[("“THEY HAVE", 0), ("WHAT I WANT.”", 1)], size=128, sub="“And they've been where I am.”"),
  dict(big=[("“THEY JUST", 0), ("GAVE ME A", 0), ("GOLD MINE.”", 1)])]},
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
