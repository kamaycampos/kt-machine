#!/usr/bin/env python3
"""Kevin's own YouTube channel -> the factory's stock, through the Mac (2 Dec 2026).

WHY. On 30 Nov KT and AR ran dry: every 20+ minute HD Rumble episode was stocked and mined.
Kevin's own YouTube channel (UCWAo7e1AIGrBXdqRf_oGOOg) holds 379 uploads, ~150 of them 10+
minutes and not in our Rumble stock (~2,900 minutes, solo Kevin - "Every Millionaire Did THIS",
1.2M views). GitHub's servers cannot download from YouTube; this Mac can.

WHAT. Picks the most-watched channel videos (10+ min) we do not have, downloads up to 1080p,
encrypts each with MAC_DROP_KEY (~/Kamay/private/mac_drop.key, also a repo secret) and uploads it
to the release "inbox" with a small .json beside it. The factory's stock job
(factory/inbox_import.py) re-encrypts it into "sources" like any Rumble episode, and transcription
and the planners take it from there. The id is "vy" + 8 hex of the YouTube id (check_plan wants
v[a-z0-9]+).

    python3 factory/yt_drop.py [--max 10] [--dry] [--newest]

--newest = channel order (newest upload first) instead of most-watched first. The Mac's Wednesday job
(launchd com.kamay.ktweekly, 4 Dec 2026) runs `--newest --max 3`: rule "newest Kevin upload first".
"""
import time, hashlib, json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
K = os.path.expanduser("~/Kamay")
BIN = os.path.join(K, "bin")
GH = os.path.join(BIN, "gh") if os.path.exists(os.path.join(BIN, "gh")) else "gh"
YTDLP = os.path.join(BIN, "yt-dlp_macos")
FF = os.path.join(BIN, "ffmpeg")
KEYFILE = os.path.join(K, "private", "mac_drop.key")
REPO = "kamaycampos/kt-machine"
CHANNEL = "https://www.youtube.com/channel/UCWAo7e1AIGrBXdqRf_oGOOg/videos"
PART = 1900 * 1024 * 1024
MAX = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 10
DRY = "--dry" in sys.argv
NEWEST = "--newest" in sys.argv
norm = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())[:30]
vid_of = lambda yt: "vy" + hashlib.sha1(yt.encode()).hexdigest()[:8]


def sh(*a, **k):
    return subprocess.run(list(a), capture_output=True, text=True, **k)


