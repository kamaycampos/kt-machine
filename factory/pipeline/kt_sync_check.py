#!/usr/bin/env python3
"""Are the captions on screen when the words are said? Checked on the FINISHED clip.

WHY THIS EXISTS. 16 Sept 2026. Captions on seven clips drifted progressively
ahead of the speech - 1.6s early by second 4, 9.5s early by second 22 - and two
of them posted. Kamay spotted it at a glance: "the captions are completely off
close to the beginning."

Nothing caught it because nothing looked. kt_verify_render listens to the first
and last seconds; a still frame shows the right caption for that instant; an
exit code of 0 says the encode worked. Drift that GROWS is invisible at the
edges and obvious in the middle.

The cause was mine: a punctuation prompt added to the word-timing pass, which
compresses whisper's timestamps. The check below would have failed every one of
those clips on its first run.

How: the renderer writes <clip>__caps.json - exactly what it burned. This
transcribes the finished clip independently, with NO prompt, and compares each
caption's first word against when that word is actually spoken.

    python3 kt_sync_check.py POST_TODAY/KT_LIES/03_THE-DRYER-FUND_57s.mp4 [...]
    exit 1 if any clip fails
"""
import json
import os
import re
import statistics as st
import subprocess
import sys

HOME = os.path.expanduser("~/Kamay")
sys.path.insert(0, HOME)
import kt_words                                                  # noqa: E402

FF = f"{HOME}/bin/ffmpeg"
W = f"{HOME}/whisper.cpp/build/bin/whisper-cli"
M = f"{HOME}/whisper.cpp/models/ggml-small.en.bin"
MEDIAN_MAX = 0.30      # a caption's typical lead, including the deliberate 0.1s lead-in
P90_MAX = 0.50         # and the worst tenth - one long burst may start a word early
                       # 24 Nov 2026: was 0.70. Kamay saw captions late on 70-PERCENT-OF-10-MILLION (passed at
                       # 0.93 before the per-caption re-time); frames read off the posted file showed words on
                       # screen up to ~0.4 s after he said them. A clip past 0.50 is re-timed once, then refused.
LEAD_IN = 0.10


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


EVERY_P90, EVERY_FAR = 0.40, 0.50     # see every_caption()


def every_caption(mp4, bursts):
    """How far EVERY caption is from the moment its first word is said. [(caption start, seconds off)] or None.

    31 Dec 2026, Kamay on the first black and white clip: "why are the captions timing ... so bad delayed". The check
    below passed it: it grades only captions that open right after a pause (21 on that clip) and looks no further than
    0.6 s, so captions drifting inside his sentences were never seen. The aligner (kt_align) knows where each word
    sounds, so every caption is graded. None = no aligner here, or the sound refused its answer."""
    try:
        import torch  # noqa: F401
        import kt_align
    except ImportError:
        return None
    words, first = [], []
    for k, (a, b, text) in enumerate(bursts):
        ws = text.split()
        step = max(b - a, 0.05) / max(1, len(ws))
        for n, w in enumerate(ws):
            if n == 0:
                first.append((len(words), a))
            words.append((round(a + n * step, 3), round(a + (n + 1) * step, 3), w))
    try:
        got = kt_align.align(mp4, 0.0, max(b for _a, b, _t in bursts) + 1.0, words, quiet=True, fill=False)
    except Exception as e:
        print(f"every-caption check skipped: {type(e).__name__}: {e}")
        return None
    if got is words or [w[0] for w in got] == [w[0] for w in words]:
        return None
    out = [(a, a + LEAD_IN - got[i][0]) for i, a in first if i < len(got)]
    return second_opinion(mp4, bursts, out, kt_align)


HEARD_AT = {}      # caption start -> where each of its words is heard (None = not clear), for the captions that are off


