#!/usr/bin/env python3
"""WEALTH MOMENTS, proved on a real clip before any live render uses them (29 Dec 2026).

Renders one real KT clip twice with KT_BROLL=all - the archive look Instagram gets and the full-screen
copy (cinema) TikTok/YouTube get - under a test brand folder, then runs the same gates the factory runs
(face present, it is Kevin, kt_qc) and puts the clips, their __broll.json and a frame strip of every
cutaway in the 'previews' release. Never queued, never posted.

    python factory/broll_test.py <vid> <in> <out> "<hook line 1|line 2>" <slug>
"""
import glob, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
K = os.path.expanduser("~/Kamay")
sys.path.insert(0, K)
sys.path.append(HERE)
from transcribe import fetch_source  # noqa: E402

vid, a, b, hook, slug = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4], sys.argv[5]
OUT = "/tmp/previews"
os.makedirs(OUT, exist_ok=True)
fetch_source(vid)
srt = os.path.join(K, "transcripts", f"{vid}.srt")
if not os.path.exists(srt):
    subprocess.run(["gh", "release", "download", "sources", "-p", f"{vid}.srt.enc", "-D", "/tmp", "--clobber"])
    for kname in ("TRANSCRIPT_KEY", "FACTORY_KEY"):
        if subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-pass", f"env:{kname}",
                           "-in", f"/tmp/{vid}.srt.enc", "-out", srt]).returncode == 0:
            break
import kt_lock  # noqa: E402
print("lock:", kt_lock.sync())
sp = os.path.join(K, "kt_series.json")
series = json.load(open(sp))
series["BROLLTEST"] = {"source": f"{vid}.mp4", "brand": "KT_BROLLTEST", "note": "wealth moments test",
                       "clips": [{"slug": slug, "in": a, "out": b, "hook": [x for x in hook.split("|") if x]}]}
json.dump(series, open(sp, "w"), indent=1)

import kt_batch_build as B  # noqa: E402
import kt_qc  # noqa: E402
FF = os.path.join(K, "bin", "ffmpeg")
report = []
# each look twice: with the moments, and the control without them (same machine, same words), so any
# gate result can be told apart from the cutaways
LOOKS = (os.environ.get("BROLL_TEST_LOOKS") or "archive,cinema").split(",")
for look, head, br in [x for x in (("archive", "box", "all"), ("archive", "box", "off"), ("cinema", "", "all"),
                                   ("cinema", "", "off")) if x[0] in LOOKS]:
    tag = look + ("" if br == "all" else "_control")
    od = f"/tmp/brtest/{tag}"
    os.makedirs(od, exist_ok=True)
    env = dict(os.environ, KT_LOOK=look, KT_HEAD=head, KT_BROLL=br, KT_OUT=od, NO_SIDE_CUTS="1")
    r = subprocess.run([sys.executable, os.path.join(K, "kt_render.py"), "BROLLTEST", "--apply", "--only", slug]
                       + (["--no-lint"] if look == "cinema" else []),   # a test: the hook lint is not what is tested
                       cwd=K, env=env, capture_output=True, text=True)
    print(r.stdout[-3000:], r.stderr[-3000:])
    mp4 = [f for f in glob.glob(f"{od}/*.mp4") if "__" not in os.path.basename(f)]
    if not mp4:
        report.append(f"{tag}: NO CLIP\n  " + (r.stderr[-1500:] + r.stdout[-800:]).replace("\n", "\n  "))
        continue
    mp4 = mp4[0]
    side = mp4[:-4] + "__broll.json"
    cuts = json.load(open(side))["cuts"] if os.path.exists(side) else []
    seen = B.speaker_in_frame(mp4)
    kv = B.kevin_share(mp4)
    v, why = kt_qc.check(mp4)
    report.append(f"{tag}: {len(cuts)} moment(s) {[(c['at'], c['shows']) for c in cuts]} | face gate {seen} | "
                  f"Kevin share {kv} | kt_qc {v} {why[:3]}")
    if br == "off":
        continue
    shutil.copy(mp4, f"{OUT}/BROLL_TEST_{look}.mp4")
    if os.path.exists(side):
        shutil.copy(side, f"{OUT}/BROLL_TEST_{look}__broll.json")
    # strip: before, inside and after each moment
    ts = []
    for c in cuts:
        ts += [c["at"] - 0.6, c["at"] + 0.4, c["at"] + 1.1, c["to"] + 0.5]
    frames = []
    for i, t in enumerate(ts):
        f = f"/tmp/brtest/{look}_{i}.jpg"
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", mp4, "-frames:v", "1",
                        "-vf", "scale=270:480", f])
        if os.path.exists(f):
            frames.append(f)
    if frames:
        from PIL import Image
        s = Image.new("RGB", (270 * 4, 480 * ((len(frames) + 3) // 4)), "black")
        for i, f in enumerate(frames):
            s.paste(Image.open(f), ((i % 4) * 270, (i // 4) * 480))
        s.save(f"{OUT}/BROLL_TEST_{look}_strip.jpg", quality=82)
open(f"{OUT}/BROLL_TEST_report.txt", "w").write("\n".join(report) + "\n")
print("\n".join(report))
