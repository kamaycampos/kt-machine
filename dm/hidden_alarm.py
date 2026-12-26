"""Email Kamay when Instagram hides keyword comments from the DM bot (23 Dec 2026).

CORRECTED 26 Dec 2026: most of that "hiding" was our reader, not Instagram. dm_reply.py read only /comments,
which on the viral reel gave 17 of 144; /ordered_comments gave 70 more (MONEY ones included). With both read,
2 were still missing. What this reports now is only what neither list hands over. No sweep can
answer a comment Instagram does not hand over. dm_reply.py already writes the gap per post
(state/dms.json "withheld"); this turns a NEW gap into an email: one GitHub issue (GitHub emails the
owner), a comment on it for each new gap, closed by itself once 7 days pass with nothing new.
Only posts inside Meta's 7-day reply window count. --dry prints and does nothing.
"""
import datetime, json, os, shutil, subprocess, sys

PREFIX = "Instagram hid comments"
dry = "--dry" in sys.argv
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEEN = os.path.join(HERE, "state", "hidden_alarm.json")
now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)

wh = json.load(open(os.path.join(HERE, "state", "dms.json"))).get("withheld") or {}
try:
    seen = json.load(open(SEEN))
except (OSError, ValueError):
    seen = {}
new = []
for mid, v in wh.items():
    if not v or not v.get("posted"):
        continue
    if now - datetime.datetime.fromisoformat(v["posted"][:16]) > datetime.timedelta(days=7):
        continue
    if v.get("hidden", 0) > seen.get(mid, {}).get("hidden", 0):
        new.append((mid, v, v["hidden"] - seen.get(mid, {}).get("hidden", 0)))
GH = shutil.which("gh") or "gh"
gh = lambda *a: subprocess.run([GH, *a], capture_output=True, text=True)
open_ = json.loads(gh("issue", "list", "--state", "open", "--search", f'in:title "{PREFIX}"',
                      "--json", "number,updatedAt").stdout or "[]")
if new:
    lines = [f"- {n} new hidden comment(s), {v['hidden']} hidden in all: {v.get('link') or mid}" for mid, v, n in new]
    body = ("Instagram counted these comments but did not hand them to the DM bot, so nobody got the DM.\n"
            "Open each reel, look under hidden comments, and answer the keyword ones by hand (or ask Muse).\n\n"
            + "\n".join(lines))
    print(body)
    if not dry:
        if open_:
            gh("issue", "comment", str(open_[0]["number"]), "--body", body)
        else:
            gh("issue", "create", "--title", f"{PREFIX} - answer by hand", "--body", body)
        for mid, v, _ in new:
            seen[mid] = {"hidden": v["hidden"], "at": now.isoformat(timespec="seconds")}
        json.dump(seen, open(SEEN, "w"), indent=1)
elif open_ and not dry:
    last = max((s.get("at", "") for s in seen.values()), default="")
    if last and now - datetime.datetime.fromisoformat(last) > datetime.timedelta(days=7):
        gh("issue", "close", str(open_[0]["number"]), "--comment", "Nothing new hidden for 7 days.")
else:
    print("no new hidden comments")
