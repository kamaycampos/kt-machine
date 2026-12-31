#!/usr/bin/env python3
"""90 days of the self-filling story + carousel queue on a fake clock."""
import json, os, sys, collections
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carousel_post as C
ON = "on" in sys.argv        # "on" = as if the carousels waiting for his yes had it
q = json.load(open(C.Q))
if ON:
    [c.pop("off", None) for c in q]
now = datetime(2026, 12, 31, 12, tzinfo=timezone.utc); posts = []
while now < datetime(2027, 4, 1, tzinfo=timezone.utc):
    C.refill(q, now)
    for c in q:
        if not c.get("result") and not c.get("off") and now >= datetime.fromisoformat(c["at"].replace("Z", "+00:00")):
            c["result"] = {"media_id": "x", "posted": now.isoformat()}; posts.append((now, c))
    now += timedelta(minutes=20)
new = [(t, c) for t, c in posts if t >= datetime(2027, 1, 1, 6, tzinfo=timezone.utc)]
per = collections.Counter(c["name"][6:16] for _, c in new if c.get("kind") == "story")
per.pop("2027-03-31", None)      # the clock stops inside its last day
assert set(per.values()) == {3} and len(per) >= 89, per
cars = [(t, c) for t, c in new if c.get("kind") != "story"]; last = {}
for t, c in cars:
    b = c.get("of", c["name"])
    assert b not in last or t - last[b] > timedelta(days=35); last[b] = t
    assert not any(w in c["caption"] for w in ("Dec 31", "January 1st", "recorded call")), c["caption"]
for _, c in new:
    for u in c["images"]:
        assert os.path.exists(os.path.join(C.ROOT, u.split("/main/")[1])), u
print("ALL PASS |", len(per), "days x 3 stories |", len(cars), "carousels:", " ".join(f"{t:%d%b}" for t, _ in cars), "|", len(q), "rows kept"); print(cars[0][1]["caption"])
