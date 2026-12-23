"""Scrubgnome-Face - photo metadata scrubber.

What a photo leaks, besides the picture itself:
  * EXIF  - GPS position, capture time + timezone, phone make/model, lens,
            serial numbers, owner name, and an embedded preview thumbnail
            (which can still show the UNCROPPED original after you crop!)
  * XMP   - Adobe/Google side-car data: edit history, document IDs, location
            names, "motion photo" markers
  * IPTC  - newsroom-style captions, by-line, city/country, copyright
  * Comments, PNG text chunks, C2PA/JUMBF "content credentials"
  * Trailing data - Pixel/Samsung "motion photos" append a whole MP4 video
    (with its OWN metadata) after the JPEG ends.

JPEG, PNG, WebP and GIF are cleaned at the byte level: the compressed image
data is copied through untouched, so there is ZERO quality loss. Orientation is
the one tag we keep (in a tiny 1-tag EXIF block) so photos don't end up
sideways. HEIC/HEIF, AVIF and TIFF are re-encoded without metadata (needs
Pillow, plus pillow-heif for HEIC) - visually lossless at the quality used.

keep_dates=True (opt-in) also keeps the EXIF capture dates (DateTimeOriginal,
DateTimeDigitized, DateTime, their OffsetTime*/SubSecTime* partners) in that
same small EXIF block, so photo libraries (Immich, Google Photos, Lightroom)
still sort the timeline. GPS, device, identity, XMP and IPTC still go.

Findings use the same shape as scrub.report(): (category, where, key, value).
"""
import os
import re
import struct
import zlib

IMAGE_EXTS = {".jpg", ".jpeg", ".jpe", ".jfif", ".png", ".webp", ".gif",
              ".heic", ".heif", ".avif", ".tif", ".tiff"}

# ---------------------------------------------------------------- helpers

def sniff(data):
    """Return a short format name from the first bytes, or None."""
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if data[:4] in (b"II*\x00", b"MM\x00*"):
        return "tiff"
    if data[4:8] == b"ftyp":
        brand = data[8:12]
        if brand in (b"avif", b"avis"):
            return "avif"
        if brand in (b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis",
                     b"mif1", b"msf1"):
            return "heic"
    return None


def is_image(path):
    try:
        with open(path, "rb") as f:
            return sniff(f.read(32)) is not None
    except OSError:
        return False


def _short(v, n=90):
    v = str(v).replace("\x00", "").strip()
    return v if len(v) <= n else v[: n - 1] + "…"


# ---------------------------------------------------------------- EXIF (TIFF) parsing

_TYPE_SIZE = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8,
              11: 4, 12: 8, 13: 4}

TIME_TAGS = {0x0132: "DateTime", 0x9003: "DateTimeOriginal",
             0x9004: "DateTimeDigitized", 0x9010: "OffsetTime",
             0x9011: "OffsetTimeOriginal", 0x9012: "OffsetTimeDigitized",
             0x9290: "SubSecTime", 0x9291: "SubSecTimeOriginal",
             0x9292: "SubSecTimeDigitized"}
DEVICE_TAGS = {0x010F: "Make", 0x0110: "Model", 0x0131: "Software",
               0x013C: "HostComputer", 0xA433: "LensMake",
               0xA434: "LensModel", 0x927C: "MakerNote"}
IDENTITY_TAGS = {0x013B: "Artist", 0x8298: "Copyright",
                 0xA430: "CameraOwnerName", 0xA431: "BodySerialNumber",
                 0xA435: "LensSerialNumber", 0xA420: "ImageUniqueID",
                 0x9C9D: "XPAuthor"}
OTHER_TAGS = {0x010E: "ImageDescription", 0x9286: "UserComment",
              0x9C9C: "XPComment", 0x9C9B: "XPTitle", 0x9C9E: "XPKeywords",
              0x9C9F: "XPSubject"}


