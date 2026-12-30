#!/usr/bin/env python3
"""dm/fb_reply.py against a fake Facebook. Run: python3 dm/test_fb_reply.py"""
import json, os, sys, tempfile
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fb_reply as F
now = datetime.now(timezone.utc); iso = lambda **k: (now - timedelta(**k)).strftime("%Y-%m-%dT%H:%M:%S+0000")
tmp = tempfile.mkdtemp(); log = []
F.STATE, F.COUNTS, F.WAIT, F.D.STATE = (os.path.join(tmp, x) for x in ("s.json", "c.json", "w", "dms.json"))
json.dump({"sent": {"C2": {"platform": "facebook", "message": "mid.1"}}}, open(F.D.STATE, "w"))
os.environ.update(FB_PAGE_ID="PAGE", FB_ACCESS_TOKEN="tok", DM_TEXT="LINK TEXT", OFFER_URL="https://x")
META = {"id": "ML", "from": {"id": "PAGE"}, "message": "Just sent it to you 📩 Check your messages (or Message requests)"}
HAND = {"id": "HR", "from": {"id": "PAGE"}, "message": "hahaha love it"}
C = lambda i, t, reps=(), who=("U", "Ann Lee"), **age: {"id": i, "message": t, "created_time": iso(**age), "from": {"id": who[0], "name": who[1]}, "comments": {"data": list(reps)}}
COMMENTS = [C("C1", "Gold", [META], minutes=1), C("C2", "wish 🙏", [HAND], minutes=1), C("C3", "DREAM", minutes=2),
            C("C4", "gold", minutes=30), C("C5", "I love my dream house and my kids", minutes=30), C("C6", "wish", who=("PAGE", "me"), minutes=30),
            C("C7", "wish", days=3), {**C("C8", "wish", minutes=40), "from": None}]
CONV = [{"messages": {"data": [{"id": "m1", "message": "Wish", "from": {"id": "U9"}, "created_time": iso(minutes=1)}]}},
        {"messages": {"data": [{"id": "m2", "message": "wish", "from": {"id": "PAGE"}, "created_time": iso(minutes=1)}]}},
        {"messages": {"data": [{"id": "m3", "message": "wish", "from": {"id": "U8"}, "created_time": iso(days=2)}]}}]
class R:
    content = b"x"
    def __init__(s, j): s.j = j
    def json(s): return s.j
def request(method, url, params=None, timeout=None):
    p = url.split("v21.0/")[1]
    if method == "GET" and p.endswith("video_reels"): return R({"data": [{"id": "V", "comments": {"summary": {"total_count": 8}}}]})
    if method == "GET" and p == "V/comments": return R({"data": COMMENTS})
    if method == "GET" and p.endswith("conversations"): return R({"data": CONV})
    if method == "GET": return R({"message": "@[U] raw" if p == "R-C2" else "Ann Lee fine"})
    log.append((method, p, (params or {}).get("message", ""))); return R({"id": "R-" + p.split("/")[0]})
def post(url, params=None, json=None, timeout=None): log.append(("DM", json["recipient"]["id"], json["message"]["text"])); return R({"message_id": "1"})
F.requests.request, F.requests.post = request, post
F.main()
by = {p.split("/")[0]: m for a, p, m in log if a == "POST"}
assert set(by) == {"ML", "C2", "R-C2", "C4", "C8"}, by.keys()
assert "Check your DMs" in by["ML"] and by["ML"].startswith("@[U]") and "word GOLD" in by["ML"]
assert by["R-C2"].startswith("Ann "), "a tag Facebook ignored becomes the first name"
assert "Check your DMs" not in by["C4"] and "Send me the word GOLD" in by["C4"], "no DM went out: never says it did"
assert by["C8"].startswith("📩")
assert not [x for x in log if x[0] == "DELETE"], "nothing is ever deleted"
assert [x[:2] for x in log if x[0] == "DM"] == [("DM", "U9")]
n = len(log); F.main(); assert len(log) == n, "nothing twice"
print("ALL PASS")
