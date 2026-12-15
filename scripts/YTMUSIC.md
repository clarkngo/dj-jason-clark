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

## 2. One-time sign-in, to create playlists (about 3 minutes)

YouTube Music rejects Google OAuth tokens from personal Cloud apps ("HTTP 400: Request contains an
invalid argument"), so sign in by copying your browser's request headers:

1. In Chrome, open <https://music.youtube.com> signed in to your account.
2. Open DevTools (**Cmd+Option+I**) → **Network** tab, type `browse` in the filter box.
3. Click **Library** in YouTube Music so a `browse?...` request appears; click it.
4. In **Headers**, scroll to **Request Headers**, tick **Raw** if shown, select from `accept:` (or the
   first header) to the end of that section, and copy.
5. In Terminal, from the project folder:

```bash
.venv/bin/ytmusicapi browser --file data/ytmusic/browser.json
```

   Paste the headers, press **Enter**, then **Ctrl-D**. This saves `data/ytmusic/browser.json`
   (git-ignored). It holds your YouTube login cookies: treat it like a password. Signing out of
   YouTube Music in that browser invalidates it.

6. Check it (read-only, creates nothing):

```bash
.venv/bin/python scripts/ytmusic_check.py
```

## 3. Create the playlists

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
