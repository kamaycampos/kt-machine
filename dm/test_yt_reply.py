#!/usr/bin/env python3
"""dm/yt_reply.py against a fake YouTube and a fake AI."""
import json, os, sys, tempfile
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import yt_reply as Y
Y.STATE = os.path.join(tempfile.mkdtemp(), "s.json"); Y.time.sleep = lambda s: None
os.environ.update(YT_REFRESH_TOKEN="x", GROQ_KEY="g"); os.environ.pop("GHP_URL", None)
now = datetime.now(timezone.utc); SCOPE = ["youtube.upload"]; sent = {}; aic = [0]
def th(i, t, who="U", days=0, ours=False):
    r = {"replies": {"comments": [{"snippet": {"authorChannelId": {"value": "ME"}}}]}} if ours else {}
    return {"snippet": {"topLevelComment": {"id": i, "snippet": {"textOriginal": t, "videoId": "V", "authorChannelId": {"value": who},
            "publishedAt": (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")}}}, **r}
KW0 = Y._load(Y.CFG, {})["keywords"][0]
TH = [th("a", KW0), th("b", "love this so much"), th("c", "does it help my cancer?"), th("d", "x", who="ME"), th("e", "hi", ours=True),
      th("f", "old", days=9), th("g", "Buy followers cheap"), th("h", "how do I get rich"), th("i", "🔥🔥")]
class R:
    def __init__(s, j): s.j = j
    def json(s): return s.j
def get(u, **k):
    return R({"items": [{"id": "ME"}]} if u.endswith("channels") else {"items": TH} if u.endswith("Threads") else {"items": [{"id": "V", "snippet": {"title": "T"}}]})
def post(u, **k):
    if "oauth2" in u: return R({"access_token": "t", "scope": " ".join(SCOPE)})
    if "groq" in u:
        aic[0] += 1
        return R({"choices": [{"message": {"content": json.dumps({"answers": [{"id": "b", "act": "reply", "text": "So glad it landed with you, thank you for being here"},
                 {"id": "g", "act": "spam", "text": ""}, {"id": "h", "act": "reply", "text": "You will be rich in 30 days, guaranteed"}]})}}]})
    s = k["json"]["snippet"]; assert s["parentId"] not in sent; sent[s["parentId"]] = s["textOriginal"]; return R({"id": "r"})
Y.requests.get, Y.requests.post = get, post
removed = []; TH.append(th("k", "what a scam, this man is a liar"))
Y.critics.judge = lambda todo: {x["id"] for x in todo if x["id"] == "k"}
Y.critics.youtube = lambda cid, h: removed.append(cid) or True
C = Y._load(Y.CFG, {}); C["per_pass"] = 12; real = Y._load; Y._load = lambda p, d: C if p == Y.CFG else real(p, d)
for k in ("keyword_line", "medical_line", "thanks_line"): assert C[k] and "http" not in C[k]
Y.main(); assert not sent, "no permission = nothing"
SCOPE.append("https://www.googleapis.com/auth/youtube.force-ssl")
Y.main(); assert set(sent) == {"a", "b", "c", "i"}, sent
assert sent["c"] == C["medical_line"] and sent["a"] == C["keyword_line"]
Y.main(); assert sent["h"] == C["thanks_line"] and "g" not in sent, "a refused claim becomes the plain thank you"
n = len(sent); Y.main(); assert len(sent) == n and aic[0] == 2
assert removed == ["k"] and "k" not in sent, "a critic is removed once and never answered"
print("ALL PASS")
