import os,sys,json
sys.path.insert(0,'dm')
import dm_reply as r
page, tok = r.env("FB_PAGE_ID"), r.env("FB_ACCESS_TOKEN"); me={page, r.env("IG_USER_ID")}
since="2026-12-29T16:55"; out={"convs_updated":0,"our_msgs":0,"page_link_text_msgs":0,"people_with_link_text_msg":0,"people_with_2plus":0}
url=f"{r.G}/{page}/conversations"; p={"platform":"instagram","fields":"updated_time,messages.limit(15){from,created_time,message}","limit":50,"access_token":tok}
pages=0
while url and pages<4:
    j=r._get(url,p); pages+=1
    for c in j.get("data",[]):
        if c.get("updated_time","")[:16]<since: continue
        out["convs_updated"]+=1; n=0
        for m in (c.get("messages") or {}).get("data",[]):
            if m.get("created_time","")[:16]<since or (m.get("from") or {}).get("id") not in me: continue
            out["our_msgs"]+=1; t=(m.get("message") or "").lower()
            if "freeyourwish" in t or "recorded call" in t: n+=1
        out["page_link_text_msgs"]+=n
        if n: out["people_with_link_text_msg"]+=1
        if n>1: out["people_with_2plus"]+=1
    url=(j.get("paging") or {}).get("next"); p={}
json.dump(out,open('state/oneoff_check.json','w'),indent=1)
