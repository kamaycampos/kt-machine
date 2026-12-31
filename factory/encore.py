"""ENCORE: when the queue is empty, re-post proven winners. Zero Claude tokens (15 Dec 2026, Kamay:
"we cannot stop posting ... without our token limits wall").

Queue (not posted, not done) under MIN -> copy the best old clips back into the queue as new entries:
  - posted 21+ days ago, Instagram views in the brand's top 25%, not encored in the last 45 days
  - best views first; adds up to ADD per run. The poster treats each as a normal new clip.
Runs in the pulse every 20 min (GitHub only, no Mac, no Claude). Fresh clips from the planners still go first
because encores are only added while the queue is short.

    python factory/encore.py            # prints what it added; commits nothing (the caller does)
"""
import datetime as dt, json, os, statistics, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIN, ADD, AGE_D, GAP_D = 4, 6, 21, 45   # MIN 4 (31 Dec 2026, "it should NEVER go completely empty") # MIN 1 (15 Dec 2026): fresh clips flow again - encore only when truly empty
MAN = os.path.join(ROOT, "state", "manifest.json")
AR = lambda f: str(f).startswith(("AR_", "ar_"))

# ENCORE OFF (16 Dec 2026, Kamay: "I do not want older clips ... new clips are the ones that produce
# results, old clips only disrupt"). New clips only.
# 30 Dec 2026, Kamay: "never mind with the rule that no old kt clips ... open the gates of all": repository variable ENCORE=on.
if os.environ.get("ENCORE", "off") != "on":
    print("encore: off (Kamay 16 Dec 2026: new clips only)"); sys.exit(0)

man = json.load(open(MAN))
clips = man["clips"]
queue = [c for c in clips if not c.get("done") and not c.get("posted_at") and not AR(c["file"])]
if len(queue) >= MIN:
    print(f"encore: {len(queue)} clips queued (>= {MIN}) - nothing to do"); sys.exit(0)

views = {}
for r in json.load(open(os.path.join(ROOT, "state", "metrics.json"))):
    v = (r.get("instagram") or {}).get("views")
    if v is not None and not AR(r.get("file", "")):
        views[r["file"]] = max(views.get(r["file"], 0), v)   # newest reading is the highest
if not views:
    print("encore: no view data"); sys.exit(0)
med = statistics.quantiles(views.values(), n=4)[2]   # top-25% line

now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
age = lambda s: (now - dt.datetime.fromisoformat(str(s)[:16])).days if s else 0
last_encore = {}
for c in clips:
    if c.get("encore_of"):
        last_encore[c["file"]] = min(last_encore.get(c["file"], 999), age(c.get("posted_at") or c.get("added_at") or now.isoformat()))
first = {}
for c in clips:
    if c.get("posted_at") and not c.get("encore_of"):
        first.setdefault(c["file"], c)

# COVER REQUIRED (15 Dec 2026, Kamay on a 29-view encore: "without a thumbnail ... does not feel correct"): a clip built
# before the designed covers (13 Nov) posts with a random frame as its cover. Only re-post clips that have one.
pick = [c for f, c in first.items() if not AR(f) and c.get("cover") and views.get(f, 0) >= med and age(c["posted_at"]) >= AGE_D
        and last_encore.get(f, 999) >= GAP_D and f not in {q["file"] for q in queue}]
# CAPTIONS ON HIS VOICE FIRST (31 Dec 2026): every clip posted from 1 Jan 2027 on had each caption graded; older ones never
# did, so they come back only when there is nothing else.
pick.sort(key=lambda c: (c["posted_at"] < "2027-01-01", -views[c["file"]]))
added = []
for c in pick[:ADD]:
    n = {k: v for k, v in c.items() if k in ("file", "caption", "hook", "cta_keyword", "cta_kind", "links", "bytes",
                                             "media_tag", "solo")}
    n.update(done=False, posted_at=None, encore_of=c["posted_at"], added_at=now.isoformat(timespec="minutes"))
    clips.append(n); added.append(f"{c['file']} ({views[c['file']]} views)")
json.dump(man, open(MAN, "w"), indent=1, ensure_ascii=False)
print(f"encore: queue {len(queue)}, top-25% line {med:.0f} views, added {len(added)}:", *added, sep="\n  ")
