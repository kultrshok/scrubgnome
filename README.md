# Scrubgnome

![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)
![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)
![Local only](https://img.shields.io/badge/data-stays%20on%20your%20machine-success.svg)

**A local, private scrubber — strips hidden location clues from your videos, photos
and documents before you share them.**

Videos can quietly reveal *where they were filmed* in two ways: hidden file tags
(GPS, timestamp, device) and location-revealing background sounds. Scrubgnome removes
both. That includes the clever case it was built around — faint aircraft "Doppler"
tones overhead, whose pitch shift can be matched against public flight-tracking data
to pin a recording to within ~100 m. Photos and documents get the same treatment for
their hidden metadata: GPS, timestamps, device, author names, save paths, and more.
Everything runs on your own machine; nothing is uploaded.

> Generated with AI. Maintained by **kultrshok**.

---

## Quick start

- **Windows:** double-click **`Launch Scrubgnome.cmd`**. It checks for Python and
  its libraries (numpy, scipy, pillow, pillow-heif, pikepdf) and ffmpeg (one admin
  prompt), installs anything missing, then opens the app.
- **macOS / Linux:** in `Program/`, run `./prepare_linux.sh`, then `python3 ui.py`.

New to Python? See **`Guides/Install Python`**. Full walkthrough: **`Read Me First.pdf`**.

**On your phone?** Use the mobile edition,
**[Scrubgnome Away from Home](https://github.com/kultrshok/scrubgnome-afh)**. There's an Android app,
and a web version for iPhone that runs in Safari:
**[kultrshok.github.io/scrubgnome-afh](https://kultrshok.github.io/scrubgnome-afh/)**.

## What it does

- **Strips metadata** — time, GPS and device tags, with no quality loss.
- **Erases the inaudible aircraft tones** the geolocation trick relies on, while
  leaving your voice and audible sound intact (plus a de-tinny pass so it still
  sounds natural).
- **Four one-click levels** — from *metadata only* to *max privacy* — each explained
  in plain language (with a geek-mode toggle) by Twig, the mascot.
- **Photos (Scrubgnome-Face)** — JPEG, PNG, WebP, GIF, HEIC, AVIF, TIFF. Removes GPS,
  capture time, camera/phone and serial numbers, owner names, the hidden preview
  thumbnail (which can show the *uncropped* original), edit history and motion-photo
  videos. **Lossless** for JPEG/PNG/WebP/GIF: not one pixel changes. Optional
  **Keep the date taken** keeps only the capture date, for photo libraries like Immich.
- **Files (Scrubgnome-File)** — Word/Excel/PowerPoint, OpenDocument, PDF, RTF, SVG,
  EPUB, ZIP and audio tags. Removes authors, "last modified by", company, editing
  time, Windows save paths, account e-mails, printer names, revision IDs, hidden PDF
  revisions and attachments, and GPS in pasted/embedded photos. Comments are kept,
  with names anonymized.
- **Batch drag-and-drop** with before/after leak scores, plus optional renaming of
  date-stamped filenames (`PXL_20261107_183522.jpg` → `photo_3f9a1c.jpg`).

## Mobile edition: Scrubgnome Away from Home

Twig's pocket edition, for scrubbing a clip right on the phone that shot it:
**[github.com/kultrshok/scrubgnome-afh](https://github.com/kultrshok/scrubgnome-afh)**

| | Desktop Scrubgnome (this repo) | Scrubgnome Away from Home |
|---|---|---|
| Runs on | Windows, macOS, Linux | Android 10+ (app) · iPhone / any browser ([web app](https://kultrshok.github.io/scrubgnome-afh/)) |
| Strips metadata (GPS, time, device, hidden data tracks) | Yes | Yes, lossless, no re-encode |
| Checks for inaudible tracking tones (17.5–22 kHz) | Removes them (Levels 2–4) | Warns only |
| Erases aircraft Doppler tones | Yes (Levels 2–4) | No, use the desktop app |
| Uploads anything | Never | Never (the Android app has no internet permission; the web app is locked from sending data) |

Also out: **[Scrubgnome-Face](https://github.com/kultrshok/scrubgnome-face)** (photos) and
**[Scrubgnome-File](https://github.com/kultrshok/scrubgnome-file)** (documents) as their
own pocket apps, Android plus an iPhone web app, built on the same cleaners as the
desktop tabs. See `Program/ROADMAP.md`.

Rule of thumb: the mobile edition is **Level 1 in your pocket**. If its tone check flags
something, or the clip was filmed outdoors under a flight path, run it through desktop
Scrubgnome at Level 2 or higher before posting.

## Repo layout

```
Launch Scrubgnome.cmd   one-click Windows launcher
Read Me First.pdf          start here (plain-language guide)
Guides/                    User Guide, Install Python, Technical Whitepaper,
                           Audacity Add-ons (+ how to install)
Program/                   the app
  ui.py                    local web UI (127.0.0.1)
  hmd.py                   command-line interface
  hmd/                     scrub, clean, post, media (videos)
                           face (photos), files (documents/audio)
  setup_check.py           prerequisite checker/installer
  prepare_windows.ps1      Windows "check + launch"
  prepare_linux.sh         Linux prep
  assets/                  Twig art
  sample.mp4               a test clip
  ROADMAP.md               the Scrubgnome family plan (Face/File mobile apps)
```

## How the cleaner works (short version)

Per STFT frame, bins below the Bark-band masking threshold (the stuff you can't
hear) are flattened and re-phased from a *continuous* noise signal — smooth comfort
noise that still decorrelates any steady tone, so the Doppler evidence washes out
without musical-noise artifacts. See `Guides/Technical Whitepaper` for the full
design, measurements, and limitations.

## Status & honesty

v1.3. Personal project. The cleaner reduces (and in testing largely erases) the
tonal evidence, but no scrubber can *guarantee* unrecoverability against every
possible matcher. The Audacity plug-ins are algorithm-validated but not yet tested
inside Audacity. Not affiliated with anyone; use at your own risk.

## License

MIT — see [LICENSE](LICENSE). © 2026 kultrshok.
Use at your own risk; no warranty.
