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
# GitHub Models was RETIRED 30 Jul 2026 (models.github.ai answers a bare "OK" to everything - found 15 Dec 2026).
# Any OpenAI-compatible chat endpoint works: secrets GHP_URL + GHP_KEY, variable GHP_MODELS (comma list, fallback order).
URL = os.environ.get("GHP_URL", "")
MODELS = [m.strip() for m in os.environ.get("GHP_MODELS", "").split(",") if m.strip()]
CHUNK = int(os.environ.get("GHP_CHUNK", 16000))     # chars of blocks per call (~4K tokens + rules < 8K)
MAX_CALLS = int(os.environ.get("GHP_MAX_CALLS", 40))  # free tier: gpt-4.1 50/day, mini 150/day
TARGET = int(os.environ.get("GHP_TARGET", 12))       # clips per run, then stop
TRIES = 3
DRY = bool(os.environ.get("GHP_DRY"))
calls = 0; dead = set(); last = [0.0]
PACE = float(os.environ.get("GHP_PACE", 13))  # seconds between calls (Gemini free: ~5 a minute on preview models)
RULES = open(os.path.join(HERE, "gh_planner_rules.md")).read()


def sh(*a, **k):
    return subprocess.run(a, capture_output=True, text=True, **k)


def token():
    return os.environ.get("GHP_KEY", "")


def live_models():
    """The endpoint's own model list - flash text models first, newest first (names retire: 2.x 404'd on 15 Dec 2026)."""
    try:
        req = urllib.request.Request(URL.rsplit("/chat/", 1)[0] + "/models", headers={"Authorization": f"Bearer {token()}"})
        ids = [m["id"].split("/")[-1] for m in json.load(urllib.request.urlopen(req, timeout=60)).get("data", [])]
    except (OSError, ValueError, KeyError) as e:
        print("  model list failed:", e); return []
    print("  models offered:", ", ".join(ids)[:900])
    bad = ("image", "tts", "audio", "live", "embed", "vision", "thinking", "exp", "native", "robotics", "computer", "aqa", "nano")
    ok = [i for i in ids if ("flash" in i or "gemma" in i) and not any(b in i for b in bad)]
    ver = lambda i: [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)", i)[:1]] or [0]
    # daily free quotas: full flash smallest, flash-lite larger, Gemma largest - best first, fall through (15 Dec 2026)
    flash = sorted([i for i in ok if "flash" in i and "lite" not in i], key=lambda i: (ver(i), "preview" not in i), reverse=True)[:3]
    lite = sorted([i for i in ok if "lite" in i], key=lambda i: (ver(i), "preview" not in i), reverse=True)[:3]
    gemma = sorted([i for i in ok if "gemma" in i], key=lambda i: (ver(i), "31b" in i or "27b" in i), reverse=True)[:2]
    return flash + lite + gemma


