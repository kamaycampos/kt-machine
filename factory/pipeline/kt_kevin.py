#!/usr/bin/env python3
"""IS IT KEVIN WHO IS TALKING? (27 Dec 2026, Yaren)

"its an interview with a guy and the only person who speaks is the guy which should NOT happen ... the
description says Kevin Trudeau SAYS and its what the other guy is saying." (NEVER-EVEN-HEARD-OF-MALTA)

The old check compared faces and was silently skipped here: its two reference files were never installed.
A face is also the wrong question - in a split screen Kevin talks while the guest's face is bigger. So this
listens: every 3 seconds of the finished clip are compared with Kevin's own voice. Measured on 134 clips:
Kevin 0.6-0.85, everybody else under 0.42. A clip passes only when Kevin opens it (the hook is his), speaks
at least 85% of it, and nobody else talks for more than about 9 seconds in a row.

NOT ENOUGH ALONE (30 Dec 2026): a guest with a voice like his (episode v5hxn45, 310-396 s) scored 0.74, "95% Kevin". The face
check (kevin_share in kt_batch_build.py) refused him: a clip must pass BOTH.

NEVER SKIPPED IN SILENCE: a missing file raises, and the clip is not built.

    python3 kt_kevin.py clip.mp4 [...]
"""
import os
import subprocess
import sys

HOME = os.path.expanduser("~/Kamay")
IS_HIM, SHARE, OTHER_RUN = 0.5, 0.85, 5
IS_HIM_OLD = 0.42      # his 2009-2012 shows, and a noisy recording with his face on screen; set by measurement, see check()
_EX = []


def _tools():
    if not _EX:
        import numpy as np
        import sherpa_onnx
        model, ref = os.path.join(HOME, "bin", "kevin_spk.onnx"), os.path.join(HOME, "bin", "kevin_voice_ref.npy")
        for f in (model, ref):
            if not os.path.exists(f):
                raise RuntimeError("Kevin voice check cannot run: %s is missing" % f)
        cen = np.load(ref)
        _EX.append((sherpa_onnx.SpeakerEmbeddingExtractor(sherpa_onnx.SpeakerEmbeddingExtractorConfig(
            model=model, num_threads=2)), cen / np.linalg.norm(cen)))
    return _EX[0]


def voice_line(mp4):
    """How much each 3-second window (every 1.5 s) sounds like Kevin; silence is left out."""
    import numpy as np
    ex, cen = _tools()
    ff = os.path.join(HOME, "bin", "ffmpeg")
    pcm = subprocess.run([ff if os.path.exists(ff) else "ffmpeg", "-loglevel", "error", "-i", mp4, "-ac", "1",
                          "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout
    a = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
    out = []
    for s in range(0, max(1, len(a) - 48000 + 1), 24000):
        w = a[s:s + 48000]
        if len(w) < 16000 or float(np.sqrt((w ** 2).mean())) < 0.01:
            continue
        st = ex.create_stream()
        st.accept_waveform(16000, w)
        st.input_finished()
        e = np.array(ex.compute(st))
        out.append(float(e @ cen / (np.linalg.norm(e) + 1e-9)))
    return out


def judge(sims, is_him=IS_HIM):
    """(ok, why) from the voice line."""
    if len(sims) < 5:
        return False, "not Kevin - too little speech to tell who is talking"
    him = [s >= is_him for s in sims]
    share = sum(him) / len(him)
    run = worst = 0
    for s in sims:
        run = run + 1 if s < 0.42 else 0
        worst = max(worst, run)
    if not any(s >= 0.42 for s in sims[:2]):
        return False, "not Kevin - somebody else opens the clip"
    if share < SHARE:
        return False, "not Kevin - his voice in only %d%% of the clip" % round(100 * share)
    if worst > OTHER_RUN:
        return False, "not Kevin - somebody else talks for about %d seconds" % round(worst * 1.5 + 1.5)
    return True, "Kevin speaks %d%% of the clip" % round(100 * share)


def on_camera(mp4):
    """Kevin's own face in nearly every frame that shows a face (4 or more of them)."""
    try:
        from kt_batch_build import kevin_share
        k = kevin_share(mp4)
    except Exception as x:                                   # no face answer = the normal line decides
        print(f"  note: face not read for the voice check ({type(x).__name__}: {x})")
        return False
    return bool(k and k[1] >= 4 and k[0] >= 0.85)


def check(mp4, old_show=False):
    # A NOISY ROOM (1 Jan 2027): Kevin on his jet, engines running, scored 0.41-0.68 and was refused at 68% "Kevin". Everybody
    # else measured under 0.42, so when HIS face is on screen the line is 0.42. A guest's voice still fails it.
    sims = voice_line(mp4)
    ok, said = judge(sims, IS_HIM_OLD if old_show else IS_HIM)
    if not ok and not old_show and judge(sims, IS_HIM_OLD)[0] and on_camera(mp4):
        return judge(sims, IS_HIM_OLD)
    return ok, said


if __name__ == "__main__":
    bad = 0
    for f in sys.argv[1:]:
        ok, why = check(f)
        bad += not ok
        print("%s %s: %s" % ("PASS" if ok else "FAIL", os.path.basename(f), why))
    sys.exit(1 if bad else 0)
