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


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    {"probe": probe}[sys.argv[1]](sys.argv[2:] if len(sys.argv) > 2 else [])
