import os,sys,json
sys.path.insert(0,'dm'); os.environ['DM_DIAG']='1'
import dm_reply as r
from datetime import datetime,timezone,timedelta
ig, tok = r.env("IG_USER_ID"), r.env("FB_ACCESS_TOKEN") or r.env("IG_ACCESS_TOKEN")
G=r.G; now=datetime.now(timezone.utc); out=[]
j=r._get(f"{G}/{ig}/media",{"fields":"id,timestamp,comments_count,permalink,caption,media_product_type","limit":25,"access_token":tok})
allk=["WISH","MONEY","MIND","GOLD","DREAM","BRAIN","POWER","SUCCESS","SECRET","FREEDOM","GOAL"]
for m in j.get("data",[]):
    if r._ts(m["timestamp"])<now-timedelta(hours=40): continue
    row={"id":m["id"],"at":m["timestamp"][:16],"type":m.get("media_product_type"),"count":m.get("comments_count"),
         "first":(m.get("caption") or "")[:60]}
    for edge in ("ordered_comments","comments"):
        try:
            c=r._get(f"{G}/{m['id']}/{edge}",{"fields":"id,text,timestamp","limit":50,"access_token":tok})
            data=c.get("data",[]); row[edge]=len(data); row[edge+"_kw"]=sum(1 for x in data if r.matched(x.get("text"),allk,strict=True))
        except Exception as e:
            row[edge]="ERR "+r._safe(e)[:120]
    out.append(row)
json.dump(out,open('state/oneoff_check.json','w'),indent=1)
