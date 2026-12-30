#!/usr/bin/env python3
"""Comment -> DM, checked against a fake Meta API. Run: python3 dm/test_dm_reply.py

Proves: a whole-word keyword in any case gets ONE DM, 'brainstorm' does not,
comments older than Meta's 7-day window are skipped, the member's own comments
are skipped, a comment the account already answered (Meta's own rule) is skipped,
a second run sends nothing twice, and the link always rides with no #ad line."""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dm_reply as m

now = datetime.now(timezone.utc)
iso = lambda d: (now - d).strftime("%Y-%m-%dT%H:%M:%S+0000")
sent = []


class R:
    content = b"x"

    def __init__(self, j):
        self._j = j

    def json(self):
        return self._j


def get(url, params=None, timeout=None):
    url = url.replace("/ordered_comments", "/comments")   # 26 Dec 2026: both lists are read, merged by id
    if url.endswith("/conversations"):
        return R({"data": []})
    if url.endswith("/IG"):
        return R({"username": "me_myself"})
    if url.endswith("/IG/media"):
        return R({"data": [{"id": "M1", "timestamp": iso(timedelta(days=1)), "caption": "Comment BRAIN and I'll send it"},
                           {"id": "M2", "timestamp": iso(timedelta(days=1)), "caption": "Comment MONEY and I’ll send it"},
                           {"id": "M3", "timestamp": iso(timedelta(days=1)), "caption": "No ask here. MONEY talk."}]})
    # 4 Nov 2026: a blank comment (a GIF, or words Instagram withheld) is never answered, even on an asking post
    if url.endswith("/M2/comments"):
        return R({"data": [{"id": "c7", "timestamp": iso(timedelta(hours=1)), "username": "eve"}]})
    if url.endswith("/M3/comments"):
        return R({"data": [{"id": "c8", "text": "", "timestamp": iso(timedelta(hours=1)), "username": "fay"}]})
    if url.endswith("/M1/comments"):
        return R({"data": [
            {"id": "c1", "text": "Brain!", "timestamp": iso(timedelta(hours=2)), "username": "ann"},
            {"id": "c2", "text": "brainstorm idea", "timestamp": iso(timedelta(hours=2)), "username": "bob"},
            {"id": "c3", "text": "BRAIN", "timestamp": iso(timedelta(days=9)), "username": "old"},
            {"id": "c4", "text": "money please", "timestamp": iso(timedelta(hours=1)), "username": "cy"},
            {"id": "c5", "text": "Comment BRAIN for the link", "timestamp": iso(timedelta(hours=1)), "username": "me_myself"},
            {"id": "c6", "text": "MONEY", "timestamp": iso(timedelta(hours=1)), "username": "dee",
             "replies": {"data": [{"username": "me_myself", "text": "Just sent it to you - check your messages"}]}},
            # 16 Nov 2026: a chatty reply by the account ("hahaha") is NOT an answer - she still gets the link
            {"id": "c7", "text": "money pls", "timestamp": iso(timedelta(hours=1)), "username": "mel",
             "replies": {"data": [{"username": "me_myself", "text": "@mel hahaha"}]}}]})
    if url.endswith("/PG/video_reels"):
        return R({"data": [{"id": "V1"}]})
    if url.endswith("/V1/comments"):
        return R({"data": [
            {"id": "f1", "message": "MONEY", "created_time": iso(timedelta(hours=3)), "from": {"id": "u9"}},
            {"id": "f2", "message": "money", "created_time": iso(timedelta(hours=3)), "from": {"id": "PG"}},
            # 6 Dec 2026: Meta's own rule answered this one on Facebook (its public reply under it, from the Page)
            {"id": "f3", "message": "WISH money", "created_time": iso(timedelta(hours=3)), "from": {"id": "u8"},
             "comments": {"data": [{"from": {"id": "PG"}, "message": "Just sent it to you - check your messages"}]}}]})
    raise AssertionError(url)


public = []


def post(url, params=None, json=None, timeout=None):
    if url.endswith("/replies") or url.endswith("/comments"):     # the public reply (IG / Facebook)
        public.append((url.split("/")[-2], url.split("/")[-1], (params or {}).get("message", "")))
        return R({"id": "r1"})
    sent.append((json["recipient"]["comment_id"], json["message"]["text"]))
    return R({"message_id": "mid"})


m.requests.get, m.requests.post = get, post
m.STATE = os.path.join(tempfile.mkdtemp(), "dms.json")
m.COUNTS = os.path.join(tempfile.mkdtemp(), "counts.json")   # never the real /tmp counters
# the real flow config and state stay untouched: test with the flow off, in a temp folder
_tmp = tempfile.mkdtemp()
import flow as _fl
_fl.CONFIG, _fl.STATE = os.path.join(_tmp, "cfg.json"), os.path.join(_tmp, "flow.json")
json.dump({"mode": "off"}, open(_fl.CONFIG, "w"))
os.environ.update(DM_AUTO="on", OFFER_URL="https://example.com/me", KT_CTA_KEYWORDS="BRAIN,MONEY",
                  IG_USER_ID="IG", IG_ACCESS_TOKEN="it", FB_PAGE_ID="PG", FB_ACCESS_TOKEN="ft")
