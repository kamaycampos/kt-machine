#!/usr/bin/env python3
"""A MOVING SCENE FROM A SENTENCE, IN THE CLOUD, AT $0 (13 Nov 2026).

Kamay, 13 Nov: "the way to go fully automatic and making the clips in this most awesome way
with all things and without limits its there, you must build that and find the way."

Found and proven the same day, from this Mac with no account and no browser:
  1. the picture  - a public FLUX.1-schnell Space        (4 s,  1344x768, film-quality)
  2. the movement - a public Wan 2.2 image-to-video Space (19 s, 832x480, 16 fps, 3.5 s clip:
                    the young man turned the page and looked up)
  3. fallback     - a public LTX-Video Space, text straight to video (10 s, 960x544)
These are Hugging Face Spaces on free shared GPUs, spoken to over plain HTTP (the Gradio call
protocol). They are other people's free services: any of them can be busy, change or vanish.
So every stage has a list, each call is retried, a finished scene is kept beside the spec
(never generated twice), and a failure returns None so the builder falls back to a still or
skips the scene - a missing scene must never cost the clip.

HF_TOKEN (optional, a free Hugging Face account's read token) raises the daily GPU quota and
makes it this account's own instead of the runner's shared address.

    make("picture prompt", "out.mp4", motion="what moves")  -> path or None
    python factory/scene_gen.py "picture prompt" out.mp4 ["what moves"]
"""
import json
import os
import re
import sys
import time
import urllib.request
import uuid

# THE COSMOS LOOK, AND REAL (25 Nov 2026). Kamay: "I want it more futuristic, modern, esoteric,
# universe energy, spiritual, full professional max edition" - and minutes later: "make it realistic,
# not comic, make it REAL". So the scenes are real photographs from a feature film - real people, real
# skin, real rooms - and the energy is the light itself: deep blue/violet night, warm gold lamps, dust
# and haze in shafts of light, real stars. No drawn symbols in a scene (the sacred geometry lives in the
# title only, factory/cosmos.py). EP_LOOK=film = the old warm 1970s look.
STYLE = ("Real photograph, a frame from a high-end feature film shot on ARRI Alexa with a 35mm anamorphic lens, real "
         "people with natural skin texture, true-to-life detail, deep blue and violet ambient night light mixed with "
         "warm gold practical lamplight, real dust and haze glowing in shafts of light, subtle and natural, not "
         "illustration, not painting, not cartoon, not CGI, no text, no watermark: ")
if os.environ.get("EP_LOOK", "film") == "film":   # 25 Nov late: back to the proven look until Kamay picks (he: "dont make stuff up")
    STYLE = ("Cinematic 35mm film still, low-key warm lighting, shallow depth of field, moody, "
             "photorealistic, no text, no watermark: ")
NEG = "blurry, low quality, chaotic, deformed, watermark, text, bad anatomy, shaky camera view point"
IMAGE_SPACES = ["https://black-forest-labs-flux-1-schnell.hf.space"]
I2V_SPACES = ["https://saravutw-wan2-2-i2v-lightning-4-8step-custom.hf.space"]
T2V_SPACES = ["https://lightricks-ltx-video-distilled.hf.space"]

# ONE FACE FOR THE WHOLE SERIES (20 Dec 2026, The Recipe). kevins_apprentice's hits keep the same "young Kevin"
# in every scene; ours changed face from scene to scene (14 of 108 planned scenes even showed him). The hero is
# made ONCE (factory/assets/recipe_hero.jpg, kept in the repo) and every hero scene is that same man, edited into
# the new place by an image-editing model that keeps the face (FLUX.1 Kontext). If that model is busy, the scene is
# drawn from the same written description with one fixed seed, which keeps him close.
HERO = ("the same young man in every picture: about 25 years old, 1970s, short neatly combed light-brown hair, "
        "clean-shaven, warm hazel eyes, white dress shirt with the sleeves rolled up, a loosened dark navy tie, "
        "a worn brown leather notebook")
HERO_REF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "recipe_hero.jpg")
HERO_SEED = 1970
EDIT_SPACES = ["https://black-forest-labs-flux-1-kontext-dev.hf.space"]


ANON = [False]     # True once the account's daily GPU allowance is spent: the runner's own
                   # address has a fresh anonymous allowance on every cloud machine (14 Nov 2026)


