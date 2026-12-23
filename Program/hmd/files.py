"""Scrubgnome-File - document, archive and audio metadata scrubber.

Documents remember far more than the words in them:
  * Office (docx/xlsx/pptx...) - author, "last modified by", company, total
    editing time, template path (often C:\\Users\\<you>\\...), comment and
    tracked-change author names + timestamps, account IDs/e-mails in
    people.xml, printer names, revision IDs that link drafts together, a
    preview thumbnail, and every pasted photo's own EXIF/GPS.
  * OpenDocument (odt/ods/odp/odg) - same story in meta.xml, annotations,
    tracked changes, printer settings and Thumbnails/.
  * PDF - Info dictionary (Author/Creator/Producer/dates), XMP, document IDs,
    annotation authors, embedded attachments, app private data, older saved
    revisions still inside the file, and EXIF inside embedded JPEG photos.
  * RTF / SVG - {\\info} block; editor paths, docnames and <metadata>.
  * EPUB / ZIP - zip timestamps, OS owner fields, comments; tool stamps.
  * Audio (mp3/m4a/flac/wav/ogg/opus...) - tags, encoder, cover art,
    chapters, recording dates and locations.

Images are handed to face.py and videos to scrub.py, so this module is the
"scrub anything" front door. Findings: (category, where, key, value).
"""
import io
import os
import re
import zipfile

from . import face

OOXML_EXTS = {".docx", ".docm", ".dotx", ".dotm", ".xlsx", ".xlsm", ".xltx",
              ".xltm", ".pptx", ".pptm", ".potx", ".potm", ".ppsx", ".ppsm",
              ".vsdx"}
ODF_EXTS = {".odt", ".ods", ".odp", ".odg", ".ott", ".ots", ".otp", ".otg", ".odf"}
AUDIO_EXTS = {".mp3", ".m4a", ".aac", ".flac", ".wav", ".ogg", ".oga", ".opus",
              ".wma", ".aif", ".aiff", ".alac", ".m4b"}
VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".3gp"}
OTHER_EXTS = {".pdf", ".rtf", ".svg", ".epub", ".zip"}
SUPPORTED = OOXML_EXTS | ODF_EXTS | AUDIO_EXTS | VIDEO_EXTS | OTHER_EXTS | face.IMAGE_EXTS

ANON = "Author"            # what author names become
ANON_INITIALS = "A"
FIXED_DATE = "2000-01-01T00:00:00Z"
ZIP_DATE = (1980, 1, 1, 0, 0, 0)


