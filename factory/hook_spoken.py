"""THE HOOK IS WHAT HE SAYS (10 Dec 2026). Is the on-screen hook said by Kevin in the clip's first ~3 s?

Kamay, 10 Dec: the KT reels that get views start at the exact moment Kevin says the hook line, and the
text on screen is that line. In 87 posted KT clips, 63% showed a hook whose subject he never says in his
first ~12 words; the top third by views had it 45% of the time, the bottom third 28% (FIRST_3_SECONDS.md rule 2).

    from hook_spoken import first_words, spoken
    words = first_words(srt_text, start_words, t_in)   # his first ~12 words, or None if not found
    ok = spoken(hook_lines, words)                     # True if a subject word / number of the hook is in them

Standalone: python factory/hook_spoken.py work/<id>.srt "<start words>" <in> "hook line 1" "hook line 2"
"""
import re
import sys

N_WORDS = 12        # ~3.5 s of Kevin (he speaks ~3.3 words a second)
# Words every hook formula uses ("The secret to", "This is why you should", "How to", "The rich")
# match nothing about the subject, so they never count as "he said it".
FORMULA = set("""the a an and or but to of in on for is are was were be been it its this that these those with
you your you're yours my me i he she they we his her him their them our at as by from not no do does did done
have has had will would can could should just so if what why how when who whom about into than then there
here one ones all every each any some more most much very really thing things way ways people person secret
secrets never always stop start want need make makes made get gets got know knew real truly actually
wealthy rich because between difference dont doesnt isnt arent cant wont didnt after""".split())
NUMS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
        "eight": "8", "nine": "9", "ten": "10", "twenty": "20", "fifty": "50", "hundred": "100",
        "thousand": "000", "million": "mil", "billion": "bil", "k": "000", "m": "mil", "b": "bil"}


def _toks(text):
    out = []
    for w in re.findall(r"[$]?[0-9][0-9,.]*[kmb]?|[a-z][a-z']*", text.lower()):
        if w[0] in "$0123456789":
            w = w.lstrip("$").rstrip(".")
            m = re.fullmatch(r"([0-9][0-9,.]*)([kmb]?)", w)
            num = m.group(1).replace(",", "") if m else w
            num = re.sub(r"\.0+$", "", num)
            out.append(num.rstrip("0") or "0")          # 5,000 / 5000 / 5k -> "5"; 250,000 -> "25"
            if m and m.group(2): out.append(NUMS[m.group(2)])
        else:
            out.append(NUMS.get(w, w))
    return out


def _key(w):
    """A loose stem: digits as they are, words by their first 4 letters (push/pushes/pushing)."""
    return w if w[:1].isdigit() else w.replace("'", "")[:4]


def subject_keys(hook_lines):
    words = _toks(" ".join(str(x) for x in (hook_lines or [])))
    return {_key(w) for w in words if w not in FORMULA and (w[:1].isdigit() or len(w) >= 3)}


def _cues(srt_text):
    out = []
    for h, m, s, ms, txt in re.findall(r"(\d+):(\d+):(\d+)[,.](\d+) --> [^\n]+\n(.+?)(?:\n\s*\n|\Z)",
                                       srt_text, re.S):
        out.append((int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000, " ".join(txt.split())))
    return out


def first_words(srt_text, start_words, t_in=None, n=N_WORDS, window=20.0):
    """Kevin's first n words of the clip: start_words located in the transcript (near t_in if given)."""
    cues = _cues(srt_text)
    if t_in is not None:
        near = [c for c in cues if t_in - window <= c[0] <= t_in + window]
        cues = near or cues
    raw = " ".join(t for _, t in cues).split()
    norm = [re.sub(r"[^a-z0-9$]", "", w.lower()) for w in raw]
    sw = [re.sub(r"[^a-z0-9$]", "", w.lower()) for w in str(start_words or "").split()]
    sw = [w for w in sw if w]
    if not sw:
        return None
    for i in range(len(norm) - len(sw) + 1):
        if norm[i:i + len(sw)] == sw:
            return " ".join(raw[i:i + n])
    return None


def spoken(hook_lines, words):
    """True when at least one subject word or number of the hook is in his first words."""
    keys = subject_keys(hook_lines)
    if not keys:
        return True              # a hook made only of formula words has no subject to test
    said = {_key(w) for w in _toks(words or "")}
    return bool(keys & said)


if __name__ == "__main__":
    srt, sw, t = open(sys.argv[1], errors="ignore").read(), sys.argv[2], float(sys.argv[3])
    fw = first_words(srt, sw, t)
    print("first words:", fw)
    print("hook subject:", sorted(subject_keys(sys.argv[4:])))
    print("SPOKEN" if fw and spoken(sys.argv[4:], fw) else "NOT SPOKEN")
