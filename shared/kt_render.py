#!/usr/bin/env python3
"""Render a clip end to end in the KT house style: full bleed, no black bars.

WHY THIS REPLACES kt_clips + kt_burn FOR RENDERING.
27 Aug 2026, Kamay sent a screen recording of @thekevintrudeau's own Reels tab
with the view counts visible - 1.8M, 165K, 106K, 98.9K - and said our hooks were
"basically garbage comparing it to kts". He was right, and the gap was not only
in the words. Put our frame next to his and three things are wrong with ours:

  1. FIFTY-EIGHT PERCENT OF OUR FRAME IS BLACK. The old letterbox put a 4:3 crop
     at y=555..1365 on a 1920 canvas. Every one of his fills the whole frame. We
     were paying for a billboard and using half of it.
  2. OUR HOOK IS A SERIF IN WHITE BOXES. Georgia Bold, black on white, reads as a
     book jacket. His is a heavy geometric sans, ALL CAPS, straight on the video.
  3. OUR HOOK NEVER LEAVES. It sat there for all 126 seconds. His is gone in ~3
     and the spoken captions take the same spot.

WHAT WAS COPIED, AND FROM WHAT EVIDENCE. Every number below was measured off the
recording he sent, not guessed:
  - Full bleed 9:16. No bars anywhere in his feed.
  - Type sits at ~58-60% of frame height, over the chest, never the bottom edge.
  - White by default, ONE line in yellow. He uses yellow for the payoff line
    ("BEER IS MORE" white / "HYDRATING THAN WATER" yellow, 1.8M views).
  - Heavy drop shadow, no cartoon stroke.
  - Spoken captions are 1-3 words, not a subtitle line. "THE ALPS". "WAITRESS".

FONT. Montserrat Black, fetched to bin/. Do NOT swap in a variable-weight file -
freetype renders the default instance, which is Regular, and the clip ships thin.
That is the same trap Helvetica Neue set in August. Arial Black is the fallback.

    python3 kt_render.py debt_trap                     # plan, renders nothing
    python3 kt_render.py debt_trap --apply
    python3 kt_render.py debt_trap --apply --only WE-OWN-THAT-PERSON
    python3 kt_render.py --all --apply                 # every series
"""
import json
import re
import os
import subprocess
import sys

import kt_burn as burn

HOME = os.path.expanduser("~/Kamay")
SERIES = os.path.join(HOME, "kt_series.json")
SRC_DIR = os.path.join(HOME, "Kamay Content/1_RAW/KT_SOURCE")
TRANSCRIPTS = os.path.join(HOME, "transcripts")
OUT_ROOT = os.path.join(HOME, "POST_TODAY")
FFMPEG = os.environ.get("WF_FFMPEG", os.path.join(HOME, "bin/ffmpeg"))
# Set KT_OUT to render somewhere else - used to review a new style without
# overwriting clips the cloud already has scheduled.
OUT_DIR = os.environ.get("KT_OUT")

FONT = os.path.join(HOME, "bin/mont_black.ttf")
if not os.path.exists(FONT):                    # never silently ship a thin font
    FONT = "/System/Library/Fonts/Supplemental/Arial Black.ttf"

W, H = 1080, 1920

# --- the type, measured off his feed -----------------------------------------
YELLOW = "#FFE500"
HOOK_SECS = 4.5          # 16 Sept 2026, Kamay: hooks "fade away too fast, an average viewer
                         # cannot keep up". 3.0s left ~2.7s at full opacity - not enough to
                         # read a two-line hook while watching a face. Applies to KT, Yaren, VSC.
FADE_OUT = 0.9           # every clip fades out, picture and sound
HOOK_Y1, HOOK_Y2 = 1000, 1116
CAP_Y = 1050             # captions sit here for the whole clip
HOOK_BOTTOM = 930        # the hook's LAST line ends here, clear of CAP_Y
CAP_SIZE = 72
CAP_MAX = 30             # 30 Sept 2026: was 20, which is about three of Kevin's
                         # words, so the scorer had to break every three words and it
                         # broke inside phrases - "but they didn't | fold", "revamp our
                         # business | model". Width was beating grammar every time. The
                         # text is sized in pixels against the safe zone, so a longer
                         # caption sets smaller rather than overflowing.
                         # a CEILING, not a target. His own body captions run
                         # 8-15 chars ("THE ALPS", "WITH THIS BROWN") but they
                         # break on MEANING. At 15 the scorer could not fit
                         # "burns that all off" and had to break mid-phrase, so
                         # the ceiling is 20 and nothing rewards filling it.
SHADOW = ":shadowx=0:shadowy=7:shadowcolor=black@0.80:borderw=3:bordercolor=black@0.45"
WHITE = "white"           # the base colour of hooks and captions
UPPER = True              # his format is ALL CAPS


# --- A MEMBER'S OWN STYLE, 2 Oct 2026 -----------------------------------------
# Kamay: every member must have "full access and control over it on changing
# styles, details, ways, cinema edits, colors, hooks, captions". So every
# number above can be overridden by one file, style.json, that the member's
# Claude writes from my_brand/style.json. No file - KT, Awakened Rise and VSC -
# means every default above, byte for byte: nothing changes for them.
SHADOWS = {
    "heavy": SHADOW,
    "soft": ":shadowx=0:shadowy=4:shadowcolor=black@0.55:borderw=0",
    "outline": ":shadowx=0:shadowy=0:borderw=6:bordercolor=black@0.90",
    "none": "",
}


def _style():
    p = os.environ.get("KT_STYLE") or os.path.join(HOME, "style.json")
    if not os.path.exists(p):
        return {}
    try:
        return json.load(open(p))
    except Exception as e:                # a broken file is loud, never silent
        sys.exit(f"style.json is not valid JSON ({e}) - fix my_brand/style.json")


STYLE = _style()
if STYLE:
    YELLOW = STYLE.get("accent_color", YELLOW)
    WHITE = STYLE.get("text_color", WHITE)
    HOOK_SECS = float(STYLE.get("hook_seconds", HOOK_SECS))
    CAP_SIZE = int(STYLE.get("caption_size", CAP_SIZE))
    CAP_Y = int(STYLE.get("caption_y", CAP_Y))
    HOOK_BOTTOM = int(STYLE.get("hook_bottom", HOOK_BOTTOM))
    UPPER = bool(STYLE.get("uppercase", UPPER))
    SHADOW = SHADOWS.get(STYLE.get("shadow", "heavy"), SHADOW)
    if STYLE.get("font_file"):
        _ff = STYLE["font_file"]
        if not os.path.isabs(_ff):
            _ff = os.path.join(os.environ.get("GITHUB_WORKSPACE", os.getcwd()), _ff)
        if not os.path.exists(_ff):
            sys.exit(f"style.json font_file not found: {STYLE['font_file']}")
        FONT = _ff
HOOK_START = float(STYLE.get("hook_size", 92))
ACCENT_CAPTIONS = bool(STYLE.get("accent_captions", True))

# --- THE CINEMA LOOK, 1 Nov 2026 ------------------------------------------------------
# Kamay, comparing us with kevintrudeau_insights and kevins_apprentice (220K-401K views):
# "they feel much more exclusive, professional... ours feels AI, superficial, no soul." He
# picked look B of four rendered from the same 4K clip (work/style_preview): the picture
# graded like film, the hook a quiet serif label with no box, captions small and calm in
# sentence case low in the frame. KT_LOOK=cinema (repo variable) or "look": "cinema" in
# style.json turns it on; anything else is the classic look, byte for byte.
LOOK = (os.environ.get("KT_LOOK") or STYLE.get("look") or "classic").lower()
CINEMA = LOOK == "cinema"
WORD = LOOK == "word"           # look E, 3 Nov 2026 - see word_ass()
_ASSETS = os.path.join(HOME, "bin")
CINEMA_SERIF = os.path.join(_ASSETS, "cinema_serif_semibold.ttf")
CINEMA_SANS = os.path.join(_ASSETS, "cinema_sans_medium.ttf")
CINEMA_GRADE = ("eq=contrast=1.07:saturation=0.88:brightness=-0.015,"
                "colorbalance=rs=0.03:gs=0.0:bs=-0.04,vignette=PI/5,noise=alls=3:allf=t")
# BLACK AND WHITE for Kevin's 2009-2012 shows (Kamay, 30 Dec 2026). Set per clip by factory/vault.py in his own two
# factories, never by a setting: deep contrast, soft vignette. No film grain: it made files 4x bigger (93 MB a minute). Captions and hook keep their colours.
BW = "hue=s=0,eq=contrast=1.14:gamma=1.12:brightness=-0.02,vignette=PI/6" if os.environ.get("KT_BW") == "1" else ""
if BW:
    CINEMA_GRADE = "null"      # its warm tint would colour the black and white
CINEMA_LABEL_Y = 250          # the label sits high, over the background, never on the mouth
CINEMA_CAP_Y = 1500           # captions in the lower third, clear of the face
CINEMA_CAP_SIZE = 64            # 2 Dec 2026: 50 read as a whisper on a phone (Kamay: YouTube hook/words too weak)