def kind(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in face.IMAGE_EXTS or face.is_image(path):
        return "image"
    if ext in OOXML_EXTS:
        return "ooxml"
    if ext in ODF_EXTS:
        return "odf"
    if ext in AUDIO_EXTS:
        return "audio"
    if ext in VIDEO_EXTS:
        return "video"
    with open(path, "rb") as fh:
        head = fh.read(8)
    if ext == ".pdf" or head[:5] == b"%PDF-":
        return "pdf"
    if ext == ".rtf" or head[:5] == b"{\\rtf":
        return "rtf"
    if ext == ".svg":
        return "svg"
    if ext == ".epub":
        return "epub"
    if ext == ".zip" or head[:4] == b"PK\x03\x04":
        return "zip"
    return None


def _s(v, n=90):
    return face._short(v, n)


def _x(text):
    """Unescape the few XML entities we display."""
    return (text.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
            .replace("&apos;", "'").replace("&amp;", "&"))


# ======================================================================= ZIP plumbing

def _read_zip(path_or_bytes):
    src = io.BytesIO(path_or_bytes) if isinstance(path_or_bytes, bytes) else path_or_bytes
    with zipfile.ZipFile(src) as z:
        if any(i.flag_bits & 0x1 for i in z.infolist()):
            raise ValueError("password-protected zip - can't scrub inside it")
        return [(i, z.read(i)) for i in z.infolist()], z.comment


def _write_zip(members, dst, stored_first=None):
    """Repack with neutral timestamps, no OS owner/extra fields, no comment."""
    with zipfile.ZipFile(dst, "w") as z:
        order = sorted(members, key=lambda m: m[0] != stored_first) if stored_first else members
        for name, data in order:
            zi = zipfile.ZipInfo(name, ZIP_DATE)
            zi.create_system = 0
            zi.external_attr = 0
            zi.compress_type = zipfile.ZIP_STORED if name == stored_first else zipfile.ZIP_DEFLATED
            z.writestr(zi, data)


def _zip_findings(infos, comment, where="zip"):
    f = []
    dates = sorted({i.date_time for i in infos if i.date_time != ZIP_DATE})
    if dates:
        d0, d1 = dates[0], dates[-1]
        f.append(("time", where, "file timestamps",
                  "%04d-%02d-%02d .. %04d-%02d-%02d" % (d0[:3] + d1[:3])))
    if any(i.extra for i in infos):
        f.append(("identity", where, "extra fields", "OS owner IDs / precise file times"))
    if comment:
        f.append(("other", where, "zip comment", _s(comment.decode("latin-1", "replace"))))
    return f


def _scrub_member_image(name, data, findings, where):
    new, fmt = face.strip_bytes(data)
    if fmt and new != data:
        try:
            hits = face._BYTE_REPORT[fmt](data)
        except Exception:
            hits = []
        if hits:
            cats = sorted({h[0] for h in hits})
            findings.append((max(cats, key=_rank), where, os.path.basename(name),
                             f"embedded picture metadata ({', '.join(cats)})"))
    return new


def _rank(cat):
    return {"location": 4, "identity": 3, "time": 2, "device": 1}.get(cat, 0)


# ======================================================================= OOXML

_CORE_FIELDS = {
    "dc:creator": "identity", "cp:lastModifiedBy": "identity",
    "dcterms:created": "time", "dcterms:modified": "time", "cp:lastPrinted": "time",
    "cp:revision": "other", "dc:title": "other", "dc:subject": "other",
    "cp:keywords": "other", "dc:description": "other", "cp:category": "other",
    "cp:contentStatus": "other", "dc:identifier": "other", "dc:language": "other",
}
_APP_FIELDS = {"Company": "identity", "Manager": "identity", "Application": "device",
               "AppVersion": "device", "Template": "identity", "TotalTime": "time",
               "HyperlinkBase": "identity"}
# attribute names that hold a person in body parts (Word / Excel / PowerPoint)
_PERSON_ATTRS = r"(?<![\w:])(?:w:author|w15:author|w:initials)"
# only inside the people/persons/authors lists (bare names collide elsewhere,
# e.g. Excel tables also have a displayName)
_PEOPLE_FILE = re.compile(r"(people|persons/person|authors|commentAuthors)\.xml$", re.I)
_LIST_ATTRS = r"(?<![\w:])(?:w15:author|w15:userId|w15:providerId|userId|providerId|" \
              r"displayName|initials|name)"
_DATE_ATTRS = r"(?:w:date|w16du:dateUtc|dT)"
_RSID_ATTRS = r"w:rsid(?:R|RPr|RDefault|P|Del|Sect|Tr)?"


def _ox_drop(members, dropname):
    """Remove a part plus any relationship / content-type entry pointing at it."""
    base = os.path.basename(dropname)
    out = []
    for n, d in members:
        if n == dropname:
            continue
        if n.endswith(".rels") or n == "[Content_Types].xml":
            t = d.decode("utf-8")
            t = re.sub(r'<Relationship\b[^>]*Target="[^"]*' + re.escape(base) + r'"[^>]*/>', "", t)
            t = re.sub(r'<Override\b[^>]*PartName="/' + re.escape(dropname) + r'"[^>]*/>', "", t)
            d = t.encode("utf-8")
        out.append((n, d))
    return out


def ooxml(src_bytes, do_scrub):
    members, comment = _read_zip(src_bytes)
    infos = [i for i, _ in members]
    f = _zip_findings(infos, comment, "zip container")
    parts = [(i.filename, d) for i, d in members]
    out = []
    names = {n for n, _ in parts}
    authors, tracked, comments_n, rsid = set(), 0, 0, 0
    for n, d in parts:
        low = n.lower()
        if low == "docprops/core.xml":
            t = d.decode("utf-8", "replace")
            for tag, cat in _CORE_FIELDS.items():
                m = re.search(rf"<{tag}\b[^>]*>([^<]*)</{tag}>", t)
                if m and m.group(1).strip():
                    f.append((cat, "document properties", tag.split(":")[1], _s(_x(m.group(1)))))
            if do_scrub:
                root = re.search(r"<cp:coreProperties\b[^>]*>", t)
                head = t[: t.find("<cp:coreProperties")] if root else '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                d = (head + (root.group(0) if root else "<cp:coreProperties>") + "</cp:coreProperties>").encode("utf-8")
        elif low == "docprops/app.xml":
            t = d.decode("utf-8", "replace")
            for tag, cat in _APP_FIELDS.items():
                m = re.search(rf"<{tag}>([^<]*)</{tag}>", t)
                if m and m.group(1).strip() and not (tag == "TotalTime" and m.group(1) == "0"):
                    v = m.group(1) + (" minutes editing" if tag == "TotalTime" else "")
                    f.append((cat, "app properties", tag, _s(_x(v))))
            if do_scrub:
                for tag in ("Company", "Manager", "Template", "TotalTime", "HyperlinkBase"):
                    t = re.sub(rf"<{tag}>[^<]*</{tag}>|<{tag}/>", "", t)
                t = re.sub(r"<Application>[^<]*</Application>", "", t)
                t = re.sub(r"<AppVersion>[^<]*</AppVersion>", "", t)
                d = t.encode("utf-8")
        elif low.endswith(".xml") or low.endswith(".rels"):
            t = d.decode("utf-8", "replace")
            pat = _LIST_ATTRS if _PEOPLE_FILE.search(n) else _PERSON_ATTRS
            for m in re.finditer(pat + r'="([^"]+)"', t):
                if m.group(1) not in (ANON, ANON_INITIALS):
                    authors.add(m.group(1))
            for m in re.finditer(r"<(?:author|x:author)>([^<]+)</(?:author|x:author)>", t):  # Excel legacy comments
                authors.add(m.group(1))
            for m in re.finditer(r'<p:cmAuthor\b[^>]*\bname="([^"]+)"', t):              # PowerPoint
                authors.add(m.group(1))
            for m in re.finditer(r'<p188:author\b[^>]*\bname="([^"]+)"', t):
                authors.add(m.group(1))
            tracked += len(re.findall(r"<w:(?:ins|del|moveFrom|moveTo)\b", t))
            comments_n += len(re.findall(r"<w:comment\b|<comment\b|<p:cm\b|<threadedComment\b", t))
            rsid += len(re.findall(_RSID_ATTRS + r'="', t)) + len(re.findall(r"<w:rsid\b", t))
            for m in re.finditer(r'Target="((?:file:///)?[^"]*(?:Users|Documents and Settings|home)[/\\\\][^"]*)"', t):
                f.append(("identity", n, "linked file path", _s(_x(m.group(1)))))
            m = re.search(r'<x15ac:absPath\b[^>]*url="([^"]*)"', t)
            if m:
                f.append(("identity", n, "saved-at folder", _s(_x(m.group(1)))))
            if do_scrub:
                t = re.sub("(" + pat + r')="[^"]*"',
                           lambda m: f'{m.group(1)}="{ANON_INITIALS if "initials" in m.group(1) else ANON}"', t)
                t = re.sub(r"(<(?:x:)?author>)[^<]*(</(?:x:)?author>)", rf"\g<1>{ANON}\g<2>", t)
                t = re.sub(r'(<p:cmAuthor\b[^>]*\bname=")[^"]*"', rf'\g<1>{ANON}"', t)
                t = re.sub(r'(<p188:author\b[^>]*\bname=")[^"]*"', rf'\g<1>{ANON}"', t)
                t = re.sub(r"\s" + _DATE_ATTRS + r'="[^"]*"', lambda m: m.group(0).split("=")[0] + f'="{FIXED_DATE}"', t)
                t = re.sub(r"\s" + _RSID_ATTRS + r'="[^"]*"', "", t)
                t = re.sub(r"<w:rsids>.*?</w:rsids>", "", t, flags=re.S)
                t = re.sub(r"<w:rsid\b[^>]*/>", "", t)
                t = re.sub(r"<w:attachedTemplate\b[^>]*/>", "", t)
                t = re.sub(r'<Relationship\b[^>]*attachedTemplate"[^>]*/>', "", t)
                # Word/Excel 2016+ record the file's own save folder in an extension
                t = re.sub(r"<x15ac:absPath\b[^>]*/>", "", t)
                d = t.encode("utf-8")
        elif low.startswith(("word/media/", "xl/media/", "ppt/media/", "visio/media/")):
            if do_scrub:
                d = _scrub_member_image(n, d, f, "pasted pictures")
            else:
                _scrub_member_image(n, d, f, "pasted pictures")
        out.append((n, d))
    authors -= {ANON, ANON_INITIALS}
    if authors:
        f.append(("identity", "comments / tracked changes", "people", _s(", ".join(sorted(authors)))))
    if tracked:
        f.append(("other", "body", "tracked changes", f"{tracked} recorded edits (with author + time)"))
    if comments_n:
        f.append(("other", "body", "comments", f"{comments_n} (kept; authors/dates anonymized)"))
    if rsid:
        f.append(("other", "body", "revision IDs (rsid)", f"{rsid} - can link this file to its drafts"))
    drops = [n for n in names if re.match(r"(docProps/(thumbnail\.\w+|custom\.xml)|"
                                          r"(word|xl|ppt)/printerSettings/.*|"
                                          r"word/people\.xml|xl/persons/person\.xml|ppt/authors\.xml)$", n)]
    for n in drops:
        what = ("preview image" if "thumbnail" in n else "custom properties" if "custom" in n
                else "printer settings (printer name)" if "printer" in n else "account list (names, e-mails, IDs)")
        cat = "identity" if ("people" in n or "person" in n or "authors" in n or "custom" in n) else "other"
        if cat == "identity" and "custom" not in n:
            body = dict(parts).get(n, b"").decode("utf-8", "replace")
            if not [v for v in re.findall(_LIST_ATTRS + r'="([^"]*)"', body) if v not in (ANON, ANON_INITIALS)]:
                continue            # already anonymized
        f.append((cat, n, "part", what))
    if do_scrub:
        # people/authors lists are referenced by comments: anonymize instead of delete
        for n in drops:
            if re.search(r"people\.xml|person\.xml|authors\.xml", n):
                continue
            out = _ox_drop(out, n)
        out.sort(key=lambda m: m[0] != "[Content_Types].xml")   # Office keeps it first
        buf = io.BytesIO()
        _write_zip(out, buf)
        return f, buf.getvalue()
    return f, None


# ======================================================================= ODF

def odf(src_bytes, do_scrub):
    members, comment = _read_zip(src_bytes)
    f = _zip_findings([i for i, _ in members], comment, "zip container")
    out, people = [], set()
    for info, d in members:
        n = info.filename
        if n == "meta.xml":
            t = d.decode("utf-8", "replace")
            for tag, cat in (("meta:initial-creator", "identity"), ("dc:creator", "identity"),
                             ("meta:creation-date", "time"), ("dc:date", "time"),
                             ("meta:print-date", "time"), ("meta:printed-by", "identity"),
                             ("meta:editing-cycles", "other"), ("meta:editing-duration", "time"),
                             ("meta:generator", "device"), ("dc:title", "other"),
                             ("dc:subject", "other"), ("meta:keyword", "other")):
                m = re.search(rf"<{tag}\b[^>]*>([^<]*)</{tag}>", t)
                if m and m.group(1).strip():
                    f.append((cat, "meta.xml", tag.split(":")[1], _s(_x(m.group(1)))))
            for m in re.finditer(r'<meta:user-defined\b[^>]*meta:name="([^"]*)"[^>]*>([^<]*)<', t):
                f.append(("other", "meta.xml", "custom: " + m.group(1), _s(m.group(2))))
            m = re.search(r'<meta:template\b[^>]*xlink:href="([^"]+)"', t)
            if m:
                f.append(("identity", "meta.xml", "template path", _s(m.group(1))))
            if do_scrub:
                t = re.sub(r"<office:meta>.*?</office:meta>|<office:meta/>", "<office:meta/>", t, flags=re.S)
                d = t.encode("utf-8")
        elif n in ("content.xml", "styles.xml"):
            t = d.decode("utf-8", "replace")
            people |= set(re.findall(r"<dc:creator>([^<]*)</dc:creator>", t))
            n_changes = len(re.findall(r"<text:changed-region\b", t))
            n_notes = len(re.findall(r"<office:annotation\b", t))
            if n_changes:
                f.append(("other", n, "tracked changes", f"{n_changes} recorded edits"))
            if n_notes:
                f.append(("other", n, "comments", f"{n_notes} (kept; authors/dates anonymized)"))
            if do_scrub:
                t = re.sub(r"<dc:creator>[^<]*</dc:creator>", f"<dc:creator>{ANON}</dc:creator>", t)
                t = re.sub(r"<dc:date>[^<]*</dc:date>", f"<dc:date>{FIXED_DATE[:-1]}</dc:date>", t)
                t = re.sub(r"<meta:creator-initials>[^<]*</meta:creator-initials>",
                           f"<meta:creator-initials>{ANON_INITIALS}</meta:creator-initials>", t)
                d = t.encode("utf-8")
        elif n == "settings.xml":
            t = d.decode("utf-8", "replace")
            m = re.search(r'config:name="PrinterName"[^>]*>([^<]+)<', t)
            if m:
                f.append(("device", "settings.xml", "printer", _s(m.group(1))))
            if do_scrub:
                t = re.sub(r'(<config:config-item config:name="(?:PrinterName|PrinterSetup)"[^>]*>)[^<]*(<)', r"\1\2", t)
                d = t.encode("utf-8")
        elif n.startswith("Thumbnails/"):
            f.append(("other", n, "part", "preview image"))
            if do_scrub:
                continue
        elif n == "META-INF/manifest.xml" and do_scrub:
            t = d.decode("utf-8")
            t = re.sub(r'<manifest:file-entry\b[^>]*manifest:full-path="Thumbnails/[^"]*"[^>]*/>', "", t)
            d = t.encode("utf-8")
        elif n.startswith("Pictures/") or n.startswith("media/"):
            nd = _scrub_member_image(n, d, f, "pasted pictures")
            if do_scrub:
                d = nd
        out.append((n, d))
    people.discard(ANON)
    if people:
        f.append(("identity", "comments / tracked changes", "people", _s(", ".join(sorted(people)))))
    if do_scrub:
        buf = io.BytesIO()
        _write_zip(out, buf, stored_first="mimetype")
        return f, buf.getvalue()
    return f, None


# ======================================================================= EPUB / generic ZIP

def epub(src_bytes, do_scrub):
    members, comment = _read_zip(src_bytes)
    f = _zip_findings([i for i, _ in members], comment, "zip container")
    out = []
    for info, d in members:
        n = info.filename
        if n.lower().endswith(".opf"):
            t = d.decode("utf-8", "replace")
            for m in re.finditer(r"<dc:contributor\b[^>]*>([^<]*)</dc:contributor>", t):
                f.append(("device", n, "contributor (tool)", _s(m.group(1))))
            for m in re.finditer(r'<meta\b[^>]*name="calibre:([^"]+)"[^>]*content="([^"]*)"', t):
                f.append(("time" if "timestamp" in m.group(1) else "other", n, "calibre:" + m.group(1), _s(m.group(2))))
            m = re.search(r'<meta\b[^>]*property="dcterms:modified"[^>]*>([^<]*)<', t)
            if m:
                f.append(("time", n, "modified", m.group(1)))
            if do_scrub:
                t = re.sub(r"\s*<dc:contributor\b[^>]*>[^<]*</dc:contributor>", "", t)
                t = re.sub(r'\s*<meta\b[^>]*name="calibre:[^"]+"[^>]*/>', "", t)
                t = re.sub(r'(<meta\b[^>]*property="dcterms:modified"[^>]*>)[^<]*(<)', rf"\g<1>{FIXED_DATE}\g<2>", t)
                d = t.encode("utf-8")
        elif face.sniff(d[:32]):
            nd = _scrub_member_image(n, d, f, "pictures")
            if do_scrub:
                d = nd
        out.append((n, d))
    f.append(("other", "note", "title/author kept", "the book's own title and author are content, so they stay"))
    if do_scrub:
        buf = io.BytesIO()
        _write_zip(out, buf, stored_first="mimetype")
        return f, buf.getvalue()
    return f, None


def zip_any(src_bytes, do_scrub, depth=0):
    """Generic zip: neutral timestamps + scrub every member we know how to."""
    members, comment = _read_zip(src_bytes)
    f = _zip_findings([i for i, _ in members], comment)
    out = []
    for info, d in members:
        n = info.filename
        if info.is_dir():
            continue
        sub_f, nd = scrub_bytes(n, d, do_scrub, depth + 1)
        for c, w, k, v in sub_f:
            f.append((c, f"{n} > {w}", k, v))
        out.append((n, nd if (do_scrub and nd is not None) else d))
    if do_scrub:
        buf = io.BytesIO()
        _write_zip(out, buf)
        return f, buf.getvalue()
    return f, None


# ======================================================================= RTF / SVG

def _rtf_group_end(t, i):
    depth = 0
    while i < len(t):
        c = t[i]
        if c == "\\":
            i += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return len(t)


def rtf(src_bytes, do_scrub):
    t = src_bytes.decode("latin-1")
    f = []
    i = t.find("{\\info")
    if i >= 0:
        j = _rtf_group_end(t, i)
        block = t[i:j]
        for key, cat in (("author", "identity"), ("operator", "identity"), ("company", "identity"),
                         ("manager", "identity"), ("title", "other"), ("doccomm", "other")):
            m = re.search(r"\{\\" + key + r"\s+([^}]*)\}", block)
            if m:
                f.append((cat, "info block", key, _s(m.group(1))))
        for key in ("creatim", "revtim", "printim"):
            if "\\" + key in block:
                f.append(("time", "info block", key, "date stamp"))
        if do_scrub:
            t = t[:i] + t[j:]
    for m in re.finditer(r"\{\\\*\\rsidtbl[^}]*\}", t):
        f.append(("other", "body", "revision IDs (rsid)", "can link this file to its drafts"))
        break
    if do_scrub:
        t = re.sub(r"\{\\\*\\rsidtbl[^}]*\}", "", t)
        return f, t.encode("latin-1")
    return f, None


def svg(src_bytes, do_scrub):
    t = src_bytes.decode("utf-8", "replace")
    f = []
    if re.search(r"<metadata\b", t):
        f.append(("identity", "<metadata>", "RDF block", "creator / rights / dates"))
    for attr, cat in (("sodipodi:docname", "other"), ("inkscape:export-filename", "identity"),
                      ("sodipodi:docbase", "identity"), ("inkscape:version", "device")):
        m = re.search(attr + r'="([^"]*)"', t)
        if m:
            f.append((cat, "editor data", attr, _s(m.group(1))))
    if re.search(r"<!--", t):
        f.append(("other", "comments", "XML comments", "may name the exporting app/user"))
    if do_scrub:
        t = re.sub(r"<metadata\b.*?</metadata>|<metadata\b[^>]*/>", "", t, flags=re.S)
        t = re.sub(r'\s(?:sodipodi:docname|sodipodi:docbase|inkscape:export-filename|'
                   r'inkscape:export-xdpi|inkscape:export-ydpi|inkscape:version)="[^"]*"', "", t)
        t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
        return f, t.encode("utf-8")
    return f, None


# ======================================================================= PDF

# qpdf's fixed "static" ID: identical for every scrubbed file, so it links nothing
STATIC_PDF_ID = b"1AY&SX\x97\x93#\x84bd3\x83'\x95"


def pdf_report_and_scrub(src, dst=None):
    import pikepdf
    from pikepdf import Name
    f = []
    with open(src, "rb") as fh:
        raw = fh.read()
    revs = len(re.findall(rb"%%EOF", raw))
    if revs > 1:
        f.append(("other", "file structure", "saved revisions",
                  f"{revs} - older versions (and their metadata/deleted text) are still inside"))
    pdf = pikepdf.open(src)
    info = pdf.trailer.get("/Info")
    if info is not None:
        for k, v in info.items():
            kk = str(k)[1:]
            cat = ("identity" if kk in ("Author", "Company", "Manager", "SourceModified") else
                   "time" if "Date" in kk else
                   "device" if kk in ("Creator", "Producer") else "other")
            f.append((cat, "Info", kk, _s(str(v))))
    if "/Metadata" in pdf.Root:
        try:
            xmp = pdf.Root.Metadata.read_bytes().decode("utf-8", "replace")
            f += face.xmp_findings(xmp, "XMP")
        except Exception:
            f.append(("other", "XMP", "metadata stream", "present"))
    if "/ID" in pdf.trailer and bytes(pdf.trailer.ID[0]) != STATIC_PDF_ID:
        f.append(("other", "trailer", "document ID", "fingerprint that links copies of this file"))
    if "/PieceInfo" in pdf.Root:
        f.append(("device", "catalog", "app private data", "editor (e.g. Illustrator) data"))
    att = list(pdf.attachments.keys())
    if att:
        f.append(("other", "attachments", "embedded files", _s(", ".join(att))))
    ann_people, ann_dates, page_piece = set(), 0, 0
    for page in pdf.pages:
        if "/PieceInfo" in page.obj:
            page_piece += 1
        for a in page.obj.get("/Annots", []) or []:
            try:
                if "/T" in a:
                    ann_people.add(str(a.T))
                if "/M" in a or "/CreationDate" in a:
                    ann_dates += 1
            except Exception:
                pass
    ann_people.discard(ANON)
    if ann_people:
        f.append(("identity", "annotations", "people", _s(", ".join(sorted(ann_people)))))
    if ann_dates:
        f.append(("time", "annotations", "dates", f"{ann_dates} timestamped notes/markups"))
    if page_piece:
        f.append(("device", "pages", "app private data", f"{page_piece} pages"))
    jpeg_hits = 0
    for obj in pdf.objects:
        if isinstance(obj, pikepdf.Stream) and obj.get("/Filter") == Name.DCTDecode:
            try:
                b = obj.read_raw_bytes()
            except Exception:
                continue
            new, fmt = face.strip_bytes(b, keep_orientation=False)
            if fmt and new != b:
                if face.jpeg_report(b):
                    jpeg_hits += 1
                if dst:
                    obj.write(new, filter=Name.DCTDecode)
    if jpeg_hits:
        f.append(("location", "embedded photos", "EXIF", f"{jpeg_hits} photo(s) carry their own metadata (GPS/time/camera)"))
    if dst:
        if "/Info" in pdf.trailer:
            del pdf.trailer["/Info"]
        for key in ("/Metadata", "/PieceInfo"):
            if key in pdf.Root:
                del pdf.Root[key]
        for name in list(pdf.attachments.keys()):
            del pdf.attachments[name]
        for page in pdf.pages:
            if "/PieceInfo" in page.obj:
                del page.obj["/PieceInfo"]
            if "/Metadata" in page.obj:
                del page.obj["/Metadata"]
            for a in page.obj.get("/Annots", []) or []:
                try:
                    if "/T" in a:
                        a.T = pikepdf.String(ANON)
                    for k in ("/M", "/CreationDate"):
                        if k in a:
                            del a[k]
                except Exception:
                    pass
        if "/ID" in pdf.trailer:            # first ID is "permanent" - it links copies
            del pdf.trailer["/ID"]
        # A full rewrite (not an incremental save) drops every older revision.
        pdf.save(dst, fix_metadata_version=False, static_id=True,
                 object_stream_mode=pikepdf.ObjectStreamMode.generate,
                 compress_streams=True)
    pdf.close()
    return f


# ======================================================================= audio

def audio_scrub(src, dst):
    from .media import run
    ext = os.path.splitext(dst)[1].lower()
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-map", "0:a",
           "-map_metadata", "-1", "-map_metadata:s", "-1", "-map_chapters", "-1",
           "-fflags", "+bitexact", "-flags:a", "+bitexact", "-c", "copy"]
    if ext == ".mp3":
        cmd += ["-id3v2_version", "0", "-write_id3v1", "0", "-write_xing", "0"]
    if ext in (".m4a", ".m4b", ".aac", ".alac"):
        cmd += ["-movflags", "+faststart"]
    if ext == ".wav":
        cmd += ["-write_bext", "0"]
    run(cmd + [dst])


