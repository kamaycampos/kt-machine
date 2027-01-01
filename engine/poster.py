#!/usr/bin/env python3
"""Platform adapters. An adapter returns "posted" only if the platform said so
AND the post was found on the account afterwards.

THE RULE: never report success without confirmation. Kamay has already lost
twelve days to seven TikTok posts that a dashboard called Published while they
sat unpublished in an inbox. A wrong "posted" is worse than a loud failure.

24 AUG: the service said `instagram: posted` and nothing was on the account.
The cause was believing the API's 200. Instagram returns a media id from
/media_publish before the Reel is necessarily on the profile, so a 200 is not
evidence. Every adapter now ENDS by asking the platform for the public link and
only then says posted. If the link cannot be found, it says so in those words.

  YouTube    resumable upload -> public immediately. madeForKids MUST be sent
             false or YouTube accepts the request and quietly does not publish.
             Verified by re-reading the video's uploadStatus + privacyStatus.
  Instagram  container -> poll -> publish -> READ BACK the permalink.
  Facebook   Reels API (3-phase). Falls back to a feed video if Reels refuses.
             Needs pages_manage_posts; without it Facebook says (#100).
  TikTok     /inbox/ ONLY. Lands in the creator's drafts, he taps post in the app.
             NEVER /post/publish/video/ (direct post) unaudited: it succeeds and
             publishes SELF_ONLY - permanently private - whatever privacy is sent.

Every adapter returns either "some status string" or ("posted", "<public url>").
"""
import calendar
import json
import math
import os
import re
import sys
import time

import requests

T = 120
# STORIES ONLY FOR WINNERS (17 Dec 2026, Kamay: "Yes, switch it"). Ten auto clips a day in his stories
# taught people to tap past them, so the one story with the free-call link got skipped too. A reel no
# longer goes to stories when it posts; measure.py shares it once it passes 2,000 Instagram views.
# KT_STORIES=1 brings back the old story-on-every-post.
STORIES_ON = os.environ.get("KT_STORIES", "0") == "1"
CHUNK = 60 * 1024 * 1024          # TikTok caps a chunk at 64MB


# Which brand prefixes may fall back to the UNPREFIXED credentials. Everything
# that was live on 30 Aug 2026 - KT_* and MINDSET_SHIFT - was built before
# prefixes existed and reads the bare IG_ACCESS_TOKEN, so those two keep the
# fallback and nothing about Kamay's accounts changes. Any other prefix must
# bring its own variables.
FALLBACK_BRANDS = {p.strip().upper() for p in os.environ.get(
    "KT_FALLBACK_BRANDS", "KT,MINDSET").split(",") if p.strip()}


def cred_prefix(brand):
    """The part of a brand folder that selects its credentials. AR_MIND -> AR."""
    return (brand or "").split("_")[0].upper()


def account_key(brand):
    """WHICH ACCOUNT this brand actually posts to.

    3 Sept 2026: three slots were double-booked - KT_LIES and MINDSET_SHIFT both
    scheduled at 13:30 on the same day, on the SAME Instagram account. The
    planner reserved slots per folder PREFIX, and MINDSET is a different prefix
    from KT. But MINDSET_SHIFT has no MINDSET_IG_* variables, so _cfg falls back
    to the unprefixed ones - the same account KT posts to.

    A slot belongs to an ACCOUNT, not to a folder name. Two brands that resolve
    to the same credentials share one grid; two that resolve to different ones do
    not. This asks the credentials, so a fallback can never split a grid in two.
    """
    (ig,), _ = _cfg("IG_USER_ID", brand=cred_prefix(brand))
    return ig or cred_prefix(brand)


def _cfg(*keys, brand=""):
    """Credentials for one brand. A brand may NOT borrow another brand's.

    MULTI-BRAND, 27 Aug 2026. Yaren wants her own accounts running on this same
    machine. Every adapter already receives the clip, and every clip's file is
    "BRAND/name.mp4", so the brand is already in hand at every call site - the
    only thing missing was letting the credentials vary with it.

    A brand's prefix is the part of its folder before the first underscore, so
    AR_MIND and AR_MONEY both read AR_IG_ACCESS_TOKEN.

    30 AUG: THE UNCONDITIONAL FALLBACK WAS A CROSS-POST WAITING FOR A SLOT.
    AR_YT_* and AR_TT_* were set; AR_IG_* and AR_FB_* were not. So an AR_MIND
    clip would not have failed - it would have read Kamay's IG_ACCESS_TOKEN and
    published Yaren's spiritual clip to Kevin's Instagram and Facebook, and the
    board would have said "posted" with a real permalink to prove it. Nothing
    about that is visible in a log.

    So the fallback is now a whitelist. Only FALLBACK_BRANDS may read the bare
    variables. Any other brand missing its own is refused BY NAME, so the board
    says "not configured: AR_IG_USER_ID" instead of quietly posting elsewhere.
    """
    prefix = cred_prefix(brand)
    may_fall_back = not prefix or prefix in FALLBACK_BRANDS
    vals, missing = [], []
    for k in keys:
        v = os.environ.get(prefix + "_" + k, "") if prefix else ""
        if not v and may_fall_back:
            v = os.environ.get(k, "")
        vals.append(v)
        if not v:
            missing.append(k if may_fall_back else prefix + "_" + k)
    return vals, missing


def fb_post_cfg(brand):
    """The Page a brand's reels are POSTED to. Usually FB_PAGE_ID, but not always.

    29 Oct 2026. Kamay's old Page (Kevin Trudeau Wisdom) was restricted, so he made a new
    one ("What do you want?") and posted to it by hand. FB_ACCESS_TOKEN must stay the OLD
    Page's token: the DM bot reads Instagram comments with it (it carries
    instagram_manage_comments for @kevin_trudeau_student). So the new Page gets its own
    pair, FB_POST_PAGE_ID + FB_POST_ACCESS_TOKEN, used only for posting and its stats.
    Not set -> the usual pair, exactly as before.
    """
    vals, missing = _cfg("FB_POST_PAGE_ID", "FB_POST_ACCESS_TOKEN", brand=brand)
    if not missing:
        return vals, missing
    return _cfg("FB_PAGE_ID", "FB_ACCESS_TOKEN", brand=brand)


def collides_with_default(brand, *identity_keys):
    """Refuse when a fenced brand resolves to the DEFAULT brand's own account.

    31 Aug 2026, Yaren: "make sure these clips are not posting to kamays
    instagram or facebook."

    The FALLBACK_BRANDS whitelist already stops the silent case - a brand with
    no credentials of its own is refused by name rather than borrowing the bare
    ones. But it cannot see a brand that HAS credentials which happen to be
    somebody else's. One mistyped id, or one run of kt_fbtoken.py without
    --brand while her token is in hand, and AR_IG_USER_ID would hold Kamay's
    account. The fence would pass it: the variable is set, so nothing looks
    wrong, and her spiritual clips would publish to his feed reporting success
    with a real permalink.

    So the identity is compared as well as the presence. If a fenced brand's
    account id equals the unprefixed one, that is not a configuration, it is a
    mistake, and it fails closed and says which variable to fix.
    """
    prefix = cred_prefix(brand)
    if not prefix or prefix in FALLBACK_BRANDS:
        return None
    for k in identity_keys:
        mine = os.environ.get(prefix + "_" + k, "")
        bare = os.environ.get(k, "")
        if mine and bare and mine == bare:
            return (f"REFUSED: {prefix}_{k} is the same account as the default "
                    f"{k}. A {prefix}_ clip must never post to another brand's "
                    f"account - fix {prefix}_{k}.")
    return None


def brand_of(clip):
    return ((clip or {}).get("file") or "").split("/")[0]


def _j(r):
    try:
        return r.json()
    except Exception:
        return {"_raw": r.text[:300]}


def body_lines(caption):
    """The caption minus the CTA line and the hashtag block.

    The CTA is deliberately identical on every clip (it is the offer), so it is
    useless as a title and, repeated across every upload, looks like spam to
    YouTube. What is left is the actual hook.
    """
    out = []
    for l in (caption or "").split("\n"):
        l = l.strip()
        if not l or l.startswith("#") or l.lower().startswith("comment "):
            continue
        # A LINE WITH A LINK IS NEVER THE HOOK. 10 Sept 2026: two of Yaren's
        # YouTube videos were TITLED with the affiliate URL -
        # "If this one hit you, they're here: https://freeyourwish..." - because
        # this only dropped lines STARTING with "Comment". A CTA phrased any
        # other way survived, and when the real first line was too short for the
        # title window, the link became the title. A bare affiliate URL as a
        # YouTube title reads as spam to the algorithm and to a human.
        if "http://" in l or "https://" in l or "www." in l:
            continue
        # NOR A STOCK QUESTION. Every non-Instagram AR post now ends on the same
        # closing line, and without this it became the YouTube title on all of
        # them - identical titles across a channel read as spam.
        if l in ASK_LINES:
            continue
        out.append(l)
    return out


# THE COMMENT KEYWORD ROTATES. Daniel, 4 Sept 2026, via Kamay: each post should
# ask for a DIFFERENT word, cycling and eventually returning to the first, "so it
# gives people the sensation that its something different, a different
# experience."
#
# He is right about the mechanism and it is free. A follower who sees "Comment
# WISH" under five reels in a row is reading an ad they have already read. The
# same follower seeing WISH, then MONEY, then BRAIN is being asked something new
# each time, and a new ask is a new decision instead of a habit to scroll past.
#
# THREE, NOT TEN, AND THE REASON IS MECHANICAL. Meta caps a comment rule at 5
# keywords, and its matching appears to be case-sensitive, so each word costs
# three entries (WISH / Wish / wish). Three words = nine entries = two rules.
# Ten words would be seven rules to maintain by hand, and every keyword that is
# not set up in Meta is a person who comments and gets nothing back.
#
# Assigned in POSTING ORDER by plan(), not by hash: consecutive posts must
# differ, which a hash cannot promise. Frozen onto the clip when it is
# scheduled, so the caption Meta sees never disagrees with the rule that catches
# it.
def keywords_for(brand=""):
    """The keyword rotation for ONE brand.

    Per brand because the words have to match that brand's OWN Meta automation
    rules. Kamay's are WISH/KT/FREE/YES; Yaren's account has never heard of KT
    and a caption asking her followers to comment it would send them nowhere.
    Set AR_CTA_KEYWORDS to give her her own.
    """
    prefix = cred_prefix(brand)
    if (not prefix or prefix in FALLBACK_BRANDS) and kt_ask_words():
        return kt_ask_words()                   # 23 Dec 2026: Kamay's account asks the safe words
    raw = (os.environ.get(prefix + "_CTA_KEYWORDS", "") if prefix else "")
    if not raw:
        # FAIL CLOSED, 9 Sept 2026. This used to fall back to KT_CTA_KEYWORDS
        # for ANY brand, which is how "Comment WISH" - Kamay's word, answered
        # only by Kamay's automation on Kamay's account - ended up on Yaren's
        # live Instagram posts. A fenced brand with no keywords of its own has
        # NO keyword, exactly as it has no offer URL; the caption then simply
        # carries no comment ask. Borrowing another account's keyword is worse
        # than asking for nothing, because it looks like it works.
        if prefix and prefix not in FALLBACK_BRANDS:
            return []
        raw = os.environ.get("KT_CTA_KEYWORDS") or "WISH,KT,FREE,YES"   # empty secret = default
    return [k.strip().upper() for k in raw.split(",") if k.strip()]


def kt_ask_words():
    """23 Dec 2026, Kamay: the words KT captions ask for live in state/kt_keywords.json ("ask"),
    normal words Instagram won't restrict (MONEY out). The bot still answers the old ones."""
    try:
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "state", "kt_keywords.json")) as f:
            d = json.load(f)
        # MONEY ONLY TO DEC 31 (25 Dec 2026, Kamay): "ask" runs to "ask_until" (New York date), then "ask_after"
        words = d.get("ask", [])
        if d.get("ask_until") and d.get("ask_after"):
            import datetime
            try:
                from zoneinfo import ZoneInfo
                today = datetime.datetime.now(ZoneInfo("America/New_York")).date().isoformat()
            except Exception:
                today = datetime.date.today().isoformat()
            if today > d["ask_until"]:
                words = d["ask_after"]
        words = [k.strip().upper() for k in words if k.strip()]
        # ONLY PROVEN WORDS IN A CAPTION (28 Dec 2026, Kamay via Muse: "No new keyword goes live unproven again").
        # A word goes in a caption only after the bot has answered at least one real comment for it (an Instagram
        # message id in state/dms.json); the other words stay a silent backup the bot still answers. WISH always.
        try:
            with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "state", "dms.json")) as f:
                sent = json.load(f).get("sent", {})
            proven = {str(v.get("keyword", "")).upper() for v in sent.values()
                      if str(v.get("message", "")).startswith("aWdf") and v.get("platform") == "instagram"}
            words = [w for w in words if w in proven or w == "WISH"] or ["WISH"]
        except (OSError, ValueError):
            words = [w for w in words if w == "WISH"] or ["WISH"]
        return words
    except (OSError, ValueError):
        return []


KEYWORDS = kt_ask_words() or [k.strip().upper() for k in (os.environ.get(
    "KT_CTA_KEYWORDS") or "WISH,KT,FREE,YES").split(",") if k.strip()]


# The offer link. Per brand, via _cfg, so AR_OFFER_URL is Yaren's and a brand
# with none gets NO link rather than somebody else's - kt_captions once appended
# Kevin's CTA to her folder and that must not happen through this door.
# THE ASK, IN HER OWN VOICE, ROTATED. Yaren, 9 Sept 2026: "i want to say
# different phrases each post ... when its different it feels less robotic."
#
# One line per variant, picked from a hash of the caption body so a given clip
# always gets the same wording (a re-post must not change the ask) while
# consecutive clips get different ones.
#
# EVERY VARIANT PROMISES EXACTLY WHAT ARRIVES: Kevin's free audios. She floated
# "Kevin's $500 worth seminar for free" - what the automation actually sends is
# the audio set, and a promise bigger than the delivery is the fastest way to
# lose the trust she is building. The wording changes; the offer does not.
AR_ASK_COMMENT = [
    "Comment {kw} and I\u2019ll send you Kevin\u2019s free audios.",
    "If this one hit you, comment {kw} \u2014 I\u2019ll send you his free audios.",
    "Comment {kw} and Kevin\u2019s free audios are in your messages.",
    "Want the audios Kevin gives away? Comment {kw}.",
    "Feel that? Comment {kw} and I\u2019ll send them over.",
    "Comment {kw} \u2014 free audios, no catch, straight to your inbox.",
]
# Offered only when the brand HAS something in its Instagram bio.
AR_ASK_BIO = [
    "Comment {kw}, or tap the link in my bio \u2014 same audios either way.",
    "The audios are in my bio, or comment {kw} and I\u2019ll send them.",
]
AR_ASK_LINK = [
    "Kevin\u2019s free audios, no catch: {url}",
    "The audios are free. Here: {url}",
    "If this one hit you, they\u2019re here: {url}",
    "Free audios from Kevin: {url}",
]


