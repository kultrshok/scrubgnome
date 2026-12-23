# Scrubgnome

![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)
![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)
![Local only](https://img.shields.io/badge/data-stays%20on%20your%20machine-success.svg)

Scrubgnome removes hidden location data from videos, photos and documents before they are shared. It runs locally and uploads nothing.

A video can reveal where it was recorded through file tags (GPS, timestamp, device) and through background sound. Scrubgnome removes both, including the faint aircraft Doppler tones whose pitch shift can be matched against public flight-tracking data to locate a recording to within about 100 m. Photos and documents are cleaned of hidden metadata: GPS, timestamps, device, author names, save paths and related fields.

> Generated with AI. Maintained by **kultrshok**.

## Contents

1. [Installation](#installation)
2. [Features](#features)
3. [Mobile editions](#mobile-editions)
4. [Repository layout](#repository-layout)
5. [Audio cleaner](#audio-cleaner)
6. [Status and limitations](#status-and-limitations)
7. [License](#license)

---

## Installation

**Windows:** run **`Launch Scrubgnome.cmd`**. It checks for Python, the libraries (numpy, scipy, pillow, pillow-heif, pikepdf) and ffmpeg, installs anything missing and opens the application.

> [!NOTE]
> Installation requires one administrator prompt.

**macOS and Linux:** run both commands from `Program/`.

Shell:

```bash
./prepare_linux.sh
```

Shell:

```bash
python3 ui.py
```

Manual Python installation is covered in [Install Python](Guides/Install%20Python.md). The complete procedure is in **`Read Me First.pdf`**.

## Features

- **Video metadata removal:** time, GPS and device tags, with no quality loss.
- **Aircraft tone removal:** suppresses the inaudible tones used for acoustic geolocation while preserving voice and audible sound, followed by a tonal-balance correction.
- **Four protection levels**, from metadata only to maximum privacy, each with a plain description and a Geek mode view.
- **Photos (Scrubgnome-Face):** JPEG, PNG, WebP, GIF, HEIC, AVIF, TIFF. Removes GPS, capture time, camera and serial numbers, owner names, the hidden preview thumbnail, edit history and motion-photo video. JPEG, PNG, WebP and GIF are processed losslessly. **Keep the date taken** optionally retains the capture date for photo libraries.
- **Files (Scrubgnome-File):** Word, Excel, PowerPoint, OpenDocument, PDF, RTF, SVG, EPUB, ZIP and audio tags. Removes authors, "last modified by", company, editing time, Windows save paths, account e-mails, printer names, revision IDs, hidden PDF revisions and attachments, and GPS in embedded photos. Comments are kept with names anonymized.
- **Batch processing** by drag and drop, with before and after leak scores and optional renaming of date-stamped file names.

> [!NOTE]
> A hidden preview thumbnail can still show the uncropped original of a cropped photo.

## Mobile editions

- [Scrubgnome Away from Home](https://github.com/kultrshok/scrubgnome-afh): video. Android app and [web app](https://kultrshok.github.io/scrubgnome-afh/) for iPhone.
- [Scrubgnome-Face](https://github.com/kultrshok/scrubgnome-face): photos.
- [Scrubgnome-File](https://github.com/kultrshok/scrubgnome-file): documents and audio.

| Function | Desktop (this repository) | Away from Home |
|---|---|---|
| Platform | Windows, macOS, Linux | Android 10+ app; web app for iPhone and other browsers |
| Metadata removal (GPS, time, device, data tracks) | Yes | Yes, lossless |
| Inaudible tracking tones (17.5 to 22 kHz) | Removed (Levels 2 to 4) | Warning only |
| Aircraft Doppler tones | Removed (Levels 2 to 4) | Not removed |
| Uploads | None | None |

> [!NOTE]
> Away from Home is equivalent to Level 1. Process a clip with the desktop application at Level 2 or higher if the tone check reports a finding or the clip was recorded outdoors under a flight path.

## Repository layout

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

## Audio cleaner

For each STFT frame, bins below the Bark-band masking threshold are replaced using phase from a continuous noise signal. This decorrelates steady tones, removing the Doppler evidence without musical-noise artifacts. Design, measurements and limitations are in the [Technical Whitepaper](Guides/Technical%20Whitepaper.md).

## Status and limitations

Version 1.3, personal project. The cleaner reduces, and in testing largely removes, the tonal evidence. No scrubber can guarantee that it is unrecoverable. The Audacity plug-ins are validated as algorithms but not yet tested inside Audacity. No affiliation with any organization. Use at your own risk.

## License

MIT, see [LICENSE](LICENSE). © 2026 kultrshok. No warranty.
