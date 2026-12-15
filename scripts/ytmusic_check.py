#!/usr/bin/env python3
"""Read-only check that the YouTube Music sign-in works. Creates nothing.

Uses data/ytmusic/browser.json (browser sign-in) if present, else the OAuth
sign-in with YTM_CLIENT_ID / YTM_CLIENT_SECRET set.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ytmusic_playlist import BROWSER_FILE, signed_in_client  # noqa: E402

which = "browser" if os.path.exists(BROWSER_FILE) else "OAuth"
try:
    yt = signed_in_client()
    try:
        name = yt.get_account_info().get("accountName")
    except Exception:
        name = None  # no account header: YouTube sees this sign-in as signed out
    pls = yt.get_library_playlists(limit=25) if name else []
except Exception as e:
    sys.exit(f"YouTube Music refused the {which} sign-in: {e}\nCopy fresh headers (scripts/YTMUSIC.md step 2).")
if not name:
    sys.exit(f"The {which} sign-in has expired (YouTube treats it as signed out).\n"
             "Copy fresh headers (scripts/YTMUSIC.md step 2).")
print(f"OK: signed in to YouTube Music as {name} ({len(pls)} library playlists readable).")