def ar_ask(body_text, kw, url, platform, variant=None):
    """One of the rotating asks.

    `variant` is frozen onto the clip by plan() IN POSTING ORDER, for the same
    reason the keyword is: consecutive posts must differ. A hash of the caption
    gave three identical asks out of five clips - the exact failure the keyword
    rotation comment already warned about. The hash is only the fallback for a
    clip planned before this field existed.
    """
    import hashlib
    h = (int(variant) if variant is not None
         else int(hashlib.sha256((body_text or "").encode()).hexdigest()[:8], 16))
    # INSTAGRAM ONLY FOR THE COMMENT. Yaren, 9 Sept 2026: "comment thing is only
    # for instagram." Her automation is CreatorFlow, which watches Instagram
    # comments - nothing is listening on TikTok, Facebook or YouTube, so asking
    # for a comment there is asking for something that cannot be answered.
    # Everywhere else gets her link.
    # NO AFFILIATE LINK IN ANY POST. 10 Sept 2026, Yaren, after finding her
    # ref link in a YouTube TITLE: "do not do that in any posts that will get us
    # banned. i only put it in the bio or send people messages that is the only
    # way for now."
    #
    # So for AR_* the link NEVER appears in caption, description or title on any
    # platform. It lives in two places only: her bio, and the DM her CreatorFlow
    # automation sends to someone who comments. Instagram keeps the comment ask
    # because that is what feeds the automation; every other platform ends on a
    # question, which earns comments without putting a link anywhere.
    #
    # AR_ASK_LINK is deliberately no longer reachable. Do not wire it back in.
    #
    # FACEBOOK ASKS TOO, SINCE 7 NOV 2026. Yaren: "in none of the videos on facebook it
    # says comment RISE ... how are people supposed to receive my link". The 9 Sept rule
    # above was true then (CreatorFlow watched Instagram only). Since 3 Nov her own bot
    # (dm/dm_reply.py, DM_BRAND=AR_) reads her Facebook reel comments and DMs the link
    # through Messenger - it had already answered 3 people who wrote YES unprompted.
    # Comment-only on Facebook ("link in my bio" means nothing on a Page), and the
    # wording is shifted one step from Instagram's so the same clip never carries the
    # same caption on both - the duplicate-caption pattern that gets accounts flagged.
    if platform == "facebook":
        if not kw:
            return ASK_LINES[1]
        return AR_ASK_COMMENT[(h + 1) % len(AR_ASK_COMMENT)].format(kw=kw)
    if platform != "instagram":
        return ASK_LINES[1]
    if platform == "instagram":
        if not kw:
            return ""      # no keyword configured -> no ask at all
        # HER BIO NOW HAS A LINK, 9 Sept 2026. Until today it did not, and
        # pointing her followers at an empty profile was worse than saying
        # nothing - so every ask here was comment-only. She has since put the
        # audios link in the Instagram bio, so a third of the asks offer the
        # tap as well: some people will never comment but will happily tap.
        pool = AR_ASK_COMMENT + (AR_ASK_BIO if url else [])
        return pool[h % len(pool)].format(kw=kw)
    if url:
        pool = AR_ASK_LINK
        return pool[h % len(pool)].format(url=url)
    # No link configured is a configuration error for this brand, not a reason
    # to fall back to somebody else's offer. Say nothing rather than mislead.
    return ""


# WHICH KEYWORD FITS WHICH CLIP (14 Oct 2026). The comment word is the viewer's way of
# saying "I want more of THIS" - so it should name what the clip was about. Words not
# in the account's live list (KT_CTA_KEYWORDS, which Meta and dm_reply listen for) are
# never chosen; the rotation is the fallback when nothing matches.
KEYWORD_THEMES = {
    # 26 Dec 2026, Kamay: many words, each fitting the clip. MONEY stays here only so old clips can be read;
    # it is never in the caption list (state/kt_keywords.json), Instagram hides comments that say it.
    "MONEY": r"money|income|rich|wealth|million|billion|\$|invest|broke|business|salary|debt|price|profit",
    "WISH": r"wish|manifest|universe|desire|attract|write (it|them) down|70 ?x ?7|command",
    "GOLD": r"money|income|rich|wealth|million|billion|\$|invest|broke|business|salary|debt|price|profit|gold|cash|credit",
    "DREAM": r"dream|vision|imagine|someday|life you want|picture",
    "BRAIN": r"brain|frequency|wave|imprint|program|neuro",
    "SECRET": r"secret|hidden|nobody tells|they don.t|insider|truth|lie|know",
    "MIND": r"mind|subconscious|think|thought|belief|believe|mental|attitude",
    "SUCCESS": r"success|successful|win|winner|achieve|champion|best|top",
    "FREEDOM": r"freedom|free|retire|escape|job|boss|own time|independen",
    "POWER": r"power|strong|control|energy|force|confiden|courage",
    "GOAL": r"goal|target|plan|focus|chief aim|definite|habit",
}


def keyword_for_clip(clip, allowed, previous=None):
    """The allowed keyword whose theme the clip's hook and caption speak about most.

    `previous` is the word of the post before (a string) or the words used so far in posting order (a list,
    26 Dec 2026, Kamay: "many as many as we can ... strategically"): a word used in the last 3 posts is not
    picked again when another fits, and with nothing on theme the least-used word comes next, so the whole
    list gets turns instead of the first word every time."""
    text = " ".join([str(clip.get("hook") or ""), str(clip.get("caption") or "")]).lower()
    allowed = [k.upper() for k in allowed]
    used = [p.upper() for p in ([previous] if isinstance(previous, str) else (previous or [])) if p]
    recent = set(used[-3:]) if len(allowed) > 3 else set(used[-1:])
    score = {k: len(re.findall(KEYWORD_THEMES[k], text)) for k in allowed if k in KEYWORD_THEMES}
    ranked = sorted(allowed, key=lambda k: (-score.get(k, 0), used.count(k)))
    for k in ranked:
        if k not in recent and score.get(k, 0) > 0:
            return k
    fresh = [k for k in allowed if k not in recent] or allowed
    return min(fresh, key=lambda k: (used.count(k), allowed.index(k)))


# Questions that end a post instead of selling it. Deliberately about THEM and
# about the clip they just watched, never about us.
ASK_LINES = [
    "What did you take from this one?",
    "What did you take from this one? Tell me below.",
]


# 28 Sept 2026, KAMAY CHANGED THE DESTINATION AND THE MACHINE HAD TO FOLLOW.
# Until today every YouTube description and Facebook post pointed at one product
# page - the free Your Wish audios. His bio now points at links.fans/wealthfrequency,
# which carries ALL of it: the free audios and ebook, the $40 hardcover, The Success
# System That Never Fails, The Herpes Cure ebook, the supplements. One link, every
# offer, and it is the page he controls, so what sells can change without touching
# this machine. 146 clips have gone out carrying no link at all; this is the first
# one that earns.
DEFAULT_OFFER = "https://links.fans/wealthfrequency"


# MORE DOORS THAN ONE (9 Nov 2026). Kamay: push Kevin's YouTube page (30-day cookie: credit
# on anything bought from his YouTube), the free Herpes Cure ebook and Nuggets of Gold.
# Lines and links live in state/extra_links.json; only where a link clicks.
_EXTRA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "state", "extra_links.json")


def _bio_has_link():
    try:
        return bool((json.load(open(_EXTRA)).get("instagram") or {}).get("bio_has_link", True))
    except (OSError, ValueError):
        return True


def extra_link_lines(platform, seed="", lead=False):
    try:
        d = json.load(open(_EXTRA))
    except (OSError, ValueError):
        return []
    cfg, links = d.get(platform) or {}, d.get("links") or {}
    if lead:
        # "first": the line that goes ABOVE the product ask (10 Nov 2026, Kamay: WB pushes the
        # free herpes ebook first, supplements second)
        return [l.format(**links) for l in cfg.get("first", [])]
    out = [l.format(**links) for l in cfg.get("always", [])]
    # DATED LINES (10 Nov 2026, Kamay): a line that only runs inside its window - the free
    # call from 14 days before it (Dustin: share it 1-2 weeks out, for urgency), GIN's
    # "dues go up in January" until 31 Dec. No "until" = parked, never shown.
    import datetime
    try:
        from zoneinfo import ZoneInfo
        today = datetime.datetime.now(ZoneInfo("America/Chicago")).date().isoformat()
    except Exception:
        today = datetime.date.today().isoformat()
    for item in d.get("dated") or []:
        if (platform in item.get("platforms", []) and item.get("until")
                and (item.get("from") or "") <= today <= item["until"]):
            out.insert(0, item["line"].format(**links, **item))
    rot = cfg.get("rotate") or []
    if rot:
        out.append(rot[sum(map(ord, seed or "")) % len(rot)].format(**links))
    return out


def free_call_link():
    """Kevin's free call link while its dated window is open, else "" (22 Dec 2026, Kamay:
    "Start 1 now" - every KT place points at the free call until Dec 31; it comes down after
    January 1, so everything goes back to normal by itself). Window = state/extra_links.json
    dated "free_call_success" (from/until, New York date)."""
    import datetime
    try:
        d = json.load(open(_EXTRA))
        from zoneinfo import ZoneInfo
        today = datetime.datetime.now(ZoneInfo("America/Chicago")).date().isoformat()
    except Exception:
        return ""
    for item in d.get("dated") or []:
        if (item.get("name") == "free_call_success" and item.get("until")
                and (item.get("from") or "") <= today <= item["until"]):
            return (d.get("links") or {}).get("freecall_success", "")
    return ""


def kt_offer_line(kw, platform="instagram"):
    """THE KT ASK ALWAYS NAMES THE GIFT (31 Dec 2026, Kamay via Muse: the 5:09 AM MIND reel said only "Comment
    MIND to get access" - 1,162 plays, 0 comments; "EVERY caption CTA must name exactly what they get and the
    deadline while it lasts. No vague 'get access' CTAs"). One line for every KT ask, offer and question posts
    alike. Never names Kevin (the Sep 25 public-figure takedown)."""
    if free_call_link():
        return (f"Comment {kw} and I\u2019ll send you the free recorded call plus the Your Wish Is Your Command full "
                f"audio and ebook. The recording comes down after Dec 31.")
    # after the recording comes down: his own wording (31 Dec 2026)
    bio = " Or tap the link in my bio \u2b50" if platform == "instagram" and _bio_has_link() else ""
    return f"Comment {kw} and I\u2019ll DM you Your Wish Is Your Command, the full audio and ebook, free \U0001F3A7{bio}"


def _is_kt(brand):
    """Kevin's own account (not WB, not Yaren's AR)."""
    return cred_prefix(brand) in FALLBACK_BRANDS or not brand


def _fb_off(brand):
    """True when this brand's Facebook is switched off (<ACCOUNT>_PLATFORMS_OFF holds 'facebook')."""
    acct = cred_prefix(brand)
    acct = "KT" if acct in FALLBACK_BRANDS or not acct else acct
    return "facebook" in {p.strip() for p in os.environ.get(acct + "_PLATFORMS_OFF", "").split(",")}


def _fb_no_dm(brand):
    """True when this brand's Facebook posts but nothing can answer a comment there by DM.

    5 Dec 2026: KT's Facebook goes automatic on the Page "What do you want?", but its Page key
    has no pages_messaging / pages_read_user_content (debug_token, kt-fb-probe), so a "Comment X"
    on Facebook would be a dead ask. <ACCOUNT>_FB_DM=off -> Instagram keeps every keyword ask and
    Facebook closes on the question, exactly as when Facebook is off. Delete the variable once
    the key carries those permissions."""
    acct = cred_prefix(brand)
    acct = "KT" if acct in FALLBACK_BRANDS or not acct else acct
    return _fb_off(brand) or os.environ.get(acct + "_FB_DM", "").lower() == "off"


