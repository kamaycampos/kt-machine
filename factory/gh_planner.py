"""THE GITHUB PLANNER (15 Dec 2026, Kamay: "make it the absolute best way") - plans clips in Actions, no Claude.

The Claude planner routines used up the weekly Claude limit (13 runs on 14 Dec) and both queues ran dry.
This does the same job in GitHub Actions with any OpenAI-compatible model (GHP_URL / GHP_KEY / GHP_MODELS):
  1. queue_gate.py - SKIP / MOVIE ONLY -> stop.
  2. routine_prep.py --max 5 -> work/<id>_blocks.txt + work/<id>.srt.
  3. per episode: blocks in chunks (free tier ~8K input tokens) + factory/gh_planner_rules.md -> JSON clips.
     start_words / end_words are looked up in the .srt here, so in/out are exact cue times.
  4. check_plan.py; its PROBLEMS go back to the model (max 3 tries); clips still failing are dropped.
  5. factory/plans/ep_<id>[_pN].json -> commit to main -> dispatch factory.yml.

    python factory/gh_planner.py            # env: GHP_URL, GHP_KEY, GHP_MODELS, TRANSCRIPT_KEY
    GHP_DRY=1 python factory/gh_planner.py  # plan, check, write nothing to git
"""
import datetime as dt, glob, json, os, re, subprocess, sys, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
PLANS = os.path.join(HERE, "plans"); WORK = os.path.join(ROOT, "work")
# GitHub Models was RETIRED 30 Jul 2026. PROVIDER CHAIN (15 Dec 2026): Groq first (secret GROQ_KEY), then Gemini
# (secrets GHP_URL + GHP_KEY, variable GHP_MODELS). Each provider's own /models list fills in when names retire.
UA = "kt-gh-planner/1.0 (+https://github.com)"   # Groq's Cloudflare refuses Python-urllib (403, code 1010)
PROVIDERS = []
if os.environ.get("GROQ_KEY"):
    PROVIDERS.append({"name": "groq", "url": "https://api.groq.com/openai/v1/chat/completions", "key": os.environ["GROQ_KEY"],
                      "models": ["openai/gpt-oss-120b", "llama-3.3-70b-versatile"], "prefer": ("gpt-oss-120b", "70b", "gpt-oss-20b")})
if os.environ.get("GHP_URL") and os.environ.get("GHP_KEY"):
    PROVIDERS.append({"name": "gemini", "url": os.environ["GHP_URL"], "key": os.environ["GHP_KEY"],
                      "models": [m.strip() for m in os.environ.get("GHP_MODELS", "").split(",") if m.strip()], "prefer": None})
# GEMINI FIRST, WHOLE EPISODE AT ONCE (16 Dec 2026, Kamay: run fully, never a cent). Gemini's free models read
# a million tokens per call, so an episode goes in 1-2 calls instead of 7-10 Groq-sized ones: each model's
# 20 free requests a day plan far more clips. Groq (8K tokens a minute) keeps the small chunks, as fallback.
PROVIDERS.sort(key=lambda pv: pv["name"] != "gemini")
BIG_CHUNK = int(os.environ.get("GHP_BIG_CHUNK", 60000))
CHUNK = int(os.environ.get("GHP_CHUNK", 9000))     # chars of blocks per call: Groq free caps tokens PER MINUTE (~8K)
MAX_CALLS = int(os.environ.get("GHP_MAX_CALLS", 90))   # 21 Dec: each brand has its own free key now
# WALL CLOCK (16 Dec 2026): busy (5xx) retries no longer count as calls, so the run also stops asking
# after GHP_MINUTES and still commits what it planned before the job's 60-minute limit kills it.
T0 = time.time(); MINUTES = float(os.environ.get("GHP_MINUTES", 42))
TARGET = int(os.environ.get("GHP_TARGET", 12))       # clips per run, then stop
TRIES = 3
DRY = bool(os.environ.get("GHP_DRY"))
calls = 0; dead = set(); last = [0.0]; USED = []
PACE = float(os.environ.get("GHP_PACE", 8))
RULES = open(os.path.join(HERE, "gh_planner_rules.md")).read()
# THE CHECK'S OWN HOOK RULES, HERE (19 Dec 2026): small failures are repaired in code, not thrown away.
sys.path[:0] = [HERE, os.path.join(HERE, "pipeline")]
try:
    import hook_spoken as HS
except Exception:
    HS = None
try:
    import kt_hooks
    kt_hooks.problems(["How rich people", "actually buy houses"], "KT_TEST")
    HOOKLINT = kt_hooks.problems
except Exception:
    HOOKLINT = None
try:
    import hook_sense
except Exception:
    hook_sense = None
try:
    import hot_topics      # REPLICATE WHAT BREAKS OUT (26 Dec 2026)
except Exception:
    hot_topics = None
HOT = {"topics": [], "cold": []}
HOT_ONLY = [False]
HOT_NOT = re.compile(r"available now|copies|shipped|leather.?bound|order (it|yours|now|today)|call now|"
                     r"(his|her) (explosive )?books|he's built|she's built|welcome to", re.I)
HOT_EXTRA = int(os.environ.get("HOT_EXTRA", 4))    # clips a run may still plan on hot topics when the queue is full
HOT_ROOM = int(os.environ.get("HOT_ROOM", 12))      # ...until the queue is this far over full


def sh(*a, **k):
    return subprocess.run(a, capture_output=True, text=True, **k)


def live_models(pv):
    """The provider's own model list, strongest text models first."""
    try:
        req = urllib.request.Request(pv["url"].rsplit("/chat/", 1)[0] + "/models", headers={"Authorization": f"Bearer {pv['key']}", "User-Agent": UA})
        ids = [m["id"] for m in json.load(urllib.request.urlopen(req, timeout=60)).get("data", [])]
    except (OSError, ValueError, KeyError) as e:
        print(f"  {pv['name']} model list failed:", e); return []
    print(f"  {pv['name']} models:", ", ".join(ids)[:600])
    bad = ("image", "tts", "audio", "live", "embed", "vision", "thinking", "exp", "native", "robotics", "computer", "aqa",
           "nano", "lyria", "whisper", "guard", "safeguard", "prompt", "compound", "orpheus", "playai")
    ids = [i for i in ids if not any(x in i.lower() for x in bad)]
    if pv["prefer"]:
        return [i for p in pv["prefer"] for i in ids if p in i][:4]
    short = [i.split("/")[-1] for i in ids]
    ver = lambda i: [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)", i)[:1]] or [0]
    # STRONGEST FREE MODEL FIRST (19 Dec 2026): on 16 Dec flash-latest was spent by call 1 and flash-lite wrote most
    # clips (all failed). Each Gemini model has its OWN 20 free calls a day, so pro (if the free tier serves it),
    # then every full flash, then lite and gemma: more calls a day AND the better writer first.
    pro = sorted([i for i in short if "pro" in i and "customtools" not in i], key=lambda i: (ver(i), "preview" not in i), reverse=True)[:2]
    flash = sorted([i for i in short if "flash" in i and "lite" not in i], key=lambda i: (ver(i), "preview" not in i), reverse=True)[:5]
    lite = sorted([i for i in short if "flash" in i and "lite" in i], key=lambda i: (ver(i), "preview" not in i), reverse=True)[:2]
    gemma = sorted([i for i in short if "gemma" in i], key=lambda i: (ver(i), "31b" in i or "27b" in i), reverse=True)[:2]
    return pro + flash + lite + gemma


def out_of_models():
    return calls >= MAX_CALLS or time.time() - T0 > MINUTES * 60 or all(pv.get("listed") and all((pv["name"], m) in dead for m in pv["models"]) for pv in PROVIDERS)


def call(pv, model, messages):
    """One model: returns dict, {} (bad reply), or None (model out for today / broken)."""
    global calls
    payload = {"model": model, "messages": messages, "temperature": 0.4, "max_tokens": int(os.environ.get("GHP_MAX_TOKENS", 16384 if pv["name"] == "gemini" else 8192)), "response_format": {"type": "json_object"}}
    if pv["name"] == "gemini":   # thinking eats the reply's room (19 Dec 2026: a 3.7-flash answer was cut mid-JSON)
        payload["reasoning_effort"] = "low"
    wait = 0; busy = 0
    for attempt in range(6):   # per-minute limits: wait what the server says, never drop the work
        time.sleep(max(wait, PACE - (time.time() - last[0])))
        last[0] = time.time(); calls += 1
        print(f"  call {calls}: {pv['name']}/{model}")
        req = urllib.request.Request(pv["url"], json.dumps(payload).encode(),
                                     {"Authorization": f"Bearer {pv['key']}", "Content-Type": "application/json", "User-Agent": UA})
        try:
            raw = urllib.request.urlopen(req, timeout=240).read().decode()
            try:
                out = json.loads(raw)
            except ValueError:
                print(f"  {model}: not an API answer ({raw[:40]!r})"); return None
            txt = (out["choices"][0]["message"].get("content") or "").strip()
            txt = re.sub(r"^```(?:json)?|```$", "", txt).strip()
            try:
                j = json.loads(txt)
                j = {"clips": j} if isinstance(j, list) else j if isinstance(j, dict) else {}
                print(f"  {model}: {len(j.get('clips') or [])} clip(s) offered")
                return j
            except ValueError:
                # A CUT-OFF REPLY KEEPS ITS WHOLE CLIPS (19 Dec 2026): the model ran out of room mid-JSON;
                # every clip object that closed before the cut is still good work.
                for k in [m.start() for m in re.finditer(r"\}", txt)][::-1][:40]:
                    try:
                        j = json.loads(txt[:k + 1] + "]}")
                        print(f"  {model}: reply cut off - kept {len(j.get('clips') or [])} whole clip(s)"); return j
                    except ValueError:
                        continue
                print(f"  {model}: reply not JSON ({txt[:60]!r})"); return {}
        except urllib.error.HTTPError as e:
            msg = e.read().decode()[:3000]
            daily = re.search(r"PerDay|per day|\(RPD\)|\(TPD\)|limit: 0", msg)
            if e.code == 429 and not daily:
                m = re.search(r'retryDelay"?\s*:\s*"?(\d+)|try again in (?:(\d+)m)?([\d.]+)s', msg)
                ra = e.headers.get("Retry-After")
                sec = float(ra) if ra else (float(m.group(1)) if m and m.group(1) else
                                            (int(m.group(2) or 0) * 60 + float(m.group(3)) if m and m.group(3) else 30 * (attempt + 1)))
                wait = min(sec + 2, 120); print(f"  {model}: 429 per-minute - waiting {wait:.0f}s"); continue
            q = re.findall(r'"quota(?:Id|Value)"\s*:\s*"([^"]+)"', msg)
            print(f"  {model}: HTTP {e.code} {' '.join(q[:2]) or msg[:200]}")
            if e.code == 400 and "reasoning_effort" in payload and re.search(r"reasoning|thinking", msg, re.I):
                payload.pop("reasoning_effort"); wait = 0; continue
            if e.code == 400 and "response_format" in payload and re.search(r"json|response_format|mime", msg, re.I):
                payload.pop("response_format"); wait = 0; continue
            if e.code == 413 or (e.code == 400 and re.search(r"too large|context|tokens", msg, re.I)):
                return {}          # this request too big for this model; the next chunk is fine
            if e.code < 500:
                return None
            # A BUSY SERVER IS NOT AN ANSWER (16 Dec 2026): Gemini's 503 "overloaded" ate 36 of WB's 60
            # calls and the run planned nothing. A 5xx no longer uses up the run's calls, and after 3 in
            # a row this model rests for the run so the next free model answers instead.
            calls -= 1; busy += 1
            if busy >= 3:   # 22 Dec 2026: busy is not "out for today" - it rests 4 min, then answers again
                print(f"  {model}: busy 3 times - resting 4 min"); REST[(pv["name"], model)] = time.time() + 240; return None
            wait = 20
        except (KeyError, IndexError, OSError) as e:
            print(f"  {model}: {e}"); wait = 20
    return None


# STRONG MODELS FIRST, ACROSS PROVIDERS (21 Dec 2026): flash-lite / gemma answered most calls and almost none of
# their clips passed (Dec 20-21: 0 of ~150 offers), so Groq's big models were never reached. Small models go last.
WEAK = re.compile(r"lite|gemma|(?<![0-9])(?:8b|20b)|instant|tts|image", re.I)
answers = [0]
REST = {}   # (provider, model) -> when a busy model may answer again (22 Dec 2026)


def strong_resting():
    now = time.time()
    return any(t > now for (pn, m), t in REST.items() if (pn, m) not in dead and pn == "gemini" and not WEAK.search(m))


