#!/usr/bin/env python3
"""THE BUTTON FLOW (21 Dec 2026, Kamay: "it needs to be fullyyyyy automatized ... like this format,
super high quality"). KT Instagram only. A keyword comment gets DM 1 with a tap button; each tap
sends the next free gift as a link card and offers the next one with a new button:

  DM 1  free call + Your Wish   [Yes, send me both]  -> free call card (until Dec 31) + Your Wish card
  then  $25 mentoring offer      [Yes, mentor me]     -> mentoring card
                                 [See other options]  -> deluxe hardcover + free shows (mentor offer stays open)
  one reminder ~3 h later if the open offer is not tapped (22 Dec 2026, Kamay).

Every tap answers Instagram's 24-hour rule by itself (they just wrote). A person gets each step once;
someone who stops tapping gets nothing more. Words and links live in state/dm_flow_config.json.
Mode "test": only a comment saying the test keyword gets the buttons; everyone else keeps DM_TEXT.
Mode "live": every keyword comment gets the buttons. Mode "off": nothing here runs.
Never prints a key or a name."""
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, "state", "dm_flow_config.json")
STATE = os.path.join(ROOT, "state", "dm_flow.json")
G = "https://graph.facebook.com/v21.0"
T = 30
MAX_GIFTS = 12                                 # per pass (~3 sends each), well inside the 60 s timeout
DAY = timedelta(hours=23, minutes=30)          # inside Meta's 24 h window, with room to spare
YES = re.compile(r"^\W*(yes+|yeah|yep|yup|ya|si+|sí|ok(ay)?|sure|send|please|pls|y|dale|claro|of course|i want|want)\b",
                 re.I)
# 25 Dec 2026, Kamay "Yes, add the line": DM 1 asks "Reply YES and I'll send you the rest." Any typed reply to
# DM 1 counts as the tap (it opens Instagram's 24 h window), unless it is clearly a no.
NO = re.compile(r"^\W*(no+|nope|nah|stop|unsubscribe|not interested|leave me|don'?t|do not|never)\b", re.I)


def cfg():
    try:
        return json.load(open(CONFIG))
    except (OSError, ValueError):
        return {"mode": "off"}


def load():
    try:
        d = json.load(open(STATE))
    except (OSError, ValueError):
        d = {}
    d.setdefault("people", {})
    d.setdefault("counts", {})
    d.setdefault("errors", [])
    return d


def save(d):
    d["errors"] = d["errors"][-30:]
    cut = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    d["people"] = {k: v for k, v in d["people"].items() if v.get("at", "") >= cut}
    # A SUMMARY ANY CHECK CAN READ (30 Dec 2026). Scheduled checks could not open the repo, so the numbers they
    # need sit at the top of this public file: raw.githubusercontent.com/kamaycampos/kt-machine/main/state/dm_flow.json
    # Counts only - no names, no message text.
    try:
        now_ = datetime.now(timezone.utc)
        days = sorted(d.get("counts", {}))[-7:]
        lc = [v for v in d["people"].values() if v.get("last_call")]
        sm = {"updated_utc": now_.strftime("%Y-%m-%d %H:%M"), "per_day_utc": {k: d["counts"][k] for k in days},
              "last_call_sent_total": len(lc),
              "last_call_people_who_wrote_or_tapped_after": sum(1 for v in lc if v.get("at", "") > v["last_call"]),
              "errors_last_24h": sum(1 for e in d.get("errors", []) if e.get("at", "") >= (now_ - timedelta(days=1)).isoformat()),
              "people_with_an_offer_open": sum(1 for v in d["people"].values() if v.get("open"))}
        try:
            dm = json.load(open(os.path.join(os.path.dirname(STATE), "dms.json")))
            for k in days:
                ig = [r for r in dm.get("sent", {}).values() if r.get("platform") == "instagram" and r.get("sent_at", "")[:10] == k]
                sm["per_day_utc"][k] = {**sm["per_day_utc"][k],
                    "keyword comments answered by bot": sum(1 for r in ig if not str(r.get("message", "")).startswith("skipped")),
                    "keyword comments already answered (Meta rule or by hand)": sum(1 for r in ig if str(r.get("message", "")).startswith("skipped")),
                    "designed reply swapped in": sum(1 for v in dm.get("swapped", {}).values() if v.get("at", "")[:10] == k and v.get("posted"))}
        except Exception:
            pass
        d = {"summary": sm, **{k: v for k, v in d.items() if k != "summary"}}
    except Exception:
        pass
    # written whole or not at all (26 Dec 2026): a timeout mid-write must never leave half a file
    with open(STATE + ".tmp", "w") as _f:
        json.dump(d, _f, indent=1)
    os.replace(STATE + ".tmp", STATE)


