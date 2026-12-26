"""REPLICATE WHAT BREAKS OUT (26 Dec 2026, Kamay, Muse's point 4: "Replicate what breaks out, stop guessing topics").

Scoring the picker was not enough: a breakout topic has to come back as NEW clips, first, every run.
This finds the KT reels that beat the median by a clear margin and writes each one's topic as the words
Kevin uses in it (hook + his quoted opening), so the planner can find the other moments where he teaches
the same thing:

  HOT   = Instagram views >= HOT_X (5) x the median of KT reels older than 3 days, or 3+ link DMs at 2x
          the median DMs per 1,000 views. Best 8 by views.
  terms = the rarest content words of that reel (rare across all KT reels = the topic, not "money").
  COLD  = words that keep showing up in flat reels (< half the median) and in no hot one: those topics go last.

    python factory/hot_topics.py        # writes state/hot_topics.json and prints the topics
The planner (gh_planner.py) reads it: library episodes with the most hot-topic lines are read first, hot
windows are judged first, and when the queue is full it still plans up to HOT_EXTRA clips on hot topics only.
The scheduler (engine/main.py) gives a built hot clip an early slot.
"""
import json, math, os, re, statistics, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "state", "hot_topics.json")
HOT_X = float(os.environ.get("HOT_X", 5))
TOP = int(os.environ.get("HOT_TOP", 8))
STOP = set("""about above after again against all also always among and another any anybody anyone anything are
around asked because been before being below between both but came can cannot could did does doing done down
during each either else enough even ever every everybody everyone everything exactly from further gets getting
give given going gonna good great have having here hers herself himself his how however into its itself just
keep kevin know knows large least less like little long look made make makes making many maybe might more most
much must myself need never next nobody none nothing now number off often okay once one only onto other others
ourselves out over own people person put quite rather really right said same says see seen several shall she
should show since some somebody someone something sometimes still such sure take tell than that thats the their
theirs them themselves then there these they thing things think this those though thought through thus time times
together told too took toward trudeau under until upon used very want wants was way ways well went were what
whatever when where whether which while who whole whom whose why will with within without would year years yes yet
you your yours yourself yourselves comment send free training manifesting call recording audio would try kevin's
they're you're it's don't i'm that's there's what's we're can't won't didn't doesn't isn't aren't i've you've
we've let's he's she's yeah says explains""".split())


def words(text):
    out = []
    for w in re.findall(r"[a-z][a-z']{3,}", str(text).lower().replace("\u2019", "'")):
        w = w.strip("'")
        w = w[:-2] if w.endswith("'s") else w
        if len(w) >= 4 and "'" not in w and w not in STOP:
            out.append(w)
    return out


def quote(c):
    cap = str(c.get("caption_at_post") or c.get("caption") or "")
    m = re.search(r'says:\s*"(.*)"', cap, re.S)
    if m:
        return m.group(1)
    # older captions retell him in plain sentences: the paragraphs after the call to action, no hashtags
    paras = [p for p in re.split(r"\n\s*\n", cap)[1:] if p.strip() and not p.strip().startswith("#")]
    return " ".join(paras)[:700]


def text_of(c):
    h = c.get("hook")
    h = " ".join(h) if isinstance(h, list) else str(h or "")
    return h + " " + quote(c)


