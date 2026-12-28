"""One continuous take of the AI host: 5 s scenes from LTX-2.5, each starting on the calmest late frame of the one before."""
import os, shutil, subprocess, sys, time, cv2, numpy as np
from gradio_client import Client, handle_file
OUT = "/tmp/ks"; os.makedirs(OUT, exist_ok=True)
BASE = ("Real phone video, locked-off camera, one continuous take. A woman with round glasses sits quietly at her desk at night, forearms resting "
        "on the desk, silently listening to a video on her laptop, lips together the whole time. Almost still, like a person absorbed in what "
        "she hears. She breathes gently and blinks. ")
ACTS = ["Her eyes stay on the screen, focused. Only tiny natural movements.",
        "A small closed-lip smile slowly forms at something she hears, then fades.",
        "She gives one slow, small nod, eyes on the screen.",
        "Her eyebrows lift slightly, impressed, and she leans in a little toward the screen.",
        "She listens, absolutely absorbed, her head tilted slightly.",
        "She nods slowly twice, agreeing, with a faint closed-lip smile.",
        "She takes a slow breath, her shoulders relax, eyes on the screen.",
        "She looks down for a moment, thinking about it, then back at the screen.",
        "A warm closed-lip smile grows and stays while she keeps watching the screen.",
        "She lifts her eyes from the screen, looks straight into the camera and holds a warm, knowing closed-lip smile."]
img = "ktseva/B.png"; n = int(sys.argv[1]) if len(sys.argv) > 1 else len(ACTS); c = Client("Lightricks/LTX-2.5", token=os.environ.get("HF_TOKEN"), verbose=False)
def find(o):
    if isinstance(o, str): return o if o.endswith(".mp4") and os.path.exists(o) else None
    for x in (o.values() if isinstance(o, dict) else o if isinstance(o, (list, tuple)) else []):
        r = find(x)
        if r: return r
for i, a in enumerate(ACTS[:n]):
    for t in range(3):
        try:
            s = time.time(); r = find(c.predict(prompt=BASE + a, image_path=handle_file(img), height=832, width=1088, duration_s=5, seed=11 + i, auto_len=False,
                                                randomize_seed=False, do_enhance=False, api_name="/run")); break
        except Exception as e:
            print(i, "try", t, repr(e)[:300], flush=True); r = None
            if "quota" in repr(e).lower(): break
            time.sleep(15)
    if not r: print("STOPPED at scene", i, flush=True); break
    v = cv2.VideoCapture(r); F = []
    while True:
        ok, f = v.read()
        if not ok: break
        F.append(f)
    d = [np.abs(cv2.GaussianBlur(F[k], (0, 0), 3).astype(int) - cv2.GaussianBlur(F[k - 1], (0, 0), 3)).mean() for k in range(1, len(F))]
    lo = len(F) - 26; e = len(F) - 1 if i == n - 1 else lo + int(np.argmin(d[lo - 1:])); img = f"{OUT}/end{i:02d}.png"; cv2.imwrite(img, F[e])
    w = cv2.VideoWriter(f"{OUT}/raw.avi", cv2.VideoWriter_fourcc(*"FFV1"), 24, (F[0].shape[1], F[0].shape[0]))
    for f in F[(1 if i else 0):e + 1]: w.write(f)
    w.release(); subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{OUT}/raw.avi", "-crf", "10", "-pix_fmt", "yuv420p", f"{OUT}/s{i:02d}.mp4"], check=True)
    print(i, "OK", round(time.time() - s), "s, kept", e + 1, "of", len(F), flush=True)
if os.path.exists(f"{OUT}/raw.avi"): os.remove(f"{OUT}/raw.avi")
