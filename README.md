# MediaTools

Convert MP4 to MP3 and download YouTube videos and YouTube/Spotify playlists as tagged MP3 files — a small Windows desktop app.

Made by **Sandy Mind** · [sandymind.my.id](https://sandymind.my.id/) · Support development on [Saweria](https://saweria.co/sandymind) ☕ or via QRIS (in the app's About window)

## Features
- **MP4 → MP3**: pick a video file and get a 192 kbps MP3 next to it.
- **YouTube**: download a single video as MP3, MP4 720p, or MP4 best quality.
- **Now Playing**: click **🎵 Now Playing** on the YouTube tab to detect the song playing on your PC (Spotify, YouTube Music in a browser, and most music players), find it on YouTube Music, and download it as a fully tagged MP3 with one more click.
- **Playlists**: paste a YouTube or Spotify playlist link and download every song as MP3.
  - Files are named `Artist - Title.mp3`.
  - Full tags: title, artist, album (the playlist name), track number, and cover art.
  - Songs already in the folder are skipped, so you can run the same playlist again to fetch only new songs.
  - Failed songs are listed at the end, with a **Retry Failed** button that downloads only those. Temporary YouTube rate-limit errors are retried automatically.
- **Tag Editor**: open MP3 files or a whole folder and edit title, artist, album, album artist, track number, year, genre, and cover art.
  - Files with incomplete tags are marked ●. Opening one looks the song up online (iTunes) and fills in **only the empty fields** — nothing is saved until you click **Save**.
  - Search manually and click a result to fill in every field and the cover.
  - Optionally rename the file to `Artist - Title.mp3` when saving.
- **Phone Sync** (**Sync** tab): choose a music folder, pair your phone by QR code, and press **Sync phone** to copy new songs between that folder and the SkinPlayer app on Android, in both directions, over your local network. Songs from the phone are only added: files on the PC are never replaced or deleted. MediaTools must be open while syncing. If Windows Firewall asks, allow MediaTools on private networks.
- **PC to PC sync**: on the **Sync** tab click **+ Add PC** and type the code shown in MediaTools on the other PC. **Sync** then copies new songs both ways over your local network. Songs are matched by file name and only added: nothing is replaced or deleted, on either PC. MediaTools must be open on both PCs, each with a music folder chosen.
- **Built-in updates** (from v1.5.0): MediaTools checks GitHub for a new version when it starts. Click **⬆ Update** and it downloads, verifies (SHA-256) and installs it, then restarts by itself.
- **English or Bahasa Indonesia**: switch with the **EN | ID** button; the choice is remembered.
- Downloads run in the background — no command windows pop up.

## Requirements
- Windows 10 or 11 (64-bit).
- Internet connection on first launch.

## Install
1. Download `MediaTools.exe` from the [latest release](https://github.com/sandymind/mediatools/releases/latest).
2. Double-click it. If **"Windows protected your PC"** (SmartScreen) appears: click **More info → Run anyway** (the EXE is not digitally signed yet).
3. On first launch, MediaTools downloads the tools it needs to `%AppData%\MediaTools\tools`:

| Tool | Used for | Size |
|---|---|---|
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | YouTube downloads | ~15 MB |
| [FFmpeg](https://github.com/BtbN/FFmpeg-Builds) | Audio/video conversion | ~50 MB |
| [spotDL](https://github.com/spotDL/spotify-downloader) (optional) | Spotify playlists | ~35 MB |

Keeping these outside the EXE keeps `MediaTools.exe` small (~13 MB). Update them anytime from the **⚙ Setup** tab — updating yt-dlp is the first thing to try when YouTube downloads start failing.

## Notes
- **Spotify playlists**: spotDL reads the song list from Spotify and downloads the matching audio from YouTube Music. A song that isn't on YouTube Music (shown as "No results found") can't be downloaded.
- **Duplicates**: if a playlist contains the same artist and title twice (e.g. two editions of one song), only one file is saved.
- Settings are stored in `%AppData%\MediaTools\config.json`.

## Build from source
Requires Python 3.10+.

```
build.bat
```

The result is `dist\MediaTools.exe`. To run without building: `pip install mutagen pillow`, then `python mediatools.py`.

## Responsible use
MediaTools is a front-end for yt-dlp, FFmpeg and spotDL. Only download content you have the right to download, and respect copyright and the terms of service of YouTube and Spotify.
