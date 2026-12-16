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
MAX_CALLS = int(os.environ.get("GHP_MAX_CALLS", 60))
# WALL CLOCK (16 Dec 2026): busy (5xx) retries no longer count as calls, so the run also stops asking
# after GHP_MINUTES and still commits what it planned before the job's 60-minute limit kills it.
T0 = time.time(); MINUTES = float(os.environ.get("GHP_MINUTES", 42))
TARGET = int(os.environ.get("GHP_TARGET", 12))       # clips per run, then stop
TRIES = 3
DRY = bool(os.environ.get("GHP_DRY"))
calls = 0; dead = set(); last = [0.0]; USED = []
PACE = float(os.environ.get("GHP_PACE", 8))
RULES = open(os.path.join(HERE, "gh_planner_rules.md")).read()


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
           "nano", "whisper", "guard", "safeguard", "prompt", "compound", "orpheus", "playai")
    ids = [i for i in ids if not any(x in i.lower() for x in bad)]
    if pv["prefer"]:
        return [i for p in pv["prefer"] for i in ids if p in i][:4]
    short = [i.split("/")[-1] for i in ids]
    ver = lambda i: [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)", i)[:1]] or [0]
    flash = sorted([i for i in short if "flash" in i and "lite" not in i], key=lambda i: (ver(i), "preview" not in i), reverse=True)[:3]
    lite = sorted([i for i in short if "flash" in i and "lite" in i], key=lambda i: (ver(i), "preview" not in i), reverse=True)[:3]
    gemma = sorted([i for i in short if "gemma" in i], key=lambda i: (ver(i), "31b" in i or "27b" in i), reverse=True)[:2]
    return flash + lite + gemma


def out_of_models():
    return calls >= MAX_CALLS or time.time() - T0 > MINUTES * 60 or all(pv.get("listed") and all((pv["name"], m) in dead for m in pv["models"]) for pv in PROVIDERS)


def call(pv, model, messages):
    """One model: returns dict, {} (bad reply), or None (model out for today / broken)."""
    global calls
    payload = {"model": model, "messages": messages, "temperature": 0.4, "max_tokens": int(os.environ.get("GHP_MAX_TOKENS", 8192)), "response_format": {"type": "json_object"}}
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
                return {"clips": j} if isinstance(j, list) else j if isinstance(j, dict) else {}
            except ValueError:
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
            if busy >= 3:
                print(f"  {model}: busy 3 times - next model"); return None
            wait = 20
        except (KeyError, IndexError, OSError) as e:
            print(f"  {model}: {e}"); wait = 20
    return None


def ask(messages):
    """First live provider/model in the chain answers; JSON object back, or None when all are out."""
    for pv in PROVIDERS:
        while True:
            for model in pv["models"]:
                if (pv["name"], model) in dead or calls >= MAX_CALLS or time.time() - T0 > MINUTES * 60:
                    continue
                r = call(pv, model, messages)
                if r is not None:
                    if model not in USED:
                        USED.append(model)
                    return r
                dead.add((pv["name"], model))
            if pv.get("listed"):
                break
            pv["listed"] = True
            pv["models"] += [m for m in live_models(pv) if m not in pv["models"]]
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
    s = find(words, clip.get("start_words", ""), near=near)
    hit = s[0] if s else fuzzy(words, clip.get("start_words", ""), near - 60, near + 60)
    if not hit:
        return f"start_words '{clip.get('start_words')}' not found in the transcript - copy 3-5 consecutive words exactly"
    i, n = hit; t0 = words[i][1]; clip["start_words"] = raw(words, i, max(n, 3))
    e = [h for h in find(words, clip.get("end_words", ""), after=t0) if 20 <= words[h[0] + h[1] - 1][2] - t0 <= 180]
    hit = e[0] if e else fuzzy(words, clip.get("end_words", ""), t0 + 15, t0 + 180)
    if not hit or not 20 <= words[hit[0] + hit[1] - 1][2] - t0 <= 180:
        return f"end_words '{clip.get('end_words')}' not found 20-180 s after the start - copy the last 3-5 words of the payoff exactly"
    j, n = hit; clip["end_words"] = raw(words, j, max(n, 3))
    clip["in"], clip["out"] = round(t0, 2), round(words[j + n - 1][2], 2)
    return None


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


