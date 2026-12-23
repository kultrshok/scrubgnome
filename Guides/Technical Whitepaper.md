# Scrubgnome — Technical Whitepaper

**A local, private scrubber that strips location-revealing metadata and audio from videos, and hidden metadata from photos and documents.**
Version 1.1 · November 2026

---

## Abstract

Videos can leak the location where they were recorded in two ways: hidden file
metadata (GPS, timestamp, device) and location-revealing background sound.
`Scrubgnome` is a modular, local-only tool that removes both. Its headline capability
is defeating a specific and under-appreciated attack: acoustic Doppler geolocation,
where the pitch of an aircraft flyover shifts as the plane moves (the Doppler effect)
and that pitch-versus-time curve is matched against public flight-tracking (ADS-B)
data plus terrain to place a recording to roughly 100 metres — sometimes from under a
minute of audio. Scrubgnome strips the metadata and suppresses the sub-audible
aircraft tones that make this possible, treats each defense as a swappable module, and
ships with a one-click launcher, a browser UI, and optional Audacity helpers. Version
1.1 adds two sibling modules for stills and documents: **Scrubgnome-Face** (photo
metadata, lossless) and **Scrubgnome-File** (Office, OpenDocument, PDF, RTF, SVG,
EPUB/ZIP and audio tags). It runs entirely on the user's machine; nothing is uploaded.

---

## 1. The attack

The geolocation technique proceeds roughly as follows:

1. Extract a spectrogram of the recording and isolate the sweeping tonal lines of
   any aircraft flyover (engine/fan tones whose pitch glides downward as the plane
   passes closest, then recedes).
2. Pull historical ADS-B transponder tracks for aircraft in the air near the
   recording's approximate time.
3. For each candidate recording location, model the expected Doppler curve —
   adjusting for terrain via a digital elevation model — and score it against the
   observed curve.
4. The best-scoring location is the likely origin.

The attack needs three things, and removing **any** of them degrades it:

