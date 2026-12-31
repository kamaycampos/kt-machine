"""Render and check ONE shard of a clip plan (a couple of clips) on this server.

Every gate runs exactly as on the Mac (kt_batch_build in no-queue mode): hook
lint, ending verdict, render, caption sync against the waveform, first/last
seconds - plus the 1080p source gate and word-level edge snapping (run_plans).
Clips that pass are handed to factory/queue.py as an artifact; nothing is
queued from here, so parallel shards never fight over the manifest.

    python factory/build_shard.py <plan> <shard>
"""
import glob, json, os, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.expanduser("~/Kamay"))
import run_plans as R  # noqa: E402
from shard import SIZE  # noqa: E402

plan, shard = sys.argv[1], sys.argv[2]
p = json.load(open(os.path.join(R.PLANS, f"{plan}.json")))
# AWAKENED RISE KEEPS HER OWN LOOK (2 Nov 2026, Kamay: "put ar back"). KT_LOOK is a repo
# variable, so Kamay's cinema look reached Yaren's brand on 2 Nov; nobody chose it for her.
# Every render below is a subprocess, so this reaches the clip, YouTube cut and variants.
# A TEST PLAN MAY PREVIEW A LOOK before the repo switches to it ("look": "word", 3 Nov 2026).
if p.get("look") and p.get("test"):
    os.environ["KT_LOOK"] = p["look"]
if p.get("head") and p.get("test"):                # the same for the headline dress (KT_HEAD=box, 27 Nov 2026)
    os.environ["KT_HEAD"] = p["head"]
if p["brand"].startswith("AR_"):
    os.environ["KT_LOOK"] = "classic"
    os.environ.pop("KT_HEAD", None)                # Yaren's brand keeps her look; nobody chose this for her
# THE LOOK TEST (10 Nov 2026, Kamay: "test both first"). KT Instagram views fell from ~1 Nov
# (median 207-979 -> 67-189, skip 45-52% -> 53-61%), the week the cinema look went live. Repo
# variable LOOK_TEST="classic,cinema" splits new plans between the looks by a stable hash of
# the plan name, so the same plan always gets the same look; queue.py stamps "look" on each
# clip in the manifest and the daily strategist compares them. Never AR_, never a test plan.
elif os.environ.get("LOOK_TEST") and not p.get("test"):
    import hashlib
    _looks = [x.strip() for x in os.environ["LOOK_TEST"].split(",") if x.strip()]
    if _looks:
        os.environ["KT_LOOK"] = _looks[int(hashlib.md5(plan.encode()).hexdigest(), 16) % len(_looks)]
print("look:", os.environ.get("KT_LOOK") or "classic")
key = f"{plan}__s{shard}"
# "v<clip>_<first>" = a TRIAL VARIANT shard (shard.py): VSIZE hook variants of one clip, nothing else.
vshard = shard.startswith("v")
if vshard:
    vclip, vfirst = (int(x) for x in shard[1:].split("_"))
    sub = dict(p, clips=p["clips"][vclip:vclip + 1])
else:
    shard = int(shard)
    sub = dict(p, clips=p["clips"][shard * SIZE:(shard + 1) * SIZE])
json.dump(sub, open(os.path.join(R.PLANS, f"{key}.json"), "w"), indent=1, ensure_ascii=False)

vid = p["source"][:-4]
mp4 = R.fetch_source(vid)
if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "vault.py")):   # a member's copy has none
    import vault
    vault.black_white(vid)                         # Kevin's 2009-2012 shows only (Kamay, 30 Dec 2026)
# The renderer reads the episode's transcript from disk, and the lock has to be
# up to date or it refuses to render at all (19 Sept: both stopped every clip).
srt = os.path.join(R.K, "transcripts", f"{vid}.srt")
if not os.path.exists(srt):
    R.sh("gh", "release", "download", "sources", "-R", os.environ.get("GITHUB_REPOSITORY", "kamaycampos/kt-machine"),
         "-p", f"{vid}.srt.enc", "-D", "/tmp", "--clobber")
    for kname in ("TRANSCRIPT_KEY", "FACTORY_KEY"):          # new key first, old transcripts fall back
        if R.sh("openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-pass", f"env:{kname}",
                "-in", f"/tmp/{vid}.srt.enc", "-out", srt).returncode == 0:
            break
    print("transcript:", os.path.exists(srt), srt)
