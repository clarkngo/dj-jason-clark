# Serato crates → Spotify playlists

## One-time setup (about 5 minutes)

1. Go to <https://developer.spotify.com/dashboard>, sign in, and click **Create app**.
   - Name: anything (e.g. `DJ Jason Clark playlists`)
   - Redirect URI: `http://127.0.0.1:8888/callback` (must match exactly)
   - API: tick **Web API**
2. Open the app's **Settings** and copy the **Client ID**. No secret is needed.
3. In a terminal:

```bash
export SPOTIFY_CLIENT_ID=paste_your_client_id_here
```

Note: since February 2026 Spotify requires the app owner to have **Spotify Premium**
for personal/dev-mode apps, and caps them at 5 users. You are the only user here.

The first run opens a browser tab asking you to approve access. The token is then
saved in `data/spotify/.token-cache` (git-ignored).

## Pop and EDM first

Always start with a dry run: it searches every track and writes a report, but
creates nothing.

```bash
.venv/bin/python scripts/spotify_playlist.py --match "Pop" --exclude "july 9" --dry-run
```

```bash
.venv/bin/python scripts/spotify_playlist.py --match "level" --match "Japanese EDM" --match "Game EDM" --dry-run
```

Check `data/spotify/*-report.csv` (status column: `matched`, `original_instead_of_remix`,
`matched_title_only`, `duplicate`, `not_found`). Then run the same command without
`--dry-run` to create the playlists. Searches are cached, so the second run is quick.

The parent crate `Music Packs / Remixes EDM` (4,692 tracks) already contains the
four `level N edm` sub-crates, so build the levels rather than the parent.

## Other options

| Flag | Does |
|---|---|
| `--list pop` | list crates whose name contains "pop", with track counts |
| `--name "EDM Bangers"` | merge all chosen crates into one playlist |
| `--prefix "JC – "` | change the playlist name prefix (default `DJ Jason Clark – `) |
| `--public` | make playlists public (default private) |

Re-running without `--dry-run` creates a **new** playlist each time; delete old
ones in Spotify if you rebuild.
