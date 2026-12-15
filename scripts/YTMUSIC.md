# Serato crates → YouTube Music playlists

Uses [ytmusicapi](https://ytmusicapi.readthedocs.io/) (already installed in `.venv`).

## 1. Dry run: no setup needed

Searching YouTube Music doesn't need a sign-in, so you can see the match report first:

```bash
.venv/bin/python scripts/ytmusic_playlist.py --match "Pop" --exclude "july 9" --dry-run
```

```bash
.venv/bin/python scripts/ytmusic_playlist.py --match "level" --match "Japanese EDM" --match "Game EDM" --match "Halloween EDM" --dry-run
```

Reports land in `data/ytmusic/*-report.csv` (same status column as the Spotify ones).

## 2. One-time sign-in, to create playlists (about 10 minutes)

YouTube Music has no official playlist API for personal use, so ytmusicapi signs in
through a Google OAuth app that you own:

1. Open <https://console.cloud.google.com/> and create a project (e.g. `dj-playlists`).
2. **APIs & Services → Library** → search **YouTube Data API v3** → **Enable**.
3. **APIs & Services → OAuth consent screen** (also called "Google Auth Platform"):
   - User type: **External**, app name anything, your email as support and developer contact.
   - **Audience / Test users** → **Add users** → add the Google account you use for YouTube Music.
   - Leave it in **Testing**; no verification needed for your own account.
4. **APIs & Services → Credentials → Create credentials → OAuth client ID**
   - Application type: **TVs and Limited Input devices**
   - Create, then copy the **Client ID** and **Client secret**.
5. In Terminal, from the project folder (type these yourself; keep the secret out of chat):

```bash
export YTM_CLIENT_ID="paste client id"
```

```bash
export YTM_CLIENT_SECRET="paste client secret"
```

```bash
.venv/bin/ytmusicapi oauth --file data/ytmusic/oauth.json --client-id "$YTM_CLIENT_ID" --client-secret "$YTM_CLIENT_SECRET"
```

   It prints a google.com/device link and a code. Open the link, enter the code, sign in with your
   YouTube Music account and allow access (Google warns the app is unverified: click **Continue**,
   it's your own app). Back in Terminal, press **Enter**. This saves `data/ytmusic/oauth.json`
   (git-ignored; treat it like a password).

## 3. Create the playlists

In the same Terminal (the two `export` lines must be set):

```bash
.venv/bin/python scripts/ytmusic_playlist.py --match "Pop" --exclude "july 9"
```

Searches are cached from the dry run, so this mostly just creates playlists.

| Flag | Does |
|---|---|
| `--privacy UNLISTED` / `PUBLIC` | default is PRIVATE; unlisted/public ones are also added to the website |
| `--name "EDM Bangers"` | merge all chosen crates into one playlist |
| `--prefix "JC – "` | change the name prefix |

Each run without `--dry-run` creates **new** playlists; delete old ones in YouTube Music
if you rebuild.