- **(a)** a recoverable Doppler curve in the audio,
- **(b)** an approximate recording time (to pull the right flight data),
- **(c)** access to ADS-B history (outside the defender's control).

`Scrubgnome` attacks (a) and (b).

## 2. Threat model & design principles

- **Local only.** All processing is on-device; no uploads. The browser UI binds to
  `127.0.0.1`.
- **Modular.** Each defense is a replaceable stage so modules can be reused,
  upgraded, or swapped (a design preference carried throughout the project).
- **Honest about guarantees.** No audio scrubber can *prove* a curve is
  unrecoverable against every possible matcher. We measure and report relative
  strength; we do not claim certainty.
- **Deliberately scoped.** We built the *defensive* detector (find/flag/remove a
  flyover). We did **not** build a Doppler-curve *measurement/geolocation*
  simulator, as that is the offensive capability itself.

## 3. Pipeline overview

```
            ┌─────────────┐   ┌──────────────────┐   ┌─────────────────┐
  input ──▶ │ Metadata    │──▶│ Perceptual       │──▶│ De-tinny        │──▶ output
  (mp4 /    │ scrubber    │   │ cleaner          │   │ post-process    │
   wav)     │ (Module 1)  │   │ (Module 2)       │   │ (post.py)       │
            └─────────────┘   └──────────────────┘   └─────────────────┘
```

A separate detection path (Audacity plug-ins) can flag or duck flyovers in an
editor. The UI exposes the pipeline as four preset "protection levels."

## 4. Module 1 — Metadata scrubber (`hmd/scrub.py`)

Removes the time/location/device anchors the attack uses for step (b):

- Strips container and per-stream tags: `creation_time`, ISO-6709 GPS
  (`location`), `make`/`model`, `encoder`, handler names, vendor IDs.
- Drops chapters and data/telemetry side-tracks (which can carry GPS).
- Audio and video are **stream-copied** — no re-encode, no quality loss.
- Optional decoy `creation_time` can be written to mislead a time-gated attacker.
- A 0–100 **leak score** (location 50 / time 35 / identity 30 / device 15, capped
  at 100) quantifies exposure before and after. *Identity* (names, accounts, serial
  numbers) was added in 1.1 for photos and documents; phone videos rarely carry it.

## 5. Module 2 — Perceptual cleaner (`hmd/clean.py`)

The core audio defense. It erases the faint tonal evidence while leaving audible
content intact, using psychoacoustic masking.

### 5.1 Masking model
Per STFT frame (2048-pt, 75 % overlap):
- The spectrum is grouped into ~25 Bark critical bands.
- A masking threshold per band is estimated via the Schroeder spreading function
  plus an offset; bins below threshold are, by definition, **inaudible**.
- Bins below the absolute threshold of hearing (Terhardt ATH, referenced to an
  assumed playback SPL) are zeroed.

### 5.2 Substituting the inaudible content
Inaudible bins carry the Doppler evidence. We replace their **magnitude** with the
band's noise-floor level — flattening any faint tonal ridge — and re-phase them.
Phase handling is the subtle part, and we expose it as `phase_mode`:

- **`noise` (default).** Phase is taken from a single *continuous* noise signal's
  STFT. Because that phase is temporally coherent (it comes from one real signal),
  overlap-add reconstructs **smooth broadband comfort noise** — no "musical noise."
  Yet it still *decorrelates* any steady tone, so the tone averages away in a
  long-integration spectrogram. Best overall balance.
- **`random`.** Independent random phase per bin per frame. Also decorrelates, but
  the per-frame jumps produce musical noise that sounds like wind/pops. (Legacy.)
- **`preserve`.** Keep original phase. Cleanest possible sound, but a
  reduced-magnitude steady tone stays *coherent* and can still integrate into a
  spectrogram ridge — so this **weakens** privacy. Offered for comparison and for
  the "cleanest sound" level.

The substitution level is **temporally smoothed** over several frames
(`smooth_frames`, default 7) so the noise bed does not flutter.

### 5.3 Why `preserve` leaks (measured)
On a test clip with a faint 520 Hz tone 24 dB above the local floor:

| phase_mode | tone above floor (after) | low-band frame flutter |
|------------|--------------------------|------------------------|
| original   | 24.0 dB                  | 2.69                   |
| random     | 8.0 dB                   | 2.09                   |
| **noise**  | **10.1 dB**              | **1.77** (smoothest)   |
| preserve   | 23.8 dB (≈ unflattened)  | 1.59                   |

`noise` flattens the tone nearly as well as `random` while being *smoother than the
original recording* — hence it is the default.

## 6. De-tinny post-processing (`hmd/post.py`)

Masked-bin substitution tends to thin the low-mids (voice "body") and brighten the
top, which sounds tinny. `post.warmth()`:
- Measures the original's long-term 1/3-octave magnitude envelope and re-tilts the
  cleaned audio to match it (restores tonal balance), clamped to avoid boosting
  near-silent bands into roars.
- Applies a gentle high-shelf to tame papery hiss.
- Operates on the **broad** spectral envelope only, so it does **not** reintroduce
  the narrow, moving Doppler tone.

## 7. Protection levels (UI presets)

| Level | Name           | Pipeline / parameters                                             | Intent |
|-------|----------------|-------------------------------------------------------------------|--------|
| 1 | Metadata only      | scrub only; audio untouched                                       | No jet present; keep audio pristine |
| 2 | Standard           | scrub + clean(offset 5 dB, SPL 90, phase=noise, smooth 7, warmth 1) | Everyday strong privacy |
| 3 | Cleanest sound     | scrub + clean(offset 8 dB, SPL 95, phase=preserve, warmth 1)      | Best fidelity, ~partial privacy by design |
| 4 | Max privacy        | scrub + clean(offset 2 dB, SPL 80, phase=noise, smooth 9, warmth 1) | Privacy over fidelity |

Level 4's "100 %" is a *goal*, not a measured guarantee.

## 8. Flyover detection — Audacity plug-ins (`audacity/`)

Two Nyquist plug-ins, defensive only (no curve measurement):

- **Label Jet Flyovers** (analyze) — adds a label per detected pass.
- **Jet Flyover Suppressor** (effect) — ducks the audio during each pass via a
  slew-limited gain envelope (`snd-from-array`).

Detection treats a flyover as a **swell**: low-band (sub-split) energy, in 100 ms
blocks, rising a set number of dB **above the clip's median low-band level** and
sustained for a minimum duration. Using the median as a baseline means steady low
tones (a bass note, a droning fan) raise the baseline too and do not trip it — only
departures do. Defaults (4 dB above baseline, 2 s) were tuned on synthetic
flyovers; they are a starting point, not a guarantee, and are **untested inside
Audacity** on this build.

## 9. Module 3 — Photo scrubber, Scrubgnome-Face (`hmd/face.py`)

Still images carry the same anchors as video (where, when, what device) plus a few
extra hazards. Face parses and rewrites the container itself rather than decoding
and re-encoding the picture, so the cleanup is **lossless and pure-stdlib** for the
common formats. That also makes it straightforward to port to the mobile apps.

| Format | Kept | Dropped |
|--------|------|---------|
| **JPEG** | SOI, APP0/JFIF, APP2/ICC, APP14/Adobe, DQT/DHT/SOFn/DRI/SOS + entropy data, EOI | APP1 Exif and XMP (+ extended XMP), APP0/JFXX thumbnails, APP2/MPF, APP3–APP13 incl. APP13 IPTC/Photoshop, APP11 JUMBF/C2PA, APP15, COM, **all bytes after EOI** |
| **PNG** | all critical + colour chunks (IHDR, PLTE, IDAT, iCCP, sRGB, gAMA, cHRM, pHYs…) | tEXt, zTXt, iTXt (incl. XMP), eXIf, tIME, caBX, dSIG, trailing data |
| **WebP** | VP8/VP8L/VP8X/ALPH/ANIM/ANMF/ICCP | EXIF, XMP chunks; VP8X flags fixed; RIFF size recomputed |
| **GIF** | header, palettes, image data, NETSCAPE2.0/ANIMEXTS loop, ICC app block | comment extensions, XMP and other application blocks, trailing data |
| **HEIC/HEIF, AVIF, TIFF** | pixels (orientation baked in), ICC | everything else (re-encoded: HEIF/AVIF q92, TIFF LZW) |

Notes on the less obvious items:

- **Entropy-coded scan parsing.** JPEG segment walking has to step through scan
  data correctly (byte-stuffed `FF00`, restart markers `FFD0–D7`, fill bytes) to
  find the real EOI. Pixel/Samsung *motion photos* append a full MP4 (with its own
  `creation_time`/GPS) after EOI, and Ultra HDR appends a gain-map JPEG that the
  MPF segment points to. Both are dropped.
- **IFD1 thumbnail.** The EXIF preview is generated at capture time, so a cropped
  or redacted photo can still contain the *original* framing in its thumbnail.
- **Orientation.** Dropping EXIF entirely would rotate portrait shots; Face writes
  a 1-entry big-endian TIFF block holding only tag 0x0112 when orientation ≠ 1.
- **Keep dates (opt-in, v1.2).** With `keep_dates=True` the rebuilt block also
  carries DateTime (IFD0) and an Exif sub-IFD with DateTimeOriginal,
  DateTimeDigitized, OffsetTime* and SubSecTime*, copied as ASCII from the source.
  GPS, device, identity, MakerNote, IFD1, XMP and IPTC are still dropped; PNG also
  keeps `tIME`. Re-encoded TIFF keeps one date as IFD0 DateTime (libtiff won't
  write an Exif sub-IFD from Pillow). Residual leak: OffsetTime reveals the UTC
  offset, a coarse location hint.
- **Reporting.** A small defensive TIFF/IFD walker (bounds-checked, loop-guarded)
  reads IFD0 → Exif/GPS sub-IFDs → IFD1; XMP is pattern-scanned for location, time,
  device, identity and edit-history (`stEvt`) properties; IPTC IIM records are read
  from the Photoshop 8BIM 0x0404 resource.
- **Filenames.** `YYYY-MM-DD[ HHMMSS]`-style names (`PXL_20261107_183522`,
  `Screenshot_2026-11-10-…`) are reported as a *time* leak, and the UI offers to
  replace them with `photo_<6 hex>.ext`.

Validated against exiftool on synthetic JPEG/PNG/WebP/GIF/HEIC/TIFF samples
carrying GPS, serials, MakerNote, XMP, IPTC, comments, thumbnails and a motion-photo
trailer. After scrubbing, exiftool reports only Orientation, and decoded pixels are
byte-identical for the four lossless formats.

## 10. Module 4 — Document & audio scrubber, Scrubgnome-File (`hmd/files.py`)

File is a dispatcher. Images go to Face and video goes to Module 1. Everything
else is handled by format:

- **OOXML** (docx/xlsx/pptx and macro/template variants, vsdx). `docProps/core.xml`
  is emptied; Company/Manager/Template/TotalTime/HyperlinkBase/Application/AppVersion
  are removed from `app.xml`; `custom.xml`, thumbnails and `printerSettings/*` are
  deleted along with their relationships and content-type overrides. Person
  attributes (`w:author`, `w15:author`, `w:initials`) and the people lists
  (`word/people.xml` incl. `w15:presenceInfo` userId/providerId, `xl/persons`,
  `ppt/authors.xml`, `p:cmAuthor`, legacy `<author>`) are anonymized to "Author"/"A"
  rather than deleted, so comment references stay valid. Comment and revision dates
  are set to a fixed epoch. `w:rsid*` attributes, `<w:rsids>` and style-level
  `<w:rsid>` are removed: they are per-editing-session IDs that can **link a file to
  its earlier drafts**. `attachedTemplate` and `x15ac:absPath` (both of which
  often contain `C:\Users\<name>`) are removed. Embedded `media/*` images go
  through Face. Bare attribute names such as `displayName` are touched *only* inside
  the people lists, because Excel tables also use `displayName`.
- **ODF.** `meta.xml` reduced to an empty `<office:meta/>`; `dc:creator`/`dc:date`
  in annotations and tracked changes anonymized; `PrinterName`/`PrinterSetup`
  blanked in `settings.xml`; `Thumbnails/` removed (manifest updated); `Pictures/*`
  via Face; `mimetype` re-written first and stored, as the spec requires.
- **PDF** (via pikepdf/qpdf). Info dictionary, catalog XMP, `/PieceInfo` (catalog
  and pages), page-level `/Metadata` and embedded files are removed. Annotation `/T`
  is anonymized and `/M`/`/CreationDate` dropped. Every `DCTDecode` stream is
  passed through Face's JPEG stripper (lossless, so it's valid in place). The file is
  **fully rewritten**, which discards incremental-update revisions that can still
  hold old metadata or deleted text. The trailer `/ID` is deleted and a qpdf static
  ID written instead: qpdf otherwise preserves the original *first* ID, a permanent
  fingerprint that links the clean copy back to the source.
