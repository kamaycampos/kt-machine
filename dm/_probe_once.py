import os,json,requests
G="https://graph.facebook.com/v21.0"; out={}
def get(u,**p):
    try: return requests.get(u,params=p,timeout=30).json()
    except Exception as e: return {"error":{"message":type(e).__name__}}
ptok=os.environ.get("FB_ACCESS_TOKEN",""); itok=os.environ.get("IG_ACCESS_TOKEN",""); sec=os.environ.get("META_APP_SECRET","")
apps=set()
for n,t in (("page",ptok),("ig",itok)):
    d=get(f"{G}/debug_token",input_token=t,access_token=t).get("data") or {}
    apps.add(d.get("app_id")); out[n+"_key"]={"app_same_as_page_key":None,"type":d.get("type"),"valid":d.get("is_valid"),"scopes":sorted(d.get("scopes") or []),"expires":d.get("expires_at"),"data_access_expires":d.get("data_access_expires_at")}
out["one_app"]=len(apps)==1
for aid in apps:
    if not aid: continue
    at=f"{aid}|{sec}"
    a=get(f"{G}/{aid}",fields="name,category,link,privacy_policy_url,restrictions",access_token=at)
    out["app_fields_known"]={k:(bool(v) if k!="category" else v) for k,v in a.items() if k!="id"} if "error" not in a else a["error"].get("message","")[:150]
    s=get(f"{G}/{aid}/subscriptions",access_token=at)
    out["app_subscriptions"]=[{"object":x.get("object"),"active":x.get("active"),"fields":[f.get("name") for f in x.get("fields",[])]} for x in s.get("data",[])] if "data" in s else s.get("error",{}).get("message","")[:150]
    r=get(f"{G}/{aid}/roles",access_token=at)
    out["app_roles_count"]=len(r.get("data",[])) if "data" in r else r.get("error",{}).get("message","")[:150]
    p=get(f"{G}/{aid}/permissions",access_token=at)
    out["app_permissions"]=p.get("data") if "data" in p else p.get("error",{}).get("message","")[:150]
# comment fields on the withheld reel and the viral reel
for mid in ("18157657963551999","17947454064099107","18404328469167293"):
    j=get(f"{G}/{mid}",fields="comments_count,comments.limit(50){id,hidden,from,like_count,replies.limit(1){id}}",access_token=ptok)
    cs=(j.get("comments") or {}).get("data",[])
    out[mid]={"count":j.get("comments_count"),"given":len(cs),"hidden_true":sum(1 for c in cs if c.get("hidden")),"with_from":sum(1 for c in cs if c.get("from"))} if "error" not in j else j["error"].get("message","")[:150]
json.dump(out,open('state/oneoff_check.json','w'),indent=1)
