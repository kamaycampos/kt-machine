#!/usr/bin/env python3
"""FACEBOOK: the designed answer under every keyword comment, and the code word answered in Messenger (30 Dec 2026).

Kamay, with a screenshot of a page that does it well: "we need something like this, for both wb and kt fb's, not ig".
Under a comment with a code word: the person's name, "check your DMs", the steps to find the message, and a last step
that always works: send the word in Messenger - which this file answers too.

  * It says "check your DMs" ONLY when a DM really went out: Meta's own rule left its line there, or dm_reply.py sent
    one. After 10 minutes with neither, it asks them to send the word in Messenger instead.
  * Meta's plain fixed line is rewritten into ours, so there is one reply per comment and nothing is deleted.
    When Facebook refuses the rewrite, ours is posted next to it.
  * Messenger: a new message that is a code word gets the link at once (inside Meta's 24 h window, once per message).
  * Any other comment gets a short friendly answer from the free AI, the same voice and claim filter as YouTube
    (dm/yt_reply.py + state/yt_reply_config.json), at most `talk_per_day` a day; only spam stays unanswered.
  * One cheap call lists the reels with their comment counts; a reel is read only when its count moved.

Words, texts and Meta's lines: state/fb_reply_config.json. Memory: state/fb_replies.json (ids only, no names).
    python dm/fb_reply.py [--dry]
"""
import json, os, re, sys, time
from datetime import datetime, timedelta, timezone

import requests

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import dm_reply as D
import yt_reply as Y

G, T = "https://graph.facebook.com/v21.0", 30
CFG = os.path.join(ROOT, "state", "fb_reply_config.json")
STATE = os.path.join(ROOT, "state", "fb_replies.json")
COUNTS = "/tmp/fb_reply_counts.json"
WAIT = "/tmp/fb_reply_wait"
MARK = "1\ufe0f\u20e3"          # the "1" key sign: only our designed reply carries it


def _load(p, default):
    try:
        return json.load(open(p))
    except (OSError, ValueError):
        return default


def _call(method, path, tok, **params):
    r = requests.request(method, f"{G}/{path}", timeout=T, params=dict(params, access_token=tok))
    j = r.json() if r.content else {}
    if isinstance(j, dict) and "error" in j:
        raise RuntimeError(D._safe(j["error"].get("message", "graph error"))[:200])
    return j


def word(text, kws):
    """The code word when the comment is an ask: the word alone, or with at most two other words."""
    k = D.matched(text, kws)
    rest = re.findall(r"[A-Za-z0-9]+", re.sub(r"@[\w.]+", " ", text or ""))
    return k if k and len(rest) <= 3 else None


def answer(c, name, kw, sent):
    t = (c["reply"] if sent else c["reply_no_dm"]).replace("{word}", kw)
    return re.sub(r"^[ ,]+", "", t.replace("{name}", name or "")).strip()


def reply(cid, who, text_for, tok, over=None):
    """Write it (over = Meta's line to rewrite, else a new reply) with a real name tag when Facebook takes it, the plain first name when it does not."""
    tag = f"@[{who['id']}]" if who.get("id") else ""
    first = (who.get("name") or "").split(" ")[0]
    try:
        if over:
            try:
                _call("POST", over, tok, message=text_for(tag or first)); rid = over
            except RuntimeError as e:
                print(f"Meta's line could not be rewritten, posting ours: {e}"); over = None
        if not over:
            rid = _call("POST", f"{cid}/comments", tok, message=text_for(tag or first))["id"]
    except RuntimeError:
        if not tag:
            raise
        return _call("POST", f"{cid}/comments", tok, message=text_for(first))["id"]
    if tag:                        # read it back: a tag Facebook ignored would show as raw "@[123]"
        if "@[" in (_call("GET", rid, tok, fields="message").get("message") or ""):
            _call("POST", rid, tok, message=text_for(first))
    return rid


