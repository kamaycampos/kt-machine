import os, json, requests
G="https://graph.facebook.com/v21.0"
ig=os.environ["IG_USER_ID"]; tok=os.environ["FB_ACCESS_TOKEN"]
j=requests.get(f"{G}/{ig}",params={"fields":"biography,website","access_token":tok}).json()
b=(j.get("biography") or "")+" "+(j.get("website") or "")
o={"read_ok":"error" not in j,"err":(j.get("error") or {}).get("message","")[:80],
   "bio_or_website_mentions_free_call": any(w in b.lower() for w in ("freecallwithkevin","free call","recorded call","recording")),
   "bio_or_website_has_freeyourwish": "freeyourwish" in b.lower(),
   "website_field_is_freecall": "freecallwithkevin" in (j.get("website") or "").lower(),
   "website_field_is_freeyourwish": "freeyourwish" in (j.get("website") or "").lower()}
json.dump(o,open("state/oneoff_check.json","w"),indent=1)