m.run()
first = sorted(c for c, _ in sent)
m.run()
assert first == ["c1", "c4", "c7", "f1"], first
assert len(sent) == 4, "a second run must send nothing"
assert all("#ad" not in t and "https://example.com/me" in t for _, t in sent)
assert set(json.load(open(m.STATE))["sent"]) == {"c1", "c4", "c7", "f1"}
pub = {c: (kind, text) for c, kind, text in public}
assert sorted(pub) == ["c1", "c4", "c7", "f1"] and len(public) == 4, public
assert pub["f1"][0] == "comments" and "Messenger" in pub["f1"][1], "Facebook: a comment under theirs, pointing to Messenger"
assert all(pub[c][0] == "replies" and "Messenger" not in pub[c][1] for c in ("c1", "c4", "c7"))
public.clear()

# AWAKENED RISE (2 Nov 2026): her own keys, words and link; a key without DM permission
# leaves every keyword comment waiting, so the first pass with the right key answers them.
sent.clear()
real_post = post
refuse = [True]


def ar_post(url, params=None, json=None, timeout=None):
    if refuse[0] and not url.endswith("/replies"):
        return R({"error": {"message": "(#230) Requires instagram_manage_messages permission to manage the object"}})
    return real_post(url, params, json, timeout)


m.requests.post = ar_post
m.SINCE = ""
m.BRAND, m.STATE = "AR_", os.path.join(tempfile.mkdtemp(), "dms_ar.json")
os.environ.update(AR_OFFER_URL="https://example.com/her", AR_CTA_KEYWORDS="MONEY",
                  AR_IG_USER_ID="IG", AR_IG_ACCESS_TOKEN="it", AR_FB_PAGE_ID="PG", AR_FB_ACCESS_TOKEN="ft")
for _ in range(4):                       # more passes than the 3-try limit
    m.run()
assert sent == [], sent
d = json.load(open(m.STATE))
assert not d["sent"] and "c4" not in d["seen"] and "f1" not in d["seen"], d["seen"]
assert len(d["errors"]) <= 2, "one permission error per platform, not one per pass"
refuse[0] = False
m.run()
assert sorted(c for c, _ in sent) == ["c4", "f1"], sent      # MONEY only - BRAIN is Kevin's word
assert all(t == "Hey! Thanks for commenting. Here it is: https://example.com/her" for _, t in sent), sent
# comments from before the cutoff were answered by hand: never a second DM
sent.clear()
m.SINCE = (now + timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%S")
m.STATE = os.path.join(tempfile.mkdtemp(), "dms_ar.json")
m.run()
assert sent == [], sent
# 16 Nov 2026: on her Instagram Meta's own rule answers first. A fresh keyword comment is left
# alone (and not marked seen); once the wait is over and the account still has not replied, the
# bot answers it. Facebook waits the same way since 6 Dec (f1 is 3 h old, past the wait).
sent.clear()
m.SINCE = ""
m.STATE = os.path.join(tempfile.mkdtemp(), "dms_ar.json")
m.WAIT = timedelta(hours=2)              # c4 is 1 hour old: too fresh
m.run()
assert sorted(c for c, _ in sent) == ["f1"], sent
assert "c4" not in json.load(open(m.STATE))["seen"]
m.WAIT = timedelta(minutes=3)
m.run()
assert sorted(c for c, _ in sent) == ["c4", "f1"], sent
m.WAIT = timedelta(0)
os.environ["AR_CTA_KEYWORDS"] = ""
assert m.keywords() == [], "her account must never fall back to Kevin's words"
# 30 Dec 2026: no username may reach the public state file, and the same person is still recognised
os.environ["AR_CTA_KEYWORDS"] = "MONEY"
sent.clear()
m.STATE = os.path.join(tempfile.mkdtemp(), "dms_ar.json")
m.run()
raw_ = open(m.STATE).read()
assert sent and not any(f'"{n}"' in raw_ for n in ("ann", "cy", "mel", "dee")), "a username was written"
assert m._who("Ann") == m._who("ann") and m._who(m._who("ann")) == m._who("ann") and m._who("ann") != m._who("bob")

# 30 Dec 2026: Meta refuses a big read -> the same page is asked again smaller, in the same pass
calls = []


def small_get(url, params=None, timeout=None):
    calls.append(dict(params or {}))
    if params.get("limit") == 25:
        return R({"error": {"message": "Please reduce the amount of data you're asking for, then retry your request"}})
    return R({"data": [{"id": "c"}]})


_fl.requests.get = small_get
assert _fl.read_page("u", {"limit": 25, "fields": "messages.limit(8){id}"}) == {"data": [{"id": "c"}]}
assert calls[1]["limit"] == 10 and "limit(5)" in calls[1]["fields"], calls
print("comment -> DM: all checks pass")
