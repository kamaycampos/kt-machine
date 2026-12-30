"""THE CLOUD WATCHDOG (11 Dec 2026, Kamay travels for months without his Mac).

The Mac watchdog (~/Kamay/watchdog/watch.py, every 2 h) dies with the Mac, and the claude.ai
"Empire watchdog" routine dies with the weekly Claude limit - the very thing that emptied both
queues 8-11 Dec. This one runs in GitHub Actions (watchdog.yml, every 2 h), uses 0 Claude tokens
and needs nothing on the Mac.

On red it opens ONE issue "Alarm: ..." on kt-machine that @-mentions Kamay. It is opened by
github-actions[bot], so GitHub emails him and pushes to the GitHub phone app (an issue opened
with his own login never notifies him - the Mac watchdog's issues were silent). A NEW red adds a
comment (= a new email); all green closes it. The repo is public: counts only, no money, no names.

    python watchdog/cloud_watch.py           # check, print, alert
    python watchdog/cloud_watch.py --dry     # check and print only
    python watchdog/cloud_watch.py --test    # open + close one test alarm (proves the path)
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.request

OWNER = "kamaycampos"
ALARM_REPO = f"{OWNER}/kt-machine"
REPOS = {"KT": f"{OWNER}/kt-machine", "WB": f"{OWNER}/wb-factory"}
MEMBERS = {"gulyarens/awakened-rise": "Yaren (Awakened Rise)"}      # read-only, amber only (her factory)
BUFFER_CH = {"KT": "6b13784a8541f09ecb4eb60f", "WB": "6b135d068541f09ecb4da08e"}
BUFFER_ORG = "6b135b1d421c870c4a6fe3f0"
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN", "")
now = dt.datetime.utcnow()
red, amber, green = [], [], []


def gh(path, method="GET", body=None):
    req = urllib.request.Request("https://api.github.com/" + path.lstrip("/"), method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"})
    return json.load(urllib.request.urlopen(req, timeout=30))


def raw(repo, path):
    return json.load(urllib.request.urlopen(f"https://raw.githubusercontent.com/{repo}/main/{path}", timeout=30))


def t(s):
    try:
        return dt.datetime.fromisoformat(str(s).replace("Z", "")[:16])
    except ValueError:
        return None


def tm(s):
    """A manifest time. The engine writes scheduled_at / posted_at in New York local time (now_local),
    not UTC - read as UTC every clip looked 5 h older, so a 3 h gap raised "NO POST for 8 h" (17 Dec 2026)."""
    x = t(s)
    if x is None:
        return None
    from zoneinfo import ZoneInfo
    return x.replace(tzinfo=ZoneInfo("America/New_York")).astimezone(dt.timezone.utc).replace(tzinfo=None)


for brand, repo in REPOS.items():
    # 1. QUEUE: hours of booked posts ahead (times in the manifest are New York local: tm())
    try:
        clips = [c for c in raw(repo, "state/manifest.json")["clips"] if not str(c["file"]).startswith("AR_")]
    except Exception as e:
        red.append((f"manifest-{brand}", f"{brand}: cannot read its manifest ({type(e).__name__})"))
        continue
    ahead = [c for c in clips if not c.get("posted_at") and c.get("scheduled_at") and (tm(c["scheduled_at"]) or now) >= now]
    waiting = sum(1 for c in clips if not c.get("done") and not c.get("posted_at"))
    last = max((tm(c["scheduled_at"]) for c in ahead), default=None)
    hours = (last - now).total_seconds() / 3600 if last else 0
    line = f"{brand} queue: {len(ahead)} booked ({waiting} built, not posted), last post {last:%a %d %b %H:%M} UTC" \
        if last else f"{brand} queue: EMPTY ({waiting} built, not posted)"
    if hours < 72:   # 25 Dec 2026: the alarm comes while 3 days are still booked, not when the shelf is nearly empty
        red.append((f"queue-{brand}", line + " - under 3 days"))
    elif hours < 168:   # 23 Dec 2026, Kamay: warn while a brand's bank is under 7 days, long before it is empty
        amber.append((f"queue-{brand}", line + " - under 7 days"))
    else:
        green.append(line)
    # 1b. PLANNER: the cloud planner runs on the weekly Claude limit. When it is used up the runs are
    # refused in seconds and no plan lands. No plan for 36 h while under 3 days of stock = refused/stuck.
    try:
        pl = gh(f"repos/{repo}/commits?path=factory/plans&per_page=1")
        pa = (now - t(pl[0]["commit"]["committer"]["date"])).total_seconds() / 3600 if pl else 999
    except Exception:
        pa = -1
    if hours < 72 and pa > 36:
        red.append((f"planner-{brand}", f"{brand} planner: no new plan in {pa:.0f} h while the queue is low - "
                    "most likely the weekly Claude limit is used up (planner runs refused). Posting continues "
                    "from stock; stop heavy Claude chats until the weekly reset, or plan by hand in one short chat"))
    # 2. POSTING in 24 h
    day = [c for c in clips if c.get("posted_at") and (tm(c["posted_at"]) or now) >= now - dt.timedelta(hours=24)]
    if not day and waiting:
        red.append((f"noposts-{brand}", f"{brand}: 0 posts in 24 h although {waiting} clips are built"))
    lp = max((tm(c["posted_at"]) for c in clips if c.get("posted_at") and tm(c["posted_at"])), default=None)
    if lp and now - lp > dt.timedelta(hours=8):   # DARK BRAND (15 Dec 2026, Kamay): 8 h without a post = alarm email
        red.append((f"dark-{brand}", f"{brand}: NO POST for {(now - lp).total_seconds() / 3600:.0f} h (last {lp:%a %d %b %H:%M} UTC)"))
    for plat in ("instagram", "youtube", "facebook"):
        bad = [c for c in day if (c.get("status") or {}).get(plat) not in (None, "posted")
               and "off for this account" not in str((c.get("status") or {}).get(plat))]
        if bad and len(bad) == len(day):
            red.append((f"post-{brand}-{plat}", f"{brand} {plat}: none of {len(day)} clips posted in 24 h - "
                        f"{str(bad[-1]['status'][plat])[:90]}"))
        elif bad:
            amber.append((f"post-{brand}-{plat}", f"{brand} {plat}: {len(bad)} of {len(day)} not posted in 24 h"))
    green.append(f"{brand} posted {len(day)} clips in 24 h")
    # 3. COMMENTS -> DM bot
    try:
        d = raw(repo, "state/dms.json")
        errs = [e for e in d.get("errors") or [] if (t(e.get("at")) or dt.datetime.min) >= now - dt.timedelta(hours=6)]
        if len(errs) >= 3:
            amber.append((f"dm-{brand}", f"{brand} DM bot: {len(errs)} errors in 6 h ({errs[-1].get('platform')})"))
        hid = sum(int(v.get("hidden") or 0) for v in (d.get("withheld") or {}).values()
                  if v and (t(v.get("noticed")) or dt.datetime.min) >= now - dt.timedelta(days=3))
        # A GAP, NOT UNANSWERED COMMENTS (19 Dec 2026, Kamay): Instagram's comment total minus what the API lists,
        # our own replies included. Meta's Muse AI answers hidden comments (Kamay, 13 Dec; MASTER.md on his Mac,
        # which the cloud cannot read) - so while MUSE_ANSWERS is True this is green, not amber.
        MUSE_ANSWERS = True
        if hid and MUSE_ANSWERS:
            green.append(f"{brand} Instagram: comment-count gap of {hid} in 3 days (not unanswered comments; "
                         "Meta's Muse answers hidden ones)")
        elif hid:
            amber.append((f"withheld-{brand}", f"{brand} Instagram: comment-count gap of {hid} in 3 days (Instagram "
                          "counts more than it shows the bot; not unanswered comments) - spot-check in the app"))
    except Exception:
        pass
    # 4. CLOUD JOBS failed in 12 h
    try:
        runs = gh(f"repos/{repo}/actions/runs?per_page=60").get("workflow_runs", [])
        failed = {r["name"] for r in runs if r.get("conclusion") == "failure" and r["event"] in ("schedule", "push", "workflow_run")
                  and (t(r["created_at"]) or dt.datetime.min) >= now - dt.timedelta(hours=12)}
        for name in failed:
            red.append((f"wf-{brand}-{name}", f"{brand}: cloud job '{name}' failed in the last 12 h"))
        if not failed:
            green.append(f"{brand}: cloud jobs green (12 h)")
    except Exception as e:
        amber.append((f"gh-{brand}", f"{brand}: could not read its cloud jobs ({type(e).__name__})"))

# 5. BUFFER (both TikToks publish through it)
if os.environ.get("BUFFER_API_KEY"):
    try:
        req = urllib.request.Request("https://api.buffer.com", headers={
            "Authorization": "Bearer " + os.environ["BUFFER_API_KEY"], "Content-Type": "application/json"},
            data=json.dumps({"query": f'query {{ posts(first:40, input:{{ organizationId:"{BUFFER_ORG}" }}) '
                                      '{ edges { node { status sentAt dueAt via channelId error { message } } } } }'}).encode())
        posts = [e["node"] for e in json.load(urllib.request.urlopen(req, timeout=30))["data"]["posts"]["edges"]]
        cut = (now - dt.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M")
        for who, ch in BUFFER_CH.items():
            mine = [p for p in posts if p.get("channelId") == ch and p.get("via") != "network" and (p.get("sentAt") or p.get("dueAt") or "") >= cut]
            bad = [p for p in mine if p["status"] == "error"]
            if bad:
                red.append((f"buffer-{who}", f"{who} TikTok via Buffer: {len(bad)} post(s) failed in 24 h - "
                            f"{((bad[0].get('error') or {}).get('message') or '')[:90]}"))
            else:
                green.append(f"{who} TikTok via Buffer: {sum(p['status'] == 'sent' for p in mine)} published in 24 h")
    except Exception as e:
        amber.append(("buffer-read", f"Buffer: could not read posts ({type(e).__name__})"))

# 6. MEMBER FACTORIES (theirs to fix; amber only)
for repo, who in MEMBERS.items():
    try:
        c = raw(repo, "state/manifest.json")
        c = c.get("clips", c) if isinstance(c, dict) else c
        newest = max((str(x.get("posted_at"))[:16] for x in c if isinstance(x, dict) and x.get("posted_at")), default="")
        age = (now - tm(newest)).total_seconds() / 3600 if newest else 1e9
        (amber.append((f"member-{repo}", f"Member factory {who}: no post for {age:.0f} h")) if age > 36
         else green.append(f"Member factory {who}: last post {age:.0f} h ago"))
    except Exception as e:
        amber.append((f"member-{repo}", f"Member factory {who}: manifest not readable ({type(e).__name__})"))

# 7. EVERY MEMBER RUNS THE NEWEST KIT (moved here from the Mac watchdog 19 Dec 2026; public reads only).
# The original's KIT.json version vs each member's; behind more than 12 h after a release = their kit_update stopped.
try:
    _up = raw(f"{OWNER}/affiliate-factory", "KIT.json")["version"]
    _rel = gh(f"repos/{OWNER}/affiliate-factory/commits?path=KIT.json&per_page=1")[0]["commit"]["committer"]["date"]
    _relh = (now - t(_rel)).total_seconds() / 3600
    _vt = lambda v: tuple(int(x) for x in v.split("."))
    for repo, who in MEMBERS.items():
        try:
            _mv = raw(repo, "KIT.json")["version"]
        except Exception:
            _mv = "0.0.0"
        if _vt(_mv) >= _vt(_up):
            green.append(f"Member factory {who}: kit {_mv} = newest")
        elif _relh > 12:
            amber.append((f"kit-{repo}", f"Member factory {who}: kit {_mv}, original {_up} released "
                          f"{_relh:.0f} h ago - its kit_update is not installing"))
        else:
            green.append(f"Member factory {who}: kit {_mv}, {_up} released {_relh:.0f} h ago (installs within hours)")
except Exception as e:
    amber.append(("kit-version", f"kit version check failed ({type(e).__name__})"))

# 8. KEYS THAT DIE ON A DATE (30 Dec 2026: one Buffer key fed both TikToks and expired 3 Jan, known by nobody but a note)
try:
    for k in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "keys.json")))["keys"]:
        left = (dt.date.fromisoformat(k["expires"]) - now.date()).days
        line = f"{k['name']}: {'EXPIRED' if left < 0 else f'{left} days left'} ({k['expires']})"
        if left <= k["alarm_days"]:
            red.append((f"key-{k['name'].split()[0]}-{k['expires']}", f"{line} - {k['fix']}"))
        else:
            green.append(line)
except Exception as e:
    amber.append(("keys", f"key dates could not be read ({type(e).__name__})"))

report = "\n".join([f"Cloud watchdog {now:%a %d %b %H:%M} UTC: {len(red)} red, {len(amber)} amber", "",
                    "RED"] + [f"- {s}" for _, s in red] + ["", "AMBER"] + [f"- {s}" for _, s in amber]
                   + ["", "GREEN"] + [f"- {s}" for s in green])
print(report)
if "--dry" in sys.argv:
    sys.exit(0)

# ---- ALARM: one open issue; a comment for every NEW red; closed when green
TAG = "<!-- alarm-keys:"
if "--test" in sys.argv:                  # opened then closed at once: the email + phone push still go out
    i = gh(f"repos/{ALARM_REPO}/issues", "POST", {"title": "Alarm test: nothing is wrong",
           "body": f"@{OWNER} TEST of the cloud alarm path (GitHub Actions -> GitHub email + phone app). "
                   "If you got this on your phone, real alarms will reach you the same way."})
    gh(f"repos/{ALARM_REPO}/issues/{i['number']}", "PATCH", {"state": "closed"})
    print("test alarm sent", i["html_url"])
    sys.exit(0)
issues = [i for i in gh(f"repos/{ALARM_REPO}/issues?state=open&per_page=50&creator=github-actions%5Bbot%5D")
          if i["title"].startswith("Alarm:")]
keys = sorted(k for k, _ in red)
body = (f"@{OWNER} red right now:\n\n" + "\n".join("- " + re.sub(r"https://www\.instagram\.com/\S+", "(post)", s) for _, s in red)
        + "\n\nAmber: " + ("; ".join(s for _, s in amber) or "none")
        + f"\n\nFrom the cloud watchdog (GitHub Actions, no Mac needed). Closes itself when nothing is red.\n{TAG}{','.join(keys)} -->")
if red and not issues:
    i = gh(f"repos/{ALARM_REPO}/issues", "POST", {"title": f"Alarm: {len(red)} red - {red[0][1][:70]}", "body": body})
    print("opened", i["html_url"])
elif red:
    i = issues[0]
    seen = set()
    for x in [i.get("body") or ""] + [c["body"] for c in gh(f"repos/{ALARM_REPO}/issues/{i['number']}/comments?per_page=100")]:
        m = re.search(re.escape(TAG) + r"([^ ]*) -->", x)
        if m:
            seen = set(filter(None, m[1].split(",")))
    if set(keys) - seen:
        gh(f"repos/{ALARM_REPO}/issues/{i['number']}/comments", "POST", {"body": "NEW " + body})
        print("commented on", i["html_url"])
else:
    for i in issues:
        gh(f"repos/{ALARM_REPO}/issues/{i['number']}/comments", "POST", {"body": "All green now."})
        gh(f"repos/{ALARM_REPO}/issues/{i['number']}", "PATCH", {"state": "closed"})
