import os, json, requests
from concurrent.futures import ThreadPoolExecutor
G="https://graph.facebook.com/v21.0"
page=os.environ["FB_PAGE_ID"]; tok=os.environ["FB_ACCESS_TOKEN"]; ig=os.environ["IG_USER_ID"]; us=(page,ig)
s=json.load(open("state/dms.json")); SINCE="2026-12-29T16:55"
def user(cid):
    try: return requests.get(f"{G}/{cid}",params={"fields":"username","access_token":tok},timeout=20).json().get("username")
    except Exception: return None
cids=list(s.get("swapped",{}))+[c for c,t in s["seen"].items() if t>=SINCE]
with ThreadPoolExecutor(6) as ex: vis=set(filter(None,ex.map(user,dict.fromkeys(cids))))
vis|={r.get("user") for r in s["sent"].values()}
o={"what":"plain Meta DM since rule went on for Instagram","visible_commenters_read":len(vis),"visible":{"sent":0,"answered":0},"hidden":{"sent":0,"answered":0},"no_name":0,"errors":[]}
url=f"{G}/{page}/conversations"; p={"platform":"instagram","limit":20,"fields":"participants,updated_time,messages.limit(20){message,from,created_time}","access_token":tok}
for _ in range(15):
    if not url: break
    j=requests.get(url,params=p,timeout=40).json()
    if "error" in j: o["errors"].append(j["error"].get("message","")[:80]); break
    data=j.get("data",[])
    for c in data:
        ms=(c.get("messages") or {}).get("data",[])[::-1]
        them=[x for x in (c.get("participants") or {}).get("data",[]) if x.get("id") not in us]
        n=them[0].get("username") if them else None
        for i,m in enumerate(ms):
            t=m.get("message") or ""
            if m.get("created_time","")>=SINCE and (m.get("from") or {}).get("id") in us and "send you the rest" in t and "http" in t:
                if not n: o["no_name"]+=1; break
                b=o["visible" if n in vis else "hidden"]; b["sent"]+=1
                b["answered"]+=any((x.get("from") or {}).get("id") not in us for x in ms[i+1:]); break
    if data and min(c.get("updated_time","") for c in data)<SINCE: break
    url=(j.get("paging") or {}).get("next"); p={}
json.dump(o,open("state/oneoff_check.json","w"),indent=1)
