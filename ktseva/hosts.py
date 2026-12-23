#!/usr/bin/env python3
"""KTSEVA HOST TEST (23 Dec 2026): which FREE route makes the most real AI host reacting to real Kevin.

Kamay rejected the Wan 2.2 woman (16 Dec) as "too cheap, too AI". Bar: IG reaction pages with real Kevin
on top and a believable host below. Routes tried here, all free public Hugging Face Spaces:
  probe     print each Space's API (names and inputs) so the calls below are exact
  still     photoreal still of an invented host (Z-Image-Turbo, then FLUX)
  lp        LivePortrait: the still driven by a real reaction motion clip -> keeps the photo's own pixels
  longcat   LongCat-Video-Avatar: the still + near-silent room tone + a 'listening, nodding' prompt
Nothing is posted. Files go to the 'previews' release as ktseva_ht_*.
"""
import json
import os
import shutil
import subprocess
import sys

from gradio_client import Client, handle_file

OUT = "/tmp/ks"
TOK = os.environ.get("HF_TOKEN") or None
SPACES = {
    "zimage": "Tongyi-MAI/Z-Image-Turbo",
    "krea": "black-forest-labs/FLUX.1-Krea-dev",
    "lp": "KwaiVGI/LivePortrait",
    "lp2": "innoai/LivePortrait",
    "longcat": "victor/LongCat-Video-Avatar-1.6",
    "wan": "saravutw/wan2-2-i2v-lightning-4-8step-custom",
}


# The Hugging Face key goes only to Spaces run by the model makers themselves. Community copies are
# called anonymously, so no one else's Space ever receives the key.
OFFICIAL = ("Tongyi-MAI/", "black-forest-labs/", "KwaiVGI/")


def client(key):
    s = SPACES[key]
    if TOK and s.startswith(OFFICIAL):
        return Client(s, token=TOK, verbose=False)
    return Client(s, verbose=False)


def probe(_):
    for k, s in SPACES.items():
        print(f"\n===== {k}: {s}", flush=True)
        try:
            c = client(k)
            print(str(c.view_api(print_info=False, return_format="str"))[:2500], flush=True)
        except Exception as e:
            print("  ERROR", repr(e)[:300], flush=True)


PREV = "https://github.com/kamaycampos/kt-machine/releases/download/previews/"
HOST = ("Candid photo taken at night on an iPhone, a real woman in her early thirties with long dark brown hair, "
        "natural face with real skin texture, pores and tiny imperfections, no heavy makeup, wearing a soft oatmeal "
        "knit sweater, sitting on a couch in her warm cozy living room, framed from the chest up, her face turned "
        "slightly to her left, calmly watching a TV we cannot see, relaxed, attentive, lips gently closed, lit by "
        "the soft cool glow of the TV on one side and a warm floor lamp behind her, shallow depth of field, natural "
        "phone noise, unstaged, a real person at home, not a model, not a render, not CGI, no text, no watermark.")
LISTEN = ("A woman sits on her couch at night silently watching a TV off to her left, listening intently. She nods "
          "slowly, a warm closed-lip smile grows, her eyebrows rise in surprise, then she nods in agreement. Her "
          "mouth stays closed, she does not speak, natural blinking, subtle breathing, the camera is still.")


def sh(*a):
    print("$", " ".join(a)[:220], flush=True)
    subprocess.run(a, check=True)


def dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", p]).decode().strip())


def find_path(o, exts):
    """The first local file path inside whatever a Space returned."""
    if isinstance(o, str):
        return o if o.lower().endswith(exts) and os.path.exists(o) else None
    if isinstance(o, dict):
        o = list(o.values())
    if isinstance(o, (list, tuple)):
        for x in o:
            r = find_path(x, exts)
            if r:
                return r
    return None


def still(dest):
    tries = [
        ("zimage", lambda c: c.predict(HOST, "1024x1024 ( 1:1 )", 7, 8, 3.0, False, [], api_name="/generate")),
        ("krea", lambda c: c.predict(HOST, 7, False, 1024, 1024, 4.5, 28, api_name="/infer")),
    ]
    for key, call in tries:
        try:
            r = find_path(call(client(key)), (".png", ".jpg", ".jpeg", ".webp"))
            if r:
                sh("ffmpeg", "-v", "error", "-y", "-i", r, "-q:v", "2", dest)
                print("still from", key, flush=True)
                return key
        except Exception as e:
            print(f"still {key}: {e!r:.300}", flush=True)
    return None


def driving(dest):
    """A ~12 s real-reaction motion clip (listen, surprise, listen) to drive the face."""
    parts = []
    for n in ("ktseva_a_listen.mp4", "ktseva_a_wow.mp4"):
        sh("curl", "-sL", "-o", f"{OUT}/drv_{n}", PREV + n)
        parts.append(f"{OUT}/drv_{n}")
    seq = [parts[0], parts[0]] if os.environ.get("DRV", "listen") == "listen" else [parts[0], parts[1], parts[0]]
    lst = f"{OUT}/drv.txt"
    open(lst, "w").write("".join(f"file '{p}'\n" for p in seq))
    sh("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-vf", "fps=25,scale=512:512",
       "-an", "-c:v", "libx264", "-crf", "16", dest)