def ask(messages):
    """First live provider/model in the chain answers; JSON object back, or None when all are out.
    22 Dec 2026: a strong model that is only busy (503) rests 4 min and is waited for, instead of handing
    the call to a small model whose clips almost never pass - its daily free calls are the clips."""
    for attempt in range(3):
        for weak_ok in (False, True):
            if weak_ok and attempt < 2 and strong_resting():
                break
            for pv in PROVIDERS:
                while True:
                    for model in pv["models"]:
                        key = (pv["name"], model)
                        if key in dead or calls >= MAX_CALLS or time.time() - T0 > MINUTES * 60:
                            continue
                        if REST.get(key, 0) > time.time():
                            continue
                        if not weak_ok and (WEAK.search(model) or pv["name"] != "gemini"):
                            continue   # 21 Dec: Groq gave 0 passing clips in ~80 calls - it goes last too
                        if pv["name"] != "gemini" and sum(len(str(m.get("content", ""))) for m in messages) > len(RULES) + CHUNK * 2:
                            continue   # a whole-episode Gemini prompt would only hit Groq's per-minute token cap
                        r = call(pv, model, messages)
                        if r is not None:
                            if model not in USED:
                                USED.append(model)
                            answers[0] += 1
                            return r
                        if REST.get(key, 0) <= time.time():
                            dead.add(key)
                    if pv.get("listed"):
                        break
                    pv["listed"] = True
                    pv["models"] += [m for m in live_models(pv) if m not in pv["models"]]
        soon = [t for k, t in REST.items() if t > time.time() and k not in dead]
        if not soon or time.time() - T0 + (min(soon) - time.time()) > MINUTES * 60:
            break
        print(f"  strong models busy - waiting {min(soon) - time.time():.0f}s for them")
        time.sleep(min(soon) - time.time() + 1)
    return None


# ---- the transcript: find his exact words, return exact cue times ----
def norm(w):
    return re.sub(r"[^a-z0-9$%]", "", w.lower())


def load_srt(v):
    words = []   # (word, cue_start, cue_end)
    for blk in re.split(r"\n\s*\n", open(os.path.join(WORK, f"{v}.srt"), errors="ignore").read()):
        m = re.search(r"(\d+):(\d+):(\d+)[,.](\d+) --> (\d+):(\d+):(\d+)[,.](\d+)\s*\n(.*)", blk, re.S)
        if not m:
            continue
        g = [int(x) for x in m.groups()[:8]]
        a = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000; b = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        for w in m.group(9).split():
            if norm(w):
                words.append((norm(w), a, b, w))
    return words


def find(words, phrase, near=None, after=None):
    p = [norm(w) for w in phrase.split() if norm(w)]
    if not p:
        return []
    hits = [i for i in range(len(words) - len(p) + 1) if [x[0] for x in words[i:i + len(p)]] == p
            and (after is None or words[i][1] >= after)]
    if near is not None:
        hits.sort(key=lambda i: abs(words[i][1] - near))
    return [(i, len(p)) for i in hits]


KT = not os.path.exists(os.path.join(ROOT, "my_brand", "lane.json"))   # WB has its own lane + law
OFF_LANE = re.compile(r"\b(health\w*|diet\w*|food\w*|eat\w*|teeth|tooth|crystal\w*|quartz|frequenc\w*|vibration\w*|cancer|vitamin\w*|"
                      r"disease\w*|doctor\w*|vaccin\w*|weight|fat|sugar|body|heal\w*|god|jesus|bible|church|pray\w*|spirit\w*|"
                      r"soul\w*|angel\w*|chakra\w*|alien\w*|ufo\w*|astrolog\w*|religio\w*)\b", re.I)


def off_lane(c):
    """KT = money / mindset / success only (15 Dec 2026: a quartz-crystal-teeth clip got planned on KT)."""
    if not KT:
        return None
    m = OFF_LANE.search(" ".join([c.get("slug", "").replace("-", " "), " ".join(c.get("hook") or [])]))
    return f"off the KT lane ('{m.group(0)}'): KT is money, wealth, business, mindset and success only - pick another moment" if m else None


# ---- HIS WORDS ONLY (20 Dec 2026, Kamay: "every word comes from what Kevin actually says in that clip") ----
# The free models wrote hooks like "The rich never set targets this high" over a clip where he says "you need to
# set targets that are low", and "How to cleanse your liver" over a clip where nobody says how. Every word of the
# hook must now be spoken inside the clip (start_words..end_words); only a/an/the/and/of/to may be added. No added
# number, claim or phrase. Checked here because only the planner holds the transcript.
GLUE = {"a", "an", "the", "and", "of", "to"}
NUMWORD = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8",
           "nine": "9", "ten": "10", "twenty": "20", "fifty": "50", "hundred": "100", "thousand": "1000"}
# WB, NO HEALTH-CLAIM HOOKS (20 Dec 2026): a hook naming one of these passes only if the speaker says every word,
# and then the clip carries "compliance_review" - the factory queues it HELD (done) until a person clears it.
HEALTH = re.compile(r"\b(cleans\w*|detox\w*|testosteron\w*|burn\w*|belly fat|fat loss|lose weight|weight loss|"
                    r"vitamin\w*|supplement\w*|cur(?:e|es|ed|ing)|heal\w*|immun\w*|disease\w*|cancer\w*|liver\w*|"
                    r"kidney\w*|blood pressure|cholesterol|diabet\w*|hormon\w*|inflamm\w*|metabolism|cramp\w*)\b", re.I)


def _wtok(text):
    out = []
    for w in re.findall(r"[$]?[0-9][0-9,.]*%?|[a-z][a-z'’]*", str(text).lower()):
        w = w.replace("’", "'")
        if w[0] in "$0123456789":
            w = w.lstrip("$").rstrip(".%").replace(",", "")
        else:
            w = NUMWORD.get(w, w)
            w = re.sub(r"'s$", "", w)
            for suf in ("ing", "es", "s", "ed"):
                if len(w) > 4 and w.endswith(suf):
                    w = w[:-len(suf)]; break
        out.append(w)
    return out


def own_words(c, words):
    """None if every hook word is spoken inside the clip; else the problem, for the model to fix."""
    if c.get("in") is None or c.get("out") is None:
        return None
    said = {t for w in words if float(c["in"]) - 0.5 <= w[1] and w[2] <= float(c["out"]) + 0.5 for t in _wtok(w[3])}
    hook = " ".join(str(x) for x in (c.get("hook") or []))
    extra = [t for t in dict.fromkeys(_wtok(hook)) if t not in GLUE and t not in said]
    if not extra:
        return None
    return (f"hook uses words he never says in this clip ({', '.join(extra)}) - write the hook ONLY from his own "
            f"words between start_words and end_words: no added number, claim or phrase")


def health_flag(c):
    """WB only: the health word a hook names (it already passed own_words), or None."""
    if KT:
        return None
    m = HEALTH.search(" ".join(str(x) for x in (c.get("hook") or [])))
    return m.group(0).lower() if m else None


def gate_words(clips, words):
    """Last word on a plan's clips: drop any hook not made of his words; flag (WB) health words for review."""
    out = []
    for c in clips:
        ow = own_words(c, words)
        if ow:
            print(f"  drop {c.get('slug')}: {ow}"); continue
        hf = health_flag(c)
        if hf:   # 21 Dec 2026, Kamay: nothing waits on him - a health-word hook is dropped, never held or posted
            print(f"  drop {c.get('slug')}: hook {c.get('hook')} names '{hf}' (health word) - other moments instead"); continue
        out.append(c)
    return out


def fuzzy(words, phrase, lo, hi):
    """Best 3-6 word match of the model's phrase among the words spoken between lo and hi s: (index, length) or None."""
    import difflib
    p = [norm(w) for w in phrase.split() if norm(w)]
    if len(p) < 2:
        return None
    best = (0.0, None)
    for i in range(len(words)):
        if not lo <= words[i][1] <= hi:
            continue
        for n in {len(p) - 1, len(p), len(p) + 1} - {0}:
            r = difflib.SequenceMatcher(None, p, [x[0] for x in words[i:i + n]]).ratio()
            if r > best[0]:
                best = (r, (i, n))
    return best[1] if best[0] >= 0.6 else None


def raw(words, i, n):
    return " ".join(x[3] for x in words[i:i + n]).strip(" ,;:")


def place(clip, words):
    """Snap start_words / end_words to the transcript's exact words + cue times. Returns a problem string or None."""
    near = float(clip.get("approx_start") or clip.get("in") or 0)
    if not str(clip.get("start_words") or "").strip() or str(clip.get("start_words")).strip() == "None":
        # 23 Dec 2026: no start words from the model - the clip starts where he says the hook (his own words)
        hk = clip.get("hook") or []
        clip["start_words"] = " ".join((" ".join(hk) if isinstance(hk, list) else str(hk)).split()[:5])
    s = find(words, clip.get("start_words", ""), near=near)
    hit = s[0] if s else fuzzy(words, clip.get("start_words", ""), near - 60, near + 60)
    if not hit:
        return f"start_words '{clip.get('start_words')}' not found in the transcript - copy 3-5 consecutive words exactly"
    i, n = hit
    # NEVER START ON A FRAGMENT (23 Dec 2026): the model named "artificial sweeteners. The two main" - the tail of
    # one sentence and the head of the next - and the build refused the clip for opening mid-sentence. When the
    # named words cross a full stop, the clip starts on the word after it.
    for k in range(i, min(i + n - 1, len(words) - 1)):
        if re.search(r"[.!?][\"')]*$", words[k][3]):
            n, i = max(3, n - (k + 1 - i)), k + 1
            break
    t0 = words[i][1]; clip["start_words"] = raw(words, i, max(n, 3))
    e = [h for h in find(words, clip.get("end_words", ""), after=t0) if 20 <= words[h[0] + h[1] - 1][2] - t0 <= 180]
    hit = e[0] if e else fuzzy(words, clip.get("end_words", ""), t0 + 15, t0 + 180)
    if not hit or not 20 <= words[hit[0] + hit[1] - 1][2] - t0 <= 180:
        # END WORDS MISSED (19 Dec 2026): the end goes to the sentence end nearest the model's approx_end
        # (else ~60 s in) instead of throwing the clip away; check_plan still judges it.
        k = end_near(words, i, float(clip.get("approx_end") or 0) or t0 + 60)
        if k is None:
            return f"end_words '{clip.get('end_words')}' not found 20-180 s after the start - copy the last 3-5 words of the payoff exactly"
        clip["end_words"] = raw(words, max(i, k - 3), 4); clip["in"], clip["out"] = round(t0, 2), round(words[k][2], 2)
        clip.setdefault("_fixed", []).append("end snapped to a sentence end")
        return None
    j, n = hit; clip["end_words"] = raw(words, j, max(n, 3))
    clip["in"], clip["out"] = round(t0, 2), round(words[j + n - 1][2], 2)
    return None


# ---- REPAIR, NOT REJECT (19 Dec 2026, Kamay: the free planner must pass real clips at $0) ----
# On 16 Dec the free models' clips died on small things: 22-38 s long, captions of 780-870 chars, a hook line
# ending on "to", end words not found, a start a sentence before the hook line. Each is fixed here with his own
# words and cue times; what code cannot fix honestly (a weak hook, no stakes) still goes back to the model.
LO, HI = 45, 150
WEAK_END = {"the", "a", "an", "your", "my", "his", "her", "our", "their", "its", "this", "that", "these", "those", "of",
            "to", "in", "on", "at", "for", "with", "from", "by", "into", "and", "or", "but", "so", "as", "than", "every",
            "each", "no", "any", "some"}
WIND_UP = re.compile(r"(well|so|and|but|now|because|okay|ok|um|uh|look|listen|anyway|alright|all right)\b"
                     r"|let me (tell|explain|show)|here'?s the thing|the reason (is|why)|that'?s why"
                     r"|there'?s (two|three|four|five|six|seven|\d+) (reasons|things|ways|steps|keys)"
                     r"|there are (two|three|four|five|six|seven|\d+) (reasons|things|ways|steps|keys)"
                     r"|(first|number one|step one)\b", re.I)


def ends(words, k):
    return bool(re.search(r"[.!?][\"')]*$", words[k][3]))


def starts(words, k):
    return k == 0 or ends(words, k - 1)


def end_near(words, i, want):
    """Index of the sentence end nearest `want` s, 45-150 s after word i; None if there is none."""
    t0 = words[i][1]
    ks = [k for k in range(i, len(words)) if words[k][2] - t0 <= HI and words[k][2] - t0 >= LO and ends(words, k)]
    return min(ks, key=lambda k: abs(words[k][2] - want)) if ks else None


def hook_errs(lines):
    e = []
    try:
        e += HOOKLINT(lines, "KT_GHPLAN") if HOOKLINT else []
        e += hook_sense.problems(lines) if hook_sense else []
    except Exception:
        pass
    w0 = str(lines[0]).split() if lines else []
    if w0 and not w0[-1].endswith((".", "!", "?", ":", ",")) and re.sub(r"[^a-z']", "", w0[-1].lower()) in WEAK_END:
        e.append("line 1 ends weak")
    return e


def fix_hook(h):
    """Same words, better line break: line 1 never ends on 'to'/'a', no 1-2 word line, no full stop."""
    h = [str(x).strip() for x in (h or []) if str(x).strip()]
    w = " ".join(h).rstrip(".").split()
    if len(w) < 3:
        return h
    now = hook_errs(h)
    if not now and not " ".join(h).endswith("."):
        return h
    cands = [[" ".join(w)]] + [[" ".join(w[:k]), " ".join(w[k:])] for k in range(1, len(w))]   # one line if it fits
    best = min(cands,
               key=lambda c: (len(hook_errs(c)), len(c) == 1, abs(len(c[0]) - len(c[-1]))))
    return best if len(hook_errs(best)) < len(now) or " ".join(h).endswith(".") else h