def parse_tiff(t):
    """Minimal, defensive TIFF/EXIF IFD walker.

    Returns list of (ifd_name, tag, type, value). Follows IFD0 -> IFD1 and the
    Exif/GPS sub-IFDs. Bad offsets and loops are ignored rather than raising.
    """
    if len(t) < 8 or t[:2] not in (b"II", b"MM"):
        return []
    bo = "<" if t[:2] == b"II" else ">"
    out, seen = [], set()

    def u16(o):
        return struct.unpack_from(bo + "H", t, o)[0]

    def u32(o):
        return struct.unpack_from(bo + "I", t, o)[0]

    def value(typ, cnt, raw_off):
        size = _TYPE_SIZE.get(typ, 1) * cnt
        off = raw_off if size <= 4 else u32(raw_off)
        if off + size > len(t) or cnt > 1_000_000:
            return None
        b = t[off: off + size]
        if typ == 2:
            return b.split(b"\x00")[0].decode("latin-1", "replace")
        if typ in (1, 6, 7):
            return b
        if typ in (3, 8):
            vals = struct.unpack(bo + ("H" if typ == 3 else "h") * cnt, b)
        elif typ in (4, 9, 13):
            vals = struct.unpack(bo + ("I" if typ != 9 else "i") * cnt, b)
        elif typ in (5, 10):
            raw = struct.unpack(bo + ("I" if typ == 5 else "i") * (2 * cnt), b)
            vals = tuple((raw[i] / raw[i + 1]) if raw[i + 1] else 0.0
                         for i in range(0, len(raw), 2))
        elif typ == 11:
            vals = struct.unpack(bo + "f" * cnt, b)
        elif typ == 12:
            vals = struct.unpack(bo + "d" * cnt, b)
        else:
            return b
        return vals[0] if cnt == 1 else vals

    def walk(off, name, depth=0):
        if depth > 4 or off in seen or off + 2 > len(t) or off < 8:
            return None
        seen.add(off)
        try:
            n = u16(off)
        except struct.error:
            return None
        if n > 1000 or off + 2 + 12 * n + 4 > len(t):
            return None
        for k in range(n):
            e = off + 2 + 12 * k
            tag, typ, cnt = struct.unpack_from(bo + "HHI", t, e)
            try:
                v = value(typ, cnt, e + 8)
            except struct.error:
                v = None
            out.append((name, tag, typ, v))
            if tag == 0x8769 and isinstance(v, int):
                walk(v, "Exif", depth + 1)
            elif tag == 0x8825 and isinstance(v, int):
                walk(v, "GPS", depth + 1)
        return u32(off + 2 + 12 * n)

    try:
        nxt = walk(u32(4), "IFD0")
        if nxt:
            walk(nxt, "IFD1")
    except struct.error:
        pass
    return out


def _dms(v, ref):
    try:
        d, m, s = v
        x = d + m / 60 + s / 3600
        return -x if ref in ("S", "W") else x
    except (TypeError, ValueError):
        return None


def _decode_xp(v):
    if isinstance(v, (bytes, bytearray)):
        return bytes(v).decode("utf-16-le", "replace").rstrip("\x00")
    if isinstance(v, tuple):
        return bytes(v).decode("utf-16-le", "replace").rstrip("\x00")
    return v


def exif_findings(tiff_bytes, where="EXIF"):
    entries = parse_tiff(tiff_bytes)
    f, gps, settings = [], {}, 0
    for ifd, tag, typ, v in entries:
        if ifd == "GPS":
            gps[tag] = v
            continue
        if ifd == "IFD1":
            if tag == 0x0201:
                f.append(("other", where, "embedded thumbnail",
                          "preview image - can still show the uncropped original"))
            continue
        if tag in (0x8769, 0x8825, 0xA005, 0x0112):   # pointers, orientation
            continue
        if tag in TIME_TAGS:
            f.append(("time", where, TIME_TAGS[tag], _short(v)))
        elif tag in DEVICE_TAGS:
            val = "vendor data blob (%d bytes) - can hold serial numbers" % len(v) \
                if tag == 0x927C and isinstance(v, (bytes, bytearray)) else _short(v)
            f.append(("device", where, DEVICE_TAGS[tag], val))
        elif tag in IDENTITY_TAGS:
            val = _decode_xp(v) if tag == 0x9C9D else v
            f.append(("identity", where, IDENTITY_TAGS[tag], _short(val)))
        elif tag in OTHER_TAGS:
            val = _decode_xp(v) if tag >= 0x9C9B else v
            if isinstance(val, (bytes, bytearray)):
                val = bytes(val[8:] if tag == 0x9286 else val).decode("latin-1", "replace")
            if str(val).strip("\x00 "):
                f.append(("other", where, OTHER_TAGS[tag], _short(val)))
        elif ifd == "Exif":
            settings += 1        # exposure/ISO/etc. (IFD0 layout tags aren't leaks)
    if gps:
        lat = _dms(gps.get(2), gps.get(1))
        lon = _dms(gps.get(4), gps.get(3))
        if lat is not None and lon is not None:
            alt = gps.get(6)
            pos = f"{lat:.5f}, {lon:.5f}" + (f" (alt {alt:.0f} m)" if isinstance(alt, float) else "")
            f.append(("location", where, "GPS position", pos))
        elif any(k in gps for k in (1, 2, 3, 4)):
            f.append(("location", where, "GPS position", "present"))
        if 29 in gps or 7 in gps:
            f.append(("time", where, "GPS date/time", _short(f"{gps.get(29, '')} {gps.get(7, '')}")))
        extra = [k for k in gps if k not in (0, 1, 2, 3, 4, 5, 6, 7, 29)]
        if extra:
            f.append(("location", where, "GPS extras",
                      f"{len(extra)} more GPS fields (speed, direction, method...)"))
    if settings:
        f.append(("other", where, "camera settings",
                  f"{settings} technical tags (exposure, ISO, focal length...)"))
    return f


