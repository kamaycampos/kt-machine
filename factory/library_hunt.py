#!/usr/bin/env python3
"""Kevin's short videos -> the private KT library (30 Dec 2026, Kamay: "I want a library").

WHAT. Kevin's own short videos, kept, never posted: YouTube Shorts and videos under 10 min from his
channel (UCWAo7e1AIGrBXdqRf_oGOOg = @KevinTrudeauOfficial = /kevintrudeaushow, one channel), then
TikTok @thekevintrudeau (accounts as kevintrudeau.com links them, 30 Dec 2026). yt_drop.py already
takes his 10+ minute videos for the factory; this takes the rest.

WHERE. Encrypted with FACTORY_KEY into the releases "library", "library2"... (rolls over before
GitHub's 1000-file cap), index library_index.json in "library". No factory job reads these
releases: nothing here is ever planned, cut or posted without Kamay's word. factory/LIBRARY.md is
the readable index (the 37 Telegram videos of 28 Dec live in "sources", see TELEGRAM_GOLD.md).

HOW. Runs at the end of the Mac job com.kamay.ktweekly (kt_weekly.sh, every 3 h), --max per run so
YouTube never sees a burst; stops after 3 refusals in a row (bot check) and tries again next run.
A TikTok post that repeats a stored YouTube Short (3+ caption words, or same length + 1 word) is skipped.

    python3 factory/library_hunt.py [--max 20] [--dry]
"""
import hashlib, json, os, re, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from yt_drop import YTDLP, FF, GH, PROXY      # same tools, cookies and deno as the factory's YouTube job  # noqa: E402

K = os.path.expanduser("~/Kamay")
KEY = os.path.join(K, ".factory_key")
REPO, BASE = "kamaycampos/kt-machine", "library"
LIMIT = 990
MAX = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 20
DRY = "--dry" in sys.argv
YT = "https://www.youtube.com/channel/UCWAo7e1AIGrBXdqRf_oGOOg/"
TT = "https://www.tiktok.com/@thekevintrudeau"
MD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "LIBRARY.md")
STOP = {"kevin", "trudeau", "with", "that", "this", "your", "from", "what", "about", "have"}


def sh(*a):
    return subprocess.run(list(a), capture_output=True, text=True)


def words(s):
    return set(re.findall(r"[a-z]{4,}", (s or "").lower())) - STOP


def repeat(r, ytw):
    """Same clip as a stored YouTube Short: 3+ caption words shared, or the same length (0.3 s) and 1+ word."""
    a = words(r["title"])
    return any(len(a & b) >= 3 or (r["dur"] and abs(r["dur"] - d) < 0.3 and a & b) for b, d in ytw)


def listing(url, yt=True):
    r = sh(YTDLP, *(PROXY if yt else []), "--flat-playlist", "--print",
           "%(id)s\t%(duration)s\t%(view_count)s\t%(title)s", url)
    rows = []
    for line in r.stdout.splitlines():
        p = line.split("\t", 3)
        if len(p) == 4:
            rows.append({"pid": p[0], "dur": None if p[1] == "NA" else float(p[1]),
                         "views": None if p[2] == "NA" else int(float(p[2])), "title": p[3]})
    return rows


def releases():
    r = sh(GH, "release", "list", "-R", REPO, "--limit", "200", "--json", "tagName", "-q", ".[].tagName")
    tags = sorted((t for t in r.stdout.split() if re.fullmatch(BASE + r"\d*", t)),
                  key=lambda t: int(t[len(BASE):] or 1))
    return tags


def count(tag):
    r = sh(GH, "release", "view", tag, "-R", REPO, "--json", "assets", "-q", ".assets | length")
    return int(r.stdout.strip() or 0)


def write_md(idx):
    rows = sorted(idx.items(), key=lambda kv: kv[1].get("added", ""), reverse=True)
    n = {s: sum(1 for _, e in rows if e["source"] == s) for s in ("youtube", "tiktok")}
    out = ["# KT library - Kevin's short videos (never posted)\n",
           f"{len(rows)} videos: {n['youtube']} YouTube, {n['tiktok']} TikTok. Built by `factory/library_hunt.py` "
           "(every 3 h, Mac job ktweekly). Encrypted with FACTORY_KEY in releases `library`, `library2`...; "
           "full record in `library_index.json` (release `library`). Plus 37 Telegram videos: TELEGRAM_GOLD.md.\n",
           "| id | from | length | size | Kevin's title |", "|---|---|---|---|---|"]
    for v, e in rows:
        d = e.get("duration") or 0
        out.append(f"| {v} | {e['source']} | {int(d // 60)}:{int(d % 60):02d} | {e.get('width')}x{e.get('height')} | "
                   f"{e['title'].replace('|', '/')[:110]} |")
    open(MD, "w").write("\n".join(out) + "\n")