def build(write=True):
    try:
        man = json.load(open(os.path.join(ROOT, "state", "manifest.json")))["clips"]
        met = json.load(open(os.path.join(ROOT, "state", "metrics.json")))
    except (OSError, ValueError, KeyError):
        return {"topics": [], "cold": []}
    by = {c["file"]: c for c in man}
    last = {}
    for s in met if isinstance(met, list) else []:
        f = s.get("file", "")
        if f.startswith("KT") and s.get("at", "") >= last.get(f, {}).get("at", ""):
            last[f] = s
    dms = {}
    try:
        sys.path.insert(0, HERE)
        import money_score
        for r in money_score.build()[0]:
            dms[r["file"]] = r["dms"]
    except Exception:
        pass
    import datetime as dt
    old = (dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(days=3)).strftime("%Y-%m-%dT%H:%M")
    rows = []
    for f, s in last.items():
        c = by.get(f)
        v = (s.get("instagram") or {}).get("views") or 0
        if not c or not v or c.get("encore_of"):
            continue
        rows.append({"file": f, "views": v, "dms": dms.get(f, 0), "posted_at": c.get("posted_at") or "",
                     "text": text_of(c),
                     "hook": " ".join(c["hook"]) if isinstance(c.get("hook"), list) else str(c.get("hook") or "")})
    settled = [r for r in rows if r["posted_at"] and r["posted_at"] <= old]
    if len(settled) < 20:
        return {"topics": [], "cold": []}
    med = statistics.median(r["views"] for r in settled)
    rate = [r["dms"] * 1000 / r["views"] for r in settled if r["views"] >= 100]
    med_rate = statistics.median(rate) if rate else 0
    hot = [r for r in rows if r["views"] >= HOT_X * med
           or (r["dms"] >= 3 and r["views"] >= 100 and r["dms"] * 1000 / r["views"] >= 2 * max(med_rate, 0.5))]
    hot.sort(key=lambda r: -r["views"])
    df = Counter()
    for r in rows:
        df.update(set(words(r["text"])))
    n = len(rows)
    idf = lambda w: math.log((n + 1) / (df.get(w, 0) + 1))
    topics, seen = [], set()
    for r in hot:
        tf = Counter(words(r["text"]))
        terms = sorted(tf, key=lambda w: -(min(tf[w], 3) * idf(w)))
        terms = [w for w in terms if df.get(w, 0) <= max(3, n * 0.03)][:6]
        if len(terms) < 3 or tuple(terms[:3]) in seen:
            continue
        seen.add(tuple(terms[:3]))
        topics.append({"hook": r["hook"], "file": r["file"], "views": r["views"], "dms": r["dms"],
                       "x_median": round(r["views"] / med, 1), "terms": terms})
        if len(topics) >= TOP:
            break
    hot_terms = {w for t in topics for w in t["terms"]}
    flat = Counter()
    for r in settled:
        if r["views"] < 0.5 * med:
            flat.update(set(words(r["text"])))
    hot_df = Counter()
    for r in hot:
        hot_df.update(set(words(r["text"])))
    cold = sorted(w for w, k in flat.items() if k >= 4 and w not in hot_terms and not hot_df.get(w)
                  and df.get(w, 0) <= n * 0.1)[:40]
    out = {"median_views": med, "hot_x": HOT_X, "topics": topics, "cold": cold}
    if write:
        json.dump(out, open(OUT, "w"), indent=1, ensure_ascii=False)
    return out


def score(text, ht):
    """How hot a moment is: for each hot topic, 2+ of its words in the text count (more words, more heat);
    each cold word takes a little off. 0 = no hot topic."""
    ws = set(words(text))
    s = 0.0
    for t in ht.get("topics", []):
        k = len(ws & set(t["terms"]))
        if k >= 2 and ws & set(t["terms"][:2]):   # one of its two rarest words must be there
            s = max(s, k + math.log10(max(t.get("x_median", 1), 1)))
    if s:
        s -= 0.25 * len(ws & set(ht.get("cold", [])))
    return round(max(s, 0.0), 2)


def topic_of(text, ht):
    ws = set(words(text))
    best = max(ht.get("topics", []), key=lambda t: len(ws & set(t["terms"])), default=None)
    return best["hook"] if best and len(ws & set(best["terms"])) >= 2 else ""


if __name__ == "__main__":
    o = build()
    print(f"median {o.get('median_views')} views; hot = {o.get('hot_x')}x")
    for t in o["topics"]:
        print(f"  {t['views']:>6} ({t['x_median']}x, {t['dms']} DMs) {t['hook'][:50]:<50} {', '.join(t['terms'])}")
    print("cold:", ", ".join(o["cold"][:20]))
