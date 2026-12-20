#!/usr/bin/env python3
"""THE MONEY SCORE (20 Dec 2026, Kamay: "keep score of what works ... stop what doesn't, do more of what does, NOW").

copy_lab.py scores wording by views. Views are not the score. The score is money from new people, and the
first money signal the machine can see per clip is a LINK DM: a viewer commented the keyword and the bot sent
the free YWIYC link (state/dms.json). This joins every posted clip to its DMs, its views and its early skip,
then scores what the winners share: topic, hook opener, length, skip at the start.

Writes factory/reports/money_score.md (people read it) and factory/reports/money_score.json (gh_planner.py
reads it and puts the winners in front of the model before it picks moments). Reads only; posts nothing;
changes no clip. Runs on its own or from gh_planner.py.

    python factory/money_score.py            # last 30 days (MONEY_DAYS)
    python factory/money_score.py --brand ar # the AR_ clips in this repo instead
"""
import datetime as dt, json, os, re, statistics as st, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("MONEY_ROOT") or os.path.dirname(HERE)   # MONEY_ROOT: score another factory's checkout (wb-factory, awakened-rise)
DAYS = int(os.environ.get("MONEY_DAYS") or 30)
AR = "--brand" in sys.argv and sys.argv[sys.argv.index("--brand") + 1].lower() == "ar"
MIN_N = 4          # a group smaller than this is shown but never called a winner
OUT_DIR = os.environ.get("MONEY_OUT") or os.path.join(HERE, "reports")
OUT_MD = os.path.join(OUT_DIR, "money_score" + ("_ar" if AR else "") + ".md")
OUT_JS = os.path.join(OUT_DIR, "money_score" + ("_ar" if AR else "") + ".json")

# Topic buckets, read from the hook + slug + first caption lines. First match wins, so order matters.
TOPICS = [
    ("goals, asking, wishes", r"\bgoals?\b|\bask(ing|ed)?\b|universe|\bwish|manifest|chief aim|write (it|them|down)|what you want|intention"),
    ("secrets", r"\bsecret"),
    ("money system (banks, credit, taxes)", r"\bbank|credit|\bdebt|mortgage|\btax|insurance|retire|interest|loan|\brent\b|card"),
    ("words and thoughts", r"\bsay(ing)?\b|\bwords?\b|\bthink|thought|belie|\bmind\b|subconscious|curse|forgive"),
    ("famous person story", r"bruce lee|jordan|einstein|edison|ford|carnegie|rockefeller|buffett|musk|jobs|ziglar|napoleon hill|monk|guru|forbes"),
    ("rich people habits", r"\brich\b|wealthy|millionaire|billionaire"),
]


def load(p, d):
    try:
        return json.load(open(os.path.join(ROOT, p)))
    except (OSError, ValueError):
        return d


def mine(f):
    return str(f).startswith(("AR_", "ar_")) == AR


def hook_text(h):
    return " ".join(h) if isinstance(h, list) else str(h or "")


def topic(text):
    for name, rx in TOPICS:
        if re.search(rx, text, re.I):
            return name
    return "other"


def opener(h):
    w = re.sub(r"[^\w' ]", " ", h).split()
    o = " ".join(w[:3]).lower()
    for k in ("the secret to", "this is why", "how to", "never", "stop", "be careful", "the rich", "rich people",
              "do you know", "all wealthy", "why", "what", "your", "the only"):
        if o.startswith(k):
            return k
    return "other"


def length_of(f):
    m = re.search(r"_(\d+)s\.mp4$", str(f))
    return int(m.group(1)) if m else None


def lbucket(s):
    if s is None:
        return "unknown"
    return "under 45 s" if s < 45 else "45-59 s" if s < 60 else "60-89 s" if s < 90 else "90 s and up"


def sbucket(s):
    if s is None:
        return "unknown"
    return "skip under 40%" if s < 40 else "skip 40-60%" if s <= 60 else "skip over 60%"


