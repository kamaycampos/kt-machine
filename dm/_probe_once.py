import os, json, requests, collections
G="https://graph.facebook.com/v21.0"
page=os.environ["FB_PAGE_ID"]; tok=os.environ["FB_ACCESS_TOKEN"]; ig=os.environ["IG_USER_ID"]; us=(page,ig)
f=json.load(open("state/dm_flow.json")); s=json.load(open("state/dms.json"))
known={r.get("user") for r in s["sent"].values()}
SINCE="2026-12-26T00:00"
o={"pages":0,"convs":0,"errors":[]}; g=collections.defaultdict(collections.Counter)
url=f"{G}/{page}/conversations"; p={"platform":"instagram","limit":20,"fields":"participants,updated_time,messages.limit(20){message,from,created_time}","access_token":tok}
while url and o["pages"]<60:
    try: j=requests.get(url,params=p,timeout=60).json()
    except Exception as e: o["errors"].append(type(e).__name__); break
    if "error" in j: o["errors"].append(j["error"].get("message","")[:80]); break
    o["pages"]+=1
    data=j.get("data",[])
    for c in data:
        ms=(c.get("messages") or {}).get("data",[])[::-1]; o["convs"]+=1
        them=[x for x in (c.get("participants") or {}).get("data",[]) if x.get("id") not in us]
        name=them[0].get("username") if them else None
        for i,m in enumerate(ms):
            t=m.get("message") or ""; at=m.get("created_time","")
            if at<SINCE or (m.get("from") or {}).get("id") not in us: continue
            kind=None
            if "send you the rest" in t:
                kind="meta_plain" if "http" in t else "bot_button"
            if not kind: continue
            k=f"{kind} {at[:10]}"
            g[k]["sent"]+=1
            if any((x.get("from") or {}).get("id") not in us for x in ms[i+1:]): g[k]["answered_or_tapped"]+=1
            if kind=="meta_plain": g[k]["comment_seen_by_bot" if name in known else "comment_hidden_from_bot"]+=1
            break
    if data and min(c.get("updated_time","") for c in data)<SINCE: break
    url=(j.get("paging") or {}).get("next"); p={}
o["groups"]={k:dict(v) for k,v in sorted(g.items())}
json.dump(o,open("state/oneoff_check.json","w"),indent=1)
