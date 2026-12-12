#!/usr/bin/env python3
"""The Mac's drops -> "sources" (2 Dec 2026). Runs first in the factory's stock job.

factory/yt_drop.py (on the Mac) puts Kevin's own YouTube videos into the release "inbox",
encrypted with MAC_DROP_KEY. Here each one is decrypted, re-encrypted with FACTORY_KEY exactly as
rumble_stock.py does (parts over 1.9 GB), uploaded to "sources" and written into
sources_index.json as "stocked" - so transcription, the planners' spare list and the second pass
treat it like any Rumble episode. The inbox copy is deleted once the source is in.
"""
import json, os, subprocess, sys

TAG, INBOX = "sources", "inbox"
REPO = os.environ.get("GITHUB_REPOSITORY", "kamaycampos/kt-machine")
PART = 1900 * 1024 * 1024
TMP = "/tmp/inbox"


def sh(*a, **k):
    return subprocess.run(list(a), capture_output=True, text=True, **k)


def main():
    if not os.environ.get("MAC_DROP_KEY") or not os.environ.get("FACTORY_KEY"):
        print("inbox: MAC_DROP_KEY / FACTORY_KEY not set - nothing imported")
        return
    r = sh("gh", "release", "view", INBOX, "-R", REPO, "--json", "assets", "-q", ".assets[].name")
    if r.returncode:
        print("inbox: no inbox release - nothing to import")
        return
    names = r.stdout.split()
    metas = [n for n in names if n.endswith(".json")]
    if not metas:
        print("inbox: empty")
        return
    os.makedirs(TMP, exist_ok=True)
    sh("gh", "release", "download", TAG, "-R", REPO, "-p", "sources_index.json", "-D", TMP, "--clobber")
    idx = json.load(open(os.path.join(TMP, "sources_index.json")))
    done = 0
    for mname in metas:
        sh("gh", "release", "download", INBOX, "-R", REPO, "-p", mname, "-D", TMP, "--clobber")
        m = json.load(open(os.path.join(TMP, mname)))
        vid = m["vid"]
        if vid in idx and idx[vid].get("status") == "stocked":
            print(f"inbox: {vid} already stocked - dropping the inbox copy")
        else:
            if any(sh("gh", "release", "download", INBOX, "-R", REPO, "-p", p, "-D", TMP, "--clobber").returncode
                   for p in m["parts"]):
                print(f"inbox: {vid} a part is missing - kept in the inbox, next run tries again")
                continue
            if True:
                mp4 = os.path.join(TMP, f"{vid}.mp4")
                parts = " ".join(f'"{os.path.join(TMP, p)}"' for p in m["parts"])
                dec = subprocess.run(f"cat {parts} | openssl enc -d -aes-256-cbc -pbkdf2 -pass env:MAC_DROP_KEY -out \"{mp4}\"",
                                     shell=True, capture_output=True, text=True)
                for p in m["parts"]:
                    os.remove(os.path.join(TMP, p))
                if dec.returncode or not os.path.exists(mp4):
                    print(f"inbox: {vid} could not be decrypted ({dec.stderr[-120:]})")
                    continue
                enc = os.path.join(TMP, f"{vid}.mp4.enc")
                if os.path.getsize(mp4) < PART - 1024 * 1024:
                    sh("openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-pass", "env:FACTORY_KEY", "-in", mp4, "-out", enc)
                    files = [enc]
                else:
                    subprocess.run(f'openssl enc -aes-256-cbc -pbkdf2 -salt -pass env:FACTORY_KEY -in "{mp4}" '
                                   f'| split -b {PART} -d -a 2 - "{enc}.part"', shell=True, check=True)
                    files = sorted(os.path.join(TMP, f) for f in os.listdir(TMP) if f.startswith(f"{vid}.mp4.enc.part"))
                os.remove(mp4)
                bad = False
                for f in files:
                    u = sh("gh", "release", "upload", TAG, f, "--clobber", "-R", REPO)
                    os.remove(f)
                    bad = bad or bool(u.returncode)
                if bad:
                    print(f"inbox: {vid} upload to sources failed - kept in the inbox")
                    continue
                # Re-read the index right before writing (12 Dec 2026): the Mac's source sync writes it too, and an old
                # copy uploaded over a newer one wipes records (14 stocked episodes lost theirs).
                sh("gh", "release", "download", TAG, "-R", REPO, "-p", "sources_index.json", "-D", TMP, "--clobber")
                idx = json.load(open(os.path.join(TMP, "sources_index.json")))
                idx[vid] = {"title": m["title"], "youtube": m["youtube"], "duration": m["duration"],
                            "height": m["height"], "status": "stocked", "from": "youtube (Mac drop)"}
                json.dump(idx, open(os.path.join(TMP, "sources_index.json"), "w"), indent=1)
                sh("gh", "release", "upload", TAG, os.path.join(TMP, "sources_index.json"), "--clobber", "-R", REPO)
                done += 1
                print(f"inbox: STOCKED {vid} {m['height']}p {m['duration'] // 60} min  {m['title'][:60]}")
        for n in m["parts"] + [mname]:
            sh("gh", "release", "delete-asset", INBOX, n, "-y", "-R", REPO)
    print(f"inbox: {done} new episode(s) stocked")


if __name__ == "__main__":
    main()
