#!/usr/bin/env python3
"""COMMENT -> DM. A viewer comments the keyword; they get the link in their DMs.

Kamay, 2 Oct 2026: make it COMPLETE, end to end - "no manual step left to you".
The keyword is the only thing that carries the link: Instagram and TikTok
captions cannot hold one, and a comment-keyword ask measured 3.47 comments per
1,000 views against 1.60 for a question (factory/MASTERY.md, finding 19).

Every posting run (20 minutes) this:
  1. reads the newest comments on the member's recent Instagram and Facebook posts
  2. finds the ones that say one of their keywords (KT_CTA_KEYWORDS)
  3. sends each of those people ONE private reply with the link (OFFER_URL),
     using Meta's own Private Replies API - the same mechanism Meta's built-in
     automation and ManyChat use
  4. writes it all to state/dms.json, which the control panel turns into
     comments and DMs per keyword per 1,000 views

Never twice to the same comment, never to the member's own comments, only
inside Meta's 7-day private-reply window. Switched on by the repository
variable DM_AUTO = on, which the member's Claude sets during `post`.

    python3 dm/dm_reply.py            # one pass
    python3 dm/dm_reply.py --dry      # show what it would send, send nothing
    DM_BRAND=AR_ python3 dm/dm_reply.py   # Awakened Rise: AR_* keys, state/dms_ar.json
"""
import hashlib
import hmac
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# AWAKENED RISE TOO (2 Nov 2026). Her captions ask for RISE/LUCKY and Meta's own rule
# answered none of them: 7 keyword comments, 0 replies. DM_BRAND=AR_ runs this same bot
# on her AR_* keys with her own link and its own state file - never Kevin's text or link.
BRAND = os.environ.get("DM_BRAND", "")
STATE = os.path.join(ROOT, "state", "dms_ar.json" if BRAND == "AR_" else "dms.json")
# ANSWERED BY HAND BEFORE THE BOT COULD (3 Nov 2026, Yaren: "i already manually sent
# messages to the people who commented"). A DM sent by hand leaves no public reply, so the
# bot cannot see it: everything older than this is hers, never DMed a second time.
SINCE = os.environ.get("DM_SINCE") or {"AR_": "2026-11-03T03:30:00"}.get(BRAND, "")
# META'S OWN RULE GOES FIRST ON HER INSTAGRAM (16 Nov 2026). Instagram does not hand this bot every
# comment: one "Comment RISE" reel showed five real "Rise" in Business Suite and listed ONE for us,
# by every way of asking - four people got nothing. Meta's own "Comment to message" rule runs
# inside Meta and sees them all, so it answers first; this bot waits this many minutes and then
# answers only a keyword comment the account has still not replied to. Never two messages.
# KT TOO (16 Nov 2026, evening). Meta's KT rule was made new and fired on both of Kamay's tests - and
# this bot, 1 and 5 seconds after the comment, sent its own message as well: two DMs each. Meta's
# public reply is not there yet that early, so "skip what the account answered" cannot see it.
# CORRECTION, same evening: that reading was WRONG. DM_TEXT (ours) also opens "Hey! Thanks for
# commenting", both public replies carried our envelope sign, and each tester got ONE message - ours.
# Meta's new KT rule did not fire, for them or for a stranger a few minutes later. KT's wait is 0 again.
# 16 Nov, 18:10 DC: KT's rule was made the same as AR's working one (Instagram only, no second
# automation). AR and WB are the brands where this bot does NOT answer first - so KT gives Meta
# 2 minutes too, for a clean test. If Meta still answers nothing on KT, put this back to 0.
# 18:20 DC: Meta answered nothing in that test either. Back to 0 - on KT this bot is the answer.
WAIT = timedelta(minutes=float(os.environ.get(BRAND + "DM_WAIT_MIN") or {"AR_": 3}.get(BRAND, 0)))
G = "https://graph.facebook.com/v21.0"
T = 30
WINDOW = timedelta(days=7)           # Meta's private-reply window
# comments arrive on the newest posts. The 2-3 minute pass (pulse.yml) reads only the
# newest few to stay far under Meta's rate limits; the 20-minute sweep reads 100.
RECENT_POSTS = int(os.environ.get("DM_RECENT_POSTS") or 25)
# stay far under Meta's messaging limits (750 private replies an hour per account). 25 Dec 2026: the fast pass
# runs under a 60 s timeout and saves only at the end, so on a viral post it takes 15 a pass (~2 calls each)
# and the next pass, seconds later, takes the next 15 - nobody is dropped and nothing is sent twice.
MAX_PER_RUN = int(os.environ.get("DM_MAX_PER_RUN") or (8 if os.environ.get("DM_FAST") else 40))
PAGE_CAP = int(os.environ.get("DM_PAGE_CAP") or 40)      # pages of 50 comments read per post per pass
WITHHELD = {}                        # media id -> what Instagram counted but did not hand over (or None)
POST_KWS = {}                        # media id -> the words that post asked for (+ WISH, MONEY)
FROM = {}                            # comment id -> the commenter's Instagram id (to look at their DM thread)
META_REPLY = {}                      # comment id -> id of Meta's rule's plain public reply under it (29 Dec 2026)
OLD_DUP = {}                         # comment id -> id of the bot's old "It's already in your DMs" line (before 29 Dec fix)


# ONLY AN AUTOMATIC ANSWER COUNTS AS "ALREADY ANSWERED" (16 Nov 2026). A new viewer commented "Wish";
# Kamay replied "hahaha" from the account before the bot's turn, the bot took ANY reply by the
# account for Meta's "Just sent it to you" and skipped her for good - no link. A reply now counts
# only when it reads like the automatic one (Meta's rule or ours). Awakened Rise keeps the old
# behaviour (any reply) until her rule's reply text is added to AR_DM_ANSWERED_RE.
_ANSWERED_KT = r"sent it|check your (messages|dm|inbox)|te envi|revisa tus mensajes"