def exif_orientation(tiff_bytes):
    for ifd, tag, typ, v in parse_tiff(tiff_bytes):
        if ifd == "IFD0" and tag == 0x0112 and isinstance(v, int) and 1 <= v <= 8:
            return v
    return 1


def exif_dates(tiff_bytes):
    """{tag: text} for the TIME_TAGS found in IFD0 / Exif (GPS time not included)."""
    out = {}
    for ifd, tag, typ, v in parse_tiff(tiff_bytes):
        if ifd in ("IFD0", "Exif") and tag in TIME_TAGS and isinstance(v, str):
            v = v.replace("\x00", "").strip()
            if v and len(v) <= 64:
                out[tag] = v
    return out


def _ifd_bytes(entries, start):
    """Big-endian IFD at offset `start`: count, entries, next=0, then out-of-line data."""
    entries = sorted(entries)
    data_off = start + 2 + 12 * len(entries) + 4
    head, data = [struct.pack(">H", len(entries))], b""
    for tag, typ, cnt, raw in entries:
        if len(raw) <= 4:
            head.append(struct.pack(">HHI", tag, typ, cnt) + raw.ljust(4, b"\x00"))
        else:
            head.append(struct.pack(">HHII", tag, typ, cnt, data_off + len(data)))
            data += raw + (b"\x00" if len(raw) & 1 else b"")
    head.append(b"\x00\x00\x00\x00")
    return b"".join(head) + data


def minimal_exif(orientation, dates=None):
    """A tiny big-endian TIFF block: Orientation, plus capture dates if given."""
    def asc(v):
        raw = v.encode("latin-1", "replace") + b"\x00"
        return (2, len(raw), raw)
    ifd0, sub = [], []
    if orientation != 1 or not dates:
        ifd0.append((0x0112, 3, 1, struct.pack(">H", orientation)))
    for tag, v in (dates or {}).items():
        (ifd0 if tag == 0x0132 else sub).append((tag,) + asc(v))
    if sub:
        ifd0.append((0x8769, 4, 1, b"\x00\x00\x00\x00"))       # placeholder
    size0 = len(_ifd_bytes(ifd0, 8))
    if sub:
        ifd0 = [e if e[0] != 0x8769 else (0x8769, 4, 1, struct.pack(">I", 8 + size0))
                for e in ifd0]
    out = b"MM\x00\x2a\x00\x00\x00\x08" + _ifd_bytes(ifd0, 8)
    if sub:
        out += _ifd_bytes(sub, 8 + size0)
    return out


# ---------------------------------------------------------------- XMP / IPTC

_XMP_RE = re.compile(rb"<x:xmpmeta.*?</x:xmpmeta>", re.S)
_XMP_ATTR = re.compile(r'\b([A-Za-z][\w.-]*):([A-Za-z][\w.-]*)="([^"]*)"')
_XMP_ELEM = re.compile(r"<([A-Za-z][\w.-]*):([A-Za-z][\w.-]*)(?:\s[^>]*)?>([^<]+)</\1:\2>")
_XMP_SKIP_NS = {"xmlns", "rdf", "x", "xml", "stEvt", "stRef"}


def _xmp_cat(prefix, name):
    k = f"{prefix}:{name}".lower()
    if re.search(r"gps|latitude|longitude|altitude|location|city|state|country|sublocation|province", k):
        return "location"
    if re.search(r"creator\b|author|owner|by-?line|rights|copyright|serial|usage|credit|marked", k):
        return "identity"
    if re.search(r"date|time|when", k):
        return "time"
    if re.search(r"make|model|lens|creatortool|software|agent|camera", k):
        return "device"
    return "other"