import kt_lock
import kt_sync_check as _sync
print("locked now published:", kt_lock.sync())
h = R.height(mp4)
out = "/tmp/shard_out"
os.makedirs(out, exist_ok=True)
result = {"plan": plan, "shard": shard, "brand": p["brand"], "source": p["source"],
          "test": bool(p.get("test")), "height": h, "clips": [], "files": [], "variant_shard": vshard,
          "look": os.environ.get("KT_LOOK") or "classic"}
if p.get("test"):
    os.environ["OPENER_PREVIEW"] = "1"          # a preview build shows the opener before it goes live
# 720p FOR A LISTED EPISODE (11 Nov 2026). Kevin's fresh 1080p money shows are used up; his
# listed 720p shows were stocked, planned (6 clips) and then refused here. 720p is the floor for
# an episode on a month list - never 360p/480p, which is what went out blurry on 18 Sept.
_listed = set()
for _f in ("source_plan.json", "ar_source_plan.json"):
    try:
        _listed |= {x["id"] for x in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), _f)))["episodes"]}
    except (OSError, ValueError, KeyError):
        pass
# 720p FOR EVERY EPISODE (12 Dec 2026). The stocker, the inbox and the planner all take 720p (Kamay, 1 Dec:
# "720p is enough for the automatic pick too"), but this gate still wanted 1080p for an unlisted show: the
# planner cut 6 clips from the 720p "Ten Steps to Manifesting" twice and every one was refused here. Never under 720p.
GATE = 720
if h < GATE:
    print(f"REFUSED: source is {h}p, the gate is {GATE}p")
    # SAY IT PER CLIP (12 Dec 2026): 84 of KT's 111 "no clip came out of the render" were this refusal,
    # unsaid, so the planner skipped them as "names nothing to fix" and re-planned the same source.
    with open(os.path.join(out, "report.md"), "w") as fh:
        fh.write("".join(f"  FAIL {c['slug']}: refused - source is {h}p, the gate is {GATE}p (pick another episode)\n"
                         for c in sub["clips"]))