def fit_caption(cap, top=600):
    """Over 600 chars: drop whole sentences from the story paragraphs; keep the CTA line, the question, the tags."""
    cap = str(cap or "").strip()
    if len(cap) <= top:
        return cap
    ps = [p.strip() for p in re.split(r"\n\s*\n", cap) if p.strip()]
    keep = lambda k: (k == 0 and ps[0].lower().startswith("comment")) or "#" in ps[k] or ps[k].rstrip().endswith("?")
    while len("\n\n".join(ps)) > top:
        mid = [k for k in range(len(ps)) if not keep(k)]
        if not mid:
            break
        k = max(mid, key=lambda k: len(ps[k]))
        sen = re.split(r"(?:(?<=[.!?])|(?<=[.!?][\"']))\s+(?=[A-Z\"])", ps[k])
        if len(sen) > 1:
            ps[k] = " ".join(sen[:-1])
        elif len(mid) > 1:
            ps.pop(k)
        else:
            break
    out = "\n\n".join(ps)
    return out if len(out) >= 320 else cap


def at(words, t):
    return next((k for k in range(len(words)) if words[k][1] >= t - 0.01), len(words) - 1)


def clear(t0, t1, used):
    return all(min(t1, b) - max(t0, a) <= 10 for a, b in used)


def repair(c, words, used):
    """Fix what code can fix honestly; log it. c has in/out from place()."""
    fx = c.setdefault("_fixed", [])
    h = fix_hook(c.get("hook"))
    if h != c.get("hook"):
        c["hook"] = h; fx.append("hook line break")
    cap = fit_caption(c.get("caption"))
    if cap != c.get("caption"):
        fx.append(f"caption {len(c.get('caption') or '')}->{len(cap)}"); c["caption"] = cap
    i = at(words, c["in"])
    good = lambda k: (not WIND_UP.match(raw(words, k, 5)) and
                      (HS is None or not KT or HS.spoken(c.get("hook"), raw(words, k, 12))))
    if not good(i):   # the hook line is said a little later (or earlier): start the clip on it
        ks = [k for k in range(len(words)) if starts(words, k) and c["in"] - 30 <= words[k][1] <= c["out"] - 30
              and good(k) and clear(words[k][1], words[k][1] + LO, used)]
        if ks:
            keys = HS.subject_keys(c.get("hook")) if HS else set()
            first = lambda k: next((n for n in range(1, 13) if keys & {HS._key(w) for w in HS._toks(raw(words, k, n))}), 13) if keys else 0
            i = min(ks, key=lambda k: (first(k) > 6, abs(words[k][1] - c["in"])))   # he says it in his first ~6 words
            c["in"], c["start_words"] = round(words[i][1], 2), raw(words, i, 5)
            fx.append(f"start moved to '{c['start_words']}'")
    if not LO <= c["out"] - c["in"] <= HI or c["out"] <= c["in"]:
        k = end_near(words, i, min(max(c["out"], c["in"] + LO + 5), c["in"] + HI))
        if k is not None and clear(c["in"], words[k][2], used):
            fx.append(f"length {c['out'] - c['in']:.0f}->{words[k][2] - c['in']:.0f}s")
            c["out"], c["end_words"] = round(words[k][2], 2), raw(words, max(i, k - 3), 4)
    j = max([k for k in range(len(words)) if words[k][2] <= c["out"] + 0.01] or [0])
    if not ends(words, j):   # never stop mid-sentence: run on to the sentence end (up to 20 s more)
        k = next((k for k in range(j, len(words)) if ends(words, k)), None)
        if k is not None and words[k][2] - c["out"] <= 20 and words[k][2] - c["in"] <= HI and clear(c["in"], words[k][2], used):
            c["out"], c["end_words"] = round(words[k][2], 2), raw(words, max(i, k - 3), 4); fx.append("end finishes the sentence")
    if "#kevintrudeau" not in c.get("caption", "") and c.get("caption"):
        c["caption"] = c["caption"].rstrip() + " #kevintrudeau"


def trim(clip, words, msgs):
    """'re-uses Ns of X (a-b s)': move the touching edge off the used minutes to a sentence boundary. True if fixed."""
    spans = [(float(a), float(b)) for m in msgs for a, b in re.findall(r"re-uses \d+s of \S+ \((\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)s?\)", m)]
    if not spans:
        return False
    t0, t1 = clip["in"], clip["out"]
    for a, b in spans:
        if a <= t0 < b:
            t0 = b + 0.3
        if a < t1 <= b:
            t1 = a - 0.3
        if t0 < a and t1 > b:   # the used minutes sit in the middle: keep the longer side
            t0, t1 = (t0, a - 0.3) if a - t0 >= t1 - b else (b + 0.3, t1)
    ends = lambda k: re.search(r"[.!?][\"']?$", words[k][3])
    st = next((k for k in range(1, len(words)) if words[k][1] >= t0 and ends(k - 1)), None)
    en = next((k for k in range(len(words) - 1, -1, -1) if words[k][2] <= t1 and ends(k)), None)
    if st is None or en is None or words[en][2] - words[st][1] < 20:
        return False
    clip["start_words"], clip["end_words"] = raw(words, st, 4), raw(words, en - 3, 4)
    clip["in"], clip["out"] = round(words[st][1], 2), round(words[en][2], 2)
    return True


_POSTED = {}
try:
    for _m in json.load(open(os.path.join(ROOT, "state", "manifest.json"))).get("clips", []):
        _sl = re.sub(r"^\d+_|_\d+s\.mp4$", "", os.path.basename(str(_m.get("file", ""))))
        if _sl:
            _POSTED[_sl] = _m.get("posted_at") or ""
except Exception:
    pass
RECUT_DAYS, RECUT_SHIFT = 28, 20.0   # same numbers as check_plan.fresh_recut (KT too since 30 Dec 2026)
try:
    _FAILED = set(json.load(open(os.path.join(PLANS, "_failed.json"))).get("clips", {}).keys())
except Exception:
    _FAILED = set()


def _recut_free(slug):
    """A clip posted RECUT_DAYS or more ago: its minutes may be cut again as a new, different clip (27 Dec 2026)."""
    at = _POSTED.get(str(slug)) or ""
    try:
        return bool(at) and (dt.datetime.now() - dt.datetime.fromisoformat(at[:16])).days >= RECUT_DAYS
    except ValueError:
        return False


NOT_HIS, VAULT_IDS, LIB = {}, set(), {}


def used_ranges(v, blocks):
    """Minutes a new clip may not use. A clip posted 45+ days ago no longer locks its minutes - only a 20 s zone
    around its start, so a fresh cut there has another start and another hook (27 Dec 2026, Kamay: "cut with
    differences and improvements the same videos"). Prep's USED lines carry no slug, so plan files decide here."""
    r = [(float(a), float(b)) for a, b in NOT_HIS.get(v, [])]      # vault shows: a guest is talking (factory/vault.py)
    planned = False
    for f in glob.glob(os.path.join(PLANS, f"ep_{v}*.json")):
        try:
            for c in json.load(open(f)).get("clips", []):
                if "in" not in c or "out" not in c:
                    continue
                planned = True
                a, b = float(c["in"]), float(c["out"])
                if f"{os.path.basename(f)[:-5]}/{c.get('slug')}" in _FAILED and not _POSTED.get(str(c.get("slug"))):
                    continue                     # retired after failed builds, never posted: its minutes are free
                r.append((a - RECUT_SHIFT, a + RECUT_SHIFT) if _recut_free(c.get("slug")) else (a, b))
        except (OSError, ValueError, KeyError, TypeError):
            pass
    if not planned:
        r += [(float(a), float(b)) for a, b in re.findall(r"USED by \S+ \((\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)", "\n".join(blocks))]
    return sorted(set((round(a), round(b)) for a, b in r))


# ---- plan file + check ----
KEYS = ["slug", "in", "out", "start_words", "end_words", "hook", "hook_kind", "send", "caption", "cta_kind", "compliance_review"]


def clean(c):
    c = {k: c[k] for k in KEYS if c.get(k) not in (None, "", [])}
    c["slug"] = re.sub(r"[^A-Z0-9-]", "", str(c.get("slug", "CLIP")).upper().replace(" ", "-"))[:60] or "CLIP"
    return c


def check(path, plan):
    json.dump(plan, open(path, "w"), indent=1, ensure_ascii=False)
    out = sh(sys.executable, os.path.join(HERE, "check_plan.py"), path, cwd=ROOT).stdout
    probs, general = {}, []
    slugs = {c["slug"] for c in plan["clips"]}
    for line in out.splitlines():
        m = re.match(r"\s+- ([A-Z0-9-]+): (.*)", line)
        if m and m.group(1) in slugs:
            probs.setdefault(m.group(1), []).append(m.group(2).strip())
        elif re.match(r"\s+- ", line):
            general.append(line.strip()[2:])
    if SOFT_STAKES[0]:   # after one rewrite, "no stakes" alone (a wording judgement) no longer drops a clip
        probs = {k: v for k, v in ((k, [x for x in v if not x.startswith(("hook - no stakes", "hook - does not open like the winners"))])
                                   for k, v in probs.items()) if v}
    return probs, general


SOFT_STAKES = [False]   # 22 Dec 2026: the merge job only warns on "no stakes"; the planner now gives it ONE rewrite


def context(blocks, t0, t1):
    keep = [l for l in blocks if (m := re.match(r"(\d+) ", l)) and t0 - 90 <= int(m.group(1)) <= t1 + 60]
    return "\n".join(keep)


def free_name(v):
    used = {os.path.basename(f)[:-5] for f in glob.glob(os.path.join(PLANS, "*.json"))}
    if f"ep_{v}" not in used:
        return f"ep_{v}"
    n = 2
    while f"ep_{v}_p{n}" in used:
        n += 1
    return f"ep_{v}_p{n}"


def brand_name(word):
    used = set()
    for f in glob.glob(os.path.join(PLANS, "*.json")):
        try:
            used.add(json.load(open(f)).get("brand"))
        except (OSError, ValueError, AttributeError):
            pass
    w = re.sub(r"[^A-Z]", "", str(word).upper())[:12] or "GHPLAN"
    b, n = f"KT_{w}", 2
    while b in used:
        b, n = f"KT_{w}{n}", n + 1
    return b


# HIS WORDS, CUT BY CODE (23 Dec 2026). The free models find real moments but write their own hooks ("What causes
# your insomnia", "How table salt is made"): the gates refuse words he never says, and 1 of ~30 offered clips survived
# a run. When a hook is refused for its words, the hook is now rebuilt by code from the sentence Kevin himself opens
# with: the first sentence near the model's start that begins like a direct promise (the build's own opener rule) and
# names a lane word. The clip then starts on that sentence, so the hook is his first words, as FIRST_3_SECONDS asks.
DIRECT_OPEN = re.compile(r"^(how|why|what|when|where|which|the|a |an |one|two|three|four|five|six|seven|eight|nine|ten|"
                         r"this is why|be careful|do these|do this|do not|don't|never|stop|smart people|rich people|"
                         r"successful people|healthy people|if you|you |your |eat|drink|read|check|\d)\b", re.I)
LEADIN = re.compile(r"^(?:(?:so|and|but|now|okay|ok|well|then|because|yeah|look|listen|remember|number \w+|"
                    r"first|second|next)[, ]+)+", re.I)
REVIEW = re.compile(r"cleanse|detox|testosterone|burn\w* fat|vitamin|supplement|\bheal|\bcure|cancer|disease|"
                    r"weight loss|lose weight|belly fat|enema|colonic|erectile|diabet", re.I)
DANGLE = {"they", "he", "she", "we", "i", "it's", "its", "because", "which", "who", "when", "where", "what", "then",
          "than", "not", "just", "really", "very", "like", "about", "there", "here", "this", "those", "these",
          "be", "being", "been", "put", "get", "got", "going", "treat", "within", "virtually", "say", "says", "said",
          "goes", "well", "then", "immediately", "start", "working", "one", "some", "any"}
try:
    _av = json.load(open(os.path.join(ROOT, "state", "tiktok_avoid.json"))).get("topics", {})
    # the values are regexes (check_plan reads them the same way); the old list reading matched nothing (27 Dec 2026)
    AVOID_WORDS = re.compile("|".join(f"(?:{ws})" for ws in _av.values() if isinstance(ws, str))
                             or "|".join(re.escape(w) for ws in _av.values() for w in (ws if isinstance(ws, list) else []))
                             or "zzzz", re.I)
except (OSError, ValueError, AttributeError):
    AVOID_WORDS = re.compile("zzzz")
STRONG_OPEN = re.compile(r"^(the secret (to|of)|this is why|why you|you should|you need|you have to|you must|you can|"
                         r"your |if you (want|eat|drink|feel|wake|do|don't)|(rich|successful|healthy|smart) people|"
                         r"do (these|this)|don'?t|never|stop|be careful|how (to|you)|what (is|are) the best|"
                         r"what types? of|the (only|#1|number one|best|worst|real|truth about|one thing|biggest|first|"
                         r"secret)|(two|three|four|five|six|seven|ten|\d+) (things|books|habits|ways|words|rules|foods|"
                         r"signs|steps|secrets|mistakes|drinks|questions|minutes))\b", re.I)
try:
    _lw = json.load(open(os.path.join(ROOT, "my_brand", "lane.json"))).get("topic_words") or []
    HOOK_LANE = re.compile(r"\b(" + "|".join(re.escape(w) for w in _lw) + r")\b", re.I) if _lw else None