def caption_for(platform, caption, brand="", keyword="", ask="", variant=None):
    """The caption rewritten for ONE platform's link rules.

    3 SEPT 2026, KAMAY'S CATCH AND IT IS A REAL ONE. One caption was sent to all
    four platforms, and each has different rules:

      Instagram  links in captions are not clickable -> comment + "link in bio"
      TikTok     no link at all under 1,000 followers -> comment is the ONLY option
      YouTube    the link works in the description -> put the actual link
      Facebook   the link works in the caption -> put the actual link

    We were making people on YouTube and Facebook comment for no reason, on two
    platforms where they could simply have clicked. The comment CTA is not a
    style, it is a workaround for a restriction - and it was being applied to
    platforms that do not have the restriction.

    Instagram keeps the comment CTA on purpose: it feeds the Meta keyword
    automation, so the comment is worth something there.
    """
    cap = (caption or "").strip()
    if not cap:
        return cap
    lines = cap.split("\n")
    asks = {a.lower() for a in ASK_LINES}
    body = [l for l in lines
            if not l.strip().lower().startswith("comment ")
            and l.strip().lower() not in asks
            and not l.strip().lower().startswith("get access here:")]
    tags = [l for l in body if l.strip().startswith("#")]
    body = [l for l in body if not l.strip().startswith("#")]
    while body and not body[-1].strip():
        body.pop()

    # TIKTOK GETS THE STORY AND THE HASHTAGS, NOTHING ELSE (12 Dec 2026, VIRALITY.md section 6).
    # Measured on 97 KT TikToks (views at 24 h): in the SAME weeks, posts without "Comment X to get access"
    # got 4-5x more (wk 16 Nov 294 vs 55, wk 23 Nov 331 vs 83); as the ask went from 11% to 100% of posts
    # the weekly median fell 820 -> 64. Nothing answers a TikTok comment (the DM bot is Instagram/Facebook
    # only), the line sat under "more", and 32 Buffer posts drew 1 comment: a reward nobody delivers is
    # what TikTok's engagement-manipulation rule targets. The two biggest KT TikToks (254K, 65K) carried
    # the planner's story + hashtags only - no ask, no follow line. TikTok search also reads this text
    # (their search terms: "charge card vs credit card", "Forbes 400"), so the story stays in full.
    # TIKTOK_ASK=on brings the old ask + follow line back. Yaren's (AR) captions are hers: unchanged.
    if (platform == "tiktok" and cred_prefix(brand) != "AR"
            and os.environ.get("TIKTOK_ASK", "off").lower() != "on"):
        words = [w for l in tags for w in l.split() if w.startswith("#")][:5]
        # THE ROAD TO THE LINK (20 Dec 2026, Kamay "Both"): TikTok brought 23,168 KT views in 30 days and
        # 0 link DMs - a TikTok caption cannot carry a link and nothing answers a TikTok comment. One line
        # after the story sends viewers where the free training IS delivered: a WISH comment on any
        # Instagram reel gets the link from our DM bot. It asks for nothing on TikTok itself (the 12 Dec
        # finding above stays respected). TIKTOK_IG_LINE=off takes it out; money_score.py watches TikTok views.
        ig_line = [] if os.environ.get("TIKTOK_IG_LINE", "on").lower() == "off" else \
            ["", "Kevin Trudeau's free manifesting training: comment WISH under any reel on our Instagram, @kevin_trudeau_student"]
        out = [soften(l) for l in body] + ig_line + ([""] + [" ".join(words)] if words else [])
        return with_disclosure("\n".join(out).strip())

    (url,), missing = _cfg("OFFER_URL", brand=brand)
    if missing:
        # An unfenced brand falls back to the default; a fenced one gets none.
        url = DEFAULT_OFFER if cred_prefix(brand) in FALLBACK_BRANDS or not brand else ""

    # THE KEYWORD MUST BE ONE THE AUTOMATION CAN ANSWER.
    #
    # 8 Sept 2026. A real viewer commented BRAIN on a live reel within minutes
    # of it posting, and nothing replied - because BRAIN was never in the Meta
    # rule. The rotation default was WISH,MONEY,BRAIN when those clips were
    # SCHEDULED; the keyword is frozen onto the clip at scheduling time; and
    # when the list later became WISH,KT,FREE,YES the already-frozen ones kept
    # their old word. Ten posted clips were asking for words nothing listened
    # for. Every comment on them was a lead hitting silence.
    #
    # Changing a rotation list is not enough - the clips carrying the old word
    # have to be caught. A keyword outside the CURRENT list is never printed;
    # it falls back to one that is, so a stale value can cost a caption's
    # wording but never a lead.
    allowed = keywords_for(brand)
    # FACEBOOK KEEPS ITS OWN WORDS (25 Dec 2026): Instagram asks MONEY, but Meta's Facebook rule answers
    # GOLD and DREAM only, so a KT Facebook caption asks one of those ("facebook_ask").
    if platform == "facebook" and _is_kt(brand):
        try:
            _fa = [k.upper() for k in json.load(open(os.path.join(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))), "state", "kt_keywords.json"))).get("facebook_ask", [])]
        except (OSError, ValueError):
            _fa = []
        if _fa:
            allowed = _fa
            if (keyword or "").upper() not in _fa:
                keyword = _fa[(variant if isinstance(variant, int) else 0) % len(_fa)]
    kw = (keyword or "").upper()
    if not allowed:
        kw = ""          # fenced brand, no keywords configured -> no ask
    elif kw not in {k.upper() for k in allowed}:
        kw = allowed[0].upper()

    # NOT EVERY POST SELLS. 4 Sept 2026, from kevins_apprentice - same material,
    # same offer, 4,609 followers to our 119, and reels at 16K/42K/3.9K likes.
    # TWO OF THREE ended on a QUESTION with no link and no keyword at all.
    #
    # A question earns comments, comments earn reach, reach is the audience for
    # the next post. We attached a CTA to 100% of posts and have been asking a
    # stranger to buy before they have any reason to care. See
    # COMPETITOR_KEVINS_APPRENTICE.md.
    #
    # One offer for every two questions, assigned by plan() in posting order.
    if ask == "question":
        cta = ASK_LINES[0] if platform in ("instagram", "tiktok") else ASK_LINES[1]
        # A VALUE CLIP NEVER LEAVES THE OFFER OUT. 16 Sept 2026, Kamay: "what if
        # the value ones get to millions of views for that same reason and nobody
        # comments a key word?" A clip that ends only on a question
        # gives a viral audience no road to the offer. The question stays first
        # (it is what earns saves and shares); one short keyword line follows.
        # Same rules as the offer asks below: Instagram and Facebook TAKE TURNS
        # on the same clip (Kamay, 11 Sept), and Yaren asks on Instagram only,
        # in her own words (Yaren, 9 Sept).
        v = variant if isinstance(variant, int) else 0
        if not kw:
            pass
        elif cred_prefix(brand) == "AR":
            # HER QUESTION POSTS CARRY NO ASK AT ALL (Yaren, 8 Nov 2026): "i only want
            # call to action in the description once every other post for both instagram
            # and facebook, not in every single post as it can trigger the algorithm".
            # The 16 Sept "value clip never leaves the offer out" line was Kamay's and had
            # been adding a keyword ask to her question posts too, so every post asked.
            # plan() alternates offer/question for AR_*; the offer posts carry the ask.
            pass
        elif platform == "tiktok" or (
                platform in ("instagram", "facebook")
                and not (platform == "facebook" and _fb_no_dm(brand))
                and ((platform == "instagram") == (v % 2 == 0)
                     or (platform == "instagram" and _fb_no_dm(brand)))):
            # KT: the ask names the gift (31 Dec 2026); on Instagram it leads the caption (below), so not twice
            if _is_kt(brand) and platform in ("instagram", "facebook"):
                cta = cta if platform == "instagram" else f"{cta}\n\n{kt_offer_line(kw, platform)}"
            else:
                cta = f"{cta}\n\nComment {kw} to get access."
    elif cred_prefix(brand) == "AR":
        cta = ar_ask("\n".join(body), kw, url, platform, variant)
    elif platform in ("instagram", "facebook"):
        # FACEBOOK ASKS FOR THE COMMENT TOO, AND NEVER CARRIES A RAW LINK.
        # 11 Sept 2026, Kamay: "edit the fb descriptions same as IG without a
        # link on it and adding the comment below part." A bare offer link in a
        # Facebook caption reads as spam, and the Meta comment automation is
        # already listening on Messenger - so the comment is worth exactly as
        # much there as it is on Instagram.
        #
        # BUT THE TWO MUST NOT READ IDENTICALLY. His words: "when same clips in
        # IG has comment facebook dosnt, and viseverce." The same clip going out
        # with the same caption on both is also the duplicate-caption pattern
        # that gets accounts flagged. So the ask ALTERNATES: on even variants
        # Instagram carries it and Facebook closes on the question, on odd
        # variants they swap. The variant is frozen per clip at scheduling, so
        # a re-plan never flips a caption that already went out.
        v = variant if isinstance(variant, int) else 0
        mine = (platform == "instagram") == (v % 2 == 0)
        # WHEN FACEBOOK IS OFF, INSTAGRAM NEVER GIVES ITS TURN AWAY (22 Nov 2026). KT's Facebook has
        # been off since 29 Oct (KT_PLATFORMS_OFF), yet on every odd variant Instagram still handed
        # the keyword ask to Facebook: read on Instagram itself, CATALYST (v1) and BELLAGIO (v3)
        # went out as "offer" posts with no "Comment ..." line anywhere. Half of KT's offer posts
        # asked nobody for anything.
        if platform == "instagram" and (_fb_no_dm(brand) or _is_kt(brand)):
            mine = True        # 31 Dec 2026: every KT Instagram caption asks and names the gift (Kamay via Muse)
        if platform == "facebook" and _fb_no_dm(brand):
            mine = False       # no dead "Comment X" where nothing answers (5 Dec 2026)
        if not mine:
            cta = ASK_LINES[0] if platform == "instagram" else ASK_LINES[1]
        else:
            # "TO GET ACCESS", not "free audios". Their exact framing is
            # `Comment "Reality" to get access.` - the thing has to sound like
            # it is worth having. Kamay: "the audios are a privileged, not a
            # free bs". Only point at the bio if there IS something in it, and
            # only on Instagram - "link in my bio" means nothing on a Facebook
            # page. Yaren's bio has no link at all; she delivers by DM.
            # 3 Dec 2026: KT's bio has NO link (Instagram flagged links.fans; he removed both).
            # state/extra_links.json instagram.bio_has_link says whether the bio holds one.
            if _is_kt(brand):
                cta = kt_offer_line(kw, platform)      # names the gift, never "get access" (31 Dec 2026)
            elif url and platform == "instagram" and _bio_has_link():
                cta = f"Comment {kw} to get access \u2014 or tap the link in my bio."
            else:
                cta = f"Comment {kw} and I\u2019ll send it to you."
    elif platform == "tiktok":
        cta = f"Comment {kw} to get access."
    elif url:
        cta = f"Get access here: {url}"
    else:
        # NO LINK CONFIGURED -> ASK FOR THE COMMENT, never "link in bio".
        #
        # 5 Sept 2026, Kamay: "Yaren does not have anything in her bio, she
        # decided just to do it on comment to send them the link."
        #
        # This branch used to say "Link in bio." and it was worse than useless:
        # it pointed her viewers at a bio that has no link, on the two platforms
        # (YouTube, Facebook) where a real link WOULD have worked. A brand with
        # no OFFER_URL is not a brand with a bio link - it is a brand that
        # delivers by DM, so it must ask for the comment everywhere.
        cta = f"Comment {kw} and I\u2019ll send it to you."
    # WHERE THE ASK SITS. Yaren, 9 Sept 2026: "lets put it at the top instead
    # of bottom." On a phone a caption is truncated after roughly two lines, so
    # an ask at the bottom is an ask almost nobody reads without tapping "more".
    # Her brands lead with it; Kamay's keep it at the end, which is his call to
    # change, not mine.
    #
    # A question is NOT moved to the top. It is a closing line - asking "what
    # did you take from this one?" before they have seen anything is nonsense.
    # ONE QUESTION, NOT TWO (14 Oct 2026). Every planner caption already ends on its own
    # question ("Could you answer it right now, in one sentence?"), and the machine then
    # added "What did you take from this one?" under it on every post - two questions
    # back to back, the second one identical across the whole account. When the body
    # already asks, the generic question goes and only the keyword line stays.
    last = next((l for l in reversed(body) if l.strip()), "")
    mine_only = cred_prefix(brand) != "AR"          # Yaren's captions are hers to change
    if mine_only and last.rstrip().endswith("?") and cta:
        cta = "\n".join(l for l in cta.split("\n")
                         if l.strip() and l.strip().lower() not in {a.lower() for a in ASK_LINES}).strip()
    # YouTube descriptions take a working link and it costs nothing (RULES #24) - a
    # question post used to leave it out there.
    if platform == "youtube" and url and url not in (cta or "") and cred_prefix(brand) != "AR":
        cta = ((cta or "") + f"\n\nGet access here: {url}").strip()
    # TIKTOK SHOP NEEDS 1,000 FOLLOWERS (9 Nov 2026). One KT clip reached 107,500 views on
    # TikTok and brought 76 followers: nothing asked them to follow. Every TikTok caption
    # of Kamay's brands now ends on a follow line (state/extra_links.json "tiktok_follow").
    if platform == "tiktok" and cred_prefix(brand) != "AR":
        try:
            _fl = json.load(open(_EXTRA)).get("tiktok_follow", "")
        except (OSError, ValueError):
            _fl = ""
        if _fl and _fl not in (cta or ""):
            cta = ((cta or "") + "\n" + _fl).strip()
    # Instagram too (10 Nov 2026): its links do not click, so its lines NAME what waits in the
    # bio, matching the bio Kamay set (state/extra_links.json "instagram").
    if platform in ("youtube", "facebook", "instagram") and cred_prefix(brand) != "AR":
        more = [l for l in extra_link_lines(platform, cap) if l not in (cta or "")]
        if more:
            cta = ((cta or "") + "\n\n" + "\n".join(more)).strip()
        top = [l for l in extra_link_lines(platform, cap, lead=True) if l not in (cta or "")]
        if top:
            cta = ("\n".join(top) + "\n\n" + (cta or "")).strip()
    if mine_only:
        body = [soften(l) for l in body]
    if not (cta or "").strip():
        out = list(body)
    elif (cred_prefix(brand) == "AR" and platform in ("instagram", "facebook")
          and ask != "question" and cta not in ASK_LINES):
        # ONLY THE COMMENT ASK LEADS. A closing question at the top is nonsense
        # ("what did you take from this?" before they have seen it), and on
        # YouTube it also became the TITLE - the same generic line on every
        # video, which is a spam signal. 10 Sept 2026.
        out = [cta, ""] + body
    else:
        out = body + ["", cta]
    # THE ASK LEADS ON INSTAGRAM (22 Nov 2026, Kamay: "the PERFECT set up so people comment"). Read on
    # Instagram: KT's ask was the LAST line, under "more", and said only "to get access". The three
    # reels of @abundantkevin that broke out (84K / 31K / 21K views, 415 / 322 / 141 comments) all
    # OPEN on the keyword line and name the gift; our Copy Lab: keyword first 11.3 comments per 1,000
    # views against 1.2. Every KT keyword sends the same message (repo variable DM_TEXT: the free
    # Your Wish audios + the ebook), so the line promises exactly that and nothing else. Four
    # wordings turn with the clip's variant so first lines do not repeat. A caption whose own first
    # line already asks (the planner's, an Episode's) is left as written. Not AR (Yaren's captions).
    if (mine_only and platform == "instagram" and kw and cred_prefix(brand) != "WB"
            and ((ask != "question" and cta and f"Comment {kw}" in cta)
                 or (ask == "question" and _is_kt(brand)))):   # 31 Dec 2026: KT question posts ask too
        _first = next((l for l in body if l.strip()), "")
        if "comment" not in _first.lower():
            _v = variant if isinstance(variant, int) else 0
            # NO PUBLIC FIGURE IN THE PROMOTION LINE (23 Nov 2026). KT's Account Status: a post was removed on
            # 25 Sep for "may use a celebrity, public figure or brand to promote something without permission",
            # and since then the profile is not recommended to non-followers (reach 165K -> 34K that fortnight).
            # The ask line names the gift, never Kevin: a second strike of that kind would extend the limit.
            _lead = (
                f"Comment {kw} and I\u2019ll send you the Your Wish Is Your Command audio + ebook. Free.",
                f"Want the how behind this? Comment {kw} and the free audio + ebook land in your messages.",
                f"The full method is in a free audio training. Comment {kw} and I\u2019ll send it to you.",
                f"This is one piece of it. Comment {kw} for the Your Wish Is Your Command audio + ebook, free.",
            )[_v % 4]
            if _is_kt(brand):
                # FREE CALL FIRST UNTIL DEC 31 (22 Dec 2026), then the Wish full audio + ebook in his words: the one
                # KT line (kt_offer_line, 31 Dec 2026). Still never names Kevin (Nov 23 public-figure rule).
                _lead = kt_offer_line(kw, platform)
            if _is_kt(brand):   # the same full ask is not said twice (31 Dec 2026)
                out = [(l.replace(_lead, "").strip() if _lead in l else l) for l in out]
                out = [l for i_, l in enumerate(out) if l.strip() or (i_ and out[i_ - 1].strip())]
                while out and not out[-1].strip():
                    out.pop()
            out = [_lead, ""] + out
    if tags:
        out += [""] + tags
    return with_disclosure("\n".join(out).strip())


# A LITTLE CAREFUL WITH WORDS THE PLATFORMS' FILTERS FLAG (Cali, 14 Oct 2026: "be a
# little more careful... do not take it extreme"). Only phrases that read as an income
# or health GUARANTEE, or as spam bait, are reworded at post time; Kevin's stories,
# numbers and claims stay as he said them. check_plan.py warns the planner too.
SOFTEN = [
    (r"\bguaranteed\b", "proven"), (r"\bget rich quick\b", "get rich fast the wrong way"),
    (r"\bfree money\b", "money people leave on the table"), (r"\brisk[- ]free\b", "low-risk"),
    (r"\bmiracle\b", "breakthrough"), (r"\bcures?\b(?! they)", "helps with"),
    (r"\b100% (guaranteed|sure|certain)\b", "very likely"), (r"\bclick (the|my) link\b", "see the link"),
    (r"\bDM me\b", "comment below"), (r"\bmake \$[\d,]+ (fast|quick|overnight)\b", "build real income"),
]


def soften(line):
    for rx, to in SOFTEN:
        line = re.sub(rx, lambda m: to if m.group(0)[:1].islower() else to[:1].upper() + to[1:],
                      line, flags=re.I)
    return line


def with_disclosure(cap):
    """The affiliate disclosure, on every post, when this machine is told one.

    2 Oct 2026, the Affiliate Factory: a member's copy promises "#ad - I earn a
    commission if you buy through my link" on every post, and nothing added it.
    Set by the DISCLOSURE variable; unset (Kamay's account today) = unchanged.
    It goes above the hashtags so it is read, not buried."""
    d = os.environ.get("DISCLOSURE", "").strip()
    if not d or not cap or d.lower() in cap.lower():
        return cap
    lines = cap.split("\n")
    i = len(lines)
    while i > 0 and lines[i - 1].strip().startswith("#"):
        i -= 1
    head = "\n".join(lines[:i]).rstrip()
    tail = "\n".join(lines[i:])
    return (head + "\n\n" + d + ("\n\n" + tail if tail else "")).strip()


def short_youtube_description(clip):
    """1-2 plain lines + ONE link: the brand's own offer (OFFER_URL).

    11 Dec 2026, Kamay: YouTube descriptions were "too long and full of links" - 1,333 characters,
    4 links (offer, GIN, Kevin's shows, a rotating extra) plus a comment ask that only works on
    Instagram. A wall of affiliate links under every Short reads as spam. AR_ (Yaren's) never uses this.
    """
    brand = brand_of(clip)
    (url,), missing = _cfg("OFFER_URL", brand=brand)
    if missing:
        url = DEFAULT_OFFER if cred_prefix(brand) in FALLBACK_BRANDS or not brand else ""
    if _is_kt(brand) and free_call_link():
        # until Dec 31 the one link is Kevin's free call (22 Dec 2026, Kamay); Jan 1 back to OFFER_URL
        return_line = "Watch the free recorded call before it comes down after Dec 31: " + free_call_link()
    else:
        return_line = ""
    skip = ("http", "comment", "message", "bio", "dm ", "follow")
    text = ""
    for para in str((clip or {}).get("caption", "")).split("\n\n"):
        lines = [l.strip() for l in para.splitlines() if l.strip() and not l.strip().startswith("#")
                 and not any(s in l.lower() for s in skip)]
        if lines:
            text = " ".join(lines)
            break
    if not text:
        hk = (clip or {}).get("hook") or ""
        text = " ".join(hk) if isinstance(hk, list) else str(hk)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > 200:                       # keep whole sentences, at most ~2 lines
        cut = [m.end() for m in re.finditer(r"[.!?](?=\s)", text) if m.end() <= 200]
        text = text[:cut[-1]] if cut else text[:197].rsplit(" ", 1)[0] + "..."
    if return_line:
        return f"{text}\n{return_line}".strip()
    return f"{text}\n{url}".strip() if url else text


