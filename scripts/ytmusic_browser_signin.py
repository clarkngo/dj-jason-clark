#!/usr/bin/env python3
"""Save a YouTube Music browser sign-in straight from the clipboard (macOS).

Start this first, then copy the request headers in Chrome. It waits (up to 5 minutes)
until the clipboard holds signed-in headers, saves data/ytmusic/browser.json, clears the
clipboard and checks the sign-in. Nothing is pasted into a terminal and nothing secret
is printed.
"""
import os
import subprocess
import sys
import time

import ytmusicapi

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ytmusic_playlist import BROWSER_FILE  # noqa: E402


def clipboard():
    return subprocess.run(["pbpaste"], capture_output=True, text=True).stdout


def looks_signed_in(text):
    low = text.lower()
    return "cookie" in low and "x-goog-authuser" in low and "sapisid" in low


start = clipboard()
print("Waiting for you to copy the request headers in Chrome (Ctrl-C to stop)...")
deadline = time.time() + 300
warned = False
while time.time() < deadline:
    text = clipboard()
    if text != start and looks_signed_in(text):
        break
    if text != start and "cookie" in text.lower() and not warned:
        print("Copied headers look signed out (no x-goog-authuser). Sign in to music.youtube.com, "
              "click a playlist, and copy the newest browse request's headers.")
        warned = True
    time.sleep(1)
else:
    sys.exit("Timed out: no signed-in headers were copied.")

ytmusicapi.setup(filepath=BROWSER_FILE, headers_raw=text)
# Chrome's ":authority"/":path" lines can leave junk keys (e.g. "music.youtube.com") that
# make YouTube reject every request; keep only real header names.
import json, re
with open(BROWSER_FILE) as f:
    h = json.load(f)
h = {k: v for k, v in h.items() if re.fullmatch(r"[a-z0-9-]+", k)}
with open(BROWSER_FILE, "w") as f:
    json.dump(h, f, indent=4)
os.chmod(BROWSER_FILE, 0o600)
subprocess.run(["pbcopy"], input="", text=True)  # don't leave login cookies on the clipboard
print("Saved the sign-in and cleared the clipboard. Checking it...")
sys.exit(subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "ytmusic_check.py")]).returncode)