def second_opinion(mp4, bursts, graded, kt_align):
    """A caption that looks far off is measured again on its own few seconds of sound (31 Dec 2026).

    13 clips, 13 captions over 0.35 s: 8 were false (said "0.8-1.0 s late", really 0.03-0.05 s: the long pass had put a word
    on the wrong side of a pause) and 3 were real, on screen 0.4-1.0 s EARLY. One grade cannot tell them apart; the
    short piece can. A clear answer (score 0.5+) replaces the first; an unclear one is left as it was."""
    if all(abs(d) <= 0.35 for _a, d in graded):
        return graded
    import numpy as np
    raw = subprocess.run([FF, "-loglevel", "error", "-i", mp4, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
    at = {round(b[0], 3): i for i, b in enumerate(bursts)}
    out = []
    HEARD_AT.clear()
    for a, d in graded:
        i = at.get(round(a, 3))
        if abs(d) > 0.35 and i is not None:
            lo, hi = max(0, i - 3), min(len(bursts), i + 4)
            t0, t1 = max(0.0, bursts[lo][0] - 0.8), bursts[hi - 1][1] + 0.8
            ws, mark = [], 0
            for k in range(lo, hi):
                if k == i:
                    mark = len(ws)
                ws += [(bursts[k][0], bursts[k][1], w) for w in bursts[k][2].split()]
            try:
                r = kt_align._align_chunk(x[int(t0 * 16000):int(t1 * 16000)], ws, t0)
            except Exception:
                r = None
            if r and r[mark] and r[mark][2] >= 0.5:
                d = a + LEAD_IN - r[mark][0]
                # THE WHOLE CAPTION, NOT ITS FIRST WORD (1 Jan 2027): "into this infinite" stood 1.9 s late; the re-time
                # moved only "into", "this infinite" stayed late and the good clip was thrown away.
                HEARD_AT[round(a, 3)] = [round(float(v[0]), 3) if v and v[2] >= 0.3 else None
                                         for v in r[mark:mark + len(bursts[i][2].split())]]
            if abs(d) > 0.35 and heard_there(x, a + LEAD_IN, a + LEAD_IN - d, bursts[i][2].split()[0], kt_align):
                d = 0.0
        out.append((a, d))
    return out


def heard_there(x, shown, graded, word, kt_align):
    """True = the caption is right after all. Listens freely, without being told what he says (31 Dec 2026).

    Both grades above are TOLD the words and must put them somewhere; a stutter or a misheard name pushes a word to the
    wrong place. On 74 waiting clips 43 captions looked off and about 4 in 10 of them were right. Moving a right
    caption is how the late captions were made, so a caption only counts as off when this third listener does not hear
    its word where it is shown."""
    import difflib
    import torch
    t0 = max(0.0, min(shown, graded) - 1.2)
    seg = x[int(t0 * 16000):int((max(shown, graded) + 1.8) * 16000)]
    try:
        model, labels = kt_align._model()
        with torch.inference_mode():
            em, _ = model(torch.tensor(seg)[None])
    except Exception:
        return False
    ids = em[0].argmax(-1).tolist()
    per, words, cur, st0, prev = len(seg) / 16000 / max(1, len(ids)), [], "", 0, 0
    for k, c in enumerate(ids):
        if c != prev and c != 0:
            if labels[c] == "|":
                if cur:
                    words.append((t0 + st0 * per, cur.lower()))
                cur = ""
            else:
                st0 = st0 if cur else k
                cur += labels[c]
        prev = c
    if cur:
        words.append((t0 + st0 * per, cur.lower()))
    w = re.sub(r"[^a-z]", "", word.lower())
    same = lambda t: any(abs(h - t) <= 0.22 and difflib.SequenceMatcher(a=w, b=re.sub(r"[^a-z]", "", v)).ratio() >= 0.55
                         for h, v in words)
    if w and same(shown):
        return True
    if w and same(graded):
        return False
    return any(abs(h - shown) <= 0.15 for h, _v in words)      # misheard, but a word does start right there


def check(mp4):
    """Grade each caption against the WAVEFORM, not against another transcription.

    FIRST VERSION WAS WRONG, 16 Sept 2026, the same afternoon it was written. It
    compared burned captions against a second whisper pass over the finished
    clip, and FAILED a good clip - THE ECONOMY WAS SLUGGISH, "0.4s early". Graded
    against the real sound over 50 pauses, the burned captions were off by a
    median 0.01s; the checker's own reference was the less accurate of the two.
    Two whisper runs over identical audio disagreed by 0.39s. Whisper cannot
    referee whisper.

    So: after every real pause the next word begins exactly where the sound
    rises - that moment is ground truth. Whisper supplies WHICH word starts
    there (it is reliable about words, not about milliseconds), the waveform
    supplies WHEN, and the caption for that word is graded against it.
    """
    side = os.path.splitext(mp4)[0] + "__caps.json"
    if not os.path.exists(side):
        return None, f"no {os.path.basename(side)} - render it again to get one"
    bursts = json.load(open(side))
    tmp = f"/tmp/kt_sync.{os.getpid()}"   # per process
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", mp4, "-ar", "16000", "-ac", "1",
                    "-c:a", "pcm_s16le", tmp + ".wav"], capture_output=True)
    subprocess.run([W, "-m", M, "-f", tmp + ".wav", "-ml", "1", "-sow", "-osrt", "-of", tmp],
                   capture_output=True)
    heard = kt_words.parse_word_srt(tmp + ".srt")
    r = subprocess.run([FF, "-i", tmp + ".wav", "-af", "silencedetect=noise=-38dB:d=0.25",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    onsets = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r)]
    # ALIGN BY ORDER, NOT BY NEAREST MATCH. The second version searched forward
    # for the next caption starting with the same word, and "the", "and",
    # "you" matched the wrong occurrence - reporting 16s errors on a clip whose
    # median was 0.10s. A sequence alignment of the two word lists uses word
    # ORDER, so a repeated word maps to the right instance. It still catches
    # real drift: compressed timestamps keep the words in order, only the times
    # are wrong, and the times are what gets graded.
    import difflib
    cap_words = []                       # (normalised word, burst start if it opens one)
    for a, _b, text in bursts:
        for k, w in enumerate(text.split()):
            cap_words.append((norm(w), a if k == 0 else None))
    hn = [norm(w) for _a, _b, w in heard]
    cn = [w for w, _ in cap_words]
    sm = difflib.SequenceMatcher(a=hn, b=cn, autojunk=False)
    h2c = {}
    for tag, i1, i2, j1, _j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                h2c[i1 + k] = j1 + k
    def graded(onsets):
        out = []
        for t in onsets:
            idx = [n for n, x in enumerate(heard) if t - 0.6 <= x[0] <= t + 0.6]
            if not idx:
                continue
            # WHISPER'S CLOCK MAY NAME THE NEIGHBOUR (3 Nov 2026). The word whisper puts nearest
            # the pause is often one word off - it is reliable about words, not milliseconds - so
            # this graded HE-SKIPPED-A-430K-MAYBACH +0.64s late while every caption sat within
            # 0.02s of its sound (forced alignment, checked onset by onset): at 41.15s the
            # caption "and..." starts at 41.16 and the check graded the NEXT caption instead.
            # With phrase captions the neighbour rarely opened a caption and was skipped; with
            # 2-3 word captions it nearly always does. So every word heard near the pause that
            # opens a caption is a candidate, and the caption is graded by the closest. Real
            # drift (seconds) still fails: no candidate comes near.
            cands = [cap_words[h2c[n]][1] for n in idx
                     if h2c.get(n) is not None and cap_words[h2c[n]][1] is not None]
            # ...and where the two transcripts disagree around the pause, the order map has no
            # pair at all: a caption that opens within 0.6s of the pause on a word whisper
            # heard there is the same word.
            near = {norm(heard[n][2]) for n in idx}
            cands += [a for w, a in cap_words if a is not None and abs(a - t) <= 0.6 and w in near]
            if not cands:
                continue                 # no word at this pause opens a caption
            a0 = min(cands, key=lambda a: abs(a + LEAD_IN - t))
            out.append((a0 + LEAD_IN) - t)
            pairs.append((a0, (a0 + LEAD_IN) - t))
        return out
    pairs = []
    err, how, med_max, p90_max = graded(onsets), "", MEDIAN_MAX, P90_MAX
    best = list(pairs)
    # TOO FEW PAUSES IS NOT A BAD CLIP. 6 Oct 2026: 21 clips failed "too few to
    # judge" - ep_v733zpw four times a run for six runs - while nothing said
    # their captions were wrong. A room whose quiet never falls under -38 dB has
    # no "pauses" at that floor. Quiet is RELATIVE (vsc-factory: 35 dB under the
    # speech; 20 here, where only a word onset is needed): measure the clip's own
    # level and look again, still against the waveform.
    if len(err) < 5:
        lv = subprocess.run([FF, "-i", tmp + ".wav", "-af", "volumedetect", "-f", "null", "-"],
                            capture_output=True, text=True).stderr
        m = re.search(r"mean_volume: (-?[\d.]+) dB", lv)
        floor = float(m[1]) - 20 if m else -38.0
        if floor > -38.0:
            r2 = subprocess.run([FF, "-i", tmp + ".wav", "-af", f"silencedetect=noise={floor:.1f}dB:d=0.25",
                                 "-f", "null", "-"], capture_output=True, text=True).stderr
            pairs.clear()
            e2 = graded([float(x) for x in re.findall(r"silence_end: ([\d.]+)", r2)])
            if len(e2) > len(err):
                err, how, best = e2, f" (pauses at {floor:.0f} dB)", list(pairs)
    # STILL TOO FEW: a music bed under every pause. Then the clip's own words are
    # the reference - whisper against whisper, which disagrees by up to ~0.4s on
    # identical audio (16 Sept), so the bar moves by exactly that and no more.
    # The 16 Sept drift (1.6s growing to 9.5s) fails this by a mile.
    if len(err) < 5:
        e3 = [(a + LEAD_IN) - heard[hi][0] for hi, ci in h2c.items()
              for a in [cap_words[ci][1]] if a is not None]
        if len(e3) >= 8:
            err, how, med_max, p90_max = e3, " (word-referenced: no clear pauses)", 0.40, 0.90
            best = [(a, (a + LEAD_IN) - heard[hi][0]) for hi, ci in h2c.items()
                    for a in [cap_words[ci][1]] if a is not None]
    if len(err) < 5:
        return None, f"only {len(err)} pause-anchored captions - too few to judge"
    # WHAT WAS GRADED, FOR A SECOND CHANCE (29 Oct 2026). 39% of every refused clip (220 of
    # 561) failed "captions vs the sound" - most with a near-zero median and a few late or
    # early captions, which RETIME's single shift cannot fix. SYNC_ANCHORS=<file> writes
    # each graded caption (its start, how far off it was) so kt_render can move each
    # caption to its own word (CAPTION_WARP) and this same check judge it again.
    if os.environ.get("SYNC_ANCHORS"):
        try:
            json.dump(sorted(best), open(os.environ["SYNC_ANCHORS"], "w"))
        except OSError:
            pass
    med = st.median(err)
    p90 = sorted(abs(d) for d in err)[max(0, int(len(err) * 0.9) - 1)]
    ok = abs(med) <= med_max and p90 <= p90_max
    every = every_caption(mp4, bursts)
    if every:
        off = sorted(abs(d) for _a, d in every)
        e90, far = off[int(len(off) * 0.9)] if len(off) > 9 else off[-1], sum(d > EVERY_FAR for d in off)
        med, p90 = st.median(d for _a, d in every), e90      # the re-time reads these: never whisper's guess again
        how += f" [every caption: {len(off)}, worst-10% {e90:.2f}s, {far} over {EVERY_FAR:.1f}s]"
        # THIS GRADE DECIDES (31 Dec 2026). The pause grade is whisper's guess of which word follows a pause; when it
        # was wrong, a clip pinned to 0.04 s was "re-timed" by that guess and came out worse than before.
        # NOT ONE CAPTION OVER HALF A SECOND OFF (31 Dec 2026, Kamay: "never happen again"). The old allowance (2, or 8%)
        # was there for the false alarms the second opinion now clears.
        ok = e90 <= EVERY_P90 and far == 0
        if not ok:
            if os.environ.get("SYNC_ANCHORS"):        # the re-time moves each caption by its own measured error
                try:
                    starts = {round(b[0], 3): b[2].split()[0] for b in bursts if b[2].split()}
                    json.dump({"exact": [[a, d, starts.get(round(a, 3), ""), HEARD_AT.get(round(a, 3)) or [],
                                           next((b[2].split() for b in bursts if round(b[0], 3) == round(a, 3)), [])]
                                         for a, d in sorted(every) if abs(d) > 0.35]}
                              if e90 <= EVERY_P90 else sorted(every), open(os.environ["SYNC_ANCHORS"], "w"))
                except OSError:
                    pass
    else:
        # NOT GRADED = NOT SHIPPED (31 Dec 2026). With no aligner, or a sound it refused, the whisper grade above used to
        # decide alone: the very grade that let the late captions out. The clip is refused and built again instead.
        return False, "TIMING NOT PROVEN - the captions could not be graded against his voice, so the clip is not used"
    # AND NOTHING SPOKEN GOES UNCAPTIONED. 16 Sept 2026: a rule meant to drop a
    # half-syllable deleted five whole seconds of captions from the YWIYC
    # flagship ("...New York City at the Carnegie Deli") and the timing check
    # still passed - there was nothing left there to be late. Coverage is its
    # own question: speech with no caption over it.
    silent = [(a, b) for a, b in re.findall(r"silence_start: ([\d.]+)[\s\S]*?silence_end: ([\d.]+)", r)]
    quiet = [(float(a), float(b)) for a, b in silent]
    def speaking(t):
        return not any(a <= t <= b for a, b in quiet)
    # SOUND IS NOT SPEECH. 3 Oct 2026, member clip 1: the gate failed a gap at
    # 38.9-40.4s that is both men LAUGHING (checked frame by frame, 37.8-40.0s),
    # with every word whisper heard already captioned (100%). Loud enough to beat
    # the silence floor, but nothing there to caption. So a gap only counts when
    # whisper heard a real word inside it - clip 2's dropped "So I..." still fails.
    # Tags like [laughter] / (laughs) / *music* and pure "ha ha" are not words.
    def said(w):
        n = norm(w)
        return bool(n) and not re.match(r"^\s*[\[\(\*]", w) and not re.fullmatch(r"(ha)+h?|(he){2,}h?", n)
    # A WORD IN THE GAP THAT IS CAPTIONED NEXT DOOR IS NOT UNCAPTIONED (9 Nov 2026).
    # 41 of 65 refusals in 10 days were this rule, many at "words captioned 100%"
    # (LIBERACE: 100%, timing worst-10% 0.65s, failed for a 2.2s gap). Whisper's
    # timestamp for a word sat in the gap while the very same word is on screen in
    # the caption just before or after it - a timing nuance the timing grade above
    # already judges. A hole now needs a heard word with NO caption word aligned to
    # it in the two captions around the gap: deleted captions (YWIYC) and a dropped
    # "So I..." still fail exactly as before.
    burst_of = [bi for bi, (_a, _b, text) in enumerate(bursts) for _w in text.split()]
    # THE SAME WORD, SPELT ANOTHER WAY, IS CAPTIONED (22 Nov 2026). GURU-JO-SO-SELLS-HYPNOSIS failed
    # with timing median +0.03s, worst-10% 0.42s and 100% of words captioned, for one 1.6 s "hole":
    # the order map only pairs words spelt identically, so where the clip's second whisper pass hears
    # "the mess" and the caption reads "a mess", or "$1,000" against "thousand", the heard word has no
    # pair and counts as unspoken-for. A heard word now also counts as captioned when the captions
    # just around the gap (the one before it to the two after) hold that word or one within a letter
    # or two of it. Deleted captions (16 Sept, five whole seconds) and a dropped "So I..." still fail:
    # those words are in no caption nearby at all.
    import difflib as _dl
    _near_words = {}
    def _words_around(k):
        if k not in _near_words:
            _near_words[k] = {norm(w) for bi in range(max(0, k - 1), min(len(bursts), k + 3))
                              for w in bursts[bi][2].split() if norm(w)}
        return _near_words[k]
    def captioned_near(hi, k):
        ci = h2c.get(hi)
        if ci is not None and ci < len(burst_of) and burst_of[ci] in (k, k + 1):
            return True
        n = norm(heard[hi][2])
        if not n:
            return True
        near = _words_around(k)
        return n in near or any(_dl.SequenceMatcher(a=n, b=w).ratio() >= 0.8 for w in near if abs(len(w) - len(n)) <= 2)
    holes = []
    for k in range(len(bursts) - 1):
        a, b = bursts[k][1], bursts[k + 1][0]
        if b - a > 1.2 and speaking((a + b) / 2):
            # ONE SHORT WORD IS NOT A HOLE (22 Nov 2026): a lone "the" / "a" / "uh" the second pass hears
            # in a pause is the transcripts disagreeing, not speech left without a caption. A hole is two
            # uncaptioned words, or one of 4+ letters (the dropped "So I..." of 3 Oct still fails).
            miss = [norm(w) for hi, (hs, _he, w) in enumerate(heard)
                    if a + 0.1 <= hs < b - 0.1 and said(w) and not captioned_near(hi, k)]
            if len(miss) >= 2 or any(len(m) >= 4 for m in miss):
                holes.append((round(a, 1), round(b, 1)))
    cw = sum(len(t.split()) for _a, _b, t in bursts)
    cover = cw / max(1, len(heard))
    if holes or cover < 0.85:
        ok = False
    return ok, (f"{len(err)} captions vs the sound{how}  median {med:+.2f}s  worst-10% {p90:.2f}s  "
                f"| words captioned {cover:.0%}" + (f"  UNCAPTIONED SPEECH {holes}" if holes else ""))


