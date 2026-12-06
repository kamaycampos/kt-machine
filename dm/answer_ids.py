#!/usr/bin/env python3
"""ANSWER COMMENTS INSTAGRAM WITHHOLDS FROM THE LIST (5 Dec 2026, Kamay: "comment replies + DM links
are missing on LOTS of comments"). Read in Instagram itself: 6 "Money" comments by 6 strangers on
4-5 Dec were never in the /comments list the bot reads (the reel's count says they exist). Their ids
are visible on the post itself (instagram.com/p/<code>/c/<comment id>/). This takes such ids and:

    python3 dm/answer_ids.py ID [ID...]          # READ ONLY: can the API read each one by id?
    python3 dm/answer_ids.py --send ID [ID...]   # send the bot's own DM + public reply to each

The same rules as dm_reply: a keyword comment only, inside Meta's 7-day window, never one already in
state (sent), never one the account already answered automatically. Every send goes into
state/dms_withheld.json (its own file: the heartbeat stays the only writer of dms.json); dm_reply
reads it as "sent", so the 15-second bot can never DM that person a second time.
"""
import json
import os
import sys
from datetime import datetime, timezone

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dm_reply as m  # noqa: E402


def main(argv):
    send = "--send" in argv
    ids = [a.strip() for a in argv if a.strip().isdigit()]
    if not ids:
        print("no comment ids given")
        return 0
    page, tok = m.env("FB_PAGE_ID"), m.env("FB_ACCESS_TOKEN") or m.env("IG_ACCESS_TOKEN")
    link = m.env("OFFER_URL").strip()
    text = (m.env("DM_TEXT") or m.DEFAULT_TEXT).format(link=link, disclosure="").strip()
    kws, d, now = m.keywords(), m.load(), datetime.now(timezone.utc)
    try:
        mine = json.load(open(m.STATE.replace(".json", "_withheld.json")))
    except (OSError, ValueError):
        mine = {}
    mine.setdefault("sent", {})
    done = 0
    for cid in ids:
        try:
            c = m._get(f"{m.G}/{cid}", {"fields": "id,text,timestamp,username,hidden,media{id,permalink},"
                                                  "replies{username,text}", "access_token": tok})
        except Exception as e:
            print(f"{cid}: API cannot read it by id - {m._safe(e)}")
            continue
        kw = m.matched(c.get("text"), kws)
        age = now - m._ts(c["timestamp"])
        auto = [r for r in (c.get("replies") or {}).get("data", []) if m._is_auto_reply(r.get("text"))]
        print(f"{cid}: readable by id | keyword {kw} | {age.days}d {age.seconds // 3600}h old | hidden "
              f"{c.get('hidden')} | auto-answered {bool(auto)} | {(c.get('media') or {}).get('permalink', '')}")
        if not send:
            continue
        if not kw or cid in d["sent"] or auto or age > m.WINDOW:
            print(f"  not sent (keyword {kw}, already sent {cid in d['sent']}, auto {bool(auto)}, age {age})")
            continue
        try:
            rec = {"platform": "instagram", "post": (c.get("media") or {}).get("id", ""), "keyword": kw,
                   "comment_at": c["timestamp"], "sent_at": now.isoformat(), "route": "answer_ids (withheld)"}
            rec["message"] = m.private_reply(page, tok, cid, text)
            r = requests.post(f"{m.G}/{cid}/replies", timeout=m.T, params={
                "message": os.environ.get("DM_PUBLIC_TEXT") or "Just sent it to you - check your messages \U0001F4E9",
                "access_token": tok})
            rec["public_reply"] = "ok" if r.ok and "id" in (r.json() or {}) else \
                (r.json() or {}).get("error", {}).get("message", "")[:120]
            d["sent"][cid] = rec
            mine["sent"][cid] = rec
            done += 1
            print(f"  SENT: DM {rec['message'][:12]}... public reply {rec['public_reply']}")
        except Exception as e:
            print(f"  send FAILED - {m._safe(e)}")
    if send and done:
        json.dump(mine, open(m.STATE.replace(".json", "_withheld.json"), "w"), indent=1)
    print(f"answer_ids: {done} sent of {len(ids)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
