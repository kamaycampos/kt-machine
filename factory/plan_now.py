"""PLAN NOW: start the GitHub planner the moment the queue runs low (13 Dec 2026; GitHub Models since 15 Dec).

The pulse (every 20 min) runs this: clips waiting + clips in plans not built yet < LOW -> `gh workflow run
gh_planner.yml` (gpt-4.1 on GitHub Models, $0, no Claude limit). Cooldown: at most one start per COOLDOWN_H
hours, so a planner that found nothing does not loop on the free tier's daily request limit.

    python factory/plan_now.py          # needs gh + GH_TOKEN with actions: write
"""
import datetime as dt, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LOW = 12          # 23 Dec 2026: keep ~2 days (6 posts a day) on the shelf - plan whenever under it (was 6: ran dry)
COOLDOWN_H = 3    # gh_planner also runs every 6 h by itself; this adds at most one start in between


def gh(*a):
    return subprocess.run(["gh", *a], capture_output=True, text=True, timeout=60)


gate = subprocess.run([sys.executable, os.path.join(HERE, "queue_gate.py")], capture_output=True, text=True).stdout
m = re.search(r"(\d+) (?:clips )?waiting \+ (\d+) in plans", gate)
if not m:
    print("plan_now: could not read queue_gate:", gate.strip()[:200]); sys.exit(0)
have = int(m.group(1)) + int(m.group(2))
if have >= LOW:
    print(f"plan_now: {have} clips (>= {LOW}) - nothing to do"); sys.exit(0)
r = gh("run", "list", "--workflow", "gh_planner.yml", "--limit", "1", "--json", "createdAt")
runs = json.loads(r.stdout or "[]")
now = dt.datetime.now(dt.timezone.utc)
last = dt.datetime.fromisoformat(runs[0]["createdAt"].replace("Z", "+00:00")) if runs else None
if last and now - last < dt.timedelta(hours=COOLDOWN_H):
    print(f"plan_now: {have} clips, but the planner ran {int((now - last).total_seconds() // 60)} min ago - waiting"); sys.exit(0)
if os.environ.get("PLAN_NOW_DRY"):
    print(f"plan_now: DRY - would start gh_planner ({have} clips)"); sys.exit(0)
r = gh("workflow", "run", "gh_planner.yml")
print(f"plan_now: {have} clips - gh_planner started", (r.stdout or r.stderr).strip())
