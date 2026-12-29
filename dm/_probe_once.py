import os,sys,json
sys.path.insert(0,'dm'); os.environ['DM_DIAG']='1'; os.environ.setdefault('DM_RECENT_POSTS','40')
import dm_reply as r
from datetime import datetime,timezone
ig, tok = r.env("IG_USER_ID"), r.env("FB_ACCESS_TOKEN") or r.env("IG_ACCESS_TOKEN")
me=r._get(f"{r.G}/{ig}",{"fields":"username","access_token":tok}).get("username","")
d=r.load(); allk=["WISH","MONEY","MIND","GOLD","DREAM","BRAIN","POWER","SUCCESS","SECRET","FREEDOM","GOAL"]
since="2026-12-29T16:55"
G=r.G; out={"kw":0,"kw_bot_sent":0,"kw_account_reply_not_bot":0,"kw_no_reply":0,"posts_since":[]}
j=r._get(f"{G}/{ig}/media",{"fields":"id,timestamp,comments_count","limit":40,"access_token":tok})
for m in j.get("data",[]):
    c=r._get(f"{G}/{m['id']}/comments",{"fields":"id,text,timestamp,username,replies{username,text}","limit":50,"access_token":tok})
    data=c.get("data",[])
    if m["timestamp"][:16]>=since: out["posts_since"].append({"count":m.get("comments_count"),"given":len(data)+sum(len((x.get('replies') or {}).get('data',[])) for x in data)})
    for x in data:
        if x["timestamp"][:16]<since or not r.matched(x.get("text"),allk,strict=True): continue
        out["kw"]+=1
        reps=[y for y in (x.get("replies") or {}).get("data",[]) if y.get("username")==me]
        if x["id"] in d["sent"]: out["kw_bot_sent"]+=1
        elif reps: out["kw_account_reply_not_bot"]+=1
        else: out["kw_no_reply"]+=1
json.dump(out,open('state/oneoff_check.json','w'),indent=1)
