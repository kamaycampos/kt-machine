#!/usr/bin/env python3
"""KTSEVA LAB (16 Dec 2026): sample reaction clips for the new KtSeva brand, at $0.

Kamay, 16 Dec: "make content of me reacting with a nicer background that looks 100% real or a AI
woman that reacts kt clips for a new brand KtSeva".

This proves the AI-woman style end to end, on free public Hugging Face Spaces (factory/scene_gen.py):
  1. one still of a real-looking woman on her couch at night (FLUX schnell)
  2. a few short reactions from that same still (Wan 2.2 image-to-video): listening, surprise, nod, laugh
  3. a split screen: the KT clip's title and Kevin on top, the woman reacting below, Kevin's sound
Nothing is queued or posted. Files go to the 'previews' release as ktseva_*.

    python factory/ktseva_lab.py OUTDIR KT_CLIP_URL [SECONDS]
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
import scene_gen as sg  # noqa: E402

ROOM = ("Candid photo taken at night on an iPhone, a real {who}, sitting on an old comfy couch in a warm, cozy, "
        "lived-in living room, framed from the waist up in the centre of the frame, her face and eyes turned slightly "
        "to her left, looking past the camera at a TV we cannot see (no TV in the picture), lit by its soft cool "
        "glow, relaxed and attentive, lips gently closed. A floor lamp with a linen "
        "shade glows warm amber behind her, a knit blanket, two cushions, a mug on a side table, deep cozy shadows. "
        "Natural skin texture with pores, natural phone noise, unstaged, a real person at home, not a model, not a "
        "render, not CGI, not 3D, no text, no watermark.")

WOMEN = {
    "a": "woman in her early thirties with long dark wavy hair, wearing an oversized cream knit sweater",
    "b": "woman in her late thirties with shoulder-length light brown hair, wearing a soft grey hoodie",
}

STILL = ("Her lips stay closed the whole time, she does not talk, the camera is completely still, natural subtle "
         "movement, a real person.")
# Lightning Wan makes tongues and talking mouths when a mouth is asked to move: every reaction keeps the
# lips closed and the hands away from the face (16 Dec 2026, first run).
sg.NEG = sg.NEG + ", tongue, open mouth, talking, singing, licking lips, hand near mouth, looking at camera"
REACTIONS = [
    ("listen", "She keeps watching the TV off to her left, blinks naturally and slowly nods twice, breathing softly. "
               + STILL),
    ("wow", "She keeps watching the TV off to her left, her eyebrows rise and her eyes widen in surprise, she leans "
            "forward a little, impressed. " + STILL),
    ("agree", "She keeps watching the TV off to her left, tilts her head thinking, then nods firmly in agreement with a "
              "knowing closed-lip smile. " + STILL),
    ("smile", "She keeps watching the TV off to her left and a warm genuine closed-lip smile spreads across her face, "
              "she chuckles silently, her shoulders move. " + STILL),
]


def sh(*a):
    print("$", " ".join(a)[:200], flush=True)
    subprocess.run(a, check=True)


def dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", p]).decode().strip())


def woman_still(key, out):
    def go():
        o = sg._call(sg.IMAGE_SPACES[0], "infer", [ROOM.format(who=WOMEN[key]), 0, True, 1024, 1024, 4], timeout=240)
        return sg._save(sg._urls(o, "(?:webp|png|jpg|jpeg)")[0], out)
    return sg._try(go, "still " + key, tries=3)


def compose(kt, reacts, out, seconds):
    """1080x1920: KT title + Kevin (y 400-1290 of the KT clip) on top, the woman below (1080x1030)."""
    parts = []
    for r in reacts:                     # each reaction, scaled to the lower panel
        p = r + ".panel.mp4"
        sh("ffmpeg", "-v", "error", "-y", "-i", r, "-vf",
           "scale=1080:1030:force_original_aspect_ratio=increase,crop=1080:1030,fps=30,format=yuv420p",
           "-an", "-c:v", "libx264", "-crf", "18", p)
        parts.append(p)
    seq, total, i = [], 0.0, 0
    while total < seconds + 1:          # cycle the reactions until the panel covers the clip
        seq.append(parts[i % len(parts)])
        total += dur(parts[i % len(parts)]) - 0.4
        i += 1
    # chain with short crossfades so each cut is soft
    inputs, filt, last, off = [], [], "0:v", 0.0
    for p in seq:
        inputs += ["-i", p]
    for k in range(1, len(seq)):
        off += dur(seq[k - 1]) - 0.4
        filt.append(f"[{last}][{k}:v]xfade=transition=fade:duration=0.4:offset={off:.2f}[x{k}]")
        last = f"x{k}"
    panel = out + ".lower.mp4"
    sh("ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(filt) if filt else "null",
       *(["-map", f"[{last}]"] if filt else []), "-t", str(seconds), "-c:v", "libx264", "-crf", "18", panel)
    sh("ffmpeg", "-v", "error", "-y", "-t", str(seconds), "-i", kt, "-i", panel, "-filter_complex",
       "[0:v]crop=1080:890:0:400[top];[1:v]scale=1080:1030[bot];[top][bot]vstack=inputs=2,format=yuv420p[v]",
       "-map", "[v]", "-map", "0:a", "-t", str(seconds), "-c:v", "libx264", "-crf", "20", "-c:a", "aac",
       "-b:a", "160k", "-movflags", "+faststart", out)


def main():
    outdir, kt_url = sys.argv[1], sys.argv[2]
    seconds = float(sys.argv[3]) if len(sys.argv) > 3 else 30
    os.makedirs(outdir, exist_ok=True)
    kt = os.path.join(outdir, "kt_src.mp4")
    sh("curl", "-sL", "-o", kt, kt_url)
    report = {}
    for key in WOMEN:
        still = os.path.join(outdir, f"ktseva_woman_{key}.jpg")
        src = still + ".src"
        if not woman_still(key, src):
            report[key] = "no still"
            continue
        sh("ffmpeg", "-v", "error", "-y", "-i", src, still)
        reacts = []
        for name, motion in REACTIONS:
            dest = os.path.join(outdir, f"ktseva_{key}_{name}.mp4")
            if sg.animate(still, motion, dest, seconds=4.0):
                reacts.append(dest)
        report[key] = [os.path.basename(r) for r in reacts]
        if reacts:
            compose(kt, reacts, os.path.join(outdir, f"ktseva_sample_{key}.mp4"), seconds)
    print(json.dumps(report, indent=1))
    for f in os.listdir(outdir):        # only what Kamay should look at goes to the release
        if f.endswith((".panel.mp4", ".lower.mp4", ".src")) or f == "kt_src.mp4":
            os.remove(os.path.join(outdir, f))


if __name__ == "__main__":
    main()