def xmp_findings(xmp_text, where="XMP"):
    f, seen = [], set()
    hist = len(re.findall(r"stEvt:action", xmp_text))
    for rx in (_XMP_ATTR, _XMP_ELEM):
        for m in rx.finditer(xmp_text):
            p, n, v = m.group(1), m.group(2), m.group(3).strip()
            if p in _XMP_SKIP_NS or not v or (p, n) in seen:
                continue
            seen.add((p, n))
            if p in ("GCamera", "Camera") and re.search(r"MotionPhoto|MicroVideo", n):
                f.append(("other", where, f"{p}:{n}", "motion photo (hidden video attached)"))
                continue
            f.append((_xmp_cat(p, n), where, f"{p}:{n}", _short(v)))
    # rdf:li list values (dc:creator, dc:rights...) - grab the parent name
    for m in re.finditer(r"<([A-Za-z][\w.-]*):([A-Za-z][\w.-]*)(?:\s[^>]*)?>\s*<rdf:(?:Seq|Bag|Alt)>(.*?)</rdf:", xmp_text, re.S):
        p, n = m.group(1), m.group(2)
        vals = re.findall(r"<rdf:li[^>]*>([^<]*)</rdf:li>", m.group(3))
        if vals and (p, n) not in seen and p not in _XMP_SKIP_NS:
            seen.add((p, n))
            f.append((_xmp_cat(p, n), where, f"{p}:{n}", _short("; ".join(vals))))
    if hist:
        f.append(("time", where, "edit history", f"{hist} saved edit steps (with timestamps + app names)"))
    return f


IPTC_NAMES = {5: ("other", "ObjectName"), 25: ("other", "Keywords"),
              55: ("time", "DateCreated"), 60: ("time", "TimeCreated"),
              62: ("time", "DigitalCreationDate"), 63: ("time", "DigitalCreationTime"),
              80: ("identity", "By-line"), 85: ("identity", "By-lineTitle"),
              90: ("location", "City"), 92: ("location", "Sublocation"),
              95: ("location", "Province-State"), 100: ("location", "CountryCode"),
              101: ("location", "Country"), 110: ("identity", "Credit"),
              115: ("identity", "Source"), 116: ("identity", "Copyright"),
              118: ("identity", "Contact"), 120: ("other", "Caption"),
              122: ("identity", "Writer-Editor")}


def iptc_findings(app13_payload, where="IPTC"):
    f = []
    data = app13_payload
    i = data.find(b"\x1c\x02")
    while 0 <= i and i + 5 <= len(data) and data[i] == 0x1C:
        rec, ds = data[i + 1], data[i + 2]
        ln = struct.unpack(">H", data[i + 3: i + 5])[0]
        val = data[i + 5: i + 5 + ln]
        if rec == 2 and ds in IPTC_NAMES:
            cat, name = IPTC_NAMES[ds]
            f.append((cat, where, name, _short(val.decode("utf-8", "replace"))))
        i += 5 + ln
    if not f and b"8BIM" in data:
        f.append(("other", where, "Photoshop resources", "editor data block"))
    return f


# ---------------------------------------------------------------- JPEG

_SOF = set(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}


def jpeg_segments(b):
    """Yield (marker, start, end, payload). Ends with ('EOI', ...).

    SOS segments include their entropy-coded data. Anything after EOI is
    returned as marker 'TRAIL'.
    """
    if b[:2] != b"\xff\xd8":
        raise ValueError("not a JPEG")
    segs = [(0xD8, 0, 2, b"")]
    i, n = 2, len(b)
    while i < n:
        if b[i] != 0xFF:
            raise ValueError(f"corrupt JPEG at byte {i}")
        while i < n and b[i] == 0xFF:
            i += 1
        if i >= n:
            break
        m = b[i]
        start = i - 1
        i += 1
        if m == 0xD9:
            segs.append((0xD9, start, i, b""))
            if i < n:
                segs.append(("TRAIL", i, n, b[i:]))
            return segs
        if 0xD0 <= m <= 0xD7 or m == 0x01:
            segs.append((m, start, i, b""))
            continue
        if i + 2 > n:
            raise ValueError("truncated JPEG")
        ln = (b[i] << 8) | b[i + 1]
        end = i + ln
        payload = b[i + 2: end]
        if m == 0xDA:
            j = end
            while True:
                j = b.find(b"\xff", j)
                if j < 0 or j + 1 >= n:
                    j = n
                    break
                nx = b[j + 1]
                if nx == 0x00 or 0xD0 <= nx <= 0xD7:
                    j += 2
                    continue
                if nx == 0xFF:
                    j += 1
                    continue
                break
            end = j
        segs.append((m, start, end, payload))
        i = end
    return segs