def _safe(e):
    return re.sub(r"(access_token=)[^&\s'\"\\]+", r"\1REDACTED", str(e))


def count(d, what):
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    c = d["counts"].setdefault(day, {})
    c[what] = c.get(what, 0) + 1


def today():
    # 27 Dec 2026: Chicago date - the free training page says it "ends December 31 at 11:59 p.m. CT".
    # (was New York, like the captions): the free call stays in the DMs through the
    # whole of Dec 31 ET instead of dropping at 7 PM ET (25 Dec 2026)
    from zoneinfo import ZoneInfo
    return datetime.now(ZoneInfo("America/Chicago")).strftime("%Y-%m-%d")


def S(step):
    """A step's settings. After its "until" date, its "late" settings replace the matching parts
    (22 Dec 2026: the free call is the first gift until it closes on Dec 31)."""
    s = dict(cfg()["steps"][step])
    if s.get("until") and today() > s["until"]:
        s.update(s.get("late") or {})
    return s


def buttons(step):
    s = S(step)
    return s.get("buttons") or [{"title": s["button"], "goto": step}]


def offer(step, link=True):
    """The text with its tap buttons INSIDE the message bubble (Instagram's button template), like
    the sample Kamay sent (21 Dec 2026: the side chip of quick replies was "less easy to see").
    27 Dec 2026, Kamay "Yes, add the button": a step's "link_button" adds a button that opens the gift
    straight away, so someone who never taps still gets it (55% of DM 1s were never tapped)."""
    bs = [{"type": "postback", "title": b["title"], "payload": "KTFLOW_" + b["goto"].upper()} for b in buttons(step)]
    lb = S(step).get("link_button")
    if link and lb and lb.get("url") and (not lb.get("until") or today() <= lb["until"]):
        if lb.get("as_tap"):
            # 28 Dec 2026: as a straight link it cut taps from 47% to 18% (people opened the page and never wrote
            # back, so no follow-ups and no $25 offer). As a tap it sends the gift cards in the chat AND opens
            # Instagram's 24 h window, like "Yes, send me both".
            bs.append({"type": "postback", "title": lb["title"][:20], "payload": "KTFLOW_" + step.upper()})
        else:
            bs.append({"type": "web_url", "url": lb["url"], "title": lb["title"][:20]})
    return {"attachment": {"type": "template", "payload": {"template_type": "button", "text": S(step)["offer"],
            "buttons": bs[:3]}}}


def offer_chip(step):
    """Fallback if Instagram refuses the bubble buttons: the same words with tap chips."""
    return {"text": S(step)["offer"], "quick_replies": [
        {"content_type": "text", "title": b["title"], "payload": "KTFLOW_" + b["goto"].upper()} for b in buttons(step)]}


def send_offer(page, tok, recipient, step, d):
    try:
        return send(page, tok, recipient, offer(step))
    except Exception as e:
        d["errors"].append({"at": datetime.now(timezone.utc).isoformat(), "offer": step, "error": _safe(e)})
    if S(step).get("link_button"):
        # if Instagram ever refuses the link button, the same message goes without it (never a worse DM)
        try:
            return send(page, tok, recipient, offer(step, link=False))
        except Exception as e:
            d["errors"].append({"at": datetime.now(timezone.utc).isoformat(), "offer": step + " (no link)", "error": _safe(e)})
    return send(page, tok, recipient, offer_chip(step))


