#!/usr/bin/env python3
"""One scheduling pass. Publishes whatever is due, then exits.

WHY THIS EXISTS. 13 Sept 2026. The machine ran on Railway, which bills for a
service that is awake 24 hours a day so it can be useful for the few seconds a
day something is actually due. Kamay's bill reached $13.79 against a $15 cap
with an estimate of $28.16, and he was clear: "im already paying you 20$ a
month, that already its my limit."

GitHub Actions is free without limit on a public repository - verified, not
assumed - so the same work costs nothing if it runs as a cron job instead of a
daemon. That is the whole change: `while True` becomes one pass, and the state
that lived on a Railway volume is committed back to the repository.

The media moves too. Instagram's API will not take bytes; it fetches from a
URL, which is why a server was needed at all. GitHub Releases serve public
files for free, so a release asset replaces the Railway media route.

WHAT IS DELIBERATELY UNCHANGED: every posting rule, the spacing, the source
mixing, the keyword freezing, the fence between the two accounts. All of that
is hard-won and lives in engine/. This file only decides when it runs and where
the files are.
"""
from datetime import datetime as _dt_ig
import json
import os
import sys
import time
from datetime import timedelta as _td

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "engine"))

STATE = os.path.join(HERE, "state", "manifest.json")


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


# THE POSTED LOG - 22 Sept 2026, and it is the reason a clip went out twice.
#
# Kamay: "the last clip for tiktok it got posted twice in ig". It did:
# NINE-TO-FIVE-BILLIONAIRE published at 17:28 and again at 20:28. The first run
# posted it perfectly and then FAILED TO SAVE that fact - its `git push` was
# rejected because another commit had landed while it was uploading, and
# nothing retried. The clip came back looking unposted, so the next run posted
# it again on every account.
#
# Git cannot be the only record of something that already happened in the
# world. This log is appended in the release the moment a clip is published -
# one API call, no merge, no rebase - and read at the start of every run, so a
# lost commit can no longer cause a second post.
LOG_ASSET = "posted_log.txt"


# TIKTOK TAKES 5 API UPLOADS PER ACCOUNT IN ANY 24 HOURS (4 Dec 2026, TikTok's upload docs: "at most 5
# pending shares within any 24-hour period"; the refusal is spam_risk_too_many_pending_share - it is NOT
# his drafts being full). KT posts 6 a day, so one was always refused, re-sent 2 h later, and took the
# NEXT day's slot: on 4 Dec all 5 slots went to 3 Dec clips and 4 of 6 new clips were refused. Kamay's
# rule is 3-5 a day on KT TikTok (18 Nov). Now: count before sending, freshest clips first, and a
# refused clip that is more than 36 h old is let go instead of eating tomorrow.
TT_DAY = int(os.environ.get("TT_DAY_MAX", "5"))
TT_STALE_H = int(os.environ.get("TT_STALE_HOURS", "36"))


def tt_used(man, acct):
    """TikTok uploads that reached this account's inbox in the last 24 h (tiktok_at is runner UTC)."""
    import poster                                           # noqa: E402 (engine/ is on the path by now)
    since = time.strftime("%Y-%m-%dT%H:%M", time.gmtime(time.time() - 86400))
    # Buffer posts count too (tiktok_buffer_at, 5 Dec 2026): Kamay's rule is 3-5 KT TikToks a day, whatever the route
    return sum(1 for c in man["clips"] if max(c.get("tiktok_at") or "", c.get("tiktok_buffer_at") or "") >= since
               and poster.cred_prefix(poster.brand_of(c)) == acct)


# NEVER TWO TIKTOKS CLOSE TOGETHER (12 Dec 2026). Since Buffer (5 Dec) the 5-a-day cap freed slots in bursts
# and two KT TikToks often went out in the same minute: posts with another TikTok within 1 h got median 64
# views at 24 h against 229 for spaced ones (state/tiktok_history.json + git snapshots, 97 posts). The
# second post competes with the first for the same test audience. A TikTok waits until the account's last
# one is TT_GAP_MIN old. VIRALITY.md section 6.
TT_GAP_MIN = int(os.environ.get("TT_GAP_MIN", "90"))