def cinema_label(lines, path, upper=True, size=66):
    """The hook as a quiet label: serif capitals, white, a soft shadow, no box. A
    transparent PNG so it composites exactly where the old card did (and covers use it).
    Look "word" (3 Nov 2026) keeps the hook as written, bigger: upper=False, size=88."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    text = [(l.strip().upper() if upper else l.strip()) for l in lines if l.strip()][:3]
    fo = ImageFont.truetype(CINEMA_SERIF, size)
    while size > 40 and max(fo.getlength(t) for t in text) > W - 160:
        size -= 2
        fo = ImageFont.truetype(CINEMA_SERIF, size)
    step = int(size * 1.28)
    pad = 0 if upper else 50                 # room for the glow below
    hgt = step * len(text) + 40 + 2 * pad
    img = Image.new("RGBA", (W, hgt), (0, 0, 0, 0))
    sh = Image.new("RGBA", (W, hgt), (0, 0, 0, 0))
    ds, d = ImageDraw.Draw(sh), ImageDraw.Draw(img)
    if not upper:
        # A SOFT DARK GLOW BEHIND THE WORDS (3 Nov 2026). The first factory clip in look E put the
        # hook over Kevin's pale blue shirt: white serif on white-ish cloth, hard to read. No box
        # (the slam card "scares me"); a blurred shadow wide enough to carry the line anywhere.
        tw = max(fo.getlength(t) for t in text)
        ds.rounded_rectangle(((W - tw) / 2 - 40, pad + 10, (W + tw) / 2 + 40, pad + 30 + step * len(text)),
                             radius=60, fill=(0, 0, 0, 135))
    for i, t in enumerate(text):
        x = (W - fo.getlength(t)) / 2
        ds.text((x, pad + 20 + i * step + 3), t, font=fo, fill=(0, 0, 0, 170))
        d.text((x, pad + 20 + i * step), t, font=fo, fill=(255, 255, 255, 255))
    sh = sh.filter(ImageFilter.GaussianBlur(6 if upper else 42))
    out = Image.alpha_composite(sh, img)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    out.save(path)
    return path, W, hgt


def box_label(lines, path):
    """THE YOUTUBE HOOK IN BOXES (2 Dec 2026, Kamay: "for youtube clips we need a far more strong hook,
    it is very weak"). The full-screen YouTube copy drew the hook as thin white serif capitals over
    Kevin's shirt, gone after the hook seconds. Now the winners' headline (white rounded boxes, bold
    black serif, as written) sized for a full-screen phone: 74px down to 48px inside W-160.
    CINEMA_BOX=off brings the old serif label back."""
    from PIL import Image, ImageDraw, ImageFont
    font = os.path.join(_ASSETS, "proven_serif_bold.ttf")
    if not os.path.exists(font):
        font = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "factory", "assets", "proven_serif_bold.ttf")
    if not os.path.exists(font):
        print("      WARNING: proven_serif_bold.ttf missing - YouTube hook falls back to the serif label")
        return cinema_label(lines, path)
    text = [l.strip() for l in lines if l.strip()][:3]
    if len(text) == 1 and len(text[0]) > 22 and " " in text[0]:
        ws_ = text[0].split()
        k_ = min(range(1, len(ws_)), key=lambda i: abs(len(" ".join(ws_[:i])) - len(" ".join(ws_[i:]))))
        text = [" ".join(ws_[:k_]), " ".join(ws_[k_:])]
    size = 74
    f = ImageFont.truetype(font, size)
    while size > 48 and max(f.getlength(t) for t in text) > W - 160:
        size -= 2
        f = ImageFont.truetype(font, size)
    padx, pady = 28, 14
    asc, desc = f.getmetrics()
    box_h = asc + desc + 2 * pady
    step = box_h - 8
    hgt = step * (len(text) - 1) + box_h + 8
    img = Image.new("RGBA", (W, hgt), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, t in enumerate(text):
        wt = f.getlength(t); x = (W - wt) / 2
        d.rounded_rectangle((x - padx, i * step, x + wt + padx, i * step + box_h), radius=20, fill=(255, 255, 255, 255))
    for i, t in enumerate(text):
        d.text(((W - f.getlength(t)) / 2, i * step + pady), t, font=f, fill=(12, 12, 12, 255))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)
    return path, W, hgt


def cinema_label_y(src, t_in, label_h):
    """Where the serif label sits so it never crosses his face (2 Nov 2026). The first real
    cinema clip (AR 'Say cancel, cancel') was a tight close-up: his head filled the top of the
    frame and the label at 250 ran across his forehead. High over the background when that is
    clear of his face, else above his hair, else under his chin, else the spot covering the
    least of eyes-to-mouth."""
    band = face_band(src, t_in)
    if not band:
        return CINEMA_LABEL_Y
    top, bot = band
    core_t, core_b = top + (bot - top) * 0.22, top + (bot - top) * 0.78
    brow = top + (bot - top) * 0.32          # face_band pads hair at 0.55 of 1.73 face heights
    lo, hi = 90, CINEMA_CAP_Y - 40 - label_h
    # over his hair is fine (WB, 2 Nov: reads well); over forehead skin or eyes is not
    if CINEMA_LABEL_Y + label_h - 20 <= brow or CINEMA_LABEL_Y >= bot:
        return CINEMA_LABEL_Y
    if top - label_h - 10 >= lo:
        return int(top - label_h - 10)
    if bot + 20 <= hi:
        return int(bot + 20)
    best, worst = CINEMA_LABEL_Y, None
    for y in range(lo, max(lo + 1, hi), 10):
        y2 = y + label_h
        core = max(0, min(y2, core_b) - max(y, core_t))
        cost = core * 3 + max(0, min(y2, bot) - max(y, top)) - core
        if worst is None or cost < worst:
            best, worst = y, cost
    return best


def cinema_caption_chain(ps, y=CINEMA_CAP_Y):
    """Spoken bursts, same timing as ever, set small and calm: sentence case, one colour."""
    f = font_arg(CINEMA_SANS)
    out = []
    for a, b, text in ps:
        out.append(
            f"drawtext=fontfile={f}:text='{esc(text)}':fontsize={CINEMA_CAP_SIZE}"
            f":fontcolor=white:shadowx=0:shadowy=3:shadowcolor=black@0.65:borderw=0"
            f":x=(w-tw)/2:y={y}:enable='gte(t,{a:.2f})*lt(t,{b:.2f})'")
    return out


def cinema_label_draw(hook, y=CINEMA_LABEL_Y, upper=True, size=60):
    """The YouTube cut keeps its label for the whole video (a cover from any frame)."""
    f = font_arg(CINEMA_SERIF)
    lines = [(l.strip().upper() if upper else l.strip()) for l in hook if l.strip()][:3]
    return [f"drawtext=fontfile={f}:text='{esc(l)}':fontsize={size}:fontcolor=white"
            f":shadowx=0:shadowy=3:shadowcolor=black@0.6:x=(w-tw)/2:y={y + i * 78}"
            for i, l in enumerate(lines)]



# --- LOOK "archive", 11 Nov 2026 -----------------------------------------------------------
# Kamay, showing instagram.com/trudeau_files: "the way his clips are placed in the space of the
# phone ... comfortable to watch and very calling." Measured there and prototyped twice
# (factory/frame_preview.py, factory/ARCHIVE_LOOK.md); he picked this one:
#   - the picture is a 9:8 window in the MIDDLE of the phone (y 480-1440). From a 16:9 source
#     that shows 63% of the width and a 1080p picture is scaled DOWN, never up x1.78.
#   - the hook is a HEADLINE above the picture for the whole clip: ivory serif, as written,
#     the last line italic in aged gold.
#   - captions are calm sentence pieces INSIDE the picture "where the tie was", a soft shade
#     behind them so ivory reads on a white shirt.
#   - one small line under the picture ("Kevin Trudeau - Your Wish Is Your Command"): the book,
#     every clip, spaced repetition. It is burned into a file that goes to every platform, so
#     it may only say what is true on all of them - never "link below" (TikTok has no link).
#   - the bottom quarter stays plain: the platform's own name, caption and buttons sit there.
# KT_LOOK=archive, or a share of the plans through LOOK_TEST. Any other look: nothing here runs.
ARCHIVE = LOOK == "archive"
ARCH_SERIF = os.path.join(_ASSETS, "cinema_archive_serif.ttf")           # Cormorant Garamond 600
ARCH_SERIF_I = os.path.join(_ASSETS, "cinema_archive_serif_italic.ttf")
ARCH_SANS = os.path.join(_ASSETS, "cinema_archive_sans.ttf")             # Montserrat 600
# THE WHOLE WIDE PICTURE (13 Nov 2026). Kamay, with screenshots from his own feed: the Jordan
# view is "the ideal view, you want to see what is in the back of kt, ywiyc book"; the tight
# crop is "too close, uncomfortable"; and where the wide picture sat in the old 960-tall window
# the headline and the small line floated far from it ("why is there a separation"). So the
# window IS the 16:9 picture now, the headline sits right on top of it and the line right
# under it - one compact block in the middle of the phone, like kevintrudeau_insights in the feed.
ARCH_PIC_H = 608
ARCH_PIC_Y = (1920 - ARCH_PIC_H) // 2
# THE PROVEN STANDARD (27 Nov 2026, KT_HEAD=box). Measured 25 Nov on TikTok: the two Kevin accounts
# that win (kevintrudeau_student median 36,500 a clip, best 1.6M; trudeaumanifesting 25,250; ours
# ~300) all use one frame: his whole wide picture on PURE black, one plain sentence above it in
# white boxes with bold black serif letters, small capital captions on his chest three words at a
# time with the word he is saying in yellow. No grain, no grade, no gold. Kamay, 25 Nov: "find a
# way that is already working ... without changing what's working"; 27 Nov: "you decide". Our
# picture, window, cover and sound stay exactly as they were; only the dress changes.
PROVEN = ARCHIVE and os.environ.get("KT_HEAD", "") == "box"
ARCH_BOX_FONT = os.path.join(_ASSETS, "proven_serif_bold.ttf")           # Source Serif 4 Bold (OFL)
ARCH_CANVAS = "black" if PROVEN else "0x0D0D0F"
ARCH_IVORY, ARCH_GOLD = (243, 236, 221), (185, 151, 91)
ARCH_GRADE = "null" if PROVEN else "eq=contrast=1.06:saturation=0.9:brightness=-0.01,colorbalance=rs=0.025:bs=-0.035"
if BW:
    ARCH_GRADE = BW
ARCH_NOISE = "null" if PROVEN else "noise=alls=5:allf=t"
ARCH_TAIL = f"pad={W}:{H}:0:(oh-ih)/2:color={ARCH_CANVAS},{ARCH_NOISE},setsar=1,fps=30"
ARCH_SAFE_W = 850             # a tall phone crops ~10% off each side of a Short
ARCH_CAP_SIZE = 50
# NOTHING UNDER THE PICTURE (13 Nov 2026, Kamay on the standard clip: "delete the bottom words,
# the kt ywiyc words, I want nothing there"). A brand that wants a line sets the repo variable
# KT_ARCHIVE_LINE (WB: "KEVIN TRUDEAU  ·  WORLD'S BEST ORGANICS") or style.json "archive_line".
ARCH_LINE = os.environ.get("KT_ARCHIVE_LINE") or STYLE.get("archive_line") or ""
if ARCH_LINE.strip().lower() in ("none", "off", "-"):
    ARCH_LINE = ""
# PLAY CAPTIONS (13 Nov 2026): the Episode clips' way of writing, in every standard clip.
ARCH_PLAY = os.environ.get("KT_CAPS", "play") != "calm"
if ARCHIVE:
    CAP_MAX = 26              # one calm line that fits the safe width at 50 px


def _shot_expr(vals, shots, off=0.0):
    """One value per camera shot as an ffmpeg expression of t (see _x_expr). off = seconds
    the render starts after the clip the shots were measured on (the YouTube window)."""
    expr = str(vals[-1])
    for sh, v in zip(reversed(shots[:-1]), reversed(vals[:-1])):
        if sh["end"] - off > 0:
            expr = f"if(lt(t\\,{sh['end'] - off:.2f})\\,{v}\\,{expr})"
    return expr


def archive_plan(src, t_in, cx, shots=None, off=0.0):
    """Where the 9:8 window sits on the source, shot by shot, and where the captions go.

    One window SIZE for the clip (ffmpeg cannot resize a crop mid-stream): his face about a
    third of the picture's height on the clip's usual shot, never scaled up more than x1.35.
    Its POSITION follows every camera: centred on his face, his face 42% from the top."""
    sw, sh = source_size(src)
    faces = [(max(0.1, s["end"] - s.get("start", 0.0)), s["cx"], s.get("cy") or 0.40,
              (s.get("fw") or 0.0) * sw * 1.28) for s in (shots or [])]
    faces = [f for f in faces if f[3] > 0]
    tracked = bool(faces) and len(faces) == len(shots or [])
    if not tracked:                       # a fixed crop (or a re-aimed one): measure the opening
        band = face_band(src, t_in)
        fh = (band[1] - band[0]) / 1.73 / H * sh if band else 0.30 * sh
        cy = (band[0] / H * sh + 1.05 * fh) / sh if band else 0.40
        faces = [(1.0, cx, cy, fh)]
    order, acc = sorted(faces, key=lambda f: f[3]), 0.0
    fmed = order[-1][3]
    for f in order:
        acc += f[0]
        if acc >= sum(x[0] for x in faces) / 2:
            fmed = f[3]
            break
    ch = sh // 2 * 2                      # the whole picture, every shot (13 Nov 2026)
    cw = min(sw, int(ch * W / ARCH_PIC_H) // 2 * 2)
    xs = [max(0, (sw - cw) // 2) for f in faces]
    ys = [0 for f in faces]
    k = ARCH_PIC_H / ch
    chins = [ARCH_PIC_Y + (f[2] * sh + f[3] / 2 - y) * k for f, y in zip(faces, ys)]
    mid = min(range(len(faces)), key=lambda i: abs(faces[i][3] - fmed))
    long_ = [c for f, c in zip(faces, chins) if f[0] >= 2.0] or chins
    cap_y = max(chins[mid] + 0.45 * fmed * k, max(long_) + 50, ARCH_PIC_Y + int(ARCH_PIC_H * 0.62))
    cap_y = int(min(cap_y, ARCH_PIC_Y + ARCH_PIC_H - 70))
    if tracked and len(faces) > 1:
        xe, ye = _shot_expr(xs, shots, off), _shot_expr(ys, shots, off)
    else:
        xe, ye = xs[0], ys[0]
    geo = (f"crop={cw}:{ch}:{xe}:{ye},scale={W}:{ARCH_PIC_H}:flags=lanczos,{ARCH_GRADE},"
           + ARCH_TAIL)
    ends = [s["end"] for s in shots] if tracked else [1e9]

    def crop_at(t):                       # what the window shows at t, as fractions of the width
        i = next((j for j, e in enumerate(ends) if t < e), len(ends) - 1)
        return xs[i] / sw, (xs[i] + cw) / sw
    _f = faces[mid]                       # his face on the 1080x1920 canvas: centre x, centre y, height
    face = (W * (_f[1] * sw - xs[min(mid, len(xs) - 1)]) / cw, ARCH_PIC_Y + (_f[2] * sh - ys[min(mid, len(ys) - 1)]) * k, _f[3] * k)
    return {"geo": geo, "cap_y": cap_y, "crop_at": crop_at, "scale": k, "window": (cw, ch), "face": face}


def archive_fit(geo, spans):
    """Kevin's own on-screen words are never sliced (kt_textsafe): for those seconds the whole
    wide picture sits in the window, same grade, same canvas."""
    if not spans:
        return geo
    en = "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in spans)
    return (f"split=2[tsc][tsw];[tsc]{geo}[tscc];[tsw]scale={W}:-2,{ARCH_GRADE},{ARCH_TAIL}[tsww];"
            f"[tscc][tsww]overlay=0:0:enable='{en}'")


def archive_overlay(lines, path, cap_y, line=None):
    """Everything that does not move, as one transparent 1080x1920 PNG: the headline, the two
    gold hairlines, the small line under the picture, the shade behind the captions."""
    from PIL import Image, ImageDraw, ImageFont
    line = ARCH_LINE if line is None else line
    text = [l.strip() for l in lines if l.strip()][:3]
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    top_, bot_ = ARCH_PIC_Y, ARCH_PIC_Y + ARCH_PIC_H
    if PROVEN and text:                       # the winners' headline: white boxes, bold black serif
        fpath = ARCH_BOX_FONT if os.path.exists(ARCH_BOX_FONT) else ARCH_SERIF
        if fpath != ARCH_BOX_FONT:              # 27 Nov: the first cloud test drew the thin serif and said nothing
            print(f"      WARNING: {ARCH_BOX_FONT} is missing - the headline is NOT in the bold font")
        if len(text) == 1 and len(text[0]) > 24:
            ws_ = text[0].split()
            k_ = min(range(1, len(ws_)), key=lambda i: abs(len(" ".join(ws_[:i])) - len(" ".join(ws_[i:]))))
            text = [" ".join(ws_[:k_]), " ".join(ws_[k_:])]
        size = 62
        f = ImageFont.truetype(fpath, size)
        while size > 40 and max(f.getlength(t) for t in text) > ARCH_SAFE_W:
            size -= 2
            f = ImageFont.truetype(fpath, size)
        padx, pady = 24, 12
        asc, desc = f.getmetrics()
        box_h = asc + desc + 2 * pady
        step = box_h - 8                        # the boxes touch, as TikTok's own text boxes do
        y0 = top_ - 34 - (step * (len(text) - 1) + box_h)
        for i, t in enumerate(text):
            wt = f.getlength(t)
            x = (W - wt) / 2
            d.rounded_rectangle((x - padx, y0 + i * step, x + wt + padx, y0 + i * step + box_h),
                                radius=18, fill=(255, 255, 255, 255))
        for i, t in enumerate(text):
            d.text(((W - f.getlength(t)) / 2, y0 + i * step + pady), t, font=f, fill=(12, 12, 12, 255))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        img.save(path)
        return path, W, H
    for yy in range(max(top_, cap_y - 90), min(bot_, cap_y + 90)):
        k = 1 - abs(yy - cap_y) / 90
        d.line((0, yy, W, yy), fill=(8, 8, 10, int(118 * k * k * (3 - 2 * k))))
    if text:
        size = 84 if len(text) < 3 else 72
        def fonts(sz):
            return [ImageFont.truetype(ARCH_SERIF_I if (i == len(text) - 1 and len(text) > 1) else ARCH_SERIF, sz)
                    for i in range(len(text))]
        fs = fonts(size)
        while size > 46 and max(f.getlength(t) for f, t in zip(fs, text)) > ARCH_SAFE_W:
            size -= 2
            fs = fonts(size)
        step = int(size * 1.08)
        y0 = top_ - 34 - step * len(text)
        for i, (f, t) in enumerate(zip(fs, text)):
            gold = i == len(text) - 1 and len(text) > 1
            d.text(((W - f.getlength(t)) / 2, y0 + i * step), t, font=f,
                   fill=(ARCH_GOLD if gold else ARCH_IVORY) + (255,))
    for yy in (top_ - 1, bot_):
        d.line((0, yy, W, yy), fill=ARCH_GOLD + (120,), width=2)
    if line:
        size, track = 22, 5.0
        fo = ImageFont.truetype(ARCH_SANS, size)
        wid = lambda: sum(fo.getlength(c) for c in line) + track * (len(line) - 1)
        while wid() > ARCH_SAFE_W and track > 1:
            track -= 0.5
        while wid() > ARCH_SAFE_W and size > 13:
            size -= 1
            fo = ImageFont.truetype(ARCH_SANS, size)
        x = (W - wid()) / 2
        for c in line:
            d.text((x, bot_ + 30), c, font=fo, fill=ARCH_IVORY + (150,))
            x += fo.getlength(c) + track
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)
    return path, W, H


_PLAY_BIG = re.compile(r"[$%]|\d|^(million|billion|trillion|thousand|hundred|money|rich|wealth|wealthy|broke|poor|"
                       r"never|always|nothing|everything|secret|free|power|success|fail|failure|win|lose|lost|"
                       r"truth|lie|lies|rule|law|mind|dream|dreams|god|universe|energy|love|fear|death|life|"
                       r"millionaire|billionaire|debt|cash|gold|bank|banks|no|yes|stop)s?$", re.I)


PV_SIZE = 60                          # proven-look caption size (was 40 until 2 Dec 2026)


def proven_ass(words, path, arch, dur=None):
    """The winners' captions (27 Nov 2026): small capitals on his chest, two or three words at a
    time, the word he is saying in yellow. Returns (subtitles filter, [(a, b, text)] shown)."""
    groups = word_groups(words)
    end_all = dur if dur is not None else (words[-1][1] + 0.6 if words else 0.0)
    cap_y = int(arch["cap_y"])
    clean = lambda w_: re.sub(r"[{}\\]", "", w_)
    ev, shown = [], []
    for gi, g in enumerate(groups):
        a = max(0.0, words[g[0]][0] - 0.06)
        nxt = max(0.0, words[groups[gi + 1][0]][0] - 0.06) if gi + 1 < len(groups) else end_all
        g_end = min(max(words[g[-1]][1] + 0.25, a + 0.3), nxt)
        if g_end - a < 0.05:
            continue
        text = [clean(words[i][2]) for i in g]
        shown.append((a, g_end, " ".join(text)))
        for k in range(len(g)):
            st = a if k == 0 else min(g_end, max(a, words[g[k]][0] - 0.04))
            en = min(g_end, max(a, words[g[k + 1]][0] - 0.04)) if k + 1 < len(g) else g_end
            if en - st < 0.03:
                continue
            line = " ".join(("{\\c&H00E6FF&}" + t.upper() + "{\\c&HFFFFFF&}") if j == k else t.upper()
                            for j, t in enumerate(text))
            # BIGGER (2 Dec 2026, Kamay on THE-ONE-BLOCK-BLOCKING-YOUR-MONEY: "posted so bad"). At 40px the
            # words were a thin strip on his chest, unreadable on a phone. 60px, shrunk only when the group
            # would run past the 980px line (Montserrat Black capitals ~0.68 em a character).
            _n = len(" ".join(text))
            _fs = max(40, min(PV_SIZE, int(980 / (0.68 * max(_n, 1)))))
            ev.append(f"Dialogue: 0,{_ts(st)},{_ts(en)},Pv,,0,0,0,,{{\\an5\\pos({W // 2},{cap_y})\\fs{_fs}}}{line}")
    head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 2\n\n"
            "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
            "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, "
            "Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: Pv,Montserrat Black,{PV_SIZE},&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,0,0,0,0,100,100,0,0,"
            "1,4,1,5,40,40,0,1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
            "Effect, Text\n")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").write(head + "\n".join(ev) + "\n")
    print(f"      proven captions: {len(shown)} captions, the spoken word in yellow")
    return f"subtitles=filename={path}:fontsdir={_ASSETS}", shown


def play_ass(words, path, arch, src=None, t_in=0.0, t_out=None, dur=None):
    """The standard clip's captions, written the way the Episode clips are (13 Nov 2026).

    Kamay: "add the same captions way and style for this standard one ... very playful like the
    movie clips, sometimes if it is 2 words in one phrase put it on a left side of kt and on the
    right side of kt, and play around with it in a way that hypnotises and draws people to read
    and stay."

    Three ways a caption can land, chosen by what the words are:
      SPLIT  a two-word caption with room beside his face: the first word to his left, the
             second to his right as he says it;
      BIG    a caption holding a word he leans on, a number or a money / power word: that word
             large, in capitals, gold, popping in; the words around it small;
      PLAIN  everything else: small, as spoken, under his chin.
    One typeface (Montserrat Black, the only one libass is proven to find here), so the play is
    in size, place, case and colour. Returns (subtitles filter, [(a, b, text)] shown)."""
    if PROVEN:
        return proven_ass(words, path, arch, dur)
    groups = word_groups(words)
    emph = word_emphasis(words, groups, src, t_in, t_out) if src else set()
    end_all = dur if dur is not None else (words[-1][1] + 0.6 if words else 0.0)
    fx, fy, fh = arch.get("face") or (W / 2, ARCH_PIC_Y + ARCH_PIC_H * 0.4, ARCH_PIC_H * 0.34)
    cap_y = int(arch["cap_y"])
    half = fh * 0.50                                            # half his head's width, with air
    lz = (40, max(40, fx - half))                               # room to his left, room to his right
    rz = (min(W - 40, fx + half), W - 40)
    side_y = int(min(max(fy + fh * 0.05, ARCH_PIC_Y + 70), ARCH_PIC_Y + ARCH_PIC_H - 110))
    gold = "&H005B97B9&"                                        # ARCH_GOLD as ASS BGR
    LEAD = 0.10
    clean = lambda w_: re.sub(r"[{}\\]", "", w_)
    core = lambda w_: re.sub(r"[^A-Za-z0-9$%']", "", w_)
    starts = [max(0.0, words[g[0]][0] - LEAD) for g in groups]
    ev, shown, n_split, last_split = [], [], 0, -9

    def fit(word, room, top):
        return int(max(0, min(top, room / (0.66 * max(3, len(word))))))

    for k, g in enumerate(groups):
        nxt = starts[k + 1] if k + 1 < len(groups) else None
        g_end = nxt if nxt is not None and nxt - words[g[-1]][1] < 1.5 else min(words[g[-1]][1] + 0.4, end_all)
        a = starts[k]
        if g_end <= a:
            continue
        text = [clean(words[j][2]) for j in g]
        shown.append((round(a, 3), round(g_end, 3), " ".join(text)))
        bigs = [i for i, j in enumerate(g) if j in emph or _PLAY_BIG.search(core(words[j][2]))]
        fad = "\\fad(70,0)"
        if len(g) == 2 and k - last_split > 1:
            s1, s2 = fit(text[0], lz[1] - lz[0], 92), fit(text[1], rz[1] - rz[0], 92)
            if min(s1, s2) >= 44:                                # SPLIT: left of him, then right of him
                n_split += 1
                last_split = k
                b2 = max(a + 0.04, words[g[1]][0] - 0.05)
                for i, (t0, xz, sz) in enumerate(((a, lz, s1), (b2, rz, s2))):
                    col = "\\c" + gold if i in bigs else ""
                    ev.append(f"Dialogue: 0,{_ts(t0)},{_ts(g_end)},Play,,0,0,0,,{{\\an5\\pos({int((xz[0] + xz[1]) / 2)},{side_y})"
                              f"\\fs{sz}{col}{fad}}}{text[i].upper()}")
                continue
        if bigs:                                                 # BIG: the word he leans on
            b_ = bigs[-1]
            room = W - 120
            small = 54
            big_sz = fit(text[b_], room * (1.0 if len(g) == 1 else 0.62), 124)
            # EVERY WORD LANDS WHEN HE SAYS IT (14 Nov 2026). Kamay on the first playful clips:
            # "when a big word comes its not accurate, it feels off". Measured on the posted clip:
            # captions start within 0.01 s of his voice, but the gold word was already on screen
            # from the caption's first frame, up to a second before he said it. Now a word after
            # the first is invisible (its room kept) until its own sound.
            parts = []
            for i, t_ in enumerate(text):
                t0 = int(max(0, (words[g[i]][0] - 0.04 - a)) * 1000)
                hide = f"\\alpha&HFF&\\t({t0},{t0 + 1},\\alpha&H00&)" if i and t0 > 60 else ""
                if i == b_:
                    parts.append(f"{{\\fs{big_sz}\\c{gold}{hide}\\fscx118\\fscy118\\t({t0},{t0 + 140},\\fscx100\\fscy100)}}{t_.upper()}{{\\r\\fs{small}}}")
                else:
                    parts.append((f"{{{hide}}}{t_}{{\\r\\fs{small}}}") if hide else t_)
            ev.append(f"Dialogue: 0,{_ts(a)},{_ts(g_end)},Play,,0,0,0,,{{\\an5\\pos({W // 2},{cap_y})\\fs{small}{fad}}}" + " ".join(parts))
            continue
        # PLAIN, BUILT WORD BY WORD (14 Nov 2026, the caption-style study in factory/VIRALITY.md).
        # The one style every 2026 source agrees on is the caption that moves WITH the voice: the
        # line is there to be read ahead, but each word only turns full when he says it (the
        # words still to come wait at 45%). Kamay's own rule says the same thing: a word must
        # land on the exact second he says it. One colour, no jump, no box.
        if len(g) > 1 and os.environ.get("KT_PLAY_BUILD", "1") != "0":
            parts = []
            for i, t_ in enumerate(text):
                t0 = int(max(0, (words[g[i]][0] - 0.04 - a)) * 1000)
                parts.append(f"{{\\alpha&H8C&\\t({t0},{t0 + 60},\\alpha&H00&)}}{t_}" if i and t0 > 60 else t_)
            ev.append(f"Dialogue: 0,{_ts(a)},{_ts(g_end)},Play,,0,0,0,,{{\\an5\\pos({W // 2},{cap_y})\\fs62{fad}}}" + " ".join(parts))
            continue
        ev.append(f"Dialogue: 0,{_ts(a)},{_ts(g_end)},Play,,0,0,0,,{{\\an5\\pos({W // 2},{cap_y})\\fs62{fad}}}" + " ".join(text))
    head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 2\n\n"
            "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
            "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, "
            "Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            "Style: Play,Montserrat Black,52,&H00DDECF3,&H00DDECF3,&H00000000,&H96000000,0,0,0,0,100,100,0,0,"
            "1,4,2,5,40,40,0,1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
            "Effect, Text\n")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").write(head + "\n".join(ev) + "\n")
    print(f"      play captions: {len(shown)} captions, {n_split} beside his face, "
          f"{sum(1 for e in ev if 'fscx118' in e)} big")
    return f"subtitles=filename={path}:fontsdir={_ASSETS}", shown


def archive_caption_chain(ps, y):
    """Sentence pieces on his tie: ivory, a thin soft border, one colour."""
    f = font_arg(ARCH_SANS)
    return [f"drawtext=fontfile={f}:text='{esc(text)}':fontsize={ARCH_CAP_SIZE}"
            f":fontcolor=0xF3ECDD:shadowx=0:shadowy=3:shadowcolor=black@0.85"
            f":borderw=3:bordercolor=black@0.55"
            f":x=(w-tw)/2:y={y}-th/2:enable='gte(t,{a:.2f})*lt(t,{b:.2f})'"
            for a, b, text in ps]


# --- LOOK "word" (E), 3 Nov 2026 ---------------------------------------------------------
# Kamay chose it from five samples rendered on one Kevin moment (work/style_preview_nov3):
# the hook a bigger serif line in his own words, fading out like the cinema label - "the
# slam ... scares me" ruled out a hook that jumps at you - and the captions 2-3 words at a
# time in heavy capitals, the word being said in yellow, the word he LEANS on in gold and
# bigger. It only works if every word lands on its sound (kt_align): "IT NEEEEEDS TO BE THE
# EXACCCTTTT MOMENT". Captions run from his first word; the hook never owns the opening
# (the first sample did, and the first 3 seconds had no captions at all).
WORD_GRADE = "eq=contrast=1.10:saturation=1.12,unsharp=5:5:0.5"
if BW:
    WORD_GRADE = "null"
WORD_CAP_Y = 1560
WORD_HOOK_SIZE = 88
_YEL, _GOLD = "&H003BE7FF&", "&H0042C5F5&"
_FUNC = set("the a an and or but so to of in on at for is are was were be been it it's that this these "
            "those i i'm i've you you're your he she we they them their there aren't isn't don't "
            "didn't going have has had oh just like with from by as if then than not no yes".split())


def word_groups(words):
    """Captions of 2-3 words, broken at punctuation AND where he pauses: lists of word indices.

    A pause is where a new caption belongs: he stops, the screen turns over on the word he starts
    again with. Grouping by count alone put that word mid-caption (MAYBACH, 3 Nov 2026), so the
    line he resumed with appeared before he said it and the sync check graded the wrong caption."""
    out, cur = [], []
    for i, (_a, _b, w) in enumerate(words):
        if cur and words[i][0] - words[i - 1][1] >= 0.25:
            out.append(cur); cur = []
        cur.append(i)
        if (len(cur) >= 3 or len(" ".join(words[j][2] for j in cur)) >= 16
                or w.endswith((".", ",", "?", "!", ":", ";"))):
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    return out


def word_emphasis(words, groups, src, t_in, t_out):
    """The words he LEANS on: louder than his own last and next few words, and worth leaning on
    (no 'the', no 'going'). At most one a caption, so gold still means something."""
    try:
        import numpy as np
        import vsc_v2_time
        db = vsc_v2_time.envelope(src, t_in, t_out)
        hop = vsc_v2_time.HOP
    except Exception:
        return set()
    def loud(a, b):
        seg = db[int(a / hop):max(int(b / hop), int(a / hop) + 1)]
        return float(np.max(seg)) if len(seg) else -90.0
    L = [loud(a, b) for a, b, _ in words]
    pick = set()
    for g in groups:
        best, gain = None, 0.0
        for i in g:
            key = re.sub(r"[^a-z0-9']", "", words[i][2].lower())
            if key in _FUNC or (len(key) < 3 and not key.isdigit()):
                continue
            nb = [L[j] for j in range(max(0, i - 6), min(len(words), i + 7)) if j != i]
            if not nb:
                continue
            g_ = L[i] - float(np.median(nb)) + (1.5 if re.search(r"[\d$%]", words[i][2]) else 0.0)
            if g_ >= 2.0 and g_ > gain:
                best, gain = i, g_
        if best is not None:
            pick.add(best)
    return pick


def _ts(t):
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def word_ass(words, path, src=None, t_in=0.0, t_out=None, dur=None):
    """Write the ASS captions for look "word"; return (subtitles filter, [(a, b, text)] shown)."""
    groups = word_groups(words)
    emph = word_emphasis(words, groups, src, t_in, t_out) if src else set()
    end_all = dur if dur is not None else (words[-1][1] + 0.6 if words else 0.0)
    ev, shown, lit = [], [], []
    # A HAIR AHEAD OF THE VOICE (3 Nov 2026, Kamay: "find out the way metas captions maker and other
    # well known apps do the captions"). YouTube's own word timings sit ~0.1s before each word is
    # said (MERLOT Reserve, arXiv 2201.02639), and text seen just before speech is heard more
    # clearly (Sohoglu et al.): the eye has to land before the ear. Exact alignment puts each word
    # ON its sound; the caption turns over LEAD before it and the lit word moves LEAD_LIT before,
    # so the eye arrives as he says it. kt_sync_check has always graded with a 0.1s lead-in.
    LEAD, LEAD_LIT = 0.10, 0.05
    starts = [max(0.0, words[g[0]][0] - LEAD) for g in groups]
    for k, g in enumerate(groups):
        nxt = starts[k + 1] if k + 1 < len(groups) else None
        # no blink between captions: a short gap is closed by holding the last one (Netflix: gaps
        # are 2 frames or half a second and more - closed by extending the previous caption)
        # held through a pause of up to 1.5s like every caption we burn (phrases_from_words): WB's
        # first look E day lost clips to "UNCAPTIONED SPEECH" in 1.2-1.5s pauses cleared at 1.0s
        g_end = nxt if nxt is not None and nxt - words[g[-1]][1] < 1.5 else min(words[g[-1]][1] + 0.4, end_all)
        shown.append((round(starts[k], 3), round(g_end, 3), " ".join(words[j][2] for j in g)))
        for gi, j in enumerate(g):
            a = starts[k] if gi == 0 else max(starts[k], words[j][0] - LEAD_LIT)
            b = max(starts[k], words[g[gi + 1]][0] - LEAD_LIT) if gi + 1 < len(g) else g_end
            if b <= a:
                continue
            parts = []
            for jj in g:
                w = re.sub(r"[{}\\]", "", words[jj][2]).upper()
                if jj == j and jj in emph:
                    parts.append(r"{\c" + _GOLD + r"\fscx135\fscy135\t(0,150,\fscx118\fscy118)}" + w + r"{\r}")
                elif jj in emph and words[jj][0] < a:
                    parts.append(r"{\c" + _GOLD + r"\fscx118\fscy118}" + w + r"{\r}")
                elif jj == j:
                    parts.append(r"{\c" + _YEL + "}" + w + r"{\r}")
                else:
                    parts.append(w)
            lit.append((a, b))
            ev.append(f"Dialogue: 0,{_ts(a)},{_ts(b)},Big,,0,0,0,,{{\\an5\\pos(540,{WORD_CAP_Y})}}" + " ".join(parts))
    head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 2\n\n"
            "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
            "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, "
            "Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            "Style: Big,Montserrat Black,84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,0,0,0,0,100,100,0,0,"
            "1,7,3,5,70,70,0,1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
            "Effect, Text\n")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").write(head + "\n".join(ev) + "\n")
    # THE CHECK THAT WOULD HAVE CAUGHT THE FIRST SAMPLE: every word is on screen, lit, from
    # the frame its sound starts (sample E's first 3 seconds had no captions at all).
    miss = sum(1 for (a, _b, _w) in words if not any(x - LEAD - 0.005 <= a < y + LEAD for x, y in lit))
    if miss:
        print(f"      word captions: {miss} of {len(words)} words not lit when said")
    return f"subtitles=filename={path}:fontsdir={_ASSETS}", shown


def _rgb(key, default):
    """A hex colour from style.json ("#0F3D2E"), else the house colour. 14 Oct 2026:
    WB Organics wanted a jungle-green hook card with a gold bar; the card colours were
    hard-coded. No key - KT, Awakened Rise, VSC - means the old colours, byte for byte."""
    h = str(STYLE.get(key) or "").lstrip("#")
    try:
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) if len(h) == 6 else default
    except ValueError:
        return default


CARD_RGB = _rgb("hook_card_color", (10, 11, 14))
CARD_BAR = _rgb("hook_bar_color", (245, 197, 66))
CARD_TEXT = _rgb("hook_text_color", (255, 255, 255))


def up(t):
    return t.upper() if UPPER else t


def esc(t):
    return burn.esc(t)


def font_arg(path):
    return path.replace("\\", "\\\\").replace(":", "\\:").replace(" ", "\\ ")


def source_size(src):
    out = subprocess.run([FFMPEG, "-i", src], capture_output=True, text=True).stderr
    for line in out.splitlines():
        if "Video:" in line:
            for tok in line.split(","):
                tok = tok.strip().split(" ")[0]
                if "x" in tok:
                    a, _, b = tok.partition("x")
                    if a.isdigit() and b.isdigit():
                        return int(a), int(b)
    raise SystemExit(f"cannot read size: {src}")


def _x_expr(sw, cw, shots):
    """A crop-x that CHANGES with the shot, as an ffmpeg expression.

    11 Sept 2026, and this is Kamay's catch. He sent a frame of clip 02 showing
    an empty patio and a stranger's arm, and said: an interview cuts between
    setups, and when their camera pulls back to the two-shot a fixed centre crop
    lands on nobody.

    He had told me this before. I looked at ONE frame, saw Kevin right of centre,
    and shipped a single crop for the whole clip. Measured after he complained:

        0.0- 8.0s  cx 0.668   face 16% of width
        8.0-16.0s  cx 0.825   face  8% of width   <- the wide two-shot
       16.0-52.8s  cx 0.621   face 17% of width

    Three setups, one crop, and cx was 0.5 for all of them. Commas are escaped
    because a bare comma ends a filter in a filtergraph.
    """
    def px(cx):
        return max(0, min(int(round(sw * cx - cw / 2)), sw - cw))
    expr = str(px(shots[-1]["cx"]))
    for sh in reversed(shots[:-1]):
        expr = f"if(lt(t\\,{sh['end']:.2f})\\,{px(sh['cx'])}\\,{expr})"
    return expr


def fill_crop(src, cx, zoom=1.0, shots=None):
    """Fill the frame. `zoom` backs the picture off when the source is already tight.

    30 Aug: Kamay on a KT_MIND clip - "it got zoomed in too much... the credit
    card clips the zoomed in its perfect". Both used the identical crop, because
    on a 1920x1080 source a full-bleed 9:16 window has exactly ONE possible zoom:
    608 wide by the full 1080 tall. The difference is the SOURCE - Your Thoughts
    Aren't Yours is shot far tighter than the debt interview, so the same maths
    lands on his nose.

    So zoom < 1.0 shrinks the picture and fills what is left with a blurred,
    slightly darkened copy of the same frame. That is not the old black bar - it
    is the frame continuing - and it is the only way to back off on a source that
    has no more width to give.
    """
    sw, sh = source_size(src)
    cw = min(int(round(sh * 9 / 16)), sw)
    x = (_x_expr(sw, cw, shots) if shots
         else max(0, min(int(round(sw * cx - cw / 2)), sw - cw)))
    if zoom >= 0.999:
        return (f"crop={cw}:{sh}:{x}:0,scale={W}:{H}:flags=lanczos,"
                f"setsar=1,fps=30")
    # A WIDER window, not a smaller picture. The first attempt shrank the whole
    # frame and blurred all four sides, which read as a photo in a box - worse
    # than the over-zoom it was fixing. Widening the crop instead keeps the
    # picture edge to edge and leaves blur only above and below, which is what
    # every good vertical edit does with landscape footage.
    cw2 = min(int(round(cw / zoom)) // 2 * 2, sw)
    x2 = max(0, min(int(round(sw * cx - cw2 / 2)), sw - cw2))
    ph = int(round(W * sh / cw2)) // 2 * 2
    return (f"split=2[bg][fg];"
            f"[bg]scale={W}:{H}:force_original_aspect_ratio=increase,"
            f"crop={W}:{H},boxblur=30:2,eq=brightness=-0.12:saturation=0.8[b];"
            f"[fg]crop={cw2}:{sh}:{x2}:0,scale={W}:{ph}:flags=lanczos[f];"
            f"[b][f]overlay=0:(H-h)/2,setsar=1,fps=30")



# TEXT MUST FIT THE PHONE, NOT THE FILE. 31 Aug: Kamay's screenshot showed
# "LIVE WITHIN YOUR MEANS" cut off at BOTH edges, yet the same frame pulled from
# our own mp4 fits with room to spare. The file was never wrong - YouTube Shorts
# fills the height of a modern phone, which is TALLER than 9:16, and crops the
# WIDTH to do it. About 10% disappears off each side.
#
# So the usable width is not 1080. Sizing by character count was doubly wrong: it
# measured the wrong thing (letters, not pixels - "MMM" and "III" are nothing
# alike in Montserrat Black) against the wrong target (the file, not the screen).
SAFE_W = 780          # 1080 minus roughly 10% each side, then a real margin.
# 820 WAS TOO CLOSE TO THE EDGE, 3 Sept 2026. Kamay, for the second time: "the
# hook its kind of cut off or outside the clips." Measured on an actual rendered
# frame, the three-line hook spanned 140px..938px against a safe zone of
# 130px..950px - inside by TEN PIXELS on one side and twelve on the other.
#
# Technically passing, and useless. Ten pixels is less than the width of one
# stroke of Montserrat Black, so any phone that crops a fraction more than the
# 10% assumed here cuts the text, and the fitter had no reason to shrink because
# the check said it fit. A safe zone with no slack is not a safe zone.
#
# 780 buys ~30px of clearance each side. The only cost is that the longest hooks
# drop one size step, which is invisible; being cut off is not.
try:
    from PIL import ImageFont
    _HAVE_PIL = True
except ImportError:                    # never silently ship oversized text
    _HAVE_PIL = False


def text_w(line, size):
    if not _HAVE_PIL:
        return int(len(line) * size * 0.62)     # crude, deliberately generous
    f = ImageFont.truetype(FONT, size)
    b = f.getbbox(line)
    return b[2] - b[0]


def fit_size(lines, start, floor=44):
    """Largest size at which every line fits inside the phone's safe width."""
    size = start
    while size > floor and any(text_w(l, size) > SAFE_W for l in lines):
        size -= 2
    return size


HOOK_CARD_Y = 500        # middle - high enough clears the captions, low enough
                         # it sits over the background, not over Kevin's face
CARDS = os.path.join(HOME, "work/hookcards")


def hook_scrim(lines, path, width=None, soft=False, max_h=None):
    """Yaren's hook. A gradient, not a box.

    15 Sept 2026. She turned down five: serif airy, band, outline, left rule,
    light pill. Four of those five are a CONTAINER with an edge, and the fifth
    is bare text. A sixth container was never going to land, so this is neither:
    the text sits on a soft vertical wash that fades out at both ends and has no
    edge anywhere. Nothing to read as a box sitting on top of the video.

    It also has to be HERS. Kamay's card is a hard dark slab with a yellow rule
    - a headline in a newspaper. Awakened Rise is about something surfacing, so
    the hook surfaces out of the frame instead of being stamped on it.

    Same contract as hook_card: returns (path, w, h) and is composited for
    HOOK_SECS from frame zero, so the cover frame always carries it.
    """
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(CARDS, exist_ok=True)
    lines = [up(l) for l in lines if l.strip()][:2]
    size = 70
    if max_h:
        while size > 44 and (len(lines) * (size + 20) + 120) > max_h:
            size -= 2
    fo = ImageFont.truetype(FONT, size)
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    while size > 40 and max(probe.textlength(l, font=fo) for l in lines) > SAFE_W - 60:
        size -= 2
        fo = ImageFont.truetype(FONT, size)
    tw = max(probe.textlength(l, font=fo) for l in lines)
    step = size + 20
    # The wash is wider and taller than the words so it never ends where the
    # text ends - an edge that lines up with the text is just a box again.
    cw = min(int(tw) + 170, SAFE_W + 120)
    ch = len(lines) * step + 130
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    px = img.load()
    for y in range(ch):
        # Strongest through the middle band where the words are, gone by the
        # top and bottom rows. Squared falloff so it reads as light, not as a
        # rectangle with soft corners.
        f = 1.0 - abs((y - ch / 2) / (ch / 2))
        a = int(208 * (f ** 1.7))
        for x in range(cw):
            g = 1.0 - abs((x - cw / 2) / (cw / 2))
            px[x, y] = (8, 9, 13, int(a * min(1.0, g * 2.2)))
    d = ImageDraw.Draw(img)
    y = 62
    for i, l in enumerate(lines):
        x = (cw - probe.textlength(l, font=fo)) / 2
        # A real shadow under the type, so it holds on a bright frame even
        # where the wash has faded to almost nothing.
        for dx, dy in ((0, 3), (0, 4), (2, 3), (-2, 3)):
            d.text((x + dx, y + dy), l, font=fo, fill=(0, 0, 0, 150))
        d.text((x, y), l, font=fo,
               fill=(247, 231, 198) if i == 0 else (255, 255, 255))
        y += step
    img.save(path)
    return path, cw, ch


def hook_card(lines, path, width=None, soft=False, max_h=None):
    """The hook as a dark card, not bare text. Kamay's pick, 11 Sept 2026.

    "I DONT LIKE IT, IT LOOKS JUST LIKE A CAPTION." He was right and the reason
    is mechanical: the hook used the same white block caps as the burned-in
    subtitles, so the eye had nothing to separate them - two different jobs in
    one voice. A panel gives the hook its own surface.

    Chosen from five options rendered on a real frame. Position settled at the
    MIDDLE, y=500, on Kamay's call 11 Sept: higher up the card lands on Kevin's
    face in most framings, and a panel over the speaker's face is worse than no
    panel. The very top is out for a different reason - Instagram's own UI and
    TikTok's "Reels" label sit there and crop into it.

    drawtext cannot draw a rounded rectangle, so this is a PNG composited over
    the video for HOOK_SECS.
    """
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(CARDS, exist_ok=True)
    lines = [up(l) for l in lines if l.strip()][:2]
    size = 70
    if max_h:
        # Shrink to fit the gap between his chin and the captions. Measured on
        # this library: that gap is often ~170px and a 70px card is ~212px, so
        # a card that refuses to shrink can never sit clear of him. Smaller and
        # clear beats bigger and across his mouth.
        while size > 44 and (len(lines) * (size + 22) + 56) > max_h:
            size -= 2
    fo = ImageFont.truetype(FONT, size)
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    while size > 40 and max(probe.textlength(l, font=fo) for l in lines) > SAFE_W - 80:
        size -= 2
        fo = ImageFont.truetype(FONT, size)
    tw = max(probe.textlength(l, font=fo) for l in lines)
    step = size + 22
    cw, ch = int(tw) + 80, len(lines) * step + 56
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # `soft` is for the shots where the card cannot avoid his face - see
    # card_y. Less opaque so his features read through it instead of a slab
    # being dropped on him.
    d.rounded_rectangle([0, 0, cw - 1, ch - 1], 24,
                        fill=CARD_RGB + (186 if soft else 225,))
    d.rounded_rectangle([34, ch - 16, 150, ch - 10], 3, fill=CARD_BAR)
    y = 28
    for l in lines:
        d.text(((cw - probe.textlength(l, font=fo)) / 2, y), l, font=fo,
               fill=CARD_TEXT)
        y += step
    img.save(path)
    return path, cw, ch


_BANDS = {}


def face_band(src, t_in, seconds=3.0):
    """(top, bottom) of his head in OUTPUT pixels during the hook. Measured.

    The first version ESTIMATED head height as 1.45x the detected face width and
    the estimate was far too generous - the band came out spanning 242 to 1194
    of 1920, which left nowhere for the card and pushed every clip to the same
    extreme. Guessing a number I can measure directly was the mistake.

    YuNet returns a box with a height. This samples the actual frames the hook
    is over and uses it, padded upward for hair, which the box excludes.

    Vertical is safe to map straight across: the 9:16 crop only takes width, so
    a y fraction in the source is the same y fraction in the output.
    """
    key = f"{os.path.basename(src)}@{t_in:.2f}"
    if key in _BANDS:
        return _BANDS[key]
    band = None
    try:
        import cv2
        model = os.path.join(HOME, "bin/yunet.onnx")
        det = cv2.FaceDetectorYN_create(model, "", (320, 320), 0.6, 0.3, 5000)
        tops, bots = [], []
        for off in (0.4, 1.4, 2.4):
            if off > seconds:
                break
            tmp = os.path.join(HOME, "work", f"_fb{os.getpid()}.jpg")
            r = subprocess.run([FFMPEG, "-v", "error", "-y", "-ss",
                                f"{t_in + off:.2f}", "-i", src, "-frames:v", "1",
                                "-vf", "scale=640:-2", tmp], capture_output=True)
            if r.returncode or not os.path.exists(tmp):
                continue
            img = cv2.imread(tmp)
            os.remove(tmp)
            if img is None:
                continue
            h, w = img.shape[:2]
            det.setInputSize((w, h))
            ok, faces = det.detect(img)
            if faces is None or len(faces) == 0:
                continue
            bx = max(faces, key=lambda r_: r_[2] * r_[3])
            fy, fh = float(bx[1]), float(bx[3])
            tops.append((fy - fh * 0.55) / h)      # hair sits above the box
            bots.append((fy + fh * 1.18) / h)      # chin and a little neck
        if tops:
            band = (max(0.0, min(tops)) * H, min(1.0, max(bots)) * H)
    except Exception as e:
        sys.stderr.write(f"  face band unavailable ({e})\n")
    _BANDS[key] = band
    return band


def card_y(src, t_in, card_h):
    """Where the card goes so it does not sit on his face.

    Kamay, 11 Sept 2026: "place the card away from his face." The middle is
    right most of the time - it is only wrong when the shot is tight enough that
    his face IS the middle. Prefer the middle, then under the chin, then above
    his head; if nothing is clean, take the least overlap and tell the caller to
    soften the card so his features read through it.
    """
    mid = 500
    band = face_band(src, t_in)
    if not band:
        return mid, False, None
    top, bot = band
    TOP_LIMIT, BOT_LIMIT = 210, CAP_Y - 70
    if bot <= mid or top >= mid + card_h:
        return mid, False, None
    below = int(bot) + 20
    if below + card_h <= BOT_LIMIT:
        return below, False, None
    gap = BOT_LIMIT - below
    if gap >= 130:
        return below, False, gap             # shrink to fit under his chin
    above = int(top) - card_h - 20
    if above >= TOP_LIMIT:
        return above, False, None
    # NOT ALL OF HIS FACE IS EQUAL. Measured: in a full-bleed 9:16 crop his head
    # runs from the top of the frame to about 55%, and the captions own 1050
    # down. The gap under his chin is 80-150px and a readable card is ~200, so
    # some overlap is unavoidable - there is no clean placement, and pretending
    # otherwise is how this ended up putting the card across his mouth.
    #
    # So minimise WHAT it covers, not how much. The middle of the head - eyes to
    # mouth, where a viewer looks - counts three times. Hair and chin are cheap.
    core_t = top + (bot - top) * 0.22
    core_b = top + (bot - top) * 0.78
    best, worst = mid, None
    for y in range(TOP_LIMIT, max(TOP_LIMIT + 1, BOT_LIMIT - card_h), 10):
        y2 = y + card_h
        core = max(0, min(y2, core_b) - max(y, core_t))
        rest = max(0, min(y2, bot) - max(y, top)) - core
        cost = core * 3 + rest
        if worst is None or cost < worst:
            best, worst = y, cost
    return best, True, None


def hook_chain(hook, persist=False):
    """Two lines, second one yellow, gone after HOOK_SECS.

    Three lines is where his format stops working - none of the reels above 80K
    views carried more than two. If a hook needs three lines it is a sentence,
    not a hook, and the fix is in the words.
    """
    # THREE LINES ALLOWED, 1 Sept. I capped hooks at two lines and then had to
    # shrink every long one to 56px to make it fit - which is how "LIVE WITHIN
    # YOUR MEANS / IS A LIE" ended up small and weak. Kevin's own 84.7K hook,
    # "WHY DISGUST IS THE MOST POWERFUL MOTIVATION", is THREE lines. Three short
    # lines render bigger than two long ones and keep the whole claim intact,
    # which is the thing that actually matters: his losers are the abstract
    # fragments, his winners are complete claims with something concrete in them.
    lines = [l for l in hook if l.strip()][:3]
    if not lines:
        return []
    size = fit_size([up(l) for l in lines], int(HOOK_START))
    # On the YouTube cut the hook never leaves, and it sits HIGH instead. YouTube
    # picks its own cover frame from anywhere in the video, so a hook that clears
    # after 3 seconds is a hook YouTube will almost never show - which is exactly
    # why the Shorts covers read "AS THE ICE" and "TO BE A CAP". A permanent hook
    # makes every possible frame a correct cover, and needs no verification, no
    # thumbnail API and nothing from Kamay.
    step = int(size * 1.26)
    n = len(lines)
    # THE HOOK AND THE CAPTIONS NOW SHARE THE SCREEN, 5 Sept 2026.
    #
    # Kamay: "the hook itself without captions while the hook its on its little
    # week... the hook AND CAPTIONS at the same time FROM the BEGINNING its
    # ideal."
    #
    # Before, captions were held back until HOOK_SECS because both were drawn in
    # the same band and would have collided. The cost was that the opening three
    # seconds - the only three that decide anything - carried the hook alone,
    # with Kevin already talking underneath it and nothing on screen tying the
    # two together.
    #
    # So the hook is bottom-aligned to sit ABOVE the caption line rather than on
    # it. The captions keep CAP_Y, which is the position measured off Kevin's
    # own reels and where they sit for the other 95% of the clip - moving THEM
    # to make room would have been the wrong half to move.
    first = HOOK_BOTTOM - (n - 1) * step - size
    ys = [first + i * step for i in range(n)]
    f = font_arg(FONT)
    out = []
    for i, line in enumerate(lines):
        # The LAST line is the yellow one, whether there are two or three.
        # Three-line hooks were shipping with no yellow at all - the accent is
        # copied from Kevin's own reels ("BEER IS MORE" white / "HYDRATING THAN
        # WATER" yellow) and half the hooks were silently missing it.
        colour = YELLOW if i == len(lines) - 1 and len(lines) > 1 else WHITE
        out.append(
            f"drawtext=fontfile={f}:text='{esc(up(line))}':fontsize={size}"
            f":fontcolor={colour}{SHADOW}:x=(w-tw)/2:y={ys[i]}"
            + ("" if persist else f":enable='lt(t,{HOOK_SECS})'"))
    return out


EXTRA_WEAK = {"don", "doesn", "didn", "isn", "aren", "wasn", "won", "can",
              "couldn", "shouldn", "wouldn", "ain", "let", "here", "now",
              "then", "just", "very", "really", "okay", "yeah", "look"}


def accent(text):
    """True when this burst should land in yellow rather than white.

    FIRST ATTEMPT WAS WRONG AND THE RENDER SHOWED IT. The rule was "two words or
    fewer with any content word", and on a real clip that painted THERE'S, OR
    GAWK, DISASTERS, BEING CRITICAL and I DON'T - about two thirds of the whole
    caption track. Yellow everywhere is yellow nowhere, which is the exact thing
    the rule was written to avoid.

    So: a number always (his biggest thumbnails are all numbers), otherwise only
    a SINGLE content word standing alone - "WAITRESS", "WEISSBIER?", the way he
    uses it. never_twice() in caption_chain then stops two landing in a row.
    """
    words = [w for w in text.split() if w.strip()]
    if not words:
        return False
    if any(ch.isdigit() for ch in text) or "$" in text or "%" in text:
        return True
    if len(words) != 1:
        return False
    # A contraction keeps its stem's job: "THERE'S" is still "there", and the
    # apostrophe alone was enough to make _weak call it a content word.
    stem = words[0].replace("\u2019", "'").split("'")[0]
    return not (burn._weak(stem) or burn._weak(words[0]) or stem.lower() in EXTRA_WEAK)


def caption_chain(ps):
    """Spoken bursts, in the spot the hook just left.

    From t=0, alongside the hook. They used to be held back until HOOK_SECS to
    avoid colliding with it; the hook now sits above them (see hook_chain), so
    there is nothing to collide with and the first three seconds carry both.
    """
    f = font_arg(FONT)
    out = []
    last_yellow = [False]
    for a, b, text in ps:
        want = accent(text) and ACCENT_CAPTIONS
        if want and last_yellow[0]:      # never two in a row - it stops reading
            want = False                 # as emphasis and starts reading as a
        last_yellow[0] = want            # colour scheme
        colour = YELLOW if want else WHITE
        size = fit_size([up(text)], CAP_SIZE)
        out.append(
            f"drawtext=fontfile={f}:text='{esc(up(text))}':fontsize={size}"
            f":fontcolor={colour}{SHADOW}:x=(w-tw)/2:y={CAP_Y}"
            f":enable='gte(t,{a:.2f})*lt(t,{b:.2f})'")   # half-open: a shared boundary shows ONE caption
    return out



# ------------------------------------------------------------- the YouTube cut
# 30 Aug 2026. All three blocked Shorts carried the same message: "The
# copyright-protected content detected is not allowed in Shorts longer than 60
# seconds." That is a RULE, not bad luck - under 60s YouTube licenses the same
# material, over 60s Content ID blocks it outright. Our clips run 84-187s, so
# every clip carrying any match dies on the one platform giving us 1K views a
# post while posting fine everywhere else.
#
# So YouTube gets its own cut: the first 59 seconds FROM THE DOOR. Since kt_gold
# that opening is the strongest part of the clip anyway, and a hard 59s ceiling
# makes the rule impossible to trip on any clip, ever.
#
# It still has to END somewhere real - chopping at exactly 59.0 lands mid-word.
# The last silence before the ceiling is the ending.
YT_MAX = 59.0


def yt_window(sil, t_in, t_out):
    """The best SELF-CONTAINED <=59s stretch, not the first 59 seconds.

    Two wrong answers came before this one, both caught by reading what the cut
    actually said out loud:
      1. "last pause before 59s" ended on "You're at 100%." - a setup whose
         payoff is the next line.
      2. "longest pause before 59s" ended at 26s on "what is your credit limit?"
         - a question with no answer.
    Both broke the oldest rule in the pipeline: a clip must contain its own
    payoff. A 3-minute teaching does not have one in its first minute, and no
    amount of choosing a better end point inside that minute will invent one.

    So look at the WHOLE clip for where a point LANDS - the longest pauses, since
    he breathes after finishing a thought and rushes through the middle of one -
    then back up to the last real break within 57 seconds of it. That yields
    setup -> payoff, ending on the beat, wherever in the clip it happens to live.

    Returns (start, end). If nothing self-contained fits, returns None and the
    caller skips the YouTube cut rather than shipping half a thought.
    """
    breaks = [(a, b - a) for a, b in sil if t_in < a < t_out]
    if len(breaks) < 2:
        return None
    lands = sorted(breaks, key=lambda x: -x[1])[:8]      # the biggest breaths
    best = None
    for end, _ in lands:
        if end - t_in < 25:                              # too short to teach
            continue
        starts = [a for a, _ in breaks if end - a <= YT_MAX - 2]
        start = min(starts) if starts else None
        if start is None or end - start < 25:
            continue
        if best is None or (end - start) > (best[1] - best[0]):
            best = (start, end + 0.18)
    return best


def main_person(shots):
    """When a clip frames more than one person, the clip-time windows of the one
    framed longest. None when there is only one."""
    groups = []                                      # [[cx, seconds, [(a, b)]]]
    for sh in shots or []:
        g = next((g for g in groups if abs(g[0] - sh["cx"]) <= 0.08), None)
        if g is None:
            g = [sh["cx"], 0.0, []]
            groups.append(g)
        g[1] += sh["end"] - sh["start"]
        g[2].append((sh["start"], sh["end"]))
    if len(groups) < 2:
        return None
    return max(groups, key=lambda g: g[1])[2]


def thumb(video, prefer=None, card=None):
    """A cover for YouTube, grabbed while the hook is on screen.

    30 Aug: I told Kamay custom thumbnails probably do not work on Shorts and
    that his channel was not verified. Both were wrong - he said so, the API
    confirmed longUploadsStatus=allowed, and a test set a thumbnail on a live
    Short successfully. So YouTube's cover is ours to choose after all, and it
    does not have to be whatever frame the algorithm liked.

    Taken at 1.5s, which on the YouTube cut is the hook, full and centred.
    """
    dest = os.path.splitext(video)[0] + "__thumb.jpg"
    # 1280x720, NOT 720x1280. 30 Aug I uploaded portrait thumbnails and YouTube
    # did not letterbox them - it mangled them into a sliver of picture over a
    # flat brown field, which is what Kamay saw as a grey tile on the newest
    # Short. YouTube's own auto-cover for a vertical video is the portrait frame
    # centred with a blurred copy filling the sides, so that is what we build,
    # with our hook guaranteed in it instead of whatever frame it picked.
    vf = ("split=2[bg][fg];"
          "[bg]scale=1280:720:force_original_aspect_ratio=increase,"
          "crop=1280:720,boxblur=24:2,eq=brightness=-0.12[b];"
          "[fg]scale=-1:720[f];[b][f]overlay=(W-w)/2:0")
    # PICK THE BEST FRAME, NOT A FIXED ONE. 5 Sept 2026, Kamay: "the thumbnail
    # of yt and fb are bad, are not looking good or off like black or not with
    # the hook at front."
    #
    # It grabbed 1.5s every time. The hook is on screen for the first three
    # seconds, but WHICH instant you land on is luck - a blink, a cut, a dark
    # beat, and that is the cover for the life of the video. The hook being
    # present was guaranteed; the picture being good was not.
    #
    # So sample several instants inside the hook window and keep the brightest
    # with the most contrast - a proxy for "his eyes are open and the frame is
    # lit". Cheap, and it removes the coin flip.
    # STILLNESS, NOT BRIGHTNESS. 10 Sept 2026, Yaren: "the thumbnail doesn't
    # look great on the grid ... its using the first scene all the time but its
    # usually when kevin is moving so it doesn't look good."
    #
    # The old score was mean + stddev - lit, and not a flat wash. Both are true
    # of a MOTION-BLURRED frame of a man mid-gesture, which is exactly the
    # picture she is describing. Nothing was measuring movement.
    #
    # Measured on real clips: between adjacent instants the head-and-shoulders
    # region varies about SEVEN-FOLD in motion, and sharpness peaks precisely
    # where motion bottoms out. So pick the stillest instant in the hook window.
    #
    # Why not detect the face: OpenCV 5 dropped CascadeClassifier, which
    # kt_eyes.py already ran into. Motion needs no model and no weights.
    #
    # The crop matters. Scoring the whole frame is useless because the burned-in
    # hook is huge, white and always perfectly sharp - it swamps the signal.
    # This looks ABOVE the hook (which is bottom-aligned to HOOK_BOTTOM) at the
    # head and shoulders only.
    # 0.6s .. 2.4s. NOT 2.8: the hook card starts fading at 2.7s, so a cover
    # taken there catches it half gone - which is the washed-out text Kamay saw
    # on the grid.
    PROBES = [0.6 + 0.2 * i for i in range(10)]           # 0.6s .. 2.4s
    # 2 Oct 2026: A COVER SHOWS A FACE. The first member clip opened on B-roll
    # (the back of a head in headphones) and the stillest frame won, so the
    # cover - and the board - showed no one. The hook now stays up HOOK_SECS,
    # so the window reaches to 4.0s, and a frame with a face is preferred above
    # all else. No face anywhere in the window = the old choice, and a note.
    LATE = [2.6 + 0.2 * i for i in range(8) if 2.6 + 0.2 * i <= min(4.0, HOOK_SECS - 0.4)]
    LOOK = "crop=iw*0.5:ih*0.15:iw*0.25:ih*0.355" if ARCHIVE else "crop=iw*0.7:ih*0.34:iw*0.15:ih*0.02"

    def _gray(t, tag):
        q = dest + f".{tag}.png"
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-ss", f"{t:.2f}",
                        "-i", video, "-frames:v", "1", "-vf", LOOK,
                        "-q:v", "2", q], capture_output=True)
        try:
            import cv2
            im = cv2.imread(q, cv2.IMREAD_GRAYSCALE)
        except Exception:
            im = None
        if os.path.exists(q):
            os.remove(q)
        return im

    face_model = os.path.join(HOME, "bin/yunet.onnx")
    det = None
    try:
        import cv2
        if os.path.exists(face_model) and hasattr(cv2, "FaceDetectorYN_create"):
            det = cv2.FaceDetectorYN_create(face_model, "", (320, 320), 0.6, 0.3, 5000)
    except Exception:
        det = None

    def _face(t):
        """Width of the biggest face at t, as a fraction of the frame (0 = none)."""
        if det is None:
            return 0.0
        q = dest + ".f.jpg"
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-ss", f"{t:.2f}",
                        "-i", video, "-frames:v", "1", "-vf", "scale=360:-2",
                        "-q:v", "3", q], capture_output=True)
        try:
            import cv2
            img = cv2.imread(q)
            h, w = img.shape[:2]
            det.setInputSize((w, h))
            _, faces = det.detect(img)
            return 0.0 if faces is None or len(faces) == 0 else float(max(f[2] for f in faces) / w)
        except Exception:
            return 0.0
        finally:
            if os.path.exists(q):
                os.remove(q)

    scored = []

    def _probe(times):
        for t in times:
            a = _gray(t, "a")
            b = _gray(t + 0.07, "b")
            if a is None or b is None:
                continue
            try:
                import cv2
                import numpy as np
                motion = float(np.mean(np.abs(a.astype(np.int16) - b.astype(np.int16))))
                sharp = float(cv2.Laplacian(a, cv2.CV_64F).var())
                lit = float(a.mean())
            except Exception:
                continue
            scored.append({"t": t, "motion": motion, "sharp": sharp, "lit": lit, "face": _face(t)})

    _probe(PROBES)
    # Look later in the hook window only when the usual window shows no face,
    # so a clip whose face is there early keeps exactly the cover it had.
    if det is not None and not any(x["face"] >= 0.12 for x in scored):
        _probe(LATE)
    # 3 Oct 2026: THE COVER SHOWS WHO THE CLIP IS ABOUT. Member clip 1 opens on
    # the interviewer asking the question, so every probe above found HIS face
    # and he became the cover of a Kevin clip. `prefer` is when the person
    # framed longest is on screen (main_person). If he is not on screen during
    # the hook, look at his first seconds instead, and put the hook card on
    # that frame so the cover still carries the promise.
    def mine(t):
        return not prefer or any(a <= t < b for a, b in prefer)
    if prefer and det is not None and not any(mine(x["t"]) and x["face"] >= 0.12 for x in scored):
        a, b = prefer[0]
        _probe([a + 0.6 + 0.2 * i for i in range(10) if a + 0.6 + 0.2 * i < b - 0.2])

    best_t = None
    if scored:
        mm = max(x["motion"] for x in scored) or 1.0
        ms = max(x["sharp"] for x in scored) or 1.0
        for x in scored:
            # stillness leads, detail confirms it, and a frame too dark to read
            # is unusable however still it is
            x["score"] = (0.65 * (1.0 - x["motion"] / mm)
                          + 0.35 * (x["sharp"] / ms)
                          - (0.5 if x["lit"] < 35 else 0.0)
                          + (1.5 if x["face"] >= 0.12 else 0.0)    # a face wins
                          + (1.0 if prefer and mine(x["t"]) and x["face"] >= 0.12 else 0.0))
        best_t = max(scored, key=lambda x: x["score"])["t"]
        if det is not None and not any(x["face"] >= 0.12 for x in scored):
            print(f"  NOTE {os.path.basename(video)}: no face in the first "
                  f"{(LATE or PROBES)[-1]:.1f}s - the opening is B-roll; consider a later start")

    if best_t is None:
        best_t = 1.5
    if card and card[0] and os.path.exists(card[0]) and best_t >= HOOK_SECS - 0.4:
        # a frame from after the hook: draw the hook card on it, where the clip has it
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-ss", f"{best_t:.2f}",
                        "-i", video, "-i", card[0], "-frames:v", "1", "-filter_complex",
                        f"[0:v][1:v]overlay=x=(W-w)/2:y={card[1]}[p];[p]" + vf,
                        "-q:v", "3", dest], capture_output=True)
    else:
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-ss", f"{best_t:.2f}",
                        "-i", video, "-frames:v", "1", "-filter_complex", vf,
                        "-q:v", "3", dest], capture_output=True)

    # WHAT INSTAGRAM NEEDS. It picks its own cover unless the container is given
    # thumb_offset in milliseconds - which is why her grid was showing frame
    # zero, mid-gesture. The instant chosen here has to travel with the clip, so
    # it is written beside it and read by poster.instagram.
    try:
        with open(os.path.splitext(video)[0] + "__cover_ms.txt", "w") as fh:
            fh.write(str(int(best_t * 1000)))
    except Exception:
        pass

    if not os.path.exists(dest):        # every probe failed - fall back
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-ss", "1.5",
                        "-i", video, "-frames:v", "1", "-filter_complex", vf,
                        "-q:v", "3", dest], capture_output=True)
    # READ THE ARTIFACT BACK. The portrait bug shipped because every signal said
    # fine: ffmpeg exited 0, the file existed, thumbnails/set returned 200, and
    # the API reported maxresdefault as 1280x720. Only fetching the actual image
    # showed a sliver of picture on a flat field. Three sessions hit this same
    # shape in one night - a check that returns success-looking output while the
    # artifact is wrong - so the rule is: assert a property only the CORRECT
    # version has, measured off the thing itself, not off the status code.
    if os.path.exists(dest):
        got = source_size(dest)
        if got != (1280, 720):
            raise SystemExit(
                f"cover is {got[0]}x{got[1]}, must be 1280x720: {dest}")
    return dest