def title_for(path, caption):
    """A real, distinct YouTube title. Never the CTA, never a filename with
    underscores in it."""
    for l in body_lines(caption):
        if 12 <= len(l) <= 90:
            return l
    name = os.path.basename(path).rsplit(".", 1)[0]
    name = re.sub(r"^\d+_", "", name)
    name = re.sub(r"__(ytfull|yt59|wide)$", "", name)
    name = re.sub(r"_\d+s$", "", name)
    return name.replace("-", " ").replace("_", " ").title()[:90]


# --------------------------------------------------------------------- YouTube

def set_cover(vid, cover, tok):
    """Give the Short the cover WE chose, not the frame YouTube liked.

    Verified working on a live Short 30 Aug - I had assumed Shorts could not take
    a custom thumbnail and that the channel was unverified. Kamay said otherwise
    and he was right on both counts. Never assume a platform limit; test it.

    Silent on failure. A cover is a nice-to-have and must never turn a published
    video into a failed post.
    """
    if not cover or not os.path.exists(cover):
        return
    try:
        requests.post(
            "https://www.googleapis.com/upload/youtube/v3/thumbnails/set",
            params={"videoId": vid}, timeout=T,
            headers={"Authorization": "Bearer " + tok,
                     "Content-Type": "image/jpeg"},
            data=open(cover, "rb").read())
    except Exception:
        pass


# THE YOUTUBE COVER TEST (1 Jan 2027). Since 13 Nov 2026 KT Shorts carry the designed dark 16:9 cover; before,
# YouTube showed a colour frame of the clip. 78% of KT's Shorts views come from Browse features (Studio, 28 days
# to 31 Dec), where the cover is what people see, and typical views fell from ~700 to ~150 around the change -
# but they were already falling, so it is a suspect, not proven. Half the clips (stable hash of the name) skip
# the designed cover. state/yt_cover_test.json {"on": true} starts it; no file or "on": false = every clip keeps
# the designed cover. Read it with factory/yt_cover_check.py.
YT_COVER_TEST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             "state", "yt_cover_test.json")


def yt_cover_arm(name):
    """'frame' or 'designed' - always the same half for the same clip."""
    import hashlib
    return "frame" if int(hashlib.md5(("ytcover:" + str(name)).encode()).hexdigest(), 16) % 2 else "designed"


def yt_plain_cover(clip):
    """True when this KT clip goes to YouTube without the designed cover."""
    try:
        with open(YT_COVER_TEST) as fh:
            on = json.load(fh).get("on") is True
    except (OSError, ValueError, AttributeError):
        return False
    return on and _is_kt(brand_of(clip)) and yt_cover_arm((clip or {}).get("file", "")) == "frame"


def youtube(path, caption, public_url, clip=None):
    """Uploads the 59-second cut when one exists, otherwise the full clip.

    30 Aug 2026. Three Shorts came back "Blocked - Copyright: the
    copyright-protected content detected is not allowed in Shorts longer than 60
    seconds". Under 60s YouTube licenses the same material; over it, Content ID
    blocks outright. The identical file posts fine to Instagram, Facebook and
    TikTok, so the fix belongs here and nowhere else - one platform, one rule.
    """
    _main_path = path
    # "__ytfull" = the same clip rendered full-screen for YouTube (22 Nov 2026; run_once.py
    # fetches it beside the clip). "__yt59" is the old local-only 59-second cut.
    for _sfx in ("__ytfull", "__yt59"):
        yt = os.path.splitext(_main_path)[0] + _sfx + os.path.splitext(_main_path)[1]
        if os.path.exists(yt) and os.path.getsize(yt) > 1_000_000:
            path = yt
            break
    cover = os.path.splitext(_main_path)[0] + "__thumb.jpg"
    # THE DESIGNED COVER LIVES BESIDE THE CLIP IN THE RELEASE (13 Nov 2026). The cloud run only
    # ever downloaded the clip, so `cover` never existed here and YouTube chose its own frame.
    if (clip or {}).get("cover") and str(public_url).startswith("https://"):
        try:
            _cu = re.sub(r"__yt59(?=\.mp4$)", "", str(public_url))[:-4] + "__thumb.jpg"
            _cr = requests.get(_cu, timeout=T)
            if _cr.status_code == 200 and len(_cr.content) > 5000:
                cover = os.path.join("/tmp", "kt_cover_" + os.path.basename(_cu))
                with open(cover, "wb") as _fh:
                    _fh.write(_cr.content)
        except Exception:
            pass                   # a cover is a nice-to-have, never a failure
    if yt_plain_cover(clip):
        cover = ""                 # the cover test: YouTube keeps a colour frame of the clip
    (cid, secret, refresh), missing = _cfg(
        "YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN",
        brand=brand_of(clip))
    if missing:
        return "not configured: " + ", ".join(missing)
    r = requests.post("https://oauth2.googleapis.com/token", timeout=T, data={
        "client_id": cid, "client_secret": secret,
        "refresh_token": refresh, "grant_type": "refresh_token"})
    d = _j(r)
    if "access_token" not in d:
        return f"token refresh failed {r.status_code}: {str(d)[:160]}"
    tok = d["access_token"]
    size = os.path.getsize(path)
    # #Shorts in the title is how a vertical clip is filed as a Short. YouTube
    # also infers it from the aspect ratio and length, but the tag removes the
    # doubt and costs nothing.
    # THE TITLE IS THE CLIP'S OWN HOOK (27 Nov 2026). Read on YouTube itself: KT Shorts were titled
    # "The 35 Million Jet 86S  Ytfull" (the file name of the full-screen copy) and WB Shorts carried
    # whichever caption line happened to fit - "Follow for the health truths nobody tells you about
    # your food" on four in a row. The hook is the one line written to stop a viewer; it goes first.
    _hk = (clip or {}).get("hook")
    if isinstance(_hk, list):
        _hk = " ".join(str(x) for x in _hk)
    _hk = re.sub(r"\s+", " ", str(_hk or "")).strip()
    _main = locals().get("_main_path", path)
    title = ((_hk if 8 <= len(_hk) <= 88 else title_for(_main, caption)) + " #Shorts")[:95]
    body = {"snippet": {"title": title, "description": caption[:4900],
                        "categoryId": "22"},
            "status": {"privacyStatus": "public", "madeForKids": False,
                       "selfDeclaredMadeForKids": False}}
    init = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos",
        params={"uploadType": "resumable", "part": "snippet,status"},
        headers={"Authorization": f"Bearer {tok}",
                 "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Length": str(size),
                 "X-Upload-Content-Type": "video/*"},
        data=json.dumps(body), timeout=T)
    if "location" not in init.headers:
        return f"init failed {init.status_code}: {str(_j(init))[:200]}"
    with open(path, "rb") as fh:
        up = requests.put(init.headers["location"], data=fh, timeout=T * 8,
                          headers={"Content-Length": str(size),
                                   "Content-Type": "video/*"})
    d = _j(up)
    vid = d.get("id")
    if not vid:
        return f"upload failed {up.status_code}: {str(d)[:200]}"
    # Read it back. An upload can be accepted and then rejected for a claim.
    for _ in range(6):
        time.sleep(4)
        s = _j(requests.get("https://www.googleapis.com/youtube/v3/videos",
                            params={"id": vid, "part": "status"},
                            headers={"Authorization": f"Bearer {tok}"}, timeout=T))
        items = s.get("items") or []
        if items:
            st = items[0].get("status", {})
            if st.get("uploadStatus") in ("rejected", "failed"):
                return (f"YouTube rejected it: "
                        f"{st.get('rejectionReason') or st.get('failureReason')}")
            if st.get("uploadStatus") in ("uploaded", "processed"):
                set_cover(vid, cover, tok)
                return "posted", f"https://youtube.com/shorts/{vid}"
    set_cover(vid, cover, tok)
    return "posted", f"https://youtube.com/shorts/{vid}"


# ------------------------------------------------------------------- Instagram
def _ig_permalink(media_id, tok):
    for _ in range(8):
        d = _j(requests.get(f"https://graph.facebook.com/v21.0/{media_id}",
                            params={"fields": "permalink", "access_token": tok},
                            timeout=T))
        if d.get("permalink"):
            return d["permalink"]
        time.sleep(4)
    return None


LAST_MEDIA_ID = None


def instagram(path, caption, public_url, clip=None, trial=False):
    """Publish a Reel. `trial=True` makes it a TRIAL REEL.

    3 SEPT 2026 - AND I HAD THIS WRONG. I told Kamay the Trial toggle was
    app-only and that the seven hook variants had to be posted by hand. He
    pushed back ("me posting manually 7 times its a joke") and he was right:
    Meta's content-publishing docs expose `trial_params` on the container, and a
    trial reel created that way behaves exactly like one made in the app.

    I had reasoned from an assumption instead of reading the reference, and the
    conclusion I handed him was seven taps a day he did not owe. Check the
    documentation before telling him a thing cannot be automated.

    A trial reel goes to NON-FOLLOWERS ONLY, which is the whole mechanism -
    seven variants of one video compete for fresh strangers instead of splitting
    the same followers. graduation_strategy MANUAL keeps the winner his call,
    made in the app; SS_PERFORMANCE would let Instagram graduate one on its own,
    and which hook wins is exactly the thing he wants to see for himself.
    """
    (ig, tok), missing = _cfg("IG_USER_ID", "IG_ACCESS_TOKEN",
                              brand=brand_of(clip))
    if missing:
        return "not configured: " + ", ".join(missing)
    clash = collides_with_default(brand_of(clip), "IG_USER_ID")
    if clash:
        return clash
    if not public_url:
        return "no public URL available (KT_BASE_URL unset)"
    # INSTAGRAM GETS THE WIDE FILM (15 Nov 2026). Kamay, comparing Episode 1 with the competitor's:
    # "ours is way lower, it looks pixeled, his looks neat, perfect". Measured on the two live
    # reels: Instagram serves ours at 720x1279 with Kevin's picture a 405-pixel band inside it;
    # theirs IS the wide film, 1916x1078 - about seven times the pixels. A clip marked "wide"
    # has that film beside it (<clip>__wide.mp4, 1920x1080) and Instagram is given it; the
    # upright file stays for YouTube Shorts and TikTok, which need upright.
    if (clip or {}).get("wide") and not trial and str(public_url).endswith(".mp4"):
        try:
            _wu = str(public_url)[:-4] + "__wide.mp4"
            if requests.head(_wu, timeout=T, allow_redirects=True).status_code == 200:
                _cover_base, public_url = str(public_url), _wu
        except Exception:
            pass
    body = {"media_type": "REELS", "video_url": public_url,
            "caption": caption[:2100],
            "share_to_feed": "true", "access_token": tok}
    # THE COVER INSTAGRAM SHOWS ON THE GRID. 10 Sept 2026, Yaren: "the thumbnail
    # doesn't look great on the grid ... its using the first scene all the time
    # but its usually when kevin is moving."
    #
    # She was right that it uses the first frame: this container never sent a
    # cover at all, so Instagram chose one, and frame zero of a man mid-sentence
    # is a blur. YouTube has had a chosen cover since 30 Aug; Instagram never
    # did, and the grid is the first thing a stranger sees.
    #
    # kt_render picks the sharpest frame in the hook window and writes the
    # offset beside the clip. thumb_offset is milliseconds into the video.
    #
    # AND IT MUST LAND WHILE THE HOOK IS STILL FULLY ON. 14 Sept 2026, Kamay:
    # "make sure the hook its from the moment the clip starts for the
    # thumbnails". It is - the hook is drawn from frame zero - but it begins
    # fading at 2.7s and ends at 3.0s, and two clips carried covers at 2600ms
    # and 2800ms written by an older render whose probe range ran past the
    # fade. Their grid image shows the hook half faded out.
    #
    # The probe range was narrowed to 0.6-2.4s later, so nothing NEW can do
    # this - but the offset is read from a file written at render time, and
    # those files outlive the fix. Clamped here, where it is used, so a stale
    # one cannot reach Instagram.
    HOOK_FULL_MS = 2400
    try:
        ms_file = os.path.splitext(path)[0] + "__cover_ms.txt"
        if os.path.exists(ms_file):
            with open(ms_file) as fh:
                body["thumb_offset"] = str(min(int(fh.read().strip()),
                                               HOOK_FULL_MS))
    except Exception:
        pass                       # a cover is a nice-to-have, never a failure
    # THE DESIGNED COVER (13 Nov 2026, shared/kt_cover.py): Kevin from the clip, the hook as a
    # headline. Instagram takes it as cover_url and then ignores thumb_offset. Only when the
    # file is really there - a missing cover must never cost the post.
    if (clip or {}).get("cover") and str(public_url).endswith(".mp4"):
        try:
            _cu = str(public_url)[:-4].replace("__wide", "") + "__cover.jpg"
            if requests.head(_cu, timeout=T, allow_redirects=True).status_code == 200:
                body["cover_url"] = _cu
                body.pop("thumb_offset", None)
        except Exception:
            pass
    if trial:
        # share_to_feed is meaningless for a trial - it has no followers to
        # share to - and sending both is how you get a container that is
        # accepted and then behaves like an ordinary reel.
        body.pop("share_to_feed", None)
        body["trial_params"] = json.dumps({"graduation_strategy": "MANUAL"})
    r = requests.post(f"https://graph.facebook.com/v21.0/{ig}/media", timeout=T,
                      data=body)
    d = _j(r)
    if not d.get("id") and str(body.get("video_url", "")).endswith("__wide.mp4"):
        # the wide film was refused: the upright clip goes instead - a post, never a gap
        body["video_url"] = str(body["video_url"]).replace("__wide.mp4", ".mp4")
        r = requests.post(f"https://graph.facebook.com/v21.0/{ig}/media", timeout=T, data=body)
        d = _j(r)
    if not d.get("id"):
        # Meta's REAL reason sits in error_subcode / error_user_title, past the 200 characters
        # kept below: 11 Nov 2026 the WB trials read "does not have permission" for weeks while the
        # cut-off subcode 2207081 said "not enough followers for trial reels". Kept up front now.
        er = d.get("error") or {}
        why = (f" [subcode {er.get('error_subcode')}: {er.get('error_user_title', '')}]"
               if er.get("error_subcode") else "")
        return f"container failed {r.status_code}:{why} {str(d)[:200]}"
    cid = d["id"]
    # Instagram downloads the file itself; publishing early returns a 400.
    # A RETRY WAITS LONGER (30 Dec 2026): KT_HOW14/02 timed out at 3 min twice in a row. A clip on its
    # Instagram retry (run_once.py sets ig_retried) now waits up to 8 min for Instagram to fetch it.
    for _ in range(96 if (clip or {}).get("ig_retried") else 36):
        time.sleep(5)
        s = _j(requests.get(f"https://graph.facebook.com/v21.0/{cid}", timeout=T,
                            params={"fields": "status_code,status",
                                    "access_token": tok}))
        if s.get("status_code") == "FINISHED":
            break
        if s.get("status_code") == "ERROR":
            return f"could not fetch the video: {str(s.get('status'))[:160]}"
    else:
        return "timed out waiting for Instagram to fetch the video (3 min)"
    p = requests.post(f"https://graph.facebook.com/v21.0/{ig}/media_publish",
                      data={"creation_id": cid, "access_token": tok}, timeout=T)
    d = _j(p)
    mid = d.get("id")
    if not mid:
        return f"publish failed {p.status_code}: {str(d)[:200]}"
    global LAST_MEDIA_ID
    LAST_MEDIA_ID = mid                    # trials.py scores each trial reel by its id
    link = _ig_permalink(mid, tok)
    if not link:
        # THE 24 AUG BUG, caught instead of reported as success.
        return (f"Instagram returned media {mid} but the post could not be found "
                f"on the account - NOT confirmed posted")
    if trial:
        # ASK WHETHER IT IS ACTUALLY A TRIAL. A container that accepted
        # trial_params and published an ordinary reel is the worst outcome
        # available: it looks like a passing test and it quietly shows seven
        # near-identical reels to his followers. Instagram exposes is_trial on
        # the media, so there is no reason to guess.
        chk = _j(requests.get(f"https://graph.facebook.com/v21.0/{mid}",
                              params={"fields": "is_trial,media_product_type",
                                      "access_token": tok}, timeout=T))
        if chk.get("is_trial") is False:
            return (f"PUBLISHED BUT NOT A TRIAL - it went to followers. "
                    f"{link} - check trial_params before posting more")
        if "is_trial" not in chk:
            return ("posted (trial NOT verifiable - Instagram did not return "
                    "is_trial; open the app and confirm before posting the rest)",
                    link)
    return "posted", link