def _hdr(extra=None):
    h = dict(extra or {})
    if os.environ.get("HF_TOKEN") and not ANON[0]:
        h["Authorization"] = "Bearer " + os.environ["HF_TOKEN"]
    return h


def _call(base, endpoint, data, timeout=420):
    """One Gradio call: post the inputs, read the event stream to its end, return the outputs."""
    b = base + "/gradio_api"
    r = urllib.request.Request(f"{b}/call/{endpoint}", data=json.dumps({"data": data}).encode(),
                               headers=_hdr({"Content-Type": "application/json"}))
    ev = json.load(urllib.request.urlopen(r, timeout=60))["event_id"]
    out = urllib.request.urlopen(urllib.request.Request(f"{b}/call/{endpoint}/{ev}", headers=_hdr()),
                                 timeout=timeout).read().decode("utf-8", "ignore")
    events = [l for l in out.split("\n") if l.startswith("event:")]
    if not events or "complete" not in events[-1]:
        raise RuntimeError("space answered " + (events[-1] if events else "nothing") + ": " + out[-200:])
    return json.loads(out[out.rindex("data: ") + 6:])


def _upload(base, path):
    bd = uuid.uuid4().hex
    body = (f'--{bd}\r\nContent-Disposition: form-data; name="files"; filename="scene.jpg"\r\n'
            f'Content-Type: image/jpeg\r\n\r\n').encode() + open(path, "rb").read() + f"\r\n--{bd}--\r\n".encode()
    r = urllib.request.Request(base + "/gradio_api/upload", data=body,
                               headers=_hdr({"Content-Type": "multipart/form-data; boundary=" + bd}))
    return json.load(urllib.request.urlopen(r, timeout=120))[0]


def _save(url, dest):
    data = urllib.request.urlopen(urllib.request.Request(url, headers=_hdr()), timeout=180).read()
    if len(data) < 5000:
        raise RuntimeError(f"file too small ({len(data)} bytes)")
    open(dest, "wb").write(data)
    return dest


def _urls(obj, ext):
    return re.findall(r'https://[^"\s]+?\.' + ext, json.dumps(obj))


def _try(fn, what, tries=2, wait=20, log=print):
    for i in range(tries):
        try:
            return fn()
        except Exception as e:                       # busy, over quota, asleep, changed
            log(f"    {what}: {type(e).__name__}: {str(e)[:160]}" + ("" if i == tries - 1 else f" - again in {wait}s"))
            if i < tries - 1:
                time.sleep(wait)
    if os.environ.get("HF_TOKEN") and not ANON[0]:
        ANON[0] = True
        log(f"    {what}: the account's allowance looks spent - trying without the key")
        return _try(fn, what, tries=1, wait=wait, log=log)
    return None


def picture(prompt, dest, log=print):
    """A film still for the prompt (WebP/PNG as served; ffmpeg reads either)."""
    for base in IMAGE_SPACES:
        def go():
            out = _call(base, "infer", [STYLE + prompt, 0, True, 1344, 768, 4], timeout=180)
            return _save(_urls(out, "(?:webp|png|jpg|jpeg)")[0], dest)
        if _try(go, "picture " + base.split("//")[1].split(".")[0], log=log):
            return dest
    return None


def _info(base):
    """The Space's own list of endpoints and their inputs (so a call never guesses an order)."""
    r = urllib.request.Request(base + "/gradio_api/info", headers=_hdr())
    return json.load(urllib.request.urlopen(r, timeout=60))


def _ordered(base, endpoint, named):
    """The inputs in the Space's own order: a value by its parameter name, the Space's default otherwise."""
    eps = _info(base).get("named_endpoints", {})
    ep = eps.get("/" + endpoint) or next(iter(eps.values()))
    data = []
    for prm in ep["parameters"]:
        nm = prm.get("parameter_name") or prm.get("label", "")
        if nm in named:
            data.append(named[nm])
        elif prm.get("parameter_has_default"):
            data.append(prm.get("parameter_default"))
        else:
            data.append(None)
    return data


def picture_seeded(prompt, dest, seed=HERO_SEED, log=print):
    for base in IMAGE_SPACES:
        def go():
            out = _call(base, "infer", [STYLE + prompt, seed, False, 1344, 768, 4], timeout=180)
            return _save(_urls(out, "(?:webp|png|jpg|jpeg)")[0], dest)
        if _try(go, "picture (fixed seed) " + base.split("//")[1].split(".")[0], log=log):
            return dest
    return None