def _app_kind(m, payload):
    if not isinstance(m, int):
        # "TRAIL" (data after the image end) is not a marker
        return None
    if m == 0xE0 and payload[:5] == b"JFIF\x00":
        return "jfif"
    if m == 0xE0 and payload[:5] == b"JFXX\x00":
        return "jfxx"
    if m == 0xE1 and payload[:6] == b"Exif\x00\x00":
        return "exif"
    if m == 0xE1 and payload[:29] == b"http://ns.adobe.com/xap/1.0/\x00":
        return "xmp"
    if m == 0xE1 and payload.startswith(b"http://ns.adobe.com/xmp/extension/"):
        return "xmpext"
    if m == 0xE2 and payload[:12] == b"ICC_PROFILE\x00":
        return "icc"
    if m == 0xE2 and payload[:4] == b"MPF\x00":
        return "mpf"
    if m == 0xED:
        return "iptc"
    if m == 0xEB:
        return "jumbf"
    if m == 0xEE and payload[:5] == b"Adobe":
        return "adobe"
    if m == 0xFE:
        return "comment"
    if 0xE0 <= m <= 0xEF:
        return "app%d" % (m - 0xE0)
    return None


def jpeg_report(b):
    f = []
    for m, s, e, p in jpeg_segments(b):
        if m == "TRAIL":
            if len(p.strip(b"\x00")) == 0:
                continue
            what = "hidden video (motion photo)" if b"ftyp" in p[:64] or b"ftypmp4" in p \
                else "extra image (HDR gain map / depth)" if p[:2] == b"\xff\xd8" \
                else "unknown data"
            f.append(("other", "after image end", "trailing data", f"{len(p):,} bytes - {what}"))
            continue
        k = _app_kind(m, p)
        if k == "exif":
            f += exif_findings(p[6:])
        elif k in ("xmp", "xmpext"):
            f += xmp_findings(p.decode("utf-8", "replace"))
        elif k == "iptc":
            f += iptc_findings(p)
        elif k == "mpf":
            f.append(("other", "MPF", "multi-picture index", "points at extra images stored in the file"))
        elif k == "jumbf":
            f.append(("device", "C2PA/JUMBF", "content credentials",
                      "signed capture/edit record (device, app, sometimes time)"))
        elif k == "comment":
            f.append(("other", "JPEG comment", "comment", _short(p.decode("latin-1", "replace"))))
        elif k == "jfxx":
            f.append(("other", "JFXX", "embedded thumbnail", "preview image"))
        elif k and k.startswith("app") and k != "app0":
            f.append(("other", k.upper(), "vendor block", f"{len(p)} bytes"))
    return f


def jpeg_strip(b, keep_orientation=True, keep_dates=False):
    """Return metadata-free JPEG bytes (image data copied byte-for-byte)."""
    segs = jpeg_segments(b)
    orient, dates = 1, {}
    for m, s, e, p in segs:
        if _app_kind(m, p) == "exif":
            orient = exif_orientation(p[6:])
            dates = exif_dates(p[6:]) if keep_dates else {}
            break
    if not keep_orientation:
        orient = 1
    out = [b"\xff\xd8"]
    exif_done = not (orient != 1 or dates)

    def put_exif():
        tiff = b"Exif\x00\x00" + minimal_exif(orient, dates)
        out.append(b"\xff\xe1" + struct.pack(">H", len(tiff) + 2) + tiff)

    for idx, (m, s, e, p) in enumerate(segs):
        if m in (0xD8, "TRAIL"):
            continue
        k = _app_kind(m, p) if isinstance(m, int) else None
        if k == "jfif":
            out.append(b[s:e])
            continue
        if not exif_done and k is None:          # first non-APP marker
            put_exif()
            exif_done = True
        if k in ("icc", "adobe"):
            out.append(b[s:e])
        elif k is not None:                      # every other APPn / COM
            continue
        else:
            out.append(b[s:e])
        if m == 0xD9:
            break
    return b"".join(out)


# ---------------------------------------------------------------- PNG

def _png_chunks(b):
    i = 8
    while i + 8 <= len(b):
        ln, typ = struct.unpack(">I4s", b[i:i + 8])
        data = b[i + 8: i + 8 + ln]
        yield typ, data, b[i: i + 12 + ln]
        i += 12 + ln
        if typ == b"IEND":
            if i < len(b) and b[i:].strip(b"\x00"):
                yield b"TRAIL", b[i:], b""
            return


