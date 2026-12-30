#!/usr/bin/env python3
"""Post a queued Instagram carousel at its set time (26 Dec 2026, Kamay: "Yes post it").

state/carousel_queue.json holds a list of carousels: {"name", "at" (UTC ISO), "images" (public JPEG URLs,
2-10, 4:5), "caption", "account" ("KT")}. The heartbeat (pulse.yml dm_pass) runs this every few minutes;
a carousel whose time has come is published once, and its result (media id, link, time) is written back
so it can never post twice. Picks the time so it stays 2+ hours away from the account's reels (planned
by hand when queued). Instagram's comment bot already reads every post, carousels included.
"""
import json, os, sys, time
from datetime import datetime, timezone
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Q = os.path.join(ROOT, "state", "carousel_queue.json")
G = "https://graph.facebook.com/v21.0"
T = 60


def _j(r):
    try:
        return r.json()
    except ValueError:
        return {"error": {"message": r.text[:200]}}


def publish_story(c, ig, tok):
    """28 Dec 2026: an image story (one 9:16 JPEG in c["images"][0]) through Instagram's own STORIES route."""
    r = _j(requests.post(f"{G}/{ig}/media", timeout=T,
                         data={"image_url": c["images"][0], "media_type": "STORIES", "access_token": tok}))
    if "id" not in r:
        return {"error": f"story: {r.get('error', {}).get('message', r)}"}
    for _ in range(20):
        s = _j(requests.get(f"{G}/{r['id']}", timeout=T, params={"fields": "status_code", "access_token": tok}))
        if s.get("status_code") in ("FINISHED", None):
            break
        if s.get("status_code") == "ERROR":
            return {"error": "Instagram could not build the story"}
        time.sleep(3)
    p = _j(requests.post(f"{G}/{ig}/media_publish", timeout=T, data={"creation_id": r["id"], "access_token": tok}))
    if "id" not in p:
        return {"error": f"publish: {p.get('error', {}).get('message', p)}"}
    return {"media_id": p["id"], "posted": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def publish(c, ig, tok):
    if c.get("kind") == "story":
        return publish_story(c, ig, tok)
    kids = []
    for url in c["images"]:
        r = _j(requests.post(f"{G}/{ig}/media", timeout=T,
                             data={"image_url": url, "is_carousel_item": "true", "access_token": tok}))
        if "id" not in r:
            return {"error": f"slide {len(kids) + 1}: {r.get('error', {}).get('message', r)}"}
        kids.append(r["id"])
    r = _j(requests.post(f"{G}/{ig}/media", timeout=T, data={
        "media_type": "CAROUSEL", "children": ",".join(kids), "caption": c["caption"], "access_token": tok}))
    if "id" not in r:
        return {"error": f"album: {r.get('error', {}).get('message', r)}"}
    cid = r["id"]
    for _ in range(30):
        s = _j(requests.get(f"{G}/{cid}", timeout=T, params={"fields": "status_code", "access_token": tok}))
        if s.get("status_code") == "FINISHED":
            break
        if s.get("status_code") == "ERROR":
            return {"error": "Instagram could not build the album"}
        time.sleep(5)
    p = _j(requests.post(f"{G}/{ig}/media_publish", timeout=T, data={"creation_id": cid, "access_token": tok}))
    if "id" not in p:
        return {"error": f"publish: {p.get('error', {}).get('message', p)}"}
    m = _j(requests.get(f"{G}/{p['id']}", timeout=T, params={"fields": "permalink,timestamp", "access_token": tok}))
    return {"media_id": p["id"], "permalink": m.get("permalink"), "posted": m.get("timestamp")}


def score(c, ig, tok, now):
    """28 Dec 2026: read a posted carousel's numbers once an hour (views, reach, saves, shares,
    likes, comments) so it can be judged by keyword DMs per 1,000 views against the reels.
    Each metric is asked alone: one name Instagram refuses must not blank the rest."""
    mid = (c.get("result") or {}).get("media_id")
    last = (c.get("score") or {}).get("read_at")
    if not mid or (last and (now - datetime.fromisoformat(last)).total_seconds() < 3500):
        return False
    out = {"read_at": now.isoformat(timespec="seconds")}
    m = _j(requests.get(f"{G}/{mid}", timeout=T,
                        params={"fields": "like_count,comments_count", "access_token": tok}))
    out["likes"], out["comments"] = m.get("like_count"), m.get("comments_count")
    keys = ("reach", "replies", "views", "navigation") if c.get("kind") == "story" else \
        ("views", "reach", "saved", "shares", "total_interactions")
    if c.get("kind") == "story" and (now - datetime.fromisoformat(c["result"]["posted"].replace("Z", "+00:00"))).total_seconds() > 86000:
        return False          # a story's numbers vanish after 24 h: keep the last read
    for k in keys:
        r = _j(requests.get(f"{G}/{mid}/insights", timeout=T, params={"metric": k, "access_token": tok}))
        try:
            out[k] = r["data"][0]["values"][0]["value"]
        except (KeyError, IndexError, TypeError):
            out[k] = None
            out.setdefault("refused", []).append(k)
    try:
        sent = json.load(open(os.path.join(ROOT, "state", "dms.json"))).get("sent", {})
        out["dms"] = sum(1 for v in sent.values() if v.get("post") == mid)
    except (OSError, ValueError, AttributeError):
        pass
    if out.get("views") and out.get("dms") is not None:
        out["dms_per_1000_views"] = round(out["dms"] * 1000 / out["views"], 2)
    c["score"] = out
    print(f"carousel {c['name']} score: {out}")
    return True


# NEVER EMPTY AGAIN (30 Dec 2026, Kamay: "carousels, story links ... make sure ... all of this is fixed"). The queue was
# filled by hand and ended on 31 Dec, and every last slide sold a call that comes down that day. From 1 Jan the job
# refills itself with the same art, the deadline taken off (docs/stories/evergreen, docs/carousel/evergreen):
#   * three stories a day at the hours he approved: his book photo, a Kevin line, "Reply WISH" (dm/flow.py answers it).
#     Instagram gives a program no link sticker, so the reply is the link.
#   * one carousel every CAROUSEL_EVERY days, best first by keyword DMs + saves, never the same one inside 35 days.
RAW = "https://raw.githubusercontent.com/kamaycampos/kt-machine/main/docs/"
DAILY = [("1_book", 14, "stories/dec29-31/day{d}_1_book.jpg"), ("2_quote", 18, "stories/dec29-31/day{d}_2_quote.jpg"),
         ("3_wish", 24, "stories/evergreen/wish_{d}.jpg")]          # UTC hours: 9 am, 1 pm, 7 pm New York
CAROUSEL_EVERY, SAME_AGAIN = 3, 35


def evergreen_caption(text):
    keep = []
    for p in text.split("\n\n"):
        if p.startswith("Comment ") and "I" in p:
            p = f"Comment {p.split()[1]} and I'll send you the free Your Wish Is Your Command full audio and ebook."
        elif "January 1st" in p or "comes down" in p or "recorded call" in p:
            continue
        keep.append(p)
    return "\n\n".join(keep)


def refill(q, now):
    """Adds today's evergreen stories and, when one is due, a carousel. True when something was added."""
    from datetime import timedelta
    from zoneinfo import ZoneInfo
    day = now.astimezone(ZoneInfo("America/New_York")).date()
    if day.isoformat() < "2027-01-01":
        return False
    names, n0 = {c["name"] for c in q}, len(q)
    d = 29 + day.toordinal() % 3
    for tag, hour, path in DAILY:
        name, at = f"story-{day}-{tag}", datetime(day.year, day.month, day.day, tzinfo=timezone.utc) + timedelta(hours=hour)
        if name not in names and now < at + timedelta(hours=3):      # a late story is skipped, never sent in a bunch
            q.append({"name": name, "account": "KT", "kind": "story", "at": at.isoformat(), "images": [RAW + path.format(d=d)]})
    cars = [c for c in q if c.get("kind") != "story" and (c.get("result") or {}).get("posted")]
    when = lambda c: datetime.fromisoformat(c["result"]["posted"].replace("Z", "+00:00").replace("+0000", "+00:00"))
    waiting = [c for c in q if c.get("kind") != "story" and not c.get("result") and not c.get("off") and c.get("tries", 0) < 3]
    if cars and not waiting and now - max(map(when, cars)) > timedelta(days=CAROUSEL_EVERY):
        last, best = {}, {}
        for c in cars:
            b = c.get("of", c["name"]); s_ = c.get("score") or {}
            last[b] = max(last.get(b, when(c)), when(c))
            best[b] = max(best.get(b, 0), 10 * (s_.get("dms") or 0) + (s_.get("saved") or 0))
        base = {c["name"]: c for c in q if c.get("kind") != "story" and not c.get("of")}
        ready = [b for b in last if b in base and now - last[b] > timedelta(days=SAME_AGAIN)
                 and os.path.exists(os.path.join(ROOT, "docs/carousel/evergreen", b, "slide_8.jpg"))]
        if ready:
            b = max(ready, key=lambda x: best[x])
            imgs = [RAW + (f"carousel/evergreen/{b}/slide_{k}.jpg" if os.path.exists(os.path.join(ROOT, "docs/carousel/evergreen", b, f"slide_{k}.jpg"))
                           else f"carousel/{b}/slide_{k}.jpg") for k in range(1, len(base[b]["images"]) + 1)]
            at = now.replace(hour=15, minute=0, second=0, microsecond=0)
            q.append({"name": f"{b}-{day}", "of": b, "account": "KT", "at": (at if at > now else at + timedelta(days=1)).isoformat(),
                      "images": imgs, "caption": evergreen_caption(base[b]["caption"])})
    old = (now - timedelta(days=30)).isoformat()
    q[:] = [c for c in q if not (c.get("kind") == "story" and str(c.get("at")) < old)]
    return len(q) != n0


def main():
    try:
        q = json.load(open(Q))
    except (OSError, ValueError):
        return 0
    now = datetime.now(timezone.utc)
    changed = refill(q, now)
    ig, tok = os.environ.get("IG_USER_ID"), os.environ.get("IG_ACCESS_TOKEN")
    for c in q:
        if c.get("result") and ig and tok:
            try:
                changed = score(c, ig, tok, now) or changed
            except requests.RequestException as e:
                print(f"carousel {c.get('name')} score failed: {e}")
            continue
        if c.get("off"):
            continue
        if now < datetime.fromisoformat(c["at"].replace("Z", "+00:00")):
            continue
        ig, tok = os.environ.get("IG_USER_ID"), os.environ.get("IG_ACCESS_TOKEN")
        if not ig or not tok:
            print("carousel: no Instagram key here"); break
        tries = c.get("tries", 0)
        if tries >= 3:
            continue
        c["tries"] = tries + 1
        res = publish(c, ig, tok)
        print(f"carousel {c['name']}: {res}")
        if "error" in res:
            c["last_error"] = res["error"]
        else:
            c["result"] = res
        changed = True
    if changed:
        json.dump(q, open(Q, "w"), indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