def yt_path(dest):
    stem, ext = os.path.splitext(dest)
    return stem + "__yt59" + ext


# ---------------------------------------------------------------- the story cut
# 28 Sept 2026, Kamay: "i want you to make our IG to post EVERY SINGLE CLIP WE
# POST to also posted in the story... so if people see it and like it they click
# on it and it takes them to the original clip".
#
# The machine has posted a story for every clip UNDER 60s since August and
# refused every clip over it: 56 stories posted, 91 rejected. It was reusing the
# YouTube cut, which only exists when yt_window() can find a stretch that stands
# ALONE as a teaching - and it cannot, most of the time. A story does not need
# that. A story is a trailer: the opening, which is where the hook and the
# tension already are, stopped at a pause, with a line telling them where the
# rest is. So it is cut from the FINISHED clip (captions and hook already burned)
# rather than re-rendered, which makes it fast and impossible to desynchronise.
STORY_MAX = 57.0
STORY_TAIL = "FULL CLIP ON MY PAGE"


def story_path(dest):
    stem, ext = os.path.splitext(dest)
    return stem + "__story" + ext


def duration_of(path):
    r = subprocess.run([FFMPEG, "-i", path], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", r.stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0


def make_story(dest):
    """A <=57s teaser of a finished clip, ending on a pause, with a pointer card.

    Returns the path, or None when the clip is already short enough to be its own
    story (Instagram takes anything under 60s as-is)."""
    dur = duration_of(dest)
    if dur <= 59.0 or not os.path.exists(dest):
        return None
    end = None
    try:
        import kt_snap
        pauses = [a for a, _b in kt_snap.silences(dest) if 25.0 <= a <= STORY_MAX]
        if pauses:
            end = max(pauses) + 0.25
    except Exception:
        pass
    if end is None:
        end = STORY_MAX                      # a pause is nicer, never required
    f = font_arg(FONT)
    card_from = max(0.5, end - 3.0)
    size = fit_size([STORY_TAIL], 58)
    draw = (f"drawtext=fontfile={f}:text='{esc(STORY_TAIL)}':fontsize={size}"
            f":fontcolor=white{SHADOW}:box=1:boxcolor=black@0.55:boxborderw=26"
            f":x=(w-tw)/2:y={'1440' if ARCHIVE else 'h*0.72'}:enable='between(t,{card_from:.2f},{end:.2f})'")
    out = story_path(dest)
    r = subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-t", f"{end:.2f}",
                        "-i", dest, "-vf", draw,
                        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                        "-movflags", "+faststart", out], capture_output=True, text=True)
    if r.returncode or not os.path.exists(out):
        sys.stderr.write("story cut failed: " + r.stderr[-300:] + "\n")
        return None
    # VERIFY THE ARTIFACT, NOT THE CALL: a story over 60s is refused by Instagram,
    # which is the whole failure this exists to end.
    got = duration_of(out)
    if got > 59.5:
        os.remove(out)
        raise SystemExit(f"story cut is {got:.1f}s, must be under 60: {out}")
    print(f"      + story cut {got:.0f}s")
    return out



