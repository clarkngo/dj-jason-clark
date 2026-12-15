#!/usr/bin/env python3
"""Export a Serato library ("database V2" + Subcrates/*.crate) to CSV/JSON.

Usage:  python3 scripts/serato_export.py [SERATO_DIR] [OUT_DIR]
        defaults: SERATO_DIR=. (folder holding "database V2" and Subcrates/)
                  OUT_DIR=data

Serato files are a stream of records: 4-byte ASCII tag, 4-byte big-endian
length, payload. Tags starting with 'o' are nested records, 't'/'p' are
UTF-16BE strings, 'u' uint32, 's' uint16, 'b' a single byte.
"""
import csv
import json
import os
import re
import struct
import sys
import unicodedata

FIELDS = {
    "pfil": "path", "tsng": "title", "tart": "artist", "talb": "album",
    "tgen": "genre", "tbpm": "bpm", "tkey": "key", "tlen": "length",
    "tyr": "year", "tcom": "comment", "tlbl": "label", "tcmp": "composer",
    "tgrp": "grouping", "ttyp": "filetype", "tadd": "added",
}
COLUMNS = ["title", "artist", "album", "genre", "bpm", "key", "length",
           "year", "label", "composer", "grouping", "comment", "filetype",
           "added", "missing", "path"]


def records(buf):
    i = 0
    while i + 8 <= len(buf):
        tag = buf[i:i + 4].decode("latin-1")
        (n,) = struct.unpack(">I", buf[i + 4:i + 8])
        yield tag, buf[i + 8:i + 8 + n]
        i += 8 + n


def text(b):
    return b.decode("utf-16-be", errors="replace").rstrip("\x00").strip()


def norm_path(p):
    # Serato paths have no leading slash; normalise unicode for matching.
    return unicodedata.normalize("NFC", p.lstrip("/"))


def parse_track(payload):
    t = {}
    for tag, val in records(payload):
        if tag in FIELDS:
            t[FIELDS[tag]] = text(val)
        elif tag == "bmis":
            t["missing"] = bool(val and val[0])
    return t


def load_database(path):
    with open(path, "rb") as f:
        buf = f.read()
    tracks = {}
    for tag, payload in records(buf):
        if tag == "otrk":
            t = parse_track(payload)
            if t.get("path"):
                tracks[norm_path(t["path"])] = t
    return tracks


def load_crate(path):
    with open(path, "rb") as f:
        buf = f.read()
    out = []
    for tag, payload in records(buf):
        if tag == "otrk":
            for t2, v2 in records(payload):
                if t2 == "ptrk":
                    out.append(norm_path(text(v2)))
    return out


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "crate"


def row(t):
    return {c: t.get(c, "") for c in COLUMNS}


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "."
    out = sys.argv[2] if len(sys.argv) > 2 else "data"
    os.makedirs(os.path.join(out, "crates"), exist_ok=True)

    tracks = load_database(os.path.join(src, "database V2"))
    with open(os.path.join(out, "tracks.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, COLUMNS)
        w.writeheader()
        for t in tracks.values():
            w.writerow(row(t))

    crates, unmatched = [], 0
    sub = os.path.join(src, "Subcrates")
    for name in sorted(os.listdir(sub)):
        if not name.endswith(".crate"):
            continue
        crate_name = name[:-6].replace("%%", " / ")
        paths = load_crate(os.path.join(sub, name))
        items = []
        for p in paths:
            t = tracks.get(p)
            if t is None:
                unmatched += 1
                t = {"path": p, "title": os.path.splitext(os.path.basename(p))[0]}
            items.append(t)
        fname = slug(crate_name) + ".csv"
        with open(os.path.join(out, "crates", fname), "w", newline="") as f:
            w = csv.DictWriter(f, COLUMNS)
            w.writeheader()
            for t in items:
                w.writerow(row(t))
        crates.append({
            "name": crate_name, "file": "crates/" + fname, "count": len(items),
            "tracks": [{k: t.get(k, "") for k in
                        ("title", "artist", "bpm", "key", "genre", "year")}
                       for t in items],
        })

    with open(os.path.join(out, "crates.json"), "w") as f:
        json.dump(crates, f, ensure_ascii=False, indent=1)

    print(f"tracks in database: {len(tracks)}")
    print(f"crates: {len(crates)}  (non-empty: {sum(1 for c in crates if c['count'])})")
    print(f"crate entries: {sum(c['count'] for c in crates)}  not in database: {unmatched}")


if __name__ == "__main__":
    main()
