# NeoHub for Chrome

Send videos to the TV from Chrome: **Play on the TV** or **Add to Up next**, from the NeoHub button or by
right-clicking any link, page or video. The popup also shows everything in Up next (scroll it), with ▶ to
play one now and ✕ to take one out.

It talks to NeonMo's remote service (`neo-remote`, port 8780) like the phone app, with its own pairing key
(kept in this browser's extension storage, not in any file). It only asks Chrome to reach NeonMo's address,
plus YouTube's public title service (oEmbed) to name videos.

## Install (once)

1. Download this folder (`chrome-extension`) to the laptop.
2. In Chrome, go to `chrome://extensions` and turn on **Developer mode** (top right).
3. **Load unpacked**, pick the `chrome-extension` folder.
4. Pin it: the puzzle piece in the toolbar, then the pin next to NeoHub.
5. Click it. On the TV: Settings › Network & devices › Pair a phone. Type NeonMo's address and the code.

Updating: replace the folder's files, then press ↻ on NeoHub in `chrome://extensions`.

Fonts: Share Tech Mono and Chakra Petch (SIL Open Font License, see `fonts/`).