def hero_ref(dest=HERO_REF, log=print):
    """The series' one face, made once and kept."""
    if os.path.exists(dest) and os.path.getsize(dest) > 20000:
        return dest
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    return picture_seeded("A portrait of " + HERO + ", seated at a wooden kitchen table at night, warm lamplight, "
                          "looking just past the camera, calm and determined, head and shoulders, sharp focus on the face",
                          dest, log=log)


def picture_hero(prompt, dest, ref=HERO_REF, log=print):
    """The scene with the series' hero in it: the reference man, edited into the new place."""
    if ref and os.path.exists(ref):
        for base in EDIT_SPACES:
            def go():
                p = _upload(base, ref)
                img = {"path": p, "meta": {"_type": "gradio.FileData"}}
                text = ("Keep this exact man, the same face, hair and clothes. Place him in a new scene: " + prompt +
                        ". " + STYLE.rstrip(": ") + ". Widescreen film frame, his face clearly lit and easy to see.")
                data = _ordered(base, "infer", {"input_image": img, "prompt": text, "seed": HERO_SEED,
                                                "randomize_seed": False, "guidance_scale": 2.5})
                out = _call(base, "infer", data, timeout=300)
                return _save(_urls(out, "(?:webp|png|jpg|jpeg)")[0], dest)
            if _try(go, "hero edit " + base.split("//")[1].split(".")[0], log=log):
                return dest
    return picture_seeded(prompt + ". The man is " + HERO, dest, log=log)


def animate(image, motion, dest, seconds=3.5, log=print):
    for base in I2V_SPACES:
        def go():
            p = _upload(base, image)
            img = {"path": p, "meta": {"_type": "gradio.FileData"}}
            out = _call(base, "generate_video",
                        [img, None, motion, 4, NEG, seconds, 1, 1, 42, True, 5, "UniPCMultistep", 3.0, 16, False, True])
            return _save(_urls(out, "mp4")[-1], dest)
        if _try(go, "movement " + base.split("//")[1].split(".")[0], log=log):
            return dest
    return None


def text_to_video(prompt, dest, seconds=4, log=print):
    for base in T2V_SPACES:
        def go():
            out = _call(base, "text_to_video",
                        [STYLE.replace("film still", "film scene") + prompt,
                         "worst quality, inconsistent motion, blurry, jittery, distorted",
                         None, None, 544, 960, "text-to-video", seconds, 9, 42, True, 1, True])
            return _save(_urls(out, "mp4")[-1], dest)
        if _try(go, "text-to-video " + base.split("//")[1].split(".")[0], log=log):
            return dest
    return None


def make(prompt, dest, motion=None, log=print, hero=False):
    """prompt -> a moving scene at dest (mp4). Returns dest, or None when every route failed.

    The still is kept as dest + '.jpg': a builder can fall back to it (a slow push on a still)
    and a cover can be made from it (kt_cover.from_image)."""
    if os.path.exists(dest) and os.path.getsize(dest) > 20000:
        return dest
    still = dest + ".src"
    motion = motion or "slow cinematic camera push in, natural subtle movement, light flickers"
    got = picture_hero(prompt, still, log=log) if hero else picture(prompt, still, log=log)
    if got:
        if animate(still, motion + ". Smooth, cinematic. The man's face stays the same.", dest, log=log):
            return dest
    if hero:
        return None                     # a hero scene without his face is not one: the builder leaves it out
    if text_to_video(prompt + ". " + motion, dest, log=log):
        return dest
    return None


if __name__ == "__main__":
    a = sys.argv
    if a[1] == "--hero-ref":         # the series' one face: --hero-ref [path]
        r = hero_ref(a[2] if len(a) > 2 else HERO_REF)
        print(r)
        sys.exit(0 if r else 1)
    if a[1] == "--animate":          # our OWN picture set moving: --animate picture out.mp4 "what moves" [seconds]
        r = animate(a[2], a[4] + ". Smooth, cinematic.", a[3], seconds=float(a[5]) if len(a) > 5 else 3.5)
        print(r)
        sys.exit(0 if r else 1)
    hero = len(a) > 4 and a[4] not in ("", "0")
    print(make(a[1], a[2], a[3] if len(a) > 3 else None, hero=hero))