def _meta_texts():
    """The fixed public lines of Meta's own comment rule (state/dm_flow_config.json "meta_public_texts")."""
    try:
        return {t.strip() for t in json.load(open(os.path.join(os.path.dirname(STATE), "dm_flow_config.json"))).get("meta_public_texts", [])}
    except Exception:
        return set()


def _is_auto_reply(text):
    pat = os.environ.get(BRAND + "DM_ANSWERED_RE") or ("" if BRAND else _ANSWERED_KT)
    return True if not pat else bool(re.search(pat, text or "", re.I))


def _known_ids():
    try:
        d_ = json.load(open(STATE))
        return set(d_.get("sent", {})) | set(d_.get("seen", {}))
    except (OSError, ValueError):
        return set()
# THE FAST PASS (12 Nov 2026, Kamay: "it needs to be instantly"). A reply waited up to 2.5 min on
# the newest 6 posts and up to 20 min on any older clip. DM_FAST=1 is a pass cheap enough to run
# every 15 seconds on the newest 100 posts: ONE call lists them with their comment counts, and a
# post's comments are read only when its count moved since the last pass (kept in /tmp, the
# heartbeat's own disk). Instagram only; Facebook and anything a fast pass failed on are still
# caught by the ordinary pass every 2.5 minutes.
FAST = os.environ.get("DM_FAST") == "1"
COUNTS = f"/tmp/dm_counts_{BRAND or 'KT'}.json"


def _counts():
    try:
        return json.load(open(COUNTS))
    except (OSError, ValueError):
        return {}
# 14 Oct 2026, Kamay: the "#ad - I earn a commission" line is gone from the DM.
# {disclosure} stays accepted (empty) so an older DM_TEXT never breaks the send.
DEFAULT_TEXT = "Here it is: {link}"


def env(name):
    return os.environ.get(BRAND + name, "")


def keywords():
    if BRAND:                            # fail closed: never answer Kevin's words on her account
        raw = env("CTA_KEYWORDS")
    else:
        raw = os.environ.get("KT_CTA_KEYWORDS", "") or "WISH,KT,FREE,YES"
        try:   # 23 Dec 2026: the new caption words + the old ones, so every reel keeps working
            kw = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "state", "kt_keywords.json")))
            raw = ",".join([raw] + kw.get("ask", []) + kw.get("also_answer", []))
        except (OSError, ValueError):
            pass
    out = []
    for k in (k.strip().upper() for k in raw.split(",") if k.strip()):
        if k not in out:
            out.append(k)
    return out


def matched(text, kws, strict=False):
    """The keyword the comment says, as a whole word, any case - and the ways people really type
    it (12 Nov 2026, Kamay: "a wide range of words like MONEY Money money"): stretched letters
    ("moneyyy"), a plural or possessive ("brains", "wishes"), letters spaced or dotted out
    ("m o n e y", "m.o.n.e.y"), with any emoji or punctuation around it. 'brainstorm' and
    'harmony' still do not count."""
    up = (text or "").upper()
    for k in kws:
        gap = r"[\W_]{0,2}" if len(k) >= 4 else ""
        body = gap.join(re.escape(ch) + "+" for ch in k)
        m = re.search(r"(?<![A-Z0-9])" + body + r"(?:'?S|ES)?(?![A-Z0-9])", up)
        if m and strict:
            # 23 Dec 2026 (Kamay, Muse's audit): only the keyword, repeated, or the keyword plus at most
            # two other words. "money" inside a sentence is a conversation, not a request.
            rest = re.sub(r"(?<![A-Z0-9])" + body + r"(?:'?S|ES)?(?![A-Z0-9])", " ", up)
            rest = re.sub(r"@[\w.]+", " ", rest)      # 26 Dec: "@kevin_trudeau_student wish" is an ask (Pourya)
            if len(re.findall(r"[A-Z0-9]+", rest)) > 2:
                continue
        if m:
            return k
    return None


def _who(name):
    """NO CUSTOMER NAMES IN A PUBLIC FILE (30 Dec 2026). The repository is public and state/dms.json held 206
    Instagram usernames. The name was only ever compared (one person, one DM in 7 days), so a keyed code does
    the same job. Already-coded values pass through."""
    if not name or str(name).startswith("h:"):
        return name
    return "h:" + hmac.new((os.environ.get("DM_HASH_KEY") or "kt").encode(), str(name).lower().encode(),
                           hashlib.sha256).hexdigest()[:20]


def load():
    try:
        d = json.load(open(STATE))
    except (OSError, ValueError):
        d = {}
    d.setdefault("sent", {})
    d.setdefault("seen", {})
    d.setdefault("errors", [])
    d.setdefault("waiting", {})        # 26 Dec 2026: keyword comments not answered yet (dm/waiting_alarm.py)
    # WITHHELD COMMENTS ANSWERED BY ID (5 Dec 2026, dm/answer_ids.py) are written to their own file, so
    # the heartbeat stays the only writer of this one; they join "sent" here and are never DMed twice.
    try:
        for k, v in json.load(open(STATE.replace(".json", "_withheld.json"))).get("sent", {}).items():
            d["sent"].setdefault(k, v)
    except (OSError, ValueError):
        pass
    for v in list(d["sent"].values()) + list(d["waiting"].values()):   # names written before 30 Dec 2026
        if isinstance(v, dict) and v.get("user"):
            v["user"] = _who(v["user"])
    return d


