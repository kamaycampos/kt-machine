import os, json, requests
G="https://graph.facebook.com/v21.0"
ig=os.environ["IG_USER_ID"]; ptok=os.environ["FB_ACCESS_TOKEN"]
cfg=json.load(open("state/dm_flow_config.json")); mt={t.strip() for t in cfg.get("meta_public_texts",[])}
me=requests.get(f"{G}/{ig}",params={"fields":"username","access_token":ptok}).json().get("username")
media=requests.get(f"{G}/{ig}/media",params={"fields":"id","limit":15,"access_token":ptok}).json().get("data",[])
o={"comments":0,"replies_total":0,"own_replies":0,"own_exact_meta":0,"own_startswith_just_sent":0,"own_has_check_your_messages":0,"own_already_in_dms":0,"replies_without_username":0}
for m in media:
    j=requests.get(f"{G}/{m['id']}/comments",params={"fields":"id,text,replies{id,username,text}","limit":50,"access_token":ptok}).json()
    for c in j.get("data",[]):
        o["comments"]+=1
        for r in (c.get("replies") or {}).get("data",[]):
            o["replies_total"]+=1; t=(r.get("text") or "").strip()
            if not r.get("username"): o["replies_without_username"]+=1
            if r.get("username")==me:
                o["own_replies"]+=1
                o["own_exact_meta"]+=t in mt
                o["own_startswith_just_sent"]+=t.lower().startswith("just sent it to you")
                o["own_has_check_your_messages"]+="check your messages" in t.lower()
                o["own_already_in_dms"]+="already in your DMs" in t
json.dump(o,open("state/oneoff_check.json","w"),indent=1)
