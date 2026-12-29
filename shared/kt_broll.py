"""WEALTH MOMENTS (29 Dec 2026). Kamay, 28 Dec: "create a library of images and short little video moments
of KT living his wealthy life to add to the clips" - his "Yes, start it".

While Kevin talks, the picture cuts away for about 1.6 seconds to real footage of his life (private jet,
Bentley, Dolder Grand, Patek Philippe, gala, standing ovations) and comes back to him. Only the PICTURE
changes: his voice keeps running under it, so no thought is ever cut. The hook card, the headline and the
captions stay on top of the cutaway.

Rules this keeps (Kamay's): real Kevin footage only, never AI; professional footage, never stills cut from
his YouTube talks; free tools; protect what works.
  - The footage is the Telegram gold set (factory/TELEGRAM_GOLD.md): Kevin's own official channel, stored
    encrypted in the 'sources' release. Only files 1040 px wide and up are listed here (the 464x848 ones
    are under the 720p bar). The spans were picked from contact sheets (factory/broll_preview.py): no
    burned-in text, no end cards, no other brand's logo. Planners still skip these files ('library').
  - KT_ brands only (Kamay's). Never AR_ (Yaren's brand), never a member's brand.
  - A TEST FIRST, like the cover test: half the KT clips (a stable hash of the file name, salted so it is
    independent of the cover test's half) get cutaways; the other half stay as before. Each clip with
    cutaways gets <clip>__broll.json beside it. See factory/BROLL_TEST.md for the read.
  - Off switch: KT_BROLL=off (repo variable or env). KT_BROLL=all gives every KT clip cutaways.
  - Anything missing (no key, no download, an ffmpeg-less machine) = no cutaway and the clip exactly as
    before. A cutaway is never a reason to lose a clip.
"""
import hashlib
import json
import os
import subprocess

# (video id, start second inside it, what it shows). Each moment runs SECS from its start.
LIB = [
    ("vtg69cd10b3", 3.2, "Kevin steps off his private jet"),
    ("vtg53a0d45f", 0.4, "black Bentley convertible at the mansion"),
    ("vtge9dc4241", 1.0, "The Dolder Grand at night, white G-wagon"),
    ("vtgc6426d27", 3.6, "Kevin's KT luggage on the tarmac"),
    ("vtg05e28084", 14.6, "Kevin choosing at Patek Philippe"),
    ("vtge834b437", 2.6, "Kevin on stage, the room on its feet"),
    ("vtg968062b8", 3.0, "gold classic sedan beside the jet"),
    ("vtge9dc4241", 14.3, "Kevin in a suit beside a yellow Ferrari"),
    ("vtg280ff4b0", 5.3, "gala ballroom under the chandeliers"),
    ("vtgc6426d27", 8.5, "Kevin boards the private jet"),
    ("vtg53a0d45f", 2.7, "Bentley grille, close"),
    ("vtg24510523", 2.1, "Kevin reading on the private jet"),
    ("vtg05e28084", 4.2, "Kevin driving his vintage Fiat Spider"),
    ("vtg32ba4a8a", 25.5, "standing ovation, Palmer House ballroom"),
    ("vtge9dc4241", 20.8, "Kevin at The Dolder Grand"),
    ("vtgc6426d27", 0.3, "private jet and luggage on the tarmac"),
    ("vtg05e28084", 11.6, "gold watch, Patek Philippe"),
    ("vtge834b437", 8.3, "Kevin points to the standing crowd"),
    ("vtg69cd10b3", 5.0, "Kevin walks from the jet stairs"),
    ("vtg968062b8", 8.6, "Kevin at the jets on the tarmac"),
    ("vtgc6426d27", 13.0, "Kevin steps into his Escalade"),
    ("vtge9dc4241", 7.0, "The Dolder Grand lobby"),
    ("vtg280ff4b0", 12.0, "gala guests in tuxedos"),
    ("vtg05e28084", 7.6, "Patek Philippe salon"),
    ("vtgc6426d27", 6.4, "Kevin beside the jet, panama hat"),
]
SECS = 1.6            # long enough to register, short enough to stay a glimpse
FIRST = 5.5           # never inside the opening hook (HOOK_SECS 4.5) - the first seconds are Kevin
TAIL = 4.0            # never in the last seconds: the clip ends on Kevin and fades out
EVERY = 16.0          # about one moment every 16 seconds, at most 4 in a clip
CACHE = "/tmp/broll"


def mode():
    return (os.environ.get("KT_BROLL") or "off").strip().lower()   # "test" once the test render passed


def arm(name):
    """'broll' or 'plain' for a clip file name (half and half, stable)."""
    if mode() == "all":
        return "broll"
    h = int(hashlib.sha1(("broll:" + os.path.basename(name)).encode()).hexdigest(), 16)
    return "broll" if h % 2 else "plain"


def wanted(brand, name):
    if mode() == "off" or not str(brand or "").startswith("KT_"):
        return False
    return arm(name) == "broll"


def gate_times(dur):
    """The moments the face gates sample in the finished file (kt_batch_build.speaker_in_frame and
    kevin_share). A cutaway stays clear of them, so those gates keep judging Kevin, as they always did."""
    ts = [0.5, 1.5] + [dur * x for x in (0.3, 0.5, 0.7, 0.9)]
    ts += [1.0 + (dur - 2.0) * k / 7 for k in range(8)]
    return ts


