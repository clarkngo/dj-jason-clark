#!/usr/bin/env python3
"""Curate themed YouTube Music playlists from how the Serato library is actually used.

Instead of dumping one crate per playlist, each song gets a score from real DJ use:
  * how many recorded mixtape sets it was in (All Mixtapes / <year> / <set>)   x3
  * how many wedding crates it was in (Wedding / ...)                          x2
  * how many of your own crates it is in (not downloaded packs or tools)       x1
Each themed playlist picks its top songs by that score, then orders them like a DJ set:
a BPM build to a peak and a short cool-down, with neighbouring keys kept compatible
(Camelot wheel). Songs are matched to the original version on YouTube Music.

  .venv/bin/python scripts/curate_playlists.py              # draft: writes data/curated/
  .venv/bin/python scripts/curate_playlists.py --publish    # create public playlists + add to site
"""
import argparse
import collections
import csv
import html
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spotify_playlist import clean_title, primary_artist, norm, score, slug, publish_to_site  # noqa: E402
import ytmusic_playlist as ytp  # noqa: E402
from ytmusicapi import YTMusic  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "curated")
CLEAN_CACHE = os.path.join(ROOT, "data", "ytmusic", "clean_cache.json")
PREFIX = "DJ Jason Clark – "

SKIP_CRATES = ("Music Packs", "All Mixtapes", "All Instrumental", "All Acapellas", "effects",
               "BPM Student", "Non-EDM / BPM", "Recorded", "Instrumental", "DJ Jason Clark Stinger")
TOOL_WORDS = re.compile(r"\b(acapella|a cappella|instrumental|transition|stinger|drop|intro tool|"
                        r"dj tool|loop|sample|effects?|countdown|skit)\b", re.I)

# ---------------------------------------------------------------- playlist themes
def under(*prefixes):
    return lambda crates: any(c.startswith(p) for c in crates for p in prefixes)


