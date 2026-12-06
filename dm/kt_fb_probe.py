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