def comments_pass(c, d, page, tok, kws, now, dry):
    sent = _load(D.STATE, {}).get("sent", {})
    seen = _load(COUNTS, {})
    reels = _call("GET", f"{page}/video_reels", tok, fields="id,description,comments.limit(0).summary(true)", limit=50).get("data", [])
    n, talk = 0, []
    for v in reels:
        count = ((v.get("comments") or {}).get("summary") or {}).get("total_count")
        if count == 0 or (count is not None and seen.get(v["id"]) == count):
            continue
        waiting = False
        try:
            cs = _call("GET", f"{v['id']}/comments", tok, limit=100, order="reverse_chronological",
                       fields="id,message,created_time,from,comments.limit(25){id,from,message}").get("data", [])
        except RuntimeError as e:
            print(f"facebook reel {v['id']}: {e}"); continue
        for x in cs:
            cid, who, age = x["id"], x.get("from") or {}, now - D._ts(x["created_time"])
            kw = word(x.get("message"), kws)
            if cid in d["done"] or who.get("id") == page or age > timedelta(days=2):
                continue
            ours = [r for r in (x.get("comments") or {}).get("data", []) if (r.get("from") or {}).get("id") == page]
            if any(MARK in (r.get("message") or "") for r in ours):
                d["done"][cid] = now.isoformat(); continue
            if not kw:
                if ours:
                    d["done"][cid] = now.isoformat(); continue
                if (x.get("message") or "").strip():                  # a photo or sticker alone needs no words
                    talk.append({"id": cid, "text": x["message"].strip(), "video": v.get("description") or "", "who": who, "reel": v["id"]})
                continue
            meta = [r for r in ours if any(m in (r.get("message") or "") for m in c["meta_lines"])]
            rec = sent.get(cid) or {}
            dm = bool(meta) or bool(rec and not str(rec.get("message", "")).startswith("skipped"))
            if not dm and age < timedelta(minutes=10):
                waiting = True; continue            # the DM is on its way: look again next pass
            if dry:
                print("would answer", cid, kw, "DM sent" if dm else "no DM"); continue
            try:
                rid = reply(cid, who, lambda nm: answer(c, nm, kw, dm), tok, meta[0]["id"] if meta and c.get("rewrite", True) else None)
            except RuntimeError as e:
                d["tries"][cid] = d["tries"].get(cid, 0) + 1
                waiting = d["tries"][cid] < 3
                if not waiting:
                    d["done"][cid] = "failed: " + str(e)[:120]
                print(f"facebook reply {cid}: {e}"); continue
            d["done"][cid] = now.isoformat(); n += 1
            save(d)
            print(f"facebook: designed reply {rid} under {cid} ({kw}, {'DM sent' if dm else 'asked to write'})")
        if not waiting:
            seen[v["id"]] = count
    n += talk_pass(c, d, tok, talk, seen, now, dry)
    if not dry:
        json.dump(seen, open(COUNTS, "w"))
    return n


def talk_pass(c, d, tok, talk, seen, now, dry):
    """A normal comment gets a normal answer. A reel whose comment is still waiting is read again next pass."""
    y = _load(Y.CFG, {})
    if not talk or not y or c.get("talk", "on") != "on":
        return 0
    today = sum(1 for k, v in d["done"].items() if k in d["talk"] and v[:10] == now.date().isoformat())
    out, ai, n = {}, [], 0
    now_do = talk[:max(0, min(5, c.get("talk_per_day", 40) - today))]
    crit = Y.critics.judge(now_do)
    if crit is None:                         # no AI now: every reel is read again next pass
        for x in talk:
            seen.pop(x["reel"], None)
        return 0
    for x in [x for x in now_do if x["id"] in crit]:
        if dry:
            print("WOULD HIDE + BLOCK", repr(x["text"][:120])); continue
        if Y.critics.facebook(x["id"], x["who"].get("id"), os.environ["FB_PAGE_ID"], tok):
            d["done"][x["id"]] = "critic"
    now_do = [x for x in now_do if x["id"] not in crit]
    for x in now_do:
        if Y.MEDICAL.search(x["text"]):
            out[x["id"]] = y["medical_line"]
        elif not re.search(r"\w", x["text"]):
            out[x["id"]] = y["thanks_line"]
        else:
            ai.append(x)
    got = Y.ask_ai(dict(y, voice=y["voice"].replace("YouTube", "Facebook")), ai) if ai else {}
    for x in ai if got is not None else []:
        a = got.get(x["id"]) or {}
        if a.get("act") == "spam":
            d["done"][x["id"]] = "spam"; continue
        bad = Y.safe(a.get("text"))
        if not bad:
            out[x["id"]] = a["text"].strip(); continue
        d["tries"][x["id"]] = d["tries"].get(x["id"], 0) + 1
        print(f"facebook answer refused ({bad})")
        if d["tries"][x["id"]] >= 2:
            out[x["id"]] = y["thanks_line"]
    for x in now_do:
        if x["id"] not in out:
            continue
        if dry:
            print("WOULD ANSWER", repr(x["text"][:120]), "->", out[x["id"]]); continue
        try:
            _call("POST", f"{x['id']}/comments", tok, message=out[x["id"]])
        except RuntimeError as e:
            d["tries"][x["id"]] = d["tries"].get(x["id"], 0) + 1
            if d["tries"][x["id"]] >= 3:
                d["done"][x["id"]] = "failed: " + str(e)[:120]
            print(f"facebook answer {x['id']}: {e}"); continue
        d["done"][x["id"]] = now.isoformat(); d["talk"][x["id"]] = now.isoformat(); n += 1
        save(d)
    for x in talk:
        if x["id"] not in d["done"]:
            seen.pop(x["reel"], None)
    return n