def audio_report(path):
    from . import scrub as S
    from .media import probe
    f = [x for x in S.report(path) if not x[2] == "<side track>"]
    for s in probe(path).get("streams", []):
        if s.get("codec_type") == "video" or (s.get("disposition") or {}).get("attached_pic"):
            f.append(("other", f"stream {s['index']}", "cover art", "embedded picture (may carry its own EXIF)"))
    return f


# ======================================================================= dispatch

def scrub_bytes(name, data, do_scrub=True, depth=0):
    """In-memory scrub for zip members. Returns (findings, new_bytes or None)."""
    ext = os.path.splitext(name)[1].lower()
    if depth > 3:
        return [], None
    try:
        if face.sniff(data[:32]) in face._BYTE_STRIP:
            hits = face._BYTE_REPORT[face.sniff(data[:32])](data)
            return hits, (face.strip_bytes(data)[0] if do_scrub else None)
        if ext in OOXML_EXTS:
            return ooxml(data, do_scrub)
        if ext in ODF_EXTS:
            return odf(data, do_scrub)
        if ext == ".epub":
            return epub(data, do_scrub)
        if ext == ".zip" or data[:4] == b"PK\x03\x04":
            return zip_any(data, do_scrub, depth)
        if ext == ".rtf" or data[:5] == b"{\\rtf":
            return rtf(data, do_scrub)
        if ext == ".svg":
            return svg(data, do_scrub)
    except Exception as e:
        return [("other", name, "skipped", _s(e))], None
    return [], None


def report(path):
    return _run(path, None)


def scrub(src, dst):
    _run(src, dst)
    return report(dst)


def _run(src, dst):
    k = kind(src)
    if k is None:
        raise ValueError("unsupported file type")
    if k == "image":
        return face.scrub(src, dst) if dst else face.report(src)
    if k == "video":
        from . import scrub as S
        return S.scrub(src, dst) if dst else S.report(src)
    if k == "audio":
        if dst:
            audio_scrub(src, dst)
            return []
        return audio_report(src) + face.filename_findings(src)
    if k == "pdf":
        return pdf_report_and_scrub(src, dst) + face.filename_findings(src)
    with open(src, "rb") as fh:
        data = fh.read()
    fn = {"ooxml": ooxml, "odf": odf, "epub": epub, "rtf": rtf, "svg": svg,
          "zip": lambda b, s: zip_any(b, s)}[k]
    findings, new = fn(data, bool(dst))
    if dst:
        with open(dst, "wb") as fh:
            fh.write(new)
    return findings + face.filename_findings(src)