def hot(d, minutes=10):
    """Someone got an offer in the last few minutes: they may tap any second, so look now."""
    # 22 Dec 2026: anyone who tapped in the last minutes, even with no offer open (after "Yes, mentor
    # me" they may still tap "See other options"; that answer took minutes before this).
    cut = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()
    return any(v.get("at", "") >= cut for v in d.get("people", {}).values())


def cards(step):
    els = []
    for c in [c for c in S(step)["cards"] if not c.get("until") or today() <= c["until"]]:
        e = {"title": c["title"][:80], "subtitle": c.get("subtitle", "")[:80],
             "buttons": [{"type": "web_url", "url": c["url"], "title": c["button"][:20]}]}
        if c.get("image"):
            e["image_url"] = c["image"]
        els.append(e)
    return {"attachment": {"type": "template", "payload": {"template_type": "generic", "elements": els}}}


def plain(step):
    """The same gift as words with links, if Instagram refuses the card."""
    return {"text": "\n\n".join(f"{c['title']}: {c['url']}" for c in S(step)["cards"] if not c.get("until") or today() <= c["until"])}


def next_step(step):
    if step in cfg()["steps"] and S(step).get("next"):
        return S(step)["next"]
    order = [s for s in cfg()["order"] if s != "training" or
             datetime.now(timezone.utc).strftime("%Y-%m-%d") <= cfg().get("free_training_until", "0000")]
    return order[order.index(step) + 1] if step in order and order.index(step) + 1 < len(order) else None


def send(page, tok, recipient, message):
    r = requests.post(f"{G}/{page}/messages", timeout=T, params={"access_token": tok},
                      json={"recipient": recipient, "message": message})
    j = r.json() if r.content else {}
    if "error" in j:
        raise RuntimeError(j["error"].get("message", "send failed")[:200])
    return j


def first_dm(page, tok, comment_id, d, test=False):
    """DM 1 as a private reply with the button. Returns the message id, or raises (the caller then
    sends the plain DM_TEXT, so nobody is left without an answer)."""
    j = send_offer(page, tok, {"comment_id": comment_id}, cfg()["order"][0], d)
    rid = j.get("recipient_id")
    if rid:
        d["people"][rid] = {"open": cfg()["order"][0], "at": datetime.now(timezone.utc).isoformat(),
                            **({"test": True} if test else {})}
    count(d, "dm1 with button")
    return j.get("message_id", "sent")


def deliver(page, tok, rid, step, d):
    """They tapped for `step`: the gift, then the offer of the next one (if any)."""
    if S(step).get("intro"):
        send(page, tok, {"id": rid}, {"text": S(step)["intro"]})
    # The gift as a card with its button (21 Dec 2026, Kamay: the Your Wish card "is good, in the
    # middle of the message"). If Instagram refuses the card, the same links go as words.
    for st in [step] + ([S(step)["also"]] if S(step).get("also") else []):
        # 26 Dec 2026: a step whose only card has passed its date (the free recorded call after Dec 31,
        # e.g. a late YES to an old DM) sends no empty card, which Instagram refuses; the next offer still goes
        if not [c for c in S(st)["cards"] if not c.get("until") or today() <= c["until"]]:
            continue
        try:
            send(page, tok, {"id": rid}, cards(st))
        except Exception as e:
            d["errors"].append({"at": datetime.now(timezone.utc).isoformat(), "card": st, "error": _safe(e)})
            send(page, tok, {"id": rid}, plain(st))
    if S(step).get("after"):
        send(page, tok, {"id": rid}, {"text": S(step)["after"]})
    nxt = next_step(step)
    if nxt:
        send_offer(page, tok, {"id": rid}, nxt, d)
    prev = d["people"].get(rid, {})
    keep = prev.get("open") if (not nxt and step not in cfg()["order"]) else nxt   # "more": the mentor offer stays open
    d["people"][rid] = {"open": keep, "at": datetime.now(timezone.utc).isoformat(),
                        "got": prev.get("got", []) + [step], **({"followed": prev["followed"]} if prev.get("followed") else {}),
                        **({k: prev[k] for k in ("test", "fu") if k in prev})}
    count(d, f"tap {step}")


