"""THE VAULT: Kevin's own 2009-2012 radio shows, on camera (30 Dec 2026).

WHY. Kamay: "it should never go completely empty ... the factory itself should have a system, built in, that knows and has
a complete knowledge and library of what is available for clipping, so it never runs out." Rumble holds ~410 of these
shows (~210 hours: food, water, sugar, labels, the FDA) and the factory had skipped every one: the catalogue calls
them 360p. The files are 640x480. Cleaned (noise out, scaled, edges sharpened) they fill the phone in WB's own look.

WHAT. rumble_stock.py takes `need()` of them a run, money and mind titles first. prepare() cleans one and marks every stretch
where the voice is NOT Kevin's (phone guests, callers): the planner never offers those seconds, so nobody else's
words can go out as his. Measured on 4 shows: Kevin 82-97, a phone guest 60-70 (assets/kevin_voice.npy).

KT (31 Dec 2026, Kamay: "open the gates of all"): takes only shows with no health word in the title; those are WB's.

SWITCH. Repository variable VAULT: "on" = clips are planned from them; anything else = stocked and read, never planned.
"""
import json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
# KAMAY'S OWN TWO FACTORIES ONLY (30 Dec 2026: "make it only for my own factory, not all affiliates factory"). The kit never
# ships this file; if a copy ever carries it, everything here stays shut. kit_test.py refuses a kit that contains it.
MINE = os.environ.get("GITHUB_REPOSITORY", "") in ("", "kamaycampos/kt-machine", "kamaycampos/wb-factory")
ON = MINE and os.environ.get("VAULT", "") == "on"
STEP, KEVIN = 8, .79
LANE = re.compile(r"health|natural|cure|food|eat|diet|weight|water|vitamin|drug|pharma|fda|doctor|disease|organic|sleep|"
                  r"supplement|remed|sugar|corn|syrup|beef|milk|vinegar|aspartame|mcdonald|tomato|salt|magnesium|allerg|"
                  r"calcium|soda|metabol|exercise|walk|juice|fast(?:ing)?\b", re.I)
sys.path[:0] = [HERE]
from kt_lane import KT_LANE  # noqa: E402
vid = lambda u: (re.search(r"/(v[a-z0-9]+)-", u) or [None, ""])[1]
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())[:60]


def shelf(cat, idx):
    """Every vault show not in the factory yet, KT-lane titles first."""
    seen, out = {norm(e.get("title", "")) for e in idx.values()}, []
    for u, e in cat.items():
        t = norm(e["title"])
        if LANE.search(e["title"]):
            continue
        if e["short"] or e["dur"] < 480 or not 0 < (e.get("height") or 0) < 720 or vid(u) in idx or t in seen:
            continue
        seen.add(t); out.append((u, e))
    return sorted(out, key=lambda x: -len(set(m[0].lower() for m in KT_LANE.finditer(x[1]["title"]))))


def need(idx):
    """How many shows to bring in now: early, long before anything is short."""
    if not MINE:
        return 0
    here = [e for e in idx.values() if e.get("vault") and e.get("status") == "stocked"]
    if not ON:
        return 0
    try:
        unread = json.load(open(os.path.join(ROOT, "state", "library.json")))["unread"]
    except (OSError, ValueError, KeyError):
        unread = 0
    return 12 if unread < 200 else 6 if unread < 400 else 0


def not_kevin(wavfile):
    """[[from, to], ...] seconds where he is not the one talking."""
    import wave
    import numpy as np
    sys.path[:0] = [os.path.join(ROOT, "shared")]
    import vsc_frame as V
    enc = V._Voices(os.path.join(HERE, "assets", "voice_encoder.npz")); ref = np.load(os.path.join(HERE, "assets", "kevin_voice.npy"))
    w = wave.open(wavfile); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    out = []
    with np.errstate(all="ignore"):
        for t in range(0, max(1, len(x) // 16000 - STEP + 1), STEP):
            s = x[t * 16000:(t + STEP) * 16000]
            if float(np.sqrt((s ** 2).mean())) < .01 or float(ref @ enc.embed(s)) < KEVIN:
                out.append([t, t + STEP]) if not out or out[-1][1] < t else out[-1].__setitem__(1, t + STEP)
    return out


def prepare(mp4):
    """Cleans the show in place to 1080 lines. Returns the stretches that are not Kevin, or None when it failed."""
    wav, new = mp4[:-4] + ".v.wav", mp4[:-4] + ".v.mp4"
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mp4, "-ar", "16000", "-ac", "1", wav], check=True)
        spans = not_kevin(wav)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mp4, "-vf", "hqdn3d=2:1.5:4:4,scale=-2:1080:flags=lanczos,cas=0.6",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "copy", new], check=True)
        os.replace(new, mp4)
        return spans
    except (subprocess.CalledProcessError, OSError, ValueError) as x:
        print(f"    vault: not prepared ({type(x).__name__}: {x})")
        return None
    finally:
        for f in (wav, new):
            if os.path.exists(f):
                os.remove(f)


# BLACK AND WHITE (Kamay, 30 Dec 2026: "Every clip from the 2009-2012 shows goes black and white"). The look itself is BW in
# shared/kt_render.py; it is drawn on the picture before the captions, so captions and hook keep their colours.
def black_white(vid, idx=None):
    """Clips of a vault show come out black and white. Any other show is left alone. True = black and white."""
    if not MINE:
        return False
    if idx is None:
        # the stocker re-saves this list while clips build: for a second or two it is not there (31 Dec 2026: one KT
        # build stopped on it). Ask again for up to two minutes.
        import time
        for n in range(12):
            subprocess.run(["gh", "release", "download", "sources", "-R", os.environ.get("GITHUB_REPOSITORY", ""), "-p",
                            "sources_index.json", "-D", "/tmp", "--clobber"], capture_output=True)
            try:
                idx = json.load(open("/tmp/sources_index.json"))
                break
            except (OSError, ValueError):
                time.sleep(10 if n < 11 else 0)
        else:
            raise SystemExit("vault: the show list could not be read - this build is tried again on the next run")
    if not (idx.get(vid) or {}).get("vault"):
        return False
    os.environ["KT_BW"] = "1"
    print(f"vault: {vid} is one of Kevin's old shows - black and white")
    return True
