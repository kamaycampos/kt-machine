#!/usr/bin/env python3
"""KT Facebook key WITH messaging: one paste, every permission checked by name (6 Dec 2026).

    cd ~/Kamay/kt-machine && python3 kt_fb_dm_key.py

Why: the KT Page key (FB_ACCESS_TOKEN, dated 2 Dec) can post but lacks pages_messaging,
pages_read_user_content and pages_manage_engagement, so Facebook comments get no DM
(KT_FB_DM=off). The DM bot and the poster read FB_ACCESS_TOKEN / FB_PAGE_ID, so THOSE are
the secrets this writes (fb_page_key.py writes FB_POST_*, which the DM bot never reads).

Paste the EXTENDED user token (Graph API Explorer, app KT_Student, main login -> permissions
ticked -> Generate -> blue i -> Open in Access Token Tool -> Extend Access Token -> copy).
Nothing shows while you paste and nothing is ever printed. It refuses, naming each missing
permission, before it changes anything. Instagram keys change only when the Page's linked
Instagram is @kevin_trudeau_student and every Instagram permission is there.
"""
import getpass
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

GH = os.path.expanduser("~/Kamay/bin/gh")
REPO = "kamaycampos/kt-machine"
G = "https://graph.facebook.com/v21.0"
PAGE_NAME = "what do you want"
IG_NAME = "kevin_trudeau_student"
NEED_FB = ["pages_show_list", "pages_read_engagement", "pages_manage_posts", "pages_messaging",
           "pages_read_user_content", "pages_manage_engagement"]
NEED_IG = ["instagram_basic", "instagram_content_publish", "instagram_manage_comments",
           "instagram_manage_messages"]


def get(path, **q):
    try:
        return json.load(urllib.request.urlopen(f"{G}/{path}?" + urllib.parse.urlencode(q), timeout=30))
    except urllib.error.HTTPError as e:
        sys.exit("  Meta refused: " + json.load(e).get("error", {}).get("message", str(e)))


def scopes(tok):
    d = get("debug_token", input_token=tok, access_token=tok).get("data", {})
    return d, set(d.get("scopes") or [])


def setsecret(k, v):
    subprocess.run([GH, "secret", "set", k, "-R", REPO], input=v.encode(), check=True,
                   capture_output=True)
    print(f"  stored {k}")


print("\n  PASTE THE EXTENDED TOKEN (Cmd+V), then Enter. Nothing shows - on purpose.")
user = getpass.getpass("  > ").strip()
if len(user) < 50 or not user.startswith("EAA"):
    sys.exit("  That was not a Facebook token (they start with EAA). Copy it again and re-run.")

_, have = scopes(user)
miss = [s for s in NEED_FB if s not in have]
if miss:
    print("\n  STOPPED - nothing was changed. This token is missing:")
    for s in miss:
        print("    - " + s)
    sys.exit("  In the Explorer: add those under Permisos, press Generate Access Token, Extend, run again.")
print("  Facebook permissions: all 6 present")

pages = get("me/accounts", fields="name,id,access_token,instagram_business_account{username}",
            access_token=user).get("data", [])
pick = [p for p in pages if PAGE_NAME in p.get("name", "").lower()]
if len(pick) != 1:
    sys.exit("  The page 'What do you want?' did not come with this token. Generate again and TICK that page.")
p = pick[0]
d, pscopes = scopes(p["access_token"])
if d.get("expires_at"):
    sys.exit("  This key would expire. Click 'Extend Access Token' in the Access Token Tool, copy THAT one, re-run.")
pm = [s for s in NEED_FB if s not in pscopes]
if pm:
    sys.exit("  The page key came out without: " + ", ".join(pm) + ". Nothing changed.")
print(f"  Page: {p['name']} - key never expires")

ig = p.get("instagram_business_account") or {}
ig_ok = ig.get("username", "").lower() == IG_NAME and all(s in pscopes for s in NEED_IG)

setsecret("FB_ACCESS_TOKEN", p["access_token"])
setsecret("FB_PAGE_ID", p["id"])
if ig_ok:
    setsecret("IG_ACCESS_TOKEN", p["access_token"])
    print(f"  Instagram @{IG_NAME}: same key (all 4 Instagram permissions present)")
else:
    print("  Instagram keys left as they were (not all Instagram permissions ticked, or other account linked)")
subprocess.run([GH, "variable", "set", "KT_FB_DM", "-R", REPO, "--body", "on"], check=True, capture_output=True)
print("  Facebook comment -> DM switched ON (KT_FB_DM=on)")
subprocess.run([GH, "workflow", "run", "check_keys.yml", "-R", REPO], capture_output=True)
# A RUNNING JOB KEEPS THE KEY IT STARTED WITH (6 Dec 2026): the comment reader (pulse, ~6 h per run) held the
# old key + KT_FB_DM=off for hours after this script ran. Restart it so the new key works now.
import json as _json
_r = subprocess.run([GH, "run", "list", "-R", REPO, "-w", "pulse.yml", "-s", "in_progress", "--json", "databaseId"],
                    capture_output=True, text=True)
for _x in (_json.loads(_r.stdout or "[]") if _r.returncode == 0 else []):
    subprocess.run([GH, "run", "cancel", str(_x["databaseId"]), "-R", REPO], capture_output=True)
import time as _time; _time.sleep(20)
subprocess.run([GH, "workflow", "run", "pulse.yml", "-R", REPO], capture_output=True)
print("  Comment reader restarted with the new key")
subprocess.run(["pbcopy"], input=b"")
print("\n  DONE. Clipboard cleared. Proof: GitHub -> kt-machine -> Actions -> check_keys (running now).\n")
