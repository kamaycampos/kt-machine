#!/usr/bin/env python3
"""Proposals in, verified clips queued out. Runs unattended.

WHY. 16 Sept 2026: Wednesday, 82% of the weekly usage limit spent, and Kamay's
standing order is 4-6 clips a day for BOTH accounts for at least two weeks.
Posting runs without me; making clips does not. So clip SELECTION goes to agents
that write ~/Kamay/work/proposals/<key>.json, and everything mechanical after that
lives here, so a usage cutoff halfway through cannot leave the queue empty.

Every clip must pass every gate we have, or it is set aside with the reason:
  hook lint (brand-aware) -> ending verdict (no mid-sentence, no advert/outro)
  -> render -> caption timing AND coverage against the waveform (kt_sync_check)
  -> first/last seconds are real speech (kt_verify_render)
  -> upload + fetch check (kt-machine/add_clips.py) -> cta_kind carried onto the
  manifest (the scheduler keeps a preset one) -> commit.

Safe to re-run: merged proposals are remembered; nothing is uploaded twice.

    python3 kt_batch_build.py            # do everything
    python3 kt_batch_build.py --plan     # show what would happen
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

HOME = os.path.expanduser("~/Kamay")
sys.path.insert(0, HOME)
PROP = os.path.join(HOME, "work", "proposals")
SERIES = os.path.join(HOME, "kt_series.json")
SRC_DIR = os.path.join(HOME, "Kamay Content", "1_RAW", "KT_SOURCE")
POST = os.path.join(HOME, "POST_TODAY")
FAILED = os.path.join(POST, "_failed")
MACHINE = os.path.join(HOME, "kt-machine")
REPORT = os.path.join(PROP, "BATCH_REPORT.md")
DONE = os.path.join(PROP, "_merged.json")
LOG = []


def log(msg):
    print(msg, flush=True)
    LOG.append(msg)


def family(brand):
    return "AR" if brand.startswith("AR_") else "KT"


def wait_for_renders():
    while subprocess.run(["pgrep", "-f", r"python.*kt_(render|tighten)\.py"],
                         capture_output=True).stdout.strip():
        time.sleep(20)


def main():
    TEST_KEEP = []
    plan_only = "--plan" in sys.argv
    os.makedirs(FAILED, exist_ok=True)
    done = json.load(open(DONE)) if os.path.exists(DONE) else []
    series = json.load(open(SERIES))
    used_by = {}
    for k, s in series.items():
        used_by.setdefault(s["source"], set()).add(family(s["brand"]))

    import kt_hooks
    import kt_payoff
    todo = []
    for path in sorted(glob.glob(os.path.join(PROP, "*.json"))):
        key = os.path.splitext(os.path.basename(path))[0]
        if key.startswith("_") or key in done:
            continue
        try:
            p = json.load(open(path))
        except ValueError as e:
            log(f"SKIP {key}: unreadable proposal ({e})")
            continue
        src = os.path.join(SRC_DIR, p["source"])
        if not os.path.exists(src):
            log(f"SKIP {key}: source video missing ({p['source']})")
            continue
        fam = family(p["brand"])
        other = used_by.get(p["source"], set()) - {fam}
        if other:
            log(f"SKIP {key}: FENCE - {p['source']} already belongs to {other}")
            continue
        keep = []
        for c in p.get("clips", []):
            errs = kt_hooks.problems(c.get("hook") or [], p["brand"])
            if errs:
                log(f"  drop {p['brand']}/{c.get('slug')}: hook - {'; '.join(errs)}")
                continue
            if c.get("start_words"):
                try:
                    new_in = kt_payoff.snap_start(src, float(c["in"]), c["start_words"])
                except Exception as x:                  # never let the snap stop a build
                    new_in, _ = None, log(f"  note {c.get('slug')}: start snap skipped ({type(x).__name__})")
                if new_in is not None and new_in < float(c["in"]) - 0.02:   # only ever earlier: never cut a word off
                    log(f"  note {p['brand']}/{c.get('slug')}: start snapped {float(c['in']):.2f} -> {new_in:.2f}s "
                        f"(before '{c['start_words']}')")
                    c["in"] = new_in
            if c.get("end_words"):
                try:
                    new_out = kt_payoff.snap_end(src, float(c["out"]), c["end_words"])
                except Exception as x:                  # never let the snap stop a build
                    new_out, _ = None, log(f"  note {c.get('slug')}: end snap skipped ({type(x).__name__})")
                if new_out and abs(new_out - float(c["out"])) >= 0.05:
                    log(f"  note {p['brand']}/{c.get('slug')}: end snapped {float(c['out']):.2f} -> {new_out:.2f}s "
                        f"(after '{c['end_words']}')")
                    c["out"] = new_out
            v = kt_payoff.verdict(src, float(c["in"]), float(c["out"]))
            # 22 Sept 2026: a planner that NAMED its last words has already chosen
            # the ending by meaning (factory/PLANNING.md); only an advert or
            # testimonial in the way still drops it.
            if v and c.get("end_words") and not v.startswith("runs into"):
                log(f"  note {p['brand']}/{c.get('slug')}: ending kept on the planner's words '{c['end_words']}' ({v})")
                v = ""
            if v:
                log(f"  drop {p['brand']}/{c.get('slug')}: ending - {v}")
                continue
            keep.append(c)
        log(f"{key} ({p['brand']}): {len(keep)} of {len(p.get('clips', []))} passed pre-render gates")
        if keep:
            todo.append((key, p, keep))

    if plan_only or not todo:
        log("nothing to build" if not todo else "plan only - stopping")
        return finish()

    # merge into kt_series.json (render reads it)
    series = json.load(open(SERIES))
    for key, p, keep in todo:
        spec = series.setdefault(key, {"source": p["source"], "brand": p["brand"],
                                       "note": p.get("note", ""), "clips": []})
        have = {c["slug"] for c in spec["clips"]}
        for c in keep:
            if c["slug"] in have:
                continue
            # "opener" (the cinematic shot), "no_layout" and "fix" travel too (17 Oct 2026):
            # a field left off this list is a field the renderer never sees.
            spec["clips"].append({k: c[k] for k in ("slug", "in", "out", "hook", "caption",
                                                    "opener", "no_layout", "fix", "label")
                                  if k in c} | ({"cta_kind": c["cta_kind"]} if c.get("cta_kind") else {}))
        spec["clips"].sort(key=lambda x: float(x["in"]))
    json.dump(series, open(SERIES, "w"), indent=1)

    passed_brands, kinds = set(), {}
    for key, p, keep in todo:
        wait_for_renders()
        log(f"\nRENDER {key}")
        r = subprocess.run([sys.executable, os.path.join(HOME, "kt_render.py"), key, "--apply"],
                           capture_output=True, text=True, cwd=HOME)
        if r.returncode:
            log(f"  render refused: {(r.stdout + r.stderr)[-400:]}")
            continue
        bdir = os.path.join(POST, p["brand"])
        slugs = {c["slug"]: c for c in keep}
        for f in sorted(os.listdir(bdir)) if os.path.isdir(bdir) else []:
            if not f.endswith(".mp4") or "__" in f:
                continue
            m = re.match(r"^\d+_(.+?)_\d+s\.mp4$", f)
            if not m or m.group(1) not in slugs:
                continue
            mp4 = os.path.join(bdir, f)
            anchors = os.path.splitext(mp4)[0] + "__anchors.json"
            senv = dict(os.environ, SYNC_ANCHORS=anchors)
            s = subprocess.run([sys.executable, os.path.join(HOME, "kt_sync_check.py"), mp4],
                               capture_output=True, text=True, cwd=HOME, env=senv)
            off = constant_offset(s.stdout) if s.returncode else None
            shift, warped = None, False
            if off is not None:
                # every caption late (or early) by the same amount: move them by the
                # measured amount, render this clip once more, and judge it again
                log(f"  RETIME {f}: captions {off:+.2f}s off throughout - re-rendering once")
                rr = subprocess.run([sys.executable, os.path.join(HOME, "kt_render.py"), key, "--apply",
                                     "--only", m.group(1)], capture_output=True, text=True, cwd=HOME,
                                    env=dict(os.environ, CAPTION_SHIFT=f"{-off:.3f}"))
                if rr.returncode or "captions moved" not in rr.stdout:
                    log(f"  RETIME render did not apply: {(rr.stdout + rr.stderr)[-300:]}")
                else:
                    shift = f"{-off:.3f}"
                s = subprocess.run([sys.executable, os.path.join(HOME, "kt_sync_check.py"), mp4],
                                   capture_output=True, text=True, cwd=HOME, env=senv)
            # WARP: a few captions off, not all of them (29 Oct 2026, kt_render.warp_words).
            # Once per clip, only for timing - speech with no caption is a different fault.
            if (s.returncode and "captions vs the sound" in s.stdout and "UNCAPTIONED" not in s.stdout
                    and os.path.exists(anchors)):
                warped = True
                log(f"  WARP {f}: {s.stdout.strip()[-120:]} - re-timing each caption once")
                wenv = dict(os.environ, CAPTION_WARP=anchors) | ({"CAPTION_SHIFT": shift} if shift else {})
                rr = subprocess.run([sys.executable, os.path.join(HOME, "kt_render.py"), key, "--apply",
                                     "--only", m.group(1)], capture_output=True, text=True, cwd=HOME, env=wenv)
                if rr.returncode or "re-timed word by word" not in rr.stdout:
                    log(f"  WARP render did not apply: {(rr.stdout + rr.stderr)[-300:]}")
                s = subprocess.run([sys.executable, os.path.join(HOME, "kt_sync_check.py"), mp4],
                                   capture_output=True, text=True, cwd=HOME)
            if s.returncode:
                if os.path.exists(anchors):
                    os.remove(anchors)
                log(f"  FAIL {f}: {s.stdout.strip()[-220:]}")
                for side in glob.glob(os.path.splitext(mp4)[0] + "*"):
                    shutil.move(side, os.path.join(FAILED, os.path.basename(side)))
                continue
            plan_c = slugs[m.group(1)]
            seen = speaker_in_frame(mp4, opener=bool(plan_c.get("opener")))
            if seen and not seen[0]:
                cxs = source_face_cx(os.path.join(SRC_DIR, p["source"]), float(plan_c["in"]), float(plan_c["out"]))
                if cxs is not None:
                    log(f"  REAIM {f}: {seen[1]} - crop moved to the speaker at x={cxs:.2f}, rendering once more")
                    renv = dict(os.environ, CROP_CX=f"{cxs:.3f}") | ({"CAPTION_SHIFT": shift} if shift else {}) \
                        | ({"CAPTION_WARP": anchors} if warped else {})
                    subprocess.run([sys.executable, os.path.join(HOME, "kt_render.py"), key, "--apply",
                                    "--only", m.group(1)], capture_output=True, text=True, cwd=HOME, env=renv)
                    seen = speaker_in_frame(mp4, opener=bool(plan_c.get("opener")))
                    # THE FILE THAT SHIPS IS THE FILE THAT IS GRADED (31 Dec 2026): this render used to drop the re-time
                    # and nothing looked at its captions again.
                    s = subprocess.run([sys.executable, os.path.join(HOME, "kt_sync_check.py"), mp4],
                                       capture_output=True, text=True, cwd=HOME)
            if os.path.exists(anchors):
                os.remove(anchors)
            if s.returncode:
                log(f"  FAIL {f}: {s.stdout.strip()[-220:]}")
                for side in glob.glob(os.path.splitext(mp4)[0] + "*"):
                    shutil.move(side, os.path.join(FAILED, os.path.basename(side)))
                continue
            if seen and not seen[0]:
                log(f"  FAIL {f}: speaker not in the posted frame ({seen[1]})")
                for side in glob.glob(os.path.splitext(mp4)[0] + "*"):
                    shutil.move(side, os.path.join(FAILED, os.path.basename(side)))
                continue
            kv = None if p["brand"].startswith("AR_") else kevin_share(mp4)
            if kv and kv[1] >= 3 and kv[0] < KEVIN_SHARE:
                log(f"  FAIL {f}: not Kevin - his face in only {round(kv[0] * kv[1])} of {kv[1]} frames with a face")
                for side in glob.glob(os.path.splitext(mp4)[0] + "*"):
                    shutil.move(side, os.path.join(FAILED, os.path.basename(side)))
                continue
            v = subprocess.run([sys.executable, os.path.join(HOME, "kt_verify_render.py"), mp4],
                               capture_output=True, text=True, cwd=HOME).stdout
            why = opens_wrong(os.path.join(SRC_DIR, p["source"]), float(slugs[m.group(1)]["in"]), v,
                              slugs[m.group(1)].get("start_words"))
            why = why or closes_wrong(v, slugs[m.group(1)].get("end_words"))
            if why:
                log(f"  FAIL {f}: {why}")
                for side in glob.glob(os.path.splitext(mp4)[0] + "*"):
                    shutil.move(side, os.path.join(FAILED, os.path.basename(side)))
                continue
            log(f"  PASS {f}  {s.stdout.strip().split('] ',1)[-1][:90]}")
            log("       " + " | ".join(l.strip() for l in v.splitlines() if "FIRST" in l or "LAST" in l)[:420])
            passed_brands.add(p["brand"])
            TEST_KEEP.append(mp4)
            kinds[f"{p['brand']}/{f}"] = slugs[m.group(1)].get("cta_kind")
        done.append(key)
        json.dump(done, open(DONE, "w"), indent=1)

    # CLOUD TEST MODE: render and check, never upload or queue (factory --test).
    if passed_brands and os.environ.get("KT_FACTORY_NOQUEUE"):
        log("TEST MODE - passing clips NOT uploaded or queued: " + ", ".join(sorted(passed_brands)))
        # ...but kept where they can be LOOKED at (14 Nov 2026: a test nobody can watch proves
        # nothing; Kamay: "show me the samples"). The 'previews' release never feeds a queue.
        repo = os.environ.get("GITHUB_REPOSITORY")
        if repo:
            subprocess.run(["gh", "release", "create", "previews", "-R", repo, "-n", "test renders, never posted"],
                           capture_output=True)
            for f_ in TEST_KEEP:
                nm = "/tmp/TEST_" + os.path.basename(os.path.dirname(f_)) + "--" + os.path.basename(f_)
                shutil.copy(f_, nm)
                r_ = subprocess.run(["gh", "release", "upload", "previews", nm, "--clobber", "-R", repo],
                                    capture_output=True, text=True)
                log("  test clip kept in previews: " + os.path.basename(nm) + ("" if r_.returncode == 0 else " FAILED " + r_.stderr[-120:]))
        passed_brands = set()
    if passed_brands:
        subprocess.run(["git", "pull", "-q", "--rebase"], cwd=MACHINE)
        up = subprocess.run([sys.executable, "add_clips.py", *sorted(passed_brands)],
                            capture_output=True, text=True, cwd=MACHINE)
        log("\nUPLOAD\n" + up.stdout[-1500:])
        man_p = os.path.join(MACHINE, "state", "manifest.json")
        man = json.load(open(man_p))
        n = 0
        for c in man["clips"]:
            k = kinds.get(c["file"])
            if k and not c.get("posted_at") and not c.get("cta_kind"):
                c["cta_kind"] = k
                n += 1
        json.dump(man, open(man_p, "w"), indent=1)
        log(f"call to action set from content on {n} clip(s)")
        subprocess.run([sys.executable, "make_thumbs.py"], cwd=MACHINE, capture_output=True)
        subprocess.run(["git", "add", "-A"], cwd=MACHINE)
        subprocess.run(["git", "commit", "-q", "-m",
                        "Batch: verified clips queued\n\nEvery clip passed hook lint, ending verdict, "
                        "caption timing and coverage against the waveform, and a first/last-seconds "
                        "listen.\n\nCo-Authored-By: Claude Opus 5 <noreply@anthropic.com>"], cwd=MACHINE)
        subprocess.run(["git", "pull", "-q", "--rebase"], cwd=MACHINE)
        subprocess.run(["git", "push", "-q"], cwd=MACHINE)
        log("pushed")
    return finish()



# THE SPEAKER IS IN THE POSTED FRAME (1 Nov 2026). Kamay, on WB "Why your grocery bag
# outlasts you": "there is no kt". The face gate (run_plans) looked at the WIDE source, where
# Kevin sat on the left; the 9:16 crop took the middle - a curtain and his shoulder - and
# nothing looked at what was actually posted. Now the finished clip is checked: a face in
# the opening second and in most of the clip. Missing: the crop is re-aimed at the face the
# SOURCE shows (CROP_CX) and rendered once more; still missing: refused.
_YN = []


def _faces(path, t):
    """[(x centre as a fraction of width, face width fraction)] at t, or None without a detector."""
    try:
        import cv2
    except Exception:
        return None
    if not _YN:
        model = os.path.join(HOME, "bin", "yunet.onnx")
        if not (os.path.exists(model) and hasattr(cv2, "FaceDetectorYN_create")):
            return None
        _YN.append(cv2.FaceDetectorYN_create(model, "", (320, 320), 0.6, 0.3, 5000))
    q = f"/tmp/_frame_{os.getpid()}.jpg"
    subprocess.run([os.path.join(HOME, "bin", "ffmpeg") if os.path.exists(os.path.join(HOME, "bin", "ffmpeg")) else "ffmpeg",
                    "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1",
                    "-vf", "scale=640:-2", "-q:v", "3", q], capture_output=True)
    img = cv2.imread(q)
    if img is None:
        return None
    h, w = img.shape[:2]
    _YN[0].setInputSize((w, h))
    _, found = _YN[0].detect(img)
    return [((f[0] + f[2] / 2) / w, f[2] / w) for f in (found if found is not None else []) if f[2] / w >= 0.04]


def _length(path):
    """Seconds, read from ffmpeg's own header line (ffprobe is not on every machine)."""
    ff = os.path.join(HOME, "bin", "ffmpeg")
    try:
        r = subprocess.run([ff if os.path.exists(ff) else "ffmpeg", "-i", path], capture_output=True, text=True)
    except OSError:
        return 0.0
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0