def messenger_pass(c, d, page, tok, kws, now, dry):
    """Step 6 of the reply is a promise: whoever writes the word in Messenger gets the link."""
    texts = c.get("dm_text") or ""
    if not texts:
        return 0
    n = 0
    for conv in _call("GET", f"{page}/conversations", tok, platform="messenger", limit=25,
                      fields="updated_time,messages.limit(1){id,message,from,created_time}").get("data", []):
        m = ((conv.get("messages") or {}).get("data") or [{}])[0]          # the newest message only
        who = (m.get("from") or {}).get("id")
        if not who or who == page or m["id"] in d["dms"] or now - D._ts(m["created_time"]) > timedelta(hours=23):
            continue
        kw = word(m.get("message"), kws)
        if not kw:
            continue
        text = texts.get(kw, "") if isinstance(texts, dict) else texts      # a brand with two words has two links
        text = getattr(D, "drop_free_call", lambda t: t)(os.environ.get("DM_TEXT", "") if text == "env" else text)
        text = text.replace("{link}", os.environ.get("OFFER_URL", ""))
        if not text:
            continue
        if dry:
            print("would DM the code word", kw); continue
        r = requests.post(f"{G}/{page}/messages", timeout=T, params={"access_token": tok},
                          json={"recipient": {"id": who}, "messaging_type": "RESPONSE", "message": {"text": text}}).json()
        if "error" in r:
            d["tries"][m["id"]] = d["tries"].get(m["id"], 0) + 1
            if d["tries"][m["id"]] >= 3:
                d["dms"][m["id"]] = "failed"
            print("messenger:", D._safe(r["error"].get("message"))[:160]); continue
        d["dms"][m["id"]] = now.isoformat(); n += 1
        save(d); print(f"messenger: link sent for {kw}")
    return n


def save(d):
    cut = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
    for k in ("done", "dms", "talk"):
        d[k] = {i: v for i, v in d[k].items() if not v[:1].isdigit() or v > cut}
    d["tries"] = {i: v for i, v in d["tries"].items() if i not in d["done"] and i not in d["dms"]}
    with open(STATE + ".tmp", "w") as f:
        json.dump(d, f, indent=1)
    os.replace(STATE + ".tmp", STATE)


def main(dry=False):
    c = _load(CFG, {})
    page, tok = os.environ.get("FB_PAGE_ID", ""), os.environ.get("FB_ACCESS_TOKEN", "")
    if c.get("mode") != "live" and not dry:
        print("facebook replies: off"); return
    if not (page and tok):
        print("facebook replies: no Page key"); return
    if not dry and os.path.exists(WAIT) and time.time() - os.path.getmtime(WAIT) < 1800:
        return                                  # the Page key has no comment permission yet: look again in 30 min
    d = _load(STATE, {})
    for k in ("done", "dms", "tries", "talk"):
        d.setdefault(k, {})
    before = json.dumps(d, sort_keys=True)
    kws, now, n = [k.upper() for k in c.get("keywords") or D.keywords()], datetime.now(timezone.utc), []
    for f in (comments_pass, messenger_pass):
        try:
            n.append(f(c, d, page, tok, kws, now, dry))
        except (RuntimeError, requests.RequestException, KeyError) as e:
            print(f"{f.__name__}: {D._safe(e)}"); n.append(0)
            if re.search(r"\(#(10|200)\)|permission", str(e), re.I):
                open(WAIT, "w").close()
    if not dry and json.dumps(d, sort_keys=True) != before:
        save(d)
    print(f"facebook replies: {n[0]} comment(s), {n[1]} Messenger answer(s)")


if __name__ == "__main__":
    main("--dry" in sys.argv)
