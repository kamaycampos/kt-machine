"""Turn committed clip plans into verified, queued clips - in the cloud.

A plan is factory/plans/<key>.json, the same shape kt_batch_build.py reads on the
Mac: {"source": "<youtube id>.mp4", "brand": "KT_...", "clips": [...]}. Plans are
written by a Claude session from the episode's transcript; everything after that
is mechanical and runs here with the Mac shut.

Every clip passes every gate the Mac uses (hook lint, ending verdict, render,
caption sync against the waveform, first/last seconds) plus one more: the source
must really be 1080p (18 Sept 2026 - 18 clips went out blurry from 360p copies).

A plan with "test": true is rendered and checked but NEVER uploaded or queued;
the clips come back as a workflow artifact for inspection.
"""
import json, os, re, shutil, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.expanduser("~/Kamay"))
from transcribe import fetch_source, sh  # noqa: E402

K = os.path.expanduser("~/Kamay")
HERE = os.path.dirname(os.path.abspath(__file__))
PLANS = os.path.join(HERE, "plans")
DONE = os.path.join(PLANS, "_done.json")
PROP = os.path.join(K, "work", "proposals")
OUT = "/tmp/factory_out"




def height(path):
    m = re.search(r"Video:.*?(\d{3,4})x(\d{3,4})", sh("ffmpeg", "-i", path).stderr)
    return int(m[2]) if m else 0