else:
    # A CLIP DROPPED HERE MUST SAY WHY (20 Oct 2026). fix_edges drops a clip that runs
    # into the next topic, has no clean ending near, or opens on B-roll with no face -
    # but only printed it to this job's log. queue.py reads reasons from report.md, so
    # 12 of Yaren's clips were filed as "no clip came out of the render", and her
    # planner refused to re-cut them ("names nothing to fix"). Keep the words.
    import contextlib, io
    buf = io.StringIO()

    class _Tee(io.TextIOBase):
        def write(self, t):
            buf.write(t); sys.__stdout__.write(t); return len(t)
    with contextlib.redirect_stdout(_Tee()):
        R.fix_edges(key)
    edge_drops = [l.strip() for l in buf.getvalue().splitlines() if "dropped" in l]
    fixed = json.load(open(os.path.join(R.PLANS, f"{key}.json")))["clips"]
    if not vshard:
        _bb = io.StringIO()

        class _Tee2(io.TextIOBase):
            def write(self, t):
                _bb.write(t); sys.__stdout__.write(t); return len(t)
        with contextlib.redirect_stdout(_Tee2()):
            R.batch([key], test=True)               # render + check, never queue here
        _blog = _bb.getvalue()
    bdir = os.path.join(R.K, "POST_TODAY", p["brand"])
    for c in ([] if vshard else fixed):
        hits = [f for f in glob.glob(os.path.join(bdir, f"*_{c['slug']}_*s.mp4")) if "__" not in os.path.basename(f)]
        if not hits:
            continue                                # failed a gate (moved to _failed) or dropped
        # IS IT KEVIN WHO IS TALKING? (Kamay's yes, 31 Dec 2026; kt_kevin.py, first made by Yaren) A guest's own story must never
        # go out as "Kevin says". Here and not in kt_batch_build.py: the kit copies that file whole and adds its own lines to it.
        # The face check in kt_batch_build.py stays: a clip must pass both. A check that cannot run stops this build, and the
        # next run tries it again, so no clip is lost and none goes out unheard. Yaren's brand is hers.
        if not p["brand"].startswith("AR_"):
            import kt_kevin
            _kok, _kwhy = kt_kevin.check(hits[0], old_show=os.environ.get("KT_BW") == "1")
            print(f"  voice {c['slug']}: {_kwhy}")
            if not _kok:
                with open(os.path.join(R.K, "work", "proposals", "BATCH_REPORT.md"), "a") as _fh:
                    _fh.write(f"\n  FAIL {os.path.basename(hits[0])}: {_kwhy}\n")
                continue
        result["clips"].append(c)
        # YOUTUBE GETS THE FULL-SCREEN CUT (19 Nov 2026). YouTube Studio, read clip by clip: our
        # Oct/early-Nov hits (Kevin's face filling the phone) kept 90-92% of Shorts viewers ("stayed
        # to watch"); the wide archive look (picture band, black above and below) keeps 47-79%, and
        # KT's median Short fell from ~300-600 to ~150 views. Instagram and TikTok keep the wide look
        # Kamay chose on 13 Nov; YouTube is given the same clip rendered in the full-screen look as
        # its "__yt59" file (the file poster.youtube already prefers). YT_FULL_LOOK=off stops it.
        _yl = (os.environ.get("YT_FULL_LOOK") or "cinema").lower()
        if (os.environ.get("KT_LOOK") or "").lower() == "archive" and _yl != "off":
            try:
                import subprocess as _sp2
                _yd = f"/tmp/ytfull/{c['slug']}"
                os.makedirs(_yd, exist_ok=True)
                _ycopy = lambda env: _sp2.run([sys.executable, os.path.join(R.K, "kt_render.py"), key, "--apply", "--only", c["slug"]],
                                              cwd=R.K, env=dict(env, KT_LOOK=_yl, KT_OUT=_yd), timeout=3600)
                _ycopy(os.environ)
                _main = [f for f in glob.glob(os.path.join(_yd, "*.mp4")) if "__" not in os.path.basename(f)]
                if _main and not _sync.prove(_main[0], _ycopy):      # its captions are graded too (31 Dec 2026)
                    print(f"youtube full-screen cut of {c['slug']} refused: its captions are not on his voice")
                    _main = []
                # 22 Nov 2026: THE WHOLE CLIP, UNDER ITS OWN NAME. This copy used to be saved as
                # "__yt59" (and cut to 59 s when the clip was longer). The cloud poster never
                # downloaded a "__yt59" file, so every Short from 20-22 Nov still went up in the wide
                # look (read back from YouTube's own stored frames). It is now "__ytfull": the full
                # length (YouTube has taken our full-length clips since 13 Sept), fetched by
                # run_once.py and preferred by poster.youtube. Stories never look at this name.
                _pick = (_main or [None])[0]
                if _pick:
                    shutil.copy(_pick, os.path.join(bdir, os.path.basename(hits[0])[:-4] + "__ytfull.mp4"))
                    print(f"youtube full-screen cut ({_yl}) made for {c['slug']}")
                else:
                    print(f"youtube full-screen cut NOT made for {c['slug']} - YouTube gets the wide clip")
            except Exception as _e:
                print(f"youtube full-screen cut skipped for {c['slug']}: {type(_e).__name__}: {_e}")
        for f in glob.glob(os.path.join(bdir, os.path.basename(hits[0])[:-4] + "*")):
            shutil.copy(f, out)
            result["files"].append(os.path.basename(f))
