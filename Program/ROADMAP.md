# Scrubgnome family — roadmap

Maintained by **kultrshok** · generated with AI · November 2026

Scrubgnome is splitting into a small family of tools. They all share one idea (strip
the hidden "where / when / who / what device" data before you share something) and one
mascot, Twig.

| Branch | What it scrubs | Desktop | Mobile |
|--------|----------------|---------|--------|
| **Scrubgnome** (video) | video + audio tags, Doppler/aircraft tones | ✅ v1.0 (Videos tab) | ✅ *Away from Home* (metadata + tone warning) |
| **Scrubgnome-Face** | photo metadata | ✅ v1.1 (Photos tab, `hmd/face.py`) | ✅ Android app + iPhone web app |
| **Scrubgnome-File** | documents, PDFs, archives, audio tags | ✅ v1.1 (Files tab, `hmd/files.py`) | ✅ Android app + iPhone web app |

The desktop app is the "everything" edition. Each mobile app does one job well, right
on the phone that made the file.

---

## Phase 1 — desktop (done in v1.1)

- `hmd/face.py`: lossless JPEG/PNG/WebP/GIF strip; HEIC/AVIF/TIFF re-encode;
  orientation kept; date-in-filename detection.
- `hmd/files.py`: OOXML, ODF, PDF, RTF, SVG, EPUB/ZIP, audio; recursive; reuses Face
  for embedded pictures.
- UI: Photos / Files tabs, batch drag-and-drop, before/after cards, rename option.
- Prereqs: pillow, pillow-heif, pikepdf added to both launchers and `setup_check.py`.

**v1.2 (Dec 2026):** opt-in *Keep the date taken* for photos (UI tick box,
`hmd.py photo ... --keep-dates`, folder-tree mode), for scrubbing a library before
Immich.

**v1.3 (Dec 2026):** fix: JPEGs with extra data after the image (motion photos,
gain maps) and no EXIF crashed the photo scrub. Found on 99 of 39,000 Takeout photos.

**To do before release:** test on the Windows PC (launcher installs the three new
libraries), real Pixel/iPhone photos, and real Word/Excel files from Office 365.

## Phase 2 — Scrubgnome-Face mobile (released)

Copy the *Away from Home* pattern: its own GitHub repo, an Android app built by
GitHub Actions, and a PWA on GitHub Pages for iPhone.

- **Android** (Kotlin/Java, no INTERNET permission). Accept photos from the share
  sheet (`ACTION_SEND` / `ACTION_SEND_MULTIPLE`, `image/*`), scrub, then share
  onward or save to `Pictures/Scrubgnome`. Port `face.py`'s byte-level JPEG/PNG/WebP
  strip directly (it's plain byte parsing, with no libraries needed). HEIC: Android
  10+ can decode it; re-encode to HEIC via `HeifWriter` or offer JPEG.
- **iPhone web app**: a JS port of the same parsers in a Web Worker, offline via
  service worker, locked with a strict CSP (`connect-src 'none'`) like AFH. iOS
  hands HEIC to Safari as JPEG when picked from Photos in "Most Compatible" mode;
  otherwise decode through `createImageBitmap` and re-encode.
- Before/after leak list + Twig voice, same categories and scoring as desktop.
- Shared test vectors: reuse the desktop's synthetic samples so both ports must
  match `face.py` byte-for-byte on the lossless formats.

## Phase 3 — Scrubgnome-File mobile (released)

Same shape, after Face ships.

- **Android**: OOXML/ODF/EPUB via `java.util.zip` + the same regex/XML rules as
  `files.py`; PDF via PdfBox-Android (Apache-2.0) with full rewrite; audio tags via
  `MediaExtractor`/`MediaMuxer` remux (as AFH does for video).
- **iPhone web app**: zip formats via `DecompressionStream`/`CompressionStream`
  (no library); PDF via pdf-lib (MIT) full save; MP3/FLAC/M4A tags parsed and
  dropped in JS. Scope v1 to Office, PDF and MP3/M4A if the web version gets heavy.

## Parked (work on later, maybe never)

- **Face blur** — find faces in a photo and blur them, on-device. A shiny idea for
  later; not planned.

## Notes

- Each mobile app needs its own Android `applicationId`. They can be signed with
  the existing AFH release key or a new one; keep whichever key is used safe, since
  updates must be signed with the same key forever.
- Everything stays local, no analytics, MIT licensed, authored as kultrshok.