_ONES = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
         "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
         "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
         "seventeen": 17, "eighteen": 18, "nineteen": 19}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
         "seventy": 70, "eighty": 80, "ninety": 90}
_MAG = {"hundred": 100, "thousand": 1000, "million": 1000000, "billion": 1000000000}


def numbers_to_digits(ws):
    """ "a hundred thousand dollars" -> "$100,000", as ONE caption token.

    16 Sept 2026. Kamay on the YWIYC flagship: the captions felt off, and one
    reason was on screen as "I WANT A HUNDRED" / "THOUSAND DOLLARS" - the
    number he is asking for, cut in half across two captions. Whisper spells
    numbers out when it is not primed, and four words will not fit the 20
    character line, so the break scorer had no choice but to split them.

    Digits are also simply how a number reads on a phone: $100,000 is one
    glance, "a hundred thousand dollars" is four words to read while he is
    already on the next sentence. Only converts when there is a MAGNITUDE
    word or "dollars/percent", so "one example" stays words.
    """
    out, i, n = [], 0, len(ws)
    def key(w):
        return re.sub(r"[^a-z]", "", w.lower())
    while i < n:
        # "$450" then "million" -> "$450 million". Whisper often writes the
        # number as digits and the magnitude as a word; converting "million"
        # on its own produced "$450" / "1,000,000" on screen.
        if (i + 1 < n and re.match(r"^\$?[\d,.]+$", ws[i][2].strip())
                and key(ws[i + 1][2]) in ("million", "billion", "thousand")):
            out.append((ws[i][0], ws[i + 1][1], ws[i][2].strip() + " " + ws[i + 1][2].strip()))
            i += 2
            continue
        j, total, cur, seen_mag = i, 0, 0, False
        if key(ws[i][2]) == "a" and i + 1 < n and key(ws[i + 1][2]) in _MAG:
            cur, j = 1, i + 1
        while j < n:
            k = key(ws[j][2])
            if k in _ONES:
                cur += _ONES[k]
            elif k in _TENS:
                cur += _TENS[k]
            elif k in _MAG:
                seen_mag = True
                m = _MAG[k]
                if m == 100:
                    cur = (cur or 1) * 100
                else:
                    total += (cur or 1) * m
                    cur = 0
            elif k == "and" and j > i and j + 1 < n and key(ws[j + 1][2]) in (set(_ONES) | set(_TENS)):
                pass
            else:
                break
            j += 1
        value = total + cur
        unit = key(ws[j][2]) if j < n else ""
        number_words = sum(1 for q in range(i, j) if key(ws[q][2]) in _ONES or key(ws[q][2]) in _TENS
                           or (key(ws[q][2]) == "a" and q + 1 < j))
        if j > i and number_words and (seen_mag or unit in ("dollars", "dollar", "percent")):
            tail = ws[j - 1][2]
            end, last = ws[j - 1][1], j - 1
            text = f"{value:,}"
            if unit in ("dollars", "dollar"):
                text, end, last = "$" + text, ws[j][1], j
                tail = ws[j][2]
            elif unit == "percent":
                text, end, last = text + "%", ws[j][1], j
                tail = ws[j][2]
            punct = re.search(r"[.,!?;:]+$", tail)
            out.append((ws[i][0], end, text + (punct.group(0) if punct else "")))
            i = last + 1
        else:
            out.append(ws[i])
            i += 1
    return out


