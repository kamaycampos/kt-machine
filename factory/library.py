"""THE LIBRARY KEEPS ITSELF FULL (30 Dec 2026, Kamay: "it should NEVER go completely empty").

Counts, every 20 minutes (the pulse), everything between Kevin's channel and the next post:
  posts ready  ->  clips planned  ->  good moments  ->  moments nobody has read  ->  shows not brought in yet
and acts on the FIRST shelf that gets low, not on the last: unread moments low = the factory brings in more shows
(rumble_stock.py + vault.py), which are written down, read and planned by the jobs that follow. The whole supply under
14 days = one GitHub issue (email), two weeks early. A clip posted 45+ days ago frees its minutes for a fresh cut on top.

    python factory/library.py [--dry]        # counts come from state/library.json (gh_planner.py writes it each run)
"""
import datetime as dt, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE]
PER_DAY, COOLDOWN_H = 6, 6


def gh(*a):
    return subprocess.run(["gh", *a], capture_output=True, text=True, timeout=60)


def main():
    import vault
    gate = subprocess.run([sys.executable, os.path.join(HERE, "queue_gate.py")], capture_output=True, text=True).stdout
    m = re.search(r"(\d+) (?:clips )?waiting \+ (\d+) in plans", gate)
    ready, planned = (int(m[1]), int(m[2])) if m else (0, 0)
    try:
        lib = json.load(open(os.path.join(ROOT, "state", "library.json")))
    except (OSError, ValueError):
        lib = {}
    gh("release", "download", "sources", "-p", "sources_index.json", "-D", "/tmp", "--clobber")
    try:
        idx = json.load(open("/tmp/sources_index.json"))
        cat = json.load(open(os.path.join(HERE, "rumble_catalog.json")))
    except (OSError, ValueError):
        print("library: the show list could not be read - next look in 20 min"); return
    left, here = vault.shelf(cat, idx), sum(1 for e in idx.values() if e.get("vault"))
    unread, good = lib.get("unread", 0), lib.get("good", 0)
    # measured on WB (KT not measured yet): 1 in 10 unread moments rates 7+, about 1 in 2 good ones becomes a clip; a vault show holds ~2 moments a 10 min
    clips = ready + planned + good * .5 + unread * .05 + sum(e["dur"] for _, e in left) / 600 * 2 * .05
    print(f"library: {ready} ready + {planned} planned + {good} good moments + {unread} unread | vault: {here} shows in, "
          f"{len(left)} to come | about {clips / PER_DAY:.0f} days of new clips, before any re-cut")
    n = vault.need(idx)
    if n and left and "--dry" not in sys.argv:
        r = gh("run", "list", "--workflow", "factory.yml", "--limit", "10", "--json", "createdAt,event,status")
        runs = json.loads(r.stdout or "[]")
        now = dt.datetime.now(dt.timezone.utc)
        busy = any(x["status"] != "completed" for x in runs) or any(
            x["event"] == "workflow_dispatch" and now - dt.datetime.fromisoformat(x["createdAt"].replace("Z", "+00:00")) < dt.timedelta(hours=COOLDOWN_H) for x in runs)
        if busy:
            print(f"library: wants {n} more shows - the factory is already on it or was started under {COOLDOWN_H} h ago")
        else:
            print(f"library: bringing in {n} more shows", (gh("workflow", "run", "factory.yml").stderr or "- factory started").strip())
    elif not n:
        print("library: shelves full")
    if clips / PER_DAY < 14 and vault.ON and lib and "--dry" not in sys.argv:
        t = "Library: new clips for under 14 days"
        if t not in gh("issue", "list", "--state", "open", "--json", "title", "-q", ".[].title").stdout:
            gh("issue", "create", "--title", t, "--body", "Time to add a new source. Counts: the pulse log, line 'library:'.")


if __name__ == "__main__":
    main()
