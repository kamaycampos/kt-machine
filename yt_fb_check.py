"""READ-ONLY: do KT's YouTube + Facebook uploads land, are they public, and who sees them? (11 Dec 2026)

YouTube: per video privacy, upload/rejection status, Made for Kids, age limit, Short length, views.
Facebook: per reel plays + reach from Meta's own insights (metrics.json never held FB views).
    python yt_fb_check.py      # needs YT_* and FB_POST_* / FB_* from the environment
"""
import json, os, re, sys, requests
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine"))
import poster

clips = [c for c in json.load(open("state/manifest.json"))["clips"]
         if c.get("posted_at") and not c["file"].startswith("AR_")]
clips.sort(key=lambda c: c["posted_at"])
recent = clips[-40:]

(cid, sec, ref), miss = poster._cfg("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")
if miss:
    print("YT not configured", miss)
else:
    tok = requests.post("https://oauth2.googleapis.com/token", data={"client_id": cid, "client_secret": sec,
                        "refresh_token": ref, "grant_type": "refresh_token"}, timeout=30).json().get("access_token")
    H = {"Authorization": f"Bearer {tok}"}
    ch = requests.get("https://www.googleapis.com/youtube/v3/channels", headers=H, timeout=30,
                      params={"part": "statistics,status,snippet", "mine": "true"}).json()
    for it in ch.get("items", []):
        print("YT CHANNEL", it["snippet"]["title"], it["statistics"], it.get("status"))
    ids = {}
    for c in recent:
        m = re.search(r"(?:shorts/|v=|youtu\.be/)([\w-]{11})", str((c.get("links") or {}).get("youtube", "")))
        if m:
            ids[m.group(1)] = c
    print(f"YT: {len(ids)} of {len(recent)} recent posts carry a YouTube link")
    got = {}
    for i in range(0, len(ids), 50):
        r = requests.get("https://www.googleapis.com/youtube/v3/videos", headers=H, timeout=30, params={
            "part": "status,contentDetails,statistics,snippet", "id": ",".join(list(ids)[i:i + 50])}).json()
        if r.get("error"):
            print("YT error", str(r["error"])[:300])
        for it in r.get("items", []):
            got[it["id"]] = it
    for vid, c in ids.items():
        it = got.get(vid)
        if not it:
            print("YT MISSING (deleted/removed?)", vid, c["posted_at"][:16], c["file"][:40]); continue
        s, d = it["status"], it["contentDetails"]
        print("YT", c["posted_at"][:16], vid, s.get("privacyStatus"), s.get("uploadStatus"), s.get("rejectionReason", ""),
              "kids" if s.get("madeForKids") else "", (d.get("contentRating") or {}).get("ytRating", ""),
              d.get("duration"), "region:" + str(d.get("regionRestriction", "")) if d.get("regionRestriction") else "",
              "views", it["statistics"].get("viewCount"), "| desc", len(it["snippet"].get("description", "")))

(page, ftok), miss = poster.fb_post_cfg("")
if miss:
    print("FB not configured", miss)
else:
    for c in recent[-25:]:
        m = re.search(r"(\d{8,})", str((c.get("links") or {}).get("facebook", "")))
        if not m:
            print("FB no link", c["posted_at"][:16], str((c.get("status") or {}).get("facebook"))[:60]); continue
        r = requests.get(f"https://graph.facebook.com/v21.0/{m.group(1)}/video_insights", timeout=30,
                         params={"access_token": ftok}).json()
        vals = {x["name"]: (x.get("values") or [{}])[0].get("value") for x in r.get("data", [])}
        keep = {k: v for k, v in vals.items() if k in ("blue_reels_play_count", "fb_reels_total_plays",
                "post_impressions_unique", "fb_reels_replay_count", "post_video_avg_time_watched")}
        print("FB", c["posted_at"][:16], m.group(1), keep or str(r.get("error", r))[:200])