except (OSError, ValueError):
    HOOK_LANE = None
try:   # the lane's claim words never go into a caption we write (check_plan refuses them)
    _cw = json.load(open(os.path.join(ROOT, "my_brand", "lane.json"))).get("claim_words") or []
    CAP_CLAIM = re.compile(r"\b(" + "|".join(re.escape(w) for w in _cw) + r")\b", re.I) if _cw else None
except (OSError, ValueError):
    CAP_CLAIM = None


_FONT = []
# check_plan's WEAK_END: line 1 must not end on these (it is read alone first)
WEAK_BREAK = {"the", "a", "an", "your", "my", "his", "her", "our", "their", "its", "this", "that",
              "these", "those", "of", "to", "in", "on", "at", "for", "with", "from", "by", "into",
              "and", "or", "but", "so", "as", "than", "every", "each", "no", "any", "some"}


def _fits(line):
    """Same font, 44px floor and 780px safe zone as check_plan and the build gate."""
    if not _FONT:
        try:
            from PIL import ImageFont
            _FONT.append(ImageFont.truetype(os.path.join(ROOT, "factory", "assets", "mont_black.ttf"), 44))
        except Exception:
            _FONT.append(None)
    if _FONT[0] is None:
        return len(line) <= 24
    bb = _FONT[0].getbbox(line.upper())
    return bb[2] - bb[0] <= 760


def _lines(w):
    """HIS SENTENCE IN TWO LINES THAT FIT THE PHONE (25 Dec 2026). The 2nd judged run lost 6 of 8 kept moments to
    one width rule ("Be careful with corn fed beef" 834px). The break point is now chosen so both lines fit; when no
    break fits, [] (29 Dec 2026, Kamay: cutting words off the END down to 3 made "The rich are getting", "how to
    use", "Your future is" - fragments a stranger scrolls past). Only dangling end words come off now, and
    review_hooks() writes a hook on a proven opener when his clause does not fit.""" 
    w = list(w)
    while len(w) >= 3:
        while len(w) > 3 and re.sub(r"[^a-z']", "", w[-1].lower()) in STOP_END | DANGLE:
            w.pop()
        if len(w) <= 4 and _fits(" ".join(w)):
            return [" ".join(w).rstrip(",")]
        ks = [k for k in range(2, len(w) - 1) if re.sub(r"[^a-z']", "", w[k - 1].lower()) not in STOP_END | WEAK_BREAK
              and _fits(" ".join(w[:k])) and _fits(" ".join(w[k:]))
              and (len(w) >= 7 or min(k, len(w) - k) >= 2)]   # 29 Dec: a whole 5-6 word thought splits 2/3 or 3/3
        if not ks and len(w) <= 6 and _fits(" ".join(w)):
            return [" ".join(w).rstrip(",")]
        if ks:
            k = min(ks, key=lambda k: abs(len(" ".join(w[:k])) - len(" ".join(w[k:]))))
            return [" ".join(w[:k]).rstrip(","), " ".join(w[k:]).rstrip(",")]
        return []
    return []


def code_hook(c, v, words):
    """Rebuild a refused hook from Kevin's own opening sentence near the clip's start. True if changed."""
    if c.get("_codehook") or c.get("in") is None:
        return False
    c["_codehook"] = True
    t_in, t_out = float(c["in"]), float(c["out"])
    for sen, a, b in sentences(v):
        if a < t_in - 2 or a > t_in + 20 or t_out - a < 40:
            continue
        txt = sen.strip().strip('"')
        for part in [txt] + re.split(r"(?<=[,;:])\s+", txt)[1:2]:
            q = LEADIN.sub("", part.strip())
            if not q or not (DIRECT_OPEN.match(q) and STRONG_OPEN.match(q)) or REVIEW.search(txt) or CRUDE.search(txt) \
                    or WIND_UP.match(q) or re.search(r'"|\b(goes|says|said)\b', q):
                continue
            w = re.split(r"[.?!;]|\s(?:because|which|but|and then|so that)\s", q)[0].split()[:9]
            while w and re.sub(r"[^a-z']", "", w[-1].lower()) in STOP_END | DANGLE:
                w.pop()
            if len(w) < 4 or (HOOK_LANE and not HOOK_LANE.search(" ".join(w))) or (KT and OFF_LANE.search(" ".join(w))):
                continue
            if not _lines([x.strip('",') for x in w]):
                continue
            new = dict(c, start_words=" ".join(q.split()[:5]), approx_start=a, approx_end=t_out,
                       hook=_lines([x.strip('",') for x in w]))
            if place(new, words) is None and float(new["out"]) - float(new["in"]) >= 40:
                c.update(new); c.setdefault("_fixed", []).append("hook rebuilt from his own first sentence")
                return True
    return False


def plan_episode(v, title):
    blocks = [l for l in open(os.path.join(WORK, f"{v}_blocks.txt"), errors="ignore").read().splitlines() if l.strip()]
    words = load_srt(v)
    used = used_ranges(v, blocks)
    chunks, cur = [], []
    gem = any(pv["name"] == "gemini" and not (pv.get("listed") and all(("gemini", m) in dead for m in pv["models"] if not WEAK.search(m)))
              for pv in PROVIDERS)
    size = BIG_CHUNK if gem else CHUNK
    for l in blocks:
        if cur and sum(len(x) for x in cur) + len(l) > size:
            chunks.append(cur); cur = []
        cur.append(l)
    if cur:
        chunks.append(cur)
    name = free_name(v)
    path = os.path.join(PLANS, name + ".json")
    clips, brand_word = [], None
    for k, ch in enumerate(chunks):
        if out_of_models():
            break
        have = ", ".join(c["slug"] for c in clips) or "none"
        r = ask([{"role": "system", "content": RULES},
                 {"role": "user", "content": f"Episode '{title}' ({v}), part {k + 1} of {len(chunks)}. "
                  f"Clips already planned from it: {have}. Lines marked '=== USED' are taken: never cut inside them.\n"
                  f"ALREADY USED seconds (never overlap these): {', '.join(f'{a}-{b}' for a, b in used) or 'none'}\n"
                  f"TRANSCRIPT (each line starts with its second):\n" + "\n".join(ch)}])
        if not r:
            continue
        brand_word = brand_word or r.get("brand_word")
        for c in [x for x in r.get("clips", []) if isinstance(x, dict)][:8 if size > CHUNK else 3]:
            c = dict(c); c["slug"] = clean(c)["slug"]
            if c["slug"] in {x["slug"] for x in clips}:
                c["slug"] += f"-{len(clips) + 1}"
            c["_why"] = off_lane(c) or place(c, words)
            if c["_why"] and c["_why"].startswith("off the KT lane"):
                print(f"  {c['slug']}: {c['_why'][:60]} - dropped"); continue
            if not c["_why"]:
                repair(c, words, used)
            clips.append(c)
    if not clips:
        return 0
    plan = {"source": f"{v}.mp4", "brand": brand_name(brand_word or title.split()[0]), "test": False,
            "note": f"{dt.date.today():%d %b %Y} - '{title}' (Rumble {v}). GitHub planner ({', '.join(USED) or 'no AI'}).", "clips": []}
    SOFT_STAKES[0] = False
    for rnd in range(TRIES):
        SOFT_STAKES[0] = rnd >= 1
        placed = [c for c in clips if not c.get("_why")]
        plan["clips"] = [clean(c) for c in placed]
        probs, general = check(path, plan) if placed else ({}, [])
        for c in placed:
            ow = own_words(c, words)
            if ow:
                probs.setdefault(c["slug"], []).append(ow)
        for c in clips:
            if c.get("_why"):
                probs.setdefault(c["slug"], []).append(c.pop("_why"))
        if not probs:
            break
        if rnd == TRIES - 1:
            for k, pr in probs.items():
                print(f"  drop {k}: {' | '.join(pr)[:300]}")
            clips = [c for c in clips if c["slug"] not in probs]
            break
        for c in list(clips):
            if c["slug"] not in probs:
                continue
            # 22 Dec 2026: "too wide for the phone" alone is fixed here with the same words on two lines
            # (Dec 22 WB run: 5 of 12 drops were one-line hooks like "Never buy anything all natural").
            if all("px wide" in x or "safe zone" in x for x in probs[c["slug"]]) and not c.get("_split"):
                w = " ".join(str(x) for x in (c.get("hook") or [])).split()
                ks = [k for k in range(2, len(w) - 1) if re.sub(r"[^a-z']", "", w[k - 1].lower()) not in WEAK_END]
                if ks:
                    k = min(ks, key=lambda k: max(len(" ".join(w[:k])), len(" ".join(w[k:]))))
                    c["hook"] = [" ".join(w[:k]), " ".join(w[k:])]; c["_split"] = True
                    print(f"  split {c['slug']} hook onto two lines: {c['hook']}"); continue
            if c.get("in") and trim(c, words, probs[c["slug"]]) and not off_lane(c):
                print(f"  trimmed {c['slug']} off used minutes -> {c['in']}-{c['out']}"); continue
            if any(re.search(r"hook|never says|not what he says|first words", x) for x in probs[c["slug"]]) \
                    and code_hook(c, v, words):
                print(f"  {c['slug']}: hook rebuilt from his own words: {c['hook']}"); continue
            if any("re-uses" in x for x in probs[c["slug"]]):
                probs[c["slug"]].append("Pick a DIFFERENT moment outside these used seconds: " + ", ".join(f"{a}-{b}" for a, b in used))
            t0 = float(c.get("in") or c.get("approx_start") or 0); t1 = float(c.get("out") or t0 + 90)
            r = ask([{"role": "system", "content": RULES},
                     {"role": "user", "content": "check_plan.py refused this clip. Fix EVERY problem and return "
                      "{\"clips\": [the fixed clip]} (same slug), or {\"clips\": []} if the moment cannot pass.\n"
                      f"PROBLEMS:\n- " + "\n- ".join(probs[c["slug"]] + general) +
                      f"\nCLIP:\n{json.dumps(clean(c), ensure_ascii=False)}\nTRANSCRIPT AROUND IT:\n{context(blocks, t0, t1)}"}])
            fixed = [x for x in ((r or {}).get("clips") or []) if isinstance(x, dict)]
            clips.remove(c)
            if not fixed:
                print(f"  drop {c['slug']}: {' | '.join(probs[c['slug']])[:300]}")
            if fixed:
                f = dict(fixed[0]); f["slug"] = c["slug"]; f.setdefault("approx_start", t0)
                f["_why"] = off_lane(f) or place(f, words)
                if not f["_why"]:
                    repair(f, words, used)
                clips.append(f)
    plan["clips"] = [clean(c) for c in clips if not c.get("_why")]
    plan["clips"] = gate_words(plan["clips"], words)
    if plan["clips"]:
        probs, general = check(path, plan)
        while (probs or general) and plan["clips"]:   # a plan-level rule (e.g. WB's TikTok 3-of-5) - drop until it passes
            bad = next(iter(probs), plan["clips"][-1]["slug"])
            plan["clips"] = [c for c in plan["clips"] if c["slug"] != bad]
            probs, general = check(path, plan) if plan["clips"] else ({}, [])
    if not plan["clips"]:
        os.path.exists(path) and os.remove(path)
        print(f"  {v}: 0 clips passed")
        return 0
    for c in clips:
        if c.get("_fixed") and c["slug"] in {x["slug"] for x in plan["clips"]}:
            print(f"  repaired {c['slug']}: {'; '.join(c['_fixed'])}")
    if DRY:
        print(json.dumps(plan, indent=1, ensure_ascii=False))
    print(f"  {v}: {len(plan['clips'])} clips -> factory/plans/{name}.json: " + ", ".join(c["slug"] for c in plan["clips"]))
    return len(plan["clips"])


# ---- NO-AI FALLBACK (15 Dec 2026): when the models give under 3 clips, cut by rule from the transcript ----
# A window STARTS on a sentence where Kevin himself says a hook-formula opener (FIRST_3_SECONDS rule 2: the hook is
# his first words), runs 45-120 s and ENDS on a sentence end; ads / plugs / used minutes are skipped; check_plan decides.
OPEN = (r"^(the secret to|this is why you should|all (?:wealthy|rich|successful|healthy) people|never|stop|be careful|"
        r"the only (?:\d+|three|two|five)|do these|how to|the rich|rich people|do you know|what is the best)\b")
# mid-sentence only the strong openers (a lead-in like "and I'll tell you, the secret to ..."); never/stop/do you know
# must start the sentence - inside one they are mostly asides ("never been a finding of wrongdoing").
OPEN_ANY = (r"^(?:the secret to|this is why you should|all (?:wealthy|rich|successful|healthy) people|never|stop|be careful|"
            r"the only (?:\d+|three|two|five)|do these|how to|the rich|rich people|do you know|what is the best)\b|"
            r"(?<=[\s,])(?:the secret to|this is why you should|all (?:wealthy|rich|successful|healthy) people|"
            r"the only (?:\d+|three|two|five)|how to (?:make|get|build|save|earn|become|create|eat|sleep|lose|solve|pay|win|think|start|stop|handle|attract|manifest|negotiate|read|grow)|the rich|rich people|what is the best)\b")