def instagram_story(path, public_url, clip=None):
    """Also put the reel in STORIES.

    8 Sept 2026, Kamay: "even in the settings the share automatically to my
    stories in ig is on, i think because its API its not working, our reels are
    not geting shared in my stories at the same time."

    He is right. That account setting applies to reels created IN THE APP. A
    reel published through the Content Publishing API bypasses it completely,
    so every clip we have ever posted has skipped stories - and stories reach
    existing followers, which is the one audience an account with 119 of them
    can actually count on.

    This posts the same video as a STORIES media, which is a separate publish
    and not a reshare-with-sticker (the API offers no sticker). The follower
    sees the clip in stories either way, which is the point.

    Failure here is NEVER fatal. The reel is the post; the story is a bonus, and
    a story that does not go out must not make a successful reel look failed.
    """
    (ig, tok), missing = _cfg("IG_USER_ID", "IG_ACCESS_TOKEN",
                              brand=brand_of(clip))
    if missing:
        return "not configured"
    if not public_url:
        return "no public URL"
    # STORIES CAP VIDEO AT 60 SECONDS. 8 Sept 2026: stories were firing on every
    # post and failing on every post - "Instagram could not fetch the video" -
    # because our clips run 130-170s. Instagram was not failing to FETCH it, it
    # was refusing it for length, and the error says the wrong thing.
    #
    # We already cut a 59-second version of every clip for YouTube (Content ID
    # blocks our material in Shorts over 60s). That file is exactly what a story
    # needs. Use it when it exists; a clip already under the cap posts as-is.
    story_url = public_url
    # THE STORY CUT FIRST, the YouTube cut only as a fallback. 28 Sept 2026: the
    # YouTube window exists for a different job (a stretch that teaches on its
    # own) and could not be found for most clips, so 91 stories were refused.
    # __story is cut from the finished clip for exactly this purpose and always
    # exists for a clip over the cap.
    for suffix in ("__story", "__yt59"):
        if suffix in public_url:
            break
        alt = public_url.replace(".mp4", suffix + ".mp4")
        try:
            # FOLLOW THE REDIRECT. 13 Sept 2026, the first bug the move to
            # GitHub introduced: a release download URL answers 302 and points
            # at objects.githubusercontent.com. requests.head() does NOT follow
            # redirects by default, so this saw 302, decided the 59-second cut
            # did not exist, and sent Instagram the full 86-second clip - which
            # it refused, and the story never posted. The file was there the
            # whole time. On Railway the URL was direct, so the bug could not
            # exist until the day the hosting changed.
            if requests.head(alt, timeout=20,
                             allow_redirects=True).status_code == 200:
                story_url = alt
                break
        except Exception:
            pass
    r = _j(requests.post(f"https://graph.facebook.com/v21.0/{ig}/media", timeout=T,
                         data={"media_type": "STORIES", "video_url": story_url,
                               "access_token": tok}))
    cid = r.get("id")
    if not cid:
        return f"story container failed: {str(r)[:140]}"
    for _ in range(30):
        time.sleep(5)
        st = _j(requests.get(f"https://graph.facebook.com/v21.0/{cid}", timeout=T,
                             params={"fields": "status_code", "access_token": tok}))
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") == "ERROR":
            return ("story rejected - likely over the 60s story cap; "
                    "no 59s cut was available for this clip")
    else:
        return "story: timed out waiting for Instagram"
    p2 = _j(requests.post(f"https://graph.facebook.com/v21.0/{ig}/media_publish",
                          data={"creation_id": cid, "access_token": tok}, timeout=T))
    return "story posted" if p2.get("id") else f"story publish failed: {str(p2)[:120]}"


# -------------------------------------------------------------------- Facebook
def _fb_publish_epoch(d):
    """When Facebook says a reel was published, as unix time. None if unknown.

    Buried at status.publishing_phase.publish_time, ISO with a +0000 offset.
    """
    t = (((d.get("status") or {}).get("publishing_phase") or {})
         .get("publish_time"))
    if not t:
        return None
    try:
        return calendar.timegm(time.strptime(t[:19], "%Y-%m-%dT%H:%M:%S"))
    except ValueError:
        return None


def _fb_feed_video(page, tok, path, caption):
    with open(path, "rb") as fh:
        r = requests.post(f"https://graph.facebook.com/v21.0/{page}/videos",
                          data={"access_token": tok,
                                "description": caption[:4900]},
                          files={"source": (os.path.basename(path), fh, "video/mp4")},
                          timeout=T * 8)
    d = _j(r)
    if not d.get("id"):
        return f"upload failed {r.status_code}: {str(d)[:220]}"
    return "posted", f"https://facebook.com/{d['id']}"


def facebook(path, caption, public_url, clip=None):
    """Publish as a Reel. Falls back to a feed video if Reels is unavailable.

    Reels, not feed video, because a Page feed video reaches almost nobody now
    and Reels is the surface Facebook is pushing. Both need pages_manage_posts;
    if it is missing Facebook answers (#100) and that is said plainly rather
    than dressed up as a network error.
    """
    (page, tok), missing = fb_post_cfg(brand_of(clip))
    if missing:
        return "not configured: " + ", ".join(missing)
    clash = collides_with_default(brand_of(clip), "FB_PAGE_ID")
    if clash:
        return clash
    size = os.path.getsize(path)
    t0 = time.time()
    s = _j(requests.post(f"https://graph.facebook.com/v21.0/{page}/video_reels",
                         data={"upload_phase": "start", "access_token": tok},
                         timeout=T))
    vid, up_url = s.get("video_id"), s.get("upload_url")
    if not vid or not up_url:
        err = ((s.get("error") or {}).get("message") or str(s))[:200]
        alt = _fb_feed_video(page, tok, path, caption)
        if isinstance(alt, tuple):
            return alt
        return f"reels start failed: {err} | feed fallback: {alt}"
    with open(path, "rb") as fh:
        u = requests.post(up_url, data=fh, timeout=T * 8,
                          headers={"Authorization": f"OAuth {tok}",
                                   "offset": "0", "file_size": str(size),
                                   "Content-Type": "application/octet-stream"})
    ud = _j(u)
    if not ud.get("success") and u.status_code not in (200, 201):
        return f"reel upload failed {u.status_code}: {str(ud)[:200]}"
    f = _j(requests.post(f"https://graph.facebook.com/v21.0/{page}/video_reels",
                         data={"access_token": tok, "video_id": vid,
                               "upload_phase": "finish",
                               "video_state": "PUBLISHED",
                               "description": caption[:4900]}, timeout=T))
    if not f.get("success"):
        err = ((f.get("error") or {}).get("message") or str(f))[:220]
        return f"reel publish refused: {err}"
    # Read it back, AND CHECK WHEN IT WAS PUBLISHED.
    #
    # 3 Sept 2026. Kamay: "the only platform didnt post that clips is FB, is
    # that intentional?" It was not. Four clips that day reported "posted" and
    # none of them appeared on the Page. Every one came back with a real
    # video_id and a real permalink - to a reel published on 26, 27, 28 and 29
    # August. Facebook fingerprints the video, recognises one it already has,
    # and hands back THE ORIGINAL instead of creating a second reel. Success,
    # a permalink, and nothing new on the Page.
    #
    # So a Facebook "success" proves the upload was accepted, not that anything
    # was published. The only thing that distinguishes the two is the publish
    # time, which this code was already asking for inside `status` and throwing
    # away. Compare it to when this run started: a reel older than that existed
    # before we uploaded, and this clip is a REPEAT.
    #
    # That makes Facebook the only honest duplicate detector we have - the
    # other three will publish the same clip again without a word. See
    # duplicate_gate().
    for _ in range(8):
        time.sleep(4)
        d = _j(requests.get(f"https://graph.facebook.com/v21.0/{vid}",
                            params={"fields": "permalink_url,status",
                                    "access_token": tok}, timeout=T))
        if d.get("permalink_url"):
            when = _fb_publish_epoch(d)
            if when and when < t0 - 300:
                day = time.strftime("%d %b", time.localtime(when))
                return (f"DUPLICATE - Facebook already published this on {day}",
                        "https://facebook.com" + d["permalink_url"])
            return "posted", "https://facebook.com" + d["permalink_url"]
    return "posted", f"https://facebook.com/reel/{vid}"


# ---------------------------------------------------------------------- TikTok
def _ffmpeg():
    """An ffmpeg this machine has: the Mac's own, the system's, or the one pip brings."""
    import shutil
    for c in (os.path.expanduser("~/Kamay/bin/ffmpeg"), shutil.which("ffmpeg")):
        if c and os.path.exists(c):
            return c
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


ENDCARD_SECS = 3.5   # factory/endcard.py SECS: the free-ebook card closing a carded WB clip
TT_COPIES = set()   # clip files whose TikTok copy went into the `tiktok` release this run
# THE COVER IS ON FRAMES 0-1 (5 Dec 2026). Buffer asked TikTok for the thumbnail at thumbnailOffset 1000 ms -
# a frame one second into the talk - so every KT TikTok posted through Buffer lost its designed cover
# (read on the profile grid: the 4 Buffer posts show a mid-clip frame, the hand-posted ones the card).
# A copy whose cover was painted on frames 0-1 is listed here and posts with the thumbnail at 40 ms
# (inside frame 1 of 30 fps, the cover); any other clip keeps 1000 ms.
# MEASURED 6 Dec 2026: Buffer's thumbnailOffset is in SECONDS, not ms. The first post at 40 got a frame
# ~40 s in (TikTok 7715996075978411295), while frame 0 of that video is the cover. So painted copies post
# with offset 0 (the cover).
COVER_PAINTED = set()


def _buf_prefix(clip):
    """Whose Buffer a clip uses (5 Dec 2026). Kamay's brands (FALLBACK_BRANDS) read the bare TIKTOK_VIA /
    BUFFER_*; any other brand ONLY its own (AR -> AR_TIKTOK_VIA, AR_BUFFER_API_KEY, AR_BUFFER_TIKTOK_CHANNEL,
    AR_BUFFER_ORG_ID) - never borrowed, so an AR clip can never land on Kevin's TikTok (see _cfg, 30 Aug)."""
    p = cred_prefix(brand_of(clip))
    return "" if p in FALLBACK_BRANDS else p + "_"


def _buffer_on(clip):
    return os.environ.get(_buf_prefix(clip) + "TIKTOK_VIA", "").lower() == "buffer"


def _tt_hq(clip=None):
    """5 Dec 2026, Kamay (watching WB TikTok on Yaren's phone): "the quality of the clips itself is bad ...
    KT videos have HIGH quality". Measured on TikTok's own served files [Certain]: 8 of 8 recent WB videos
    top out at 720x1280; 5 of 7 KT videos have a 1080x1920 copy. Our WB clip itself is 1080x1920, 7 Mb/s.
    The 3 Mb/s cap below was made 25 Nov for DRAFTS his phone must pull over slow internet; a clip that
    Buffer publishes never touches his phone (KT: same rule, its own brands only - AR keeps the draft copy), so it goes at the factory's own quality (crf 17, 12 Mb/s
    ceiling, 192k sound - the shared engine's export standard, 16 Nov)."""
    return _buffer_on(clip)


def _tt_rate(clip=None):
    return (["-crf", "17", "-maxrate", "12M", "-bufsize", "24M"] if _tt_hq(clip)
            else ["-crf", "23", "-maxrate", "3M", "-bufsize", "6M"])


def _tt_audio(clip=None):
    return "192k" if _tt_hq(clip) else "128k"


