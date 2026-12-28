"""TikTok numbers for Kamay's account -> state/tiktok.json (every 6 hours, cloud).

22 Sept 2026. TikTok is where Kamay says the account thrives, and we were blind
to it: clips land in his inbox, he posts by hand, and nothing came back. The
Sandbox app now carries video.list + user.info.stats; the token lives ENCRYPTED
in the 'sources' release (tt_stats_token.enc, FACTORY_KEY) and is rotated on
every run (TikTok refresh tokens roll over).

Each video is matched to our clip by DURATION (the file name ends _NNs) and by
posting after we sent it to the inbox - he posts the draft, so the caption may
differ, but the length cannot.
"""
import datetime, json, os, re, subprocess, urllib.parse, urllib.request

R = os.environ.get("GITHUB_REPOSITORY", "kamaycampos/kt-machine")
STATE = os.path.join(os.environ.get("KT_DATA", "state"))
sh = lambda *a, **k: subprocess.run(list(a), capture_output=True, text=True, **k)


def post(url, data=None, token=None, body=None):
    h = {"Content-Type": "application/json" if body is not None else "application/x-www-form-urlencoded"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    payload = json.dumps(body).encode() if body is not None else urllib.parse.urlencode(data).encode()
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, data=payload, headers=h), timeout=30).read())


def token():
    sh("gh", "release", "download", "sources", "-R", R, "-p", "tt_stats_token.enc", "-D", "/tmp", "--clobber")
    sh("openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-pass", "env:FACTORY_KEY",
       "-in", "/tmp/tt_stats_token.enc", "-out", "/tmp/tt.json")
    old = json.load(open("/tmp/tt.json"))
    r = post("https://open.tiktokapis.com/v2/oauth/token/", {
        "client_key": os.environ["TT_CLIENT_KEY"], "client_secret": os.environ["TT_CLIENT_SECRET"],
        "grant_type": "refresh_token", "refresh_token": old["refresh_token"]})
    if not r.get("access_token"):
        raise SystemExit(f"refresh failed: {r.get('error')} {r.get('error_description')}")
    old["refresh_token"] = r.get("refresh_token", old["refresh_token"])       # rotate
    json.dump(old, open("/tmp/tt.json", "w"))
    sh("openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-pass", "env:FACTORY_KEY",
       "-in", "/tmp/tt.json", "-out", "/tmp/tt_stats_token.enc")
    sh("gh", "release", "upload", "sources", "/tmp/tt_stats_token.enc", "--clobber", "-R", R)
    os.remove("/tmp/tt.json")
    return r["access_token"]