def save(d):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    d["errors"] = d["errors"][-30:]
    # seen ids older than the window can never be answered again - drop them
    cutoff = (datetime.now(timezone.utc) - WINDOW - timedelta(days=1)).isoformat()
    d["seen"] = {k: v for k, v in d["seen"].items() if v >= cutoff}
    d["waiting"] = {k: v for k, v in d.get("waiting", {}).items()
                    if k not in d["sent"] and _ts(v["since"]) > datetime.now(timezone.utc) - WINDOW}
    # written whole or not at all (26 Dec 2026): a timeout mid-write must never leave half a file
    with open(STATE + ".tmp", "w") as _f:
        json.dump(d, _f, indent=1)
    os.replace(STATE + ".tmp", STATE)


def _get(url, params):
    r = requests.get(url, params=params, timeout=T)
    j = r.json() if r.content else {}
    if "error" in j:
        raise RuntimeError(j["error"].get("message", "graph error")[:200])
    return j


def _ts(t):
    return datetime.strptime(t[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)


def instagram_comments(ig, tok):
    """(comment_id, text, when, media_id, author) on the newest posts."""
    # THE POST WINDOW MUST COVER THE REPLY WINDOW (13 Nov 2026). A real "Lucky" on a 5-day-old
    # reel was never read: the account posts ~7 reels a day, so the newest 25 posts were 3 days,
    # while Meta lets a comment be answered for 7 - and people comment on older reels. The sweep
    # and the fast pass now ask for 100 (pulse.yml), paged because one page may hold fewer.
    media, url, params = [], f"{G}/{ig}/media", {"fields": "id,timestamp,comments_count,permalink,caption",
                                                 "limit": min(RECENT_POSTS, 100), "access_token": tok}
    while url and len(media) < RECENT_POSTS:
        j = _get(url, params)
        media += j.get("data", [])
        url, params = (j.get("paging") or {}).get("next"), {}
    media = media[:RECENT_POSTS]
    diag = os.environ.get("DM_DIAG") == "1"
    out = []
    seen_counts = _counts()
    for m in media:
        # ONLY THE WORD THIS POST ASKED FOR (26 Dec 2026, Kamay: "make sure to not get confused between normal
        # comments ... and key words"). With ten everyday words (MIND, POWER, SUCCESS, GOAL...) plus old YES/FREE/KT,
        # "mind blown" or "yes!" under a post would have looked like a request. A comment counts only with the word
        # in that post's own "Comment X" line, plus WISH (the headline word) and MONEY (silent backup).
        asked = {w.upper() for w in re.findall(r"\b[Cc]omment\s+[\"“']?([A-Za-z]{2,})", m.get("caption") or "")}
        # 28 Dec 2026 (Muse: a new caption word must work before its post goes live): on Kevin's account the post's
        # own "Comment X" word counts even if it is not yet in state/kt_keywords.json, so a new word is never missed
        POST_KWS[m["id"]] = asked | {"WISH", "MONEY"}
        if _ts(m["timestamp"]) < datetime.now(timezone.utc) - WINDOW - timedelta(days=30):
            continue
        if m.get("comments_count") == 0 and not diag:
            continue                     # nothing to read: save the call
        if FAST and seen_counts.get(m["id"]) == m.get("comments_count"):
            continue                     # nobody commented since the last look
        # EVERY COMMENT, HOWEVER MANY (15 Nov 2026, Kamay: "what if our clip goes viral to 200k right
        # now and thousands of comments commenting wish?"). This read ONE page of 50 and stopped:
        # on a post with more than 50 comments everyone past the first page would never have
        # been answered. Now it follows the pages. When Instagram lists newest first, it stops
        # at the first page that holds nothing new (cheap on a huge post); when it lists oldest
        # first, it reads to the end. PAGE_CAP pages of 50 is the ceiling per post per pass.
        # TWO LISTS, NOT ONE (26 Dec 2026). The viral reel said 144 comments; /comments handed over the
        # newest 17 top-level ones (none older than 00:09 UTC), while /ordered_comments - the list "in the same
        # order as displayed in Instagram" - handed over 70, back to 21:58. A "Wish" the bot had answered at
        # 01:55 was no longer in /comments at all. That, not a sending limit, is why people waited: the bot
        # never saw them. Both lists are read and merged by comment id; replies count as asks too.
        fields = "id,text,timestamp,username,from{id,username},replies{id,username,text,timestamp,from{id,username}}"
        by_id, pages = {}, 0
        for edge in ("ordered_comments", "comments"):
            url_, params_ = f"{G}/{m['id']}/{edge}", {"fields": fields, "limit": 50, "access_token": tok}
            while url_ and pages < PAGE_CAP:
                try:
                    j_ = _get(url_, params_)
                except RuntimeError:
                    if edge == "comments":
                        raise
                    break                # ordered_comments refused: the plain list still runs
                for c in j_.get("data", []):
                    by_id.setdefault(c["id"], c)
                pages += 1
                url_, params_ = (j_.get("paging") or {}).get("next"), {}
        cs = list(by_id.values())
        url_ = None
        # WHAT INSTAGRAM COUNTS BUT DOES NOT HAND OVER (15 Nov 2026). On Episode 1 it said 3
        # comments and gave both our keys 2: one person's "WISH" was never shown to us, so
        # nothing could answer it. When every page was read and the numbers still differ, the
        # difference is written down (state: "withheld") and shown on the captions board, so a
        # person answers those by hand.
        if not url_ and m.get("comments_count") is not None:
            got = len(cs) + sum(len((c.get("replies") or {}).get("data", [])) for c in cs)
            if m["comments_count"] > got:
                WITHHELD[m["id"]] = {"hidden": m["comments_count"] - got, "counts": m["comments_count"],
                                     "link": m.get("permalink", ""), "posted": m.get("timestamp", "")[:16]}
            else:
                WITHHELD[m["id"]] = None
        if diag:
            print(f"  post {m['timestamp'][:16]}: says {m.get('comments_count')} comments, API gave {len(cs)}"
                  f" {[(c.get('text') or '')[:12] for c in cs]}")
        # A COMMENT WITH NO TEXT IS NEVER AN ASK (4 Nov 2026). A GIF or sticker comes back with no
        # text - and so does a real "RISE" whose words Instagram withheld (a flagged account).
        # Nothing in the API tells them apart, so for one evening blanks on a "Comment RISE" post
        # were DMed; Yaren: a GIF-only comment "got the link, that's not right". Instagram also
        # hid that DM from the flagged account, so answering blanks gained nothing. Only words count.
        for c in cs:
            reps = (c.get("replies") or {}).get("data", [])
            out.append((c["id"], c.get("text") or "", c["timestamp"], m["id"], c.get("username", ""),
                        {r.get("username", "") for r in reps if _is_auto_reply(r.get("text"))}))
            FROM[c["id"]] = (c.get("from") or {}).get("id")
            # META'S PLAIN LINE (29 Dec 2026, Kamay: replies "the way we designed last ... with emojis and their name").
            # Meta's rule answers first, with one fixed line. Its exact text marks it, so a hand reply is never touched.
            for r in reps:
                if not BRAND and (r.get("text") or "").strip() in _meta_texts():
                    META_REPLY[c["id"]] = r.get("id")
                if not BRAND and "It's already in your DMs 📩 Tap the button inside" in (r.get("text") or ""):
                    OLD_DUP[c["id"]] = r.get("id")
            for r in reps:               # "wish" written as a reply under someone's comment is an ask too
                if r.get("id") and r.get("timestamp"):
                    out.append((r["id"], r.get("text") or "", r["timestamp"], m["id"], r.get("username", ""), set()))
                    FROM[r["id"]] = (r.get("from") or {}).get("id")
        seen_counts[m["id"]] = m.get("comments_count")
    try:
        json.dump(seen_counts, open(COUNTS, "w"))
    except OSError:
        pass
    return out


def facebook_comments(page, tok):
    # one call per reel here (no comment count to skip on), so Facebook stops at 50 reels
    reels = _get(f"{G}/{page}/video_reels", {"fields": "id", "limit": min(RECENT_POSTS, 50),
                                             "access_token": tok}).get("data", [])
    # ONE REEL MUST NOT HIDE THE OTHERS (6 Dec 2026, probe run 47599794570). Asking for `from` on one
    # 3 Dec reel answered "(#100) Object does not exist" and that one error threw away every Facebook
    # comment; on another reel 2 comments existed but only 1 came back WITH `from` (Meta leaves out
    # some commenters' names). Each reel is read on its own, and the plain read (no `from`) fills in
    # what the named read left out. A comment without a name is still a viewer: the private reply
    # goes by comment id, never by name.
    # WHO ALREADY ANSWERED (6 Dec 2026, before Meta's own comment rule goes on for KT Facebook). The read
    # returned repliers=set() for every Facebook comment, so the bot could not see Meta's public "Just sent
    # it to you" under a comment and would answer it again. Each comment now brings its replies; one whose
    # text reads like the automatic answer (_is_auto_reply) from the Page itself counts as answered.
    out, errs = [], []
    for v in reels:
        got = {}
        for fields in ("id,message,created_time,from,comments.limit(25){from,message}",
                       "id,message,created_time,comments.limit(25){from,message}",
                       "id,message,created_time"):
            try:
                cs = _get(f"{G}/{v['id']}/comments", {"fields": fields, "limit": 50, "filter": "stream",
                                                      "access_token": tok}).get("data", [])
            except Exception as e:
                errs.append(e)
                continue
            for c in cs:
                who = {(r.get("from") or {}).get("id", "") for r in (c.get("comments") or {}).get("data", [])
                       if _is_auto_reply(r.get("message"))} - {""}
                if c["id"] not in got:
                    got[c["id"]] = (c["id"], c.get("message", ""), c["created_time"], v["id"],
                                    (c.get("from") or {}).get("id", ""), who)
                else:
                    got[c["id"]][5].update(who)
        out += list(got.values())
    if errs and not out and len(errs) >= 2 * len(reels):
        raise errs[0]                    # nothing readable at all: the key, not one reel
    return out


def _safe(e):
    """An error text with every access token blanked: requests puts the full URL,
    token included, in its errors, and state/ + the Actions log are public (3 Dec 2026)."""
    return re.sub(r"(access_token=)[^&\s'\"\\]+", r"\1REDACTED", str(e))


def already_messaged(page, tok, igsid, now):
    """True when our account already wrote to this person in the last 7 days (26 Dec 2026). Muse answered
    keyword comments by hand from the phone; those DMs leave no record here, and the bot then sent its own:
    two messages to one person. The person's DM thread is the truth, so it is read before every send.
    Any read error = False (a lead is never dropped because the check failed)."""
    if not igsid:
        return False
    try:
        j = _get(f"{G}/{page}/conversations", {"platform": "instagram", "user_id": igsid,
                                                "fields": "messages.limit(10){from,created_time}", "access_token": tok})
        cut = (now - WINDOW).strftime("%Y-%m-%dT%H:%M:%S")
        for conv in j.get("data", []):
            for msg in (conv.get("messages") or {}).get("data", []):
                if (msg.get("from") or {}).get("id") != igsid and msg.get("created_time", "")[:19] >= cut:
                    return True
    except Exception:
        return False
    return False


def private_reply(page, tok, comment_id, text):
    """Meta's Private Replies: one message to the person who left the comment.
    The same call, with the Page token, answers an Instagram comment (the account
    is linked to the Page) and a Facebook Page comment. Needs the Page token to
    carry pages_messaging and instagram_manage_messages - SETUP_POSTING.md."""
    r = requests.post(f"{G}/{page}/messages", timeout=T, params={"access_token": tok},
                      json={"recipient": {"comment_id": comment_id},
                            "message": {"text": text}})
    j = r.json() if r.content else {}
    if "error" in j:
        raise RuntimeError(j["error"].get("message", "send failed")[:200])
    return j.get("message_id", "sent")


# A DATED P.S. UNDER THE DM (17 Dec 2026, Kamay: "switch it on ... the comments back and dms").
# A state/extra_links.json "dated" item whose platforms hold "dm" adds its dm_line under the
# message while today (New York) is inside from..until: Kevin's free success call until 31 Dec.
# Kevin's account only; a fenced brand (AR_, Yaren's) never gets it. Any read error = no P.S.
def drop_free_call(text):
    """After the free recorded call comes down (Dec 31 ends, New York), any paragraph of the plain DM
    that still offers it is left out, so no one is promised it on Jan 1 (26 Dec 2026). Same date as
    the captions: state/extra_links.json dated "free_call_success" until."""
    try:
        d = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                        "state", "extra_links.json")))
        until = next(i["until"] for i in d.get("dated") or [] if i.get("name") == "free_call_success")
        from zoneinfo import ZoneInfo
        if datetime.now(ZoneInfo("America/Chicago")).date().isoformat() <= until:
            return text
    except Exception:
        return text
    keep = [p for p in re.split(r"\n\s*\n", text)
            if not re.search(r"freecallwithkevin|recorded call|free call|recording|comes down", p, re.I)]
    return "\n\n".join(keep).strip() or text