def _find_words(src, phrase, near, last):
    """Time of the planner's named words at word level: the END of the last word
    (last=True) or the START of the first. Tries the whole phrase, then its last
    (or first) 3 and 2 words - the two whisper passes spell some words
    differently. Only a match within 9s of the planned time counts; nearest wins."""
    if not phrase:
        return None
    import kt_words
    import kt_payoff
    norm = kt_payoff.word_key           # "fifties" == "50s" (10 Nov 2026, LIBERACE)
    toks = [norm(w) for w in phrase.split() if norm(w)]
    G = 60.0
    t0 = max(0.0, (int(near // G) - 1) * G)
    t1 = (int(near // G) + 2) * G
    ws = [(t0 + rs, t0 + re_, norm(w)) for rs, re_, w in
          kt_words.words_for(src, t0, t1, f"PAYOFF/{os.path.basename(src)}") if norm(w or "")]
    for n in sorted({len(toks), min(3, len(toks)), min(2, len(toks))}, reverse=True):
        want = toks[-n:] if last else toks[:n]
        hits = [(ws[i + n - 1][1] if last else ws[i][0]) for i in range(len(ws) - n + 1)
                if [w for _, _, w in ws[i:i + n]] == want]
        hits = [h for h in hits if abs(h - near) <= 9.0]
        if hits:
            return min(hits, key=lambda h: abs(h - near))
    return None


_DET = []
WEAK_OPENERS = {"and", "but", "so", "now", "because", "that's", "thats", "or", "then"}


def _has_face(src, t):
    """Is a speaker's face on screen at t in the SOURCE? YuNet, already in bin/.
    No model or no OpenCV = None (the gate stands aside rather than block)."""
    try:
        import cv2
    except Exception:
        return None
    if not _DET:
        model = os.path.join(K, "bin", "yunet.onnx")
        if not (os.path.exists(model) and hasattr(cv2, "FaceDetectorYN_create")):
            return None
        _DET.append(cv2.FaceDetectorYN_create(model, "", (320, 320), 0.6, 0.3, 5000))
    q = "/tmp/_open_face.jpg"
    sh("ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", src,
       "-frames:v", "1", "-vf", "scale=640:-2", "-q:v", "3", q)
    img = cv2.imread(q)
    if img is None:
        return None
    h, w = img.shape[:2]
    _DET[0].setInputSize((w, h))
    _, faces = _DET[0].detect(img)
    return bool(faces is not None and len(faces) and max(f[2] for f in faces) / w >= 0.04)


def opens_on_face(src, a):
    """THE FIRST SECOND SHOWS THE SPEAKER (2 Oct 2026, Kamay's first-3-seconds
    rule). A member clip opened on four seconds of B-roll - the back of a head in
    headphones. True / False, or None when the detector is unavailable."""
    seen = [_has_face(src, a + d) for d in (0.2, 0.5, 0.9)]
    if all(x is None for x in seen):
        return None
    return any(seen)


def _floor(a, b):
    """How short a moved clip may get: the lane minimum check_plan enforces for
    a clip planned at or above it; a clip planned shorter may lose at most 5s.
    Never under kt_qc's hard minimum."""
    try:
        from lengths import MIN_LEN
    except Exception:
        MIN_LEN = 40.0
    try:
        from kt_qc import MIN_SECS
    except Exception:
        MIN_SECS = 8.0
    length = b - a
    return MIN_LEN if length >= MIN_LEN else max(MIN_SECS, length - 5.0)


def face_start(src, a, b, reach=15.0):
    """The nearest later sentence start, within `reach`s, that opens on a face,
    does not open on a weak connective, and keeps the clip above its floor."""
    import kt_payoff
    min_len = _floor(a, b)
    for s0, _s1, *rest in sorted(kt_payoff.sentences(src, a, a + reach + 5)):
        if not (a < s0 <= a + reach) or b - s0 < min_len:
            continue
        text = (rest[0] if rest else "") or ""
        first = re.sub(r"[^a-z']", "", (text.split() or [""])[0].lower())
        if first in WEAK_OPENERS:
            continue
        if opens_on_face(src, s0):
            return round(max(0.0, s0 - 0.10), 2)
    return None


def fix_edges(key):
    """Put each cut on a real sentence boundary, measured at WORD level here.

    19 Sept 2026: plans are written from a transcript whose cue times are rounded
    to whole seconds, and 6 of the first 8 cloud clips failed the ending check by
    a fraction of a second. So the cut is settled here, where the words are: the
    start moves to the true start of its sentence; a failing end moves to the
    nearest sentence end that passes kt_payoff.verdict - LATER first (Kamay's
    rule: always run on to the payoff), then earlier. Every move is printed.
    """
    import kt_payoff
    path = os.path.join(PLANS, f"{key}.json")
    p = json.load(open(path))
    src = os.path.join(K, "Kamay Content", "1_RAW", "KT_SOURCE", p["source"])
    keep = []
    for c in p["clips"]:
        a, b = float(c["in"]), float(c["out"])
        # 22 Sept 2026: the planner now NAMES the clip's first and last words
        # (start_words / end_words). Meaning is its job; landing on those exact
        # words is ours. "Run on to the next full stop" had carried a clean
        # ending 8s into the interviewer's next question, because the word pass
        # missed the full stop the planner could plainly read.
        sa = _find_words(src, c.get("start_words"), a, last=False)
        sb = _find_words(src, c.get("end_words"), b, last=True)
        if sb is None and c.get("end_words"):
            # 10 Nov 2026: the 3-minute word pass missed them - listen to a short window instead
            try:
                sn = kt_payoff.snap_end(src, b, c["end_words"])
            except Exception:
                sn = None
            if sn is not None:
                sb = sn - 0.15
        if sa is not None or sb is not None:
            a = round(max(0.0, sa - 0.10), 2) if sa is not None else a
            b = round(sb + 0.15, 2) if sb is not None else b
            bar = kt_payoff.verdict(src, a, b)
            if bar.startswith("runs into"):
                print(f"  {c['slug']}: {bar} - dropped"); continue
            print(f"  {c['slug']}: named words {c['in']}-{c['out']} -> {a}-{b}"
                  f"{'' if sa is not None else ' (start words not found)'}{'' if sb is not None else ' (end words not found)'}")
            if sb is not None:
                if sa is None:
                    near = [s for s in kt_payoff.sentences(src, max(0, a - 20), a + 20) if abs(s[0] - a) <= 3.0]
                    if near:
                        a = round(max(0.0, min(near, key=lambda s: abs(s[0] - a))[0] - 0.10), 2)
                a = _face_gate(src, c, a, b)
                if a is None:
                    continue
                c["in"], c["out"] = a, b
                keep.append(c)
                continue
        near = [s for s in kt_payoff.sentences(src, max(0, a - 20), a + 20) if abs(s[0] - a) <= 3.0]
        if near:
            s0 = min(near, key=lambda s: abs(s[0] - a))
            a = round(max(0.0, s0[0] - 0.10), 2)
        if kt_payoff.verdict(src, a, b):
            ends = sorted({round(s[1], 2) for s in kt_payoff.sentences(src, max(0, b - 25), b + 25)})
            later = [e for e in ends if b < e <= b + 20]
            earlier = [e for e in reversed(ends) if b - 15 <= e <= b]
            fixed = next((e + 0.15 for e in later + earlier
                          if not kt_payoff.verdict(src, a, e + 0.15)), None)
            if fixed is None:
                print(f"  {c['slug']}: no passing ending within -15/+20s of {b} - dropped")
                continue
            print(f"  {c['slug']}: ending {b} -> {fixed:.2f}")
            b = round(fixed, 2)
            if c.get("end_words"):
                # the clip no longer ends on the named words, so the finished-file check must not
                # demand them (LIBERACE 9 Nov: moved 10s on, then refused for not ending on them)
                print(f"  {c['slug']}: end words '{c['end_words']}' dropped - ending moved off them")
                c["end_words"] = None
        a = _face_gate(src, c, a, b)
        if a is None:
            continue
        if (a, b) != (float(c["in"]), float(c["out"])):
            print(f"  {c['slug']}: cut {c['in']}-{c['out']} -> {a}-{b}")
        c["in"], c["out"] = a, b
        keep.append(c)
    # HAS HE FINISHED? (Kamay's yes, 31 Dec 2026; kt_ending.py, first made by Yaren) Settled here, before anything reads the
    # plan, so the clip, its YouTube cut and its trial versions all end on the same finished sentence. Yaren's brand is hers.
    done = []
    for c in ([] if p["brand"].startswith("AR_") else keep):
        try:
            import kt_ending
            out = (kt_payoff.snap_end(src, float(c["out"]), c["end_words"]) if c.get("end_words") else None) or float(c["out"])
            fin, words, note = kt_ending.settle(src, out, c.get("end_words"))
        except Exception as x:                                  # this check may never stop a build
            print(f"  {c['slug']}: finished-thought check could not run ({type(x).__name__}: {x})")
            done.append(c)
            continue
        if fin is None:
            print(f"  {c['slug']}: he has not finished - {note} - dropped")
            continue
        if note:
            print(f"  {c['slug']}: {note} ({float(c['out']):.2f} -> {fin:.2f})")
            c["out"], c["end_words"] = fin, words
        done.append(c)
    p["clips"] = keep if p["brand"].startswith("AR_") else done
    json.dump(p, open(path, "w"), indent=1, ensure_ascii=False)


def _face_gate(src, c, a, b):
    """Opening must show a face within 1.0s: keep, move to a face sentence, or drop."""
    # THE OPENER IS A RESCUE, NOT A STYLE (20 Oct 2026, Kamay): stock shots on every
    # clip looked cheap and views dropped. Kevin opens whenever the source shows him;
    # the planned shot only covers an opening with no face, so a strong teaching
    # is not dropped for a bad first frame.
    ok = opens_on_face(src, a)
    if ok is None or ok:
        c.pop("opener", None)
        return a
    if c.get("opener") and (os.environ.get("OPENER_LIVE") == "on"
                            or os.environ.get("OPENER_PREVIEW") == "1"):
        print(f"  {c['slug']}: opens on B-roll - opener covers it")
        return a
    moved = face_start(src, a, b)
    if moved is not None:
        print(f"  {c['slug']}: opens on B-roll - start moved {a} -> {moved} (face on screen)")
        return moved
    print(f"  {c['slug']}: opens on B-roll, no face - dropped")
    return None


def batch(keys, test):
    for f in os.listdir(PROP):
        if f.endswith(".json") and not f.startswith("_"):
            os.remove(os.path.join(PROP, f))
    for k in keys:
        shutil.copy(os.path.join(PLANS, f"{k}.json"), os.path.join(PROP, f"{k}.json"))
    env = dict(os.environ, **({"KT_FACTORY_NOQUEUE": "1"} if test else {}))
    r = subprocess.run([sys.executable, "-u", os.path.join(K, "kt_batch_build.py")],
                       cwd=K, env=env, text=True, capture_output=True)
    print(r.stdout[-6000:], r.stderr[-2000:])
    merged = json.load(open(os.path.join(PROP, "_merged.json"))) if os.path.exists(
        os.path.join(PROP, "_merged.json")) else []
    return [k for k in keys if k in merged]


def main():
    done = json.load(open(DONE)) if os.path.exists(DONE) else []
    plans = sorted(f[:-5] for f in os.listdir(PLANS) if f.endswith(".json") and not f.startswith("_"))
    todo = [k for k in plans if k not in done]
    print(f"{len(todo)} plan(s) to build: {todo}")
    ready = {True: [], False: []}
    for k in todo:
        p = json.load(open(os.path.join(PLANS, f"{k}.json")))
        vid = p["source"][:-4]
        mp4 = fetch_source(vid)
        h = height(mp4)
        _gate = 720                                            # see build_shard.py (12 Dec 2026: 720p for every episode)
        if h < _gate:
            print(f"  {k}: REFUSED - source is {h}p, the gate is {_gate}p")
            continue
        fix_edges(k)
        ready[bool(p.get("test"))].append(k)
    built = []
    if ready[True]:
        built += batch(ready[True], test=True)
        os.makedirs(OUT, exist_ok=True)
        for root, _d, files in os.walk(os.path.join(K, "POST_TODAY")):
            for f in files:
                if f.endswith(".mp4") or f.endswith("__caps.json"):
                    shutil.copy(os.path.join(root, f), OUT)
    if ready[False]:
        built += batch(ready[False], test=False)
    json.dump(sorted(set(done + built)), open(DONE, "w"), indent=1)
    shutil.copy(os.path.join(K, "kt_series.json"), os.path.join(HERE, "kt_series.json"))
    rep = os.path.join(K, "work", "proposals", "BATCH_REPORT.md")
    if os.path.exists(rep):
        os.makedirs(os.path.join(HERE, "reports"), exist_ok=True)
        shutil.copy(rep, os.path.join(HERE, "reports", "latest.md"))
    print(f"built: {built}")


if __name__ == "__main__":
    main()