def tiktok_cover_first(path, public_url, clip):
    """THE TIKTOK COPY: COVER FIRST, AND BUILT TO SURVIVE TIKTOK (15 Nov / 24 Nov 2026).

    15 Nov, Kamay: TikTok takes no cover for an inbox draft - it shows the FIRST FRAME. So the copy
    that goes to TikTok opens on the designed cover for two frames (1/15 s, with silence under it),
    then the clip exactly as it is everywhere else.

    24 Nov, Kamay: "all of the new ones are stuck, they stop in the middle". Read back from TikTok
    itself: 70-PERCENT-OF-10-MILLION froze at 0:22 to the end and ONE-GINSU-AD at 2:06, while his
    voice ran on; our own files play clean to the last frame. So the TikTok copy is now ALWAYS
    re-encoded the way phone editors and TikTok's transcoder handle best, cover or not: H.264
    High 4.1, constant 30 fps, a keyframe every second, no open GOP, video capped at 8 Mb/s,
    AAC-LC 44.1 kHz stereo, moov at the front. A smaller, regular file also downloads to his
    phone faster when he opens the draft. TIKTOK_COVER_FIRST=off sends the clip untouched.

    25 Nov, Kamay: "my internet is slow ... the ones coming in are stuck". The 24 Nov copy was
    CRF 18 / 8 Mb/s - 40 MB for 47 s, 80 MB for 90 s - and the phone must pull the whole draft to
    open it and push it back to post it. TikTok itself keeps 1-3 MB per clip. Now CRF 23, capped
    at 3 Mb/s, AAC 128k: a 47 s clip is ~10 MB, same picture to the eye (compared frame by frame).
    Anything going wrong returns the clip untouched: a draft is better than no draft."""
    if os.environ.get("TIKTOK_COVER_FIRST", "on") == "off":
        return path
    ff = _ffmpeg()
    if not ff:
        return path
    try:
        import subprocess
        cover = None
        if (clip or {}).get("cover") and str(public_url).startswith("https://"):
            cu = re.sub(r"__(yt59|ytfull_regular|ytfull)(?=\.mp4$)", "", str(public_url))[:-4] + "__cover.jpg"
            try:
                cr = requests.get(cu, timeout=T)
                if cr.status_code == 200 and len(cr.content) > 5000:
                    cover = os.path.join("/tmp", "tt_cover_" + os.path.basename(cu))
                    with open(cover, "wb") as fh:
                        fh.write(cr.content)
            except Exception:
                cover = None
        out = os.path.join("/tmp", "tt_" + os.path.basename(path))
        vbase = ("scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black,"
                 "setsar=1,fps=30,format=yuv420p,setpts=PTS-STARTPTS")
        abase = "aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS"
        if cover:
            # 26 Nov 2026, Kamay, 4th time: "KT drafts all stuck, WB ok". The ONE thing KT's TikTok copy
            # did that WB's never does: it SPLICED a separate 2-frame cover piece (with its own silent
            # audio) onto the clip - a concat, and the file came out with half its colour tags missing.
            # Now the cover is painted over the clip's own first 2 frames: one continuous video and one
            # continuous audio track, built exactly like WB's copies that open fine on his phone.
            graph = (f"[1:v]scale=1080:1920:force_original_aspect_ratio=decrease:in_range=pc:out_range=tv,"
                     f"pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black,setsar=1,fps=30,format=yuv420p[c];"
                     f"[0:v]{vbase}[v0];"
                     f"[v0][c]overlay=0:0:enable='lt(n,2)':eof_action=pass:format=yuv420,"
                     f"setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709[v];"
                     f"[0:a]{abase}[a]")
            ins = ["-i", path, "-loop", "1", "-framerate", "30", "-t", "0.2", "-i", cover]
        else:
            graph = f"[0:v]{vbase}[v];[0:a]{abase}[a]"
            ins = ["-i", path]
        # THE EBOOK END CARD STAYS OFF TIKTOK (30 Nov 2026): it is the last ENDCARD_SECS of a carded clip
        # (factory/endcard.py) and shows the book's cover; the TikTok copy ends right before it.
        cut = []
        if (clip or {}).get("endcard"):
            pr = subprocess.run([ff, "-hide_banner", "-i", path], capture_output=True, text=True)
            mm = re.search(r"Duration: (\d+):(\d+):([\d.]+)", pr.stderr or "")
            if not mm:
                sys.stderr.write("tiktok: carded clip but its length is unknown - not sent\n")
                raise RuntimeError("endcard length unknown")
            d0 = int(mm[1]) * 3600 + int(mm[2]) * 60 + float(mm[3])
            cut = ["-t", f"{d0 - ENDCARD_SECS - 0.05 + (2 / 30.0 if cover else 0):.3f}"]
        r = subprocess.run([ff, "-y", "-loglevel", "error", *ins,
                            "-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-r", "30", "-fps_mode", "cfr",
                            "-c:v", "libx264", "-profile:v", "high", "-level:v", "4.1", "-preset", "medium",
                            *_tt_rate(clip),
                            "-g", "30", "-keyint_min", "30", "-sc_threshold", "0", "-flags", "+cgop",
                            "-pix_fmt", "yuv420p",
                            "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                            "-c:a", "aac", "-b:a", _tt_audio(clip), "-ar", "44100", "-ac", "2",
                            "-movflags", "+faststart", "-shortest", *cut, out],
                           capture_output=True, text=True, timeout=1500)
        if r.returncode or not os.path.exists(out) or os.path.getsize(out) < 0.15 * os.path.getsize(path):
            sys.stderr.write(f"tiktok: safe copy NOT made ({(r.stderr or '')[-160:]}) - the clip goes as it is\n")
            return path
        if cover:
            COVER_PAINTED.add(out)
        sys.stderr.write(f"tiktok: safe copy made for {os.path.basename(path)}"
                         f"{' (cover first)' if cover else ''}\n")
        # 27 Nov 2026, Kamay: "some of them are coming without the thumbnail at the very beginning".
        # He had saved the plain file from the board - the only copy with the cover on frame 1 lived
        # on the runner and died with it. Every TikTok copy is now kept in the `tiktok` release, and
        # the board's download button always gives THAT file (run_once marks the clip `tt_copy`).
        try:
            if cover and (clip or {}).get("file") and os.environ.get("GH_TOKEN"):
                keep = os.path.join("/tmp", "TT--" + clip["file"].replace("/", "--"))
                import shutil
                shutil.copy(out, keep)
                up = subprocess.run(["gh", "release", "upload", "tiktok", keep, "--clobber", "-R",
                                     os.environ.get("GITHUB_REPOSITORY", "kamaycampos/kt-machine")],
                                    capture_output=True, text=True, timeout=600)
                os.remove(keep)
                if up.returncode == 0:
                    TT_COPIES.add(clip["file"])
                else:
                    sys.stderr.write(f"tiktok: copy not kept for the board ({(up.stderr or '')[-120:]})\n")
        except Exception as x:
            sys.stderr.write(f"tiktok: copy not kept for the board ({type(x).__name__}: {x})\n")
        return out
    except Exception as x:
        sys.stderr.write(f"tiktok: safe copy skipped ({type(x).__name__}: {x})\n")
        return path


# TIKTOK THROUGH BUFFER (4 Dec 2026). TikTok's own API only drops clips in his drafts (5 a day, he taps
# each one). Buffer's free plan publishes to TikTok by itself: tested 4 Dec 7:55 pm DC, WB clip "What
# walking does to your body" went live with no tap (tiktok.com/@wb_organics/video/7715616670273817869).
# On when TIKTOK_VIA=buffer and the key + channel are set. Any Buffer failure falls back to the drafts,
# so a clip is never lost. Docs: developers.buffer.com (uploads.buffer.com = tus; createPost shareNow).
BUFFER_API = "https://api.buffer.com"
BUFFER_UP = "https://uploads.buffer.com/uploads"


def _buffer_gql(key, q, v=None):
    r = requests.post(BUFFER_API, json={"query": q, "variables": v or {}}, timeout=T,
                      headers={"Authorization": "Bearer " + key})
    return _j(r)


def buffer_settle(clips):
    """BUFFER'S LATE ANSWER (17 Dec 2026). A TikTok Buffer had not shown live after 4 minutes kept
    "processing via Buffer" for good - nobody looked again, so a post Buffer later refused stayed
    invisible. Each run asks Buffer once (one call per account) about those clips, up to 6 times
    each: live -> posted with its link; refused -> back to the normal TikTok retry. Returns how
    many clips changed."""
    import re as _re
    waiting = [c for c in clips
               if str((c.get("status") or {}).get("tiktok", "")).startswith("processing via Buffer")
               and c.get("buffer_checks", 0) < 6]
    changed = 0
    by = {}
    for c in waiting:
        by.setdefault(_buf_prefix(c), []).append(c)
    q = """query($o:OrganizationId!,$c:ChannelId!){ posts(first:50, input:{ organizationId:$o
           filter:{ channelIds:[$c] } }) { edges { node { id status externalLink error { message } } } } }"""
    for p, cs in by.items():
        key, chan, org = (os.environ.get(p + k, "").strip() for k in ("BUFFER_API_KEY", "BUFFER_TIKTOK_CHANNEL", "BUFFER_ORG_ID"))
        if not (key and chan and org):
            continue
        try:
            nodes = {e["node"]["id"]: e["node"] for e in
                     ((_buffer_gql(key, q, {"o": org, "c": chan}).get("data") or {}).get("posts") or {}).get("edges", [])}
        except Exception as e:
            print(f"  buffer settle: {type(e).__name__}: {str(e)[:120]}", flush=True)
            continue
        for c in cs:
            m = _re.search(r"Buffer post (\w+)", c["status"]["tiktok"])
            n = nodes.get(m.group(1)) if m else None
            c["buffer_checks"] = c.get("buffer_checks", 0) + 1
            changed += 1
            if n and n.get("status") == "sent" and n.get("externalLink"):
                c["status"]["tiktok"] = "posted"
                c.setdefault("links", {})["tiktok"] = n["externalLink"]
                print(f"  buffer settle: {c['file']} is live on TikTok", flush=True)
            elif n and n.get("status") == "error":
                # NOT SENT AGAIN (30 Dec 2026): Buffer's late "error" can come after the video is already live
                # (WB KT_THE28/01 went up twice). A missed TikTok costs one post; a double costs a strike.
                msg = ((n.get("error") or {}).get("message") or "")[:100]
                c["status"]["tiktok"] = f"Buffer reported a problem after sending ({msg}) - not sent again, so it can never post twice"
                c.pop("tiktok_retry", None)
                print(f"  buffer settle: {c['file']} - Buffer reported '{msg}' after sending; not re-sent", flush=True)
            elif c["buffer_checks"] >= 6:
                c["status"]["tiktok"] = c["status"]["tiktok"].replace(
                    "not confirmed live after 4 min", "Buffer never confirmed it live (checked 6 times)")
    return changed


def _buffer_upload(key, org, path):
    """Upload a file to Buffer (tus) and return the asset id, or raise."""
    import base64
    size = os.path.getsize(path)
    meta = ",".join(f"{k} {base64.b64encode(v.encode()).decode()}"
                    for k, v in (("filename", os.path.basename(path)), ("organizationId", org)))
    head = {"Authorization": "Bearer " + key, "Tus-Resumable": "1.0.0", "Upload-Metadata": meta,
            "Upload-Length": str(size)}
    part = 48 * 1024 * 1024
    if size <= part:                     # one request carries the whole file (Buffer: up to 100 MB)
        with open(path, "rb") as fh:
            r = requests.post(BUFFER_UP, data=fh.read(), timeout=T * 8,
                              headers={**head, "Content-Type": "application/offset+octet-stream"})
        if r.status_code != 201:
            raise RuntimeError(f"upload {r.status_code}: {r.text[:160]}")
        return r.json()["id"]
    r = requests.post(BUFFER_UP, headers=head, timeout=T)           # bigger: create, then send in parts
    loc = r.headers.get("Location", "")
    if r.status_code != 201 or not loc:
        raise RuntimeError(f"upload create {r.status_code}: {r.text[:160]}")
    if loc.startswith("/"):
        loc = "https://uploads.buffer.com" + loc
    off, last = 0, None
    with open(path, "rb") as fh:
        while off < size:
            blob = fh.read(part)
            last = requests.patch(loc, data=blob, timeout=T * 8, headers={
                "Authorization": "Bearer " + key, "Tus-Resumable": "1.0.0", "Upload-Offset": str(off),
                "Content-Type": "application/offset+octet-stream"})
            if last.status_code not in (200, 201, 204):
                raise RuntimeError(f"upload part at {off} {last.status_code}: {last.text[:160]}")
            off += len(blob)
    return last.json()["id"]


def tiktok_via_buffer(path, caption, clip=None):
    """Publish on TikTok through Buffer. Returns ("posted", link), a "processing via Buffer" status, or
    None when Buffer is off or failed (the caller then sends the clip to the drafts as before)."""
    if not _buffer_on(clip):
        return None
    _p = _buf_prefix(clip)
    key, chan, org = (os.environ.get(_p + k, "").strip() for k in ("BUFFER_API_KEY", "BUFFER_TIKTOK_CHANNEL", "BUFFER_ORG_ID"))
    if not (key and chan and org):
        print("  buffer: TIKTOK_VIA=buffer but key/channel/org missing - drafts as before", flush=True)
        return None
    # FEW CALLS (5 Dec 2026): Buffer's free plan allows 1,000 API calls a month PER CHANNEL (developers.buffer.com,
    # api-limits). 5 TikToks a day = 150 posts a month, so a post may cost ~6 calls: no separate daily-limit
    # question (a full day makes createPost refuse, and that falls back to the drafts), one never-twice check,
    # one createPost, and a read-back once a minute for 4 minutes (was every 15 s: up to 19 calls a post).
    try:
        # NEVER TWICE: a clip whose caption opens like one Buffer already sent is that clip (the 4 Dec test
        # clip was still queued for 5 Dec). Same rule as already_on_instagram.
        need = (body_lines(caption) or [""])[0][:45].lower()
        if len(need) >= 12:
            seen = _buffer_gql(key, """query($o:OrganizationId!,$c:ChannelId!){ posts(first:30, input:{ organizationId:$o
                   filter:{ channelIds:[$c] } }) { edges { node { status text externalLink } } } }""", {"o": org, "c": chan})
            for e in ((seen.get("data") or {}).get("posts") or {}).get("edges", []):
                n = e["node"]
                if n.get("status") == "sent" and need in (n.get("text") or "").lower():
                    print("  buffer: already on TikTok - not posting it twice", flush=True)
                    return "posted", n.get("externalLink") or ""
                # A POST BUFFER CALLS "ERROR" MAY STILL BE LIVE (30 Dec 2026, WB KT_THE28/01 went up twice):
                # any earlier Buffer post of this caption, whatever Buffer says about it, means never again.
                if need in (n.get("text") or "").lower():
                    print(f"  buffer: this clip was already handed to TikTok once (Buffer says {n.get('status')}) - never twice", flush=True)
                    return f"not sent again - TikTok already got this clip once through Buffer ({n.get('status')}); never twice"
        asset = _buffer_upload(key, org, path)
        r = _buffer_gql(key, """mutation($t:String!,$c:ChannelId!,$a:AssetId!){ createPost(input:{ text:$t channelId:$c
              schedulingType:automatic mode:shareNow assets:[{ video:{ id:$a metadata:{ thumbnailOffset:__OFF__ } } }] }) {
              ... on PostActionSuccess { post { id status } } ... on MutationError { message } } }""".replace(
                            "__OFF__", "0" if path in COVER_PAINTED else "1000"),
                        {"t": caption[:2200], "c": chan, "a": asset})
        post = ((r.get("data") or {}).get("createPost") or {}).get("post")
        if not post:
            print(f"  buffer: createPost refused - {str(r)[:200]} - drafts as before", flush=True)
            return None
        import time as _t
        q = """query($o:OrganizationId!,$c:ChannelId!){ posts(first:10, input:{ organizationId:$o
               filter:{ channelIds:[$c] } }) { edges { node { id status externalLink error { message } } } } }"""
        for _ in range(4):
            _t.sleep(60)
            for e in ((_buffer_gql(key, q, {"o": org, "c": chan}).get("data") or {}).get("posts") or {}).get("edges", []):
                n = e["node"]
                if n["id"] != post["id"]:
                    continue
                if n["status"] == "sent" and n.get("externalLink"):
                    return "posted", n["externalLink"]
                if n["status"] == "error":
                    msg = ((n.get("error") or {}).get("message") or "")[:140]
                    print(f"  buffer: TikTok refused it - {msg} - drafts as before", flush=True)
                    return None
        return f"processing via Buffer - not confirmed live after 4 min (Buffer post {post['id']})"
    except Exception as e:
        print(f"  buffer: {type(e).__name__}: {str(e)[:160]} - drafts as before", flush=True)
        return None