def dated_ps():
    if BRAND:
        return ""
    try:
        d = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                        "state", "extra_links.json")))
        try:
            from zoneinfo import ZoneInfo
            today = datetime.now(ZoneInfo("America/Chicago")).date().isoformat()
        except Exception:
            today = datetime.now(timezone.utc).date().isoformat()
        out = [i["dm_line"].format(**(d.get("links") or {}))
               for i in d.get("dated") or []
               if "dm" in i.get("platforms", []) and i.get("dm_line") and i.get("from") and i.get("until")
               and i["from"] <= today <= i["until"]]
        return "\n\n".join(out)
    except Exception:
        return ""


def run(dry=False):
    if os.environ.get("DM_AUTO", "").lower() != "on" and not dry:
        print("comment -> DM is off (repository variable DM_AUTO is not 'on')")
        return 0
    link = env("OFFER_URL").strip()
    if not link.startswith("https://"):
        print("comment -> DM needs your link: set the OFFER_URL secret")
        return 0
    # DM_TEXT is Kevin's (his links are written into it); a brand uses its own or the plain line
    text = (env("DM_TEXT") or (BRAND and "Hey! Thanks for commenting. Here it is: {link}")
            or DEFAULT_TEXT).format(link=link, disclosure="").strip()
    text = drop_free_call(text)
    # THE BUTTON FLOW (21 Dec 2026, dm/flow.py): DM 1 with a tap button, each tap sends the next gift.
    # Kevin's Instagram only. If the button message is refused, the plain DM_TEXT goes instead.
    try:
        import flow as _flow
        fc = _flow.cfg() if not BRAND else {"mode": "off"}
    except Exception:
        _flow, fc = None, {"mode": "off"}
    flow_test = fc.get("test_keyword", "").upper() if fc.get("mode") == "test" else ""
    flow_state = _flow.load() if fc.get("mode") in ("test", "live") else None
    ps = dated_ps()
    if ps and ps not in text and len(text) + len(ps) + 2 <= 950:   # Instagram caps a DM at 1,000
        text = f"{text}\n\n{ps}"
    kws, d, now = keywords(), load(), datetime.now(timezone.utc)
    # 27 Dec 2026: a one-time re-read of the last 7 days of comments (config "reread_comments_once": a label), so
    # link asks in their own words that were passed over before get DM 1 now. Anyone already sent to, answered in
    # public, or messaged in the last 7 days is still skipped (sent / repliers / already_messaged).
    _once = (fc or {}).get("reread_comments_once")
    if _once and not BRAND and d.get("reread") != _once:
        d["seen"], d["reread"] = {}, _once
    if not kws:
        print(f"comment -> DM ({BRAND or 'KT'}): no keywords set ({BRAND}CTA_KEYWORDS)")
        return 0
    page, ftok = env("FB_PAGE_ID"), env("FB_ACCESS_TOKEN")
    ig, itok = env("IG_USER_ID"), env("IG_ACCESS_TOKEN")
    me = {page, ig}
    if ig and itok:                      # their own replies never DM themselves
        name = _counts().get("_me") if FAST else None
        if not name:
            try:
                name = _get(f"{G}/{ig}", {"fields": "username", "access_token": itok}).get("username", "")
                c_ = _counts()
                c_["_me"] = name
                json.dump(c_, open(COUNTS, "w"))
            except Exception:
                name = ""
        me.add(name or "")
    sources = []
    if ig and itok and page:
        # Read with the Page token when there is one: it carries instagram_manage_comments.
        # 14 Oct 2026: the Instagram token saw 5 comments in a week and missed a real
        # "Money" - it was never granted comment access.
        sources.append(("instagram", lambda: instagram_comments(ig, ftok or itok), ftok or itok))
    # FACEBOOK SWITCHED OFF = NOT READ (4 Dec 2026). KT_PLATFORMS_OFF=facebook since 29 Oct; the pass still
    # read the old Page and logged "(#200) Missing Permissions" every 20 min after the 2 Dec page move.
    _off = {p.strip() for p in os.environ.get((BRAND.rstrip('_') or 'KT') + '_PLATFORMS_OFF', '').split(',')}
    # FACEBOOK POSTS BUT CANNOT DM (5 Dec 2026): KT_FB_DM=off while the Page key lacks pages_messaging.
    _nodm = os.environ.get((BRAND.rstrip('_') or 'KT') + '_FB_DM', '').lower() == 'off'
    if page and ftok and not FAST and 'facebook' not in _off and not _nodm:
        sources.append(("facebook", lambda: facebook_comments(page, ftok), ftok))
    if not sources:
        print("comment -> DM needs Instagram/Facebook connected (type `post` in Claude)")
        return 0
    sent = 0
    tally = {"keyword comments": 0, "already answered": 0, "outside 7 days": 0, "failed": 0,
             "waiting for permission": 0}
    for platform, fetch, tok in sources:
        blocked = False
        try:
            comments = fetch()
        except Exception as e:
            d["errors"].append({"at": now.isoformat(), "platform": platform, "error": _safe(e)})
            print(f"{platform}: could not read comments - {_safe(e)}")
            continue
        for cid, body, when, post, author, repliers in comments:
            if blocked:
                kw_b = matched(body, (sorted(POST_KWS[post]) if not BRAND else [k for k in kws if k in POST_KWS[post]]) if (platform == "instagram" and post in POST_KWS) else kws, strict=not BRAND)
                if kw_b and cid not in d["sent"] and cid not in d["seen"] and author not in me and not repliers & me:
                    tally["waiting for permission"] += 1
                    d["waiting"].setdefault(cid, {"since": when, "post": post, "user": _who(author), "kw": kw_b})
                    # STILL WAITING AFTER 15 MINUTES (26 Dec 2026, Kamay): tell them in public how to get it now.
                    # A DM from them opens a normal conversation (dm/flow.py answers the word at once); the queued
                    # private reply is then skipped, because their DM thread already holds our message.
                    if (not BRAND and platform == "instagram" and author and now - _ts(when) > timedelta(minutes=15)
                            and cid not in d.setdefault("fallback_asked", {})):
                        try:
                            requests.post(f"{G}/{cid}/replies", timeout=T, params={"access_token": tok, "message":
                                f"@{author} Instagram is holding my messages for a moment 🙏 Send me a DM with the word {kw_b} and I'll send it right away"})
                            d["fallback_asked"][cid] = now.isoformat()
                        except Exception:
                            pass
                continue
            # SWAP META'S PLAIN LINE FOR THE DESIGNED ONE (29 Dec 2026, Kamay: every commenter gets the reply "the way
            # we designed last", with their @name, varied lines and emojis). Meta's rule answers in about 1 second with
            # one fixed sentence; the bot posts its own designed @name reply under the same comment, then deletes
            # Meta's line, so each comment keeps one reply. Comments Instagram hides from the bot keep Meta's line.
            if (platform == "instagram" and not BRAND and cid in META_REPLY and author
                    and os.environ.get("DM_PUBLIC_REPLY", "on") != "off" and os.environ.get("DM_SWAP", "on") != "off"):
                sw = d.setdefault("swapped", {})
                if cid not in sw and not dry and now - _ts(when) < timedelta(days=2):
                    try:
                        line = (_flow and _flow.public_reply(cid, author, kind="meta")) or f"@{author} Just sent it to your DMs 📩"
                        r = requests.post(f"{G}/{cid}/replies", timeout=T, params={"message": line, "access_token": tok})
                        ok = r.ok and "id" in (r.json() or {})
                        gone = False
                        if ok:
                            g = requests.delete(f"{G}/{META_REPLY[cid]}", timeout=T, params={"access_token": tok})
                            gone = bool(g.ok)
                            if OLD_DUP.get(cid):          # the second line the bot added before this fix
                                requests.delete(f"{G}/{OLD_DUP[cid]}", timeout=T, params={"access_token": tok})
                        sw[cid] = {"at": now.isoformat(), "posted": ok, "meta_line_deleted": gone}
                        tally["designed reply in place of Meta's line"] = tally.get("designed reply in place of Meta's line", 0) + ok
                        save(d)
                    except Exception as e:
                        sw[cid] = {"at": now.isoformat(), "error": type(e).__name__}
            if cid in d["sent"] or cid in d["seen"] or author in me:
                continue
            # ALREADY ANSWERED BY THE ACCOUNT ITSELF (14 Oct 2026). Meta's own comment
            # rule replies in public ("Just sent it to you") as it sends its DM. If that
            # rule is working, this comment is taken care of - two DMs to one person is
            # the one mistake this must never make.
            if repliers & me:
                d["seen"][cid] = now.isoformat()
                d["waiting"].pop(cid, None)
                tally["already answered"] += matched(body, kws) is not None
                continue
            if WAIT and now - _ts(when) < WAIT and matched(body, kws):      # FB too since 6 Dec (Meta rule on FB)
                tally["left to Meta's own rule for now"] = tally.get("left to Meta's own rule for now", 0) + 1
                continue                 # not marked seen: a later pass answers it if Meta's rule did not
            d["seen"][cid] = now.isoformat()
            if SINCE and when[:19] < SINCE:
                continue
            pk = (sorted(POST_KWS[post]) if not BRAND else [k for k in kws if k in POST_KWS[post]]) if (platform == "instagram" and post in POST_KWS) else kws
            kw = matched(body, pk, strict=not BRAND) or (flow_test and matched(body, [flow_test]))
            # 27 Dec 2026, Kamay ("There must be so many ... that have not been answered"): a short comment that asks
            # for the link or the gift in its own words ("link please", "send me the ebook") gets DM 1 too
            if not kw and not BRAND and platform == "instagram" and _flow and _flow.link_ask(body):
                kw = "WISH"
            if not kw:
                continue
            tally["keyword comments"] += 1
            if now - _ts(when) > WINDOW:
                tally["outside 7 days"] += 1
                continue
            if sent >= MAX_PER_RUN:
                d["seen"].pop(cid, None)          # next run picks it up
                d["waiting"].setdefault(cid, {"since": when, "post": post, "user": _who(author), "kw": kw})
                continue
            rec = {"platform": platform, "post": post, "keyword": kw,
                   "comment_at": when, "sent_at": now.isoformat(), **({"user": _who(author)} if author else {})}
            # ONE PERSON, ONE DM FLOW (23 Dec 2026, Muse's audit): someone who already got it in the last
            # 7 days gets a public "it's already in your DMs", not a second DM.
            dup = (not BRAND and author and any(
                r.get("user") == _who(author) and r.get("platform") == platform and not str(r.get("message", "")).startswith("skipped")
                and r.get("sent_at", "") >= (now - timedelta(days=7)).isoformat() for r in d["sent"].values()))
            # ANSWERED BY META'S OWN RULE (29 Dec 2026, Muse's proof): with "KT keyword - links by DM" on for
            # Instagram, Meta DMs and replies in public a few seconds BEFORE this bot. The bot rightly sent no
            # second DM, but it still added "It's already in your DMs - tap the button": two public replies,
            # and Meta's DM has no button. When someone else (Meta's rule, or Muse by hand) already wrote to
            # them, the bot now stays silent: no DM, no public reply. One system answers each comment.
            other = False
            if not dup and not BRAND and platform == "instagram" and already_messaged(page, tok, FROM.get(cid), now):
                dup = other = True
            if dry:
                print(f"would {'skip (already messaged)' if dup else 'DM'} {platform} comment {cid} ({kw}, {when[:16]})")
                continue

            try:
                if dup:
                    rec["message"] = ("skipped: already answered by Meta's rule or by hand" if other
                                      else "skipped: already sent to this person")
                elif (flow_state is not None and platform == "instagram"
                        and (fc.get("mode") == "live" or kw == flow_test)):
                    try:
                        rec["message"] = _flow.first_dm(page, tok, cid, flow_state, test=(kw == fc.get("test_keyword", "").upper()))
                        rec["flow"] = True
                    except Exception as fe:
                        rec["flow_error"] = _safe(fe)
                        rec["message"] = private_reply(page, tok, cid, text)
                else:
                    rec["message"] = private_reply(page, tok, cid, text)
                d["sent"][cid] = rec
                d["waiting"].pop(cid, None)
                sent += 1
                if not dry:
                    save(d)      # 26 Dec 2026: written after every send, so a pass cut by its timeout never loses one
                # THE PUBLIC REPLY, like Meta's own rule did (14 Oct 2026, Kamay: "before it
                # replied to the comment"). It tells the viewer to check their messages -
                # a DM from a page they don't follow lands in Requests - and other viewers
                # see that commenting works. Never fatal: the DM is what matters.
                # FACEBOOK TOO (6 Dec 2026, Kamay: "should it comment back to who ever comments a key
                # word?"). On Facebook the answer is a comment under theirs (/{id}/comments), and the DM
                # lands in Messenger's Message requests, so the reply says where to look.
                fb = platform == "facebook"
                # 30 Dec 2026: on Facebook dm/fb_reply.py writes the public answer (name + steps to find the message)
                if os.environ.get("DM_PUBLIC_REPLY", "on") != "off" and not other and not (
                        fb and os.path.exists(os.path.join(os.path.dirname(STATE), "fb_reply_config.json"))):
                    try:
                        r = requests.post(f"{G}/{cid}/{'comments' if fb else 'replies'}", timeout=T, params={
                            "message": (os.environ.get("DM_PUBLIC_TEXT_FB") or "Just sent it to you - check your Messenger (Message requests) \U0001F4E9")
                            if fb else ((f"@{author} It's already in your DMs 📩 Tap the button inside" if dup and author else None)
                                        or (rec.get("flow") and _flow.public_reply(cid, author)) or os.environ.get("DM_PUBLIC_TEXT")
                                        or "Just sent it to you - check your messages \U0001F4E9"),
                            "access_token": tok})
                        rec["public_reply"] = "ok" if r.ok and "id" in (r.json() or {}) else (r.json() or {}).get("error", {}).get("message", "")[:120]
                    except Exception as e:
                        rec["public_reply"] = f"error: {type(e).__name__}"
            except Exception as e:
                d["errors"] = [x for x in d["errors"] if x.get("error") != str(e) or x.get("platform") != platform]
                d["errors"].append({"at": now.isoformat(), "platform": platform,
                                    "comment": cid, "error": _safe(e)})
                # THE KEY CANNOT SEND AT ALL (2 Nov 2026: Awakened Rise's key had no
                # instagram_manage_messages). That is not this viewer's failure: spending
                # their 3 tries would drop them before the key is fixed. Leave every keyword
                # comment unanswered-and-unseen, so the first pass with the right key sends.
                # META SAYS "TOO MANY, SLOW DOWN" (15 Nov 2026). On a viral post the hourly ceiling
                # for these messages can be reached. That is not this viewer's failure either: the
                # pass stops, every waiting comment stays unanswered-and-unseen, and the next pass
                # (15 s later) carries on. Nobody is dropped for asking at a busy moment.
                _es = str(e).lower()
                # META'S RULE GOT THERE FIRST (6 Dec 2026). Meta takes ONE private reply per comment: when its
                # built-in rule already sent the link, ours is refused. That comment is answered - mark it
                # handled, no retry, no public reply of ours on top.
                if "already" in _es and ("repl" in _es or "sent" in _es):
                    d["seen"][cid] = now.isoformat()
                    d["waiting"].pop(cid, None)
                    tally["already answered"] += 1
                    continue
                if any(k in _es for k in ("rate limit", "too many", "limit reached", "(#4)", "(#17)", "(#32)", "(#613)",
                                          "80002", "80006", "reduce the amount")):
                    d["seen"].pop(cid, None)
                    d["waiting"].setdefault(cid, {"since": when, "post": post, "user": _who(author), "kw": kw})
                    d.setdefault("limit_hits", []).append({"at": now.isoformat(), "error": _safe(e)[:160]})
                    d["limit_hits"] = d["limit_hits"][-50:]
                    tally["waiting for Meta's limit"] = tally.get("waiting for Meta's limit", 0) + 1
                    blocked = True
                    print(f"{platform}: Meta's sending limit reached - waiting ({e})")
                    continue
                # ONE COMMENTER MUST NOT BLOCK FACEBOOK FOR EVERYONE (6 Dec 2026). When <BRAND>_FB_DM=on
                # (set only once the Page key is proven to carry pages_messaging), a permission error on
                # Facebook is about THIS commenter (a Page commenting as itself, a profile that refuses
                # messages) and would stop every pass at the same comment forever. Three strikes, then it
                # is dropped like any failed send. Without the 'on', a missing key still waits for everyone.
                _perm = "permission" in str(e).lower() or "(#230)" in str(e) or "(#10)" in str(e)
                if (_perm and platform == "facebook"
                        and os.environ.get((BRAND.rstrip('_') or 'KT') + '_FB_DM', '').lower() == 'on'):
                    pt = d.setdefault("perm_tries", {})
                    pt[cid] = pt.get(cid, 0) + 1
                    if pt[cid] >= 3:
                        _perm = False
                if _perm:
                    d["seen"].pop(cid, None)
                    tally["waiting for permission"] += 1
                    blocked = True
                    print(f"{platform}: the key cannot send DMs - {e}")
                    continue
                tally["failed"] += 1
                # A FAILED SEND IS NOT A HANDLED COMMENT (14 Oct 2026). It stayed "seen",
                # so when the missing permission was granted, the viewer who asked
                # (a real "Money" comment) was never answered. Retry on later runs,
                # at most 3 times, inside Meta's 7-day window.
                tries = d.setdefault("tries", {})
                tries[cid] = tries.get(cid, 0) + 1
                if tries[cid] < 3:
                    d["seen"].pop(cid, None)
                elif not BRAND and platform == "instagram" and author:
                    # BLOCKED DM (23 Dec 2026, Muse's audit): Instagram would not let us message them.
                    # Never count it as sent; ask them in public to DM the word (dm/flow.py answers it).
                    try:
                        requests.post(f"{G}/{cid}/replies", timeout=T, params={"access_token": tok, "message":
                            f"@{author} Instagram won't let me message you yet 🙏 Send me a DM with the word {kw} and I'll send it right away"})
                        d.setdefault("blocked_asked", {})[cid] = now.isoformat()
                    except Exception:
                        pass
    if WITHHELD:
        w = d.setdefault("withheld", {})
        for mid, v in WITHHELD.items():
            if v:
                if w.get(mid, {}).get("hidden") != v["hidden"]:
                    print(f"instagram: {v['hidden']} comment(s) counted but NOT handed to us on {v['link'] or mid}")
                w[mid] = dict(v, noticed=w.get(mid, {}).get("noticed") or now.isoformat()[:16])
            else:
                w.pop(mid, None)
    if not dry:
        save(d)
        if flow_state is not None:
            _flow.save(flow_state)
            # taps are also answered on the ordinary pass (every ~2.5 min), so a running heartbeat
            # that started before flow_pass existed still answers them
            # FAST (every 5 s) looks only while someone got an offer in the last 10 minutes: a tap is
            # answered in seconds, and no extra calls are made when nobody is waiting.
            # 26 Dec 2026, Kamay "It must be instant everything": a DM 1 from hours ago can be tapped any
            # time (fertilizer199441 tapped 8 h later), so the fast look reads taps on every pass
            if True:
                try:
                    _flow.run()
                except Exception as fe:
                    print(f"button flow failed - {_safe(fe)}")
    print(f"comment -> DM{' (' + BRAND.strip('_') + ')' if BRAND else ''}: {sent} sent this run, {len(d['sent'])} total | "
          + ", ".join(f"{k} {v}" for k, v in tally.items()))
    return 0


if __name__ == "__main__":
    # THE INSTANT LOOP (26 Dec 2026, Kamay: "It must be instant everything"). The fast look used to run once
    # per heartbeat step, and every step also waited 5 s and saved to GitHub (3-6 s), so a tap or a keyword
    # waited 12-15 s. Now one fast run keeps looking every DM_LOOP_EVERY seconds for DM_LOOP seconds (comments
    # and taps), saving to disk each time; the heartbeat saves to GitHub once at the end.
    _dry = "--dry" in sys.argv
    if FAST and not _dry and float(os.environ.get("DM_LOOP", "25")) > 0:
        import time
        _end = time.time() + float(os.environ.get("DM_LOOP", "25"))
        _rc = run()
        while time.time() < _end:
            time.sleep(float(os.environ.get("DM_LOOP_EVERY", "2.5")))
            try:
                _rc = run()
            except Exception as _e:
                print(f"fast loop: {_safe(_e)}")
        sys.exit(_rc)
    sys.exit(run(dry=_dry))