def any_button(text):
    """A button's own words, from any step: the step it asks for (22 Dec 2026: Kamay tapped
    "Yes, mentor me" after "See other options" and got nothing)."""
    t = (text or "").strip().lower()
    if t in (cfg().get("button_aliases") or {}):        # an old button name (23 Dec 2026 rename)
        return cfg()["button_aliases"][t]
    for s in cfg()["steps"].values():
        for b in (s.get("buttons") or ([{"title": s["button"], "goto": None}] if s.get("button") else [])):
            if b["title"].lower() == t:
                return b.get("goto") or next((k for k, v in cfg()["steps"].items() if v is s), None)
    return None


def tapped(text, step):
    """Which gift their message asks for, after the offer of `step`: a button's own words, or a typed
    yes (= the first button). None if it is neither."""
    t = (text or "").strip()
    if not t:
        return None
    bs = buttons(step)
    titles = {b["title"].lower(): b["goto"] for b in bs}
    if cfg().get("taps_by") == "webhook":
        # the Worker (dm/worker) answers button taps the second they happen; here only typed words
        every = {b["title"].lower() for s in cfg()["steps"] for b in (buttons(s) if cfg()["steps"][s].get("offer") else [])}
        return bs[0]["goto"] if says_yes(t, step) and t.lower() not in every else None
    return titles.get(t.lower()) or (cfg().get("button_aliases") or {}).get(t.lower()) or (bs[0]["goto"] if says_yes(t, step) else None)


YES_MORE = re.compile(r"\b(mentor me|both|send (it|me|both|the link)|i'?m in|count me in|let'?s go|interested|"
                      r"yes,? (please|mentor me|send me both))\b", re.I)
YES_EMOJI = set("👍✅🙏❤️🔥💯🙌👌☑️✔️💪😊🥰")


def says_yes(t, step):
    """A typed yes; after DM 1 (the first step) any reply that is not a no counts too. 28 Dec 2026: people type
    instead of tapping ("Yes", "mentor me", "send it", "both", a 👍), so those count as the button too."""
    if NO.match(t):
        return False
    only_emoji = t and not re.search(r"\w", t) and any(ch in YES_EMOJI for ch in t)
    return bool(YES.match(t)) or bool(YES_MORE.search(t)) or bool(only_emoji) or step == cfg()["order"][0]


def first_name(tok, rid):
    try:
        n = requests.get(f"{G}/{rid}", timeout=T, params={"fields": "name", "access_token": tok}).json().get("name", "")
        return n.split()[0] if n else ""
    except Exception:
        return ""


def tester(rid, v):
    return bool(v.get("test")) or rid in (cfg().get("testers") or [])


def nudge(page, tok, d, now):
    """Follow-ups inside Instagram's 24 h window (they wrote to us), never twice.
    Old way (22 Dec 2026): ONE follow-up about N hours after the last tap.
    New way (23 Dec 2026, Kamay: 3 Keys plan, Kevin's "ask again"): up to 3 follow-ups, each with
    something new, the last one lets them go gently. "followups_mode": test = only testers get the
    3 steps (everyone else keeps the old one), live = everyone, off = old way for everyone."""
    mode = cfg().get("followups_mode", "off")
    sent = 0
    # NEW PEOPLE FIRST (26 Dec 2026, Kamay/Muse: an account-wide daily limit stopped sends twice). Follow-ups
    # wait 2 hours after any limit message, and wait while any keyword commenter is still in line.
    if d.get("pause_followups_until", "") > now.isoformat():
        return 0
    try:
        if json.load(open(os.path.join(ROOT, "state", "dms.json"))).get("waiting"):
            return 0
    except (OSError, ValueError):
        pass
    for rid, v in d["people"].items():
        if not set(v.get("got", [])) & {"wish", "call"}:
            continue
        age = now - datetime.fromisoformat(v["at"])
        if age >= DAY:
            continue
        if mode == "live" or (mode == "test" and tester(rid, v)):
            sent += three_step(page, tok, rid, v, age, now, d)
        else:
            sent += one_step(page, tok, rid, v, age, now, d)
        sent += last_call(page, tok, rid, v, now, d)
    return sent


