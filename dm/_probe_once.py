import os, json, requests
G="https://graph.facebook.com/v21.0"
ig=os.environ["IG_USER_ID"]; ptok=os.environ["FB_ACCESS_TOKEN"]
cfg=json.load(open("state/dm_flow_config.json")); mt={t.strip() for t in cfg.get("meta_public_texts",[])}
me=requests.get(f"{G}/{ig}",params={"fields":"username","access_token":ptok}).json().get("username")
d=json.load(open("state/dms.json"))
rows=[]
for cid in d.get("swapped",{}):
    if cid not in d["sent"]: d["sent"][cid]={"platform":"instagram","comment_at":"2026-12-29T23","message":"skipped (swap only)"}
for cid,r in sorted(d["sent"].items(), key=lambda x:x[1].get("comment_at","")):
    if r.get("platform")!="instagram" or r.get("comment_at","")<"2026-12-29T12": continue
    pass
    j=requests.get(f"{G}/{cid}",params={"fields":"timestamp,replies{username,text,timestamp}","access_token":ptok}).json()
    reps=(j.get("replies") or {}).get("data",[])
    own=[x for x in reps if x.get("username")==me]
    rows.append({"comment_at":r.get("comment_at","")[:16],"skipped":str(r.get("message","")).startswith("skipped"),
      "err":(j.get("error") or {}).get("code"),"own":len(own),"own_exact_meta":sum((x.get("text") or "").strip() in mt for x in own),
      "own_just_sent":sum((x.get("text") or "").lower().startswith("just sent") for x in own),
      "own_at":sum((x.get("text") or "").startswith("@") for x in own),
      "own_already":sum("already in your DMs" in (x.get("text") or "") for x in own),
      "own_len":[len(x.get("text") or "") for x in own],
      "own_designed":sum((x.get("text") or "").replace("@"+(r.get("user") or "~"),"@{user}") in set(cfg.get("public_replies_meta",[])+cfg.get("public_replies",[])) for x in own),
      "own_has_name":sum(("@"+(r.get("user") or "~")) in (x.get("text") or "") for x in own) if r.get("user") else None})
json.dump(rows,open("state/oneoff_check.json","w"),indent=1)