# Words a caption must never END on, because the thing that completes them is the next
# word: auxiliaries and negations without their verb, prepositions without their
# object, and the light verbs that only mean something with what follows.
DANGLING = {
    "is", "are", "was", "were", "be", "been", "being", "am",
    "do", "does", "did", "don't", "doesn't", "didn't",
    "have", "has", "had", "haven't", "hasn't", "hadn't",
    "will", "won't", "would", "wouldn't", "can", "can't", "could", "couldn't",
    "should", "shouldn't", "must", "may", "might", "shall",
    "get", "got", "getting", "go", "goes", "going", "went", "come", "comes", "came",
    "make", "makes", "made", "take", "takes", "took", "look", "looks", "looked",
    "of", "to", "in", "on", "at", "for", "with", "from", "by", "into", "onto",
    "through", "about", "over", "under", "between", "than", "as", "like",
    "and", "or", "but", "so", "if", "when", "while", "because", "who", "which",
    "very", "more", "most", "all", "every", "each", "no", "not", "never", "just",
    # contractions of the same auxiliaries - "It's | the possibility thinker's creed"
    "it's", "that's", "there's", "he's", "she's", "we're", "they're", "you're", "i'm",
    "i've", "we've", "they've", "you've", "i'll", "we'll", "they'll", "you'll", "he'll",
}


TAG_CLOSE = {"(": ")", "[": "]", "*": "*"}


def drop_sound_tags(ws):
    """Whisper's sound markup is never something anyone said.

    6 Oct 2026: "(laughing) Because" and "[BLANK_AUDIO]" were burned into
    captions, and the queue gate (kt_qc) rightly refused both clips - two good
    teachings lost to markup. One word per cue splits a tag across cues
    ("(audience", "laughing)"), so a tag runs from the token that opens it to
    the token that closes it, at most 4 tokens. A bracket that never closes in
    that span was not a tag: only that one token goes, the words stay.
    """
    out, k = [], 0
    while k < len(ws):
        w = ws[k][2]
        close = TAG_CLOSE.get(w[:1])
        if close is None:
            out.append(ws[k])
            k += 1
            continue
        end = next((j for j in range(k, min(k + 4, len(ws)))
                    if ws[j][2].rstrip(".,!?;:").endswith(close)
                    and (j > k or len(ws[j][2].rstrip(".,!?;:")) > 1)), None)
        k = (end if end is not None else k) + 1
    return out


def phrases_from_words(words):
    """Caption bursts timed to when each word is actually SPOKEN.

    2 Sept 2026. Replaces the character-count guess in kt_burn.phrases(), which
    handed each burst a slice of its cue proportional to how many LETTERS it had.
    "I" takes 90ms and "reveal" takes 560ms, so a burst could sit most of a second
    from the word being said - exactly what Kamay saw. A burst now starts when its
    first word starts and ends when its last word ends. No estimate remains.

    WHERE TO BREAK is scored, not greedy. Greedy filling produced "burns that all
    / off and seeds / germinate," - breaks landing mid-phrase because the
    character limit ran out there. Every possible set of breaks is scored instead:
    a real pause between words is nearly free to break on, breaking after
    punctuation is cheap, and breaking BEFORE a word that binds to what follows
    ("and", "of", "that") or AFTER one is expensive. Same idea as kt_burn's line
    scorer, which was right about breaks and wrong about time.
    """
    # NO SPEAKER DASHES ON SCREEN. whisper marks a change of speaker with a
    # leading "- ", and on the YWIYC story it rode into the most important frame
    # of the clip as "- WHAT DO I WANT?". It is transcription markup, never
    # something anyone said.
    ws = [(a, b, w.strip().lstrip("-\u2013\u2014").strip())
          for a, b, w in words if w and w.strip()]
    ws = [x for x in ws if x[2]]
    ws = drop_sound_tags(ws)
    ws = numbers_to_digits(ws)
    n = len(ws)
    if not n:
        return []
    lens = [len(w[2]) for w in ws]

    def width(i, j):
        return sum(lens[i:j]) + (j - i - 1)

    MIN_HOLD = 0.55       # a burst the eye cannot read is worse than no break
    # NO WORD SITS ON SCREEN WAITING TO BE SAID.
    #
    # 14 Sept 2026, Kamay: "the captions in her clips are some words off faster
    # or slower so it looks off." Measured before changing anything: the word
    # TIMINGS are exact - a rendered clip transcribed back word-by-word matches
    # what was burned to a median of 0.00s. So the drift he sees is not timing.
    #
    # It is the burst. A burst appears the moment its FIRST word is spoken and
    # holds until its last word ends, so every other word in it is already on
    # screen before it is said. Across the whole library 4.5% of words were
    # visible more than a second early and 1.3% more than a second and a half.
    # A two-word burst looks perfect and a seven-word burst looks like the
    # captions are running ahead - which is exactly "some faster, some slower",
    # and it was never worse on her clips than on his (AR_SOUND p90 0.91s,
    # KT_BRAIN 0.84s). His have it too.
    #
    # So the span a burst covers is now part of its cost. Past LEAD_MAX the
    # penalty is quadratic, which splits long bursts without shattering short
    # ones.
    # 30 Sept 2026, Kamay on LOST-80-PERCENT: "the captions kind of skipped."
    # They did not skip - nothing was early, nothing overlapped. 0.90s allows about
    # two and a half of Kevin's words, so the scorer had to break SOMEWHERE every two
    # words and it broke inside phrases: "but they didn't / fold.", "revamp our
    # business / model and come / out stronger". A caption that splits a phrase reads
    # as a stutter no matter how perfectly it is timed. The span still costs, but it
    # no longer outweighs keeping a thought whole.
    LEAD_MAX = 1.45

    def cost(i, j):
        """Cost of making words[i:j] one burst."""
        w = width(i, j)
        c = 0.0
        # A SENTENCE END ENDS THE CAPTION. 16 Sept 2026: "FOR IT. NOW," and
        # "ED BECKLEY. HE'S" - the first word of the next sentence on screen
        # before Kevin has taken the breath and said it. That is the single
        # most "off"-feeling thing a caption can do, and the old scorer allowed
        # it whenever the leftover fragment was too short to stand alone.
        for k in range(i, j - 1):
            if ws[k][2].rstrip().endswith((".", "!", "?")):
                return float("inf")
        # NO STRANDED SCRAPS. "IN." alone, "IT." alone - one short word ending
        # a sentence reads as a glitch. Make it cost enough that the scorer
        # takes it together with the words before it.
        if j - i == 1 and len(ws[i][2].strip(".,!?")) <= 3 and ws[i][2].rstrip().endswith((".", "!", "?", ",")):
            c += 160
        # TIME ON SCREEN IS THE REAL CONSTRAINT, not character count. Scoring on
        # characters alone shattered a clip into flashes - "off" for 0.02s,
        # "which" and "can" for zero, because whisper gives some words identical
        # start and end times. A caption exists to be READ.
        dur = ws[j - 1][1] - ws[i][0]
        if dur < MIN_HOLD:
            c += (MIN_HOLD - dur) ** 2 * 900
        lead = ws[j - 1][0] - ws[i][0]         # how early the LAST word shows
        if lead > LEAD_MAX:
            c += (lead - LEAD_MAX) ** 2 * 260
        if w > CAP_MAX:
            c += (w - CAP_MAX) ** 2 * 12          # never overflow the frame
        # NOTHING rewards filling the line. A push toward the ceiling is what
        # produced "burns that all / off and seeds / germinate," - the break
        # landed where the characters ran out instead of where the phrase ended.
        # A short burst on a clean boundary is always better than a full one on a
        # broken phrase, and short is his house style anyway.
        if j < n:
            prev, nxt = ws[j - 1][2], ws[j][2]
            gap = ws[j][0] - ws[j - 1][1]
            if gap >= 0.30:
                c -= 34                            # he paused here - break here
            elif gap >= 0.15:
                c -= 14
            # HIS PHRASING IS THE PAUSE STRUCTURE. Breaking where he did not pause and
            # did not punctuate is breaking inside a phrase - "revamp our business |
            # model", "the people | in charge". If there is no gap and no comma, this
            # is the middle of something he said in one breath.
            elif gap < 0.22 and not prev.rstrip().endswith((".", ",", "!", "?", ":", ";")):
                c += 450
            if prev.rstrip().endswith((".", "!", "?")):
                c -= 45                            # a sentence ended
            elif prev.rstrip().endswith(","):
                c -= 20
            if j - i > 1 and burn._weak(prev):
                c += 500                           # do not end on "and", "of"
            # A CAPTION IS A PHRASE OR IT IS NOTHING. These are the words that cannot
            # be the last thing on screen, because what completes them is in the next
            # caption: an auxiliary without its verb ("but they didn't" | "fold"), a
            # preposition without its object ("that went through" | "that COVID"), a
            # verb without what it acts on ("revamp our business" | "model").
            # 900 ON PURPOSE. The width ceiling is 20 characters and overflow costs
            # (w-20)^2 * 12, so a structural penalty of a few hundred never won and
            # phrases were broken to fit: "but they didn't | fold", "revamp our
            # business | model". At 900 a caption may run to about 28 characters to
            # keep a thought whole, and past that width wins again on its own - so the
            # frame is still protected without the ceiling dictating the grammar.
            if prev.lower().strip(".,!?\"'") in DANGLING:
                c += 900
            if nxt.lower().strip(".,!?").rstrip("s") in MAGNITUDE_WORDS:
                c += 200                           # never split $25 | BILLION
            # NAMES STAY TOGETHER. 16 Sept 2026: "I WAS IN NEW" / "YORK CITY".
            # Two capitalised words in a row, mid-sentence, are one name - New
            # York, Carnegie Deli, Bobby Singer, Ed Beckley. Never "I", and not
            # when the first one opens a sentence.
            pc, nc = prev.strip("\"'(,"), nxt.strip("\"'(,")
            if (pc[:1].isupper() and nc[:1].isupper() and nc not in ("I", "I'm", "I've", "I'll", "I'd")
                    and not prev.rstrip().endswith((".", "!", "?"))
                    and j - 1 > i and not ws[j - 2][2].rstrip().endswith((".", "!", "?"))):
                c += 140
            # NEVER END ON AN ARTICLE. "WE DID THE" / "SHOW $450 MILLION" - a
            # caption ending on "the" is a sentence with its noun cut off.
            if prev.lower().strip(".,!?\"'") in ("the", "a", "an", "my", "your", "his", "her", "our", "their", "this", "that's", "that", "these", "those", "its"):
                c += 900
            # PAIRS THAT ARE ONE THOUGHT. "COMING" / "IN", "DON'T" / "KNOW".
            # Fluent speech leaves no gap to detect them by, so they are named.
            pair = (prev.lower().strip(".,!?\"'"), nxt.lower().strip(".,!?\"'"))
            if pair in TOGETHER:
                c += 110
            # A NUMBER STAYS WITH WHAT IT IS ABOUT: "I WANT $100,000".
            if re.match(r"^\$?\d", nxt) and not prev.rstrip().endswith((".", ",", "!", "?", ":")):
                c += 60
            # A PHRASE KEEPS ITS TAIL. "A WEEK COMING" / "IN WITHOUT": the short
            # word that CLOSES a phrase ("coming in", "for it", "work for")
            # belongs with it. Spotted by what follows it: punctuation, or a
            # real gap before the next word.
            if j + 1 <= n - 1 or j < n:
                core = nxt.strip(".,!?;:")
                after_gap = (ws[j + 1][0] - ws[j][1]) if j + 1 < n else 1.0
                if len(core) <= 3 and core.lower() not in ("i", "a", "and", "but", "so", "or") and \
                        (nxt.rstrip().endswith((".", ",", "!", "?")) or after_gap >= 0.15):
                    c += 70
        return c

    INF = float("inf")
    best = [0.0] + [INF] * n
    back = [0] * (n + 1)
    for j in range(1, n + 1):
        for i in range(max(0, j - 7), j):
            if best[i] == INF:
                continue
            v = best[i] + cost(i, j)
            if v < best[j]:
                best[j], back[j] = v, i
    cuts, j = [], n
    while j > 0:
        cuts.append((back[j], j))
        j = back[j]
    cuts.reverse()

    # A CAPTION LANDS JUST BEFORE THE WORD, NOT ON IT. Text drawn at the exact
    # instant a word is spoken is read a beat after it - the eye needs about a
    # tenth of a second to register that something changed. Broadcast subtitling
    # has always led the audio slightly for this reason. The lead is clamped to
    # the real gap before the burst so it can never overlap the previous one.
    LEAD_IN = 0.10
    out = []
    for i, j in cuts:
        a0, z0 = ws[i][0], ws[j - 1][1]
        room = a0 - (ws[i - 1][1] if i else 0.0)
        a0 = max(0.0, a0 - min(LEAD_IN, max(0.0, room)))
        if z0 - a0 < 0.18:
            z0 = a0 + 0.18
        out.append((round(a0, 2), round(z0, 2),
                    " ".join(w[2] for w in ws[i:j])))
    # Hold each burst until the next begins, so a pause does not blank the
    # screen. 0.8s, not 0.35s: below that the text vanished and came back inside
    # one sentence, which reads as a glitch rather than as a beat. A gap longer
    # than 0.8s is a real break and is allowed to go dark.
    #
    # 1.5s, not 0.8s. 16 Sept 2026: "WAS OVER $290,000." went dark for 1.2s while
    # Kevin finished the number and paused on it - the biggest figure in the
    # story, gone from the screen at the exact moment he lets it land. He pauses
    # after big numbers on purpose; the caption should stay for the pause.
    for i in range(len(out) - 1):
        if out[i + 1][0] - out[i][1] < 1.5:
            out[i] = (out[i][0], out[i + 1][0], out[i][2])
    return out


