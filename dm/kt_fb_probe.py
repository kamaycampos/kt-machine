#!/usr/bin/env python3
"""READ-ONLY (5 Dec 2026): what can KT's Page key do on the new page "What do you want?"
Prints the page name, the key's scopes (debug_token), and whether reels/comments/posting reads work.
Sends nothing, posts nothing; never prints a token."""
import os, requests
G = "https://graph.facebook.com/v21.0"
page, tok, itok = os.environ.get("FB_PAGE_ID", ""), os.environ.get("FB_ACCESS_TOKEN", ""), os.environ.get("IG_ACCESS_TOKEN", "")
def get(path, **p):
    p["access_token"] = p.pop("tok", tok)
    try:
        j = requests.get(f"{G}/{path}", params=p, timeout=30).json()
    except Exception as e:
        return {"exc": str(e)[:100]}
    return j
print("page key == instagram key:", tok == itok)
j = get(page, fields="name,id,instagram_business_account,tasks")
print("page:", j.get("name"), "ig linked:", bool(j.get("instagram_business_account")), "err:", (j.get("error") or {}).get("message"))
for label, k in (("FB_ACCESS_TOKEN", tok), ("IG_ACCESS_TOKEN", itok)):
    d = get("debug_token", input_token=k, tok=k).get("data") or {}
    print(label, "type", d.get("type"), "valid", d.get("is_valid"), "expires", d.get("expires_at"),
          "profile", d.get("profile_id") == page, "\n  scopes:", sorted(d.get("scopes") or []),
          "\n  granular:", [(g.get("scope"), len(g.get("target_ids") or [])) for g in d.get("granular_scopes") or []])
for label, path, kw in (("video_reels", f"{page}/video_reels", {"fields": "id,created_time", "limit": 5}),
                        ("videos", f"{page}/videos", {"fields": "id,created_time", "limit": 5}),
                        ("posts", f"{page}/posts", {"fields": "id,created_time", "limit": 5}),
                        ("feed", f"{page}/feed", {"fields": "id,created_time", "limit": 5}),
                        ("conversations", f"{page}/conversations", {"limit": 2})):
    j = get(path, **kw)
    print(f"{label}: {len(j.get('data', [])) if 'data' in j else 'ERR ' + str((j.get('error') or {}).get('message'))[:120]}",
          [x.get("created_time", "")[:16] for x in j.get("data", [])])
    if label in ("video_reels", "posts", "videos") and j.get("data"):
        c = get(f"{j['data'][0]['id']}/comments", fields="id,message,created_time", limit=10)
        print(f"  comments on newest {label}: {len(c.get('data', [])) if 'data' in c else 'ERR ' + str((c.get('error') or {}).get('message'))[:120]}")
# 6 Dec 2026: the DM bot's exact call (video_reels -> comments with `from`, filter stream) per reel.
# Prints counts and errors only - never a commenter's name (this repo's logs are public).
r = get(f"{page}/video_reels", fields="id,created_time", limit=10)
for v in r.get("data", []):
    for f in ("id,message,created_time,from", "id,message,created_time"):
        c = get(f"{v['id']}/comments", fields=f, limit=50, filter="stream")
        err = (c.get("error") or {})
        print(f"reel {v['id']} {v.get('created_time','')[:16]} fields[{f.count(',')+1}]:",
              f"{len(c['data'])} comments, from present on {sum(1 for x in c['data'] if x.get('from'))}" if "data" in c
              else f"ERR code {err.get('code')} {str(err.get('message'))[:90]}")
# 6 Dec 2026: read back the bot's Facebook answers + what kind of account the refused commenters are.
import json as _j
try:
    _d = _j.load(open("state/dms.json"))
except Exception:
    _d = {"sent": {}, "tries": {}}
for cid, rec in _d.get("sent", {}).items():
    if rec.get("platform") == "facebook":
        rr = get(f"{cid}/comments", fields="id,from", limit=10)
        print("sent", cid[-6:], "public replies under it by the page:",
              sum(1 for x in rr.get("data", []) if (x.get("from") or {}).get("id") == page), (rr.get("error") or {}).get("message"))
for cid in [k for k in _d.get("tries", {}) if "_" in k]:
    a = get(cid, fields="id,from{id}")
    b = get(cid, fields="id,can_reply_privately,message")
    print("refused", cid[-6:], "from readable:", "from" in a, "err:", str((a.get("error") or {}).get("message"))[:60],
          "| can_reply_privately:", b.get("can_reply_privately"), str((b.get("error") or {}).get("message"))[:60])
c = get(f"{page}/conversations", limit=5, fields="updated_time,message_count")
print("page inbox conversations:", [(x.get("updated_time", "")[:16], x.get("message_count")) for x in c.get("data", [])], (c.get("error") or {}).get("message"))

# 6 Dec 2026: the bot's own Facebook reader (with the replies under each comment), counts only.
try:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    import dm_reply as _m
    _cs = _m.facebook_comments(_os.environ["FB_PAGE_ID"], _os.environ["FB_ACCESS_TOKEN"])
    _page = _os.environ["FB_PAGE_ID"]
    print(f"bot reader: {len(_cs)} Facebook comments, {sum(1 for c in _cs if c[5])} already answered "
          f"by the Page (auto-reply text), {sum(1 for c in _cs if _page in c[5])} of those by this Page id")
except Exception as _e:
    print("bot reader FAILED:", type(_e).__name__, _m._safe(_e)[:200] if "_m" in dir() else "")
