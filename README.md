# NeoHub for NeonMidi

Felix's laptop app for the TV. It talks to **NeonMo** (the TV PC) over the home Wi-Fi, through NeonMo's
remote service (`neo-remote`, port 8780), the same one the phone app uses. Look: **Neon Hub Afterglow**.

## What it does

- **Icon:** NeoHub's icon A (the pixel N with the magenta glitch) on the window, taskbar, desktop
  shortcut, installer and Chrome extension. In the tray it carries a dot: lime when NeonMo is fine,
  orange when something needs a look; faded when NeonMo is asleep or away.
- **On the TV:** what's playing with real time (NeoHub's player and websites), play/pause, 10 s and 1 min
  skips, subtitles, audio track, speed, chapters, skip intro, full screen, stop, volume, and the **Up next** queue.
  Samsung TV apps (Netflix...) get the TV's own play, skip, rewind and fast-forward keys.
- **Keys work anywhere in the window:** arrows, Enter (A), Backspace (Back), H (Home), G (Guide), Space, J/L,
  C, F, + and −, `/` to type on the TV, Ctrl+K to search, M for touchpad-as-TV-cursor, P for TV power, 1–5 for pages.
- **Samsung keys (Tab):** the keys go to the Samsung TV itself, for its own menus and popups (like Auto Power
  Off's "press OK"). The strip turns white. Back to NeonMo after a few seconds, or Tab.
- **Search (Ctrl+K):** YouTube (plays ad-free in NeoHub's player) and your apps. Play now or add to the queue.
- **Drag and drop:** links and video files onto the window. Files stream from the laptop (port 8781, only the
  files you dropped, each under a random link), so keep the laptop on while they play.
- **Tray mini-player:** click the tray dot. The laptop's media keys control the TV (Settings › Keys).
- **NeonMax:** is the gaming PC ready, asleep or busy; Wake, Sleep, Sign in, Restart Sunshine; when a game
  is on, Steam menu and Quit game (click twice); auto-sleep; health, the Max keyboard and the caretaker on NeonMo.
- **TV power:** the button at the bottom of the sidebar, or P.
- **Up next, all of it:** every video lined up (NeonMo keeps up to 100), scrollable, on On the TV and in the
  widget: ▶ plays one now, ▲ moves it up, ✕ takes it out. **Pause** keeps it from starting anything more (what's
  on keeps playing); **Resume** carries on. Closing a queued video on NeonMo pauses it too (NeonMo 2026.12.23.3).
- **The widget (click the tray dot):** Videos (what's on the TV, paste a link or search YouTube, Up next) and
  Music. 📌 keeps it on top of other windows; drag it by its top.
- **Ctrl+Alt+Q anywhere in Windows:** the link you just copied goes to Up next (YouTube's own title looked up
  first), with Play now instead / Undo in the corner.
- **Music: your Navidrome library** (through NeonMo; the laptop never sees Navidrome's sign-in): albums,
  artists, playlists, most played, search. Plays **on the TV** or **on Midi** (the laptop's speakers); switching
  moves the song, same spot. The laptop's media keys control it while it plays here.
- **Play on Midi (NeonMax page):** streams NeonMax to the laptop with Moonlight (free): wakes NeonMax, has
  Sunshine restarted if it's stuck, then opens Moonlight with Desktop or Steam Big Picture, at the laptop's
  screen size or 1080p / 720p, full screen or in a window. Moonlight must be installed and paired once.
- **Chrome extension:** see `chrome-extension/README.md` - Play on the TV / Add to Up next from any page or
  link.
- **Finds NeonMo again:** if NeonMo stops answering at its saved address (it moved to a new one), the app
  searches the Wi-Fi for it every 30 s and carries on there, still paired.
- **Apps, Settings** (NeonMo's auto-off, Samsung keys timing, start with Windows, close to tray).
- **Updates:** checks this repository's newest release once a day and installs it quietly.

## How it's built

Python 3.12 + PySide6 (Qt), no other libraries. `.github/workflows/build.yml` builds `NeoHub.exe` with
PyInstaller and the installer with Inno Setup on every commit, and publishes the release `v<run number>`
(version `1.<run number>`). Nothing to pay for: GitHub's free plan.

```
run_neohub.py              starts the app (what NeoHub.exe runs)
neohub_desktop/
  main.py                  one copy at a time, tray, media keys, updates
  window.py                the window: sidebar, key strip, keyboard, Samsung keys, search, drop, typing, touchpad
  pages.py                 On the TV, Apps, NeonMax (with Play on Midi), Settings
  musicpage.py             Music: the Navidrome library, now playing, On the TV / On Midi
  music.py                 Navidrome through NeonMo: browse, play on the TV or here, move between
  upnext.py                Up next: the whole queue, the scrollable list, YouTube titles
  stream.py                Play on Midi: wake NeonMax, check Sunshine, open Moonlight
  widgets.py               the Afterglow components (painted)
  theme.py                 tokens, fonts, icons
  mo.py                    finding, pairing and talking to NeonMo
  tray.py                  the tray dot, the widget, the Ctrl+Alt+Q notice
  files.py                 serving dropped video files to NeonMo
  winplat.py               Windows extras: black title bar, start with Windows, media keys, Ctrl+Alt+Q
  updates.py               updates from GitHub Releases
  fonts/                   Share Tech Mono, Chakra Petch (OFL)
installer.iss              the installer (Inno Setup)
chrome-extension/          NeoHub for Chrome (load unpacked)
neohub.ico                 the app icon
```

**NeoPixel** (the title font) is personal-use only, so it is not in this repository: the app copies it from
NeonMo (`/fonts/NeoPixel-Regular.otf`) the first time it connects, into `%LOCALAPPDATA%\NeoHub`.

## What it needs from NeonMo

NeoHub 2026.12.10.1 or newer on NeonMo (Samsung keys, search, the queue, player extras, auto-off,
video files from the laptop); 2026.12.23.2 or newer for Navidrome music (`/api/m/...`, `/api/mraw/...`). Pairing uses the same 6-digit code as a phone; the laptop shows up as "Midi".

| Call | Used for |
|---|---|
| `GET /api/state` | everything on screen (polled every second while the window is open) |
| `GET /api/apps`, `POST /api/launch` | Apps |
| `POST /api/press`, `/api/type`, `/api/pointer`, `/api/volume`, `/api/tvpower` | keys, typing, touchpad, volume |
| `POST /api/media` | playpause, seek, seekto, subs, audio, speed, chapter, skipintro, full, stop, rewind, ff |
| `POST /api/samsung` | `{key}` the TV's own remote keys; `{done, back_to_mo}` hands the controller back |
| `POST /api/search` | YouTube search (yt-dlp on NeonMo) |
| `GET/POST /api/queue` | add, remove, move, clear, next |
| `POST /api/cast` | links and dropped files (`{url, title}`) |
| `POST /api/autooff` | `{on, minutes}` |