PNG_DROP = {b"tEXt", b"zTXt", b"iTXt", b"eXIf", b"tIME", b"caBX", b"dSIG"}


def _png_text(typ, data):
    try:
        if typ == b"tEXt":
            k, v = data.split(b"\x00", 1)
            return k.decode("latin-1"), v.decode("latin-1", "replace")
        if typ == b"zTXt":
            k, rest = data.split(b"\x00", 1)
            return k.decode("latin-1"), zlib.decompress(rest[1:]).decode("latin-1", "replace")
        if typ == b"iTXt":
            k, rest = data.split(b"\x00", 1)
            comp, _meth = rest[0], rest[1]
            _lang, rest = rest[2:].split(b"\x00", 1)
            _tk, txt = rest.split(b"\x00", 1)
            if comp:
                txt = zlib.decompress(txt)
            return k.decode("latin-1"), txt.decode("utf-8", "replace")
    except Exception:
        pass
    return "?", ""


def png_report(b):
    f = []
    for typ, data, _raw in _png_chunks(b):
        if typ in (b"tEXt", b"zTXt", b"iTXt"):
            k, v = _png_text(typ, data)
            if k == "XML:com.adobe.xmp":
                f += xmp_findings(v)
            elif k.lower().startswith("raw profile type exif"):
                f.append(("other", "PNG text", k, "hex-encoded EXIF block (ImageMagick)"))
            else:
                kl = k.lower()
                cat = ("identity" if kl in ("author", "copyright", "disclaimer", "source")
                       else "time" if "time" in kl or "date" in kl
                       else "device" if kl in ("software", "source") else "other")
                f.append((cat, "PNG text", k, _short(v)))
        elif typ == b"eXIf":
            f += exif_findings(data)
        elif typ == b"tIME":
            y, mo, d, h, mi, s = struct.unpack(">HBBBBB", data[:7])
            f.append(("time", "PNG", "tIME (last modified)", f"{y:04}-{mo:02}-{d:02} {h:02}:{mi:02}:{s:02}"))
        elif typ in (b"caBX",):
            f.append(("device", "C2PA", "content credentials", "signed capture/edit record"))
        elif typ == b"TRAIL":
            f.append(("other", "after image end", "trailing data", f"{len(data):,} bytes"))
    return f


def _png_chunk(typ, data):
    return struct.pack(">I", len(data)) + typ + data + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)


def png_strip(b, keep_orientation=True, keep_dates=False):
    out = [b[:8]]
    orient, dates = 1, {}
    for typ, data, _raw in _png_chunks(b):
        if typ == b"eXIf":
            orient = exif_orientation(data) if keep_orientation else 1
            dates = exif_dates(data) if keep_dates else {}
    need = orient != 1 or bool(dates)
    for typ, data, raw in _png_chunks(b):
        if typ == b"TRAIL" or (typ in PNG_DROP and not (keep_dates and typ == b"tIME")):
            continue
        if typ == b"IDAT" and need:
            out.append(_png_chunk(b"eXIf", minimal_exif(orient, dates)))
            need = False
        out.append(raw)
    return b"".join(out)


# ---------------------------------------------------------------- WebP

def _riff_chunks(b):
    i = 12
    while i + 8 <= len(b):
        fourcc, ln = b[i:i + 4], struct.unpack("<I", b[i + 4:i + 8])[0]
        yield fourcc, b[i + 8: i + 8 + ln], b[i: i + 8 + ln + (ln & 1)]
        i += 8 + ln + (ln & 1)


def webp_report(b):
    f = []
    for cc, data, _ in _riff_chunks(b):
        if cc == b"EXIF":
            f += exif_findings(data[6:] if data[:6] == b"Exif\x00\x00" else data)
        elif cc == b"XMP ":
            f += xmp_findings(data.decode("utf-8", "replace"))
    return f