CRUDE = re.compile(r"\b(sex\w*|orgasm|bj|blow ?job|porn\w*|kill\w*|murder\w*|rape|woman|women|wrongdoing|lawsuit|prison|jail|"
                   r"court|ftc|judge|hell|damn|shit|fuck\w*|stupid|idiot|gaza|israel|trump|biden|democrat\w*|republican\w*)\b", re.I)
LANE = re.compile(r"\b(money|rich|wealth\w*|million\w*|billion\w*|dollar\w*|\$\d|business\w*|success\w*|income|debt|bank\w*|"
                  r"credit|invest\w*|cash|house|real estate|deal|sell\w*|salary|job|goal\w*|mind\w*|habit\w*)\b" if KT else
                  r"\b(food\w*|eat\w*|water|sleep\w*|vitamin\w*|body|health\w*|salt|sugar|oil\w*|diet|label\w*|organic|"
                  r"meat|fruit\w*|vegetable\w*|energy|breath\w*|walk\w*|weight|fat)\b", re.I)
ADS = re.compile(r"kevintrudeau\.com|call now|order now|sign up|click|link below|subscribe|sponsor|promo code|"
                 r"go to my website|visit my website|testimonial|(?:1|one)-800", re.I)
STOP_END = {"the", "your", "of", "to", "a", "an", "every", "and", "for", "in", "on", "with", "is", "are", "that", "can",
            "so", "will", "would", "could", "be", "was", "you", "if", "but", "or", "as", "at", "by", "from", "it"}
VAGUE = {"i", "i'm", "im", "me", "my", "he", "she", "him", "her", "they", "them", "it", "this", "that", "these", "those",
         "and", "but", "so", "seen", "said", "thing", "things", "stuff", "something", "okay", "yeah", "um", "uh"}
TAGS = ("#kevintrudeau #money #wealthmindset #success #mindset #financialfreedom" if KT else
        "#kevintrudeau #health #healthyliving #nutrition #wellness #naturalhealth")
SEND = ("Someone stuck in the paycheck grind sends this to a friend who keeps saying money is tight - anxiety about "
        "staying broke, hope in a rule that costs nothing" if KT else
        "Someone sends this to whoever does the shopping at home - one simple thing to check this week")


def sentences(v):
    out = []
    for blk in re.split(r"\n\s*\n", open(os.path.join(WORK, f"{v}.srt"), errors="ignore").read()):
        m = re.search(r"(\d+):(\d+):(\d+)[,.](\d+) --> (\d+):(\d+):(\d+)[,.](\d+)\s*\n(.*)", blk, re.S)
        if not m:
            continue
        g = [int(x) for x in m.groups()[:8]]
        a = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000; b = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        txt = " ".join(m.group(9).split()); pos = 0
        for sen in re.split(r"(?<=[.!?])\s+", txt):
            t0 = a + (b - a) * pos / max(len(txt), 1); pos += len(sen) + 1
            t1 = a + (b - a) * pos / max(len(txt), 1)
            if out and not re.search(r"[.!?]$", out[-1][0]):
                out[-1] = (out[-1][0] + " " + sen, out[-1][1], t1)
            else:
                out.append((sen, t0, t1))
    return out


def hook_from(sen):
    w = re.sub(r"[^\w$%,' -]", "", sen).split(",")[0].split()[:8]
    if len(w) < 4 or any(x.lower().strip("',") in VAGUE for x in w):
        return None
    best = None
    for k in range(2, len(w) - 1):
        l1, l2 = " ".join(w[:k]), " ".join(w[k:])
        if len(l1) <= 22 and len(l2) <= 22 and w[k - 1].lower() not in STOP_END and w[-1].lower() not in STOP_END:
            d = abs(len(l1) - len(l2))
            best = min(best or (d, [l1, l2]), (d, [l1, l2]))
    return best and [best[1][0][0].upper() + best[1][0][1:], best[1][1]]


def fallback_clips(v, used):
    ss, clips = sentences(v), []
    print(f"  {v} rule cut: {len(ss)} sentences, {sum(bool(re.search(OPEN_ANY, x[0].lower())) for x in ss)} hold a hook phrase")
    for i, (full, f0, f1) in enumerate(ss):
        m = re.search(OPEN_ANY, full.lower())
        if not m or m.start() > 0.6 * len(full):
            continue
        sen = full[m.start():]; t0 = f0 + (f1 - f0) * m.start() / max(len(full), 1)
        if any(a - 5 <= t0 <= b + 5 for a, b in used):
            continue
        hook = hook_from(sen)
        if not hook or CRUDE.search(" ".join(hook)) or (KT and OFF_LANE.search(" ".join(hook))):
            continue
        j, body = i, [sen]
        while j + 1 < len(ss) and ss[j][2] - t0 < 45:
            j += 1; body.append(ss[j][0])
        t1 = ss[j][2]
        if not 45 <= t1 - t0 <= 120 or ADS.search(" ".join(body)) or any(t0 < b and t1 > a for a, b in used):
            continue
        text = " ".join(body)
        if CRUDE.search(text) or len(LANE.findall(text)) < 2 or (KT and len(OFF_LANE.findall(text)) > 2):
            continue
        quote, rest = "", body[1:]
        for x in rest:
            if len(quote) + len(x) > 330:
                break
            quote += (" " if quote else "") + x
        head = 'Comment "WISH" and I\'ll send you Kevin Trudeau\'s free manifesting training.\n\n' if KT else ""
        cap = f'{head}Kevin Trudeau says: "{quote}"\n\nWould you try this?\n\n{TAGS}'
        if len(cap) < 400:
            continue
        clips.append({"slug": "-".join(re.sub(r"[^A-Za-z0-9 ]", "", " ".join(hook)).upper().split()[:7]),
                      "in": round(t0, 2), "out": round(t1, 2), "approx_start": t0,
                      "start_words": " ".join(sen.split()[:5]), "end_words": " ".join(ss[j][0].split()[-5:]),
                      "hook": hook, "send": SEND, "caption": cap})
        used.append((t0, t1))
    return clips


# CODE FINDS, THE MODEL ONLY JUDGES (25 Dec 2026, Kamay: "nothing ever gets dry ... the factory has it all").
# A free key gives each strong model ~20 calls a day, then the planner fell back to flash-lite on whole episodes:
# 84 calls, 0 clips. Now code does the part a small model gets wrong - it finds every window that STARTS on a
# sentence Kevin opens like a direct promise (the hook = his words), naming a lane word, clean of review/harsh
# words, ending on a sentence 40-100 s on - and the model only answers "is this a complete, valuable moment, and
# which sentence ends it?" for 6 windows a call. Small prompts: any free model, Groq included, can do it.
JUDGE = ("You rate short-video clips of Kevin Trudeau speaking. Rate EVERY numbered window from 1 to 10: 10 = one "
         "complete, valuable, self-contained teaching moment that pays off what its first sentence promises; 1 = a story "
         "that needs earlier context, an advert, a guest speaking, or off the page's topic. Also give the sentence number "
         "that ends it best (a finished thought, the clip at least 40 s). Reply JSON only, one entry per window: "
         '{"windows": [{"id": <window id>, "score": <1-10>, "end": <sentence number>}]}. ' +
         ("This is a MONEY and SUCCESS page: money, business, wealth habits and the success mindset score high; "
          "health, food, politics and spirituality score 1. Score 9-10 only when the first sentence names a problem "
          "the viewer has and Kevin then gives a surprising answer to it (what broke out: the little voice in your "
          "head, living below your means, Bruce Lee's written goal, the cheeseburger exchange); a general statement "
          "about wealth with no problem in it scores 7 at most." if KT else
          "This is a HEALTH page: food, water, the body, sleep, toxins and daily health habits score high; "
          "money, manifesting, politics and spirituality score 1."))


FILLER = re.compile(r"^(?:(?:so|and|but|now|okay|ok|well|yeah|look|listen|alright)[, ]+)+", re.I)
RIDDLE_OPEN = re.compile(r"(?i)(some|there('s| is| are)|nobody|everyone|no one|this is what|it (is|was)|i )\b")
STRONG_MID = re.compile(r"(?i)(you (?:can|can't|need|should|have to|want|don't|must|will|are going to|never) |your |how |why |never |stop |don't |do not |if you |be careful|this is why|"
                        r"eat |drink |avoid |the reason |the secret |the number one |the best |the worst )")
NOT_YOU = re.compile(r"(?i)(he|she|they|them|his|her|their|him|my wife|my son|my daughter|this guy|this lady)\b")
NUMBER_START = re.compile(r"(?i)(\d|one|two|three|four|five|six|seven|eight|nine|ten|half|a third|a quarter)[- ]\w*\s+(of|percent)\b")
try:
    _lj = json.load(open(os.path.join(ROOT, "my_brand", "lane.json")))
    _hw = (_lj.get("harsh_words") or []) + (_lj.get("tiktok_removal_words") or [])
    HARSH = re.compile(r"\b(" + "|".join(re.escape(w) for w in _hw) + r")\b", re.I) if _hw else None
except (OSError, ValueError):
    HARSH = None


def _windows(v, used):
    """KEVIN'S OWN OPENING LINE, CUT THE WAY THE GATES WANT IT (27 Dec 2026). Ten WB runs on 26-27 Dec judged the same
    ~95 windows and lost 82 of the kept ones to checks code can see before any AI call: a TikTok-held word in the clip
    (19), the hook missing a health word after its line break (13), 10-word hooks (12), "So ..." wind-up openings (25),
    he/she/they hooks (8), number fragments (4). Each of those is now ruled out here, so a free call is never spent on it."""
    ss, out = sentences(v), []
    clean_s = lambda t: not (CRUDE.search(t) or ADS.search(t) or (not KT and REVIEW.search(t)) or (HARSH and HARSH.search(t)))
    for i, (sen, a, b) in enumerate(ss):
        if any(x - 5 <= a <= y + 5 for x, y in used):
            continue
        txt = sen.strip().strip('"')
        q = FILLER.sub("", txt)          # only a filler word comes off; a real lead-in ("because ...") means mid-thought
        if not q or LEADIN.match(q) or WIND_UP.match(q) or NOT_YOU.match(q) or re.search(r'"|\b(goes|says|said)\b', q) \
                or not clean_s(txt):
            continue
        # HIS HOOK MAY START INSIDE HIS OPENING SENTENCE (27 Dec 2026). Only sentences that BEGIN with a promise word
        # were used: ~154 windows in 214 episodes, all judged within two runs - the real ceiling. The clip still opens
        # on his sentence; the hook on screen is the promise inside it ("Most people don't know [your liver filters
        # toxins at night]"), every word his, said in the first seconds.
        ws_ = re.split(r"[.?!;]", q)[0].split()
        first = ""
        for p_ in range(0, min(len(ws_) - 3, 12)):
            tail = " ".join(ws_[p_:])
            if (DIRECT_OPEN.match(tail) if p_ == 0 else STRONG_MID.match(tail + " ")) and not WIND_UP.match(tail) \
                    and not NOT_YOU.match(tail) and not NUMBER_START.match(tail) and not RIDDLE_OPEN.match(tail):
                first = tail; break
        if not first:
            continue
        if re.match(r"(?i)(if|when|unless|once|whenever)\b", first):
            clause = first if len(first.split()) <= 9 else ""
        else:
            clause = re.split(r",|\s(?:and|but|because|which|so|that|who|where|when|then|or|while|until)\s", first)[0]
        w = clause.split()
        if not 4 <= len(w) <= 9 or re.sub(r"[^a-z']", "", w[-1].lower()) in STOP_END | DANGLE | WEAK_BREAK:
            continue
        hk = _lines([x.strip('",') for x in w])
        if not hk:
            continue
        hook_txt = " ".join(hk)          # the lane word must survive the line break
        if not KT and AVOID_WORDS.search(hook_txt.lower()):
            continue                     # TikTok's hold list reads the hook: a held hook sinks a one-clip plan
        if (HOOK_LANE and not HOOK_LANE.search(hook_txt)) or (KT and (OFF_LANE.search(hook_txt) or not LANE.search(txt))):
            continue
        j, body = i, [(q, a, b)]
        while j + 1 < len(ss) and ss[j + 1][2] - a <= 100 and clean_s(ss[j + 1][0]):
            j += 1; body.append(ss[j])
        if body[-1][2] - a < 40 or any(a < y and body[-1][2] > x for x, y in used):
            continue
        out.append({"hook": hk, "start": a, "body": body, "strong": bool(STRONG_OPEN.match(q))})
        used = used + [(a, a + 45)]   # windows of one episode do not start on top of each other
    out.sort(key=lambda x: not x["strong"])
    return out


# CLIPS THAT OPEN ON A STORY (1 Jan 2027, Kamay: "go"). Measured on KT Instagram, 242 clips matched to their plans: from
# 16 Nov to 19 Dec, clips whose first words are a story ("I had a buddy of mine", "The supervisor comes over") had a median
# of 1,094 views, 44.6% early skip and 50% of them passed 1,000 views; all other openings 325 views, 52.5% skip, 24%. They
# were 27-35% of the clips until the code windows of 25 Dec, which only take promise sentences and refuse I / he / said:
# then 3%, and skip rose to 58-61%. Here they get their own windows, their own judge and up to half of every run.
# KT_STORIES=off stops it.
STORY_ON = KT and os.environ.get("KT_STORIES", "on").lower() != "off"
_PAST = (r"(?:had|was|were|went|got|said|told|saw|came|bought|called|met|asked|looked|made|sat|walked|started|gave|took|"
         r"sold|wrote|lost|paid|hired|flew|opened|built|found|knew|lived|worked|owned|ran|stood|turned)")
