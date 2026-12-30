#!/usr/bin/env python3
"""READ-ONLY (30 Dec 2026): who sent each Instagram offer - the bot that looks, or the instant push (worker)?
An offer in the inbox that state/dms.json has no record of came from the push (or Meta's rule while it was on):
that is a person the bot could not see. Prints counts per day only, no names, no words."""
import collections, json, os, sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dm_reply as m
page, ig, tok = m.env("FB_PAGE_ID"), m.env("IG_USER_ID"), m.env("FB_ACCESS_TOKEN")
cut = datetime.now(timezone.utc) - timedelta(days=int(os.environ.get("WHO_DAYS") or 4))
rec = {r.get("message") for r in json.load(open(m.STATE))["sent"].values()}
mine = m._get(f"{m.G}/{ig}", {"fields": "username", "access_token": tok}).get("username", "")
url, params, days, heads = f"{m.G}/{page}/conversations", {"platform": "instagram", "limit": 20, "access_token": tok,
    "fields": "updated_time,messages.limit(20){id,from,created_time,message}"}, collections.defaultdict(collections.Counter), collections.Counter()
pages = convs = 0
while url and pages < 12:
    j = m._get(url, params); pages += 1; old = False
    for c in j.get("data", []):
        if m._ts(c["updated_time"]) < cut:
            old = True; continue
        convs += 1
        for x in (c.get("messages") or {}).get("data", []):
            if (x.get("from") or {}).get("username") != mine or m._ts(x["created_time"]) < cut:
                continue
            t = (x.get("message") or "").strip()
            day = x["created_time"][:10]
            if x["id"] in rec:
                days[day]["bot"] += 1
            elif "Reply YES and" in t or "Your Wish Is Your Command is ready" in t:
                days[day]["offer not on the bot's record"] += 1
            elif t:
                heads[t[:40].replace("\n", " ")] += 1
    url, params = (None if old else (j.get("paging") or {}).get("next")), {}
print("conversations", convs, "pages", pages)
for k in sorted(days): print(k, dict(days[k]))
print("our other messages:", heads.most_common(14))
try:
    s = m._get(f"{m.G}/{page}/subscribed_apps", {"access_token": tok, "fields": "id,name,subscribed_fields"}); print("page push:", s.get("data"))
except Exception as e: print("page push:", m._safe(e))
