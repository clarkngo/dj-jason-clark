#!/usr/bin/env python3
"""Turn Serato crates (exported by serato_export.py) into YouTube Music playlists.

  .venv/bin/python scripts/ytmusic_playlist.py --match "Pop" --exclude "july 9" --dry-run
  .venv/bin/python scripts/ytmusic_playlist.py --match "Pop" --exclude "july 9"

Same crate selection and title cleanup as spotify_playlist.py. Dry runs need no
sign-in at all; creating playlists needs the OAuth setup in scripts/YTMUSIC.md.
Reports go to data/ytmusic/, searches are cached in data/ytmusic/cache.json.
"""
import argparse
import csv
import json
import os
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(__file__))
from spotify_playlist import (clean_title, primary_artist, score, slug,  # noqa: E402
                              load_crates, summary, publish_to_site)
from ytmusicapi import YTMusic  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "data", "ytmusic")
CACHE_FILE = os.path.join(OUT, "cache.json")
TOKEN_FILE = os.path.join(OUT, "oauth.json")
BROWSER_FILE = os.path.join(OUT, "browser.json")
MIN_GAP = float(os.environ.get("YTM_MIN_GAP", "0.5"))
_last = [0.0]


def load_cache():
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE) as f:
            return json.load(f)
    return {}


def save_cache(cache):
    for k, v in load_cache().items():
        cache.setdefault(k, v)
    tmp = CACHE_FILE + ".%d.tmp" % os.getpid()
    with open(tmp, "w") as f:
        json.dump(cache, f)
    os.replace(tmp, CACHE_FILE)


def search(yt, cache, q):
    if q in cache:
        return cache[q]
    for attempt in range(4):
        gap = MIN_GAP - (time.time() - _last[0])
        if gap > 0:
            time.sleep(gap)
        _last[0] = time.time()
        try:
            res = yt.search(q, filter="songs", limit=10)
            break
        except Exception as e:  # network hiccups / temporary throttling
            wait = 15 * (attempt + 1)
            print(f"  search error ({e.__class__.__name__}), retrying in {wait}s", file=sys.stderr)
            time.sleep(wait)
    else:
        raise RuntimeError("YouTube Music search keeps failing; re-run later (progress is cached).")
    items = [{"id": r["videoId"], "name": r.get("title", ""),
              "artists": [{"name": a["name"]} for a in (r.get("artists") or []) if a.get("name")],
              "url": "https://music.youtube.com/watch?v=" + r["videoId"]}
             for r in res if r.get("videoId")]
    cache[q] = items
    return items


def match(yt, cache, track):
    title, remix = clean_title(track.get("title", ""))
    artist = primary_artist(track.get("artist", ""))
    if not title:
        return None, "no_title", title, artist
    queries = []
    if remix:
        queries.append(("remix", f"{artist} {title} {remix}".strip()))
    queries.append(("loose", f"{artist} {title}".strip()))
    if artist:
        queries.append(("swapped", f"{title} {artist}"))
    best = None
    for kind, q in queries:
        want_t, want_a = (artist, title) if kind == "swapped" else (title, artist)
        for cand in search(yt, cache, q):
            if not cand["artists"]:
                continue
            s, ts, ar = score(cand, want_t, want_a, remix if kind == "remix" else "")
            if ts < 0.75 or (artist and ar < 0.6):
                continue
            if best is None or s > best[0]:
                best = (s, kind, cand)
        if best and best[0] >= 0.85:
            break
    if not best:
        return None, "not_found", title, artist
    s, kind, cand = best
    status = "matched"
    if remix and remix.lower().split()[0] not in cand["name"].lower():
        status = "original_instead_of_remix"
    if not artist:
        # No artist in Serato: keep the match only if a YouTube artist's name is written in
        # the Serato title itself (e.g. "【東方EDM】 EVIL CRUSH 「Alstroemeria Records」").
        raw = _loose(track.get("title", ""))
        named = any(len(_loose(a["name"])) >= 3 and _loose(a["name"]) in raw for a in cand["artists"])
        status = "matched_artist_in_title" if named else "uncertain_skipped"
    return cand, status, title, artist


def _loose(s):
    """Lowercase letters/digits only, any script (keeps Japanese, drops brackets and spaces)."""
    s = unicodedata.normalize("NFKC", s or "").lower()
    return "".join(ch for ch in s if ch.isalnum())


