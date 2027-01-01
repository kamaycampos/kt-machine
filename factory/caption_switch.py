"""THE RECORDING IS DOWN: OLD CAPTIONS SWITCH TO THE WISH GIFT (1 Jan 2027, Kamay via Muse: "at least 15 existing
captions still promise the recorded call + GIN fee line ... Edit ALL existing captions, not only new ones.
Replacement: 'Comment [keyword] and I'll DM you Your Wish Is Your Command, the full audio and ebook, free 🎧 Or
tap the link in my bio ⭐' Also update both pinned comments").

Finds every KT Instagram post (reels + carousels) and every KT Facebook video/post since FROM whose text still
promises the recorded call, Dec 31 or the GIN fee, and rewrites only those lines, keeping each post's own keyword.
Nothing else in the caption changes.

    python factory/caption_switch.py            # list only: what would change (old -> new)
    APPLY=1 python factory/caption_switch.py    # edit; reads every edited text back from the platform

Instagram's API edits a caption only where Meta allows it; anything refused is listed for the browser.
Pinned comments: the API cannot pin, so new comments are NOT posted here - they are listed for the browser.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path = [p for p in sys.path if os.path.abspath(p or ".") != HERE]   # factory/queue.py would shadow the stdlib queue
import json, re, requests  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "engine"))
import poster as P  # noqa: E402

G = "https://graph.facebook.com/v21.0"
FROM = os.environ.get("FROM", "2026-12-15")
APPLY = os.environ.get("APPLY") == "1"
ONLY = [x for x in os.environ.get("ONLY", "").split(",") if x.strip()]   # FB permalinks to touch (fix runs)
OLD = re.compile(r"free recorded call|recording comes down|free recording|GIN'?s joining fee|after Dec(ember)? 31|"
                 r"freecallwithkevin|free call|FREE training with Kevin Trudeau: why people fail", re.I)


def new_line(kw, ig=True):
    bio = " Or tap the link in my bio \u2b50" if ig else ""
    return f"Comment {kw} and I\u2019ll DM you Your Wish Is Your Command, the full audio and ebook, free \U0001F3A7{bio}"


def switch(text, ig=True):
    """Rewrite only the lines that promise the recording or the GIN fee. '' = nothing to change."""
    if not text or not OLD.search(text):
        return ""
    lines, out = text.split("\n"), []
    # an ask that promises only the Wish gift stays as it is, and no second ask is added (31 Dec 2026 FB reels)
    asked = any(re.search(r"Comment \"?[A-Z]{2,}", l) and not OLD.search(l) for l in lines)
    kw = (re.search(r"Comment \"?([A-Z]{2,})\"?", text) or [None, "WISH"])[1]
    for ln in lines:
        if not OLD.search(ln):
            out.append(ln); continue
        m = re.search(r"Comment \"?([A-Z]{2,})\"?", ln)
        if m and not asked:                       # the ask line: same keyword, the Wish gift
            out.append(new_line(m.group(1), ig)); asked = True
        elif re.search(r"GIN'?s joining fee|Watch the free recording|FREE training with Kevin Trudeau|freecallwithkevin|"
                       r"free call", ln, re.I) and not re.search(r"Comment ", ln):
            continue                              # the GIN fee line / the free call link line: gone
        elif m:
            continue                              # a second ask line: said once
        else:
            out.append(ln)
    new = "\n".join(out)
    new = re.sub(r"\n{3,}", "\n\n", new).strip()
    if not asked and kw:                          # promised the recording without an ask line: add the Wish ask on top
        new = new_line(kw, ig) + "\n\n" + new
    return new if new != text.strip() else ""


def ig_media(ig, tok):
    out, url = [], f"{G}/{ig}/media"
    params = {"fields": "id,caption,timestamp,permalink,media_type", "limit": 50, "access_token": tok}
    while url and len(out) < 400:
        d = requests.get(url, params=params, timeout=60).json()
        for m in d.get("data", []):
            if m.get("timestamp", "")[:10] < FROM:
                return out
            out.append(m)
        url, params = (d.get("paging") or {}).get("next"), None
    return out


def fb_items(page, tok):
    """Reels show up twice (a video and its post): only the video is edited."""
    out = []
    for edge, field in (("videos", "description"), ("posts", "message")):
        url = f"{G}/{page}/{edge}"
        params = {"fields": f"id,{field},created_time,permalink_url", "limit": 50, "access_token": tok}
        while url and len(out) < 600:
            d = requests.get(url, params=params, timeout=60).json()
            stop = False
            for m in d.get("data", []):
                if m.get("created_time", "")[:10] < FROM:
                    stop = True; break
                m["_field"] = field; m["_edge"] = edge; out.append(m)
            url, params = (None if stop else (d.get("paging") or {}).get("next")), None
    return out


GIFT = "I\u2019ll DM you Your Wish Is Your Command, the full audio and ebook"


def audit_need(text):
    """True when a posted caption still asks for a comment without naming the Wish gift (e.g. 'send it to you')."""
    asks = [l for l in (text or "").split("\n") if re.search(r"Comment \"?[A-Z]{2,}", l)]
    return bool(asks) and not any(GIFT in l.replace("'", "\u2019") for l in asks)


def fix_vague(text, ig=True):
    """A caption whose only ask is a short 'Comment X and I'll send it to you' gets the full Wish line on top instead."""
    if not text or GIFT in text.replace("'", "\u2019"):
        return ""
    lines = text.split("\n")
    i = next((k for k, l in enumerate(lines) if re.match(r'^\s*Comment "?[A-Z]{2,}"?\b.{0,45}$', l)), None)
    if i is None:
        return ""
    kw = re.search(r'Comment "?([A-Z]{2,})', lines[i]).group(1)
    del lines[i]
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return new_line(kw, ig) + "\n\n" + body