STORY_OPEN = re.compile(
    rf"(?i)^(?:i|we) (?:\w+ )?{_PAST}\b(?! (?:going|talking|saying|just saying)\b)"
    r"|^i remember\b"
    rf"|^(?:my|a|an|this|one|the) (?:\w+ ){{0,2}}(?:buddy|friend|guy|man|woman|lady|uncle|father|dad|mother|mom|brother|partner|boss|"
    rf"client|student|customer|supervisor|waiter|driver|owner|billionaire|millionaire|banker|lawyer|salesman|fellow|kid|boy)\b.{{0,40}}?\b"
    rf"(?:{_PAST}|comes|says|walks|calls|goes)\b"
    rf"|^(?:somebody|someone|a guy|this guy) (?:\w+ )?(?:{_PAST}|comes|says|walks|calls|goes)\b")
STORY_JUDGE = ("You rate short-video clips of Kevin Trudeau telling a TRUE STORY. Rate EVERY numbered window from 1 to 10: "
               "10 = a stranger understands who and what from the first two sentences, something happens (a scene, a "
               "surprise, a turn), and it lands on a clear lesson about money, success, business, people or the mind "
               "before it ends; 1 = needs earlier context (\"he\" or \"it\" never explained), no point, an advert, a guest "
               "speaking, his court cases or prison, politics, health. Also give the sentence number where the lesson has "
               "landed (the clip 40-120 s). Reply JSON only, one entry per window: "
               '{"windows": [{"id": <window id>, "score": <1-10>, "end": <sentence number>}]}.')


def _story_windows(v, used):
    """Windows that open on a sentence where Kevin starts a story. The on-screen hook is written later (review_hooks):
    the lesson of the story, never a teaser."""
    ss, out = sentences(v), []
    bad = lambda t: bool(CRUDE.search(t) or ADS.search(t) or ">>" in t or (HARSH and HARSH.search(t)))
    for i, (sen, a, b) in enumerate(ss):
        txt = sen.strip().strip('"'); q = FILLER.sub("", txt)
        if q != txt or len(q.split()) < 6 or not STORY_OPEN.match(q) or WIND_UP.match(q) or bad(txt):
            continue                     # the clip must open on the story's own first word, no "so" / "and" before it
        if any(x - 5 <= a <= y + 5 for x, y in used):
            continue
        j, body = i, [(txt, a, b)]
        while j + 1 < len(ss) and ss[j + 1][2] - a <= 125 and not bad(ss[j + 1][0]):
            j += 1; body.append(ss[j])
        if body[-1][2] - a < 45 or any(a < y and body[-1][2] > x for x, y in used):
            continue
        text = " ".join(x[0] for x in body)
        if len(LANE.findall(text)) < 2 or len(OFF_LANE.findall(text)) > 2:
            continue
        w = [x.strip('",.;:!?') for x in q.split()[:7]]
        out.append({"hook": [" ".join(w[:4]), " ".join(w[4:])], "start": a, "body": body, "strong": True, "story": True})
        used = used + [(a, a + 45)]
    return out


NOT_KEVIN = set()


def all_episodes():
    """THE WHOLE LIBRARY (25 Dec 2026). routine_prep hands the models 12-16 episodes a run - the slice that kept
    WB at 0-2 clips. The code windows need only a transcript, so every stocked HD episode is decrypted (srt only)
    and offered; the episodes read least recently go first. {id: title}"""
    import urllib.request
    base = f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', '')}/releases/download/sources/"
    try:
        idx = json.loads(urllib.request.urlopen(base + "sources_index.json", timeout=60).read())
    except Exception as x:
        print(f"library: index unreadable ({type(x).__name__})"); return {}
    out = {}
    for v, e in idx.items():
        if not isinstance(e, dict) or e.get("status") != "stocked" or not e.get("transcript") \
                or v.lower().startswith("ar_") or (e.get("height") or 0) < 720 \
                or (GUEST.search(e.get("title", "")) and not e.get("vault")):      # a vault show is checked voice by voice
            continue
        if e.get("vault"):
            VAULT_IDS.add(v); NOT_HIS[v] = e.get("not_kevin") or []
            if os.environ.get("VAULT") != "on":
                continue
        srt = os.path.join(WORK, f"{v}.srt")
        if not os.path.exists(srt) and os.environ.get("TRANSCRIPT_KEY"):
            try:
                open(f"/tmp/{v}.srt.enc", "wb").write(urllib.request.urlopen(base + e["transcript"], timeout=60).read())
                subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-pass", "env:TRANSCRIPT_KEY",
                                "-in", f"/tmp/{v}.srt.enc", "-out", srt], capture_output=True)
            except Exception:
                continue
        if os.path.exists(srt) and os.path.getsize(srt) > 1000:
            out[v] = e.get("title", "")
    print(f"library: {len(out)} stocked HD episodes with a transcript")
    return out


GUEST = re.compile(r"expert|dr\.|doctor|pompa|master|guest|interview| with [A-Z][a-z]+ [A-Z]", re.I)


JUDGED = os.path.join(ROOT, "state", "gh_judged.json")


def _plan_slugs():
    seen = set()
    for f in glob.glob(os.path.join(PLANS, "*.json")):
        try:
            seen |= {c.get("slug") for c in json.load(open(f)).get("clips", []) if isinstance(c, dict)}
        except (OSError, ValueError, AttributeError):
            pass
    return seen


def _grams(text):
    t = re.findall(r"[a-z0-9']+", text.lower())
    return {" ".join(t[k:k + 5]) for k in range(len(t) - 4)}


def told_before(pool):
    """HIS WORDS IN EVERY CLIP ALREADY PLANNED, by show (31 Dec 2026). Kevin puts one talk in several videos (a full show, its
    "TKTS Clips", the YouTube copy): the same words must not go out again from another video as if they were new."""
    out = {}
    for f in glob.glob(os.path.join(PLANS, "ep_*.json")):
        try:
            p = json.load(open(f)); v = str(p.get("source", ""))[:-4]
            if v not in pool or p.get("test"):
                continue
            ws = load_srt(v)
            for c in p.get("clips", []):
                a, b = float(c["in"]), float(c["out"])
                for g in _grams(" ".join(w[0] for w in ws if a <= w[1] <= b)):
                    out.setdefault(g, v)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return out