TOGETHER = {
    ("coming", "in"), ("come", "in"), ("comes", "in"), ("came", "in"), ("put", "out"),
    ("work", "for"), ("pay", "for"), ("paid", "for"), ("look", "at"), ("looked", "at"),
    ("don't", "know"), ("didn't", "know"), ("doesn't", "know"), ("i", "know"),
    ("find", "out"), ("figure", "out"), ("give", "up"), ("sign", "up"), ("set", "up"),
    ("going", "to"), ("gonna", "happen"), ("have", "to"), ("had", "to"), ("want", "to"),
    ("used", "to"), ("able", "to"), ("new", "york"), ("each", "other"), ("a", "lot"),
    ("pissed", "off"), ("fed", "up"), ("stand", "up"), ("turn", "around"),
    ("look", "back"), ("write", "a"), ("grew", "up"), ("bury", "their"),
}


MAGNITUDE_WORDS = {"billion", "million", "thousand", "hundred", "percent",
                   "dollar", "year", "grand", "k"}


EDGE_TAIL = 0.30    # a word starting this close to the cut is not in the clip


def warp_words(words, path):
    """Move each caption to its own word, by what the sync check MEASURED (29 Oct 2026).

    RETIME fixes captions that are all late by the same amount. Most timing refusals are
    not that: the median is near zero and a few captions sit 0.8-3 s off, because the
    word timings drift in one stretch of the clip. kt_sync_check (SYNC_ANCHORS) writes,
    for every caption it could grade against the waveform, its start and its error. Each
    word here is moved by minus the error at its time, interpolated between the graded
    captions (held flat before the first and after the last). Order is kept. Nothing is
    guessed: no file, or fewer than 5 points, and the words come back unchanged - and the
    re-rendered clip is judged by the same check as any other, on points it never saw."""
    if not words or not path:
        return words
    try:
        raw = json.load(open(path))
        if isinstance(raw, dict):
            # ONLY THE CAPTIONS THAT ARE OFF (31 Dec 2026): each one's first word goes to the moment it is heard; every
            # other word stays exactly where it was.
            out, n = [list(w) for w in words], 0
            bare = lambda s: re.sub(r"[^a-z0-9]", "", str(s).lower())
            for a, e, first, *more in raw.get("exact") or []:
                t = float(a) + 0.10                      # a caption opens 0.10 s before its word
                near = [k for k, w in enumerate(out) if abs(w[0] - t) <= 0.30 and bare(w[2]) == bare(first)]
                if not near:
                    continue
                k = min(near, key=lambda j: abs(out[j][0] - t)); new = max(0.0, out[k][0] - float(e)); n += 1
                out[k][0] = new; out[k][1] = max(out[k][1] if e < 0 else new + 0.05, new + 0.05)
                # THE REST OF THAT CAPTION GOES WITH IT (1 Jan 2027), each word to where it is heard. Moving the first
                # word alone left the others on screen at the wrong moment, and the clip was refused for it.
                heard, text = (more + [[], []])[:2]
                for n_, (h, w_) in enumerate(list(zip(heard, text))[1:], 1):
                    j = k + n_
                    if j >= len(out) or bare(out[j][2]) != bare(w_):
                        break
                    if h is None:                    # not heard clearly: it moves by what its caption moved
                        h = out[j][0] - float(e)
                    h = max(h, out[j - 1][0] + 0.02)
                    out[j - 1][1] = min(out[j - 1][1], h) if h > out[j - 1][0] + 0.05 else out[j - 1][0] + 0.05
                    out[j][1] = h + max(0.05, min(0.6, out[j][1] - out[j][0])); out[j][0] = h
                for j in range(k + 1, len(out)):         # late words behind it never come before it
                    if out[j][0] >= out[j - 1][0]:
                        break
                    out[j][0] = out[j - 1][0] + 0.02; out[j][1] = max(out[j][1], out[j][0] + 0.05)
                for j in range(k - 1, -1, -1):           # and the words before it never after it
                    if out[j][0] <= out[j + 1][0]:
                        break
                    out[j][0] = max(0.0, out[j + 1][0] - 0.02); out[j][1] = out[j + 1][0]
            print(f"      captions re-timed word by word: {n} caption(s) moved to their word, the rest untouched")
            return [tuple(w) for w in out]
        pts = sorted((float(a), float(e)) for a, e in raw)
    except (OSError, ValueError, TypeError):
        return words
    if len(pts) < 5:
        return words
    # LEARN FROM HALF, BE JUDGED ON THE OTHER HALF. Fitting every graded point would put
    # each one exactly on its pause and the re-check would grade its own answers. Only
    # every other point moves the words; the points left out are the honest test.
    pts = pts[::2]
    def corr(t):
        if t <= pts[0][0]:
            return -pts[0][1]
        for (a0, e0), (a1, e1) in zip(pts, pts[1:]):
            if t <= a1:
                f = (t - a0) / (a1 - a0) if a1 > a0 else 0.0
                return -(e0 + f * (e1 - e0))
        return -pts[-1][1]
    out, last = [], 0.0
    for a, b, w in words:
        d = corr(a)
        na = max(last, a + d, 0.0)
        out.append((na, max(na + 0.05, b + d), w))
        last = na
    print(f"      captions re-timed word by word from {len(pts)} measured points")
    return out


def edge_words(words, cues, t_in, t_out):
    """The two whisper slips at a clip's edges, undone from the source transcript.

    18 Oct 2026, WB "What's leaching into your food": the last gate blocked a clip
    that opens and ends clean, because the caption record said it "opens mid-sentence
    on 'black colored plastic'" and "ends mid-thought on 'It says--'". The source
    reads "Kevin was right file. Black colored plastic..." and "...gets in your body.
    It says tiny shards...". whisper, reading the window alone, wrote the first word
    in lowercase, and heard the first breath of the NEXT sentence at the very cut and
    gave it a caption that sat on screen for the last 0.17s.
      TAIL  words AFTER the last full stop that start within EDGE_TAIL of the end are
            the next sentence leaking in: drop them (nobody can read 9 frames anyway).
            Only after a full stop: on the same clip "body." itself started 0.16s
            before "It", and a plain time rule cut the clip's real last word.
      HEAD  a lowercase first word that the source transcript writes capitalised
            right after a full stop is a sentence start: take the source's casing.
            A first word the source does NOT start a sentence with stays lowercase,
            so kt_qc still fails a real mid-sentence open."""
    span = t_out - t_in
    stops = [i for i, x in enumerate(words) if x[2].rstrip("\"'”)").endswith((".", "!", "?"))]
    if stops and stops[-1] < len(words) - 1 and words[stops[-1] + 1][0] >= span - EDGE_TAIL:
        words = words[:stops[-1] + 1]
    a, b, w = words[0]
    bare = re.sub(r"[^A-Za-z']", "", w)
    if bare[:1].islower() and cues:
        near = " ".join(t for s, e, t in cues if e >= t_in - 20 and s <= t_in + 5)
        if re.search(r"[.!?][\"'”)]*\s+" + re.escape(bare[:1].upper() + bare[1:]) + r"\b", near):
            words = [(a, b, w.replace(bare, bare[:1].upper() + bare[1:], 1))] + list(words[1:])
    return words


def drop_stutters(words):
    """A word said twice in a row is captioned once (4 Nov 2026): "It's it's made of glass",
    "said couldn't couldn't happen", "the the sky bridge". Kevin does stutter; a caption that shows
    it reads as damage, and kt_qc refuses it. Clean-verbatim captioning, as broadcasters do: the
    repeat is dropped and the kept word holds until the repeat ends. Never across punctuation
    ("I published it. It became") and never "that that" / "had had" / "very very" / "no no", which
    kt_qc accepts as English."""
    keep = {"that", "had", "very", "no"}
    out = []
    for a, b, w in words:
        if out:
            pa, pb, pw = out[-1]
            n0 = re.sub(r"[^a-z0-9']", "", pw.lower())
            if (n0 and n0 == re.sub(r"[^a-z0-9']", "", w.lower()) and n0 not in keep
                    and not pw.rstrip("\"'\u2019\u201d").endswith((".", ",", "!", "?", ";", ":", "-"))):
                out[-1] = (pa, max(pb, b), pw)
                continue
        out.append((a, b, w))
    return out


# THE ROOM IN THE PAUSES (16 Nov 2026). Kamay: "the sound quality is so weird ... like it is in a
# radio, a sound every time KT stops talking ... not all clips". Measured on 28 posted clips: it
# follows the SOURCE episode. Clean recordings fall 46-73 dB below his voice in a pause; a handful
# of older ones (v4tz80x, v4vdcy0, v4xs1cn, v4oml32, v4y99ab, parts of v7i67gw) only 33-38 dB -
# a low room rumble (85-300 Hz) that comes up every time he stops. Our render and the platforms
# add nothing (YouTube's and Instagram's stored sound measure the same as our file).
# For those clips only: a low cut under his voice and a SOFT downward expander that turns the
# pauses down to where a clean recording sits (measured: pause -56 -> -72, his voice unchanged to
# 0.1 dB, word tails and the short gaps between words untouched). A clean recording is left exactly as it is. KT_ROOM=off switches it off.
_ROOM_CACHE = {}


def room_filter(src, t_in, t_out):
    key = (src, round(t_in, 1), round(t_out, 1))
    if key in _ROOM_CACHE:
        return _ROOM_CACHE[key]
    out = ""
    try:
        # OFF UNLESS ASKED FOR (16 Nov 2026, the same evening). Kamay heard the cleaned clip: the noise
        # was gone but the pauses went dead - "an uncomfortable silence after he talks every time ...
        # just make it 100% original sound". Checked against Kevin's own file on Rumble, lined up to
        # the same seconds: the original has exactly these pauses (-55.9 dB there, -55.9 dB in our
        # clip) - the room noise is in his recording, and our render passes his sound through
        # untouched. So the sound stays his, as recorded. KT_ROOM=on brings this back.
        if os.environ.get("KT_ROOM", "off") == "on":
            r = subprocess.run([FFMPEG, "-hide_banner", "-ss", f"{t_in:.2f}", "-t", f"{t_out - t_in:.2f}",
                                "-i", src, "-vn", "-af",
                                "astats=metadata=1:reset=1:length=0.2,"
                                "ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-",
                                "-f", "null", "-"], capture_output=True, text=True, timeout=600)
            v = sorted(float(x.split("=")[1]) for x in r.stdout.splitlines()
                       if "RMS_level=" in x and "inf" not in x and "nan" not in x)
            if len(v) >= 20:
                floor, loud = v[int(len(v) * 0.05)], v[int(len(v) * 0.8)]
                if floor > -66.0 and loud - floor < 44.0 and loud > -40.0:
                    thr_db = min(floor + 13.0, loud - 18.0)
                    out = (f"highpass=f=85,agate=threshold={10 ** (thr_db / 20.0):.5f}:ratio=3:range=0.06"
                           f":attack=5:release=220:knee=8:detection=rms,")
                sys.stderr.write(f"  sound: pauses {floor:.0f} dB, voice {loud:.0f} dB -> "
                                 f"{'room turned down in the pauses' if out else 'left as recorded'}\n")
    except Exception as e:
        sys.stderr.write(f"  sound: not measured ({type(e).__name__}) - left as recorded\n")
    _ROOM_CACHE[key] = out
    return out


# The brand of the clip being rendered (run_series sets it). Only the wealth moments read it, because a
# render into KT_OUT (the YouTube full-screen copy) has no brand folder to read it from.
_BRAND = ""