def tiktok(path, caption, public_url, clip=None):
    path = tiktok_cover_first(path, public_url, clip)
    if (clip or {}).get("endcard") and not os.path.basename(str(path)).startswith("tt_"):
        # the cut copy failed: the original still ends on the ebook card - never send that to TikTok
        return "not for TikTok - the end card could not be cut off (copy failed)"
    # 5 Dec 2026: KT TikTok connected in Buffer (publishes by itself). ONLY Kamay's own brands: the Buffer
    # channel is KT's TikTok, and an AR clip sent there would land on Kevin's account (see _cfg, 30 Aug).
    # NEVER TWICE THROUGH BUFFER (30 Dec 2026): a clip that already reached Buffer is never handed over again.
    _prev = str(((clip or {}).get("status") or {}).get("tiktok", ""))
    if _buffer_on(clip) and ("Buffer post " in _prev or "after sending" in _prev or "Buffer refused it later" in _prev
                             or "Buffer never confirmed" in _prev or ((clip or {}).get("links") or {}).get("tiktok")):
        return "not sent again - TikTok already got this clip once through Buffer; never twice"
    _bf = tiktok_via_buffer(path, caption, clip)
    if _bf:
        return _bf
    (key, secret, refresh), missing = _cfg(
        "TT_CLIENT_KEY", "TT_CLIENT_SECRET", "TT_REFRESH_TOKEN",
        brand=brand_of(clip))
    if missing:
        return "not configured: " + ", ".join(missing)
    r = requests.post("https://open.tiktokapis.com/v2/oauth/token/", timeout=T,
                      headers={"Content-Type": "application/x-www-form-urlencoded"},
                      data={"client_key": key, "client_secret": secret,
                            "grant_type": "refresh_token", "refresh_token": refresh})
    d = _j(r)
    if "access_token" not in d:
        return f"token refresh failed {r.status_code}: {str(d)[:160]}"
    tok = d["access_token"]
    size = os.path.getsize(path)
    # TIKTOK'S CHUNK ARITHMETIC IS NOT ceil(), 1 Sept 2026. Six clips came back
    # "init failed 400: The total chunk count is invalid", and every one of them
    # was a LARGE file - 133s to 166s. With CHUNK=60MB a 65MB clip gave
    # ceil(65/60) = 2, but TikTok computes floor(video_size / chunk_size) = 1 and
    # rejects any count that disagrees. Its final chunk is allowed to run over
    # chunk_size, which is exactly why the count is a floor and not a ceiling.
    #
    # So: one chunk whenever the file fits under the 64MB ceiling, otherwise
    # split into equal chunks that divide cleanly and let the last one absorb the
    # remainder. This is why Kamay got no TikTok draft while the other three
    # platforms posted the same clip fine - the failure was ours, on his longest
    # and best clips only.
    if size <= CHUNK:
        chunk, count = size, 1
    else:
        count = math.ceil(size / CHUNK)
        chunk = size // count
    last = size - chunk * (count - 1)
    init = requests.post(
        "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/",
        headers={"Authorization": f"Bearer {tok}",
                 "Content-Type": "application/json; charset=UTF-8"},
        data=json.dumps({"source_info": {
            "source": "FILE_UPLOAD", "video_size": size,
            "chunk_size": chunk, "total_chunk_count": count}}), timeout=T)
    d = _j(init)
    url = (d.get("data") or {}).get("upload_url")
    publish_id = (d.get("data") or {}).get("publish_id")
    if not url:
        return f"init failed {init.status_code}: {str(d)[:200]}"
    with open(path, "rb") as fh:
        for i in range(count):
            blob = fh.read(last if i == count - 1 else chunk)
            lo = i * chunk
            up = requests.put(url, data=blob, timeout=T * 8, headers={
                "Content-Type": "video/mp4",
                "Content-Length": str(len(blob)),
                "Content-Range": f"bytes {lo}-{lo + len(blob) - 1}/{size}"})
            if up.status_code not in (200, 201, 206):
                return f"chunk {i+1}/{count} failed {up.status_code}: {up.text[:160]}"

    # ASK TIKTOK WHAT ACTUALLY HAPPENED. 9 Sept 2026, Yaren: "i have not gotten
    # any videos in my notifications on tiktok today" - while the board showed
    # seventeen consecutive successes, five of them hers.
    #
    # This function used to return the success string the instant the last chunk
    # uploaded. But the upload is only the HANDOFF: TikTok then transcodes and
    # delivers asynchronously, and it can fail after a clean 200 - unsupported
    # frame rate, duration limits, a revoked scope, spam heuristics. We were
    # reporting "in your inbox" having never asked whether it arrived. Same
    # shape as every other bug this system has had.
    #
    # init returns a publish_id; /status/fetch/ turns it into the truth.
    # SEND_TO_USER_INBOX is the terminal success for an inbox upload.
    if not publish_id:
        return "uploaded, but TikTok returned no publish_id - cannot confirm"
    import time as _t
    last = {}
    # 15 Oct 2026, WB's first clip: "still processing after ~40s" and it never
    # reached the inbox - and with no publish_id kept, nobody could ask why. Wait
    # up to ~3 minutes for TikTok's final word, and always keep the id.
    deadline = _t.time() + 180
    attempt = 0
    while _t.time() < deadline:
        _t.sleep(min(4 + attempt * 3, 20)); attempt += 1
        st = requests.post(
            "https://open.tiktokapis.com/v2/post/publish/status/fetch/",
            headers={"Authorization": f"Bearer {tok}",
                     "Content-Type": "application/json; charset=UTF-8"},
            data=json.dumps({"publish_id": publish_id}), timeout=T)
        last = _j(st)
        info = (last.get("data") or {})
        status = info.get("status")
        if status in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"):
            return "in your TikTok inbox - open TikTok and tap post"
        if status == "FAILED":
            reason = info.get("fail_reason") or str(last)[:160]
            return f"TikTok REJECTED it: {reason} (publish_id {publish_id})"
    return ("uploaded but TikTok still processing after ~3 min - "
            f"last status {str((last.get('data') or {}).get('status'))[:60]} (publish_id {publish_id})")


def already_on_instagram(caption, brand=""):
    """Is a post with this caption ALREADY live on THIS BRAND'S account?

    The board's own done-flags are not trustworthy: they are set by this system,
    and Kamay also posts by hand from his phone, so the two drift apart. On
    24 Aug that drift published a clip he had already posted himself. Instagram
    is the only thing that knows what is really on the account, so ask it.

    Matched on the first distinctive line of the caption rather than the whole
    string, because he edits wording on the phone before posting.
    """
    (ig, tok), missing = _cfg("IG_USER_ID", "IG_ACCESS_TOKEN", brand=brand)
    if missing or not caption:
        return None                      # cannot tell - do not claim either way
    # THE NEEDLE IS THE CLIP'S OWN WORDS (17 Dec 2026). It was the first 45 characters of the first
    # line body_lines kept - and that was the "Want the full recipe? Comment WISH ..." ask (it does not
    # START with "Comment") on KT, or "On the Kevin Trudeau Show, Kevin Trudeau poin..." on WB, both
    # shared by many clips. Any earlier reel matched, the clip was marked "posted" and never reached
    # Instagram (the Bruce Lee clip, 17 Dec, carried the cursive reel's link). Now: the caption's text
    # without the comment ask, links or hashtags, first 100 characters - one clip's words.
    lines = [l for l in body_lines(caption)
             if not ("comment" in l.lower() and any(q in l for q in '"\u201c\u201d'))]
    if not lines:
        return None
    needle = " ".join(lines)[:100].lower()
    if len(needle) < 30:
        return None
    try:
        for m in recent_instagram(tok, ig):
            if needle in " ".join((m.get("caption") or "").split()).lower():
                return m.get("permalink") or "already posted"
    except Exception:
        return None
    return False


def recent_instagram(tok, ig, want=150):
    """The account's own history, paged. 50 was not enough - it is one month of
    posting at 5 a day, and the whole point is to compare against everything."""
    out, url = [], (f"https://graph.facebook.com/v21.0/{ig}/media"
                    f"?fields=caption,permalink,timestamp&limit=100"
                    f"&access_token={tok}")
    while url and len(out) < want:
        d = _j(requests.get(url, timeout=T))
        out += d.get("data", [])
        url = (d.get("paging") or {}).get("next")
    return out


def hand_posted(clip, since_utc, known_text="", known_caps=()):
    """Did Kamay post this clip on Instagram HIMSELF since `since_utc`? (15 Nov 2026)

    A movie clip can wait for him: he posts it from his phone with one of Instagram's own
    tracks under it (the posting API cannot attach those). He may paste our description or
    write his own, so the caption is not the test. The test: a reel on the account, newer than
    the moment the clip was released to him, that this machine did not post (its address is in
    none of our records). Returns its link, False (nothing there), or None (could not ask)."""
    (ig, tok), missing = _cfg("IG_USER_ID", "IG_ACCESS_TOKEN", brand=brand_of(clip))
    if missing:
        return None
    ours = set(re.findall(r"instagram\.com/(?:reels?|p)/([A-Za-z0-9_-]+)", known_text or ""))
    # THE MACHINE'S OWN HOOK-TEST REELS ARE NOT HIS POST (15 Nov 2026). trials.py posts a trial
    # reel on this account about every two hours and records only its media id (variants.json),
    # never its address - so the first version of this check would have taken one for his
    # hand-post and skipped Instagram for the movie clip. Our ids are matched too, and a reel
    # only counts as his when its description is NOT one of ours: a trial reel carries the
    # description of the clip it tests, which is in the manifest.
    our_ids = set(re.findall(r"\b(1[78]\d{15})\b", known_text or ""))
    try:
        url = (f"https://graph.facebook.com/v21.0/{ig}/media"
               f"?fields=id,caption,permalink,timestamp,media_product_type&limit=40&access_token={tok}")
        for m in _j(requests.get(url, timeout=T)).get("data", []):
            if (m.get("timestamp") or "")[:19] < since_utc[:19]:
                continue
            code = re.search(r"/(?:reels?|p)/([A-Za-z0-9_-]+)", m.get("permalink") or "")
            if (code and code[1] in ours) or str(m.get("id")) in our_ids:
                continue
            cap = (m.get("caption") or "").strip()
            mine = (clip.get("caption") or "").strip()
            first = lambda t: re.sub(r"\s+", " ", t)[:60].lower()
            if cap and known_caps and first(cap) in known_caps and first(cap) != first(mine):
                continue                     # the description of ANOTHER clip of ours: a trial reel
            return m.get("permalink") or "posted by hand"
    except Exception:
        return None
    return False


def audit_instagram(clips):
    """Which clips claim Instagram success but are not on their OWN account?

    Returns the indexes. This is the answer to the 24 Aug failure: a clip was
    marked posted, done, and finished, and nothing was ever on the profile. The
    system that publishes cannot also be the system that certifies - so once an
    hour the account itself is asked, and anything that cannot be found is put
    back into the queue with the truth written next to it.

    Uses the same matcher as the pre-post duplicate guard, deliberately. If this
    says a post is missing, that guard will agree, so re-posting cannot produce
    a duplicate: the two can never disagree about what is on the account.

    30 AUG, PER BRAND - AND THIS ONE WOULD HAVE HURT. It asked ONE account about
    EVERY clip. The moment a second brand posts, its clips are not on the
    account being asked, so the audit calls every one of them missing, clears
    done, clears posted_at, clears scheduled_at - and the planner gives it a new
    slot and posts it AGAIN. Once an hour. Forever. The guard that exists to
    stop exactly that (already_on_instagram) was reading the same wrong account,
    so it would have agreed every time. Brand two would have spammed its own
    followers with the same six clips.

    Now each set of credentials is asked about its own clips only, and results
    are cached per (account, token) so twelve KT_* folders still cost one fetch.
    A brand whose credentials are not set is SKIPPED: no account to ask means no
    accusation. Never accuse on silence.
    """
    by_prefix = {}
    for i, c in enumerate(clips):
        if (c.get("status") or {}).get("instagram") != "posted":
            continue
        by_prefix.setdefault(cred_prefix(brand_of(c)), []).append(i)

    cache, bad = {}, []
    for prefix, idxs in by_prefix.items():
        (ig, tok), missing = _cfg("IG_USER_ID", "IG_ACCESS_TOKEN", brand=prefix)
        if missing:
            continue
        if (ig, tok) not in cache:
            try:
                media = recent_instagram(tok, ig)
                cache[(ig, tok)] = (
                    [(m.get("caption") or "").lower() for m in media],
                    {(m.get("permalink") or "").rstrip("/").rsplit("/", 1)[-1]
                     for m in media if m.get("permalink")})
            except Exception:
                cache[(ig, tok)] = None   # cannot tell - never accuse on a timeout
        if not cache[(ig, tok)]:
            continue
        haystack, shortcodes = cache[(ig, tok)]
        if not haystack:
            continue
        for i in idxs:
            c = clips[i]
            # IDENTIFY BY PERMALINK, NOT BY CAPTION. 3 Sept 2026: this audit
            # matched a post by the first line of its caption, and Kamay found
            # the same clip published twice - "I was in the room when they built
            # it" and "I worked with the credit card companies" are the SAME
            # video. The cause was mine: I rewrote every caption twice, so the
            # audit went looking for the new first line, could not find it on a
            # post made with the old one, declared it missing and re-queued it.
            #
            # A caption is editable - by me, and by Kamay on his phone. A
            # permalink is not. When we recorded one at publish time, that is
            # the identity of the post and the only thing worth checking.
            link = (c.get("links") or {}).get("instagram") or ""
            code = link.rstrip("/").rsplit("/", 1)[-1] if "/reel/" in link \
                or "/p/" in link else ""
            if code:
                if code not in shortcodes:
                    bad.append(i)
                continue
            # No permalink recorded (older posts): fall back to the caption, but
            # only when it is still the caption we posted WITH. caption_at_post
            # is written at publish time and never rewritten afterwards.
            text = c.get("caption_at_post") or c.get("caption", "")
            lines = body_lines(text)
            if not lines:
                continue
            needle = lines[0][:45].lower()
            if len(needle) < 12:
                continue
            if not any(needle in h for h in haystack):
                bad.append(i)
    return sorted(bad)


# THE EASY ROUTE: UPLOAD-POST (14 Oct 2026). Connecting a member's own Meta app, Google
# Cloud project and TikTok developer app is the wall a member hit ("complicated to set
# up"), and TikTok refuses personal apps outright. Upload-Post is an approved publisher:
# the member logs into each platform once in its dashboard, and one API key posts to all
# four - TikTok included, public, no thumb. Dormant unless UPLOADPOST_API_KEY is set
# (per brand, like every credential). The Idempotency-Key is the clip + platform, so a
# retry or a lost state commit can never publish the same clip twice.
UP = "https://api.upload-post.com/api"


def uploadpost_platforms(brand):
    (key,), missing = _cfg("UPLOADPOST_API_KEY", brand=brand)
    if missing:
        return set()
    raw = os.environ.get(cred_prefix(brand) + "_UPLOADPOST_PLATFORMS") or os.environ.get(
        "UPLOADPOST_PLATFORMS") or "tiktok,instagram,youtube,facebook"
    return {p.strip() for p in raw.split(",") if p.strip()}


def via_uploadpost(name, path, caption, public_url, clip=None):
    import hashlib
    brand = brand_of(clip)
    (key, user), missing = _cfg("UPLOADPOST_API_KEY", "UPLOADPOST_USER", brand=brand)
    if missing:
        return "not configured: " + ", ".join(missing)
    if not str(public_url).startswith("https://"):
        return "upload-post needs a public https link to the clip"
    first = next((l for l in caption.splitlines() if l.strip()), "")[:95]
    title = (clip or {}).get("hook") or first
    if isinstance(title, list):
        title = " ".join(title)
    form = [("user", user), ("platform[]", name), ("video", public_url),
            ("title", str(title)[:95]), ("async_upload", "true")]
    if name == "youtube":
        form += [("youtube_title", f"{str(title)[:90]} #shorts"), ("youtube_description", caption),
                 ("privacyStatus", "public")]
    elif name == "instagram":
        form += [("instagram_title", caption), ("media_type", "REELS"), ("share_to_feed", "true")]
    elif name == "facebook":
        page = os.environ.get(cred_prefix(brand) + "_UPLOADPOST_FB_PAGE") or os.environ.get("UPLOADPOST_FB_PAGE", "")
        form += [("facebook_title", first), ("facebook_description", caption),
                 ("facebook_media_type", "REELS")] + ([("facebook_page_id", page)] if page else [])
    elif name == "tiktok":
        form += [("tiktok_title", caption[:2200]), ("post_mode", "DIRECT_POST")]
    idem = hashlib.sha1(f"{(clip or {}).get('file', path)}|{name}".encode()).hexdigest()
    h = {"Authorization": f"Apikey {key}", "Idempotency-Key": idem}
    r = requests.post(f"{UP}/upload", headers=h, files=[(k, (None, str(v))) for k, v in form], timeout=120)
    d = _j(r)
    if r.status_code >= 400 or d.get("success") is False:
        return f"upload-post refused ({r.status_code}): {str(d.get('message') or d.get('error') or d)[:160]}"

    def result(d):
        res = d.get("results") or {}
        one = res.get(name) if isinstance(res, dict) else next(
            (x for x in res if isinstance(x, dict) and x.get("platform") == name), None)
        if isinstance(one, dict):
            if one.get("skipped"):
                return f"upload-post: {name} is not connected in the dashboard"
            if one.get("success") and (one.get("url") or one.get("post_id")):
                return "posted", one.get("url") or ""
            if one.get("error"):
                return f"upload-post error: {str(one['error'])[:160]}"
        return None

    got = result(d)
    rid = d.get("request_id")
    for _ in range(24):                      # up to ~6 minutes for TikTok/YouTube processing
        if got or not rid:
            break
        time.sleep(15)
        got = result(_j(requests.get(f"{UP}/uploadposts/status", headers=h,
                                     params={"request_id": rid}, timeout=T)))
    # Not confirmed is NOT "posted" (verify the artifact, not the call). The next run
    # retries, and the Idempotency-Key hands back the same job instead of a second post.
    return got or f"upload-post accepted, not yet confirmed (request {rid})"