def tt_too_soon(man, acct):
    """True when this account sent a TikTok (draft or Buffer post) in the last TT_GAP_MIN minutes."""
    import poster                                           # noqa: E402
    since = time.strftime("%Y-%m-%dT%H:%M", time.gmtime(time.time() - TT_GAP_MIN * 60))
    return any(max(c.get("tiktok_at") or "", c.get("tiktok_buffer_at") or "") >= since
               and poster.cred_prefix(poster.brand_of(c)) == acct for c in man["clips"])


# KT FACEBOOK: 3 REELS A DAY, SPACED, NEVER THE SAME FOOTAGE TWICE (25 Dec 2026, Kamay: "Yes, set it").
# Read on the Page itself: Facebook showed only 0-3 of KT's 5-6 daily reels to new people (Dec 20 and
# Dec 23: 0 of 6 past 57 plays) and gave the rest ~0; a second clip from the same source episode did
# worse (KT_BABYLON 144 then 15). The best Kevin page measured posts 3 a day, 3-4 h apart (~1,000 plays).
# Instagram, YouTube and TikTok are untouched; a held clip simply never goes to Facebook.
# KT_FB_DAY_MAX / KT_FB_GAP_MIN / KT_FB_REPEAT_DAYS change it; KT_FB_DAY_MAX=0 turns the limit off.
KT_FB_DAY = int(os.environ.get("KT_FB_DAY_MAX", "3"))
KT_FB_GAP_MIN = int(os.environ.get("KT_FB_GAP_MIN", "240"))
KT_FB_REPEAT_DAYS = int(os.environ.get("KT_FB_REPEAT_DAYS", "7"))


def _source_group(f):
    """The source episode a clip was cut from: its folder, without a re-plan suffix (KT_CHIEFAIMR2 -> KT_CHIEFAIM)."""
    import re
    return re.sub(r"R\d+$", "", (f or "").split("/")[0])


def fb_hold_reason(man, clip):
    """Why this KT clip should skip Facebook now ("" = post it). posted_at is New York local."""
    import poster                                           # noqa: E402
    import main as engine                                   # noqa: E402 (already loaded by main())
    import datetime
    acct = poster.cred_prefix(poster.brand_of(clip))
    if KT_FB_DAY <= 0 or not (acct in poster.FALLBACK_BRANDS or acct == "KT"):
        return ""
    try:
        now = engine.now_local().replace(tzinfo=None)
    except Exception:
        return ""
    fb = []
    for c in man["clips"]:
        if c is clip or (c.get("status") or {}).get("facebook") != "posted" or not c.get("posted_at"):
            continue
        a = poster.cred_prefix(poster.brand_of(c))
        if not (a in poster.FALLBACK_BRANDS or a == "KT"):
            continue
        try:
            fb.append((datetime.datetime.strptime((c.get("fb_winner_at") or c["posted_at"])[:16], "%Y-%m-%dT%H:%M"),
                       c["file"]))
        except ValueError:
            continue
    today = [t for t, _f in fb if t.date() == now.date()]
    if len(today) >= KT_FB_DAY:
        return f"KT Facebook takes {KT_FB_DAY} reels a day and today's are out"
    last = max((t for t, _f in fb), default=None)
    if last and now - last < datetime.timedelta(minutes=KT_FB_GAP_MIN):
        return f"last KT Facebook reel was under {KT_FB_GAP_MIN // 60} h ago"
    grp = _source_group(clip.get("file"))
    since = now - datetime.timedelta(days=KT_FB_REPEAT_DAYS)
    if any(t >= since and _source_group(f) == grp for t, f in fb):
        return f"a clip from the same footage ({grp}) went to Facebook in the last {KT_FB_REPEAT_DAYS} days"
    return ""


# A REEL THAT PROVES ITSELF ON INSTAGRAM GOES EVERYWHERE FIRST (26 Dec 2026, Kamay: "Yes, start it" /
# "Start all"). KT_INSIDE "How to shut off your mind" reached 102,628 Instagram views and never went to
# TikTok: TikTok takes 5 uploads a day, KT posts 8 new clips a day, every new clip took the next slot as it
# posted, the waiting ones were tried newest-first and let go after TT_STALE_H hours ("newer clips went
# first" - KT_CURTAIN, 51,962 views, was dropped that way on 8 Dec). It also missed Facebook because the
# day's 3 Facebook reels were already out. Now: a clip past WINNER_MIN_VIEWS (2,000, about 5x the usual KT reel and the median of the reels people did not swipe past) Instagram views in its first
# WINNER_DAYS days is a winner. It takes the very next TikTok slot (new clips wait behind it), is never let
# go for age, passes the TikTok claim filter (it has already proved itself), and takes the next free KT
# Facebook slot inside the 3-a-day rule. YouTube already gets every clip.
WIN_MIN = int(os.environ.get("WINNER_MIN_VIEWS", "2000"))
WIN_DAYS = int(os.environ.get("WINNER_DAYS", "30"))