def build():
    man = load("state/manifest.json", {"clips": []}).get("clips", [])
    since = (dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(days=DAYS)).strftime("%Y-%m-%dT%H:%M")
    last = {}
    for r in load("state/metrics.json", []):
        if mine(r.get("file", "")):
            last[r["file"]] = r                                  # newest sample of each clip wins
    ig_id = {(r.get("instagram") or {}).get("id"): f for f, r in last.items() if (r.get("instagram") or {}).get("id")}
    fb_id = {}
    for c in man:
        u = ((c.get("links") or {}).get("facebook") or "")
        m = re.search(r"(\d{8,})", u)
        if m:
            fb_id[m.group(1)] = c["file"]
    dms = defaultdict(int); kw = defaultdict(int)
    dmfile = "state/dms_ar.json" if AR and os.path.exists(os.path.join(ROOT, "state", "dms_ar.json")) else "state/dms.json"
    sent = dict(load(dmfile, {}).get("sent") or {})
    sent.update(load(dmfile.replace(".json", "_withheld.json"), {}).get("sent") or {})   # answered by id (dm/answer_ids.py)
    for d in sent.values():
        f = ig_id.get(str(d.get("post"))) or fb_id.get(str(d.get("post")))
        if f and mine(f):
            dms[f] += 1; kw[d.get("keyword") or "?"] += 1
    tt = (load("state/tiktok.json", {}).get("videos") or {})   # TikTok views live here, not in metrics.json
    rows = []
    for c in man:
        f = c.get("file", "")
        if not mine(f) or not c.get("posted_at") or c.get("encore_of"):
            continue
        r = last.get(f, {})
        ig = r.get("instagram") or {}
        ttv = (tt.get(f) or {}).get("view_count") or 0
        views = sum(((r.get(p) or {}).get("views") or 0) for p in ("instagram", "youtube", "facebook")) + ttv
        h = hook_text(c.get("hook"))
        cap = " ".join(str(c.get("caption") or "").splitlines()[1:4])
        rows.append({"file": f, "posted_at": c["posted_at"], "hook": h, "dms": dms.get(f, 0),
                     "ig_views": ig.get("views") or 0, "views": views, "skip": ig.get("reels_skip_rate"),
                     "shares": ig.get("shares") or 0,
                     "pv": dict({p: ((r.get(p) or {}).get("views") or 0) for p in ("instagram", "youtube", "facebook")}, tiktok=ttv), "len": length_of(f), "series": f.split("/")[0],
                     "topic": topic(" ".join([h, f.split("/")[-1].replace("-", " "), cap])), "opener": opener(h)})
    recent = [x for x in rows if x["posted_at"] >= since]
    return rows, recent, kw


def groups(rows, key):
    g = defaultdict(list)
    for x in rows:
        g[x[key]].append(x)
    out = []
    for k, xs in g.items():
        out.append({"group": k, "clips": len(xs), "dms": sum(x["dms"] for x in xs),
                    "dms_per_clip": round(sum(x["dms"] for x in xs) / len(xs), 2), "clips_with_dms": sum(1 for x in xs if x["dms"]),
                    "median_ig_views": int(st.median([x["ig_views"] for x in xs])) if xs else 0})
    return sorted(out, key=lambda o: (-o["dms_per_clip"], -o["median_ig_views"]))


