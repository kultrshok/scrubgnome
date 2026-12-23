# Scrubgnome — User Guide

Scrubgnome removes hidden location data from videos, photos and documents before they are shared. All processing is local; nothing is uploaded.

## Contents

- [Overview](#overview)
- [1. Launcher and installed components](#1-launcher-and-installed-components)
- [2. Video processing](#2-video-processing)
- [3. Operation](#3-operation): [protection levels](#protection-levels)
- [4. Photos and files](#4-photos-and-files): [photos](#photos-scrubgnome-face), [files](#files-scrubgnome-file), [renaming](#renaming)
- [5. Audacity plug-ins](#5-audacity-plug-ins)
- [6. Mobile edition](#6-mobile-edition)
- [7. Operating notes](#7-operating-notes)
- [Index](#index)

## Overview

A video can reveal where it was recorded in two ways:

- **File tags:** recording time, GPS coordinates and phone model.
- **Sound:** phones pick up faint aircraft noise outdoors. The pitch of a passing aircraft changes with its motion (Doppler effect). That curve, matched against public flight-tracking data, can locate the recording to within about a city block, sometimes from less than a minute of audio.

Photos carry GPS position and capture time. Office documents carry author, company, editing time and save folder, and pasted photos keep their own GPS data. The **Photos** and **Files** tabs remove these (chapter 4).

## 1. Launcher and installed components

On Windows, run **Launch Scrubgnome.cmd**. It performs a one-time setup and opens the application. It requests administrator rights once, to install for all users and extend the system PATH. It installs only the components that are missing:

| Component | Function | Location |
|---|---|---|
| Python | Runs the application | `C:\Program Files\Python3x` (python.org installer) |
| numpy, scipy | Audio processing | Python packages |
| pillow, pillow-heif | HEIC and TIFF support | Python packages |
| pikepdf | PDF cleaning | Python package |
| ffmpeg | Video and audio read and write | `C:\Program Files\ffmpeg` |

The launcher does not access personal files, run in the background after setup, connect to any service other than the component downloads, or install anything else. To remove the components, uninstall Python and delete the `ffmpeg` folder from Program Files.

On macOS and Linux, run both commands from the **Program** folder. Manual Python installation is covered in [Install Python](Install%20Python.md).

Shell:

```bash
./prepare_linux.sh
```

Shell:

```bash
python3 ui.py
```

## 2. Video processing

1. **Tags:** recording time, GPS location and phone model are deleted. Video and audio are copied without re-encoding. A leak score reports exposure before and after; 0 is clean.
2. **Sound:** the aircraft tones used for tracking are mostly below the threshold of hearing, masked by voices, wind and traffic. Scrubgnome replaces these inaudible components with even background noise, leaves audible sound in place and applies a warmth pass to prevent a thin result.

The higher levels also scramble the pitch slide so it cannot be matched to a flight path.

## 3. Operation

1. Run **Launch Scrubgnome.cmd**. The application opens in the web browser and runs on the local computer.
2. Select **Choose video/audio**. The hidden tags found and the leak score are listed.
3. Select a protection level. Processing takes a few seconds, longer for large files.
4. Verify in the **Rescan + play** panel: the leak score should be 0. **Play original** plays the source for comparison.
5. The cleaned copy is saved in **Cleaned videos** next to the program, named `<name>_L<level>.mp4`.

Hovering over a level button shows its description. **Geek mode** (top right) shows the technical detail.

### Protection levels

| Level | Use | Trade-off |
|---|---|---|
| **1: Metadata only** | No aircraft noise present | Audio unchanged; tags removed |
| **2: Standard** (default) | General use | Strong privacy, natural sound |
| **3: Cleanest sound** | Audio quality has priority | Best sound; about 50% privacy |
| **4: Max privacy** | Location privacy has priority | Privacy first, then best available sound |

> [!NOTE]
> The "100 %" shown for Level 4 is a best effort, not a guarantee. No tool can rule out every matching method.

## 4. Photos and files

The **Photos** and **Files** tabs accept any number of files by drag and drop or selection, and clean each immediately. Each card shows the leak score before and after; **What Twig found** lists every removed item. **Open** opens the output folder (**Cleaned photos** or **Cleaned files**). Original files are not modified.

### Photos (Scrubgnome-Face)

Formats: JPEG, PNG, WebP, GIF, HEIC, AVIF and TIFF. Removed:

- GPS coordinates, place names and time zone
- Date and time taken and edited
- Phone or camera make, model, lens and serial numbers
- Owner and artist names and copyright tags
- Preview thumbnail, edit history and motion-photo video

JPEG, PNG, WebP and GIF pixel data is unchanged; the orientation tag is the only tag kept. HEIC, AVIF and TIFF are re-saved at high quality.

**Keep the date taken** (off by default) retains the capture date, time and time zone for photo libraries that sort by capture time. All other data is removed.

> [!NOTE]
> The retained date and time zone can show where a person was at a given time. Leave the option off for photos that are posted or sent.

### Files (Scrubgnome-File)

| File type | Removed |
|---|---|
| Word, Excel, PowerPoint | Author, "last modified by", company, manager, editing time, template and save-folder paths, account e-mails, printer names, preview thumbnail, revision IDs, GPS in pasted photos |
| OpenDocument | Author, dates, editing time, printer, thumbnail, pasted photos |
| PDF | Author, creator application, dates, IDs, annotation names, attachments, earlier saved versions, GPS in embedded photos |
| RTF, SVG | Author and company blocks, editor names, file paths |
| EPUB, ZIP | File dates and owner information; contained files are cleaned |
| Audio (MP3, M4A, FLAC, WAV, OGG) | Artist, dates, location, encoder, cover art; sound unchanged |

Comments and tracked changes are kept; names become "Author" and dates are blanked. Photos and videos added to the **Files** tab are passed to the matching cleaner.

> [!NOTE]
> Comment text remains. Delete comments before scrubbing if recipients must not see them. To clean the sound of an audio file, use the **Videos** tab.

### Renaming

Phone file names often contain the capture time (`PXL_<date>_<time>.jpg`). With the rename option for dated names selected (default), these receive a random name. Other names are kept.

## 5. Audacity plug-ins

Two plug-ins in the **Audacity Add-ons** folder find aircraft flyovers; one labels them, the other lowers their volume. See [How to install (Audacity)](Audacity%20Add-ons/How%20to%20install%20%28Audacity%29.md). To open a phone recording in Audacity without extra setup, load it in Scrubgnome and select **Export WAV for Audacity**.

## 6. Mobile edition

**Scrubgnome Away from Home** cleans video on the phone that recorded it.

- **iPhone and other browsers:** open `https://kultrshok.github.io/scrubgnome-afh/` and select **Share → Add to Home Screen**. It works offline.
- **Android:** install the app from the **Releases** or **Actions** page of `https://github.com/kultrshok/scrubgnome-afh`.

It removes time, GPS, phone model and data tracks without quality loss, saves a copy with a random name and can warn about inaudible ultrasonic beacons.

> [!NOTE]
> The mobile edition does not process audio. It does not remove aircraft sound or detected tones. Run such clips through the desktop application at Level 2 or higher.

## 7. Operating notes

- Long clips use considerable memory and take longer.
- If the sound is unsatisfactory, select another level or adjust the controls under **Advanced**.
- Only hidden data is removed. Visible content, such as names in a document or signs in a photo, remains; review files before sharing.

## Index

| Term | Section |
|---|---|
| Administrator rights | [1](#1-launcher-and-installed-components) |
| Audacity | [5](#5-audacity-plug-ins) |
| Comments and tracked changes | [Files](#files-scrubgnome-file) |
| Keep the date taken | [Photos](#photos-scrubgnome-face) |
| Leak score | [2](#2-video-processing) |
| Protection levels | [3](#protection-levels) |
| Ultrasonic beacons | [6](#6-mobile-edition) |