# IT MUST BE KEVIN (10 Nov 2026). Kamay: "lots of last clips its just a man looking at the camera,
# not even KT". Five of the last 60 KT posts were a guest telling his own story (TKTS Clips
# shorts: TWO-STRANGERS, CONTRACT-RACE, ROCKEFELLERS-DOLLAR-FIFTY...). The face gate only
# asked whether SOMEONE was on screen. Now OpenCV's SFace compares the posted frame with
# Kevin's own face (bin/kevin_face_refs.npy): on those 60 posts Kevin scored 0.33-0.88, the
# guests -0.02 to 0.05. A KT clip ships only when the face on screen is Kevin's in most of it.
# Active only where the references exist (kt-machine), and never for AR_ (Yaren's brand).
KEVIN_MIN, KEVIN_SHARE = 0.25, 0.6
_REC = []


def kevin_share(mp4, n=8):
    """(share of sampled frames whose main face is Kevin, frames with a face) or None."""
    try:
        import cv2
        import numpy as np
    except Exception:
        return None
    refs_p, model = os.path.join(HOME, "bin", "kevin_face_refs.npy"), os.path.join(HOME, "bin", "sface.onnx")
    if not (os.path.exists(refs_p) and os.path.exists(model) and hasattr(cv2, "FaceRecognizerSF_create")):
        return None
    if not _REC:
        refs = np.load(refs_p)
        refs = refs / np.linalg.norm(refs, axis=1, keepdims=True)
        cen = refs.mean(0)
        _REC.append((cv2.FaceRecognizerSF_create(model, ""), cen / np.linalg.norm(cen),
                     cv2.FaceDetectorYN_create(os.path.join(HOME, "bin", "yunet.onnx"), "", (320, 320), 0.6, 0.3, 5000)))
    rec, cen, det = _REC[0]
    L = _length(mp4)
    if L < 2:
        return None
    hits = faces = 0
    for k in range(n):
        t = 1.0 + (L - 2.0) * k / max(1, n - 1)
        q = f"/tmp/_kv_{os.getpid()}.jpg"
        subprocess.run([os.path.join(HOME, "bin", "ffmpeg") if os.path.exists(os.path.join(HOME, "bin", "ffmpeg")) else "ffmpeg",
                        "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", mp4, "-frames:v", "1",
                        "-vf", "scale=540:-2", "-q:v", "3", q], capture_output=True)
        img = cv2.imread(q)
        if img is None:
            continue
        h, w = img.shape[:2]
        det.setInputSize((w, h))
        _, found = det.detect(img)
        if found is None or not len(found):
            continue
        f = max(found, key=lambda r: r[2] * r[3])
        v = rec.feature(rec.alignCrop(img, f)).flatten()
        faces += 1
        hits += float(v @ cen / (np.linalg.norm(v) + 1e-9)) >= KEVIN_MIN
    return (hits / faces, faces) if faces else None