- **RTF / SVG.** `{\info}` group and `{\*\rsidtbl}` removed. SVG: `<metadata>`,
  sodipodi/inkscape docname/docbase/export-filename/version and XML comments removed.
- **EPUB / ZIP.** Members are repacked with a 1980-01-01 timestamp, no extra fields
  (NTFS times, Unix uid/gid) and no archive comment; known member types are
  scrubbed recursively (depth ≤ 3). For EPUB, tool stamps (`dc:contributor`,
  `calibre:*`) are removed and `dcterms:modified` is fixed. The book's own title and
  author are content, so they're kept. Encrypted zips are refused rather than
  half-cleaned.
- **Audio.** `ffmpeg -map 0:a -map_metadata -1 -map_chapters -1` with bitexact
  flags and stream copy. For MP3 it also passes `-id3v2_version 0 -write_id3v1 0`
  so no ID3 frame is written at all. Attached cover art is dropped.

Validated on synthetic docx/xlsx/pptx/odt/pdf/rtf/svg/epub/zip/mp3/m4a/flac/wav
samples. No planted name, username, e-mail, company or path survives a byte search
of the output. Outputs open in LibreOffice, python-docx/openpyxl/python-pptx (Excel
table names intact), pass `qpdf --check`, and exiftool shows no remaining tags.