# TRIAL REELS (1 Nov 2026, Kamay: "the test of posting 7 clips a day in IG never got delivered").
# Daniel's method: the same clip, ONLY the hook changes, all posted the same day as Instagram
# Trial Reels (non-followers only). The planner gives ONE strong clip a day "trial_hooks"; each is
# rendered here with HOOK_OVERRIDE into its own folder, no story or YouTube cut, and queue.py
# uploads them; run_once.py posts them once the clip itself has posted, then scores them.
# 2 Nov 2026: only a variant shard renders them (see shard.py); queue.py drops variants whose
# clip did not pass.
if h >= GATE and not p.get("test") and vshard:
    import subprocess as _sp
    from shard import VSIZE
    # kt_render reads the clip from kt_series.json; kt_batch_build fills it on a clip shard
    _sp_path = os.path.join(R.K, "kt_series.json")
    _series = json.load(open(_sp_path))
    _series[key] = {"source": p["source"], "brand": p["brand"], "note": p.get("note", ""),
                    "clips": [{k: c[k] for k in ("slug", "in", "out", "hook", "caption") if k in c} for c in fixed]}
    json.dump(_series, open(_sp_path, "w"), indent=1)
    for c in fixed:
        hooks = (c.get("trial_hooks") or [])[:7]
        for i, hk in list(enumerate(hooks, 1))[vfirst:vfirst + VSIZE]:
            hk = hk if isinstance(hk, list) else [hk]
            vdir = f"/tmp/variants/{c['slug']}/V{i}"
            os.makedirs(vdir, exist_ok=True)
            _vcopy = lambda env: _sp.run([sys.executable, os.path.join(R.K, "kt_render.py"), key, "--apply", "--only", c["slug"]],
                                         cwd=R.K, env=dict(env, HOOK_OVERRIDE="|".join(hk), KT_OUT=vdir, NO_SIDE_CUTS="1"))
            _vcopy(os.environ)
            got = [f for f in glob.glob(os.path.join(vdir, "*.mp4")) if "__" not in os.path.basename(f)]
            got = [f for f in got if _sync.prove(f, _vcopy)]         # its captions are graded too (31 Dec 2026)
            if got:
                name = f"VAR__{p['brand']}__{c['slug']}__V{i}.mp4"
                shutil.copy(got[0], os.path.join(out, name))
                result.setdefault("variants", {}).setdefault(c["slug"], []).append({"file": name, "hook": hk})
        if c.get("trial_hooks"):
            print(f"trial variants for {c['slug']}: {len(result.get('variants', {}).get(c['slug'], []))}")
rep = os.path.join(R.K, "work", "proposals", "BATCH_REPORT.md")
if os.path.exists(rep):
    shutil.copy(rep, os.path.join(out, "report.md"))
# NO SILENT DEATHS (12 Dec 2026). A clip that made no file and that no gate line names was filed as
# "no clip came out of the render" (27 HD clips on KT): the renderer's own error went to the job log
# only. Name it with the last error line the build printed, so queue.py and the planner see a cause.
if h >= GATE and not vshard:
    _rt = open(os.path.join(out, "report.md")).read() if os.path.exists(os.path.join(out, "report.md")) else ""
    _named = {c["slug"] for c in sub["clips"] if any(c["slug"] in l and any(k in l for k in ("FAIL", "drop", "NOT QUEUED", "refused"))
                                                    for l in (_rt + "\n" + "\n".join(edge_drops)).splitlines())}
    _err = [l.strip() for l in _blog.splitlines() if re.search(r"Error|Traceback|error:|Killed|No such file|Invalid", l)]
    _why = (_err[-1][:200] if _err else "the renderer made no file and printed no error (see the factory job log)")
    _lost = [c["slug"] for c in sub["clips"] if c["slug"] not in _named and c["slug"] not in {x["slug"] for x in result["clips"]}]
    if _lost:
        with open(os.path.join(out, "report.md"), "a") as fh:
            fh.write("".join(f"\n  FAIL {s}: render crashed - {_why}" for s in _lost) + "\n")
if h >= GATE and edge_drops and not vshard:                      # last, so queue.py's tail always holds them
    with open(os.path.join(out, "report.md"), "a") as fh:
        fh.write("\n" + "\n".join(f"  drop {p['brand']}/{l}" for l in edge_drops) + "\n")
json.dump(result, open(os.path.join(out, "result.json"), "w"), indent=1, ensure_ascii=False)
print(f"shard {key}: {len(result['clips'])} of {len(sub['clips'])} clip(s) passed every gate")
