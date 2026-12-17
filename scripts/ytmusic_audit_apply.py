#!/usr/bin/env python3
"""Apply data/audit/ops_all.json (title-fit audit) to the live YouTube Music playlists.

Each op: {pl, op: rm|add, videoId, label}. Removes one instance per rm op, adds
videos not already present, then updates track counts in site/assets/playlists.json.
  .venv/bin/python scripts/ytmusic_audit_apply.py --dry-run
"""
import argparse, collections, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ytmusic_playlist import signed_in_client  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SITE = os.path.join(ROOT, "site/assets/playlists.json")
ap = argparse.ArgumentParser()
ap.add_argument("--dry-run", action="store_true")
args = ap.parse_args()

ops = json.load(open(os.path.join(ROOT, "data/audit/ops_all.json")))
site = json.load(open(SITE))
yt = signed_in_client()
log = open(os.path.join(ROOT, "data/audit/apply.log"), "a")
for p in site:
    name = p["name"]
    mine = [o for o in ops if o["pl"] == name]
    if not mine:
        continue
    pid = p["youtube"].split("list=")[1]
    tracks = yt.get_playlist(pid, limit=None)["tracks"]
    want_rm = collections.Counter(o["videoId"] for o in mine if o["op"] == "rm")
    rm, keep = [], []
    for t in tracks:
        if want_rm[t["videoId"]] > 0 and t.get("setVideoId"):
            want_rm[t["videoId"]] -= 1
            rm.append(t)
        else:
            keep.append(t["videoId"])
    adds = []
    for o in mine:
        if o["op"] == "add" and o["videoId"] not in keep and o["videoId"] not in adds:
            adds.append(o["videoId"])
    missing = +want_rm
    print(f"{name}: {len(tracks)} -> {len(keep) + len(adds)} (-{len(rm)} +{len(adds)})"
          + (f"  [not found to remove: {sum(missing.values())}]" if missing else ""), flush=True)
    if args.dry_run:
        continue
    if rm:
        for i in range(0, len(rm), 50):
            yt.remove_playlist_items(pid, [{"videoId": t["videoId"], "setVideoId": t["setVideoId"]} for t in rm[i:i + 50]])
            time.sleep(1)
    if adds:
        for i in range(0, len(adds), 50):
            yt.add_playlist_items(pid, adds[i:i + 50], duplicates=False)
            time.sleep(1)
    n = len(yt.get_playlist(pid, limit=None)["tracks"])
    p["tracks"] = n
    log.write(json.dumps(dict(pl=name, removed=[t["videoId"] for t in rm], added=adds, now=n)) + "\n")
    log.flush()
    time.sleep(1)
if not args.dry_run:
    json.dump(site, open(SITE, "w"), indent=1, ensure_ascii=False)
