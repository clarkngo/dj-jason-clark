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
    pls = signed_in_client().get_library_playlists(limit=25)
except Exception as e:
    sys.exit(f"YouTube Music refused the {which} sign-in: {e}")
print(f"OK: YouTube Music {which} sign-in works ({len(pls)} library playlists readable).")
