import os,sys,json,re
sys.path.insert(0,'dm'); os.environ.setdefault('DM_RECENT_POSTS','30')
import dm_reply as r
from datetime import datetime,timezone,timedelta
ig, tok = r.env("IG_USER_ID"), r.env("FB_ACCESS_TOKEN") or r.env("IG_ACCESS_TOKEN")
d=r.load(); kws=r.keywords(); allk=sorted(set(kws)|{"WISH","MONEY","MIND","GOLD","DREAM","BRAIN","POWER","SUCCESS","SECRET","FREEDOM","GOAL"})
cs=r.instagram_comments(ig,tok)
now=datetime.now(timezone.utc); out={"kws":kws,"posts":{}}
for cid,body,when,post,author,rep in cs:
    if r._ts(when) < now-timedelta(hours=48): continue
    k=r.matched(body,allk,strict=True)
    if not k: continue
    p=out["posts"].setdefault(post,{"asked":sorted(r.POST_KWS.get(post,[])),"rows":[]})
    pk=sorted(r.POST_KWS.get(post,kws))
    p["rows"].append({"kw":k,"h_ago":round((now-r._ts(when)).total_seconds()/3600,1),"post_ok":bool(r.matched(body,pk,strict=True)),
        "sent":cid in d["sent"],"seen":cid in d["seen"],"pub_reply":bool(rep)})
json.dump(out,open('state/oneoff_check.json','w'),indent=1)