def used_ranges(v, blocks):
    r = [(float(a), float(b)) for a, b in re.findall(r"USED by \S+ \((\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)", "\n".join(blocks))]
    for f in glob.glob(os.path.join(PLANS, f"ep_{v}*.json")):
        try:
            r += [(float(c["in"]), float(c["out"])) for c in json.load(open(f)).get("clips", []) if "in" in c and "out" in c]
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return sorted(set((round(a), round(b)) for a, b in r))


# ---- plan file + check ----
KEYS = ["slug", "in", "out", "start_words", "end_words", "hook", "send", "caption", "cta_kind"]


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
    return probs, general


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


def plan_episode(v, title):
    blocks = [l for l in open(os.path.join(WORK, f"{v}_blocks.txt"), errors="ignore").read().splitlines() if l.strip()]
    words = load_srt(v)
    used = used_ranges(v, blocks)
    chunks, cur = [], []
    gem = any(pv["name"] == "gemini" and not (pv.get("listed") and all(("gemini", m) in dead for m in pv["models"]))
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
            clips.append(c)
    if not clips:
        return 0
    plan = {"source": f"{v}.mp4", "brand": brand_name(brand_word or title.split()[0]), "test": False,
            "note": f"{dt.date.today():%d %b %Y} - '{title}' (Rumble {v}). GitHub planner ({', '.join(USED) or 'no AI'}).", "clips": []}
    for rnd in range(TRIES):
        placed = [c for c in clips if not c.get("_why")]
        plan["clips"] = [clean(c) for c in placed]
        probs, general = check(path, plan) if placed else ({}, [])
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
            if c.get("in") and trim(c, words, probs[c["slug"]]) and not off_lane(c):
                print(f"  trimmed {c['slug']} off used minutes -> {c['in']}-{c['out']}"); continue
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
                clips.append(f)
    plan["clips"] = [clean(c) for c in clips if not c.get("_why")]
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


def main():
    gate = sh(sys.executable, os.path.join(HERE, "queue_gate.py"), cwd=ROOT).stdout.strip()
    print("gate:", gate[:200])
    if gate.startswith(("SKIP", "MOVIE ONLY")) and not os.environ.get("GHP_FORCE"):
        return
    start = time.time() - 5
    prep = sh(sys.executable, os.path.join(HERE, "routine_prep.py"), "--max", "5", cwd=ROOT).stdout
    print("\n".join(l for l in prep.splitlines() if l.startswith(("QUEUE", "READY", "  v"))))
    titles = dict(re.findall(r"^\s+(\w+): '(.*?)' \d+ min -> work/", prep, re.M))
    eps = [os.path.basename(f)[:-11] for f in sorted(glob.glob(os.path.join(WORK, "*_blocks.txt")), key=os.path.getmtime)
           if os.path.getmtime(f) >= start and not os.path.basename(f).lower().startswith("ar_")]
    if KT:   # money / mindset episodes first; health, politics, spiritual titles last (15 Dec 2026)
        eps.sort(key=lambda v: bool(OFF_LANE.search(titles.get(v, "")) or re.search(r"gaza|israel|free speech|poison|testosterone", titles.get(v, ""), re.I)))
    total, done = 0, []
    for v in eps:
        if total >= TARGET or out_of_models():
            break
        if not os.path.exists(os.path.join(WORK, f"{v}.srt")):
            continue
        print(f"{v} '{titles.get(v, '')[:50]}'")
        n = plan_episode(v, titles.get(v, v))
        total += n
        if n:
            done.append(v)
    if total < 3:   # the models gave too little (quota, refusals): cut by rule, no AI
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
    if not total or DRY:
        return
    sh("git", "add", "factory/plans", cwd=ROOT)
    sh("git", "commit", "-m", f"gh planner: {total} clips ({', '.join(done)})", cwd=ROOT)
    for _ in range(4):
        sh("git", "pull", "-q", "--rebase", "--autostash", cwd=ROOT)
        if sh("git", "push", "-q", "origin", "HEAD:main", cwd=ROOT).returncode == 0:
            print("pushed;", (sh("gh", "workflow", "run", "factory.yml", cwd=ROOT).stderr or "factory dispatched").strip())
            return
        time.sleep(10)
    sys.exit("push failed")


if __name__ == "__main__":
    main()