def last_call(page, tok, rid, v, now, d):
    """LAST CALL (28 Dec 2026, built for Kamay's OK, off until he says yes): once, between "from" and "until"
    (Chicago date, like the free training page), to someone who tapped and is still inside Instagram's 24 h
    window: the free recording comes down and GIN's joining fee goes up. mode: off | test (testers) | live."""
    lc = cfg().get("last_call") or {}
    mode = lc.get("mode", "off")
    if mode == "off" or v.get("last_call") or not lc.get("text"):
        return 0
    if not (lc.get("from", "9999") <= today() <= lc.get("until", "0000")):
        return 0
    if mode == "test" and not tester(rid, v):
        return 0
    if now - datetime.fromisoformat(v["at"]) < timedelta(minutes=30):
        return 0                                  # never on top of a message they just got
    v["last_call"] = now.isoformat()
    return _say(page, tok, rid, lc["text"], now, d, "last call")


def _late(x):
    return dict(x, **(x.get("late") or {})) if x.get("until") and today() > x["until"] else x


def read_page(url, params):
    """One page of conversations. When Meta says "reduce the amount of data" or times out (about 12 passes a day,
    30 Dec 2026), the same page is asked again at once in a smaller size, instead of leaving every tap
    unread until the next pass."""
    try:
        j = requests.get(url, timeout=12 if params else T, params=params).json()
        if "reduce the amount" not in str((j.get("error") or {}).get("message", "")):
            return j
    except requests.exceptions.RequestException:
        if not params:
            raise
    if not params:
        return j
    small = dict(params, limit=10, fields=params["fields"].replace("limit(8)", "limit(5)"))
    return requests.get(url, timeout=T, params=small).json()


def limit_hit(e, d, now):
    """A daily or hourly limit message from Meta pauses follow-ups for 2 hours (new leads keep priority)."""
    es = str(e).lower()
    if any(k in es for k in ("limit", "too many", "(#4)", "(#17)", "(#32)", "(#613)", "429", "reduce the amount")):
        d["pause_followups_until"] = (now + timedelta(hours=2)).isoformat()
        d.setdefault("limit_hits", []).append({"at": now.isoformat(), "error": _safe(e)[:160]})
        d["limit_hits"] = d["limit_hits"][-50:]


def _say(page, tok, rid, text, now, d, what):
    name = first_name(tok, rid)
    msg = text.replace("{hey}", f"Hey {name}, " if name else "Hey, ")
    try:
        send(page, tok, {"id": rid}, {"text": msg})
        count(d, what)
        return 1
    except Exception as e:
        d["errors"].append({"at": now.isoformat(), "followup": rid[-4:], "error": _safe(e)})
        limit_hit(e, d, now)
        return 0


def one_step(page, tok, rid, v, age, now, d):
    fu = _late(cfg().get("followup") or {})
    if v.get("followed") or not fu.get("text"):
        return 0
    if age < timedelta(hours=float(fu.get("after_hours", 2))):
        return 0
    v["followed"] = now.isoformat()                 # once, even if Instagram refused it
    return _say(page, tok, rid, fu["text"], now, d, "follow-up")


def three_step(page, tok, rid, v, age, now, d):
    steps = cfg().get("followups") or []
    done = v.get("fu", 1 if v.get("followed") else 0)   # the old one-step counts as follow-up 1
    if done >= len(steps):
        return 0
    st = _late(steps[done])
    if age < timedelta(hours=float(st.get("after_hours", 2))):
        return 0
    text = st.get("text_if_partner") if ("partner" in v.get("got", []) and st.get("text_if_partner")) else st.get("text")
    v["fu"] = done + 1                              # once each, even if Instagram refused it
    v["followed"] = now.isoformat()
    return _say(page, tok, rid, text, now, d, f"follow-up {done + 1}") if text else 0


