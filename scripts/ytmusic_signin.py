#!/usr/bin/env python3
"""Sign in to YouTube Music and save data/ytmusic/oauth.json for ytmusic_playlist.py.

Uses Google's standard device sign-in (a fresh code each run) and waits for you
to approve it, so there's no Enter to press. Reads YTM_CLIENT_ID and
YTM_CLIENT_SECRET from the environment, or asks for them (the secret is hidden).
"""
import getpass
import json
import os
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
TOKEN_FILE = ROOT / "data" / "ytmusic" / "oauth.json"
SCOPE = "https://www.googleapis.com/auth/youtube"
CODE_URL = "https://oauth2.googleapis.com/device/code"
TOKEN_URL = "https://oauth2.googleapis.com/token"


def main():
    cid = os.environ.get("YTM_CLIENT_ID") or input("Client ID: ").strip()
    secret = os.environ.get("YTM_CLIENT_SECRET") or getpass.getpass("Client secret (hidden): ").strip()

    r = requests.post(CODE_URL, data={"client_id": cid, "scope": SCOPE}, timeout=30)
    if r.status_code != 200:
        sys.exit(f"Google refused the code request ({r.status_code}): {r.text}")
    code = r.json()
    print(f"\n1. Open {code['verification_url']}")
    print(f"2. Enter this code:  {code['user_code']}")
    print("3. Pick your YouTube Music account, click Continue, then Allow.\n")
    print(f"Waiting for you to approve (code is good for {code['expires_in'] // 60} minutes)...")

    interval = code.get("interval", 5)
    deadline = time.time() + code["expires_in"]
    while time.time() < deadline:
        time.sleep(interval)
        t = requests.post(TOKEN_URL, data={
            "client_id": cid,
            "client_secret": secret,
            "device_code": code["device_code"],
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
        }, timeout=30).json()
        err = t.get("error")
        if err == "authorization_pending":
            continue
        if err == "slow_down":
            interval += 5
            continue
        if err:
            sys.exit(f"Sign-in failed: {err} {t.get('error_description', '')}")
        token = {
            "scope": t["scope"],
            "token_type": t["token_type"],
            "access_token": t["access_token"],
            "refresh_token": t["refresh_token"],
            "expires_at": int(time.time()) + int(t["expires_in"]),
            "expires_in": int(t["expires_in"]),
        }
        TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
        TOKEN_FILE.write_text(json.dumps(token, indent=1))
        TOKEN_FILE.chmod(0o600)
        print(f"\nSigned in. Saved {TOKEN_FILE.relative_to(ROOT)} (keep it private).")
        return
    sys.exit("The code expired before it was approved. Run this again.")


if __name__ == "__main__":
    main()