THEMES = [
    # (title, description, size, clean_only, filter(song) -> bool, bpm window or None)
    dict(name="Signature Set", size=50, clean=False,
         desc="The songs I've played most across my recorded sets, 2015–2021, sequenced like a night out.",
         keep=lambda s: s["mixtapes"] >= 4),
    dict(name="Wedding Dance Floor", size=60, clean=True,
         desc="Crowd-pleasers from the weddings I've played: everyone from the flower girl to the grandparents.",
         keep=lambda s: any(re.search(r"Wedding / .*(Dance|party|Afterparty|high energy|Request)$", c)
                            for c in s["crates"]) and (s["bpm"] or 0) >= 95),
    dict(name="Dinner & Cocktail Hour", size=40, clean=True,
         desc="Easy, warm and familiar: background for dinner, drinks and first conversations.",
         keep=lambda s: (any(re.search(r"(slow it|chill mood|Mood|uplifting love)$", c) for c in s["crates"])
                         or under("Valentines", "SLOW BEATS / Chill")(s["crates"]))
         and 0 < fold(s["bpm"]) <= 112
         and not re.search(r"hip.?hop|trap|rap|twerk", s["genre"], re.I)),
    dict(name="Peak Hour", size=50, clean=False,
         desc="Big-room, electro and festival house at 124–132 BPM, for when the night is at full tilt.",
         keep=lambda s: 123.5 <= (s["bpm"] or 0) <= 132.5 and
         (under("FAST BEATS", "Music Packs / Remixes EDM", "Game EDM")(s["all_crates"]) or s["mixtapes"] >= 2)
         and not re.search(r"hip.?hop|r&b|rnb|trap|opm", s["genre"], re.I)),
    dict(name="Throwback Party", size=60, clean=False,
         desc="80s, 90s and 2000s hits that still fill a dance floor.",
         keep=lambda s: under("80s", "90s", "00s", "70s", "--s / Oldies")(s["crates"])
         and not under("00s / 00s Hip Hop", "00s / 00s RnB", "90s / 90s Hip Hop", "90s / 90s RnB",
                       "80s / 80s Hip Hop", "00s / 00s Movie")(s["crates"])),
    dict(name="Hip Hop & R&B", size=60, clean=False,
         desc="Hip hop and R&B from the 90s to now, the slower, heavier side of my sets.",
         keep=lambda s: under("SLOW BEATS / Hip hop RnB", "00s / 00s Hip Hop", "00s / 00s RnB",
                              "10s / 10s Hip Hop", "10s / 10s RnB", "90s / 90s Hip Hop", "90s / 90s RnB",
                              "SLOW BEATS / Trap")(s["crates"])),
    dict(name="Moombah, Latin & Dancehall", size=40, clean=False,
         desc="Moombahton, reggaeton, Latin pop and dancehall: 95–110 BPM with a bounce.",
         keep=lambda s: under("SLOW BEATS / Moombahton", "SLOW BEATS / Dancehall", "10s / 10s Dancehall",
                              "10s / 10s Latin Pop", "SLOW BEATS / Reggae")(s["crates"])
         or re.search(r"moombah|reggaeton|dancehall|latin", s["genre"], re.I)),
    dict(name="OPM Favorites", size=40, clean=False,
         desc="Original Pilipino Music: the OPM I play for Filipino crowds, from the 80s to now.",
         keep=lambda s: under("Non-EDM / OPM", "10s / 10s OPM", "80s / 80s OPM")(s["crates"])),
    dict(name="Deep, Disco & Tropical", size=40, clean=False,
         desc="Deep house, nu disco and tropical house: warm-up and sunset energy.",
         keep=lambda s: under("FAST BEATS / Deep House", "FAST BEATS / Nu Disco", "FAST BEATS / Tropical House",
                              "FAST BEATS / Chill House", "FAST BEATS / Piano House")(s["crates"])),
    # EDM sets built from the FAST BEATS genre crates; unique=True: no song already used in another set
    dict(name="Mainstage: Electro & Progressive", size=50, clean=False, unique=True,
         desc="Electro, big room and progressive house: festival-mainstage anthems at 126–132 BPM.",
         keep=lambda s: under("FAST BEATS / Electro house", "FAST BEATS / Big Room House",
                              "FAST BEATS / Progressive house")(s["crates"]) and 125 <= fold(s["bpm"]) <= 133),
    dict(name="Future & Bass House", size=50, clean=False, unique=True,
         desc="Future house and bass house: bouncy, wobbly, 124–128 BPM club weapons.",
         keep=lambda s: under("FAST BEATS / Future House", "FAST BEATS / Bass House")(s["crates"])),
    dict(name="Warm-Up House", size=40, clean=False, unique=True,
         desc="House, piano house and deep house at 115–124 BPM: easing a room into the night.",
         keep=lambda s: under("FAST BEATS / House", "FAST BEATS / Piano House", "FAST BEATS / Deep House")(s["crates"])
         and 112 <= fold(s["bpm"]) <= 124.5),
    dict(name="Underground: Tech & Tribal", size=40, clean=False, unique=True,
         desc="Tech house and tribal house: drums, grooves and late-night pressure.",
         keep=lambda s: under("FAST BEATS / Tech House", "FAST BEATS / Tribal House", "FAST BEATS / UK Garage")(s["crates"])),
    dict(name="Bass Drop: Dubstep & Future Bass", size=40, clean=False, unique=True,
         desc="Dubstep, future bass and electronica: half-time drops and big, emotional synths.",
         keep=lambda s: under("FAST BEATS / Dubstep", "FAST BEATS / Electronica", "SLOW BEATS / Future bass")(s["crates"])),
]
MAX_PLAYLISTS_PER_SONG = 2

# ---------------------------------------------------------------- keys and ordering
NOTES = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6,
         "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
MAJOR_CAM = {0: 8, 7: 9, 2: 10, 9: 11, 4: 12, 11: 1, 6: 2, 1: 3, 8: 4, 3: 5, 10: 6, 5: 7}


def camelot(key):
    """'Am' -> (8, 'A'); 'Db' -> (3, 'B'); '8A' -> (8, 'A'); unknown -> None."""
    k = (key or "").strip()
    m = re.fullmatch(r"(\d{1,2})([ABab])", k)
    if m:
        return int(m.group(1)), m.group(2).upper()
    m = re.fullmatch(r"([A-G][#b]?)(m|min)?", k)
    if not m:
        return None
    pc = NOTES[m.group(1)]
    if m.group(2):
        return MAJOR_CAM[(pc + 3) % 12], "A"   # relative major shares the number
    return MAJOR_CAM[pc], "B"