ADAPTERS = {"tiktok": tiktok, "instagram": instagram,
            "youtube": youtube, "facebook": facebook}
ENABLED = [p.strip() for p in
           (os.environ.get("KT_PLATFORMS") or "instagram,facebook").split(",")
           if p.strip()]



def backfill_covers(clips, media, limit=5):
    """Give already-published Shorts the cover we chose. A few per run.

    31 Aug 2026. Twenty-four live Shorts were still on YouTube's own auto-picked
    frame - covers reading "AS THE ICE" and "TO BE A CAP" on videos doing a
    thousand views each - because set_cover only existed from the day it shipped
    and everything before that predates it.

    PACED ON PURPOSE. Fixing them in one pass returned 429 "uploaded too many
    thumbnails recently" on 23 of 24. The daily allowance is small and
    undocumented, and spending it in a burst also starves that day's scheduled
    posts, which set their cover at publish time. So: a handful per run, stop
    dead on the first 429, and mark each one so it is never retried.

    Runs on the server precisely so it needs nobody's laptop and nobody's
    attention. Kamay does not run commands and should not have to.

    Returns the files it covered.
    """
    (cid, secret, refresh), missing = _cfg(
        "YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")
    if missing:
        return []
    r = requests.post("https://oauth2.googleapis.com/token", timeout=T, data={
        "client_id": cid, "client_secret": secret,
        "refresh_token": refresh, "grant_type": "refresh_token"})
    tok = _j(r).get("access_token")
    if not tok:
        return []
    done = []
    for c in clips:
        if len(done) >= limit:
            break
        if c.get("cover_set") or c.get("file", "").startswith("AR_"):
            continue
        link = (c.get("links") or {}).get("youtube") or ""
        if "/shorts/" not in link:
            continue
        stem = os.path.splitext(c["file"])[0]
        cover = next((os.path.join(media, stem + sfx)
                      for sfx in ("__yt59__thumb.jpg", "__thumb.jpg")
                      if os.path.exists(os.path.join(media, stem + sfx))), None)
        if not cover:
            continue
        try:
            resp = requests.post(
                "https://www.googleapis.com/upload/youtube/v3/thumbnails/set",
                params={"videoId": link.rsplit("/", 1)[-1]}, timeout=T,
                headers={"Authorization": "Bearer " + tok,
                         "Content-Type": "image/jpeg"},
                data=open(cover, "rb").read())
        except Exception:
            break
        if resp.status_code == 429:
            break                      # out of allowance; try again tomorrow
        if resp.status_code < 300:
            c["cover_set"] = True
            done.append(c["file"])
        else:
            c["cover_set"] = True      # a permanent failure must not loop daily
    return done


# TIKTOK TAKES DOWN CLAIMS THE OTHER THREE KEEP (25 Dec 2026, Kamay: "Yes to 1 and 2").
# The same gate as wb-factory: a clip whose hook or caption matches state/tiktok_avoid.json still
# posts to Instagram, Facebook and YouTube, it just never goes to TikTok - a takedown is a strike on
# the account, a skipped clip costs nothing. No file, no gate.
_AVOID = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "state", "tiktok_avoid.json")



# NEVER SEND TIKTOK A CLIP IT ALREADY HAS (28 Dec 2026). On 27 Dec KT re-uploaded KT_CURTAIN, a reel that had
# been on TikTok since 8 Dec: its status had been overwritten ("not sent - 5 API uploads a day"), so the
# winner rule took it for one that never went. TikTok treats a second upload of the same video as duplicate
# content and pulls it, and every take-down cuts the reach of the account's next posts (KT's next two got 30
# and 0 views). The account's own record (state/tiktok_history.json, written from TikTok's list of the
# account's videos) is the truth, whatever the status says: a clip TikTok shows, or took down, is never sent again.
def tiktok_already(clip):
    """'' when TikTok has never had this clip, else why it must not be sent again."""
    try:
        h = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                        "state", "tiktok_history.json")))
    except (OSError, ValueError):
        return ""
    f = str(clip.get("file", ""))
    if any(g.get("file") == f for g in (h.get("gone") or [])):
        return "not for TikTok - TikTok took this clip down before; never upload it twice"
    if f in (h.get("seen") or {}):
        return "posted"
    return ""


def tiktok_risk(clip):
    """The avoided topic this clip's hook or caption touches, or ''."""
    try:
        topics = json.load(open(_AVOID)).get("topics", {})
    except (OSError, ValueError):
        return ""
    hook = clip.get("hook") or ""
    hook = " ".join(hook) if isinstance(hook, list) else hook
    text = (hook + " " + (clip.get("caption") or "") + " "
            + (clip.get("file") or "").replace("-", " ").replace("_", " ")).lower()
    for name, rx in topics.items():
        if isinstance(rx, str) and re.search(rx, text, re.I):
            return name
    return ""



# THE FULL-SCREEN TEST (26 Dec 2026, Kamay: "Yes, test it"). KT Instagram keeps the banded archive
# look he chose. On TikTok and Facebook, half of the KT clips (a stable hash of the file name, so a
# clip is always in the same half) go out in the full-screen copy the factory already renders for
# YouTube (Kevin's face filling the phone, "__ytfull_regular" first because "__ytfull" can be a
# reaction cut). The other half stay banded. YouTube is not split: full-screen there is already
# proven (19 Nov, YouTube Studio: 90-92% stayed vs 47-79% banded). Each send is written to
# state/look_test.json so the read compares like with like. KT_FULL_TEST=off stops it.
LOOK_TEST_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "state", "look_test.json")


def look_arm(clip):
    """'full' or 'banded' for a KT archive-look clip in the test, '' for anything else."""
    if (os.environ.get("KT_FULL_TEST") or "on").lower() == "off":
        return ""
    acct = cred_prefix(brand_of(clip))
    if ("KT" if acct in FALLBACK_BRANDS else acct) != "KT" or str(clip.get("look") or "") != "archive":
        return ""
    import hashlib
    return "full" if int(hashlib.md5(str(clip.get("file", "")).encode()).hexdigest(), 16) % 2 else "banded"


def full_copy(path, public_url):
    """(path, url) of the full-screen copy beside a clip, or None when there is none."""
    for sfx in ("__ytfull_regular", "__ytfull"):
        fp = os.path.splitext(path)[0] + sfx + ".mp4"
        fu = str(public_url or "")[:-4] + sfx + ".mp4" if str(public_url or "").endswith(".mp4") else ""
        if not (os.path.exists(fp) and os.path.getsize(fp) > 1_000_000) and fu.startswith("https://"):
            try:
                r = requests.get(fu, timeout=300, stream=True)
                if r.status_code == 200:
                    with open(fp, "wb") as fh:
                        for chunk in r.iter_content(1 << 20):
                            fh.write(chunk)
            except Exception:
                pass
        if os.path.exists(fp) and os.path.getsize(fp) > 1_000_000:
            return fp, fu
        if os.path.exists(fp):
            os.remove(fp)
    return None


def _look_log(clip, platform, look, result):
    try:
        d = json.load(open(LOOK_TEST_FILE)) if os.path.exists(LOOK_TEST_FILE) else {}
        e = d.setdefault(str(clip.get("file", "")), {"arm": look_arm(clip)})
        if clip.get("tiktok_winner"):
            e["winner"] = clip["tiktok_winner"]
        e[platform] = {"look": look, "at": time.strftime("%Y-%m-%dT%H:%M", time.gmtime()),
                       "result": str(result)[:60]}
        json.dump(d, open(LOOK_TEST_FILE, "w"), indent=1, ensure_ascii=False)
    except Exception:
        pass                                   # the record is a nice-to-have, never a failure


def publish(clip, path, public_url, only=None):
    """Run every enabled adapter. Returns (status_by_platform, link_by_platform).

    `only` restricts the run to a set of platform names - that is what a retry
    uses so a clip that reached Instagram but not Facebook re-attempts Facebook
    alone, and can never double-post the one that worked.
    """
    out, links = {}, dict(clip.get("links") or {})

    # FACEBOOK GOES FIRST, BECAUSE IT IS THE ONLY ONE THAT CAN SAY "ALREADY".
    #
    # 3 Sept 2026. The board's history begins on 30 August - everything posted
    # before that lost its posted_at, so the planner believed those clips had
    # never gone out and scheduled them all over again. Instagram, YouTube and
    # TikTok published the repeats without complaint. Facebook fingerprinted
    # each one, matched a reel it already had, and returned the ORIGINAL, which
    # is why Facebook looked like the platform that had stopped working when it
    # was the only one telling the truth.
    #
    # Facebook ran LAST, so by the time it noticed, Instagram had already
    # published. Running it first turns that fingerprint into a gate: if
    # Facebook says it already has this video, nothing else posts.
    order = ([p for p in ENABLED if p == "facebook"]
             + [p for p in ENABLED if p != "facebook"])
    # ONE ACCOUNT'S PLATFORM CAN BE SWITCHED OFF WITHOUT TOUCHING THE OTHER (11 Oct 2026).
    # KT_PLATFORMS is shared by Kamay and Yaren. Kamay's TikTok was flagged and his
    # Facebook page restricted (code 368), and he posts the new ones by hand - so
    # KT_PLATFORMS_OFF=tiktok,facebook stops his, while Yaren's keep posting.
    _acct = cred_prefix(brand_of(clip))
    _acct = "KT" if _acct in FALLBACK_BRANDS else _acct        # MINDSET_* posts as Kamay
    off = {p.strip() for p in os.environ.get(_acct + "_PLATFORMS_OFF", "").split(",") if p.strip()}
    for name in order:
        if name in off:
            out[name] = clip.get("status", {}).get(name) or "off for this account"
            continue
        if name == "tiktok" and not (only and name not in only):
            _had = tiktok_already(clip)                 # never twice on TikTok (28 Dec 2026)
            if _had:
                out[name] = _had
                continue
            risk = "" if clip.get("tiktok_winner") else tiktok_risk(clip)    # a proven winner passes (26 Dec 2026)
            if risk:
                out[name] = f"not for TikTok - {risk} (state/tiktok_avoid.json)"
                continue
        if name != "facebook" and str(out.get("facebook", "")).startswith(
                "DUPLICATE"):
            out[name] = "skipped - already published, see Facebook"
            continue
        if only and name not in only:
            if clip.get("status", {}).get(name):
                out[name] = clip["status"][name]
            continue
        fn = ADAPTERS.get(name)
        if name in uploadpost_platforms(brand_of(clip)):
            fn = (lambda n: lambda p, c, u, cl: via_uploadpost(n, p, c, u, cl))(name)
        if not fn:
            out[name] = "unknown platform"
            continue
        if clip.get("status", {}).get(name) == "posted":
            out[name] = "posted"          # never double-post
            continue
        if name == "instagram":
            live = already_on_instagram(clip.get("caption", ""), brand_of(clip))
            if live:
                out[name] = "posted"
                links[name] = live if str(live).startswith("http") else ""
                continue
        try:
            # EACH PLATFORM GETS ITS OWN CTA. See caption_for: Instagram and
            # TikTok cannot carry a clickable link, YouTube and Facebook can,
            # and we were making people on the latter two comment for nothing.
            cap = caption_for(name, clip.get("caption", ""), brand_of(clip),
                              clip.get("cta_keyword", ""),
                              clip.get("cta_kind", ""),
                              clip.get("cta_variant"))
            # A CAPTION WRITTEN TO BE READ AS IT IS (14 Nov 2026). Kamay on the movie clips:
            # "people need to see first thing the call to action". caption_for moves every ask
            # to the END and drops an opening one. A clip carrying "caption_exact" posts its
            # caption word for word; YouTube and Facebook, where a link clicks, get the real
            # link on the line after the opening ask ("caption_link").
            if clip.get("caption_exact"):
                cap = clip.get("caption", "")
                if name in ("youtube", "facebook") and clip.get("caption_link"):
                    head, _sep, rest = cap.partition("\n\n")
                    cap = f"{head}\n{clip['caption_link']}\n\n{rest}"
            if name == "youtube" and cred_prefix(brand_of(clip)) != "AR":
                cap = short_youtube_description(clip)
            _p, _u, _look = path, public_url, ""
            if name in ("tiktok", "facebook") and look_arm(clip):
                _look = "banded"
                if look_arm(clip) == "full":
                    _fc = full_copy(path, public_url)
                    if _fc:
                        _p, _u, _look = _fc[0], _fc[1], "full"
            res = fn(_p, cap, _u, clip)
            if _look:
                _look_log(clip, name, _look, res[0] if isinstance(res, tuple) else res)
        except Exception as e:
            res = f"{type(e).__name__}: {e}"
        if isinstance(res, tuple):
            out[name], links[name] = res[0], res[1]
        else:
            out[name] = res
        # A reel that posted also goes to stories. Bonus, never fatal - wrapped
        # so a story failure cannot turn a good reel into a bad status.
        if (name == "instagram" and out.get(name) == "posted" and STORIES_ON
                and "instagram" not in uploadpost_platforms(brand_of(clip))):
            try:
                out["instagram_story"] = instagram_story(path, public_url, clip)
            except Exception as e:
                out["instagram_story"] = f"story error: {type(e).__name__}"
    return out, links


def recent_facebook_reels(page, tok, limit=100):
    """Reel ids on a Page, newest first, with when each was published."""
    out, url = {}, f"https://graph.facebook.com/v21.0/{page}/video_reels"
    params = {"fields": "id,created_time", "limit": 50, "access_token": tok}
    while url and len(out) < limit:
        d = _j(requests.get(url, params=params, timeout=T))
        if d.get("error"):
            raise RuntimeError((d["error"].get("message") or "")[:160])
        for m in d.get("data", []):
            out[str(m.get("id"))] = m.get("created_time", "")
        url = ((d.get("paging") or {}).get("next"))
        params = None
    return out


def audit_facebook(clips):
    """Which clips claim Facebook success but are not on the Page?

    3 SEPT 2026 - AND THE NOTE THAT SAID THIS WAS IMPOSSIBLE WAS WRONG.
    It was written after /feed returned "(#10) requires pages_read_engagement",
    and I concluded from that one refusal that Facebook could not be audited at
    all. Facebook was left as the single unverified platform for ten days.
    /feed is refused; /video_reels, /videos and /posts all answer with the token
    we already hold. One failing endpoint is not a closed door, and I should
    have tried the next one before writing it off.

    What that blindness cost: four clips on 3 Sept reported "posted" and none
    reached the Page. Instagram is audited hourly and would have caught the
    equivalent in an hour.

    Same discipline as audit_instagram: identify by the id recorded at publish
    time, never by caption; skip a brand with no credentials; never accuse on a
    network error.
    """
    by_prefix = {}
    for i, c in enumerate(clips):
        if str((c.get("status") or {}).get("facebook", "")) != "posted":
            continue
        by_prefix.setdefault(cred_prefix(brand_of(c)), []).append(i)

    cache, bad = {}, []
    for prefix, idxs in by_prefix.items():
        (page, tok), missing = fb_post_cfg(prefix)
        if missing:
            continue
        if page not in cache:
            try:
                cache[page] = recent_facebook_reels(page, tok)
            except Exception:
                cache[page] = None        # cannot tell - do not accuse
        live = cache[page]
        if not live:
            continue
        for i in idxs:
            link = (clips[i].get("links") or {}).get("facebook") or ""
            m = re.search(r"/reel/(\d+)", link) or re.search(r"/(\d{6,})", link)
            if not m:
                continue                  # no id recorded - nothing to check
            if m.group(1) not in live:
                bad.append(i)
    return bad
