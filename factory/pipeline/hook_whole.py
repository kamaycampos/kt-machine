"""A HOOK IS A WHOLE THOUGHT (29 Dec 2026, Kamay on a call: "some of the hooks are great. But some of the
other hooks are... sucks" - "The point is every day you should"; "I'm scrolling and I see that... I'm just gonna
scroll down because I don't get it... Why are you posting those clips?").

Root cause: the code-window path (25 Dec) took Kevin's first CLAUSE and, when it did not fit the phone, cut
words off the END down to 3 ("The rich are getting", "how to use", "Your future is", "The fact is"). Every
on-screen hook must now be a complete, clear thought a stranger gets in about a second, and follow one of
OUR proven openers as the guide (Kamay: "Just follow the success patterns. Why are we making stuff up?"; then
"Don't be too stiff... Always looking for the best. Make the rules so we win." - openers guide, they don't gate).

PATTERNS = what our own KT reels show (Instagram views + keyword DMs, 400 reels, 29 Dec 2026):
  How to ___          23 reels, median 1,691 views (6x the 285 median) - "How to shut off your mind" 447,892
  The secret to ___   17 reels, median 1,555, 0.70 DMs per 1,000 views - "The secret to getting what you ask for"
  Do this ___          5 reels, median 901 - "Do this every day if you want more money"
  Never ___           25 reels, median 626 - "Never curse the person who hurt you"
  The rich ___        15 reels, median 581 - "The rich get in before you" 53,322
"Why ___" hooks are BELOW the median (66 reels, median ~250), so they are not a pattern to follow.

    problems(hook) -> list of reasons it is not a whole thought ([] = fine)
    pattern(hook)  -> the proven opener it follows, or ""
"""
import re

PATTERNS = [
    ("How to ___", r"^how to \S+ \S+", "How to shut off your mind", 1691),
    ("The secret to ___", r"^the secret (to|of) \S+", "The secret to getting what you ask for", 1555),
    ("Do this ___", r"^do (this|these|that) \S+", "Do this every day if you want more money", 901),
    ("Never ___", r"^never \S+ \S+", "Never curse the person who hurt you", 626),
    ("The rich ___", r"^(the rich|rich people|wealthy people|all wealthy people|the wealthy) \S+", "The rich get in before you", 581),
]

END_BAD = set("""a an the your my our their his her its this that these those some any every all each more most
of to in on at by for from with into about as than like if and but or so because which who whom whose when where
what how why is are was were be been being am getting get gets got has have had having can could will would
should shall must may might do does did don't doesn't can't won't not just very really also two three four
five first next same other another one ones it's they he she we i you're they're there here
thinks says believes knows means feels wants""".split())
START_BAD = set("and but so because which then or also plus that who whom whose".split())
PRON_SUBJ = re.compile(r"^(it|this|that|they|these|those|he|she|there)\s+(is|was|are|were|'s|does|did|has|had|will|can|would|could)\b", re.I)
COND = re.compile(r"^(if|when|unless|once|whenever|while|until|before|after)\b", re.I)
QUESTION = re.compile(r"^(what|how|why|who|which|where|when|do|does|did|are|is|can|could|would|will|have|has|should)\b", re.I)
FUNC = END_BAD | set("""i me us them him it put take make made go goes going come came say says said know think want
need get up down out off over back now then still even way thing things lot lots""".split())


def text(hook):
    return " ".join(hook) if isinstance(hook, (list, tuple)) else str(hook or "")


def _w(t):
    return [re.sub(r"[^a-z0-9'$]", "", x.lower()) for x in t.split() if re.sub(r"[^a-z0-9'$]", "", x.lower())]


def problems(hook):
    t = re.sub(r"\s+", " ", text(hook)).strip().strip('"').strip()
    w = _w(t)
    out = []
    if len(w) < 4:
        out.append(f"too short to stand alone ({len(w)} words)")
    if len(w) > 11:
        out.append("too long to read in a second")
    if w and w[-1] in END_BAD and not (w[-1] in {"for", "to", "about", "with", "from", "in", "on", "of"}
                                        and re.search(r"(?i)\b(what|who|which|where)\b", t)):
        out.append(f"ends mid-thought on '{w[-1]}'")   # "what you ask for" is whole; "The rich are getting" is not
    if re.search(r"(?i)\b(the|these|those|all the) people$", t):
        out.append("ends on 'the people' (which people?)")
    if w and w[0] in START_BAD:
        out.append(f"starts on a connector '{w[0]}'")
    if t[:1].islower():
        out.append("starts mid-sentence (lower case)")
    if PRON_SUBJ.match(t) and not re.match(r"(?i)^this is (why|how|what)\b", t):
        out.append("starts on a pronoun with no subject")
    if COND.match(t) and "," not in t and not t.endswith("?"):
        out.append("an if/when clause with no result")
    if re.match(r"(?i)^how to \S+$", t) or re.match(r"(?i)^how to\s*$", t):
        out.append("'How to' with nothing after it")
    content = [x for x in w if x not in FUNC and len(x) >= 3]
    if not QUESTION.match(t) and len(content) < 2:
        out.append("no clear subject (fewer than 2 real words)")
    if re.search(r"\b(you|he|they|it) put (it|them|that) up\b", t, re.I):
        out.append("names nothing ('it')")
    return out


def pattern(hook):
    t = text(hook).strip().lower()
    for name, rx, _, _ in PATTERNS:
        if re.match(rx, t):
            return name
    return ""


def good(hook):
    return not problems(hook)


if __name__ == "__main__":
    import sys
    for h in sys.argv[1:]:
        print(f"{h!r}: {problems(h) or 'OK'}  {pattern(h) or '(no proven opener)'}")
