"""PLAN NOW: fire the planner the moment the queue runs low, not on the clock (13 Dec 2026, Kamay).

13 Dec: KT's queue hit 0 and sat dark until the next 8-hourly planner run. Now the pulse (every 20 min)
runs this: clips waiting + clips in plans not built yet < LOW -> open a GitHub issue "PLAN NOW: ...".
The claude.ai planner routine has a webhook trigger on issues titled "PLAN NOW", so it starts at once.
Cooldown: at most one PLAN NOW per COOLDOWN_H hours (a planner that found nothing must not loop and
burn the weekly Claude limit). The issue closes itself once the queue is back over LOW.

    python factory/plan_now.py          # needs gh + GH_TOKEN with issues: write
"""
import datetime as dt, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LOW = 0           # OFF 15 Dec 2026: re-fired the planner every 6 h on thin supply = 13 planner runs on 14 Dec, weekly limit 95%. Was 6.
COOLDOWN_H = 6    # scheduled planners are 8 h apart; this adds at most ~1 extra run on a low day
TITLE = "PLAN NOW"


def gh(*a):
    return subprocess.run(["gh", *a], capture_output=True, text=True, timeout=60)


gate = subprocess.run([sys.executable, os.path.join(HERE, "queue_gate.py")], capture_output=True, text=True).stdout
m = re.search(r"(\d+) (?:clips )?waiting \+ (\d+) in plans", gate)
if not m:
    print("plan_now: could not read queue_gate:", gate.strip()[:200]); sys.exit(0)
have = int(m.group(1)) + int(m.group(2))

r = gh("issue", "list", "--state", "all", "--search", f'"{TITLE}" in:title', "--limit", "5",
       "--json", "number,state,createdAt,title")
issues = [i for i in json.loads(r.stdout or "[]") if i["title"].startswith(TITLE)]
open_ = [i for i in issues if i["state"] == "OPEN"]

if have >= LOW:
    for i in open_:
        gh("issue", "close", str(i["number"]), "--comment", f"Queue back to {have} clips (>= {LOW}).")
    print(f"plan_now: {have} clips (>= {LOW}) - nothing to do"); sys.exit(0)

now = dt.datetime.now(dt.timezone.utc)
last = max((dt.datetime.fromisoformat(i["createdAt"].replace("Z", "+00:00")) for i in issues), default=None)
if last and now - last < dt.timedelta(hours=COOLDOWN_H):
    print(f"plan_now: {have} clips, but a PLAN NOW fired {(now - last).seconds // 60} min ago - waiting"); sys.exit(0)
if os.environ.get("PLAN_NOW_DRY"):
    print(f"plan_now: DRY - would fire ({have} clips)"); sys.exit(0)
for i in open_:   # an old one left open would not fire the webhook again; close it, open a fresh one
    gh("issue", "close", str(i["number"]), "--comment", "Superseded by a new PLAN NOW.")
r = gh("issue", "create", "--title", f"{TITLE}: queue low ({have} clips)",
       "--body", f"Pulse {now:%Y-%m-%d %H:%M} UTC: {have} clips waiting + planned (< {LOW}). "
                 "This issue starts the cloud planner (webhook). It closes itself when the queue is refilled.")
print("plan_now: fired -", (r.stdout or r.stderr).strip())
