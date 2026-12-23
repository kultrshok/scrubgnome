# Scrubgnome v1.3 — Modules 1–4 (videos, photos, files)

## Quick start
- **Windows:** double-click **Launch Scrubgnome.cmd**. It checks for Python, numpy, scipy,
  pillow, pillow-heif, pikepdf and ffmpeg (approve the one admin prompt), installs anything
  missing, then opens the app automatically.
- **Linux:** in the `Program/` folder, `./prepare_linux.sh` (or `--yes`), then `python3 ui.py`.

**Folder layout (what users see):** `Launch Scrubgnome.cmd` + `Read Me First.pdf` at top; `Guides/` (user guide, install help, whitepaper, Audacity add-ons); `Cleaned videos/` (output, created on first run); `Program/` (all code, this README, `hmd/`, `assets/`, `sample.mp4`).

Privacy pass for phone videos, photos and documents. Needs Python 3.9+, numpy, scipy,
pillow, pillow-heif, pikepdf, and ffmpeg/ffprobe on PATH.
New to Python? See `Guides/Install Python`.
Docs: **`Guides/User Guide`** (plain-language) and **`Guides/Technical Whitepaper`** (technical).
Run `python ui.py` for the dark-themed web UI at http://127.0.0.1:8765: prep check,
load + inspect, then **Protect** with one-click Level 1-4 presets (L1 metadata only,
L2 standard clean, L3 cleanest sound ~50% privacy, L4 max privacy), rescan + play.
Each level has a plain-language hover tooltip voiced by **Twig**; toggle **Geek mode**
(top right) for the full DSP/threat-model detail. Manual knobs live under "Advanced".
Twig branding lives in `assets/`. Or use the CLI below.
Run `python setup_check.py` first: it checks all of that and offers to install what is missing (`--yes` to auto-install, `--check` to only report).

```
python3 hmd.py report  in.mp4                 # list metadata leaks + leak score
python3 hmd.py scrub   in.mp4 out.mp4 [--fake-time 2025-01-01T12:00:00Z]
python3 hmd.py clean   in.mp4 out.mp4 [--offset-db 5] [--playback-spl 90]
python3 hmd.py protect in.mp4 out.mp4          # clean, then scrub
python3 hmd.py photo   in.jpg  [out.jpg]       # Scrubgnome-Face (no out = report only)
python3 hmd.py photo   in_dir  out_dir --keep-dates   # whole folder tree; keep date taken
python3 hmd.py file    in.docx [out.docx]      # Scrubgnome-File: pdf, office, odf, epub,
                                               #   zip, rtf, svg, audio (+ photos/videos)
```

The UI's **Photos** and **Files** tabs do the same in batches (drag-and-drop), saving to
`Cleaned photos/` and `Cleaned files/` next to `Cleaned videos/`.

## Modules (hmd/)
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

## Opening a clip in Audacity
Audacity needs FFmpeg's shared libraries (not the CLI) to import MP4/M4A. Easiest
path: in the UI, **Load file** then **Export WAV for Audacity** (saved in `Cleaned videos/`),
and open that WAV in Audacity - WAV needs no FFmpeg. CLI equivalent:
`ffmpeg -i clip.mp4 -vn -c:a pcm_s24le clip.wav`.

## Audacity add-ons (optional in-editor helpers)
Two Nyquist plug-ins that detect aircraft flyovers (label them, or duck them) so
you can see/hear where to clean. See `Guides/Audacity Add-ons/How to install (Audacity)`. Detection only — they
don't measure the Doppler curve.

## Knobs
- `--offset-db` lower = more aggressive substitution.
- `--playback-spl` assumed SPL of 0 dBFS on playback; lower = more content counted as inaudible.
- `--warmth` 0..1 de-tinny strength after cleaning (default 1.0; 0 = off). Also a slider in the UI.
- `--phase-mode` how masked bins are re-phased: `noise` (default, smooth comfort
  noise - no wind/pops, still erases tones), `random` (legacy, can sound windy),
  `preserve` (cleanest sound but weakens privacy - a quiet tone stays coherent).
- `--smooth-frames` temporal smoothing of the noise bed in STFT frames (default 7).

## Known limits (v1.0)
- Whole file processed in memory (fine for a few minutes of audio).
- Audio is re-encoded to AAC 192k when cleaning video.
- Loudness shifts ~1-2 dB; an audible tone keeps most of its level (~-4 dB on its peak).
- Masked bins are filled with smooth continuous-noise-phase comfort noise, so the
  bed does not burble/wind the way per-frame random phase does.
- Sub-threshold steady tone test: 24 dB above floor -> ~8 dB after cleaning (20 s FFT
  integration). Reduced, not eliminated.