def process(yt, cache, crate):
    seen, ids, rows = set(), [], []
    total = len(crate["tracks"])
    for i, t in enumerate(crate["tracks"], 1):
        cand, status, title, artist = match(yt, cache, t)
        if status == "uncertain_skipped":
            pass  # listed in the report, not added to the playlist
        elif cand and cand["id"] in seen:
            status = "duplicate"
        elif cand:
            seen.add(cand["id"])
            ids.append(cand["id"])
        rows.append({
            "status": status, "serato_artist": t.get("artist", ""),
            "serato_title": t.get("title", ""), "searched_artist": artist,
            "searched_title": title,
            "yt_artist": ", ".join(a["name"] for a in cand["artists"]) if cand else "",
            "yt_title": cand["name"] if cand else "",
            "yt_url": cand["url"] if cand else "",
        })
        if i % 25 == 0 or i == total:
            print(f"  {i}/{total}  added {len(ids)}", end="\r", file=sys.stderr)
            save_cache(cache)
    print(file=sys.stderr)
    return ids, rows


COVER_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site", "assets", "covers")


def playlist_cover(yt, pid, name):
    """Save one of your playlists' cover (YouTube builds it from the first songs) into the
    site and return its site-relative path. Saved locally because Google rate-limits
    pages that load many of its images at once."""
    import requests
    try:
        url = next(p["thumbnails"][-1]["url"] for p in yt.get_library_playlists(limit=None)
                   if p.get("playlistId") == pid and p.get("thumbnails"))
        url = url.split("=")[0] + "=s400"  # 400px is plenty for the cards
        r = requests.get(url, timeout=30)
        r.raise_for_status()
    except Exception:
        return None
    os.makedirs(COVER_DIR, exist_ok=True)
    fname = f"{slug(name)}.jpg"
    with open(os.path.join(COVER_DIR, fname), "wb") as f:
        f.write(r.content)
    return f"assets/covers/{fname}"


def signed_in_client():
    # Browser sign-in (copied request headers) is preferred: YouTube Music rejects
    # OAuth tokens from personal Google Cloud apps with "HTTP 400 invalid argument".
    if os.path.exists(BROWSER_FILE):
        return YTMusic(BROWSER_FILE)
    cid, secret = os.environ.get("YTM_CLIENT_ID"), os.environ.get("YTM_CLIENT_SECRET")
    if not (cid and secret and os.path.exists(TOKEN_FILE)):
        sys.exit("Creating playlists needs sign-in. Follow scripts/YTMUSIC.md "
                 "(create data/ytmusic/browser.json).")
    from ytmusicapi import OAuthCredentials
    return YTMusic(TOKEN_FILE, oauth_credentials=OAuthCredentials(client_id=cid, client_secret=secret))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("crates", nargs="*")
    ap.add_argument("--match", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--name", help="combine all selected crates into ONE playlist")
    ap.add_argument("--prefix", default="DJ Jason Clark – ")
    ap.add_argument("--privacy", choices=["PRIVATE", "UNLISTED", "PUBLIC"], default="PRIVATE")
    ap.add_argument("--group", help="site group for these playlists, e.g. EDM")
    args = ap.parse_args()

    crates = load_crates()
    chosen = list(args.crates)
    for m in args.match:
        chosen += [n for n in crates if m.lower() in n.lower() and n not in chosen]
    chosen = [n for n in chosen if not any(x.lower() in n.lower() for x in args.exclude)]
    if not chosen or any(n not in crates for n in chosen):
        sys.exit("Pick crates by exact name or --match TEXT (see: spotify_playlist.py --list).")

    os.makedirs(OUT, exist_ok=True)
    writer = None if args.dry_run else signed_in_client()
    yt = YTMusic()  # anonymous client for searching
    cache = load_cache()

    groups = [(args.name, [crates[n] for n in chosen])] if args.name else \
             [(args.prefix + n.split(" / ")[-1], [crates[n]]) for n in chosen]
    for pl_name, cs in groups:
        print(f"\n== {pl_name}  ({sum(c['count'] for c in cs)} tracks from {len(cs)} crate(s))")
        ids, rows = [], []
        for c in cs:
            i, r = process(yt, cache, c)
            ids += [x for x in i if x not in ids]
            rows += r
        save_cache(cache)
        report = os.path.join(OUT, slug(pl_name) + "-report.csv")
        with open(report, "w", newline="") as f:
            w = csv.DictWriter(f, list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        print(f"  {summary(rows)}\n  report: {os.path.relpath(report)}")
        if args.dry_run:
            print(f"  dry run: would add {len(ids)} tracks")
            continue
        if not ids:
            continue
        desc = f"From Serato crate(s): {', '.join(c['name'] for c in cs)}"
        pid = writer.create_playlist(pl_name[:150], desc[:5000], privacy_status=args.privacy)
        for k in range(0, len(ids), 100):
            writer.add_playlist_items(pid, ids[k:k + 100])
            time.sleep(1)
        url = f"https://music.youtube.com/playlist?list={pid}"
        print(f"  created: {url}  ({len(ids)} tracks)")
        if args.privacy != "PRIVATE":
            publish_to_site(pl_name, "youtube", url, len(ids), cover=playlist_cover(writer, pid, pl_name),
                            group=args.group)


if __name__ == "__main__":
    main()