def webp_strip(b, keep_orientation=True, keep_dates=False):
    orient, dates = 1, {}
    for cc, data, _ in _riff_chunks(b):
        if cc == b"EXIF":
            t = data[6:] if data[:6] == b"Exif\x00\x00" else data
            orient = exif_orientation(t) if keep_orientation else 1
            dates = exif_dates(t) if keep_dates else {}
    need = orient != 1 or bool(dates)
    body = []
    for cc, data, raw in _riff_chunks(b):
        if cc in (b"EXIF", b"XMP "):
            continue
        if cc == b"VP8X":
            flags = data[0] & ~0x0C           # clear EXIF (0x08) + XMP (0x04)
            if need:
                flags |= 0x08
            raw = b"VP8X" + struct.pack("<I", len(data)) + bytes([flags]) + data[1:]
        body.append(raw)
    if need and any(r[:4] == b"VP8X" for r in body):
        ex = minimal_exif(orient, dates)
        body.append(b"EXIF" + struct.pack("<I", len(ex)) + ex + (b"\x00" if len(ex) & 1 else b""))
    payload = b"WEBP" + b"".join(body)
    return b"RIFF" + struct.pack("<I", len(payload)) + payload


# ---------------------------------------------------------------- GIF

def _gif_walk(b):
    """Yield (kind, raw_bytes) blocks. kind: header, ext:<label>:<appid>, image, trailer."""
    flags = b[10]
    i = 13 + (3 * (2 << (flags & 7)) if flags & 0x80 else 0)
    yield "header", b[:i]
    n = len(b)
    while i < n:
        t = b[i]
        if t == 0x3B:
            yield "trailer", b[i:i + 1]
            if b[i + 1:].strip(b"\x00"):
                yield "trail", b[i + 1:]
            return
        start = i
        if t == 0x21:
            label = b[i + 1]
            i += 2
            first = b[i + 1: i + 1 + b[i]] if i < n else b""
            while i < n and b[i]:
                i += 1 + b[i]
            i += 1
            appid = first[:11].decode("latin-1", "replace") if label == 0xFF else ""
            yield f"ext:{label:02X}:{appid}", b[start:i]
        elif t == 0x2C:
            fl = b[i + 9]
            i += 10 + (3 * (2 << (fl & 7)) if fl & 0x80 else 0)
            i += 1                                  # LZW min code size
            while i < n and b[i]:
                i += 1 + b[i]
            i += 1
            yield "image", b[start:i]
        else:
            raise ValueError(f"corrupt GIF at byte {i}")


_GIF_KEEP_APPS = ("NETSCAPE2.0", "ANIMEXTS1.0", "ICCRGBG1012")


def gif_report(b):
    f = []
    for kind, raw in _gif_walk(b):
        if kind.startswith("ext:FE"):
            txt = b"".join(raw[i + 1: i + 1 + raw[i]] for i in _subblock_offsets(raw, 2))
            f.append(("other", "GIF", "comment", _short(txt.decode("latin-1", "replace"))))
        elif kind.startswith("ext:FF"):
            app = kind.split(":", 2)[2]
            if app.startswith("XMP DataXMP"):
                f += xmp_findings(raw.decode("utf-8", "replace"))
            elif not app.startswith(_GIF_KEEP_APPS):
                f.append(("other", "GIF", "application block", app.strip()))
        elif kind == "trail":
            f.append(("other", "after image end", "trailing data", f"{len(raw):,} bytes"))
    return f


def _subblock_offsets(raw, i):
    while i < len(raw) and raw[i]:
        yield i
        i += 1 + raw[i]


def gif_strip(b, keep_orientation=True, keep_dates=False):   # GIF has no dates
    out = []
    for kind, raw in _gif_walk(b):
        if kind == "trail" or kind.startswith("ext:FE"):
            continue
        if kind.startswith("ext:FF") and not kind.split(":", 2)[2].startswith(_GIF_KEEP_APPS):
            continue
        out.append(raw)
    return b"".join(out)


# ---------------------------------------------------------------- re-encoded formats

def _pil_open(path):
    from PIL import Image
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
    except ImportError:
        pass
    return Image.open(path)


def pil_report(path, fmt):
    f = []
    try:
        im = _pil_open(path)
    except Exception as e:
        return [("other", fmt.upper(), "unreadable", f"needs Pillow{' + pillow-heif' if fmt == 'heic' else ''}: {e}")]
    info = getattr(im, "info", {}) or {}
    ex = info.get("exif")
    if fmt == "tiff":
        with open(path, "rb") as fh:
            f += exif_findings(fh.read(), "TIFF tags")
    elif ex:
        f += exif_findings(ex[6:] if ex[:6] == b"Exif\x00\x00" else ex)
    xmp = info.get("xmp") or info.get("XML:com.adobe.xmp")
    if xmp:
        f += xmp_findings(xmp.decode("utf-8", "replace") if isinstance(xmp, bytes) else xmp)
    return f