def key_cost(a, b):
    ca, cb = camelot(a), camelot(b)
    if not ca or not cb:
        return 1.0
    d = min((ca[0] - cb[0]) % 12, (cb[0] - ca[0]) % 12)
    if d == 0:
        return 0.0
    if d == 1 and ca[1] == cb[1]:
        return 0.2
    return 0.5 + 0.25 * d


def fold(bpm):
    b = bpm or 0
    while b > 165:  # double-time readings (e.g. 190 for a 95 BPM song)
        b /= 2
    return b


def dj_order(songs):
    """Build up to a peak (about 3/4 through), then cool down; prefer harmonic neighbours."""
    rest = sorted(songs, key=lambda s: fold(s["bpm"]))
    cool = rest[-2::-4][: max(1, len(rest) // 5)] if len(rest) > 6 else []  # every 4th from the top
    ids = {id(s) for s in cool}
    build = [s for s in rest if id(s) not in ids]
    out = [build.pop(0)]
    while build:
        window = build[:4]
        nxt = min(window, key=lambda s: key_cost(out[-1]["key"], s["key"]) * 8 + (fold(s["bpm"]) - fold(out[-1]["bpm"])))
        build.remove(nxt)
        out.append(nxt)
    cool.sort(key=lambda s: -fold(s["bpm"]))
    return out + cool


# ---------------------------------------------------------------- library
def load_songs():
    crates = json.load(open(os.path.join(ROOT, "data", "crates.json")))
    songs = {}
    for c in crates:
        name = c["name"]
        is_mix = name.startswith("All Mixtapes /") and name.count("/") >= 2
        own = not name.startswith(SKIP_CRATES)
        wed = name.startswith("Wedding")
        for t in c["tracks"]:
            raw = t.get("title", "")
            if TOOL_WORDS.search(raw) or TOOL_WORDS.search(t.get("genre", "") or ""):
                continue
            base, remix = clean_title(raw)
            artist = primary_artist(t.get("artist", ""))
            if not base or not artist:
                continue
            k = (norm(artist), norm(base))
            if not k[0] or not k[1]:
                continue
            s = songs.setdefault(k, dict(title=base, artist=t.get("artist", "").strip(), primary=artist,
                                         bpm=None, key="", genre="", mixtapes=0, weddings=0,
                                         crates=set(), all_crates=set(), sets=set(), remixed=False))
            try:
                bpm = float(t.get("bpm") or 0)
            except ValueError:
                bpm = 0
            if bpm and not remix:  # the original's tempo beats a remix's
                s["bpm"] = bpm
            elif bpm and not s["bpm"]:
                s["bpm"] = bpm
            s["key"] = s["key"] or (t.get("key") or "")
            s["genre"] = s["genre"] or (t.get("genre") or "")
            s["all_crates"].add(name)
            if is_mix and name not in s["sets"]:
                s["sets"].add(name)
                s["mixtapes"] += 1
            if own:
                s["crates"].add(name)
            if wed:
                s["weddings"] += 1
    for s in songs.values():
        own_count = len({c for c in s["crates"] if not c.startswith("Wedding")})
        s["score"] = 3 * s["mixtapes"] + 2 * s["weddings"] + own_count
    return songs


# ---------------------------------------------------------------- YouTube matching
def load_json(path):
    return json.load(open(path)) if os.path.exists(path) else {}


def clean_match(yt, ccache, s):
    """Best non-explicit original on YouTube Music, or None."""
    q = f"{s['primary']} {s['title']}"
    if q not in ccache:
        gap = ytp.MIN_GAP - (time.time() - ytp._last[0])
        if gap > 0:
            time.sleep(gap)
        ytp._last[0] = time.time()
        res = yt.search(q, filter="songs", limit=10)
        ccache[q] = [{"id": r["videoId"], "name": r.get("title", ""), "explicit": bool(r.get("isExplicit")),
                      "artists": [{"name": a["name"]} for a in (r.get("artists") or []) if a.get("name")],
                      "url": "https://music.youtube.com/watch?v=" + r["videoId"]}
                     for r in res if r.get("videoId")]
    best = None
    for cand in ccache[q]:
        if cand["explicit"] or not cand["artists"]:
            continue
        sc, ts, ar = score(cand, s["title"], s["primary"], "")
        if ts >= 0.75 and ar >= 0.6 and (best is None or sc > best[0]):
            best = (sc, cand)
    return best[1] if best else None


def build(yt):
    songs = load_songs()
    cache = ytp.load_cache()
    ccache = load_json(CLEAN_CACHE)
    used = collections.Counter()
    plans = []
    for th in THEMES:
        pool = sorted((s for s in songs.values() if th["keep"](s)), key=lambda s: (-s["score"], -s["mixtapes"]))
        picked, seen_vid, rows = [], set(), []
        for s in pool:
            if len(picked) >= th["size"]:
                break
            k = (norm(s["primary"]), norm(s["title"]))
            if used[k] >= (1 if th.get("unique") else MAX_PLAYLISTS_PER_SONG):
                continue
            if th["clean"]:
                cand = clean_match(yt, ccache, s)
                status = "matched_clean" if cand else "no_clean_version"
            else:
                cand, status, _, _ = ytp.match(yt, cache, {"title": s["title"], "artist": s["artist"]})
                if status not in ("matched", "original_instead_of_remix", "matched_artist_in_title"):
                    cand = None
            if not cand or cand["id"] in seen_vid:
                rows.append((s, None, status if not cand else "duplicate"))
                continue
            seen_vid.add(cand["id"])
            s2 = dict(s, yt=cand)
            picked.append(s2)
            used[k] += 1
        ordered = dj_order(picked) if picked else []
        plans.append(dict(name=th["name"], desc=th["desc"], clean=th["clean"], pool=len(pool),
                          skipped=len(rows), tracks=ordered))
        print(f"{th['name']:28} pool {len(pool):5}  picked {len(ordered):3}  skipped {len(rows)}", file=sys.stderr)
        ytp.save_cache(cache)
        json.dump(ccache, open(CLEAN_CACHE, "w"))
    return plans


# ---------------------------------------------------------------- output
def write_drafts(plans):
    os.makedirs(OUT, exist_ok=True)
    slim = []
    for p in plans:
        with open(os.path.join(OUT, f"{slug(p['name'])}.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["#", "artist", "title", "bpm", "key", "played_in_sets", "weddings", "yt_artist", "yt_title", "yt_url"])
            for i, s in enumerate(p["tracks"], 1):
                w.writerow([i, s["artist"], s["title"], round(s["bpm"] or 0), s["key"], s["mixtapes"], s["weddings"],
                            ", ".join(a["name"] for a in s["yt"]["artists"]), s["yt"]["name"], s["yt"]["url"]])
        slim.append(dict(name=p["name"], desc=p["desc"], clean=p["clean"],
                         ids=[s["yt"]["id"] for s in p["tracks"]]))
    json.dump(slim, open(os.path.join(OUT, "plan.json"), "w"), indent=1)
    write_review(plans)


def write_review(plans):
    e = html.escape
    parts = ["<!DOCTYPE html><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
             "<title>Curated playlists: draft</title><style>"
             "body{font:15px/1.45 -apple-system,system-ui,sans-serif;background:#0b0b10;color:#ecebf3;margin:0;padding:24px;max-width:1100px}"
             "h1{font-size:1.6rem}h2{margin:36px 0 4px;font-size:1.25rem}p.d{color:#9a98ad;margin:0 0 6px}"
             ".m{color:#ff3d7f;font-size:.85rem;margin-bottom:8px}details{background:#13131b;border:1px solid #2a2a38;border-radius:12px;padding:10px 14px}"
             "summary{cursor:pointer;color:#33d6ff}table{border-collapse:collapse;width:100%;margin-top:8px;font-size:.88rem}"
             "td,th{padding:4px 8px;border-top:1px solid #2a2a38;text-align:left}th{color:#9a98ad;font-weight:600}"
             "td.n{text-align:right;font-variant-numeric:tabular-nums;color:#9a98ad}a{color:#ecebf3}"
             ".bar{display:inline-block;height:8px;background:linear-gradient(90deg,#33d6ff,#ff3d7f);border-radius:4px;vertical-align:middle}"
             "</style><h1>Curated playlists: draft for review</h1>"
             "<p class='d'>Nothing here is published yet. Songs are ranked by how often you actually played them "
             "(recorded sets ×3, weddings ×2, your own crates ×1) and ordered like a DJ set: build to a peak, then cool down, "
             "with compatible keys next to each other.</p>"]
    for p in plans:
        t = p["tracks"]
        mins = len(t) * 3.6
        parts.append(f"<h2>{e(p['name'])}</h2><p class='d'>{e(p['desc'])}</p>"
                     f"<div class='m'>{len(t)} songs · about {mins/60:.1f} h"
                     f"{' · clean versions only' if p['clean'] else ''} · chosen from {p['pool']:,} candidates</div>"
                     "<details><summary>Show the running order</summary><table><tr><th>#</th><th>Song</th><th>BPM</th>"
                     "<th>Key</th><th>Sets</th><th>Energy</th></tr>")
        for i, s in enumerate(t, 1):
            b = fold(s["bpm"])
            parts.append(f"<tr><td class='n'>{i}</td><td><a href='{e(s['yt']['url'])}' target='_blank'>"
                         f"{e(', '.join(a['name'] for a in s['yt']['artists']))} – {e(s['yt']['name'])}</a></td>"
                         f"<td class='n'>{round(s['bpm'] or 0)}</td><td>{e(s['key'])}</td><td class='n'>{s['mixtapes']}</td>"
                         f"<td><span class='bar' style='width:{max(4, (b - 60) * 0.9):.0f}px'></span></td></tr>")
        parts.append("</table></details>")
    open(os.path.join(OUT, "review.html"), "w").write("".join(parts))


def publish(plan_path, privacy):
    """Create new curated playlists; replace the songs of ones already on the site (same link)."""
    from spotify_playlist import SITE_PLAYLISTS
    writer = ytp.signed_in_client()
    for p in json.load(open(plan_path)):
        name = PREFIX + p["name"]
        site = json.load(open(SITE_PLAYLISTS))
        old = next((e for e in site if e["name"] == name and e.get("youtube")), None)
        if old:
            pid = old["youtube"].split("list=")[1]
            cur = writer.get_playlist(pid, limit=None)["tracks"]
            if [t["videoId"] for t in cur] == p["ids"]:
                print(f"unchanged {name}")
                continue
            if cur:
                writer.remove_playlist_items(pid, [{"videoId": t["videoId"], "setVideoId": t["setVideoId"]} for t in cur])
            writer.edit_playlist(pid, description=p["desc"][:5000])
            verb = "updated"
        else:
            pid = writer.create_playlist(name[:150], p["desc"][:5000], privacy_status=privacy)
            verb = "created"
        for k in range(0, len(p["ids"]), 100):
            writer.add_playlist_items(pid, p["ids"][k:k + 100], duplicates=True)
            time.sleep(1)
        url = f"https://music.youtube.com/playlist?list={pid}"
        print(f"{verb} {name}: {url} ({len(p['ids'])} songs)")
        if privacy != "PRIVATE":
            time.sleep(3)  # let YouTube rebuild the cover from the new first songs
            publish_to_site(name, "youtube", url, len(p["ids"]),
                            cover=ytp.playlist_cover(writer, pid, name), group="Curated", desc=p["desc"])
            site = json.load(open(SITE_PLAYLISTS))
            for e in site:
                if e["name"] == name:
                    e["tracks"] = len(p["ids"])  # exact count, also when a set shrank
            json.dump(site, open(SITE_PLAYLISTS, "w"), ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--publish", action="store_true", help="create the drafted playlists (data/curated/plan.json)")
    ap.add_argument("--privacy", default="PUBLIC", choices=["PRIVATE", "UNLISTED", "PUBLIC"])
    a = ap.parse_args()
    if a.publish:
        publish(os.path.join(OUT, "plan.json"), a.privacy)
        return
    plans = build(YTMusic())
    write_drafts(plans)
    print(f"Draft written: {os.path.relpath(os.path.join(OUT, 'review.html'), ROOT)}")


if __name__ == "__main__":
    main()
