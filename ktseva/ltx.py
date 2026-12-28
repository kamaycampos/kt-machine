"""KTSEVA LTX TEST (28 Dec 2026): whole-body video of the AI host from one still, official Lightricks Spaces only."""
import os, shutil, sys, time
from gradio_client import Client, handle_file
OUT = "/tmp/ks"; os.makedirs(OUT, exist_ok=True); IMG = "ktseva/B.png"
P = ("A real phone video, locked-off camera on a desk, one continuous take, no cuts, no zoom. A woman with round glasses sits at her desk at "
     "night listening to a video on her laptop. She breathes calmly, her shoulders rise and fall, she shifts her weight and her folded "
     "hands move a little. Her eyes read the screen and she blinks. Something she hears lands: a small smile slowly forms, she exhales "
     "through her nose, gives one slow gentle nod with her whole upper body following, then relaxes again. Her lips stay closed, she "
     "never speaks. Unhurried, ordinary, natural human timing. Quiet room tone.")
def find(o):
    if isinstance(o, str): return o if o.endswith(".mp4") and os.path.exists(o) else None
    for x in (o.values() if isinstance(o, dict) else o if isinstance(o, (list, tuple)) else []):
        r = find(x)
        if r: return r
RUNS = {"25": ("Lightricks/LTX-2.5", "/run", dict(prompt=P, image_path=handle_file(IMG), height=832, width=1088, duration_s=8, seed=7, auto_len=False, randomize_seed=False, do_enhance=False)),
        "23": ("Lightricks/LTX-2-3", "/generate_video", dict(input_image=handle_file(IMG), prompt=P, duration=6, enhance_prompt=False, seed=7, randomize_seed=False, height=832, width=1088))}
for k in sys.argv[1:]:
    s, api, kw = RUNS[k]; t = time.time()
    try:
        o = Client(s, token=os.environ.get("HF_TOKEN"), verbose=False).predict(api_name=api, **kw); r = find(o)
        shutil.copy(r, f"{OUT}/ltx{k}.mp4"); print(k, "OK", round(time.time() - t), "s", flush=True)
    except Exception as e: print(k, "FAILED", repr(e)[:500], flush=True)