def _pil_dates(im):
    try:
        ex = im.getexif()
        d = {t: ex.get(t) for t in (0x0132,)}
        sub = ex.get_ifd(0x8769)
        d.update({t: sub.get(t) for t in TIME_TAGS if t != 0x0132})
    except Exception:
        return {}
    return {t: str(v).replace("\x00", "").strip() for t, v in d.items()
            if isinstance(v, str) and v.strip() and len(v) <= 64}


def pil_strip(src, dst, fmt, keep_dates=False):
    from PIL import Image, ImageOps
    im = _pil_open(src)
    dates = _pil_dates(im) if keep_dates else {}
    frames = []
    try:
        n = getattr(im, "n_frames", 1)
    except Exception:
        n = 1
    for k in range(n):
        im.seek(k)
        clean = ImageOps.exif_transpose(im.copy())   # bake rotation in, then drop tags
        clean.info = {}
        clean._exif = None
        frames.append(clean)
    icc = im.info.get("icc_profile")
    kw = {"icc_profile": icc} if icc else {}
    if dates and fmt == "tiff":   # libtiff won't take an Exif sub-IFD; keep one date in IFD0
        best = dates.get(0x9003) or dates.get(0x9004) or dates.get(0x0132)
        kw["tiffinfo"] = {0x0132: best}
    elif dates:          # rotation is baked into the pixels, so orientation stays 1
        kw["exif"] = b"Exif\x00\x00" + minimal_exif(1, dates)
    if fmt == "heic":
        import pillow_heif
        pillow_heif.register_heif_opener()
        frames[0].save(dst, format="HEIF", quality=92, save_all=len(frames) > 1,
                       append_images=frames[1:], **kw)
    elif fmt == "avif":
        frames[0].save(dst, format="AVIF", quality=92, **kw)
    else:
        frames[0].save(dst, format="TIFF", compression="tiff_lzw", save_all=len(frames) > 1,
                       append_images=frames[1:], **kw)


# ---------------------------------------------------------------- public API

_BYTE_REPORT = {"jpeg": jpeg_report, "png": png_report, "webp": webp_report, "gif": gif_report}
_BYTE_STRIP = {"jpeg": jpeg_strip, "png": png_strip, "webp": webp_strip, "gif": gif_strip}


def report(path):
    with open(path, "rb") as fh:
        b = fh.read()
    fmt = sniff(b[:32])
    if fmt is None:
        raise ValueError("not a supported image (JPEG, PNG, WebP, GIF, HEIC, AVIF, TIFF)")
    f = _BYTE_REPORT[fmt](b) if fmt in _BYTE_REPORT else pil_report(path, fmt)
    return f + filename_findings(path)


def strip_bytes(b, keep_orientation=True, keep_dates=False):
    """In-memory lossless strip for byte-level formats; returns (new_bytes, fmt) or (b, None)."""
    fmt = sniff(b[:32])
    if fmt in _BYTE_STRIP:
        try:
            return _BYTE_STRIP[fmt](b, keep_orientation, keep_dates), fmt
        except (ValueError, IndexError, struct.error):
            return b, None
    return b, None


def scrub(src, dst, keep_orientation=True, keep_dates=False):
    """Write a metadata-free copy of `src` to `dst`; returns report(dst).

    keep_dates=True keeps the EXIF capture dates (for photo-library timelines).
    """
    with open(src, "rb") as fh:
        b = fh.read()
    fmt = sniff(b[:32])
    if fmt in _BYTE_STRIP:
        with open(dst, "wb") as fh:
            fh.write(_BYTE_STRIP[fmt](b, keep_orientation, keep_dates))
    elif fmt in ("heic", "avif", "tiff"):
        pil_strip(src, dst, fmt, keep_dates)
    else:
        raise ValueError("not a supported image")
    return report(dst)


# ---------------------------------------------------------------- filenames

_STAMP = re.compile(r"(?<!\d)(19|20)\d{2}[-_.]?[01]\d[-_.]?[0-3]\d(?:[ _T.-]*(?:at[ _])?[0-2]\d[-_.:]?[0-5]\d(?:[-_.:]?[0-5]\d)?)?")


def filename_findings(path):
    name = os.path.basename(path)
    m = _STAMP.search(name)
    return [("time", "file name", "date in name", m.group(0))] if m else []


def neutral_name(path, tag="scrubbed"):
    """`PXL_20261107_183522.jpg` -> `photo_3f9a1c.jpg` (random, no date)."""
    ext = os.path.splitext(path)[1].lower()
    return f"{tag}_{os.urandom(3).hex()}{ext}"
