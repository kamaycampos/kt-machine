import os,sys,json,requests
sys.path.insert(0,'dm')
import dm_reply as r
M="18157657963551999"; out={}
for tn in ("FB_ACCESS_TOKEN","IG_ACCESS_TOKEN"):
    tok=os.environ.get(tn,"")
    for host in ("https://graph.facebook.com/v21.0","https://graph.instagram.com/v21.0","https://graph.facebook.com/v23.0"):
        for edge,extra in (("comments",{}),("ordered_comments",{}),("comments",{"filter":"stream"})):
            try:
                j=requests.get(f"{host}/{M}/{edge}",params=dict({"fields":"id,timestamp,hidden","limit":50,"access_token":tok},**extra),timeout=30).json()
                v=len(j["data"]) if "data" in j else "ERR "+str((j.get("error") or {}).get("message",""))[:90]
            except Exception as e: v="EXC "+type(e).__name__
            out[f"{tn[:2]} {host.split('/')[2]} {host[-5:]} {edge} {extra}"]=v
    try:
        j=requests.get(f"https://graph.facebook.com/v21.0/{M}",params={"fields":"comments_count,is_comment_enabled,boost_eligibility_info","access_token":tok},timeout=30).json()
        out[tn+" media"]=j if "error" not in j else str(j["error"].get("message"))[:120]
    except Exception as e: out[tn+" media"]=type(e).__name__
json.dump(out,open('state/oneoff_check.json','w'),indent=1)