LINK_ASK = re.compile(r"\b(links?|send (it|me|the|over)|i want (it|the|this|one)|how (do|can) i get|where (do|can) i (get|find)|"
                      r"e-?book|the (free )?(audio|gift|call|recording|training|book)|please send|give me (the|it)|interested|"
                      r"i'?m in|me too|i need (it|this|the))\b", re.I)


def link_ask(text):
    """A short message that asks for the link or the gift in its own words (27 Dec 2026, Kamay: "There must be so
    many in general that have not been answered"): "link please", "send it to me", "the ebook?", "interested".
    Only short messages (12 words or fewer), so a long story or a real question stays for a person to answer."""
    t = (text or "").strip()
    return bool(t) and len(re.findall(r"\w+", t)) <= 12 and bool(LINK_ASK.search(t))


def keyword_dm(text):
    """A short DM (up to 3 words) with one of Kamay's comment words (state/kt_keywords.json "ask",
    plus the old MONEY/WISH)."""
    try:
        kw = json.load(open(os.path.join(ROOT, "state", "kt_keywords.json")))
    except (OSError, ValueError):
        return False
    words = re.findall(r"[a-z]+", (text or "").lower())
    allowed = {k.upper() for k in kw.get("ask", []) + kw.get("ask_after", []) + kw.get("also_answer", [])} - {"YES", "FREE", "KT"}
    # 26 Dec 2026 (Kamay: never mix normal DMs with keyword requests): WISH or MONEY in a short DM counts (stories
    # ask WISH); any other caption word counts only when it is the whole message ("Gold", "MIND"), so "mind blown"
    # or "thank you for the power" stays an ordinary message for Muse / Kamay to answer.
    if not 0 < len(words) <= 3:
        return False
    if any(w.upper().rstrip("S") in ("WISH", "MONEY") or w.upper() in ("WISH", "MONEY", "WISHES") for w in words):
        return True
    return len(words) == 1 and (words[0].upper() in allowed or words[0].upper().rstrip("S") in allowed)


def public_reply(cid, user, kind=""):
    """The public answer under a keyword comment, a little different each time so it reads like a
    person (22 Dec 2026, Kamay: emojis, a call to action, urgency, "every comment slightly different")."""
    c = cfg()
    k = "public_replies" + (f"_{kind}" if kind else "")      # "meta": Meta's rule sent a plain DM, no button
    lines = c.get(k) or c.get("public_replies") or []
    if c.get("public_replies_until") and today() > c["public_replies_until"]:
        lines = c.get(k + "_late") or c.get("public_replies_late") or lines
    if not lines:
        return None
    import hashlib
    line = lines[int(hashlib.sha1(cid.encode()).hexdigest(), 16) % len(lines)]
    return line.replace("@{user}", f"@{user}" if user else "").replace("  ", " ").strip()