def main():
    if not os.path.exists(KEYFILE):
        sys.exit("no ~/Kamay/private/mac_drop.key - nothing can be sent safely")
    tmp = tempfile.mkdtemp(prefix="ytdrop_")
    sh(GH, "release", "download", "sources", "-R", REPO, "-p", "sources_index.json", "-D", tmp, "--clobber")
    idx = json.load(open(os.path.join(tmp, "sources_index.json")))
    have_yt = {e.get("youtube") for e in idx.values() if e.get("youtube")}
    titles = {norm(e.get("title")) for e in idx.values()}
    _cat = json.load(open(os.path.join(HERE, "rumble_catalog.json"))).values()
    titles |= {norm(e["title"]) for e in _cat}
    # THE SAME VIDEO UNDER ANOTHER TITLE (Kevin retitles between Rumble and YouTube: "Want to Get Rich? Read
    # These 10 Books First" = "Why Millionaires Read These 10 Books"). Same length within 3 s = same video.
    durs = [int(e.get("dur") or 0) for e in _cat if not e.get("short")] + [int(e.get("duration") or 0) for e in idx.values()]
    titles |= {norm(s.get("source", "").replace("_", " ")) for s in json.load(open(os.path.join(HERE, "kt_series.json"))).values()}
    if sh(GH, "release", "view", "inbox", "-R", REPO).returncode:
        sh(GH, "release", "create", "inbox", "-R", REPO, "--title", "inbox",
           "--notes", "Mac -> factory drop (encrypted). factory/inbox_import.py empties it.")
    waiting = {a.split(".")[0] for a in sh(GH, "release", "view", "inbox", "-R", REPO, "--json", "assets",
                                            "-q", ".assets[].name").stdout.split()}
    rows = []
    for line in sh(YTDLP, "--flat-playlist", "--print", "%(id)s|%(duration)s|%(view_count)s|%(title)s", CHANNEL).stdout.splitlines():
        p = line.split("|", 3)
        if len(p) == 4 and p[1] not in ("NA", ""):
            rows.append((p[0], int(float(p[1])), int(p[2]) if p[2].isdigit() else 0, p[3]))
    pick = [r for r in rows if r[1] >= 600 and r[0] not in have_yt and vid_of(r[0]) not in idx
            and vid_of(r[0]) not in waiting and norm(r[3]) not in titles
            and not any(abs(r[1] - d) <= 3 for d in durs)]
    if not NEWEST:                          # rows are in channel order = newest first
        pick.sort(key=lambda r: -r[2])
    print(f"channel {len(rows)} videos; {len(pick)} new 10+ min; sending {min(MAX, len(pick))}")
    sent = 0
    for yt, dur, views, title in pick:
        if sent >= MAX:
            break
        vid = vid_of(yt)
        print(f"  {vid}  {dur // 60} min  {views:,} views  {title[:70]}", flush=True)
        if DRY:
            sent += 1
            continue
        mp4 = os.path.join(tmp, f"{vid}.mp4")
        r = sh(YTDLP, "-q", "--no-warnings", "--ffmpeg-location", FF, "-f",
               "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/bv*[height<=1080]+ba/b[height<=1080]",
               "--merge-output-format", "mp4", "-o", mp4, f"https://www.youtube.com/watch?v={yt}")
        if (r.returncode or not os.path.exists(mp4)) and "confirm you" in (r.stderr or "") + (r.stdout or ""):
            time.sleep(45)      # YouTube's bot check comes and goes (10-11 Dec: all 49 refused, 12 Dec: fine); one retry
            r = sh(YTDLP, "-q", "--no-warnings", "--ffmpeg-location", FF, "--extractor-args", "youtube:player_client=default,mweb",
                   "-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/bv*[height<=1080]+ba/b[height<=1080]",
                   "--merge-output-format", "mp4", "-o", mp4, f"https://www.youtube.com/watch?v={yt}")
        if r.returncode or not os.path.exists(mp4):
            print(f"    download failed: {(r.stderr or '')[-160:]}")
            continue
        m = re.search(r"Stream.*Video.*?(\d{3,4})x(\d{3,4})", sh(FF, "-hide_banner", "-i", mp4).stderr)
        h = int(m[2]) if m else 0
        if h < 720:
            print(f"    only {h}p - skipped")
            os.remove(mp4)
            continue
        enc = os.path.join(tmp, f"{vid}.mp4.enc")
        files = []
        if os.path.getsize(mp4) < PART - 1024 * 1024:
            sh("openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-pass", f"file:{KEYFILE}", "-in", mp4, "-out", enc)
            files = [enc]
        else:
            subprocess.run(f'openssl enc -aes-256-cbc -pbkdf2 -salt -pass file:"{KEYFILE}" -in "{mp4}" '
                           f'| split -b {PART} -d -a 2 - "{enc}.part"', shell=True, check=True)
            files = sorted(os.path.join(tmp, f) for f in os.listdir(tmp) if f.startswith(f"{vid}.mp4.enc.part"))
        os.remove(mp4)
        meta = os.path.join(tmp, f"{vid}.json")
        json.dump({"vid": vid, "youtube": yt, "title": title, "duration": dur, "height": h, "views": views,
                   "parts": [os.path.basename(f) for f in files]}, open(meta, "w"))
        ok = True
        for f in files + [meta]:            # the .json last: the importer only takes a drop whose .json exists
            u = sh(GH, "release", "upload", "inbox", f, "--clobber", "-R", REPO)
            os.remove(f)
            if u.returncode:
                print(f"    upload failed: {u.stderr[-160:]}")
                ok = False
                break
        if ok:
            sent += 1
            print(f"    SENT {h}p in {len(files)} file(s)", flush=True)
    print(f"done: {sent} sent to the inbox")


if __name__ == "__main__":
    main()
