"""Did the colour frame beat the designed cover on KT YouTube? (1 Jan 2027, engine/poster.py yt_cover_arm)

Counts only clips posted since the test began ("from" in state/yt_cover_test.json) and at least 3 days old.
Run: python3 factory/yt_cover_check.py
"""
import datetime, json, os, statistics, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:] = [x for x in sys.path if os.path.abspath(x or ".") != os.path.join(ROOT, "factory")]  # factory/queue.py hides Python's own
sys.path.insert(0, os.path.join(ROOT, "engine"))
from poster import yt_cover_arm  # noqa: E402


def main():
    test = json.load(open(os.path.join(ROOT, "state", "yt_cover_test.json")))
    if not test.get("from"):
        print("the cover test has not started")
        return
    old = (datetime.datetime.now() - datetime.timedelta(days=3)).isoformat()
    views = {}
    for e in json.load(open(os.path.join(ROOT, "state", "metrics.json"))):
        v = (e.get("youtube") or {}).get("views")
        if v is not None and not e["file"].startswith("AR_") and test["from"] <= (e.get("posted_at") or "") <= old:
            views[e["file"]] = max(views.get(e["file"], 0), v)
    for arm in ("frame", "designed"):
        got = [v for f, v in views.items() if yt_cover_arm(f) == arm]
        print(arm, len(got), "clips, typical views", int(statistics.median(got)) if got else "-", "best", max(got, default="-"))


if __name__ == "__main__":
    main()