def _ig_views():
    """Latest Instagram views per clip, from state/metrics.json (written by the metrics job)."""
    try:
        rows = json.load(open(os.path.join(HERE, "state", "metrics.json")))
    except (OSError, ValueError):
        return {}
    last = {}
    for e in rows:
        ig = e.get("instagram") or {}
        if ig.get("views") is None:
            continue
        if e["file"] not in last or e.get("at", "") > last[e["file"]][0]:
            last[e["file"]] = (e.get("at", ""), ig["views"])
    return {f: v for f, (_a, v) in last.items()}


def _tt_reached(st):
    s = str(st or "").lower()
    return s == "posted" or "inbox" in s or "processing" in s


def mark_winners(man):
    """Flag the clips that proved themselves on Instagram and still owe TikTok. Returns how many were new."""
    import poster                                           # noqa: E402
    import main as engine                                   # noqa: E402
    views, new = _ig_views(), 0
    cut = (engine.now_local() - _td(days=WIN_DAYS)).strftime("%Y-%m-%dT%H:%M")
    for c in man["clips"]:
        if (not c.get("posted_at") or c["posted_at"] < cut or views.get(c["file"], 0) < WIN_MIN
                or poster.cred_prefix(poster.brand_of(c)) == "AR"):       # Yaren's brand is hers
            continue
        if (_tt_reached((c.get("status") or {}).get("tiktok")) or c.get("tiktok_winner")
                or poster.tiktok_already(c)):           # TikTok already has it (28 Dec 2026)
            continue
        c["tiktok_winner"] = views[c["file"]]
        c["tiktok_retry"] = True
        c["tiktok_tries"] = 0
        c.pop("tiktok_resend", None); c.pop("tiktok_wait_until", None)
        st = dict(c.get("status") or {})
        st["tiktok"] = f"winner ({views[c['file']]:,} Instagram views) - next TikTok slot is its"
        c["status"] = st
        new += 1
        log(f"winner for TikTok: {c['file']} ({views[c['file']]:,} Instagram views)")
    return new


def winner_waiting(man, acct):
    """True when a winner of this account is still waiting for its TikTok slot."""
    import poster                                           # noqa: E402
    return any(c.get("tiktok_winner") and c.get("tiktok_retry")
               and poster.cred_prefix(poster.brand_of(c)) == acct for c in man["clips"])


def tiktok_failed(status):
    """True when TikTok did not take the clip. Only two answers mean it did:
    it reached the inbox, or TikTok is still processing an upload it accepted."""
    s = (status or "").lower()
    if not s:
        return False
    # SPAM RISK IS NOT A TRANSIENT FAILURE. 29 Sept 2026: four of Yaren's clips
    # came back "spam_risk_too_many_pending_share" - TikTok refuses new uploads
    # while too many drafts sit unposted in the inbox. Retrying cannot clear
    # that; only posting or discarding the drafts can. Retrying would just add
    # more pending shares to the pile that caused it.
    if "spam_risk" in s:
        return False
    if s.startswith("not for tiktok"):      # a claim TikTok takes down - see state/tiktok_avoid.json (25 Dec 2026)
        return False
    if s.startswith("not sent again"):      # already handed to TikTok once - never twice (30 Dec 2026)
        return False
    if s == "posted":                       # published by itself through Buffer (5 Dec 2026)
        return False
    return not ("inbox" in s or "processing" in s)


def _repo():
    return os.environ.get("GH_REPO", "kamaycampos/kt-machine")