## 11. Tooling

- **`setup_check.py`** — verifies Python 3.9+, numpy, scipy, Pillow, pillow-heif,
  pikepdf, ffmpeg/ffprobe (+AAC encoder); offers installs across winget/choco/scoop, brew, apt, dnf (EPEL + RPM
  Fusion + CRB on RHEL/Rocky), pacman.
- **`prepare_windows.ps1` + `Launch Scrubgnome.cmd`** — a no-Python-required
  Windows launcher. It self-elevates (one UAC prompt), checks/installs Python
  (python.org silent, all-users, on PATH), numpy/scipy (pip), and ffmpeg (gyan.dev
  build into `Program Files\ffmpeg\bin` + system PATH), streams progress to a dark
  status-bar window on a background worker thread, then **launches the app
  automatically**. `prepare_linux.sh` is the CLI equivalent (distro packages, venv
  fallback).
- **`ui.py`** — a stdlib-only local web server (`127.0.0.1:8765`) with the
  four-level UI, metadata leak table, WAV export for Audacity, in-page player, and
  Twig-voiced tooltips with a plain-language/geek-mode toggle. Version 1.1 adds
  **Photos** and **Files** tabs: multi-file drag-and-drop, per-file before/after leak
  cards, optional date-name renaming, and output to `Cleaned photos/` and
  `Cleaned files/`. Uploads are staged in a temp directory and deleted after each
  scrub.

## 12. Limitations & future work

- **Not a guarantee.** The cleaner reduces, and in testing largely erases, tonal
  evidence, but against an unknown matcher no certainty is claimed.
- **Memory-bound.** The cleaner holds the full audio track in memory.
- **Audacity plug-ins untested in-app** on this build (algorithm validated in
  Python; Nyquist is paren-checked).
- **Windows launcher** has not yet been run on a clean Windows box end-to-end.
- **Photos & files scrub *hidden* data only.** Visible content (a name in the
  text, a street sign or face in the picture, a reflection) is untouched. Face blur
  is a parked idea, not a feature.
- **Office edge cases.** External-link paths in Excel and SharePoint `customXml`
  are reported where recognized but not rewritten. Comments are kept (anonymized),
  not removed. Encrypted/IRM documents and password-protected zips are refused.
- **Re-encoded formats.** HEIC/AVIF/TIFF are re-encoded, so they're not
  bit-lossless the way the JPEG/PNG/WebP/GIF path is.
- **Roadmap modules** (designed, not all built): ML source separation of the
  flyover; a random time-varying pitch/time **curve warper** that corrupts the
  curve while leaving speech intact; **decoy** synthetic Doppler sweeps; and a
  red-team **attack simulator** to measure location error before/after. The
  attack-simulator / curve-measurement component was intentionally **not** built,
  as it is the offensive geolocation capability itself.

---

*Scrubgnome is a personal privacy project. It processes everything locally and
sends nothing anywhere.*