def main():
    rows, recent, kw = build()
    wk = (dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M")
    base = recent if len(recent) >= 20 else rows
    allpc = round(sum(x["dms"] for x in base) / max(len(base), 1), 2)
    top = sorted(base, key=lambda x: (-x["dms"], -x["ig_views"]))
    winners = [x for x in top if x["dms"] >= 3][:8]
    losers = sorted([x for x in base if x["dms"] == 0 and x["skip"] is not None],
                    key=lambda x: (x["ig_views"], -(x["skip"] or 0)))[:6]
    for x in base:
        x["len_b"] = lbucket(x["len"]); x["skip_b"] = sbucket(x["skip"])
    by = {k: groups(base, k) for k in ("topic", "opener", "len_b", "skip_b")}
    good = lambda lst: [o["group"] for o in lst if o["clips"] >= MIN_N and o["clips_with_dms"] >= 3 and o["dms_per_clip"] >= max(1.5 * allpc, 0.3) and o["group"] not in ("other", "unknown")]
    bad = lambda lst: [o["group"] for o in lst if o["clips"] >= MIN_N and o["dms_per_clip"] <= allpc / 2 and o["group"] not in ("other", "unknown")]
    rep = {
        "made_at": dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%dT%H:%MZ"), "days": DAYS if base is recent else "all",
        "clips": len(base), "dms": sum(x["dms"] for x in base), "dms_per_clip": allpc,
        "clips_with_dms": sum(1 for x in base if x["dms"]), "keywords": dict(sorted(kw.items(), key=lambda kv: -kv[1])),
        "winning_topics": good(by["topic"]), "losing_topics": bad(by["topic"]),
        "winning_openers": good(by["opener"]), "losing_openers": bad(by["opener"]),
        "best_length": (good(by["len_b"]) or [None])[0], "by": by,
        "platform_views": {p: sum(x["pv"][p] for x in base) for p in ("instagram", "youtube", "facebook", "tiktok")},
        "last_7_days": {"clips": sum(1 for x in base if x["posted_at"] >= wk), "dms": sum(x["dms"] for x in base if x["posted_at"] >= wk)},
        "winners": [{k: x[k] for k in ("file", "hook", "dms", "ig_views", "skip", "len", "topic")} for x in winners],
        "losers": [{k: x[k] for k in ("file", "hook", "ig_views", "skip", "len", "topic")} for x in losers],
    }
    os.makedirs(os.path.dirname(OUT_JS), exist_ok=True)
    json.dump(rep, open(OUT_JS, "w"), indent=1, ensure_ascii=False)
    L = [f"# Money score ({'Awakened Rise' if AR else os.path.basename(ROOT)}) - {rep['made_at']}", "",
         f"Last {rep['days']} days: {rep['clips']} clips, {rep['dms']} link DMs ({rep['dms_per_clip']} a clip), "
         f"{rep['clips_with_dms']} clips brought any DM. Views by platform: " + ", ".join(f"{k} {v:,}" for k, v in rep["platform_views"].items()) + ". Keywords: " + ", ".join(f"{k} {v}" for k, v in rep["keywords"].items()), "",
         "## Winners (link DMs first)"]
    L += [f"- {x['dms']} DMs, {x['ig_views']:,} IG views, skip {x['skip']}%, {x['len']} s, {x['topic']}: \"{x['hook']}\"" for x in winners] or ["- none yet"]
    L += ["", "## Losers (0 DMs, fewest views)"]
    L += [f"- {x['ig_views']:,} IG views, skip {x['skip']}%, {x['len']} s, {x['topic']}: \"{x['hook']}\"" for x in losers]
    for k, name in (("topic", "Topic"), ("opener", "Hook opener"), ("len_b", "Length"), ("skip_b", "Skip at start")):
        L += ["", f"## {name}", "| group | clips | DMs | DMs a clip | median IG views |", "|---|---|---|---|---|"]
        L += [f"| {o['group']} | {o['clips']} | {o['dms']} | {o['dms_per_clip']} | {o['median_ig_views']:,} |" for o in by[k]]
    L += ["", f"DO MORE: topics {rep['winning_topics'] or '-'}; openers {rep['winning_openers'] or '-'}; length {rep['best_length'] or '-'}.",
          f"DO LESS: topics {rep['losing_topics'] or '-'}; openers {rep['losing_openers'] or '-'}."]
    open(OUT_MD, "w").write("\n".join(L) + "\n")
    print("\n".join(L))


def planner_block(path=None, rules=""):
    """The few lines gh_planner.py adds to its rules. Empty when there is no score yet (the planner runs as before)."""
    try:
        r = json.load(open(path or OUT_JS))
    except (OSError, ValueError):
        return ""
    if not r.get("winners"):
        return ""
    L = ["", f"WHAT BRINGS LINK DMS NOW (money score {r['made_at']}, {r['clips']} clips, {r['dms']} link DMs - the real score, not views):"]
    if r.get("winning_topics"):
        L.append("- PREFER moments on: " + "; ".join(r["winning_topics"]) + ". When two moments pass every rule, pick the one on these.")
    if r.get("losing_topics"):
        L.append("- These bring almost no DMs: " + "; ".join(r["losing_topics"]) + ". Pick one only when it is plainly the best moment in the part.")
    ok = [o for o in r.get("winning_openers") or [] if not rules or f'"{o}' in rules.lower()]   # only openers the rules allow
    if ok:
        L.append("- Of the allowed openers, these brought the most DMs: " + ", ".join(f'"{o}"' for o in ok) + ".")
    if r.get("losing_openers"):
        L.append("- Openers that brought few DMs (use only when nothing else fits): " + ", ".join(f'"{o}"' for o in r["losing_openers"]) + ".")
    if r.get("best_length"):
        L.append(f"- Best length: {r['best_length']}.")
    L.append("- Viewers who stay past second 3 are where DMs come from: the clip must open on the promise to the viewer, never on a story or a famous life.")
    L.append("- The hooks that brought the most DMs (shape to copy, never the words of a different clip):")
    L += [f"  {x['dms']} DMs: \"{x['hook']}\"" for x in r["winners"][:5]]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