def posted_log():
    import urllib.request
    url = f"https://github.com/{_repo()}/releases/download/state/{LOG_ASSET}"
    try:
        body = urllib.request.urlopen(url, timeout=30).read().decode()
    except Exception as e:
        log(f"posted log unreadable ({e}) - treating as empty")
        return {}
    out = {}
    for line in body.splitlines():
        if "|" in line:
            f, at = line.split("|", 1)
            out[f.strip()] = at.strip()
    return out


def posted_log_add(rel, when):
    import subprocess
    known = posted_log()
    if rel in known:
        return
    known[rel] = when
    body = "\n".join(f"{f}|{t}" for f, t in sorted(known.items())) + "\n"
    path = os.path.join("/tmp", LOG_ASSET)
    open(path, "w").write(body)
    r = subprocess.run(["gh", "release", "upload", "state", path, "--clobber", "-R", _repo()],
                       capture_output=True, text=True)
    if r.returncode:
        log(f"  COULD NOT WRITE THE POSTED LOG: {r.stderr.strip()[-160:]}")


_CTX = []


def main():
    # BEFORE the import, not after. engine/main.py reads KT_DATA at module level
    # and creates the directory as it loads, so setting the attribute afterwards
    # is too late - on a runner it tries to mkdir /data and dies read-only.
    os.environ.setdefault("KT_DATA", os.path.join(HERE, "state"))
    os.environ["KT_MEDIA_REMOTE"] = "1"      # videos are release assets, not files
    os.makedirs(os.path.join(HERE, "state"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "media"), exist_ok=True)

    import main as engine                                   # noqa: E402
    import poster                                           # noqa: E402

    # Point the engine at the repository instead of a Railway volume.
    engine.MANIFEST = STATE
    engine.MEDIA = os.path.join(HERE, "media")

    # And at GitHub Releases instead of the Railway media route. Release assets
    # have no folders, so a clip's path becomes its filename with a separator
    # that survives a URL untouched.
    owner = os.environ["GH_REPO"]                # e.g. kamaycampos/kt-machine
    tag = os.environ.get("MEDIA_TAG", "media")

    # A clip's release comes from its manifest entry (media_store.py, 7 Nov 2026:
    # `media` filled at 1000 files; newer clips live in media2, media3...).
    import media_store                                      # noqa: E402

    def media_url(rel):
        return media_store.url(owner, media_store.tag_for(rel) if tag == "media" else tag, rel)
    engine.media_url = media_url
    _CTX[:] = [engine, poster, media_url]           # trials.py runs after the posting pass

    # DRY RUN. Railway is still live during the changeover, and two schedulers
    # both seeing a clip as due would publish it twice - the duplicate-post
    # failure this project has already paid for. So the new machine proves it
    # can read the state, resolve credentials and reach the media BEFORE it is
    # ever allowed to publish anything.
    dry = os.environ.get("DRY_RUN") == "1"

    man = engine.load()
    if not man.get("clips"):
        log("no clips in state - nothing to do")
        return 0

    # WHAT THE WORLD SAYS IS ALREADY POSTED WINS OVER WHAT THE FILE SAYS.
    already = posted_log()
    recovered = 0
    for c in man["clips"]:
        at = already.get(c["file"])
        if at and c.get("encore_of") and at <= c.get("added_at", ""):
            continue   # ENCORE (15 Dec 2026): the file's OLD post is not this entry's post
        if at and not c.get("posted_at") and not c.get("done"):
            c["posted_at"] = at
            c["status"] = dict(c.get("status") or {}, recovered="published; the state commit was lost")
            c.pop("posting", None); c.pop("posting_at", None)
            recovered += 1
            log(f"already published, not posting again: {c['file']} ({at})")
    if recovered:
        engine.save(man)

    # BUFFER'S LATE ANSWER (17 Dec 2026): see poster.buffer_settle.
    if not dry:
        try:
            if poster.buffer_settle(man["clips"]):
                engine.save(man)
        except Exception as e:
            log(f"buffer settle skipped: {e}")

    # TIKTOK FAILS ON ITS OWN AND USED TO STAY FAILED.
    #
    # 22 Sept 2026, Kamay: "send me a new one so i can post in tiktok". The
    # 23:16 clip reached Instagram, Facebook and YouTube and TikTok answered
    # "chunk 1/1 failed 500" - their server, not ours. Nothing retried, so his
    # inbox stayed empty and the clip was marked posted and never looked at
    # again. A platform that fails alone is now retried alone, on the next run,
    # without republishing anywhere else.
    if not dry:
        try:
            if mark_winners(man):
                engine.save(man)
        except Exception as e:
            log(f"winner check skipped: {type(e).__name__}: {e}")
        for c in sorted(man["clips"], key=lambda x: (x.get("tiktok_winner") or 0, x.get("posted_at") or ""),
                        reverse=True):
            # `done` means the clip finished its posting life, which is true of
            # EVERY clip that could need this - the first version of this guard
            # skipped exactly the set it was written for. What must never be
            # retried is a clip that was retired before it ever published.
            if not c.get("tiktok_retry") or not c.get("posted_at"):
                continue
            # A FULL INBOX IS A WAIT, NOT A FAILURE (24 Nov 2026). Re-sending the drafts TikTok broke, TikTok
            # may answer "too many pending" while he has many drafts waiting. That clip waits 2 hours and
            # tries again; it never loses its turn and never counts as a try.
            if c.get("tiktok_resend") and not c.get("tiktok_winner") and c["posted_at"] < (engine.now_local() - _td(hours=TT_STALE_H)).strftime("%Y-%m-%dT%H:%M"):
                c.pop("tiktok_retry", None); c.pop("tiktok_wait_until", None)
                st = dict(c.get("status") or {})
                st["tiktok"] = "not sent - TikTok takes 5 API uploads a day; newer clips went first"
                c["status"] = st
                log(f"tiktok let go (older than {TT_STALE_H} h, newer clips first): {c['file']}")
                engine.save(man)
                continue
            if c.get("tiktok_wait_until") and time.strftime("%Y-%m-%dT%H:%M", time.gmtime()) < c["tiktok_wait_until"]:
                continue
            if tt_used(man, poster.cred_prefix(poster.brand_of(c))) >= TT_DAY:
                continue                  # this account's 5 for the day are used; never knock on TikTok's door
            if tt_too_soon(man, poster.cred_prefix(poster.brand_of(c))):
                continue                  # its last TikTok is under TT_GAP_MIN old; a later run sends this one
            if c.get("tiktok_tries", 0) >= 3:
                c.pop("tiktok_retry", None)
                log(f"tiktok gave up after 3 tries: {c['file']}")
                engine.save(man)
                continue
            path = os.path.join(engine.MEDIA, c["file"])
            if not os.path.exists(path):
                os.makedirs(os.path.dirname(path), exist_ok=True)
                import urllib.request
                try:
                    urllib.request.urlretrieve(media_url(c["file"]), path)
                except Exception as e:
                    log(f"tiktok retry - could not fetch {c['file']}: {e}")
                    continue
            res, _l = poster.publish(c, path, media_url(c["file"]), only=["tiktok"])
            tt = (res or {}).get("tiktok", "")
            log(f"tiktok retry {c['file']}: {tt}")
            st = dict(c.get("status") or {}); st["tiktok"] = tt; c["status"] = st
            if c["file"] in getattr(poster, "TT_COPIES", ()):
                c["tt_copy"] = time.strftime("%Y-%m-%dT%H:%M", time.gmtime())   # the board links this file
            if "inbox" in str(tt) or "processing" in str(tt):
                c["tiktok_at"] = time.strftime("%Y-%m-%dT%H:%M")  # when the draft reached him: the board sorts by it
            if str(tt) == "posted":                              # published through Buffer (5 Dec 2026)
                c["tiktok_buffer_at"] = time.strftime("%Y-%m-%dT%H:%M")
            if "spam_risk" in str(tt):
                c["tiktok_wait_until"] = time.strftime("%Y-%m-%dT%H:%M", time.gmtime(time.time() + 7200))
                log(f"  tiktok inbox full - {c['file']} waits until {c['tiktok_wait_until']} UTC")
                engine.save(man)
                break
            c.pop("tiktok_wait_until", None)
            c["tiktok_tries"] = c.get("tiktok_tries", 0) + 1
            c["tiktok_retry"] = tiktok_failed(tt)
            if not c["tiktok_retry"]:
                c.pop("tiktok_retry", None)
            engine.save(man)
            # one retry per run, never a burst - except the re-sends of drafts TikTok broke (25 Nov 2026):
            # up to 3 a run, so the fixed copies reach his inbox within the day he needs them
            _sent = locals().get("_sent", 0) + 1
            if not c.get("tiktok_resend") or _sent >= 3:
                break

    # A WINNER TAKES THE NEXT FREE KT FACEBOOK SLOT (26 Dec 2026). Only a clip Facebook skipped for the
    # 3-a-day limit or the 4-hour gap; the limit itself still holds (fb_hold_reason), one per run.
    if not dry:
        for c in sorted(man["clips"], key=lambda x: -(x.get("tiktok_winner") or 0)):
            fbs = str((c.get("status") or {}).get("facebook", ""))
            if not c.get("tiktok_winner") or not fbs.startswith("not for Facebook - ") or "same footage" in fbs:
                continue
            if fb_hold_reason(man, c):
                break                       # no free Facebook slot right now; a later run tries again
            path = os.path.join(engine.MEDIA, c["file"])
            if not os.path.exists(path):
                os.makedirs(os.path.dirname(path), exist_ok=True)
                import urllib.request
                try:
                    urllib.request.urlretrieve(media_url(c["file"]), path)
                except Exception as e:
                    log(f"winner facebook - could not fetch {c['file']}: {e}")
                    break
            res, links = poster.publish(c, path, media_url(c["file"]), only=["facebook"])
            fb = (res or {}).get("facebook", "")
            st = dict(c.get("status") or {}); st["facebook"] = fb; c["status"] = st
            if (links or {}).get("facebook"):
                c.setdefault("links", {})["facebook"] = links["facebook"]
            if fb == "posted":
                c["fb_winner_at"] = engine.now_local().strftime("%Y-%m-%dT%H:%M")
            engine.save(man)
            log(f"winner facebook {c['file']}: {fb}")
            break

    # RELEASE A LOCK NOBODY IS HOLDING.
    #
    # 14 Sept 2026, Kamay: "today felt like it was less posting". It was: three
    # posts instead of five, and his queue was empty behind them. Two clips -
    # KT_MED/13 and KT_RICH/05 - were carrying posting=True with an empty status
    # and no posted_at, one of them since 8 September.
    #
    # The flag is set just before publishing and cleared by record(). A run that
    # dies in between - a timed-out upload, a cancelled job, a runner killed
    # mid-step - leaves it set, and due_clips() then skips that clip FOREVER.
    # Nothing reports it. The clip is simply never posted again and the day
    # quietly gets shorter, which is exactly what he noticed.
    #
    # A lock is only meaningful while the run holding it is alive. This one is
    # stamped, and anything older than an hour is assumed dead - the job itself
    # times out at 25 minutes, so an hour cannot be a live run.
    freed = 0
    for c in man["clips"]:
        if not c.get("posting") or c.get("posted_at"):
            continue
        t = c.get("posting_at")
        if t and (time.time() - t) < 3600:
            continue                      # a live run really is holding it
        c.pop("posting", None)
        c.pop("posting_at", None)
        c.pop("stale", None)
        c.pop("scheduled_at", None)       # that slot is long past; re-plan it
        freed += 1
        log(f"released a dead posting lock: {c['file']}")
    if freed:
        engine.save(man)

    # INSTAGRAM GETS ONE MORE TRY (28 Dec 2026). WB KT_THE14 went out on Facebook, YouTube and TikTok on
    # 27 Dec, but Instagram "timed out waiting for Instagram to fetch the video (3 min)" - its media was never
    # published, and nothing ever sent it again (TikTok has its own retry; Instagram had none). A clip whose
    # Instagram leg timed out or could not be fetched is now re-sent to Instagram ONLY, once, 30+ min later.
    # publish() skips every platform already marked posted, so nothing else is posted twice.
    _now = engine.now_local()
    for c in man["clips"]:
        _ig = str((c.get("status") or {}).get("instagram", ""))
        if int(c.get("ig_retried") or 0) >= 3 or c.get("posting") or c.get("retry_only") or not c.get("posted_at") or not (
                _ig.startswith("timed out waiting for Instagram") or _ig.startswith("could not fetch the video")):
            continue
        try:
            _age = (_now - _dt_ig.strptime(c["posted_at"][:16], "%Y-%m-%dT%H:%M")).total_seconds()
        except ValueError:
            continue
        if not 1800 * (int(c.get("ig_retried") or 0) + 1) <= _age <= 2 * 86400:
            continue                      # 30 min before the 1st retry, 60 before the 2nd, 90 before the 3rd
        c["ig_retried"] = int(c.get("ig_retried") or 0) + 1   # up to 3 retries (True from before counts as 1)
        c["retry_only"] = ["instagram"]
        c["done"] = False
        c["status"].pop("instagram", None)
        log(f"instagram retry queued: {c['file']} (last try: {_ig[:60]})")
        engine.save(man)

    changed = engine.plan(man)
    if changed:
        log(f"scheduled {changed} clip(s)")

    idxs, moved = engine.due_clips(man)
    # STUDIO MODE KEEPS ITS SCHEDULE (Affiliate Factory, 2 Oct 2026). A member
    # with autopilot off posts by hand from the board, so the slots ARE the plan;
    # the first member run planned them and threw them away. Only a member copy
    # sets KIT_STUDIO - a manual dry run here still saves nothing.
    if dry and changed and os.environ.get("KIT_STUDIO") == "1":
        engine.save(man)
        log("studio mode: schedule saved for posting by hand")
    if dry:
        import urllib.request
        log(f"DRY RUN - would publish {len(idxs)} clip(s)")
        missing = 0
        for c in man["clips"]:
            if c.get("posted_at") or c.get("done") or not c.get("scheduled_at"):
                continue
            u = media_url(c["file"])
            try:
                r = urllib.request.urlopen(urllib.request.Request(u, method="HEAD"),
                                           timeout=30)
                ok = r.status == 200
            except Exception:
                ok = False
            if not ok:
                missing += 1
                log(f"  MEDIA MISSING: {c['file']}")
        log(f"credentials visible: " + ", ".join(
            k for k in ("IG_ACCESS_TOKEN", "FB_ACCESS_TOKEN", "YT_REFRESH_TOKEN",
                        "TT_REFRESH_TOKEN", "AR_IG_ACCESS_TOKEN")
            if os.environ.get(k)))
        log(f"scheduled clips whose media is unreachable: {missing}")
        for i in idxs:
            log(f"  would post now: {man['clips'][i]['file']}")
        return 1 if missing else 0
    if moved:
        log(f"pushed {moved} clip(s) past the spacing gap")
    if not idxs:
        engine.save(man)
        log("nothing due this run")
        return 0

    for i in idxs:
        man["clips"][i]["posting"] = True
        man["clips"][i]["posting_at"] = int(time.time())
    engine.save(man)

    for i in idxs:
        m1 = engine.load()
        if engine.ar_turn(m1, i):         # Yaren, 8 Nov: the ask on every other post only
            engine.save(m1)
            log(f"  every-other-post: {m1['clips'][i]['file']} is now a {m1['clips'][i]['cta_kind']} post")
        clip = dict(m1["clips"][i])
        path = os.path.join(engine.MEDIA, clip["file"])
        if not os.path.exists(path):
            # The bytes live in the release, not the repository. Fetch just the
            # one file that is about to be posted; a checkout carrying three
            # gigabytes of video on every run would be its own kind of waste.
            log(f"fetching {clip['file']}")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            import urllib.request
            try:
                urllib.request.urlretrieve(media_url(clip["file"]), path)
            except Exception as e:
                log(f"  could not fetch: {e}")
                continue
        # YOUTUBE'S FULL-SCREEN COPY (22 Nov 2026). The factory stores "<clip>__ytfull.mp4" beside a
        # wide-look clip; poster.youtube uses it only when it is on disk, and this run only ever
        # downloaded the clip itself - so YouTube kept getting the wide look for three days after
        # the "fix". Fetch it here; a clip without one (404) posts exactly as before.
        _ytf = os.path.splitext(path)[0] + "__ytfull.mp4"
        if not os.path.exists(_ytf):
            import urllib.request
            try:
                urllib.request.urlretrieve(media_url(clip["file"]).replace(".mp4", "__ytfull.mp4"), _ytf)
                log(f"  youtube full-screen copy fetched ({os.path.getsize(_ytf) / 1e6:.0f} MB)")
            except Exception as e:
                if os.path.exists(_ytf):
                    os.remove(_ytf)
                if "404" not in str(e):
                    log(f"  youtube full-screen copy not fetched: {e}")
        _only = engine.only_for(clip)
        _tt_held = False
        if "tiktok" in (_only or poster.ENABLED) and tt_used(m1, poster.cred_prefix(poster.brand_of(clip))) >= TT_DAY:
            _only = [p for p in (_only or poster.ENABLED) if p != "tiktok"]
            _tt_held = True
            log(f"  tiktok held: {TT_DAY} uploads in 24 h already - sent when a slot frees")
        elif "tiktok" in (_only or poster.ENABLED) and winner_waiting(m1, poster.cred_prefix(poster.brand_of(clip))):
            _only = [p for p in (_only or poster.ENABLED) if p != "tiktok"]
            _tt_held = True
            log("  tiktok held: a winner from Instagram takes the next TikTok slot")
        elif "tiktok" in (_only or poster.ENABLED) and tt_too_soon(m1, poster.cred_prefix(poster.brand_of(clip))):
            _only = [p for p in (_only or poster.ENABLED) if p != "tiktok"]
            _tt_held = True
            log(f"  tiktok held: last TikTok under {TT_GAP_MIN} min ago - sent by a later run")
        _fb_held = fb_hold_reason(m1, clip) if "facebook" in (_only or poster.ENABLED) else ""
        if _fb_held:
            _only = [p for p in (_only or poster.ENABLED) if p != "facebook"]
            log(f"  facebook held: {_fb_held}")
        result, links = poster.publish(
            clip, path, media_url(clip["file"]), only=_only)
        if any(v == "posted" for v in (result or {}).values()):
            posted_log_add(clip["file"], time.strftime("%Y-%m-%dT%H:%M"))
        m2 = engine.load()
        engine.record(m2, i, result, links)
        if clip["file"] in getattr(poster, "TT_COPIES", ()):
            m2["clips"][i]["tt_copy"] = time.strftime("%Y-%m-%dT%H:%M", time.gmtime())   # the board links this file
        if any(k in str((result or {}).get("tiktok", "")) for k in ("inbox", "processing")):
            m2["clips"][i]["tiktok_at"] = time.strftime("%Y-%m-%dT%H:%M")
        if str((result or {}).get("tiktok", "")) == "posted":   # published through Buffer: not a draft for the board
            m2["clips"][i]["tiktok_buffer_at"] = time.strftime("%Y-%m-%dT%H:%M")
        if _tt_held:
            m2["clips"][i]["tiktok_retry"] = True
            m2["clips"][i]["tiktok_resend"] = True
            st = dict(m2["clips"][i].get("status") or {})
            st["tiktok"] = "waiting - TikTok takes 5 API uploads a day; sent when a slot frees"
            m2["clips"][i]["status"] = st
        elif tiktok_failed((result or {}).get("tiktok", "")):
            m2["clips"][i]["tiktok_retry"] = True
            log(f"  tiktok will be retried next run: {(result or {}).get('tiktok')}")
        elif "spam_risk" in str((result or {}).get("tiktok", "")):
            # A FULL INBOX USED TO DROP THE CLIP FOR GOOD (25 Nov 2026). KT_BOOKMAGNET reached IG, FB and
            # YouTube, TikTok said "too many pending", and nothing ever sent it again - Kamay's drafts
            # simply had one clip fewer. Now it waits 2 hours and is re-sent like any broken draft.
            m2["clips"][i]["tiktok_retry"] = True
            m2["clips"][i]["tiktok_resend"] = True
            m2["clips"][i]["tiktok_wait_until"] = time.strftime("%Y-%m-%dT%H:%M", time.gmtime(time.time() + 7200))
            log("  tiktok inbox full - re-sent in 2 hours")
        if _fb_held:
            st = dict(m2["clips"][i].get("status") or {})
            st["facebook"] = f"not for Facebook - {_fb_held}"
            m2["clips"][i]["status"] = st
        engine.save(m2)
        log(f"{clip['file']}: {result}")
    return 0


if __name__ == "__main__":
    rc = main()
    # TRIAL REELS (trials.py, 1 Nov 2026) - after the real posts, never instead of them.
    if _CTX and os.environ.get("DRY_RUN") != "1":
        try:
            import trials
            trials.step(*_CTX, log=log)
        except Exception as e:
            log(f"trial step skipped: {type(e).__name__}: {e}")
    sys.exit(rc)
