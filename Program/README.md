# Scrubgnome v1.3 — Modules 1–4 (videos, photos, files)

Privacy processing for phone videos, photos and documents. Requires Python 3.9+, numpy, scipy, pillow, pillow-heif, pikepdf, and ffmpeg/ffprobe on PATH. See also the [User Guide](../Guides/User%20Guide.md), [Install Python](../Guides/Install%20Python.md) and the [Technical Whitepaper](../Guides/Technical%20Whitepaper.md).

## Contents

1. [Startup](#startup)
2. [Command line](#command-line)
3. [Modules](#modules)
4. [Audacity](#audacity)
5. [Parameters](#parameters)
6. [Known limits](#known-limits)

## Startup

**Windows:** run **Launch Scrubgnome.cmd** in the top folder. It checks prerequisites, installs anything missing (one administrator prompt) and opens the application.

**Linux:** run from `Program/`. Add `--yes` to the first command to install without prompting.

Shell:

```bash
./prepare_linux.sh
```

Shell:

```bash
python3 ui.py
```

To check prerequisites only, add `--check`; to install without prompting, add `--yes`.

Shell:

```bash
python3 setup_check.py
```

The web UI is served at `http://127.0.0.1:8765`: prerequisite check, load and inspect, **Protect** with the Level 1 to 4 presets (L1 metadata only, L2 standard, L3 cleanest sound at about 50% privacy, L4 maximum privacy), then rescan and play. **Geek mode** shows the signal-processing and threat-model detail. Manual controls are under **Advanced**. Art is in `assets/`.

**Folder layout:** `Launch Scrubgnome.cmd` and `Read Me First.pdf` at the top; `Guides/`; `Cleaned videos/` (created on first run); `Program/` (code, this file, `hmd/`, `assets/`, `sample.mp4`).

## Command line

Run from `Program/`. `report` lists metadata leaks and the leak score. `scrub` removes metadata, `clean` processes audio, `protect` does both.

Shell:

```bash
python3 hmd.py report <in.mp4>
```

Shell:

```bash
python3 hmd.py scrub <in.mp4> <out.mp4> --fake-time 2025-01-01T12:00:00Z
```

Shell:

```bash
python3 hmd.py clean <in.mp4> <out.mp4> --offset-db 5 --playback-spl 90
```

Shell:

```bash
python3 hmd.py protect <in.mp4> <out.mp4>
```

Photos (Scrubgnome-Face). Without an output name the command only reports.

Shell:

```bash
python3 hmd.py photo <in.jpg> <out.jpg>
```

A folder tree, keeping the date taken:

Shell:

```bash
python3 hmd.py photo <in_dir> <out_dir> --keep-dates
```

Documents, audio, photos and videos (Scrubgnome-File):

Shell:

```bash
python3 hmd.py file <in.docx> <out.docx>
```

The **Photos** and **Files** tabs run the same operations in batches and save to `Cleaned photos/` and `Cleaned files/`.

## Modules
- `scrub.py` — Module 1. Strips container + stream tags (time, GPS/ISO6709, make/model,
  encoder), chapters and data/telemetry side tracks. A/V are stream-copied (no quality loss).
  Optional decoy creation_time.
- `clean.py` — Module 2. Psychoacoustic masked-component substitution: per STFT frame, bins
  below the Bark-band masking threshold are replaced with same-level random-phase noise
  (like AAC's Perceptual Noise Substitution); bins below the absolute hearing threshold are zeroed.
  Audible sound is left alone.
- `post.py` — de-tinny post-processing: restores the cleaned audio's long-term
  tonal balance to the original (fixes thinness) and tames papery highs. Does not
  reintroduce the faint Doppler tones.
- `media.py` — ffmpeg/ffprobe/WAV helpers.
- `face.py` — Module 3, **Scrubgnome-Face**. Lossless byte-level metadata strip for
  JPEG/PNG/WebP/GIF (EXIF incl. GPS + thumbnail, XMP, IPTC, comments, C2PA, motion-photo
  trailers); keeps a 1-tag Orientation EXIF. `keep_dates=True` (UI tick box /
  `--keep-dates`) also keeps the EXIF capture dates for photo libraries. HEIC/AVIF/TIFF are re-encoded via Pillow
  (+pillow-heif). Stdlib-only for the lossless path, so it ports to mobile.
- `files.py` — Module 4, **Scrubgnome-File**. Dispatcher: Office OOXML, OpenDocument,
  PDF (pikepdf, full rewrite), RTF, SVG, EPUB/ZIP (recursive), audio tags (ffmpeg);
  images go to `face.py`, video to `scrub.py`. Comments/tracked changes are kept but
  anonymized to "Author".

## Audacity

Audacity needs the FFmpeg shared libraries to import MP4 and M4A. Alternatively, load the file in the UI, select **Export WAV for Audacity** (saved in `work/`) and open the WAV. Command-line equivalent:

Shell:

```bash
ffmpeg -i <clip.mp4> -vn -c:a pcm_s24le <clip.wav>
```

Two optional Nyquist plug-ins label or attenuate aircraft flyovers. They detect only and do not measure the Doppler curve. See [How to install (Audacity)](../Guides/Audacity%20Add-ons/How%20to%20install%20%28Audacity%29.md).

## Parameters
- `--offset-db` lower = more aggressive substitution.
- `--playback-spl` assumed SPL of 0 dBFS on playback; lower = more content counted as inaudible.
- `--warmth` 0..1 de-tinny strength after cleaning (default 1.0; 0 = off). Also a slider in the UI.
- `--phase-mode` how masked bins are re-phased: `noise` (default, smooth comfort
  noise - no wind/pops, still erases tones), `random` (legacy, can sound windy),
  `preserve` (cleanest sound but weakens privacy - a quiet tone stays coherent).
- `--smooth-frames` temporal smoothing of the noise bed in STFT frames (default 7).

## Known limits
- Whole file processed in memory (fine for a few minutes of audio).
- Audio is re-encoded to AAC 192k when cleaning video.
- Loudness shifts ~1-2 dB; an audible tone keeps most of its level (~-4 dB on its peak).
- Masked bins are filled with smooth continuous-noise-phase comfort noise, so the
  bed does not burble/wind the way per-frame random phase does.
- Sub-threshold steady tone test: 24 dB above floor -> ~8 dB after cleaning (20 s FFT
  integration). Reduced, not eliminated.
