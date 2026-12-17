#!/usr/bin/env python3
"""Sample how every published clip is doing. One pass, then exit.

WHY THIS FILE EXISTS. 15 Sept 2026. engine/metrics.py came across in the
migration and nothing ever called it, so the measurement loop stopped on 13
Sept and nobody noticed - there is no metrics.json in the repository at all.

That matters more than it sounds. Kamay decides what to make from these
numbers: the question-CTA finding (157.7 average engagement against 19.1 for an
offer) and the format rebuild that took median YouTube views from 2 to 984 both
came out of this file. He is currently reasoning about a clip he says is past
170,000 views on Instagram, and the system cannot see it.

Runs from the same cron as the posting pass, but only when the last sample is
more than SAMPLE_EVERY old, so it costs one API round per platform every six
hours rather than one every twenty minutes.

    python3 measure.py          # sample if due
    python3 measure.py --force  # sample now
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "engine"))

STATE = os.path.join(HERE, "state", "manifest.json")
METRICS = os.path.join(HERE, "state", "metrics.json")
SAMPLE_EVERY = 6 * 3600


def due():
    if not os.path.exists(METRICS):
        return True
    try:
        hist = json.load(open(METRICS))
    except (OSError, ValueError):
        return True
    if not hist:
        return True
    last = hist[-1].get("at", "")
    try:
        t = time.mktime(time.strptime(last[:16], "%Y-%m-%dT%H:%M"))
    except ValueError:
        return True
    return (time.time() - t) > SAMPLE_EVERY


def main():
    os.environ.setdefault("KT_DATA", os.path.join(HERE, "state"))
    if not ("--force" in sys.argv or due()):
        print("measured recently - skipping")
        return 0
    import metrics                                            # noqa: E402
    clips = json.load(open(STATE)).get("clips", [])
    n = metrics.collect(clips, METRICS)
    print(f"sampled {n} clip(s)")
    # SAY WHEN A PLATFORM ANSWERED WITH NOTHING. A silent zero here is how a
    # dead token looks, and a dead token looks exactly like a quiet week.
    try:
        hist = json.load(open(METRICS))
        last = [r for r in hist if r.get("at") == hist[-1]["at"]]
        for plat in ("instagram", "youtube", "facebook"):
            got = sum(1 for r in last if r.get(plat))
            print(f"  {plat}: {got} of {len(last)}"
                  + ("   <-- NOTHING CAME BACK" if not got else ""))
    except Exception:
        pass
    try:
        winner_stories(clips)
    except Exception as e:                 # a story pass must never break measuring
        print(f"winner stories skipped: {type(e).__name__}: {e}")
    return 0


# STORIES ONLY FOR WINNERS (17 Dec 2026, Kamay: "Yes, switch it"). Every reel used to go to his
# stories as it posted. Now a reel goes to stories once, the first time it passes STORY_MIN_VIEWS
# Instagram views, checked after each sample. One try per clip; the result is kept on the clip.
STORY_MIN_VIEWS = int(os.environ.get("STORY_MIN_VIEWS", "2000"))
STORY_DAYS = 10                            # only reels posted in the last 10 days


def winner_stories(clips, dry=False):
    hist = json.load(open(METRICS))
    views = {}
    for r in hist:
        v = (r.get("instagram") or {}).get("views")
        if v is not None:
            views[r["file"]] = v               # the newest sample wins
    cut = time.strftime("%Y-%m-%dT%H:%M", time.localtime(time.time() - STORY_DAYS * 86400))
    # one reel id = one reel: a clip that only borrowed another clip's link (the duplicate-check
    # bug fixed 17 Dec) never reached Instagram and must not ride that reel's numbers into stories
    ids = {}
    for r in hist:
        i = (r.get("instagram") or {}).get("id")
        if i:
            ids.setdefault(i, set()).add(r["file"])
    shared = {f for fs in ids.values() if len(fs) > 1 for f in fs}
    due = [c for c in clips
           if (c.get("status") or {}).get("instagram") == "posted"
           and not str((c.get("status") or {}).get("instagram_story", "")).startswith(("story posted", "winner story"))
           and (c.get("posted_at") or "") >= cut
           and views.get(c["file"], 0) >= STORY_MIN_VIEWS
           and c["file"] not in shared]
    if not due:
        print(f"winner stories: none past {STORY_MIN_VIEWS} views")
        return []
    if dry:
        return [c["file"] for c in due]
    import poster                                             # noqa: E402
    import media_store                                        # noqa: E402
    repo = os.environ.get("GH_REPO") or os.environ.get("GITHUB_REPOSITORY", "")
    man = json.load(open(STATE))
    byfile = {c["file"]: c for c in man.get("clips", [])}
    done = []
    for c in due[:3]:                          # at most 3 a pass
        url = media_store.url(repo, media_store.tag_for(c["file"]), c["file"])
        try:
            res = poster.instagram_story(None, url, c)
        except Exception as e:
            res = f"error: {type(e).__name__}"
        byfile[c["file"]].setdefault("status", {})["instagram_story"] = f"winner story: {res}"
        print(f"winner story {c['file']} ({views[c['file']]} views): {res}")
        done.append(c["file"])
    tmp = STATE + ".tmp"
    json.dump(man, open(tmp, "w"), indent=1)
    os.replace(tmp, STATE)
    return done


if __name__ == "__main__":
    sys.exit(main())
