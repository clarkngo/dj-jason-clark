#!/usr/bin/env python3
"""Read-only: fetch the live tracks of every YouTube Music playlist on the site
into data/audit/live.json (for the title-fit audit)."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ytmusic_playlist import signed_in_client  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
yt = signed_in_client()
pls = json.load(open(os.path.join(ROOT, "site/assets/playlists.json")))
out = {}
for p in pls:
    pid = p["youtube"].split("list=")[1]
    pl = yt.get_playlist(pid, limit=None)
    out[p["name"]] = {"id": pid, "privacy": pl.get("privacy"), "tracks": [
        {"videoId": t.get("videoId"), "setVideoId": t.get("setVideoId"), "title": t.get("title"),
         "artists": [a["name"] for a in (t.get("artists") or [])],
         "album": (t.get("album") or {}).get("name"), "albumId": (t.get("album") or {}).get("id"),
         "dur": t.get("duration_seconds"), "available": t.get("isAvailable"),
         "explicit": t.get("isExplicit"), "type": t.get("videoType")}
        for t in pl["tracks"]]}
    print(f'{len(out[p["name"]]["tracks"]):4d}  {p["name"]}', flush=True)
    time.sleep(0.5)
json.dump(out, open(os.path.join(ROOT, "data/audit/live.json"), "w"), indent=1)