def plan(name, dur, words):
    """[(start, end, lib entry)] in clip seconds. Each cutaway starts on the first sound of one of
    Kevin's words, so the change lands on his rhythm."""
    room = dur - FIRST - TAIL
    if room < SECS + 2:
        return []
    n = max(1, min(4, int(round(room / EVERY))))
    starts = sorted({round(a, 2) for a, _b, _w in (words or []) if FIRST <= a <= dur - TAIL - SECS})
    bad = gate_times(dur)
    clear = lambda s: all(not (s - 0.4 <= t <= s + SECS + 0.4) for t in bad)
    h = int(hashlib.sha1(os.path.basename(name).encode()).hexdigest(), 16)
    out, used = [], set()
    for i in range(n):
        target = FIRST + room * (i + 0.5) / n
        cands = [s for s in starts if clear(s) and abs(s - target) <= EVERY / 2]
        if not cands:              # no word start fits: try a plain grid near the target
            cands = [round(target + d, 2) for d in (0, -1, 1, -2, 2, -3, 3)
                     if FIRST <= target + d <= dur - TAIL - SECS and clear(target + d)]
        cands = [s for s in cands if all(abs(s - o[0]) >= SECS + 3 for o in out)]
        if not cands:
            continue
        s = min(cands, key=lambda x: abs(x - target))
        for k in range(len(LIB)):          # a different video each time in one clip
            e = LIB[(h + i * 7 + k) % len(LIB)]
            if e[0] not in used:
                used.add(e[0])
                out.append((s, round(s + SECS, 2), e))
                break
    return sorted(out)


def fetch(vid):
    """The decrypted gold video, or None. Same storage and key as every source (transcribe.fetch_source)."""
    mp4 = os.path.join(CACHE, f"{vid}.mp4")
    if os.path.exists(mp4) and os.path.getsize(mp4) > 10000:
        return mp4
    if not os.environ.get("FACTORY_KEY"):
        return None
    os.makedirs(CACHE, exist_ok=True)
    repo = os.environ.get("GITHUB_REPOSITORY", "kamaycampos/kt-machine")
    gh = os.path.expanduser("~/Kamay/bin/gh")
    gh = gh if os.path.exists(gh) else "gh"
    try:
        r = subprocess.run([gh, "release", "download", "sources", "-R", repo, "-p", f"{vid}.mp4.enc",
                            "-D", CACHE, "--clobber"], capture_output=True, text=True, timeout=300)
        enc = os.path.join(CACHE, f"{vid}.mp4.enc")
        if r.returncode or not os.path.exists(enc):
            return None
        r = subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-d", "-pass", "env:FACTORY_KEY",
                            "-in", enc, "-out", mp4], capture_output=True, text=True, timeout=300)
        os.remove(enc)
        return mp4 if r.returncode == 0 and os.path.exists(mp4) else None
    except Exception:
        return None


def build(brand, dest, dur, words, first_input, W=1080, H=1920, window=None):
    """None, or (ffmpeg input args, filter steps) for this clip.
    filter steps: [(input index, start, end, chain for that input)] - the caller overlays each
    [k:v]chain onto the picture between start and end, under the hook card and the captions.
    window: (y, h) puts the moment inside the archive picture band instead of the whole phone."""
    name = os.path.basename(dest)
    if not wanted(brand, name):
        return None
    cuts = plan(name, dur, words)
    got = []
    for s, e, ent in cuts:
        p = fetch(ent[0])
        if p:
            got.append((s, e, ent, p))
    if not got:
        return None
    args, steps = [], []
    for i, (s, e, ent, p) in enumerate(got):
        args += ["-ss", f"{ent[1]:.2f}", "-t", f"{SECS + 0.2:.2f}", "-i", p]
        if window:
            fit = (f"scale={W}:-2:flags=lanczos,crop={W}:{window[1]}:0:(ih-{window[1]})/2")
        else:
            fit = (f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H}")
        # a 0.12 s dissolve each way: a cut, but a smooth one
        chain = (f"{fit},setsar=1,fps=30,format=yuva420p,"
                 f"fade=in:st=0:d=0.12:alpha=1,fade=out:st={SECS - 0.12:.2f}:d=0.12:alpha=1,"
                 f"setpts=PTS-STARTPTS+{s:.3f}/TB")
        steps.append((first_input + i, s, e, chain))
    try:
        json.dump({"arm": "broll", "mode": mode(), "window": bool(window),
                   "cuts": [{"at": s, "to": e, "video": ent[0], "from": ent[1], "shows": ent[2]}
                            for s, e, ent, _p in got]},
                  open(os.path.splitext(dest)[0] + "__broll.json", "w"), indent=1)
    except OSError:
        pass
    print("      wealth moments: " + ", ".join(f"{s:.1f}s {ent[2]}" for s, _e, ent, _p in got))
    return args, steps


def overlay(label_in, steps, y=0, tag="br"):
    """Filter text that lays each moment over label_in; returns (text, output label)."""
    txt, cur = "", label_in
    for n, (k, s, e, chain) in enumerate(steps):
        txt += (f"[{k}:v]{chain}[{tag}{n}];"
                f"[{cur}][{tag}{n}]overlay=x=0:y={y}:eof_action=pass:enable='between(t,{s:.3f},{e:.3f})'[{tag}o{n}];")
        cur = f"{tag}o{n}"
    return txt, cur