def route_lp(img, dest):
    drv = f"{OUT}/drv.mp4"
    driving(drv)
    try:
        c = client("lp2")
        o = c.predict(handle_file(img), {"video": handle_file(drv)}, True, True, True, api_name="/gpu_wrapped_execute_video")
        r = find_path(o[0] if isinstance(o, (list, tuple)) else o, (".mp4",))
        if r:
            shutil.copy(r, dest)
            return dest
    except Exception as e:
        print(f"lp: {e!r:.400}", flush=True)
    return None


def route_longcat(img, dest, secs=10):
    wav = f"{OUT}/room.wav"     # near-silent room tone: the face listens instead of talking
    sh("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"anoisesrc=color=pink:amplitude=0.003:d={secs}",
       "-ar", "16000", "-ac", "1", wav)
    for res in ("720p", "480p"):
        try:
            c = client("longcat")
            o = c.predict(handle_file(img), handle_file(wav), LISTEN, res, 42, "Clean speech (fast)",
                          "DBCache faster", api_name="/generate")
            r = find_path(o, (".mp4",))
            if r:
                shutil.copy(r, dest)
                print("longcat at", res, flush=True)
                return dest
        except Exception as e:
            print(f"longcat {res}: {e!r:.400}", flush=True)
    return None


WAN_NEG = ("blurry, low quality, deformed, watermark, text, bad anatomy, tongue, open mouth, talking, singing, "
           "hand near mouth, looking at camera, camera movement")
WAN_MOVES = [
    "She keeps watching the TV, blinks naturally and slowly nods twice, breathing softly. Her lips stay closed, "
    "she does not talk, the camera is completely still, real person.",
    "She keeps watching the TV and a warm genuine closed-lip smile spreads across her face, her eyebrows lift a "
    "little, she nods in agreement. Her lips stay closed, the camera is completely still, real person.",
]


def route_wan(img, dest):
    """Wan 2.2 image-to-video from the new photoreal still: two reactions joined (listen, then smile)."""
    got = []
    for i, move in enumerate(WAN_MOVES):
        try:
            c = Client("https://saravutw-wan2-2-i2v-lightning-4-8step-custom.hf.space", verbose=False)
            o = c.predict(handle_file(img), None, move, 4, WAN_NEG, 4.0, 1, 1, 42, True, 5, "UniPCMultistep",
                          3.0, 16, False, True, api_name="/generate_video")
            r = find_path(o, (".mp4",))
            if r:
                d = f"{OUT}/wan{i}.mp4"
                sh("ffmpeg", "-v", "error", "-y", "-i", r, "-vf", "fps=30", "-an", "-c:v", "libx264", "-crf", "16", d)
                got.append(d)
        except Exception as e:
            print(f"wan {i}: {e!r:.400}", flush=True)
    if not got:
        return None
    lst = f"{OUT}/wan.txt"
    open(lst, "w").write("".join(f"file '{p}'\n" for p in got))
    sh("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", dest)
    return dest


def compose(kev, host, out, secs):
    """1080x1920: real Kevin (title, Kevin, word captions) on top, the host reacting below, Kevin's sound."""
    loop = out + ".host.mp4"    # forward then backward, repeated: a smooth endless reaction
    sh("ffmpeg", "-v", "error", "-y", "-i", host, "-filter_complex",
       "[0:v]fps=30,scale=1080:1010:force_original_aspect_ratio=increase,crop=1080:1010,split[a][b];"
       "[b]reverse[r];[a][r]concat=n=2:v=1[v]", "-map", "[v]", "-an", "-c:v", "libx264", "-crf", "16", loop)
    sh("ffmpeg", "-v", "error", "-y", "-t", str(secs), "-i", kev, "-stream_loop", "-1", "-i", loop,
       "-filter_complex", "[0:v]crop=1080:910:0:380[top];[1:v]setpts=PTS-STARTPTS[bot];"
       "[top][bot]vstack=inputs=2,format=yuv420p[v]", "-map", "[v]", "-map", "0:a", "-t", str(secs),
       "-c:v", "libx264", "-crf", "19", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out)
    os.remove(loop)


def go(args):
    """go KEV_URL [routes]: routes default lp,wan (LongCat needs a paid HF plan: 480 s GPU > free cap)."""
    kev_url, secs = args[0], 22.8
    kev = f"{OUT}/kev.mp4"
    sh("curl", "-sL", "-o", kev, kev_url)
    img = f"{OUT}/ktseva_ht_host.jpg"
    sh("curl", "-sfL", "-o", img, PREV + "ktseva_ht_host.jpg")      # keep the approved-looking still
    if not os.path.getsize(img) and not still(img):
        print("NO STILL"); return
    want = (args[1] if len(args) > 1 else "lp,wan").split(",")
    ROUTES = [(n, f) for n, f in (("lp", route_lp), ("wan", route_wan), ("longcat", route_longcat)) if n in want]
    done = {}
    for name, fn in ROUTES:
        raw = f"{OUT}/ktseva_ht_{name}{os.environ.get('TAG', '')}_raw.mp4"
        if fn(img, raw):
            compose(kev, raw, f"{OUT}/ktseva_ht_sample_{name}{os.environ.get('TAG', '')}.mp4", secs)
            done[name] = True
        else:
            done[name] = False
    print("RESULT", json.dumps(done), flush=True)
    for f in os.listdir(OUT):
        if not f.startswith("ktseva_"):
            os.remove(os.path.join(OUT, f))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    {"probe": probe, "go": go}[sys.argv[1]](sys.argv[2:] if len(sys.argv) > 2 else [])
