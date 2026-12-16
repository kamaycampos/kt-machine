"""THE HOOK MUST BE ONE PLAIN SENTENCE A STRANGER UNDERSTANDS (16 Dec 2026).

Kamay, on "Never miss / 30 people, one week" (31 views): "one of the worst hooks I ever seeing
in our clips, we have so many bad hooks ... define first all the bad of those type of hooks ...
and implement the code rules." Measured on 176 KT and 144 WB clips posted 10 Nov - 15 Dec
(KT Instagram median 245): the bottom fifth were the shapes below; the top were whole plain
sentences that say what YOU get ("How to turn $3,000 into millions" 3,376; "The secret to money
fits in one small book" 7,235; "The rich get in before you" 39,627).

problems(lines) -> list of plain reasons. Empty list = the hook passes these rules.
"""
import re

_NUM = re.compile(r"(\$|\d|\b(one|two|three|four|five|six|seven|eight|nine|ten|hundred|thousand|million|billion|trillion)\b)", re.I)
_SENT_START = {"never", "the", "it", "he", "she", "they", "then", "you", "your", "this", "why", "how",
               "what", "stop", "always", "and", "but", "so", "now", "no"}
_THIRD = re.compile(r"\b(he|she|him|his|her|hers|they|them|their|guru|strangers?|man|woman|guy|monk)\b", re.I)
_YOU = re.compile(r"\b(you|your|yours|you're|yourself)\b", re.I)
_RULE = re.compile(r"^(how |the secret|the only|the #1|(rich|wealthy|healthy|successful|smart|happy|broke|poor) people|"
                   r"all (rich|wealthy|healthy|successful) |the (rich|wealthy|healthiest)|millionaires?|billionaires?)", re.I)
# verbs that need what comes next to make sense ("Never miss ...", "Stop doing ...")
_NEEDS_OBJECT = {"miss", "do", "eat", "drink", "buy", "take", "use", "make", "skip", "ignore", "trust", "say",
                 "read", "let", "get", "keep", "try", "hire", "follow", "give", "pay", "sell", "start", "quit"}


def problems(lines):
    lines = [str(x).strip() for x in (lines or []) if str(x).strip()]
    if not lines:
        return []
    out, t = [], " ".join(lines)
    words = t.split()
    # 1. A PIECE WITH NO SENTENCE: a number and a noun standing alone ("30 people, one week",
    #    "$50,000 a week. Two strangers appeared", "$200 million, then he ...").
    for piece in re.split(r"[,.;:!?]+(?=\s|$)|\s[-–]\s", t):
        w = piece.split()
        if 1 <= len(w) <= 3 and _NUM.search(piece):
            out.append(f"'{piece.strip()}' is a number fragment, not a sentence - put the number inside one plain "
                       "sentence that says what it means for the viewer (\"How to turn $3,000 into millions\")")
            break
    # 2. TWO FRAGMENTS GLUED: a new sentence starts mid-hook with no punctuation
    #    ("First check $52,000 Never worked again").
    for i, w in enumerate(words[1:], 1):
        if w[:1].isupper() and re.sub(r"[^a-z]", "", w.lower()) in _SENT_START and not words[i - 1].endswith((".", "!", "?", ":")):
            out.append(f"two fragments glued together at '{w}' - write ONE sentence")
            break
    # 3. A VERB LEFT HANGING: line 1 ends on a verb that needs its object, and line 2 is not that
    #    object ("Never miss / 30 people, one week").
    if len(lines) > 1:
        last = re.sub(r"[^a-z']", "", lines[0].split()[-1].lower())
        nxt = lines[1].split()[0] if lines[1].split() else ""
        if last in _NEEDS_OBJECT and (_NUM.match(nxt) or nxt[:1].isupper()):
            out.append(f"line 1 ends on '{last}' and line 2 does not finish it - the two lines must read as one sentence")
    # 4. A TINY LINE: a line of 1-2 words means nothing alone ("Never miss").
    if len(lines) > 1 and any(len(l.split()) <= 2 for l in lines) and len(words) < 7:
        out.append("one line is only 1-2 words - a stranger reads line 1 alone first; it must already say something")
    # 5. A STORY ABOUT SOMEONE ELSE: he/she/the guru/two strangers, and nothing for YOU
    #    ("Why he was rich at fifteen" 70, "The guru's love was a lie" 69, "$200 million, then he started teaching" 60).
    if _THIRD.search(t) and not _YOU.search(t) and not _RULE.search(t):
        out.append("a story about someone else (he/she/they) with nothing for the viewer - say what YOU get, learn or avoid")
    # 6. SHOUTING: two or more ALL-CAPS words ("THE VEGETARIAN MONK who ate steak" 83).
    if sum(1 for w in words if len(w) > 2 and w.isupper() and w.isalpha()) >= 2:
        out.append("ALL-CAPS words - write it plainly, in normal case")
    return out


GOOD = ("A GOOD HOOK: one whole plain sentence, 5-10 words, that a stranger understands with no video: "
        "a proven opener (How to / The secret to / Never / This is why / Rich people ...) + the viewer's own "
        "thing (money, debt, body, sleep) + the result. Any number sits inside the sentence and says what it "
        "means for YOU. Line 1 already makes sense alone.")


# WB: THE VAGUE HEALTH HOOK (16 Dec 2026). "What oxygen does for your body", "What music does to
# your brain" (9 views), "The 4-step trick for your body" (1): the payoff is the whole body or brain,
# so a stranger learns nothing and recognises nothing of their own day. WB's Instagram numbers cannot
# rank hook shapes (the same shape got 5 and 960 views), so this rule rests on the shapes that win on
# TikTok (PLANNING.md, 2 Dec): ONE everyday complaint + ONE natural fix ("Two ways to relieve
# heartburn"), or a common belief turned over with a fact ("Why your milk never goes bad").
_VAGUE_END = re.compile(r"\b(to|for|in|on|with)\s+(your|the|you(r)?\s+whole)\s+(body|brain|health|system|cells|organs|mind|insides|life)\b\W*$", re.I)
_VAGUE_DOES = re.compile(r"^(what|how)\b.{0,30}\b(does|do|is doing|affects?|changes?)\b.{0,6}\b(to|for)\s+(your|the)\s+\w+\W*$", re.I)
_COMPLAINT = re.compile(r"\b(tired|fatigue|energy|bloat\w*|heartburn|sleep\w*|insomnia|belly|fat|weight|brain fog|headaches?|"
                        r"migraines?|pain|stress|anxiety|blood pressure|cholesterol|sugar|cravings?|constipation|acne|skin|"
                        r"hair|aging|wrinkles|joints?|inflammation|immune|colds?|digestion|gut|mood|focus|memory)\b", re.I)


def vague_health(lines):
    t = " ".join(str(x).strip() for x in (lines or []) if str(x).strip())
    if not t:
        return []
    if _VAGUE_END.search(t) and not _COMPLAINT.search(t) and not re.search(r"\d", t):
        return ["vague health hook - 'your body / your brain / your health' tells a stranger nothing. Name ONE everyday "
                "complaint and Kevin's ONE fix (\"2 things that stop heartburn\"), or ONE common belief he turns over "
                "with a fact (\"Why your milk never goes bad\")"]
    return []
