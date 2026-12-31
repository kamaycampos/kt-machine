#!/usr/bin/env python3
"""dm/critics.py against a fake AI and a fake Instagram."""
import json, os, sys, tempfile
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import critics as C
t = tempfile.mkdtemp(); C.STATE, C.COUNTS = os.path.join(t, "s"), os.path.join(t, "c"); os.environ.update(GROQ_KEY="g", IG_USER_ID="IG", IG_ACCESS_TOKEN="t"); os.environ.pop("GHP_URL", None)
now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+0000"); calls = []; AI = [[0, 2], [0]]
CM = [{"id": "1", "text": "fraud!", "timestamp": now}, {"id": "2", "text": "love it", "timestamp": now}, {"id": "3", "text": "really?", "timestamp": now}, {"id": "4", "text": "mine", "timestamp": now, "from": {"id": "IG"}}]
class R:
    status_code = 200; text = ""
    def __init__(s, j): s.j = j
    def json(s): return s.j
C.requests.get = lambda u, **k: R({"data": [{"id": "M", "comments_count": 4}]} if u.endswith("/media") else {"data": CM})
def post(u, **k):
    if "groq" in u:
        a = AI.pop(0) if AI else None
        return R({"choices": [{"message": {"content": json.dumps({"critics": a})}}]} if a is not None else {"error": 1})
    calls.append((u.split("v21.0/")[1], k["params"].get("hide"))); return R({"success": True})
C.requests.post = post
C.instagram(); assert calls == [("1", "true")], calls          # both readings must agree
C.instagram(); assert len(calls) == 1
CM.append({"id": "5", "text": "liar", "timestamp": now}); os.remove(C.COUNTS)
C.instagram(); assert len(calls) == 1 and "5" not in json.load(open(C.STATE))["ig_seen"], "no AI = nobody touched, it waits"
AI[:] = [[0], [0]]; C.instagram(); assert calls[-1] == ("5", "true")
print("ALL PASS")
