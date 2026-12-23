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
    "longcat": "victor/LongCat-Video-Avatar-1.6",
}


def client(key):
    try:
        return Client(SPACES[key], hf_token=TOK, verbose=False)
    except Exception as e:
        print(f"[{key}] with token failed: {e!r:.200}; trying anonymous", flush=True)
        return Client(SPACES[key], verbose=False)


def probe(_):
    for k, s in SPACES.items():
        print(f"\n===== {k}: {s}", flush=True)
        try:
            c = client(k)
            info = c.view_api(return_format="dict", print_info=False)
            for name, ep in (info.get("named_endpoints") or {}).items():
                ps = [(p.get("parameter_name") or p.get("label"), p.get("python_type", {}).get("type"),
                       p.get("parameter_default")) for p in ep.get("parameters", [])]
                print(" ", name, json.dumps(ps)[:900], flush=True)
        except Exception as e:
            print("  ERROR", repr(e)[:300], flush=True)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    {"probe": probe}[sys.argv[1]](sys.argv[2:] if len(sys.argv) > 2 else [])