def judge_stories(pool, titles, target, judged, fresh, picks):
    """Story windows, rated once each like the others (keys "story:<show>@<second>" in state/gh_judged.json). Up to half of
    the run's clips and a third of its calls. Adds the kept ones to picks, first in line."""
    new, kept = [], []
    for v in pool:
        if v in VAULT_IDS or not os.path.exists(os.path.join(WORK, f"{v}.srt")):
            continue
        bl = os.path.join(WORK, f"{v}_blocks.txt")
        blocks = [l for l in open(bl, errors="ignore").read().splitlines() if l.strip()] if os.path.exists(bl) else []
        for w in _story_windows(v, used_ranges(v, blocks)):
            w.update(v=v, key=f"story:{v}@{int(w['start'])}")
            if w["key"] not in judged and fresh(w):
                new.append(w)
    want = max(1, target // 2)
    print(f"stories: {len(new)} moment(s) open on a story and were never rated")
    for k in range(0, len(new), 6):
        if out_of_models() or calls >= MAX_CALLS / 3 or len(kept) >= want * 2:
            break
        batch = new[k:k + 6]
        text = "\n\n".join(f"WINDOW {k + n} (episode '{titles.get(w['v'], w['v'])[:70]}'):\n"
                            + "\n".join(f"  [{m}] {x[0]}" for m, x in enumerate(w["body"])) for n, w in enumerate(batch))
        got = (ask([{"role": "system", "content": STORY_JUDGE}, {"role": "user", "content": text}]) or {}).get("windows") or []
        for x in got:
            try:
                w = new[int(re.sub(r"\D", "", str(x["id"])))]; sc = float(x.get("score", 0))
                e = min(int(re.sub(r"\D", "", str(x.get("end", ""))) or len(w["body"]) - 1), len(w["body"]) - 1)
            except (KeyError, ValueError, TypeError, IndexError, AttributeError):
                continue
            if w not in batch:
                continue
            judged[w["key"]] = int(sc)
            if sc >= 8 and e > 0 and w["body"][e][2] - w["start"] >= 40:
                w["score"] = sc; kept.append((w, e))
        if got:
            for w in batch:
                judged.setdefault(w["key"], 0)
    kept.sort(key=lambda x: -x[0]["score"])
    for w, e in kept[:want + 2]:             # two spare: some fall at the checks
        picks.setdefault(w["v"], []).append((w, e))
    for w, e in kept[want + 2:]:
        judged.pop(w["key"], None)           # good but no room today: rated again in a later run
    print(f"stories: {len(kept)} scored 8+, {min(len(kept), want + 2)} go to the plans")


def judge_library(pool, titles, target):
    """EVERY WINDOW IS JUDGED ONCE, ACROSS THE WHOLE LIBRARY (27 Dec 2026). The 26-27 Dec runs re-asked the same ~95
    windows of the same ~20 episodes every 3 hours (v5vyhjt, v5i1vo4, v4xs1cn... in 10 of 10 runs), so 54 free calls
    a run bought 0-2 clips. Now every answer is written to state/gh_judged.json and never asked again, the calls go
    only to windows no run has judged, and one call rates 8 windows from any episodes. Returns clips planned."""
    try:
        judged = json.load(open(JUDGED))
    except (OSError, ValueError):
        judged = {}
    seen, allw, cached = _plan_slugs(), [], []
    for v in pool:
        if not os.path.exists(os.path.join(WORK, f"{v}.srt")):
            continue
        bl = os.path.join(WORK, f"{v}_blocks.txt")
        blocks = [l for l in open(bl, errors="ignore").read().splitlines() if l.strip()] if os.path.exists(bl) else []
        for w in _windows(v, used_ranges(v, blocks)):
            key = f"{v}@{int(w['start'])}"
            slug = "-".join(re.sub(r"[^A-Za-z0-9 ]", "", " ".join(w["hook"])).upper().split()[:7])
            if key not in judged and slug not in seen:
                w.update(v=v, key=key); allw.append(w)
            elif isinstance(judged.get(key), int) and judged[key] >= 7 and slug not in seen:
                w.update(v=v, key=key); cached.append(w)      # rated 7+ before, never planned: used now, no new call
    told, n0 = told_before(pool), len(allw)

    def fresh(w):
        g = _grams(" ".join(x[0] for x in w["body"]))
        if g and sum(told.get(x, w["v"]) != w["v"] for x in g) >= .4 * len(g):
            return False
        for x in g:
            told.setdefault(x, w["v"])
        return True
    cached = [w for w in cached if fresh(w)]; allw = [w for w in allw if fresh(w)]
    print(f"library: {n0 - len(allw)} moment(s) left out: the same talk is already used from another video")
    unread_all = list(allw)
    if HOT["topics"]:   # REPLICATE WHAT BREAKS OUT (26 Dec 2026): his moments on a topic that broke out are judged first
        for w in allw:
            body_txt = " ".join(x[0] for x in w["body"])
            # never a sales pitch or a second voice (">>" = someone else speaking), however hot the words
            w["hot"] = 0 if (">>" in body_txt or HOT_NOT.search(body_txt)) else hot_topics.score(body_txt, HOT)
        allw.sort(key=lambda w: -w["hot"])          # stable: pool order kept inside each heat level
        if HOT_ONLY[0]:
            allw = [w for w in allw if w["hot"] > 0]
    nold = 0
    if VAULT_IDS and not HOT_ONLY[0]:
        # A PLACE FOR HIS OLD SHOWS IN EVERY RUN (31 Dec 2026, Kamay wants the black and white look): they were last in line,
        # and a run was full before it reached them (159 unread, 96 judged, 1 of them old).
        first = [w for w in allw if w["v"] in VAULT_IDS][:16]; nold = len(first); ids = {id(w) for w in first}
        allw = first + [w for w in allw if id(w) not in ids]
    print(f"library: {len(allw)} code windows no run has judged yet ({len(judged)} judged before)"
          + (f", {sum(1 for w in allw if w.get('hot'))} on hot topics" if HOT["topics"] else ""))
    print(f"library: {len(cached)} moment(s) rated 7+ earlier and still unused")
    picks, nkept = {}, 0
    if STORY_ON and not HOT_ONLY[0]:
        judge_stories(pool, titles, target, judged, fresh, picks)
    for w in sorted(cached, key=lambda w: -judged[w["key"]]):
        picks.setdefault(w["v"], []).append((w, len(w["body"]) - 1)); nkept += 1
    for k in range(0, len(allw), 8):
        if out_of_models() or calls >= MAX_CALLS * 0.75 or (nkept >= target * 3 and k >= nold):
            break
        batch = allw[k:k + 8]
        text = "\n\n".join(f"WINDOW {k + n} (episode '{titles.get(w['v'], w['v'])[:70]}'):\n"
                            + "\n".join(f"  [{m}] {x[0]}" for m, x in enumerate(w["body"])) for n, w in enumerate(batch))
        r = ask([{"role": "system", "content": JUDGE}, {"role": "user", "content": text}])
        got = (r or {}).get("windows") or (r or {}).get("keep") or (r or {}).get("clips") or []
        if not got:
            continue                     # no answer (quota, error): these windows stay unjudged for the next run
        print(f"    judged {len(batch)}: " + ", ".join(f"{x.get('id')}={x.get('score', '?')}" for x in got
                                                     if isinstance(x, dict))[:160])
        for x in got:
            try:
                w = allw[int(re.sub(r"\D", "", str(x["id"])))]
                sc = float(x.get("score", 0))
                e = min(int(re.sub(r"\D", "", str(x.get("end", ""))) or len(w["body"]) - 1), len(w["body"]) - 1)
            except (KeyError, ValueError, TypeError, IndexError, AttributeError):
                continue
            if w not in batch:
                continue
            judged[w["key"]] = int(sc)
            if sc >= 7 and 0 < e and w["body"][e][2] - w["start"] >= 40:
                w["score"] = sc
                picks.setdefault(w["v"], []).append((w, e)); nkept += 1
        for w in batch:
            judged.setdefault(w["key"], 0)   # answered without it: counts as a no
    os.makedirs(os.path.dirname(JUDGED), exist_ok=True)
    json.dump(judged, open(JUDGED, "w"), indent=0, sort_keys=True)
    print(f"library: {nkept} windows scored 7+ in {len(picks)} episodes")
    # THE LIBRARY'S COUNT (31 Dec 2026, factory/library.py): what is left decides when more shows come in
    LIB.update(at=dt.datetime.utcnow().isoformat(timespec="minutes"), episodes=len(pool), vault=len(VAULT_IDS),
               unread=sum(w["key"] not in judged for w in unread_all), good=len(cached))
    total = 0
    olds = [v for v in picks if v in VAULT_IDS][:3]      # up to 3 old shows a run go first, the rest keep their order
    for v, pk in [(v, picks[v]) for v in olds] + [(v, pk) for v, pk in picks.items() if v not in olds]:
        if total >= target:
            break
        try:
            total += build_plan(v, titles.get(v, v), pk, min(6, target - total), seen)
        except Exception as x:
            print(f"  {v} plan skipped ({type(x).__name__}: {x})")
        for w, _ in pk:      # tried in a plan: planned or refused by a check - not offered again
            judged[w["key"]] = -1
    json.dump(judged, open(JUDGED, "w"), indent=0, sort_keys=True)
    return total


try:
    import hook_whole      # A HOOK IS A WHOLE THOUGHT (29 Dec 2026)
except Exception:
    hook_whole = None
HOOK_REVIEW = ("You write the on-screen hook for short clips of Kevin Trudeau. Kamay (29 Dec 2026): \"Don't be too "
               "stiff... Always looking for the best... Make the rules so we win.\" A stranger scrolling must understand the "
               "hook in ONE second and feel it answers a problem they already have. Our proven openers are your starting "
               "guide, not a cage (our own Instagram numbers): " + "; ".join(f'"{n}" (median {v:,} views, e.g. "{e}")' for n, _, e, v in
               (hook_whole.PATTERNS if hook_whole else [])) + ". Write the BEST, clearest hook for each clip: Kevin's own "
               "strong whole sentence when he says one (kind \"spoken\"), otherwise a better plain headline that frames the "
               "clip (kind \"headline\"), never presented as his quote. If the current hook is already a strong whole "
               "thought, return it unchanged. Rules: 4-9 words, a complete thought (never ends on a, the, is, to, should, "
               "if, that; never starts on and/but/so/because; no pronoun with nothing it points to), about the clip's REAL "
               "topic from Kevin's words given. Money words are fine now and then; no health or earnings claims, no dollar "
               "figures he does not say, no people's names. Reply JSON only: "
               "{\"hooks\": [{\"id\": <id>, \"hook\": \"...\", \"kind\": \"spoken\"|\"headline\"}]}")


def split_hook(h):
    """A whole hook in one or two lines that fit the phone, never a word taken off (29 Dec 2026). [] = too wide."""
    w = h.split()
    if len(w) <= 6 and _fits(h):
        return [h]
    ks = [k for k in range(2, len(w) - 1) if re.sub(r"[^a-z']", "", w[k - 1].lower()) not in WEAK_BREAK
          and _fits(" ".join(w[:k])) and _fits(" ".join(w[k:])) and min(k, len(w) - k) >= (2 if len(w) <= 5 else 3)]
    if not ks:
        return []
    k = min(ks, key=lambda k: abs(len(" ".join(w[:k])) - len(" ".join(w[k:]))))
    return [" ".join(w[:k]), " ".join(w[k:])]


def review_hooks(cand, body_of, stories=()):
    """Every KT hook the best whole thought (29 Dec 2026, Kamay: "follow the pattern", then "Don't be too stiff...
    Always looking for the best"). A fragment, or a hook on no proven opener, goes to the model with Kevin's opening
    sentences and our proven openers as a guide; it keeps a strong hook or writes a better one. One still not whole
    after that drops the clip (check_plan's gate would anyway)."""
    if not KT or not hook_whole or not cand:
        return cand
    todo = [c for c in cand if c["slug"] in stories or hook_whole.problems(c.get("hook")) or not hook_whole.pattern(c.get("hook"))]
    told = set()                 # stories whose opening words were replaced by a real hook
    if todo and not out_of_models():
        text = "\n\n".join(f"CLIP {n}: current hook \"{hook_whole.text(c.get('hook'))}\"\n  Kevin says: "
                           + (body_of.get(c["slug"], "")[:1800] + "\n  (A STORY: the hook is the lesson it lands on, as a plain "
                              "headline for the viewer, kind \"headline\"; do not keep the current hook. Plain, literal English that is true "
                              "of this story; never a tease like \"this one word\" or \"the secret power\".)"
                              if c["slug"] in stories else body_of.get(c["slug"], "")[:600]) for n, c in enumerate(todo))
        r = ask([{"role": "system", "content": HOOK_REVIEW}, {"role": "user", "content": text}]) or {}
        for x in r.get("hooks") or []:
            try:
                c = todo[int(re.sub(r"\D", "", str(x.get("id"))))]
            except (TypeError, ValueError, IndexError):
                continue
            h = re.sub(r"\s+", " ", str(x.get("hook") or "")).strip().strip('"').rstrip(".")
            if not h or hook_whole.problems(h):
                continue
            hk = split_hook(h)
            if not hk:
                continue
            print(f"    hook {hook_whole.text(c.get('hook'))!r} -> {' / '.join(hk)!r} ({x.get('kind')})")
            if c["slug"] in stories:
                if " ".join(hk).lower() == hook_whole.text(c.get("hook")).lower():
                    continue
                told.add(c["slug"]); x["kind"] = "headline"
            c["hook"] = hk
            if str(x.get("kind")) == "headline":
                c["hook_kind"] = "headline"
            else:
                c.pop("hook_kind", None)
    keep = [c for c in cand if not hook_whole.problems(c.get("hook")) and (c["slug"] not in stories or c["slug"] in told)]
    for c in cand:
        if c not in keep:
            print(f"    dropped {c['slug']}: hook still not a whole thought ({'; '.join(hook_whole.problems(c.get('hook')))})")
    return keep


def build_plan(v, title, picks, need, seen):
    words = load_srt(v)
    cand, hot_slugs, score_of, body_of, stories = [], set(), {}, {}, set()
    for w, e in picks:
        body = w["body"][:e + 1]
        quote = ""
        for s_ in [y[0] for y in body]:
            if AVOID_WORDS.search(s_) or CRUDE.search(s_) or (CAP_CLAIM and CAP_CLAIM.search(s_)):
                continue
            if len(quote) + len(s_) > 470:
                break
            quote += (" " if quote else "") + s_
        head = 'Comment "WISH" and I\'ll send you Kevin Trudeau\'s free manifesting training.\n\n' if KT else ""
        c = {"slug": "-".join(re.sub(r"[^A-Za-z0-9 ]", "", " ".join(w["hook"])).upper().split()[:7]),
             "approx_start": w["start"], "approx_end": body[-1][2],
             "start_words": " ".join(body[0][0].split()[:5]), "end_words": " ".join(body[-1][0].split()[-5:]),
             "hook": w["hook"], "send": SEND,
             "caption": f'{head}Kevin Trudeau says: "{quote}"\n\nWould you try this?\n\n{TAGS}'}
        if c["slug"] in seen or place(c, words):
            continue
        ci, co = float(c.get("in") or 0), float(c.get("out") or 0)
        if any(ci < float(o.get("out") or 0) and co > float(o.get("in") or 0) for o in cand):
            continue      # two windows of one plan may not share seconds: the later one waits for another run
        seen.add(c["slug"]); cand.append(clean(c)); score_of[cand[-1]["slug"]] = float(w.get("score", 7))
        body_of[cand[-1]["slug"]] = " ".join(y[0] for y in (body if w.get("story") else body[:4]))
        if w.get("story"):
            stories.add(cand[-1]["slug"]); hot_slugs.add(cand[-1]["slug"])   # engine hot_first: at most 2 such clips a day post early
        if w.get("hot"):
            hot_slugs.add(cand[-1]["slug"])
    # BEST FIRST (26 Dec 2026, Kamay's growth rules); hot topics before anything else ("Replicate what breaks out").
    cand.sort(key=lambda c: (c["slug"] not in hot_slugs, -score_of.get(c["slug"], 7)))
    cand = gate_words(cand, words)
    cand = review_hooks(cand, body_of, stories)
    if not cand:
        return 0
    name = free_name(v); path = os.path.join(PLANS, name + ".json")
    plan = {"source": f"{v}.mp4", "brand": brand_name(title.split()[0] if title else "CUT"), "test": False,
            "note": f"{dt.date.today():%d %b %Y} - '{title}' (Rumble {v}). GitHub planner, code windows judged by {', '.join(USED) or 'AI'}.",
            "clips": cand}
    if hot_slugs:   # read by engine/main.py: a built hot clip gets an early slot
        plan["hot"] = sorted(hot_slugs)
    SOFT_STAKES[0] = True
    for _ in range(12):
        probs, general = check(path, plan)
        if not probs and not general:
            break
        held = re.findall(r"Held: ([A-Z0-9-]+):", " ".join(map(str, general)))
        bad = set(probs) or ({held[0]} if held else {plan["clips"][-1]["slug"]})
        for b_ in bad:
            print(f"    judged drop {b_[:40]}: {str((probs or {}).get(b_) or general)[:150]}")
        plan["clips"] = [c for c in plan["clips"] if c["slug"] not in bad]
        if not plan["clips"]:
            break
    plan["clips"] = plan["clips"][:need]
    if plan.get("hot"):
        plan["hot"] = [c["slug"] for c in plan["clips"] if c["slug"] in hot_slugs]
        plan["hot"] or plan.pop("hot")
    if plan["clips"]:
        check(path, plan)
        if stories:
            print(f"    opens on a story: {', '.join(c['slug'] for c in plan['clips'] if c['slug'] in stories) or 'none passed'}")
        print(f"  {v} (judged): {len(plan['clips'])} clips -> factory/plans/{name}.json: " + ", ".join(c["slug"] for c in plan["clips"]))
        return len(plan["clips"])
    os.path.exists(path) and os.remove(path)
    print(f"  {v} (judged): 0 passed of {len(cand)}")
    return 0


def fallback_episode(v, title, need):
    # ONE EPISODE, NOT FOREVER (16 Dec 2026): the rule cut kept re-cutting the same windows of a guest
    # show (v5hsmvp, plans p2-p8) and every clip failed the face check. Two rule cuts per episode at most.
    prior = [f for f in glob.glob(os.path.join(PLANS, f"ep_{v}*.json")) if "no-AI rule cut" in open(f, errors="ignore").read()]
    if len(prior) >= 2:
        print(f"  {v} rule cut: skipped - {len(prior)} earlier rule cuts of this episode"); return 0
    blk = open(os.path.join(WORK, f"{v}_blocks.txt"), errors="ignore").read()
    used = [(float(a), float(b)) for a, b in re.findall(r"USED by \S+ \((\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)", blk)]
    words, seen = load_srt(v), set()
    cand = []
    for c in fallback_clips(v, used):
        if c["slug"] in seen or place(c, words):
            continue
        seen.add(c["slug"]); cand.append(clean(c))
    cand = gate_words(cand, words)
    if not cand:
        print(f"  {v} rule cut: no window passed the edges")
        return 0
    name = free_name(v); path = os.path.join(PLANS, name + ".json")
    plan = {"source": f"{v}.mp4", "brand": brand_name(title.split()[0] if title else "RULE"), "test": False,
            "note": f"{dt.date.today():%d %b %Y} - '{title}' (Rumble {v}). GitHub planner, no-AI rule cut.", "clips": cand[:need * 3]}
    for _ in range(12):
        probs, general = check(path, plan)
        if not probs and not general:
            break
        bad = set(probs) or {plan["clips"][-1]["slug"]}
        plan["clips"] = [c for c in plan["clips"] if c["slug"] not in bad]
        if not plan["clips"]:
            break
    plan["clips"] = plan["clips"][:need]
    if plan["clips"]:
        check(path, plan)
        print(f"  {v} (rule cut): {len(plan['clips'])} clips -> factory/plans/{name}.json: " + ", ".join(c["slug"] for c in plan["clips"]))
        return len(plan["clips"])
    os.path.exists(path) and os.remove(path)
    print(f"  {v} (rule cut): 0 passed of {len(cand)}")
    return 0


def money_rules():
    """THE MONEY SCORE IN FRONT OF THE MODEL (20 Dec 2026, Kamay: "stop what doesn't, do more of what does, NOW").
    factory/money_score.py scores every posted clip by link DMs (the money signal), then views and early skip.
    Its winners' topics and hook shapes go after the rules, so the model picks more moments like the ones that
    brought DMs. No score, or any error: the rules stay exactly as they were."""
    global RULES
    try:
        import contextlib, io, money_score
        with contextlib.redirect_stdout(io.StringIO()):
            money_score.main()
        add = money_score.planner_block(rules=RULES)
        if add:
            RULES = RULES + add
            print("money score added to the rules:", add.strip().splitlines()[0][:160])
    except Exception as e:
        print("money score skipped:", e)


def main():
    global RULES
    if not KT:   # 21 Dec 2026: health-word hooks are dropped (gate_words), so the model is told up front
        RULES += ("\n\nHOOK WORDS THAT DROP A CLIP: never put any of these in a hook: cleanse, detox, testosterone, burn, "
                  "belly fat, fat loss, lose weight, weight loss, vitamin, supplement, cure, heal, immune, disease, cancer, "
                  "liver, kidney, blood pressure, cholesterol, diabetes, hormone, inflammation, metabolism, cramp. Choose "
                  "moments whose hook (his own words) is about food, ingredients, labels, cooking, water, sleep or habits.\n")
    money_rules()
    global JUDGE, TARGET
    if KT and hot_topics:
        try:
            HOT.update(hot_topics.build())
            sh("git", "add", "state/hot_topics.json", cwd=ROOT)
        except Exception as x:
            print(f"hot topics skipped ({type(x).__name__}: {x})")
        if HOT["topics"]:
            print("hot topics (replicate what breaks out): " + "; ".join(
                f"{t['hook'][:40]} ({t['x_median']}x)" for t in HOT["topics"]))
            JUDGE += (" These topics broke out on this page, so a window that teaches one of them as a problem and "
                      "Kevin's answer scores 9-10: " + "; ".join(t["hook"] for t in HOT["topics"]) + ".")
    for pv in PROVIDERS:   # the live list leads; GHP_MODELS is only the fallback when the list call fails (19 Dec 2026)
        if pv["name"] == "gemini":
            pv["models"] = [m for m in live_models(pv) if m not in pv["models"]] + pv["models"]; pv["listed"] = True
    gate = sh(sys.executable, os.path.join(HERE, "queue_gate.py"), cwd=ROOT).stdout.strip()
    print("gate:", gate[:200])
    if gate.startswith("SKIP") and HOT["topics"] and not os.environ.get("GHP_FORCE"):
        # HOT TOPICS STILL GET MADE ON A FULL QUEUE (26 Dec 2026): a breakout cannot wait a week for the queue to drain.
        m = re.search(r"(\d+) clips waiting \+ (\d+) in plans", gate)
        have = int(m.group(1)) + int(m.group(2)) if m else 999
        full = int(os.environ.get("QUEUE_FULL", 42))
        if have < full + HOT_ROOM:
            HOT_ONLY[0] = True; TARGET = min(TARGET, HOT_EXTRA)
            print(f"queue full ({have}), planning up to {TARGET} clips on hot topics only")
            gate = "PLAN - hot topics only"
    if gate.startswith(("SKIP", "MOVIE ONLY")) and not os.environ.get("GHP_FORCE") and not DRY:   # a dry test always plans
        return
    start = time.time() - 5
    try:   # 23 Dec 2026: episodes read with 0 clips in the last 2 days go to the back of prep's lists too
        _t = json.load(open(os.path.join(ROOT, "state", "gh_planner_tried.json")))
        skip = ",".join(v for v, ts in _t.items() if time.time() - float(ts) < 2 * 86400)
    except Exception:
        skip = ""
    prep = sh(sys.executable, os.path.join(HERE, "routine_prep.py"), "--max", "12", cwd=ROOT,
              env=dict(os.environ, PREP_SKIP=skip)).stdout
    print("\n".join(l for l in prep.splitlines() if l.startswith(("QUEUE", "READY", "  v"))))
    titles = dict(re.findall(r"^\s+(\w+): '(.*?)' \d+ min -> work/", prep, re.M))
    eps = [os.path.basename(f)[:-11] for f in sorted(glob.glob(os.path.join(WORK, "*_blocks.txt")), key=os.path.getmtime)
           if os.path.getmtime(f) >= start and not os.path.basename(f).lower().startswith("ar_")]
    if KT:   # money / mindset episodes first; health, politics, spiritual titles last (15 Dec 2026)
        eps.sort(key=lambda v: bool(OFF_LANE.search(titles.get(v, "")) or re.search(r"gaza|israel|free speech|poison|testosterone", titles.get(v, ""), re.I)))
    # NOT KEVIN ON CAMERA (23 Dec 2026): v5hsmvp (split screen, host's face large) was planned again and again and
    # every clip failed the build's face check - each plan ate the free calls and sat on the shelf as "waiting".
    try:
        fc = json.load(open(os.path.join(PLANS, "_failed.json"))).get("clips", {})
        nk = {}
        for x in fc.values():
            if isinstance(x, dict) and "not Kevin" in " ".join(map(str, x.get("why") or [])):
                src = str(x.get("source", "")).replace(".mp4", "")
                nk[src] = nk.get(src, 0) + 1
        bad = {v for v, n in nk.items() if n >= 8}
        NOT_KEVIN.update(bad)
        if bad & set(eps):
            print(f"skipping {len(bad & set(eps))} episode(s) whose clips keep failing the Kevin-on-camera check: {', '.join(sorted(bad & set(eps)))}")
        eps = [v for v in eps if v not in bad]
    except (OSError, ValueError, AttributeError):
        pass
    # ROTATION (21 Dec 2026): every run read the same first episodes, which gave 0 clips, and spent the free
    # daily model quota on them. An episode the models read with 0 clips goes to the back for 2 days.
    tried_path = os.path.join(ROOT, "state", "gh_planner_tried.json")
    try:
        tried = json.load(open(tried_path))
    except Exception:
        tried = {}
    tried0 = dict(tried)
    eps.sort(key=lambda v: time.time() - float(tried.get(v, 0)) < 2 * 86400)
    total, done = 0, []
    # CODE WINDOWS FIRST (25 Dec 2026): small judged prompts turn free calls into clips; the whole-episode
    # reading below gets the calls that are left.
    lib = all_episodes()
    eps = [v for v in eps if v not in VAULT_IDS]      # only the moment-by-moment path knows whose voice it is
    titles = {**lib, **titles}
    pool = eps + sorted((v for v in lib if v not in eps), key=lambda v: float(tried.get(v, 0)))
    pool = [v for v in pool if v not in NOT_KEVIN]
    if HOT["topics"]:   # episodes where Kevin teaches a breakout topic most are read first (26 Dec 2026)
        heat = {}
        for v in pool:
            try:
                t = " ".join(x[0] for x in sentences(v)).split()
            except OSError:
                heat[v] = 0; continue
            heat[v] = sum(1 for k in range(0, len(t), 120) if hot_topics.score(" ".join(t[k:k + 240]), HOT) > 0)
        pool.sort(key=lambda v: -heat.get(v, 0))
        if HOT_ONLY[0]:
            pool = [v for v in pool if heat.get(v)]
        print(f"hot topics: {sum(1 for v in pool if heat.get(v))} episodes teach one; first: "
              + ", ".join(f"{v} ({heat[v]})" for v in pool[:5] if heat.get(v)))
    try:
        n = judge_library(pool, titles, TARGET - total)
    except Exception as x:   # never let the new path stop the old one
        print(f"  library judge skipped ({type(x).__name__}: {x})"); n = 0
    total += n
    for v in ([] if HOT_ONLY[0] else eps):
        if total >= TARGET or out_of_models():
            break
        if not os.path.exists(os.path.join(WORK, f"{v}.srt")):
            continue
        print(f"{v} '{titles.get(v, '')[:50]}'")
        c0 = answers[0]
        n = plan_episode(v, titles.get(v, v))
        total += n
        if n:
            done.append(v); tried.pop(v, None)
        elif answers[0] > c0:
            tried[v] = int(time.time())
    if total < 3 and not HOT_ONLY[0]:   # the models gave too little (quota, refusals): cut by rule, no AI
        for v in eps:
            if total >= TARGET:
                break
            if os.path.exists(os.path.join(WORK, f"{v}.srt")):
                n = fallback_episode(v, titles.get(v, v), min(4, TARGET - total))
                total += n
                if n and v not in done:
                    done.append(v)
    line = f"GitHub planner: {total} clips planned from {len(done)} episode(s), {calls} model calls"
    print(line)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(line + "\n")
    if DRY:
        return
    save_and_push(total, done, tried, tried0, tried_path)


def save_and_push(total, done, tried, tried0, tried_path):
    """NOTHING PLANNED IS EVER LOST (27 Dec 2026). The 18:10 UTC run of 27 Dec planned 7 WB clips, printed "pushed" -
    and no commit reached main: it had started on an older copy, its rebase stopped on state/gh_planner_tried.json
    (the run before had changed it too) and the push then sent the unchanged tip, which git reports as success.
    Now the run's own work is kept aside, laid on top of the newest main each try (new plan files under a free name,
    the two memory files merged key by key), and a push only counts when main really holds it."""
    import shutil
    mine = sh("git", "ls-files", "--others", "--modified", "--exclude-standard", "factory/plans", cwd=ROOT).stdout.split()
    keep = os.path.join("/tmp", "ghp_keep"); shutil.rmtree(keep, ignore_errors=True); os.makedirs(keep)
    for f in mine:
        if f.endswith(".json") and os.path.exists(os.path.join(ROOT, f)):
            shutil.copy(os.path.join(ROOT, f), os.path.join(keep, os.path.basename(f)))
            os.remove(os.path.join(ROOT, f))    # a reset keeps untracked files; ours are re-laid from the copy
    extra = {}   # the day's score and hot topics this run wrote are kept too (whole files, this run's version)
    for f in ("factory/reports/money_score.md", "factory/reports/money_score.json", "state/hot_topics.json"):
        if os.path.exists(os.path.join(ROOT, f)) and sh("git", "status", "--porcelain", f, cwd=ROOT).stdout.strip():
            extra[f] = open(os.path.join(ROOT, f), "rb").read()
    try:
        judged = json.load(open(JUDGED))
    except (OSError, ValueError):
        judged = {}
    gone = {k for k in tried0 if k not in tried}
    msg = f"gh planner: {total} clips ({', '.join(done) or 'rotation memory'})"
    for attempt in range(5):
        sh("git", "fetch", "-q", "origin", "main", cwd=ROOT)
        sh("git", "reset", "-q", "--hard", "origin/main", cwd=ROOT)
        for f in sorted(os.listdir(keep)):
            src, base = json.load(open(os.path.join(keep, f))), f[:-5]
            m = re.match(r"ep_(.+?)(?:_p\d+)?$", base)
            name = base if not os.path.exists(os.path.join(PLANS, f)) else free_name(m.group(1) if m else base)
            json.dump(src, open(os.path.join(PLANS, name + ".json"), "w"), indent=1, ensure_ascii=False)
            sh("git", "add", os.path.join(PLANS, name + ".json"), cwd=ROOT)
        if judged:
            try:
                theirs = json.load(open(JUDGED))
            except (OSError, ValueError):
                theirs = {}
            json.dump({**theirs, **judged}, open(JUDGED, "w"), indent=0, sort_keys=True)
            sh("git", "add", JUDGED, cwd=ROOT)
        if LIB:
            lp = os.path.join(ROOT, "state", "library.json")
            json.dump(LIB, open(lp, "w"), indent=1); sh("git", "add", lp, cwd=ROOT)
        if tried != tried0:
            try:
                theirs = json.load(open(tried_path))
            except (OSError, ValueError):
                theirs = {}
            merged = {k: v for k, v in {**theirs, **tried}.items() if k not in gone}
            os.makedirs(os.path.dirname(tried_path), exist_ok=True)
            json.dump(merged, open(tried_path, "w"), indent=0, sort_keys=True)
            sh("git", "add", tried_path, cwd=ROOT)
        for f, data in extra.items():
            open(os.path.join(ROOT, f), "wb").write(data)
            sh("git", "add", f, cwd=ROOT)
        if sh("git", "diff", "--cached", "--quiet", cwd=ROOT).returncode == 0:
            return
        sh("git", "commit", "-q", "-m", msg, cwd=ROOT)
        head = sh("git", "rev-parse", "HEAD", cwd=ROOT).stdout.strip()
        sh("git", "push", "-q", "origin", "HEAD:main", cwd=ROOT)
        remote = sh("git", "ls-remote", "origin", "refs/heads/main", cwd=ROOT).stdout.split()[:1]
        if remote == [head]:
            if total:
                print("pushed;", (sh("gh", "workflow", "run", "factory.yml", cwd=ROOT).stderr or "factory dispatched").strip())
            return
        print(f"push try {attempt + 1}: main moved on - laying this run's work on the newest main again")
        time.sleep(8)
    sys.exit("push failed - this run's plans are in the job log above")


if __name__ == "__main__":
    main()
