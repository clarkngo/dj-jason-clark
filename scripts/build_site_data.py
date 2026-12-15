#!/usr/bin/env python3
"""Build site/assets/library.json from data/crates.json (made by serato_export.py).

Publishes only cleaned artist/title, BPM, key, genre and year. No file paths.
Crates listed in site/hidden-crates.txt (one name or prefix per line) are left out.

  python3 scripts/build_site_data.py
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from spotify_playlist import clean_title  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
SRC = os.path.join(ROOT, "data", "crates.json")
OUT = os.path.join(ROOT, "site", "assets", "library.json")
HIDDEN = os.path.join(ROOT, "site", "hidden-crates.txt")

JUNK_GENRE = re.compile(r"www\.|\.com|^other$|^unknown$|^\d+$", re.I)


def bpm(v):
    try:
        b = float(v)
    except (TypeError, ValueError):
        return None
    return round(b) if 50 <= b <= 220 else None


def year(v):
    m = re.search(r"(19[5-9]\d|20[0-3]\d)", v or "")
    return int(m.group(1)) if m else None


def main():
    hidden = []
    if os.path.exists(HIDDEN):
        with open(HIDDEN) as f:
            hidden = [l.strip().lower() for l in f if l.strip() and not l.startswith("#")]
    with open(SRC) as f:
        crates = json.load(f)

    index, tracks, out_crates = {}, [], []
    for c in crates:
        if any(c["name"].lower().startswith(h) for h in hidden) or not c["count"]:
            continue
        ids = []
        for t in c["tracks"]:
            title, remix = clean_title(t.get("title", ""))
            if not title:
                continue
            if remix:
                title = f"{title} ({remix})"
            artist = (t.get("artist") or "").strip()
            if artist.lower() == "artist":
                artist = ""
            key = (artist.lower(), title.lower())
            if key not in index:
                g = (t.get("genre") or "").strip()
                index[key] = len(tracks)
                tracks.append([artist, title, bpm(t.get("bpm")), (t.get("key") or "").strip(),
                               "" if JUNK_GENRE.search(g) else g, year(t.get("year"))])
            i = index[key]
            if i not in ids:
                ids.append(i)
        out_crates.append({"name": c["name"], "ids": ids})

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump({"fields": ["artist", "title", "bpm", "key", "genre", "year"],
                   "tracks": tracks, "crates": out_crates}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(tracks)} unique tracks, {len(out_crates)} crates -> {os.path.relpath(OUT)} "
          f"({os.path.getsize(OUT) // 1024} KB)")


if __name__ == "__main__":
    main()