def run(dry=False):
    c = cfg()
    if c.get("mode") not in ("test", "live"):
        print("button flow: off")
        return 0
    page, tok = os.environ.get("FB_PAGE_ID", ""), os.environ.get("FB_ACCESS_TOKEN", "")
    if not (page and tok):
        print("button flow: no Page key")
        return 0
    d, now = load(), datetime.now(timezone.utc)
    # someone who never answered DM 1 can still reply days later: their reply reopens Instagram's
    # 24 h window, so it still counts as the tap (25 Dec 2026)
    # 28 Dec 2026 (Doobie typed "Yes" a day after the $25 offer and got nothing): anyone with an offer open counts,
    # however long ago it was sent - their new message reopens Instagram's 24 h window, so the step can go now
    waiting = {k: v for k, v in d["people"].items() if v.get("open")}
    legacy = c.get("legacy_offer_text", "")
    # A VIRAL HOUR (25 Dec 2026, Kamay: "make sure is all ready in case our clips ... get hiper viral"). One page
    # is the 25 newest conversations; with more than 25 new messages between two passes (~30-60 s) the rest
    # slid off that page and were never read. Now it pages back until it reaches what the last pass already
    # saw (2 min overlap), at most 8 pages = 200 conversations a pass (Meta: 2 calls a second, plenty).
    since = d.get("read_until")
    try:
        convs, url, params = {"data": []}, f"{G}/{page}/conversations", {
            "platform": "instagram", "limit": 25, "access_token": tok,
            "fields": "participants,updated_time,messages.limit(8){id,message,from,created_time}"}
        # 26 Dec 2026: with no read_until yet (first pass, or after a failed pass) read back a full day, not one page
        floor = since or (now - DAY).strftime("%Y-%m-%dT%H:%M:%S")
        # 27 Dec 2026: a one-time look back over the last 24 h (config "sweep_once": a label), for DMs the old
        # newest-message-only rule missed; done once, remembered in d["swept"]
        sweep = c.get("sweep_once")
        if sweep and d.get("swept") != sweep:
            floor = min(floor, (now - DAY).strftime("%Y-%m-%dT%H:%M:%S"))
        for _ in range(8):
            j = read_page(url, params)
            if "error" in j:
                if convs["data"]:
                    break                          # keep what was read; the rest waits for the next pass
                raise RuntimeError(j["error"].get("message", "read failed")[:200])
            convs["data"] += j.get("data", [])
            url, params = (j.get("paging") or {}).get("next"), {}
            oldest = min((c.get("updated_time", "") for c in j.get("data", [])), default="")
            # BUG FIXED 26 Dec 2026: this compared with since[:19] while since was still empty, so EVERY pass
            # crashed ("'NoneType' object is not subscriptable") from 25 Dec 17:35 UTC: taps, WISH DMs and
            # follow-ups went unanswered for ~20 hours and nothing told anyone (waiting_alarm.py does now).
            if not url or not oldest or oldest[:19] < floor[:19]:
                break
        d["read_until"] = (now - timedelta(minutes=2)).strftime("%Y-%m-%dT%H:%M:%S")
        d["read_ok_at"] = now.isoformat()
    except Exception as e:
        d["errors"].append({"at": now.isoformat(), "read": "conversations", "error": _safe(e)})
        print(f"button flow: could not read messages - {_safe(e)}")
        if not dry:
            save(d)
        return 0
    done, capped = 0, False
    for cv in convs.get("data", []):
        if now - datetime.strptime(cv["updated_time"][:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc) > DAY:
            continue
        msgs = (cv.get("messages") or {}).get("data", [])     # newest first
        if not msgs:
            continue
        last = msgs[0]
        rid = (last.get("from") or {}).get("id", "")
        if rid in (page, os.environ.get("IG_USER_ID", "")) or not rid:
            continue                                         # our message is the newest: nothing to answer
        if last["id"] in d.setdefault("answered", {}):
            continue
        # EVERY UNANSWERED MESSAGE COUNTS, NOT ONLY THE NEWEST (27 Dec 2026, Kamay: 9mgad wrote "Wish", then shared a
        # Kevin reel and later a sticker, and got nothing - the word was in an older message than the newest one).
        theirs = []
        for m in msgs:
            if (m.get("from") or {}).get("id") != rid:
                break
            theirs.append(m)
        asked = any(keyword_dm(m.get("message")) or link_ask(m.get("message")) for m in theirs)
        step = (waiting.get(rid) or {}).get("open")
        if not step and legacy and len(msgs) > 1 and legacy in (msgs[1].get("message") or ""):
            if YES.match((last.get("message") or "").strip()) and "call" in c["steps"]:
                step = "_legacy"                                  # "Reply YES" to the plain DM text
        goto = "call" if step == "_legacy" else (tapped(last.get("message"), step) if step else None)
        # AN ANSWER TO META'S RULE DM GOES TO THE START (29 Dec 2026, Kamay's own test: he typed "Yes" under Meta's
        # plain DM and got the $25 card at once, because an old test left his "partner" step open). Whoever answers
        # a message that says "Reply YES and I'll send you the rest" gets what "Yes, send me both" sends: the
        # free call + Wish cards, then "One more thing" - the designed order, whatever was open before.
        _ours = msgs[len(theirs)] if len(msgs) > len(theirs) else {}
        if ((_ours.get("from") or {}).get("id") in (page, os.environ.get("IG_USER_ID", ""))
                and "send you the rest" in (_ours.get("message") or "")
                and not NO.match((last.get("message") or "").strip())):
            goto = c["order"][0]
        if not goto and rid in d["people"]:
            goto = any_button(last.get("message"))
        if not goto and step and asked:
            goto = c["order"][0]                     # mid-flow and sends the word again: the gift cards again
        # "REPLY YES" TO META'S OWN RULE (29 Dec 2026): Meta's comment rule answers some keyword comments first,
        # with a plain message this flow never sent, so the person is not in "people". A clear yes typed right
        # after one of our account's messages gets the gift cards and the next offer, like the button.
        if (not goto and rid not in d["people"] and len(msgs) > len(theirs)
                and (msgs[len(theirs)].get("from") or {}).get("id") in (page, os.environ.get("IG_USER_ID", ""))
                and (says_yes((last.get("message") or "").strip(), "_strict")
                     # 29 Dec 2026, Kamay: commenters must get the designed DM with buttons. Meta's rule DM ends
                     # "Reply YES and I'll send you the rest": ANY answer to it that is not a no ("thank you!",
                     # "got it", a heart) gets the button cards now, since their reply opened Instagram's window.
                     or ("send you the rest" in (msgs[len(theirs)].get("message") or "")
                         and not NO.match((last.get("message") or "").strip())))):
            goto = c["order"][0]
        # A STORY REPLY OR A DM WITH THE WORD (25 Dec 2026, Kamay's daily free call stories): a reply to a story
        # arrives here as a DM. Someone who got the flow days ago and now sends the word again gets DM 1
        # again (their message opens the 24 h window); follow-ups already sent are not repeated.
        if not goto and asked and (rid not in d["people"] or rid not in waiting):
            # 23 Dec 2026: someone DMs the keyword (we asked them to when Instagram blocked our DM)
            d.setdefault("answered", {})[last["id"]] = now.isoformat()
            if not dry:
                try:
                    send_offer(page, tok, {"id": rid}, c["order"][0], d)
                    prev = d["people"].get(rid, {})
                    d["people"][rid] = {"open": c["order"][0], "at": now.isoformat(),
                                        **{k: prev[k] for k in ("got", "fu", "followed", "test") if k in prev}}
                    count(d, "dm keyword")
                    done += 1
                except Exception as e:
                    d["errors"].append({"at": now.isoformat(), "dm_keyword": rid[-4:], "error": _safe(e)})
                    d["answered"].pop(last["id"], None)
                    limit_hit(e, d, now)
                    capped = True
            continue
        if not goto:
            continue
        if done >= MAX_GIFTS:
            # the pass runs under a 60 s timeout and saves only at the end: stop in time, keep the rest
            # for the next pass (read_until stays put so they are read again)
            capped = True
            continue
        d["answered"][last["id"]] = now.isoformat()
        if dry:
            print(f"would send step {goto}")
            continue
        try:
            deliver(page, tok, rid, goto, d)
            done += 1
        except Exception as e:
            d["errors"].append({"at": now.isoformat(), "step": step, "error": _safe(e)})
            d["answered"].pop(last["id"], None)
            limit_hit(e, d, now)
            capped = True        # 26 Dec 2026: a failed send is read again next pass (it was lost before)
    if capped:
        d["read_until"] = since
    elif sweep:
        d["swept"] = sweep                   # the one-time 24 h look back is done (only once nothing was left over)
    if not dry:
        done += nudge(page, tok, d, now)
    cut = (now - timedelta(days=3)).isoformat()
    d["answered"] = {k: v for k, v in d.get("answered", {}).items() if v >= cut}
    if not dry:
        save(d)
    print(f"button flow ({c['mode']}): {done} gift(s) sent this pass, {len(waiting)} waiting for a tap")
    return 0


if __name__ == "__main__":
    sys.exit(run(dry="--dry" in sys.argv))
