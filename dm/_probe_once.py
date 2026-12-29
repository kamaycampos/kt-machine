import os, json, requests
G="https://graph.facebook.com/v21.0"
page=os.environ["FB_PAGE_ID"]; ptok=os.environ["FB_ACCESS_TOKEN"]; ig=os.environ["IG_USER_ID"]
d=json.load(open("state/dms.json"))
o={"meta_dms_since_1655":0,"meta_dms_times":[],"convs_read":0,"swap_comments":[]}
url=f"{G}/{page}/conversations"; params={"platform":"instagram","limit":50,"fields":"updated_time,messages.limit(15){message,from,created_time}","access_token":ptok}
pages=0
while url and pages<8:
    j=requests.get(url,params=params).json(); pages+=1
    for c in j.get("data",[]):
        o["convs_read"]+=1
        if c.get("updated_time","")<"2026-12-29T16:55": url=None; break
        for m in (c.get("messages") or {}).get("data",[]):
            t=m.get("message") or ""
            if (m.get("from") or {}).get("id") in (page,ig) and "send you the rest" in t and "Command, the full audio" in t and m.get("created_time","")>="2026-12-29T16:55":
                o["meta_dms_since_1655"]+=1; o["meta_dms_times"].append(m["created_time"][11:16]+(" name" if t.startswith("Hey ") and not t.startswith("Hey!") else ""))
    else:
        url=(j.get("paging") or {}).get("next"); params={}
for cid,v in d.get("swapped",{}).items():
    j=requests.get(f"{G}/{cid}",params={"fields":"timestamp,username","access_token":ptok}).json()
    o["swap_comments"].append({"comment_time":j.get("timestamp","")[11:19],"swap_at":v["at"][11:19],"is_kamay":j.get("username")=="kamay_herranen"})
json.dump(o,open("state/oneoff_check.json","w"),indent=1)
