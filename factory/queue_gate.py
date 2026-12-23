"""THE PLANNER'S FIRST STEP: is there anything to plan? (11 Dec 2026, Kamay approved)

8-11 Dec the cloud planners used up the account's weekly Claude limit and planning stopped for
everyone. A run on a full queue reads PLANNING.md and transcripts for ~170 turns and plans 2 clips.
Now: queue (built, not posted) + clips in plans not built yet >= FULL (42) -> "SKIP", the run ends at once.
KT's daily movie clip is kept: full queue but under 3 movie clips in stock -> "MOVIE ONLY".

    python factory/queue_gate.py      # prints one line starting SKIP, MOVIE ONLY or PLAN
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FULL = int(os.environ.get("QUEUE_FULL", 42))   # 11 Dec: 30 -> 42 = ~7-8 days at 5-6 posts a day, the longest a used-up weekly Claude limit can stop the planner
AR = lambda f: str(f).startswith(("AR_", "ar_")) or os.path.basename(str(f)).startswith(("AR_", "ar_"))
man = json.load(open(os.path.join(ROOT, "state", "manifest.json")))["clips"]
queue = [c for c in man if not c.get("done") and not c.get("posted_at") and not AR(c["file"])]
plans = os.path.join(HERE, "plans")
done = set(json.load(open(os.path.join(plans, "_done.json")))) if os.path.exists(os.path.join(plans, "_done.json")) else set()
# 23 Dec 2026: a plan whose build already failed once (factory/plans/_failed.json attempts) is no clip on the shelf.
# It sat here as "waiting" until the next factory run, kept the planner from starting, and the queue ran dry.
try:
    tried = json.load(open(os.path.join(plans, "_failed.json"))).get("attempts", {})
except (OSError, ValueError, AttributeError):
    tried = {}
waiting = 0
for f in os.listdir(plans) if os.path.isdir(plans) else []:
    if f.endswith(".json") and not f.startswith("_") and not AR(f) and f[:-5] not in done and not tried.get(f[:-5]):
        try:
            waiting += len(json.load(open(os.path.join(plans, f))).get("clips", []))
        except (OSError, ValueError, AttributeError):
            pass
movies_low = False
# MOVIE ONLY IS OFF WITH THE MOVIE CLIPS (20 Dec 2026, Kamay "Both": 10 KT_EPISODE movie clips in 30 days brought 0 link DMs and 224 median IG views against 365 for single clips - their slots go to single clips. MOVIES=on brings them back)
if os.environ.get("MOVIES", "off").lower() == "on" and not os.path.exists(os.path.join(ROOT, "my_brand", "lane.json")) and os.path.isdir(os.path.join(HERE, "movies")):
    try:
        md = json.load(open(os.path.join(HERE, "movies", "_done.json")))
    except (OSError, ValueError):
        md = {"built": {}, "tries": {}}
    mw = [f[:-5] for f in os.listdir(os.path.join(HERE, "movies")) if f.startswith("mv_") and f.endswith(".json")
          and f[:-5] not in md.get("built", {}) and md.get("tries", {}).get(f[:-5], 0) < 3]
    movies_low = len(mw) + sum(1 for c in queue if c.get("solo")) < 3
have = len(queue) + waiting
if have >= FULL and movies_low:
    print(f"MOVIE ONLY - queue full ({len(queue)} waiting + {waiting} in plans not built yet) but under 3 movie "
          "clips in stock. Do ONLY 'THE DAILY MOVIE CLIP' in PLANNING.md (one movie plan, hand it over as it "
          "says), plan no episodes, then stop.")
elif have >= FULL:
    print(f"SKIP - queue full: {len(queue)} clips waiting + {waiting} in plans not built yet (>= {FULL}). "
          "Report this one line and stop. Read nothing else.")
else:
    print(f"PLAN - {len(queue)} clips waiting + {waiting} in plans not built yet"
          + ". Continue with PLANNING.md.")