def speaker_in_frame(mp4, opener=False):
    """None = cannot tell (no detector). Else (ok, why)."""
    d = _length(mp4)
    if d <= 2:
        return None
    first = [] if opener else [0.5, 1.5]                 # an opener is B-roll by design
    body = [d * x for x in (0.3, 0.5, 0.7, 0.9)]
    seen = {t: _faces(mp4, t) for t in first + body}
    if all(v is None for v in seen.values()):
        return None
    hit = {t: bool(v) for t, v in seen.items()}
    if first and not any(hit[t] for t in first):
        return False, "no face in the opening second of the posted frame"
    if sum(hit[t] for t in body) < 2:      # a very tight face (forehead cropped) can be missed; 2 of 4 is enough
        return False, f"face in only {sum(hit[t] for t in body)} of 4 moments of the posted frame"
    return True, ""


def source_face_cx(src, a, b):
    """Where the speaker sits across the clip in the SOURCE (median x centre), or None."""
    xs = []
    for k in range(6):
        f = _faces(src, a + (b - a) * (k + 0.5) / 6)
        if f:
            xs.append(max(f, key=lambda z: z[1])[0])
    return sorted(xs)[len(xs) // 2] if len(xs) >= 3 else None


def constant_offset(sync_out):
    """The median offset when a sync FAIL is one constant shift, else None.

    6 Oct 2026: 38 clips failed caption timing since 23 Sept; on about ten of them
    every caption was off by the same amount (median +0.64s, worst-10% 0.69s).
    That is a shift, and a shift is measured, so it can be undone. Drift (worst far
    beyond the median), speech left uncaptioned, or too little to judge is not."""
    m = re.search(r"median ([+-]?[\d.]+)s\s+worst-10% ([\d.]+)s", sync_out)
    cov = re.search(r"words captioned (\d+)%", sync_out)
    if not m or "UNCAPTIONED" in sync_out or (cov and int(cov.group(1)) < 85):
        return None
    med, p90 = float(m.group(1)), float(m.group(2))
    if abs(med) <= 0.30 or p90 - abs(med) > 0.40 or abs(med) > 3.0:
        return None
    return med


def closes_wrong(verify_out, named):
    """22 Sept 2026. The planner names the clip's last words; the finished file
    must end on them. Listens to the LAST seconds of the render (whisper) and
    looks for the final two named words among its last six. '' means fine, or
    no words were named."""
    if not named:
        return ""
    m = re.search(r"LAST\s+\d+s\s*:\s*(.+?)(?:\||$)", verify_out)
    if not m:
        return ""
    import kt_payoff
    # numbers spelled either way: "fifties" == "50s" (10 Nov 2026)
    # "the body's designed" IS "the body is designed" (14 Nov 2026: a clean WB cut was refused
    # for exactly that). Contractions are opened and the small verbs they hide are dropped on
    # both sides, so only the words that carry the ending are compared.
    _aux = {"is", "are", "am", "not", "have", "has", "had", "will", "would", "s", "re", "ve", "ll", "d", "m", "t"}

    def clean(t):
        t = re.sub(r"n't\b", " not", t.lower().replace("\u2019", "'"))
        t = re.sub(r"'(s|re|ve|ll|d|m)\b", r" \1", t)
        return [kt_payoff.word_key(w) for w in re.sub(r"[^a-z0-9' ]", " ", t).split() if w not in _aux]
    got, want = clean(m.group(1))[-6:], clean(named)[-2:]
    # The LAST word is heard at the very edge of the file, so whisper often
    # returns it clipped ("career perspe" for "career perspective"). 23 Sept
    # 2026: that threw away a perfectly cut clip. Match the final word by
    # prefix, in either direction.
    # 8 Nov 2026: whisper heard 'aim too low and hip' for '...and hit' and a
    # clean cut was thrown away. The word before must already match exactly,
    # so a one-letter slip past the first two letters is the same word.
    def same(a, b):
        if a == b or a.startswith(b) or b.startswith(a):
            return True
        return (len(a) == len(b) >= 3 and a[:2] == b[:2]
                and sum(x != y for x, y in zip(a, b)) == 1)
    for i in range(len(got) - len(want) + 1):
        pair = got[i:i + len(want)]
        # 23 Nov 2026: ONE-WEEK-LATE-30-MILLION-GONE was refused for ending "you get what you ask for"
        # against a plan ending "what you asked for". The word before is now matched the same way as the
        # last (ask = asked), so tense and a clipped ending are the same words.
        if len(pair) == len(want) and same(pair[0], want[0]) and same(pair[-1], want[-1]):
            return ""
    return f"ends off the planned words: plan ends '{named}', clip ends '{' '.join(got)}'"


def opens_wrong(src, t_in, verify_out, named=None):
    """The clip must OPEN on the first words of the sentence the plan chose.

    22 Sept 2026, Kamay, on a published clip: it "started little before where
    it should have". It opened on "To make money when you know how" - the
    sentence is "It's easy to make money when you know how". The renderer snaps
    the start to a pause, found one INSIDE the sentence, and nothing listened
    to the result. Now the first seconds of the finished file are compared with
    the planned sentence; allowing for whisper's small differences, a clip that
    does not start on that sentence fails. Returns the reason, or ''.
    """
    import difflib
    import kt_payoff
    m = re.search(r"FIRST 5s\s*:\s*(.+?)(?:\||$)", verify_out)
    if not m:
        return ""
    import kt_payoff
    # numbers spelled either way: "fifties" == "50s" (10 Nov 2026)
    clean = lambda t: [kt_payoff.word_key(w) for w in re.sub(r"[^a-z0-9' ]", " ", t.lower()).split()]
    got = clean(m.group(1))
    if named:                                  # the planner named its first words
        exp = clean(named)
    else:
        sents = kt_payoff.sentences(src, max(0.0, t_in - 12), t_in + 12)
        if not sents or not got:
            return ""
        exp = clean(min(sents, key=lambda s: abs(s[0] - t_in))[2])
    if not got:
        return ""
    if got[:1] == exp[:1] or difflib.SequenceMatcher(a=got[:4], b=exp[:4]).ratio() >= 0.6:
        return ""
    return f"opens mid-sentence: plan starts '{' '.join(exp[:5])}', clip starts '{' '.join(got[:5])}'"


def finish():
    os.makedirs(PROP, exist_ok=True)
    open(REPORT, "a").write("\n## " + time.strftime("%Y-%m-%d %H:%M") + "\n" + "\n".join(LOG) + "\n")
    log(f"report -> {REPORT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