def audit():
    rep = []
    (ig, tok), miss = P._cfg("IG_USER_ID", "IG_ACCESS_TOKEN", brand="KT_X")
    for m in ([] if miss else ig_media(ig, tok)):
        c = m.get("caption") or ""
        if audit_need(c) or OLD.search(c):
            rep.append(f"IG {m['timestamp'][:16]} {m.get('permalink')}\n  NOW: " + c.replace("\n", " / "))
    (page, ftok), miss = P.fb_post_cfg("KT_X")
    for m in ([] if miss else fb_items(page, ftok)):
        c = m.get(m["_field"]) or ""
        if audit_need(c) or OLD.search(c):
            rep.append(f"FB {m['created_time'][:16]} {m['_edge']} {m.get('permalink_url')}\n  NOW: " + c.replace("\n", " / "))
    print(f"caption audit since {FROM}: {len(rep)} posts need the full Wish line")
    print("\n".join(rep))


def main():
    if os.environ.get("AUDIT") == "1":
        return audit()
    rep, n_ok, n_fail = [], 0, 0
    (ig, tok), miss = P._cfg("IG_USER_ID", "IG_ACCESS_TOKEN", brand="KT_X")
    if not miss:
        for m in ig_media(ig, tok):
            new = switch(m.get("caption") or "", ig=True)
            if not new:
                continue
            line = f"IG {m['timestamp'][:16]} {m.get('media_type')} {m.get('permalink')}"
            if APPLY:
                r = requests.post(f"{G}/{m['id']}", data={"caption": new, "access_token": tok}, timeout=60).json()
                back = requests.get(f"{G}/{m['id']}", params={"fields": "caption", "access_token": tok}, timeout=60).json()
                ok = (back.get("caption") or "").strip() == new.strip()
                n_ok += ok; n_fail += not ok
                line += f"  -> {'EDITED, read back OK' if ok else 'NOT EDITED: ' + json.dumps(r.get('error', r))[:200]}"
            rep.append(line + "\n  OLD: " + (m.get("caption") or "").replace("\n", " / ")[:420]
                       + "\n  NEW: " + new.replace("\n", " / ")[:420])
    else:
        rep.append(f"IG: no credentials ({miss})")
    (page, ftok), miss = P.fb_post_cfg("KT_X")
    if not miss:
        items = fb_items(page, ftok)
        vids = {m["id"] for m in items if m["_edge"] == "videos"}
        items = [m for m in items if m["_edge"] == "videos"
                 or not any(f"/reel/{v}" in str(m.get("permalink_url")) for v in vids)]
        for m in items:
            old = m.get(m["_field"]) or ""
            new = switch(old, ig=False)
            if ONLY and not any(o in str(m.get("permalink_url")) for o in ONLY):
                continue
            if ONLY and not new:
                new = fix_vague(old, ig=False)
            if not new:
                continue
            line = f"FB {m['created_time'][:16]} {m['_edge']} {m.get('permalink_url')}"
            if APPLY:
                r = requests.post(f"{G}/{m['id']}", data={m["_field"]: new, "access_token": ftok}, timeout=60).json()
                back = requests.get(f"{G}/{m['id']}", params={"fields": m["_field"], "access_token": ftok}, timeout=60).json()
                ok = (back.get(m["_field"]) or "").strip() == new.strip()
                n_ok += ok; n_fail += not ok
                line += f"  -> {'EDITED, read back OK' if ok else 'NOT EDITED: ' + json.dumps(r.get('error', r))[:200]}"
            rep.append(line + "\n  OLD: " + old.replace("\n", " / ")[:420] + "\n  NEW: " + new.replace("\n", " / ")[:420])
    else:
        rep.append(f"FB: no credentials ({miss})")
    head = f"caption switch ({'APPLY' if APPLY else 'list only'}), since {FROM}: {sum(1 for x in rep if x[:3] in ('IG ', 'FB '))} posts"
    if APPLY:
        head += f", {n_ok} edited and read back, {n_fail} not edited"
    print(head); print("\n".join(rep))
    os.makedirs(os.path.join(HERE, "reports"), exist_ok=True)
    open(os.path.join(HERE, "reports", "caption_switch.md"), "w").write(head + "\n\n" + "\n\n".join(rep) + "\n")


if __name__ == "__main__":
    main()