def prove(mp4, rerender):
    """For a copy made by its own render (the YouTube cut, a trial hook): graded like the clip itself, 31 Dec 2026.

    These copies were never graded. rerender(env) renders the copy again with that environment. True = on his voice."""
    anchors = os.path.splitext(mp4)[0] + "__anchors.json"
    me = [sys.executable, os.path.abspath(__file__), mp4]
    try:
        s = subprocess.run(me, capture_output=True, text=True, env=dict(os.environ, SYNC_ANCHORS=anchors))
        if s.returncode and os.path.exists(anchors) and "UNCAPTIONED" not in s.stdout and "NOT PROVEN" not in s.stdout:
            rerender(dict(os.environ, CAPTION_WARP=anchors))
            s = subprocess.run(me, capture_output=True, text=True)
    finally:
        if os.path.exists(anchors):
            os.remove(anchors)
    print(f"copy timing: {(s.stdout.strip() or s.stderr.strip())[-260:]}")
    return s.returncode == 0


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    bad = 0
    for mp4 in sys.argv[1:]:
        ok, msg = check(mp4)
        tag = "PASS" if ok else ("????" if ok is None else "FAIL")
        bad += 0 if ok else 1
        print(f"  [{tag}] {os.path.basename(mp4)[:52]:54} {msg}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
