#!/usr/bin/env python3
"""The two checks of 31 Dec 2026 (a finished thought, only Kevin talking) still work and are still switched on.
    python3 factory/test_checks.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "pipeline"))
import kt_ending as E, kt_kevin as V  # noqa: E402
rd = lambda *p: open(os.path.join(HERE, *p)).read()
bad = []


def is_(what, ok):
    print(("ok   " if ok else "FAIL ") + what); ok or bad.append(what)


is_("a full stop inside a running sentence is not an ending", bool(E.unfinished("happens to you.", "whatever external situations", .1)))
is_("a finished sentence with a pause stands", E.unfinished("it affects you.", "Now let me tell you", .5) == "")
is_("no pause = he has not stopped", bool(E.unfinished("it affects you.", "Now let me tell you", .1)))
_w = E.unfinished("like the Earth herself.", "We need to follow", .04)
is_("a whole sentence said fast stands when both listeners hear it end", E.fast_talk(_w, "herself.", True) and not E.fast_talk(_w, "herself.", False))
is_("so does one the planner chose, heard by one listener", E.fast_talk(_w, "herself", True, True))
is_("a sentence that goes on never gets that pass", not E.fast_talk(E.unfinished("happens to you.", "whatever external", .04), "you.", True, True)
    and not E.fast_talk(E.unfinished("secrets of how to use", "the mind", .04), "use", False, True))
is_("Kevin all through passes", V.judge([.7] * 30)[0])
is_("a guest opening is refused", not V.judge([.1, .1] + [.7] * 28)[0])
is_("a guest talking 10 s is refused", not V.judge([.7] * 60 + [.1] * 7 + [.7] * 20)[0])
old = [.45, .6, .55, .47, .62, .44, .58, .6, .49, .46]
is_("his old shows are measured on their own line", V.judge(old, V.IS_HIM_OLD)[0] and not V.judge(old)[0])
is_("a guest in an old show is still refused", not V.judge([.3] * 30, V.IS_HIM_OLD)[0])
jet = [.45, .62, .66, .49, .54, .61, .48, .58, .44, .56, .46, .6, .45, .49, .57]
V.voice_line, V.on_camera = (lambda f: jet), (lambda f: True)
is_("Kevin in a noisy room passes when his face is on screen", V.check("x")[0])
V.on_camera = lambda f: False
is_("the same voice without his face does not", not V.check("x")[0])
V.voice_line, V.on_camera = (lambda f: [.3] * 30), (lambda f: True)
is_("a guest talking over his face is still refused", not V.check("x")[0])
is_("both are switched on in the build", "kt_ending.settle(" in rd("run_plans.py") and "kt_kevin.check(" in rd("build_shard.py")
    and "kevin_share(mp4)" in rd("pipeline", "kt_batch_build.py"))
is_("their files are here and installed", all(os.path.exists(os.path.join(HERE, "assets", f)) for f in ("kevin_voice_ref.npy", "kevin_face_refs.npy"))
    and all(f in rd("setup.sh") for f in ("kevin_voice_ref.npy", "kevin_spk.onnx", "kevin_face_refs.npy", "sface.onnx")))
print("ALL OK" if not bad else f"{len(bad)} FAILED"); sys.exit(1 if bad else 0)
