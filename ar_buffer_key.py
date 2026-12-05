#!/usr/bin/env python3
"""Awakened Rise TikTok through YAREN'S OWN Buffer - key typed into THIS prompt, never into a chat.

    python3 ar_buffer_key.py            (run inside kt-machine, on Kamay's Mac: only the
                                         repo owner can store a secret on a personal repo)

5 Dec 2026. KT and WB post to TikTok through Buffer (free plan). AR is ready for the same
(kt 713015db): it switches on when these four exist on kamaycampos/kt-machine:
    secret AR_BUFFER_API_KEY, vars AR_BUFFER_ORG_ID, AR_BUFFER_TIKTOK_CHANNEL, AR_TIKTOK_VIA=buffer
Yaren's own Buffer account (her email, signed up by her), her AR TikTok connected in it, and
her key from publish.buffer.com -> Settings -> API (Developer). The script finds her
organization and her TikTok channel itself, shows only names + id endings, and stores the four.
--dry: find and show, store nothing.
"""
import getpass, json, os, re, subprocess, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
GH = os.path.expanduser("~/Kamay/bin/gh")
GH = GH if os.path.exists(GH) else "gh"
u = subprocess.run(["git", "-C", HERE, "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
REPO = re.search(r"github\.com[:/]+([^/]+/[^/.]+?)(?:\.git)?/?$", u).group(1)
API = "https://api.buffer.com"
KT_CHANNEL = "6b13784a8541f09ecb4eb60f"     # Kamay's KT channel: must never become AR's
KT_ORG = "6b135b1d421c870c4a6fe3f0"


def gql(key, q, v=None):
    req = urllib.request.Request(API, data=json.dumps({"query": q, "variables": v or {}}).encode(),
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"Buffer refused the key ({e.code}). Copy it again from Buffer -> Settings -> API.")
    if d.get("errors"):
        raise RuntimeError("; ".join(x.get("message", "?") for x in d["errors"]))
    return d["data"]


def end(s):
    return "..." + str(s)[-6:]


def main():
    dry = "--dry" in sys.argv
    key = getpass.getpass("Yaren's Buffer API key (hidden, press Enter after pasting): ").strip()
    if len(key) < 20:
        sys.exit("That is too short to be a Buffer key - nothing stored.")
    orgs = gql(key, "{ account { organizations { id name } } }")["account"]
    found = []
    for o in orgs.get("organizations") or []:
        ch = gql(key, "query($o:OrganizationId!){ channels(input:{organizationId:$o}) { id name service } }",
                 {"o": o["id"]})["channels"]
        for c in ch:
            print(f"  org {o.get('name')!r} {end(o['id'])}  channel {c.get('service')} {c.get('name')!r} {end(c['id'])}")
            if (c.get("service") or "").lower() == "tiktok":
                found.append((o, c))
    if not found:
        sys.exit("No TikTok channel in this Buffer. In Buffer: + -> TikTok, sign in as the AR account, then run again.")
    if len(found) > 1:
        print("More than one TikTok channel:")
        for n, (o, c) in enumerate(found, 1):
            print(f"  {n}. {c.get('name')}")
        pick = input("Which one is Awakened Rise? number: ").strip()
        found = [found[int(pick) - 1]]
    o, c = found[0]
    if c["id"] == KT_CHANNEL or o["id"] == KT_ORG:
        sys.exit("This is KAMAY'S Buffer (KT channel) - AR needs Yaren's own. Nothing stored.")
    print(f"\nAR TikTok = {c.get('name')!r} (channel {end(c['id'])}, org {end(o['id'])})")
    if dry:
        print("--dry: nothing stored.")
        return
    run = lambda *a, **k: subprocess.run([GH, *a, "-R", REPO], check=True, **k)
    run("secret", "set", "AR_BUFFER_API_KEY", input=key.encode())
    run("variable", "set", "AR_BUFFER_ORG_ID", "--body", o["id"])
    run("variable", "set", "AR_BUFFER_TIKTOK_CHANNEL", "--body", c["id"])
    run("variable", "set", "AR_TIKTOK_VIA", "--body", "buffer")
    print(f"\nStored on {REPO}. The next AR clip due posts to TikTok through Yaren's Buffer.")
    print(f"Undo (back to drafts): {GH} variable delete AR_TIKTOK_VIA -R {REPO}")


if __name__ == "__main__":
    main()