def main():
    # NO TIKTOK CONNECTED IS NOT A FAILURE (11 Oct 2026). A copy of the kit with no
    # TikTok account crashed here every 6 hours - 27 "Run failed" emails in nine days
    # for a step that had nothing to read. No keys or no saved token = a quiet notice.
    if not (os.environ.get("TT_CLIENT_KEY") and os.environ.get("TT_CLIENT_SECRET")):
        print("::notice::TikTok is not connected - no numbers to read.")
        return
    # THE ACCOUNT THE CLIPS GO TO (15 Nov 2026). This read a token saved on 22 Sept for the OLD
    # account (@kt_student, flagged, last video 8 Oct), so for five weeks every number here
    # described an account nothing is sent to, and 54 clips sent to the new one matched nothing.
    # The posting key (TT_REFRESH_TOKEN, the secret the poster uses for the inbox) belongs to
    # the account the clips really go to. It is used first; the saved token is only the fallback.
    tok = None
    if os.environ.get("TT_REFRESH_TOKEN"):
        try:
            r = post("https://open.tiktokapis.com/v2/oauth/token/", {
                "client_key": os.environ["TT_CLIENT_KEY"], "client_secret": os.environ["TT_CLIENT_SECRET"],
                "grant_type": "refresh_token", "refresh_token": os.environ["TT_REFRESH_TOKEN"]})
            tok = r.get("access_token")
            print("posting key:", ("ok, scopes " + str(r.get("scope"))) if tok else f"refused ({r.get('error')})")
        except Exception as e:
            print("posting key failed:", type(e).__name__, str(e)[:120])
    if not tok:
        if "tt_stats_token.enc" not in sh("gh", "release", "view", "sources", "-R", R, "--json", "assets",
                                          "-q", ".assets[].name").stdout:
            print("::notice::No TikTok token that can read numbers.")
            return
        print("::warning::reading with the OLD saved stats token - this may be the old account")
        tok = token()
    fields = "id,create_time,duration,view_count,like_count,comment_count,share_count,video_description,share_url"
    # 25 Dec 2026: this stopped after 10 pages (200 videos). KT passed 200 (247 on the profile), so the
    # oldest ~47 fell off the list and were written down as "TAKEN DOWN" when they were still live.
    # Now it reads up to 60 pages, and `listed_all` says whether the whole account was read. A clip is
    # only called taken down when the list was complete.
    vids, cursor, listed_all = [], None, False
    for _ in range(60):
        body = {"max_count": 20, **({"cursor": cursor} if cursor else {})}
        r = post(f"https://open.tiktokapis.com/v2/video/list/?fields={fields}", token=tok, body=body)
        d = r.get("data") or {}
        vids += d.get("videos") or []
        if not d.get("has_more"):
            listed_all = not ((r.get("error") or {}).get("code") not in (None, "ok"))
            break
        cursor = d.get("cursor")
    u = json.loads(urllib.request.urlopen(urllib.request.Request(
        "https://open.tiktokapis.com/v2/user/info/?fields=follower_count,following_count,likes_count,video_count",
        headers={"Authorization": f"Bearer {tok}"}), timeout=30).read())
    prof = (u.get("data") or {}).get("user") or {}
    try:                                   # WHICH account this is, by name (needs user.info.profile)
        u2 = json.loads(urllib.request.urlopen(urllib.request.Request(
            "https://open.tiktokapis.com/v2/user/info/?fields=open_id,display_name,username",
            headers={"Authorization": f"Bearer {tok}"}), timeout=30).read())
        who = (u2.get("data") or {}).get("user") or {}
    except Exception:
        who = {}
    account = who.get("username") or who.get("display_name") or who.get("open_id") or "unknown"
    _err = (r.get("error") or {}) if isinstance(r, dict) else {}
    if not vids and _err.get("code") not in (None, "ok"):
        print(f"::error::TikTok would not list videos for {account}: {_err.get('code')} - {_err.get('message')}")
        raise SystemExit(1)
    print("ACCOUNT:", account)

    man = json.load(open(os.path.join(STATE, "manifest.json")))["clips"]
    ours = [c for c in man if not c["file"].startswith("AR_") and c.get("posted_at")]
    # ONE TIKTOK VIDEO = ONE CLIP, FOR GOOD (28 Dec 2026). Videos were matched to clips by length and time
    # on every run, and the result was keyed by clip name. Two videos of the same length both landed on one
    # clip (the second overwrote the first), and a video could be matched to a different clip on the next
    # run - so a clip whose video was still live dropped out of the list and was written down as TAKEN DOWN.
    # His Chrome showed all 21 KT "take-downs" since 16 Dec still live (one went 321 -> 4,447 views).
    # Now a video keeps the clip it was first matched to (state/tiktok_history.json remembers its id),
    # each clip takes at most one video, and a take-down is decided by the VIDEO ID being gone.
    hpath = os.path.join(STATE, "tiktok_history.json")
    try:
        _h0 = json.load(open(hpath))
    except Exception:
        _h0 = {}
    by_id = {e.get("id"): f for f, e in (_h0.get("seen") or {}).items() if e.get("id")}
    listed = {v["id"] for v in vids}
    claimed = {by_id[i] for i in listed if i in by_id}
    matched = {}
    for v in sorted(vids, key=lambda x: x.get("create_time", 0)):
        vt = datetime.datetime.utcfromtimestamp(v["create_time"])
        key = by_id.get(v["id"])
        if not key:
            best = None
            for c in ours:
                if c["file"] in claimed:
                    continue
                m = re.search(r"_(\d+)s\.mp4$", c["file"])
                if not m or abs(int(m.group(1)) - int(v.get("duration", 0))) > 2:
                    continue
                sent = datetime.datetime.fromisoformat(c["posted_at"][:16])
                lag = (vt - sent).total_seconds() / 3600
                if -12 <= lag <= 24 * 10 and (best is None or abs(lag) < best[0]):
                    best = (abs(lag), c["file"])
            key = best[1] if best else f"unmatched/{v['id']}"
            if best:
                claimed.add(key)
        matched[key] = {k: v.get(k) for k in ("id", "view_count", "like_count", "comment_count", "share_count", "share_url", "duration")}
        matched[key]["posted"] = vt.strftime("%Y-%m-%dT%H:%M")
    out = {"at": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M"), "account": account, "profile": prof, "videos": matched}
    json.dump(out, open(os.path.join(STATE, "tiktok.json"), "w"), indent=1)

    # THE BAN RECORD. 23 Sept 2026, Kamay: "the clips in tiktok i posted 3 of
    # them or something like that got banned... keep record on which ones are
    # getting flagged and just take in mind that for the next ones so you can
    # fine tune on what could be the cause, never guess."
    #
    # A single snapshot cannot tell a banned clip from one he never posted, so
    # this keeps a running history: when each clip was first seen live on his
    # account, when it was last seen, and how many views it had then. A clip
    # that was live and is now gone was TAKEN DOWN - that is a fact, not a
    # guess, and it is written down the hour it happens. Suppression (live but
    # starved of views) is recorded separately; the two are different problems.
    hpath = os.path.join(STATE, "tiktok_history.json")
    try:
        hist = json.load(open(hpath))
    except Exception:
        hist = {"seen": {}, "gone": []}
    # A DIFFERENT ACCOUNT IS A NEW RECORD: the old account's clips are not "taken down", they are
    # on another account. Its history is kept aside and this one starts clean.
    if hist.get("account") not in (None, account) or (hist.get("account") is None and hist.get("seen") and account != "unknown"
                                                      and not any(k in matched for k in hist["seen"])):
        json.dump(hist, open(os.path.join(STATE, f"tiktok_history_before_{account}.json"), "w"), indent=1)
        hist = {"seen": {}, "gone": []}
    hist["account"] = account
    now = out["at"]
    for k, v in matched.items():
        if k.startswith("unmatched"):
            continue
        e = hist["seen"].setdefault(k, {"first": now, "posted": v.get("posted"), "id": v.get("id")})
        e["last"], e["views"] = now, v.get("view_count")
    # A clip on the "gone" list that is listed again was never taken down (it had only dropped off a
    # short list): take it off the list so the take-down count stays true.
    _gid = lambda g: (hist["seen"].get(g["file"]) or {}).get("id")
    back = [g["file"] for g in hist["gone"] if g["file"] in matched or _gid(g) in listed]
    if back:
        hist["gone"] = [g for g in hist["gone"] if g["file"] not in back]
        print(f"  {len(back)} clip(s) wrongly marked taken down are live - removed from the take-down list")
    already = {g["file"] for g in hist["gone"]}
    for k, e in hist["seen"].items():
        if (listed_all and e.get("id") and e["id"] not in listed and k not in already
                and e.get("last", "") < now):
            hist["gone"].append({"file": k, "posted": e.get("posted"), "last_seen": e["last"],
                                 "views_when_last_seen": e.get("views"), "noticed": now})
            print(f"  TAKEN DOWN from TikTok: {k} (last seen {e['last']}, {e.get('views')} views)")
    json.dump(hist, open(hpath, "w"), indent=1)
    if hist["gone"]:
        print(f"  TikTok take-downs on record: {len(hist['gone'])}")
    tv = sum((x.get("view_count") or 0) for x in matched.values())
    print(f"TikTok: {len(vids)} videos, {tv:,} views total, {sum(1 for k in matched if not k.startswith('unmatched'))} matched to clips; "
          f"followers {prof.get('follower_count')}, likes {prof.get('likes_count')}")


if __name__ == "__main__":
    main()