def ask(messages):
    """One chat call; JSON object back, or None when every model is out for today."""
    global calls
    for model in MODELS:
        if model in dead:
            continue
        if calls >= MAX_CALLS:
            return None
        calls += 1
        print(f"  call {calls}: {model}")
        body = json.dumps({"model": model, "messages": messages, "temperature": 0.4, "max_tokens": 8000,
                           "response_format": {"type": "json_object"}}).encode()
        req = urllib.request.Request(URL, body, {"Authorization": f"Bearer {token()}", "Content-Type": "application/json"})
        wait = 0
        for attempt in range(6):   # free tiers limit requests per MINUTE: wait what the server says, never drop the work
            time.sleep(max(wait, PACE - (time.time() - last[0])))
            last[0] = time.time()
            try:
                raw = urllib.request.urlopen(req, timeout=240).read().decode()
                try:
                    out = json.loads(raw)
                except ValueError:
                    print(f"  {model}: not an API answer ({raw[:40]!r}) - endpoint dead"); break
                txt = re.sub(r"^```(?:json)?|```$", "", (out["choices"][0]["message"].get("content") or "").strip()).strip()
                try:
                    j = json.loads(txt)
                    return {"clips": j} if isinstance(j, list) else j if isinstance(j, dict) else {}
                except ValueError:
                    print(f"  {model}: reply not JSON ({txt[:60]!r})"); return {}
            except urllib.error.HTTPError as e:
                msg = e.read().decode()[:3000]
                if e.code == 429 and "PerDay" not in msg and "limit: 0" not in msg:
                    m = re.search(r'retryDelay"?\s*:\s*"?(\d+)', msg)
                    wait = int(e.headers.get("Retry-After") or (m.group(1) if m else 0) or 30 * (attempt + 1)) + 2
                    print(f"  {model}: 429 per-minute - waiting {wait}s"); continue
                q = re.findall(r'"quota(?:Id|Value)"\s*:\s*"([^"]+)"', msg)
                print(f"  {model}: HTTP {e.code} {' '.join(q[:2]) or msg[:200]}")
                if e.code == 400 and b"response_format" in req.data and re.search(r"json|response_format|mime", msg, re.I):
                    req.data = req.data.replace(b',"response_format": {"type": "json_object"}', b"").replace(
                        b', "response_format": {"type": "json_object"}', b""); wait = 0; continue
                if e.code < 500:
                    break
                wait = 20
            except (KeyError, IndexError, OSError) as e:
                print(f"  {model}: {e}"); wait = 20
        dead.add(model)
    if len(dead) == len(MODELS) and not getattr(ask, "listed", False):
        ask.listed = True
        new = [m for m in live_models() if m not in dead]
        if new:
            print("  switching to:", ", ".join(new)); MODELS.extend(new); return ask(messages)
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
                words.append((norm(w), a, b))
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


def place(clip, words):
    """Set in/out from the words. Returns a problem string or None."""
    s = find(words, clip.get("start_words", ""), near=float(clip.get("approx_start") or 0))
    if not s:
        return f"start_words '{clip.get('start_words')}' not found word for word in the transcript - copy 3-5 consecutive words exactly"
    i, _ = s[0]; t0 = words[i][1]
    for j, n in find(words, clip.get("end_words", ""), after=t0):
        t1 = words[j + n - 1][2]
        if 20 <= t1 - t0 <= 180:
            clip["in"], clip["out"] = round(t0, 2), round(t1, 2)
            return None
    return f"end_words '{clip.get('end_words')}' not found word for word 20-180 s after the start - copy the last 3-5 words of the payoff exactly"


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
    chunks, cur = [], []
    for l in blocks:
        if cur and sum(len(x) for x in cur) + len(l) > CHUNK:
            chunks.append(cur); cur = []
        cur.append(l)
    if cur:
        chunks.append(cur)
    name = free_name(v)
    path = os.path.join(PLANS, name + ".json")
    clips, brand_word = [], None
    for k, ch in enumerate(chunks):
        if calls >= MAX_CALLS or len(MODELS) == len(dead):
            break
        have = ", ".join(c["slug"] for c in clips) or "none"
        r = ask([{"role": "system", "content": RULES},
                 {"role": "user", "content": f"Episode '{title}' ({v}), part {k + 1} of {len(chunks)}. "
                  f"Clips already planned from it: {have}. Lines marked '=== USED' are taken: never cut inside them.\n"
                  f"TRANSCRIPT (each line starts with its second):\n" + "\n".join(ch)}])
        if not r:
            continue
        brand_word = brand_word or r.get("brand_word")
        for c in [x for x in r.get("clips", []) if isinstance(x, dict)][:3]:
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
            "note": f"{dt.date.today():%d %b %Y} - '{title}' (Rumble {v}). GitHub planner ({MODELS[0]}).", "clips": []}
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
            for k, v in probs.items():
                print(f"  drop {k}: {' | '.join(v)[:300]}")
            clips = [c for c in clips if c["slug"] not in probs]
            break
        for c in list(clips):
            if c["slug"] not in probs:
                continue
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


def main():
    if not (URL and MODELS and token()):
        print("gh_planner: no model endpoint set (secrets GHP_URL + GHP_KEY, variable GHP_MODELS) - nothing to do")
        return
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
        if total >= TARGET or calls >= MAX_CALLS or len(dead) == len(MODELS):
            break
        if not os.path.exists(os.path.join(WORK, f"{v}.srt")):
            continue
        print(f"{v} '{titles.get(v, '')[:50]}'")
        n = plan_episode(v, titles.get(v, v))
        total += n
        if n:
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