def render(src, dest, t_in, t_out, hook, cues, cx, apply, zoom=1.0,
           hook_y=None, yt_win=None, slug=None, fix=None, shots=None,
           track=None, cuts=None, opener=None, geo=None, label=None):
    burn.MAX_CHARS = CAP_MAX          # short bursts, not subtitle lines
    if ARCHIVE and opener:
        print("      opener skipped: the archive look opens on Kevin, in the window")
        opener = None
    # Real word timings when we have them; the old estimate only as a fallback.
    import kt_words
    wkey = os.path.basename(os.path.dirname(dest)) + "/" + slug
    words = kt_words.words_for(src, t_in, t_out, wkey) if slug else []
    # WHISPER MISHEARS THE DOMAIN WORDS. 11 Sept 2026: the caption on a clip
    # ABOUT brainwaves read "AND THEY BROADCAST ON DATA." He says beta. The word
    # whisper gets wrong is reliably the one the clip is about, because it is the
    # rare technical term - so a per-clip correction map is worth more than its
    # size. Set "fix": {"data.": "beta."} on the clip in kt_series.json.
    if fix and words:
        low = {k.lower(): v for k, v in fix.items()}
        words = [(a, b, low.get(w.lower().strip(), w)) for a, b, w in words]
    # PIN THE WORDS TO THE SOUND BEFORE BREAKING THEM INTO CAPTIONS.
    # 28 Sept 2026. whisper reading a whole clip compresses filled pauses: on one clip
    # "prison" was timed at 6.06s when the speaker says it at 8.13s, and every existing
    # check passed that clip. vsc_v2_time.anchor_words reads 1.4s from each point speech
    # resumes and matches the word HEARD there, which is the only thing that recovers it.
    # Set CAPTION_ANCHOR=0 to fall back to the raw transcription times.
    if words and os.environ.get("CAPTION_ANCHOR", "1") != "0":
        try:
            import vsc_v2_time
            words = vsc_v2_time.anchor_words(src, t_in, t_out, words)
        except Exception as e:                       # never let timing polish lose a clip
            sys.stderr.write(f"      caption anchoring skipped: {type(e).__name__}: {e}\n")
    # THEN EVERY WORD ON ITS OWN SOUND (kt_align, 3 Nov 2026). Anchoring fixes the words after
    # a pause; between pauses whisper's guesses ran up to 0.68s late in fast speech. Forced
    # alignment places each known word where it sounds, refereed by the level track.
    if words and os.environ.get("CAPTION_ANCHOR", "1") != "0":
        try:
            import kt_align
            words = kt_align.align(src, t_in, t_out, words)
        except Exception as e:                       # never let timing polish lose a clip
            sys.stderr.write(f"      caption alignment skipped: {type(e).__name__}: {e}\n")
    # A MEASURED CORRECTION, NEVER A GUESS. 6 Oct 2026: clips failed the sync check
    # with every caption late by the SAME amount (median +0.64s, worst +0.69s) - a
    # constant offset, not drift. kt_batch_build re-renders such a clip once with
    # CAPTION_SHIFT = minus the measured median, and the same check judges it again.
    shift = float(os.environ.get("CAPTION_SHIFT") or 0)
    if words and shift:
        words = [(max(0.0, a + shift), max(0.0, b + shift), w) for a, b, w in words]
        print(f"      captions moved {shift:+.2f}s (measured offset)")
    words = warp_words(words, os.environ.get("CAPTION_WARP"))
    if words:
        words = edge_words(words, cues, t_in, t_out)
        words = drop_stutters(words)
        # A FULL STOP STARTS A SENTENCE (4 Nov 2026, WB Doritos: "can't stop eating it. and they" -
        # kt_qc "stray full stop"). The stop came from the better listener (kt_align), the word after
        # it from the timing pass, which writes almost no capitals.
        words = [(a, b, w[:1].upper() + w[1:]) if k and w[:1].islower()
                 and words[k - 1][2].rstrip("\"'\u2019\u201d)").endswith((".", "!", "?"))
                 and not words[k - 1][2].endswith("...") else (a, b, w)
                 for k, (a, b, w) in enumerate(words)]
    # TWO PEOPLE IN ONE SHOT: FRAME WHOEVER IS TALKING. See vsc_frame.speaker_turns.
    # It needs the final word times, because a switch may only land on the first
    # word of a sentence.
    if shots and words and cuts is not None:
        try:
            import vsc_frame as VF
            turned = VF.speaker_turns(src, t_in, t_out, shots, cuts,
                                      VF.sentence_starts(words))
            if turned != shots:
                print("      speaker turns: " + ", ".join(
                    f"{s['start']:.1f}s {s['cx']:.2f}" for s in turned))
                shots = turned
        except Exception as e:                       # never let framing polish lose a clip
            sys.stderr.write(f"      speaker turns skipped: {type(e).__name__}: {e}\n")
    ps = phrases_from_words(words) if words else burn.phrases(cues, t_in, t_out)
    word_caps = None
    if WORD and words:            # look E: what is burned is the 2-3 word captions, so that is the record
        word_caps, ps = word_ass(words, os.path.join(CARDS, (slug or "clip").replace("/", "_") + ".ass"),
                                 src, t_in, t_out, t_out - t_in)
    # KEEP A RECORD OF WHAT WAS BURNED. 16 Sept 2026: captions drifted up to
    # 9.5s ahead of the speech on seven clips, and nothing could see it - the
    # audio checks listen to the edges and a still frame cannot show timing.
    # kt_sync_check.py compares this file against the finished clip's speech.
    if apply:
        try:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            json.dump([[a, b, t] for a, b, t in ps],
                      open(os.path.splitext(dest)[0] + "__caps.json", "w"))
        except OSError:
            pass
    # geo: an explicit crop for a layout the face tracker cannot read (a podcast
    # screen with the speaker in a side panel). None = the usual tracked crop.
    ext_geo = bool(geo)
    arch = None
    if ARCHIVE:
        arch = archive_plan(src, t_in, cx, shots)
        if ext_geo and f"scale={W}:{ARCH_PIC_H}:" in geo:      # a podcast panel, already cut to the window's shape
            geo = f"{geo},{ARCH_GRADE},{ARCH_TAIL}"
        elif ext_geo:              # a hand-made 9:16 layout: the whole of it, upright, in the window
            geo = (f"{geo},scale=-2:{ARCH_PIC_H}:flags=lanczos,{ARCH_GRADE},"
                   f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color={ARCH_CANVAS},{ARCH_NOISE},setsar=1,fps=30")
        else:
            geo = arch["geo"]
            print(f"      archive window {arch['window'][0]}x{arch['window'][1]} of the source "
                  f"(x{arch['scale']:.2f}), captions at y={arch['cap_y']}")
    geo = geo or fill_crop(src, cx, zoom, shots)
    base_geo = geo
    # KEVIN'S OWN WORDS ON SCREEN ARE NEVER CUT IN HALF (kt_textsafe, 4 Nov 2026): where the source
    # shows a row of overlay letters the crop would slice, those seconds show the whole picture.
    tspans = []
    if apply and not ext_geo and not opener and os.environ.get("TEXT_SAFE", "1") != "0":
        try:
            import kt_textsafe
            sw_, sh_ = source_size(src)
            cwn = min(sh_ * 9 / 16, sw_) / zoom / sw_
            def crop_at(t, _shots=shots):
                c_ = cx
                if _shots:
                    c_ = next((sh["cx"] for sh in _shots if t < sh["end"]), _shots[-1]["cx"])
                x0 = max(0.0, min(c_ - cwn / 2, 1.0 - cwn))
                return x0, x0 + cwn
            tspans = (kt_textsafe.cut_text_spans(src, t_in, t_out, arch["crop_at"], min_h=0.034) if arch
                      else kt_textsafe.cut_text_spans(src, t_in, t_out, crop_at))
            if tspans:
                geo = archive_fit(geo, tspans) if arch else kt_textsafe.with_fit(geo, tspans)
                print("      source text kept whole (full picture): "
                      + ", ".join(f"{a:.1f}-{b:.1f}s" for a, b in tspans))
        except Exception as e:                       # framing polish never costs a clip
            sys.stderr.write(f"      text-safe framing skipped: {type(e).__name__}: {e}\n")
            tspans = []
    if arch and ARCH_PLAY and words and not word_caps:
        try:
            word_caps, ps = play_ass(words, os.path.join(CARDS, (slug or "clip").replace("/", "_") + "_play.ass"),
                                     arch, src, t_in, t_out, t_out - t_in)
            if apply:                        # the record must be what was burned (kt_sync_check reads it)
                json.dump([[a, b, t] for a, b, t in ps], open(os.path.splitext(dest)[0] + "__caps.json", "w"))
        except Exception as e:               # the calm captions are always there to fall back on
            sys.stderr.write(f"      play captions skipped: {type(e).__name__}: {e}\n")
            word_caps = None
    caps = [word_caps] if word_caps else (cinema_caption_chain(ps) if CINEMA
                                          else archive_caption_chain(ps, arch["cap_y"]) if arch
                                          else caption_chain(ps))
    # SHOW THE LABEL (kt_label, 4 Nov 2026): the product's real ingredient list, the ingredient
    # circled on the word he says it. No field, no card: this graph is byte-for-byte the old one.
    lab = None
    if label and words and apply:
        try:
            import kt_label
            info, why = kt_label.check(label)
            lt = kt_label.times(label, words, t_out - t_in) if info else None
            if not info:
                sys.stderr.write(f"      LABEL REFUSED {slug}: {why}\n")
            elif not lt:
                sys.stderr.write(f"      LABEL SKIPPED {slug}: \"{label.get('circle_on') or label['circle']}\" is not said in this clip\n")
            elif not (CINEMA or WORD):
                sys.stderr.write(f"      LABEL SKIPPED {slug}: only the cinema and word looks leave room for it\n")
            else:
                pat, lh = kt_label.frames(info, label, lt, os.path.join(CARDS, (slug or "clip").replace("/", "_") + "_label"))
                cap_top = CINEMA_CAP_Y if CINEMA else WORD_CAP_Y - 50
                lab = {"pattern": pat, "t": lt, "y": kt_label.place_y(lh, cap_top)}
                print(f"      label: {info['code']} \"{label['circle']}\" on screen {lt[0]:.1f}-{lt[3]:.1f}s, "
                      f"circled at {lt[1]:.1f}s")
                try:
                    json.dump({"label": label, "source": info, "times": lt},
                              open(os.path.splitext(dest)[0] + "__label.json", "w"), indent=1)
                except OSError:
                    pass
        except Exception as e:                       # a label never costs a clip
            sys.stderr.write(f"      LABEL SKIPPED {slug}: {type(e).__name__}: {e}\n")
            lab = None
    # THE HOOK IS A CARD, COMPOSITED - see hook_card(). persist=True (the
    # YouTube cut) still uses drawtext, because a card that never leaves would
    # cover a third of the frame for the whole video.
    hlines = [l for l in hook if l.strip()]
    cpath = os.path.join(CARDS, (slug or "hook").replace("/", "_") + ".png")
    _, _cw, _ch = hook_card(hlines, cpath)
    cy_px, soft, fit = card_y(src, t_in, _ch)
    # NO SEE-THROUGH CARD. 13 Sept 2026: on the Instagram grid the softened
    # version read as grey smudge - Kamay: "the thumbnail its off, you almost
    # cant see it." The transparency was there to spare his face, and the
    # placement above already does that job. A hook that cannot be read at
    # thumbnail size is not a hook.
    if CINEMA or WORD:             # the quiet serif label, high, no box (1 Nov 2026); bigger, as written, for E
        if CINEMA and os.environ.get("CINEMA_BOX", "on") != "off":
            card, _cw, _ch = box_label(hlines, cpath)
        else:
            card, _cw, _ch = cinema_label(hlines, cpath, upper=not WORD, size=WORD_HOOK_SIZE if WORD else 66)
        cy_px = cinema_label_y(src, t_in, _ch)
    elif arch:                     # the headline, hairlines, book line and caption shade: one still layer
        card, _cw, _ch = archive_overlay(hlines, cpath, arch["cap_y"])
        cy_px = 0
    elif fit:                      # shrink it into the gap under his chin
        card, _cw, _ch = hook_card(hlines, cpath, max_h=fit)
    else:
        card = cpath
    # EVERY CLIP FADES OUT. Kamay, 13 Sept 2026, after watching one run past
    # its last line into Kevin's own advert - which faded - "all of our clips
    # need to end slowly fading away like that one, ALL of our clips for ever
    # because its so bad when it just cuts."
    #
    # Picture and sound together. A hard cut on the last syllable is what makes
    # a clip feel like a fragment somebody sawed off; a fade is the difference
    # between an edit and an accident.
    dur = t_out - t_in
    fs = min(FADE_OUT, max(0.35, dur * 0.12))
    room = room_filter(src, t_in, t_out) if apply else ""
    if BW and not ARCHIVE:             # archive carries it in ARCH_GRADE, inside its window
        geo = f"{geo},{BW}"
    pre = ",".join([geo] + ([CINEMA_GRADE] if CINEMA else [WORD_GRADE] if WORD else []) + caps)
    # WEALTH MOMENTS (kt_broll.py, 29 Dec 2026): ~1.6 s of Kevin's real life (jet, Bentley, Dolder Grand,
    # Patek, ovations) over his running voice, under the hook card and captions. KT_ brands, half the
    # clips (test), KT_BROLL=off stops it. No moment, an opener or a label = this graph byte for byte.
    br, br_y = None, 0
    if apply and not opener and not lab and _BRAND.startswith("KT_"):
        try:
            import kt_broll
            _win = (ARCH_PIC_Y, ARCH_PIC_H) if (arch and os.environ.get("KT_BROLL_FIT") == "window") else None
            br = kt_broll.build(_BRAND, dest, dur, words, 2, W, H, window=_win)
            br_y = _win[0] if (br and _win) else 0
        except Exception as e:                       # a cutaway never costs a clip
            sys.stderr.write(f"      wealth moments skipped: {type(e).__name__}: {e}\n")
            br = None
    # THE CINEMATIC OPENER (kt_opener.py, 17 Oct 2026): a 4K shot of the hook's
    # subject for the first seconds, Kevin's voice under it, a low hit, then a
    # crossfade into Kevin. Captions and the hook card ride on top. Off unless the
    # clip carries an opener; without one this graph is byte-for-byte the old one.
    if opener:
        import kt_opener as OP
        vin = (OP.video_graph(geo, 2, opener.get("secs", OP.OPEN_SECS)) + ";"
               + "[kv0]" + (",".join(caps) or "null") + "[bg];")
        ain, asrc = OP.audio_graph(3) + ";", "[a0]"
        extra = ["-ss", f"{float(opener.get('start', 0)):.2f}", "-i", opener["path"],
                 "-i", OP.sting()]
    else:
        vin, ain, asrc, extra = f"[0:v]{pre}[bg];", "", "[0:a]", []
        if br:
            _otxt, _olab = kt_broll.overlay("g0", br[1], br_y)
            _post = ",".join(([CINEMA_GRADE] if CINEMA else [WORD_GRADE] if WORD else []) + caps) or "null"
            vin = f"[0:v]{geo}[g0];" + _otxt + f"[{_olab}]{_post}[bg];"
    fc = (vin +
          # NO FADE IN. 13 Sept 2026, Kamay: "THE HOOK HAS TO START NOT SLOWLY
          # BUT AT ONCE FROM THE VERY BEGINNING SO IF THE THUMBNAIL CHOOSES THE
          # VERY FIRST PART OF THE CLIP IT CATCHES THE HOOK." TikTok and
          # Instagram both grab a cover from the opening instant, and a card
          # easing in over a quarter of a second is half-there when they do.
          f"[1:v]format=rgba,"
          f"fade=out:st={HOOK_SECS - 0.3:.2f}:d=0.3:alpha=1[hk];"
          f"[bg][hk]overlay=x=(W-w)/2:y={cy_px}:"
          f"enable='lt(t,{HOOK_SECS})'[vv];" +
          (f"[{4 if opener else 2}:v]setpts=PTS-STARTPTS+{lab['t'][0]:.3f}/TB[lb];"
           f"[vv][lb]overlay=x=(W-w)/2:y={lab['y']}:eof_action=pass[vl];[vl]" if lab else "[vv]") +
          f"fade=t=out:st={dur - fs:.2f}:d={fs:.2f}[v];"
          f"{ain}{asrc}{room}afade=t=out:st={dur - fs:.2f}:d={fs:.2f}[a]")
    if arch:
        # The still layer stays for the whole clip and goes UNDER the captions (its shade is
        # what they are read against), so the order is: picture, layer, captions, fade.
        _otxt, _olab = kt_broll.overlay("g0", br[1], br_y) if br else ("", "")
        _bg = f"[0:v]{geo}[g0];{_otxt}[{_olab}]null[bg];" if br else f"[0:v]{geo}[bg];"
        fc = (_bg + "[1:v]format=rgba[hk];[bg][hk]overlay=0:0,"
              + ",".join(caps + [f"fade=t=out:st={dur - fs:.2f}:d={fs:.2f}"]) + "[v];"
              f"[0:a]{room}afade=t=out:st={dur - fs:.2f}:d={fs:.2f}[a]")
    vf = ["-filter_complex", fc, "-map", "[v]", "-map", "[a]"]
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-ss", f"{t_in:.2f}",
           "-t", f"{t_out - t_in:.2f}", "-i", src,
           "-loop", "1", "-framerate", "30", "-t", f"{(dur if arch else HOOK_SECS):.2f}",
           "-i", card, *extra,
           *(["-framerate", "30", "-i", lab["pattern"]] if lab else []),
           *(br[0] if br else []),
           *vf, "-c:v", "libx264", "-preset", "medium", "-crf", "17",
           "-maxrate", "12000k", "-bufsize", "24000k",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart", dest]
    if not apply:
        return len(ps)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    # --yt-only rebuilds the 59s cuts and leaves the full clips untouched, so a
    # hook fix on the YouTube side does not mean re-uploading 1.3GB of clips the
    # cloud already has.
    if "--yt-only" not in sys.argv:
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            sys.stderr.write(r.stderr[-1500:] + "\n")
            raise SystemExit(f"render failed: {dest}")

    if opener:
        # Every shot used is on record beside the clip: source, id, licence.
        try:
            meta = json.load(open(opener["path"][:-4] + ".json"))
            meta.update({"query": opener.get("query"), "start": opener.get("start", 0)})
            json.dump(meta, open(os.path.splitext(dest)[0] + "__opener.json", "w"), indent=1)
        except Exception:
            pass

    # EVERY clip gets a cover. Originally thumb() only ran inside the 59s branch,
    # so any clip already under 60 seconds got no cover at all and YouTube picked
    # its own frame - which is the exact problem covers exist to solve. Yaren's
    # 50-second clip was the one that exposed it.
    thumb(dest, prefer=main_person(shots), card=None if arch else (card, cy_px))
    # THE DESIGNED COVER (13 Nov 2026, Kamay: "the thumbnails going out posting are with the
    # background black ... make a profesional thumbnails" from Kevin as he looks in the clip).
    # Built from the clean SOURCE frame by kt_cover; it replaces __thumb.jpg (YouTube) and adds
    # __cover.jpg (Instagram's cover_url). Kamay's brands only: a visible change on Yaren's AR
    # waits for her yes. Never a reason to lose a clip.
    _brand = os.path.basename(os.path.dirname(dest))
    if os.environ.get("KT_COVER", "on") != "off" and _brand.startswith(("KT_", "MINDSET_")):
        try:
            import kt_cover
            _stem = os.path.splitext(dest)[0]
            _lines = [l for l in hook if l.strip()]
            # 28 Dec 2026 cover test: half the KT clips on a professional Kevin photo (kt_cover.look_for)
            _look = kt_cover.look_for(os.path.basename(dest)) if _brand.startswith("KT_") else "frame"
            _c = kt_cover.pro(_lines, _stem, os.path.basename(dest)) if _look == "pro" else (None, None)
            if not (_c and _c[0]):
                _look, _c = "frame", kt_cover.make(src, t_in, t_out, _lines, _stem)
            try:
                open(_stem + "__cover_look.txt", "w").write(_look)
            except OSError:
                pass
            print(f"      cover ({_look}): {os.path.basename(_c[0]) if _c and _c[0] else 'none (no frame)'}")
        except Exception as _e:
            print(f"      cover skipped: {type(_e).__name__}: {_e}")

    # The YouTube cut, only when the full clip would break the 60s rule.
    if t_out - t_in > YT_MAX:
        import kt_snap
        # yt_in/yt_out in kt_series.json override the automatic window.
        # 31 Aug 2026: yt_window picks its END from the longest pause, which is
        # usually where a thought lands - but on AR clip 06 the longest pause
        # sat mid-sentence and the cut ended on "feeling good because". Reading
        # it is the only way to see that; the numbers look identical either way.
        # So there is now a manual escape hatch for the cases a human has read
        # and disagrees with, rather than retuning detection for one clip.
        win = None if os.environ.get("NO_SIDE_CUTS") else (yt_win or yt_window(kt_snap.silences(src), t_in, t_out))
        if win:
            ys, ye = win
            # RE-TIME, do not just re-seek. drawtext timings are relative to the
            # start of the render, so reusing the full clip's chain with a later
            # -ss put every caption 37 seconds out of sync. The window gets its
            # own phrases and its own hook, generated from its own start.
            ywords = [(a, b, w) for a, b, w in words if a >= ys - t_in
                      and b <= ye - t_in] if words else []
            ywords = [(a - (ys - t_in), b - (ys - t_in), w) for a, b, w in ywords]
            yps = phrases_from_words(ywords) if ywords else burn.phrases(cues, ys, ye)
            ygeo = base_geo
            if tspans:                               # the same seconds, on this window's clock
                import kt_textsafe
                off = ys - t_in
                ysp = [(max(0.0, a - off), min(ye - ys, b - off)) for a, b in tspans
                       if b - off > 0 and a - off < ye - ys]
                ygeo = kt_textsafe.with_fit(ygeo, [x for x in ysp if x[1] - x[0] > 0.2])
            if BW and not ARCHIVE:
                ygeo = f"{ygeo},{BW}"
            # The window is often a DIFFERENT teaching from the full clip, so
            # the full clip's hook can promise something this cut never
            # delivers. hook_yt in kt_series.json overrides it where they differ.
            # PERSISTENCE OFF, 31 Aug. I made the YouTube hook stay up for the
            # whole clip so that whatever frame YouTube picked as a cover would
            # carry it. That was a workaround for a problem we then solved
            # properly - set_cover() now uploads the exact cover we choose. With
            # the cover controlled, a permanent hook buys nothing and costs a
            # lot: Kamay saw it stacked against YouTube's own auto-captions and
            # our burned captions, three layers of text at once, and said it
            # "looks like we didnt care". He is right. It clears at 3s like the
            # rest.
            _yl = [l for l in (hook_y or hook) if l.strip()][:3]
            ydraws = (([CINEMA_GRADE] + cinema_label_draw(hook_y or hook, cinema_label_y(src, ys, 78 * len(_yl) + 10))
                       + cinema_caption_chain(yps)) if CINEMA
                      else ([WORD_GRADE] + cinema_label_draw(hook_y or hook, cinema_label_y(src, ys, 100 * len(_yl) + 10),
                                                             upper=False, size=76)
                            + [word_ass(ywords, os.path.join(CARDS, (slug or "clip").replace("/", "_") + "_yt.ass"),
                                        src, ys, ye, ye - ys)[0]]) if WORD and ywords
                      else (hook_chain(hook_y or hook) + caption_chain(yps)))
            yvf = (["-vf", ",".join([ygeo] + ydraws)] if zoom >= 0.999
                   else ["-filter_complex", ygeo + "," + ",".join(ydraws)])
            yfs = min(FADE_OUT, max(0.35, (ye - ys) * 0.12))
            yvf = (yvf[:-1] + [yvf[-1] + f",fade=t=out:st={ye - ys - yfs:.2f}:"
                               f"d={yfs:.2f}"]) if yvf[0] == "-vf" else yvf
            ycmd = [FFMPEG, "-y", "-loglevel", "error", "-ss", f"{ys:.2f}",
                    "-t", f"{ye - ys:.2f}", "-i", src, *yvf,
                    "-af", f"{room}afade=t=out:st={ye - ys - yfs:.2f}:d={yfs:.2f}",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "17",
           "-maxrate", "12000k", "-bufsize", "24000k",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", yt_path(dest)]
            # THE LABEL RIDES ALONG when its whole moment is inside this window (kt_label).
            if lab and not opener and ys - t_in <= lab["t"][0] and lab["t"][3] <= ye - t_in:
                yd = ye - ys
                yfc = (f"[0:v]{ygeo},{','.join(ydraws)}[yb];"
                       f"[1:v]setpts=PTS-STARTPTS+{lab['t'][0] - (ys - t_in):.3f}/TB[lb];"
                       f"[yb][lb]overlay=x=(W-w)/2:y={lab['y']}:eof_action=pass,"
                       f"fade=t=out:st={yd - yfs:.2f}:d={yfs:.2f}[v]")
                ycmd = [FFMPEG, "-y", "-loglevel", "error", "-ss", f"{ys:.2f}",
                        "-t", f"{yd:.2f}", "-i", src, "-framerate", "30", "-i", lab["pattern"],
                        "-filter_complex", yfc, "-map", "[v]", "-map", "0:a",
                        "-af", f"{room}afade=t=out:st={yd - yfs:.2f}:d={yfs:.2f}",
                        "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                        "-maxrate", "12000k", "-bufsize", "24000k",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                        "-movflags", "+faststart", yt_path(dest)]
            if arch:
                # THE SAME LOOK, on this window's own clock: shots, captions and headline.
                yd = ye - ys
                ya = archive_plan(src, ys, cx, shots, off=ys - t_in)
                ygeo = base_geo if ext_geo else ya["geo"]
                if tspans:
                    ygeo = archive_fit(ygeo, [x for x in ysp if x[1] - x[0] > 0.2])
                ycap = arch["cap_y"] if ext_geo else ya["cap_y"]
                ycard = archive_overlay(_yl, cpath[:-4] + "_yt.png", ycap)[0]
                ycaps = archive_caption_chain(yps, ycap)
                if ARCH_PLAY and ywords:
                    try:
                        ycaps = [play_ass(ywords, os.path.join(CARDS, (slug or "clip").replace("/", "_") + "_yt_play.ass"),
                                          dict(ya if not ext_geo else arch, cap_y=ycap), src, ys, ye, ye - ys)[0]]
                    except Exception as e:
                        sys.stderr.write(f"      play captions (YouTube cut) skipped: {type(e).__name__}: {e}\n")
                yfc = (f"[0:v]{ygeo}[yb];[1:v]format=rgba[hk];[yb][hk]overlay=0:0,"
                       + ",".join(ycaps
                                  + [f"fade=t=out:st={yd - yfs:.2f}:d={yfs:.2f}"]) + "[v]")
                ycmd = [FFMPEG, "-y", "-loglevel", "error", "-ss", f"{ys:.2f}",
                        "-t", f"{yd:.2f}", "-i", src,
                        "-loop", "1", "-framerate", "30", "-t", f"{yd:.2f}", "-i", ycard,
                        "-filter_complex", yfc, "-map", "[v]", "-map", "0:a",
                        "-af", f"{room}afade=t=out:st={yd - yfs:.2f}:d={yfs:.2f}",
                        "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                        "-maxrate", "12000k", "-bufsize", "24000k",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                        "-movflags", "+faststart", yt_path(dest)]
            if opener:
                # THE YOUTUBE CUT OPENS THE SAME WAY (17 Oct 2026, Kamay: "YouTube and
                # story cuts get it too"). The story is cut from the finished clip, so
                # it inherits the opener; this window is rendered from the source.
                import kt_opener as OP
                yd = ye - ys
                yfc = (OP.video_graph(ygeo, 1, opener.get("secs", OP.OPEN_SECS)) + ";[kv0]"
                       + ",".join(ydraws) + f",fade=t=out:st={yd - yfs:.2f}:d={yfs:.2f}[v];"
                       + OP.audio_graph(2) + f";[a0]{room}afade=t=out:st={yd - yfs:.2f}:d={yfs:.2f}[a]")
                ycmd = [FFMPEG, "-y", "-loglevel", "error", "-ss", f"{ys:.2f}",
                        "-t", f"{yd:.2f}", "-i", src,
                        "-ss", f"{float(opener.get('start', 0)):.2f}", "-i", opener["path"],
                        "-i", OP.sting(), "-filter_complex", yfc, "-map", "[v]", "-map", "[a]",
                        "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                        "-maxrate", "12000k", "-bufsize", "24000k",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                        "-movflags", "+faststart", yt_path(dest)]
            ry = subprocess.run(ycmd, capture_output=True, text=True)
            if ry.returncode:
                sys.stderr.write(ry.stderr[-800:] + "\n")
            else:
                print(f"      + youtube cut {ye - ys:.0f}s (+{ys - t_in:.0f}s in)")
                thumb(yt_path(dest))

    # AND A STORY FOR EVERY CLIP, not only the ones a YouTube window fitted.
    try:
        if not os.environ.get("NO_SIDE_CUTS"):      # a trial variant needs no story or YouTube cut
            make_story(dest)
    except SystemExit:
        raise
    except Exception as e:
        sys.stderr.write(f"story cut skipped: {e}\n")
    return len(ps)


def srt_for(source):
    base = os.path.splitext(source)[0]
    p = os.path.join(TRANSCRIPTS, base + ".srt")
    if not os.path.exists(p):
        raise SystemExit(f"no transcript: {p}")
    return p


FRAMES = os.path.join(HOME, "work/frames")


def shots_for(src, t_in, t_out, slug):
    """Per-shot framing for THIS window. Cached; None if it cannot be measured.

    Kevin does not sit in the same place from one camera to the next, so the
    crop cannot either. See _x_expr for what Kamay saw when it did.
    """
    os.makedirs(FRAMES, exist_ok=True)
    tag = f"{slug}@{t_in:.2f}-{t_out:.2f}".replace("/", "_")
    cache = os.path.join(FRAMES, tag + ".json")
    if os.path.exists(cache):
        try:
            j = json.load(open(cache))
            if "cuts" in j:           # older caches lack the cuts speaker turns need
                return {"segments": j["segments"], "track": j.get("track") or [],
                        "cuts": j["cuts"]}
        except (ValueError, OSError, KeyError):
            pass
    try:
        import vsc_frame as VF
    except Exception as e:
        sys.stderr.write(f"  framing unavailable ({e}); using a fixed crop\n")
        return None
    win = os.path.join(FRAMES, tag + ".mp4")
    r = subprocess.run([FFMPEG, "-v", "error", "-y", "-ss", f"{t_in:.2f}",
                        "-t", f"{t_out - t_in:.2f}", "-i", src, "-an",
                        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24",
                        win], capture_output=True, text=True)
    if r.returncode:
        return None
    try:
        dur = VF.duration(win)
        track = VF.face_track(win, dur)
        cuts = VF.shot_cuts(win)
        segs = VF.segments(cuts, dur, track)
        # The per-second track is kept as well as the shots. The hook lives for
        # three seconds and a shot can run thirty, so a shot's AVERAGE face
        # position is the wrong number to place the card against - measured on
        # KT_POS/02 the shot average put his face at 29% of frame height while
        # in the first three seconds it was at 13%.
        json.dump({"segments": segs, "cuts": cuts,
                   "track": [list(t) if t else None for t in track]},
                  open(cache, "w"), indent=1)
        return {"segments": segs, "track": track, "cuts": cuts}
    except (Exception, SystemExit) as e:
        # SystemExit DELIBERATELY, and this cost a batch. 15 Sept 2026: the
        # fourth of four clips died on "cannot read duration" and everything
        # after it never rendered, including a whole second series.
        #
        # vsc_frame.duration() raises SystemExit when ffmpeg cannot read the
        # window it just wrote - a transient thing under load. SystemExit comes
        # off BaseException, not Exception, so this handler did not see it and
        # it went all the way out and killed the run.
        #
        # The measurement is optional by design - this function's own docstring
        # says "None if it cannot be measured", and the caller falls back to a
        # fixed crop. An optional measurement must never be able to stop the
        # work it was only meant to improve.
        sys.stderr.write(f"  framing failed ({e}); using a fixed crop\n")
        return None
    finally:
        if os.path.exists(win):
            os.remove(win)


def run_series(key, spec, apply, only):
    src = os.path.join(SRC_DIR, spec["source"])
    if not os.path.exists(src):
        print(f"  SKIP {key}: source missing")
        return 0
    cues = burn.parse_srt(srt_for(spec["source"]))
    cx = float(spec.get("cx", 0.5))
    zoom = float(spec.get("zoom", 1.0))
    brand = spec["brand"]
    global _BRAND
    _BRAND = brand
    n = 0
    for i, c in enumerate(spec["clips"], 1):
        if only and only not in c["slug"]:
            continue
        # A PUBLISHED CLIP IS FINISHED. 11 Sept 2026: a house-style change
        # re-rendered four clips that had gone out that same afternoon. Three of
        # them came back with a DIFFERENT duration in the filename, which the
        # uploader would have sent up as brand new clips - scheduled again,
        # posted again, the same video twice on every platform.
        #
        # Nothing downstream would have caught it: the files were valid, the
        # names were plausible, and the board would have looked normal.
        if c.get("locked"):
            print(f"  skip {brand}/{c['slug'][:34]} - already published")
            continue
        dur = int(round(c["out"] - c["in"]))
        name = f"{i:02d}_{c['slug']}_{dur}s.mp4"
        # Reuse the name already on disk if the slug matches. Rounding here and
        # in the original cutter can differ by a second, and a renamed file is a
        # clip the cloud has scheduled under a name that no longer exists.
        #
        # Only for real rounding drift, though. 10 Sept 2026: re-cutting six
        # clips changed their lengths by 5 to 23 seconds and every one kept its
        # old name, so a 61-second clip went on calling itself 59s. That is not
        # a stale label, it is a wrong one - Stories refuses anything past 60 -
        # and the protection above was never meant to cover a different cut.
        bdir = os.path.join(OUT_ROOT, brand)
        if os.path.isdir(bdir):
            for f in os.listdir(bdir):
                # NEVER match a YouTube cut here. It also contains the slug, so
                # reusing its name produced "..._yt59__yt59.mp4" - a cut of a cut.
                # NOR THE STORY CUT (19 Oct 2026): "_127s__story.mp4" has no "_NNs.mp4"
                # ending, so it was taken as the name and every RETIME re-render of a
                # clip over 60s wrote into the story file - the clip itself never moved
                # (WB +0.77s -> +0.77s, KT +2.18s -> +2.18s). Any "__" file is a sidecar.
                if (f.endswith(".mp4") and c["slug"] in f
                        and "__" not in f):
                    m = re.search(r"_(\d+)s\.mp4$", f)
                    if m and abs(int(m.group(1)) - dur) > 2:
                        break          # a different cut: it must be renamed
                    name = f
                    break
        dest = os.path.join(OUT_DIR or bdir, name)
        yt_win = None
        if c.get("yt_in") is not None and c.get("yt_out") is not None:
            yt_win = (float(c["yt_in"]), float(c["yt_out"]))
        frames = shots_for(src, float(c["in"]), float(c["out"]), c["slug"])
        shots = (frames or {}).get("segments") or None
        track = (frames or {}).get("track") or []
        if shots and len(shots) > 1:
            print(f"      {len(shots)} camera setup(s): "
                  + ", ".join(f"{s['cx']:.2f}" for s in shots))
        # PODCAST SCREENS (kt_layout.py, 17 Oct 2026): when Kevin sits in one panel of
        # a stream layout, crop from inside his panel, never the middle of the screen.
        lgeo = None
        if not c.get("no_layout"):
            try:
                import kt_layout
                lgeo, lwhy = (kt_layout.panel_geo_wide(src, float(c["in"]), float(c["out"]), W, ARCH_PIC_H) if ARCHIVE
                              else kt_layout.panel_geo(src, float(c["in"]), float(c["out"])))
                if lgeo:
                    print(f"      {lwhy}")
            except Exception as e:               # a measurement never costs a clip
                sys.stderr.write(f"      layout check skipped: {type(e).__name__}: {e}\n")
        # THE CINEMATIC OPENER (kt_opener.py): the plan names the shot ("opener":
        # "basketball hoop net"); no key, no match or no field = the clip as before.
        op = None
        # OPENER_LIVE=on (repo variable) once Kamay approved the first automatic one;
        # until then only preview (test) plans get openers (OPENER_PREVIEW, build_shard).
        live = os.environ.get("OPENER_LIVE") == "on" or os.environ.get("OPENER_PREVIEW") == "1"
        if c.get("opener") and apply and live:
            try:
                import kt_opener
                op = kt_opener.pick(str(c["opener"]))
            except Exception as e:
                sys.stderr.write(f"      opener skipped: {type(e).__name__}: {e}\n")
        # RE-AIMED CROP (1 Nov 2026, kt_batch_build REAIM): the posted frame missed the speaker,
        # so this one render crops a fixed window centred on where the source shows the face.
        if os.environ.get("CROP_CX"):
            cx, shots, track, lgeo = float(os.environ["CROP_CX"]), None, [], None
            print(f"      crop re-aimed at x={cx:.2f}")
        # TRIAL VARIANT (1 Nov 2026): the same clip with only the hook changed (build_shard).
        hook = os.environ["HOOK_OVERRIDE"].split("|") if os.environ.get("HOOK_OVERRIDE") else c["hook"]
        bursts = render(src, dest, c["in"], c["out"], hook, cues,
                        cx, apply, zoom, c.get("hook_yt"), yt_win,
                        c["slug"], c.get("fix"), shots, track,
                        (frames or {}).get("cuts"), opener=op, geo=lgeo, label=c.get("label"))
        print(f"  {'rendered' if apply else 'plan'} {brand}/{name}  "
              f"{bursts} bursts  hook={' / '.join(hook[:2])}")
        n += 1
    return n


def _lint_hooks(series=None):
    """Refuse to render if any hook breaks the rule. See kt_hooks.py.

    5 Sept 2026: the hooks were rewritten from riddles to plain promises once.
    Once is not a rule. This makes the renderer the place the rule is kept, so
    a clever hook cannot reach a phone without someone deliberately overriding
    it with --no-lint.
    """
    import subprocess
    if "--no-lint" in sys.argv:
        return
    # NOTHING RE-CUTS A PUBLISHED CLIP. Refreshed from the cloud every run,
    # because a flag set by hand goes stale and fifteen live clips were being
    # rewritten by re-renders before anyone noticed.
    try:
        import kt_lock
        n = kt_lock.sync()
        if n:
            print(f"  locked {n} clip(s) the cloud says are already published")
    except Exception as e:
        sys.stderr.write(f"  lock sync failed: {e}\n")
    # SCOPED TO WHAT IS BEING BUILT. 11 Sept 2026 the limit went from three
    # lines to two, and thirty clips in series nobody is rendering - including
    # Yaren's, whose hook rule is deliberately the inverse of Kamay's - started
    # blocking every render behind them. A gate that stops unrelated work is a
    # gate people disable.
    cmd = [sys.executable, os.path.join(HOME, "kt_hooks.py"), "--strict"]
    if series:
        cmd += ["--series", series]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(r.stdout[-2000:])
        sys.exit("render refused: a hook breaks the rule (--no-lint to override)")
    # AND NO CLIP RUNS INTO KEVIN'S ADVERT. See kt_ads.py. The advert marks
    # where the teaching ended, so passing it is always wrong.
    r = subprocess.run([sys.executable, os.path.join(HOME, "kt_ads.py"),
                        "--strict"], capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(r.stdout[-1200:])
        sys.exit("render refused: a clip runs past the teaching into the advert")

    # AND NO SOURCE IS CUT FOR TWO PEOPLE. See kt_fence.py.
    r = subprocess.run([sys.executable, os.path.join(HOME, "kt_fence.py"),
                        "--strict"], capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(r.stdout[-1500:])
        sys.exit("render refused: a source video is cut for both people")


def main():
    args = [a for a in sys.argv[1:]]
    _lint_hooks(next((a for a in args if not a.startswith("-")), None))
    apply = "--apply" in args
    only = None
    if "--only" in args:
        only = args[args.index("--only") + 1]
    keys = [a for a in args if not a.startswith("--")
            and (not only or a != only)]
    data = json.load(open(SERIES))
    if "--all" in args:
        keys = list(data)
    if not keys:
        raise SystemExit(__doc__)
    total = 0
    for k in keys:
        if k not in data:
            raise SystemExit(f"no such series: {k}")
        print(f"{k}  ({data[k]['brand']})")
        total += run_series(k, data[k], apply, only)
    print(f"\n{total} clip(s) {'rendered' if apply else 'planned'}"
          f"{'' if apply else ' - add --apply'}")


if __name__ == "__main__":
    main()
