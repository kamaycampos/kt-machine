#!/usr/bin/env python3
"""Nobody waits unseen (26 Dec 2026, Kamay: "a real issue we must fix right now").

dm_reply.py keeps every keyword comment it has not answered yet in state/dms.json "waiting" (Meta's
limit, the per-pass cap, or the heartbeat being down). This runs after every DM pass:
  - anyone waiting more than 15 minutes -> one email to Kamay (a GitHub issue; GitHub emails the owner),
    with how many and the oldest wait; again only when new people pass 15 minutes. Closed after a day clear.
  - once a day (New York, after 9 AM) -> one line on the "KT DMs daily" issue: keyword comments in the last
    24 h, how many got the DM, how many still wait, Meta limit hits, and the best reel's views.
No usernames are written (the repository and its issues are public). --dry prints only.
"""
import datetime as dt, json, os, shutil, subprocess, sys

dry = "--dry" in sys.argv
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ST = os.path.join(ROOT, "state", "waiting_alarm.json")
now = dt.datetime.now(dt.timezone.utc)
ts = lambda t: dt.datetime.strptime(t[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc)
d = json.load(open(os.path.join(ROOT, "state", "dms.json")))
try:
    st = json.load(open(ST))
except (OSError, ValueError):
    st = {}
st.setdefault("alerted", {})
GH = shutil.which("gh") or "gh"
gh = lambda *a: subprocess.run([GH, *a], capture_output=True, text=True)


def issue(title):
    r = json.loads(gh("issue", "list", "--state", "open", "--search", f'in:title "{title}"',
                      "--json", "number,title").stdout or "[]")
    return next((i["number"] for i in r if i["title"].startswith(title)), None)


def say(title, body):
    print(f"[{title}] {body}")
    if dry:
        return
    n = issue(title)
    if n:
        gh("issue", "comment", str(n), "--body", body)
    else:
        gh("issue", "create", "--title", title, "--body", body)


# 1) waiting over 15 minutes
w = {k: v for k, v in (d.get("waiting") or {}).items() if k not in d.get("sent", {})}
late = {k: v for k, v in w.items() if now - ts(v["since"]) > dt.timedelta(minutes=15)}
new = [k for k in late if k not in st["alerted"]]
if new:
    oldest = max(now - ts(v["since"]) for v in late.values())
    posts = sorted({v.get("post", "") for v in late.values()})
    say("KT DMs: people waiting", f"{len(late)} keyword commenter(s) have waited over 15 minutes for the DM "
        f"(oldest {int(oldest.total_seconds() // 60)} min). The bot keeps retrying and asked them in public to DM the "
        f"word. Posts: {', '.join(posts)}. Last Meta limit note: "
        f"{(d.get('limit_hits') or [{}])[-1].get('at', 'none')[:16]}")
    for k in new:
        st["alerted"][k] = now.isoformat()
if not late:
    st["clear_since"] = st.get("clear_since") or now.isoformat()
    n = issue("KT DMs: people waiting")
    if n and now - ts(st["clear_since"]) > dt.timedelta(days=1) and not dry:
        gh("issue", "close", str(n), "--comment", "Nobody waiting for a day.")
else:
    st.pop("clear_since", None)
st["alerted"] = {k: v for k, v in st["alerted"].items() if now - ts(v) < dt.timedelta(days=8)}

# 1b) the button flow itself stopped (26 Dec 2026: it crashed on every pass for ~20 hours and nobody knew)
try:
    fl = json.load(open(os.path.join(ROOT, "state", "dm_flow.json")))
    ok = fl.get("read_ok_at")
    errs = [e for e in fl.get("errors", []) if e.get("read") and now - ts(e["at"]) < dt.timedelta(minutes=15)]
    if errs and (not ok or now - ts(ok) > dt.timedelta(minutes=15)):
        if st.get("flow_alerted") != (ok or "never"):
            say("KT DMs: people waiting", "The button replies (\"Yes, send me both\", WISH sent by DM) have not "
                f"worked for over 15 minutes. Last error: {errs[-1].get('error', '')[:120]}")
            st["flow_alerted"] = ok or "never"
except (OSError, ValueError):
    pass

# 2) the daily line
try:
    from zoneinfo import ZoneInfo
    ny = now.astimezone(ZoneInfo("America/New_York"))
except Exception:
    ny = now - dt.timedelta(hours=5)
if ny.hour >= 9 and st.get("daily") != ny.date().isoformat():
    day = now - dt.timedelta(hours=24)
    recs = [r for r in d.get("sent", {}).values() if r.get("platform") == "instagram"
            and r.get("comment_at") and ts(r["comment_at"]) > day]
    got = sum(1 for r in recs if not str(r.get("message", "")).startswith("skipped"))
    dup = len(recs) - got
    waiting = sum(1 for v in w.values() if ts(v["since"]) > day)
    asks = got + dup + waiting
    hits = sum(1 for h in d.get("limit_hits", []) if ts(h["at"]) > day)
    views = ""
    try:
        met = json.load(open(os.path.join(ROOT, "state", "metrics.json")))
        best = {}
        for r in met:
            ig = r.get("instagram") or {}
            if r.get("file", "").startswith("KT") and ig.get("views") is not None:
                best[r["file"] + r.get("posted_at", "")] = ig["views"]
        if best:
            views = f" Best KT reel so far: {max(best.values()):,} views."
    except (OSError, ValueError):
        pass
    pct = f"{round(100 * (got + dup) / asks)}%" if asks else "-"
    say("KT DMs daily", f"{ny.date()}: {asks} keyword comments in 24 h, {got} DMs sent, {dup} already had it, "
        f"{waiting} still waiting ({pct} answered). Meta limit hits: {hits}.{views}")
    st["daily"] = ny.date().isoformat()

if not dry:
    json.dump(st, open(ST, "w"), indent=1)