def main():
    tmp = tempfile.mkdtemp(prefix="libhunt_")
    tags = releases()
    if not tags and not DRY:
        sh(GH, "release", "create", BASE, "-R", REPO, "--title", BASE, "--target", "main", "--latest=false",
           "--notes", "Kevin's short videos, private library (encrypted). Never posted. factory/library_hunt.py")
        tags = [BASE]
    idx = {}
    if tags and not sh(GH, "release", "download", BASE, "-R", REPO, "-p", "library_index.json",
                       "-D", tmp, "--clobber").returncode:
        idx = json.load(open(os.path.join(tmp, "library_index.json")))
    have = {e["pid"] for e in idx.values()}
    ytw = [(words(e["title"]), e.get("duration") or 0) for e in idx.values() if e["source"] == "youtube"]

    yt = [r for r in listing(YT + "shorts")] + [r for r in listing(YT + "videos") if r["dur"] and r["dur"] < 600]
    todo = [("youtube", r) for r in yt if r["pid"] not in have]
    tt = listing(TT, yt=False)
    tt_new = [r for r in tt if r["pid"] not in have]
    # a TikTok that repeats a YouTube Short waits until YouTube is done, then is skipped if that Short is stored
    if not todo:
        todo = [("tiktok", r) for r in tt_new if not repeat(r, ytw)]
    print(f"library: {len(idx)} stored; YouTube {len(yt)} listed, {sum(1 for s, _ in todo if s == 'youtube')} to get; "
          f"TikTok {len(tt)} listed, {len(tt_new)} not stored (taken after YouTube)")
    if DRY or not todo:
        return

    tag = tags[-1]
    n = count(tag)
    got, fails = 0, 0
    for src, r in todo:
        if got >= MAX or fails >= 3:
            break
        url = f"https://www.youtube.com/watch?v={r['pid']}" if src == "youtube" else f"{TT}/video/{r['pid']}"
        mp4 = os.path.join(tmp, "v.mp4")
        for f in os.listdir(tmp):
            if f.startswith("v."):
                os.remove(os.path.join(tmp, f))
        d = sh(YTDLP, *(PROXY if src == "youtube" else []), "-q", "--no-warnings", "--ffmpeg-location", FF,
               # YouTube: H.264 at the highest bitrate (its default pick was 289k AV1, 30 Dec) and Kevin's own
               # voice - YouTube also offers auto-dubbed foreign audio tracks; never take those
               *(["-f", "bv*[vcodec^=avc1]+ba[ext=m4a][language^=en]/bv*[vcodec^=avc1]+ba[ext=m4a]/bv*+ba/b",
                  "-S", "res,br"] if src == "youtube" else ["-f", "bv*+ba/b"]), "--merge-output-format", "mp4",
               "-o", mp4, url)
        if d.returncode or not os.path.exists(mp4):
            fails += 1
            print(f"  refused {src} {r['pid']}: {(d.stderr or '')[-120:].strip()}")
            time.sleep(20)
            continue
        fails = 0
        info = sh(FF, "-hide_banner", "-i", mp4).stderr
        m = re.search(r"Stream.*Video.*?(\d{3,4})x(\d{3,4})", info)
        w, h = (int(m[1]), int(m[2])) if m else (0, 0)
        if re.search(r"rotation of -?90", info):
            w, h = h, w
        dm = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
        dur = round(int(dm[1]) * 3600 + int(dm[2]) * 60 + float(dm[3]), 1) if dm else r["dur"]
        vid = "lib" + src[0] + hashlib.sha1(r["pid"].encode()).hexdigest()[:8]
        enc = os.path.join(tmp, f"{vid}.mp4.enc")
        if sh("openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-pass", f"file:{KEY}",
              "-in", mp4, "-out", enc).returncode:
            raise SystemExit("encrypt failed - FACTORY key missing?")
        os.remove(mp4)
        if n >= LIMIT:
            tag = f"{BASE}{int(tag[len(BASE):] or 1) + 1}"
            sh(GH, "release", "create", tag, "-R", REPO, "--title", tag, "--target", "main", "--latest=false",
               "--notes", "Kevin's short videos, private library (continued). See release 'library'.")
            n = 0
        if sh(GH, "release", "upload", tag, enc, "--clobber", "-R", REPO).returncode:
            os.remove(enc)
            print(f"  upload failed {vid} - next run tries again")
            break
        os.remove(enc)
        n += 1
        got += 1
        idx[vid] = {"source": src, "pid": r["pid"], "url": url, "title": r["title"], "duration": dur,
                    "width": w, "height": h, "views": r["views"], "release": tag,
                    "added": time.strftime("%Y-%m-%dT%H:%M"), "status": "library",
                    "note": "never planned, cut or posted without Kamay's word"}
        if src == "youtube":
            ytw.append((words(r["title"]), dur or 0))
        print(f"  stored {vid} {src} {w}x{h} {dur}s  {r['title'][:60]}", flush=True)
        if got % 10 == 0 or got >= MAX:      # save the index as we go: a crash never loses what is uploaded
            p = os.path.join(tmp, "library_index.json")
            json.dump(idx, open(p, "w"), indent=1)
            sh(GH, "release", "upload", BASE, p, "--clobber", "-R", REPO)
    p = os.path.join(tmp, "library_index.json")
    json.dump(idx, open(p, "w"), indent=1)
    if got and sh(GH, "release", "upload", BASE, p, "--clobber", "-R", REPO).returncode:
        print("  INDEX UPLOAD FAILED - videos uploaded but not listed; next run downloads them again under the same names (overwritten, no duplicates)")
    write_md(idx)
    print(f"library: +{got} this run, {len(idx)} stored")


if __name__ == "__main__":
    main()
