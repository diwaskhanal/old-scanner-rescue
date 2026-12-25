"""The photo folder: saving, numbering, dates and captions, progress, voice stories."""
import datetime
import html
import json
import os
import re
import statistics
import struct
import subprocess
import tempfile
import threading
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from .cutter import cut_out, find_photos, hull, tightest_box

HERE = Path(__file__).parent
UPRIGHT = HERE / "upright"
READTEXT = HERE / "readtext"
FIELDS = ("date", "place", "caption", "people", "album", "back")
DATE = re.compile(r"(\d{4})(?:-(\d\d)(?:-(\d\d))?)?$")
_lock = threading.RLock()


class Trouble(Exception):
    """Something the person can fix. The message is meant for them."""


# ---------------------------------------------------------------- numbers and files

def finished(home):
    return home / "Finished Photos"


def photo_path(home, number):
    number = str(number).strip()
    if not re.fullmatch(r"\d{1,9}", number):
        raise Trouble(f"'{number}' is not a photo number.")
    path = finished(home) / f"{int(number):04d}.png"
    if not path.exists():
        raise Trouble(f"There is no photo {int(number):04d}.")
    return path


def numbers(home):
    """Every numbered photo, in order. Files the owner renamed are left out."""
    return sorted((f.stem for f in finished(home).glob("*.png") if re.fullmatch(r"\d{4,}", f.stem)),
                  key=int)


def next_number(done):
    used = [int(m.group(1)) for f in done.glob("*.png")
            for m in [re.match(r"(\d{4,})\b", f.name)] if m]
    # a photo that was taken out keeps its number, so its details never move to another
    used += [int(k) for k in details(done.parent)["photos"]]
    return max(used, default=0) + 1


def note(home, text):
    with _lock, open(home / "Photos to check.txt", "a") as f:
        f.write(text + "\n")


def unnote(home, number):
    """Take a photo off the list of photos to check."""
    f = home / "Photos to check.txt"
    with _lock:
        if f.exists():
            left = [x for x in f.read_text().splitlines() if not x.startswith(f"{number}.png")]
            f.write_text("\n".join(left) + "\n") if left else f.unlink()


def to_check(home):
    f = home / "Photos to check.txt"
    out = {}
    if f.exists():
        for line in f.read_text().splitlines():
            m = re.match(r"(\d{4,})\.png: (.*)", line)
            if m:
                out.setdefault(m.group(1), []).append(m.group(2))
    return out


# ---------------------------------------------------------------- boxes: where a photo lies

def corners(b):
    import math
    c, s = math.cos(b["angle"]), math.sin(b["angle"])
    return [(b["cx"] + u * c - v * s, b["cy"] + u * s + v * c)
            for u, v in ((-b["w"] / 2, -b["h"] / 2), (b["w"] / 2, -b["h"] / 2),
                         (b["w"] / 2, b["h"] / 2), (-b["w"] / 2, b["h"] / 2))]


def join(boxes):
    """One box around several, so they are saved as one picture."""
    if len(boxes) == 1:
        return dict(boxes[0])
    t, cx, cy, w, h = tightest_box(hull([p for b in boxes for p in corners(b)]))
    return dict(angle=t, cx=cx, cy=cy, w=w, h=h, odd=False, cut=False)


def parse_choice(text, count):
    """'1+2 4' means: join 1 and 2, keep 4, leave out the rest. Nothing means keep all."""
    if not text.strip():
        return [[n] for n in range(count)]
    groups, seen = [], set()
    for word in text.replace(",", " ").split():
        group = []
        for n in word.split("+"):
            if not n.isdigit() or not 1 <= int(n) <= count:
                raise Trouble(f"I do not understand '{word}'. Use the numbers 1 to {count}, "
                              "for example: 1+2 3")
            if n in seen:
                raise Trouble(f"Photo {n} is there twice.")
            seen.add(n)
            group.append(int(n) - 1)
        groups.append(group)
    return groups


def preview(im, boxes, width=1400):
    """The scan with a numbered outline round each photo."""
    small = im.convert("RGB")
    small.thumbnail((width, width))
    f = small.width / im.width
    d = ImageDraw.Draw(small)
    for n, b in enumerate(boxes, 1):
        pts = [(x * f, y * f) for x, y in corners(b)]
        d.line(pts + pts[:1], fill=(225, 40, 40), width=5, joint="curve")
        x, y = b["cx"] * f, b["cy"] * f
        d.ellipse((x - 30, y - 30, x + 30, y + 30), fill=(225, 40, 40))
        # drawn big, because the built-in letters are tiny on older Pillow
        tag = Image.new("L", (6 * len(str(n)) + 2, 11))
        ImageDraw.Draw(tag).text((1, 0), str(n), fill=255)
        tag = tag.resize((tag.width * 4, tag.height * 4))
        small.paste((255, 255, 255), (round(x - tag.width / 2), round(y - 22)), tag)
    return small


# ---------------------------------------------------------------- saving photos

def turn_upright(photo):
    """Turn a photo so faces are the right way up. Returns (photo, sure)."""
    small = photo.convert("RGB")
    small.thumbnail((1600, 1600))
    try:
        with tempfile.TemporaryDirectory() as d:
            small.save(d + "/p.jpg", quality=95)
            answer = subprocess.run([str(UPRIGHT), d + "/p.jpg"], timeout=60,
                                    capture_output=True, text=True).stdout.split()[0]
    except (OSError, IndexError, subprocess.SubprocessError):
        return photo, False
    return turned(photo, int(answer) if answer.isdigit() else 0), answer in ("0", "90", "180", "270")


def turned(photo, degrees):
    """Turn clockwise in quarter turns. Nothing is lost."""
    how = {90: Image.ROTATE_270, 180: Image.ROTATE_180, 270: Image.ROTATE_90}
    return photo.transpose(how[degrees % 360]) if degrees % 360 else photo


def write_png(im, target, dpi):
    """Never leave a half-written photo behind."""
    part = target.with_name(target.name + ".part")
    try:
        im.save(part, "PNG", dpi=(dpi, dpi))
        part.replace(target)
    finally:
        if part.exists():
            part.unlink()


def save_photos(im, dpi, home, boxes=None, say=print, scan=None):
    """Cut out the photos and save them. boxes: where they are, or None to look for them.

    A box may have a "turn": how many degrees clockwise, or None to look for faces.
    """
    done = finished(home)
    done.mkdir(parents=True, exist_ok=True)
    found = find_photos(im, dpi) if boxes is None else boxes
    names = []
    for p in found:
        photo, sure = cut_out(im, p, dpi), True
        if p.get("turn") is None:
            photo, sure = turn_upright(photo)
        else:
            photo = turned(photo, p["turn"])
        with _lock:
            name = f"{next_number(done):04d}"
            write_png(photo, done / f"{name}.png", dpi)
        names.append(name)
        say(f"Saved: {name}.png")
        if p.get("cut"):
            say("  It touches the edge of the scan, so a sliver may be missing.")
        if p.get("odd"):
            say("  CHECK: odd shape. Two photos may be touching or overlapping.")
            note(home, f"{name}.png: odd shape, may be two photos or badly cut")
        if not sure:
            say("  CHECK: I could not tell which way is up.")
            note(home, f"{name}.png: may need turning")
    if not names:
        note(home, "A scan with no photos found. Look in Full scans.")
    if scan:
        with _lock:
            all_details = details(home)
            all_details["scans"].setdefault(scan, []).extend(names)
            _write_details(home, all_details)
    return names


def turn_photo(home, number, degrees):
    path = photo_path(home, number)
    with _lock:
        with Image.open(path) as im:
            im.load()
        write_png(turned(im, degrees), path, round(im.info.get("dpi", (600,))[0]))
        _stamp(path, details(home)["photos"].get(path.stem, {}))
    unnote(home, path.stem)


def remove_photo(home, number):
    """Move a photo out of the way. It is never deleted."""
    path = photo_path(home, number)
    away = home / "Removed photos"
    away.mkdir(exist_ok=True)
    target, n = away / path.name, 2
    while target.exists():
        target, n = away / f"{path.stem} ({n}).png", n + 1
    with _lock:
        # keep an entry, so the number is not given to another photo
        all_details = details(home)
        all_details["photos"].setdefault(path.stem, {})
        _write_details(home, all_details)
        path.rename(target)
    unnote(home, path.stem)
    return target


# ---------------------------------------------------------------- dates, captions, people

def details(home):
    try:
        d = json.loads((home / "details.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        d = {}
    except ValueError:
        raise Trouble("details.json is damaged. Rename it, and a new one will be started.")
    d.setdefault("photos", {})
    d.setdefault("scans", {})
    return d


def _write_details(home, d):
    f = home / "details.json"
    part = f.with_name("details.json.part")
    part.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
    part.replace(f)


def check_date(text):
    text = str(text).strip()
    if not text:
        return ""
    m = DATE.match(text)
    try:
        if not m:
            raise ValueError
        datetime.date(int(m.group(1)), int(m.group(2) or 1), int(m.group(3) or 1))
    except ValueError:
        raise Trouble("Write the date as 1998, 1998-05 or 1998-05-23.")
    return text


def set_details(home, number, **new):
    """Remember things about a photo, and write them into the picture file too."""
    path = photo_path(home, number)
    if "date" in new:
        new["date"] = check_date(new["date"])
    if "people" in new:
        names = new["people"] if isinstance(new["people"], list) else str(new["people"]).split(",")
        new["people"] = list(dict.fromkeys(n.strip() for n in names if n.strip()))
    with _lock:
        all_details = details(home)
        mine = all_details["photos"].setdefault(path.stem, {})
        for key in FIELDS:
            if key in new:
                value = new[key] if isinstance(new[key], list) else str(new[key]).strip()
                if value:
                    mine[key] = value
                else:
                    mine.pop(key, None)
        _stamp(path, mine)
        _write_details(home, all_details)
    return mine


def _chunks(data):
    at = 8
    while at < len(data):
        size, kind = struct.unpack(">I4s", data[at:at + 8])
        yield kind, data[at:at + 12 + size], data[at + 8:at + 8 + size]
        at += 12 + size


def _chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def _stamp(path, mine):
    """Put the date, caption and names inside the PNG. The picture itself is not touched."""
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise Trouble(f"{path.name} is not a PNG file.")
    keep = [(k, raw) for k, raw, body in _chunks(data)
            if k != b"eXIf" and not (k == b"iTXt" and body.startswith(b"XML:com.adobe.xmp\0"))]
    extra = b""
    date, caption, people = mine.get("date", ""), mine.get("caption", ""), mine.get("people", [])
    place = mine.get("place", "")
    if date or caption or people or place:
        exif, when = Image.Exif(), ""
        if caption:
            exif[0x010E] = caption.encode("utf-8")
        if date:
            y, m, d = DATE.match(date).groups()
            when = f"{y}-{m or '01'}-{d or '01'}"
            stamp = when.replace("-", ":") + " 12:00:00"
            exif[0x0132] = stamp
            exif.get_ifd(0x8769)[0x9003] = stamp
            exif.get_ifd(0x8769)[0x9004] = stamp
        esc = html.escape
        xmp = ['<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>'
               '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
               'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" '
               'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:xmp="http://ns.adobe.com/xap/1.0/" '
               'xmlns:photoshop="http://ns.adobe.com/photoshop/1.0/">']
        if caption:
            xmp.append('<dc:description><rdf:Alt><rdf:li xml:lang="x-default">'
                       f'{esc(caption)}</rdf:li></rdf:Alt></dc:description>')
        if people:
            xmp.append("<dc:subject><rdf:Bag>" + "".join(f"<rdf:li>{esc(p)}</rdf:li>" for p in people)
                       + "</rdf:Bag></dc:subject>")
        if place:
            xmp.append(f"<photoshop:City>{esc(place)}</photoshop:City>")
        if when:
            xmp.append(f"<xmp:CreateDate>{when}T12:00:00</xmp:CreateDate>"
                       f"<photoshop:DateCreated>{when}T12:00:00</photoshop:DateCreated>")
        xmp.append('</rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end="w"?>')
        raw = exif.tobytes()
        extra = _chunk(b"eXIf", raw[6:] if raw.startswith(b"Exif\0\0") else raw)
        extra += _chunk(b"iTXt", b"XML:com.adobe.xmp\0\0\0\0\0" + "".join(xmp).encode("utf-8"))
    new = data[:8] + keep[0][1] + extra + b"".join(raw for _, raw in keep[1:])
    if new != data:
        part = path.with_name(path.name + ".part")
        part.write_bytes(new)
        part.replace(path)


# ---------------------------------------------------------------- the back of a photo

def read_text(path):
    """The writing in a picture, and how far to turn the picture to read it."""
    try:
        out = subprocess.run([str(READTEXT), str(path)], timeout=120, capture_output=True, text=True)
        first, _, text = out.stdout.partition("\n")
        text, turn = text.strip(), int(first)
        # one or two loose marks are not writing
        return (text, turn) if sum(c.isalnum() for c in text) > 2 else ("", 0)
    except (OSError, ValueError, subprocess.SubprocessError):
        return "", 0


def text_places(im):
    """Each line of writing in an upright picture and where it is: (x, y, w, h, words), all from 0 to 1."""
    with tempfile.TemporaryDirectory() as tmp:
        path, out = Path(tmp) / "page.png", []
        im.save(path, compress_level=1)
        try:
            run = subprocess.run([str(READTEXT), "--places", str(path)], timeout=120, capture_output=True, text=True)
            for line in run.stdout.splitlines():
                *where, words = line.split("\t")
                if len(where) == 4 and words.strip():
                    out.append((*map(float, where), words.strip()))
        except (OSError, ValueError, subprocess.SubprocessError):
            return []
    return out


def dates_in(text):
    """Dates that may be in some writing, as suggestions only."""
    found = []
    for y, m, d in re.findall(r"\b(1[89]\d\d|20\d\d)[-/. ](\d{1,2})[-/. ](\d{1,2})\b", text):
        found.append(f"{y}-{int(m):02d}-{int(d):02d}")
    for d, m, y in re.findall(r"\b(\d{1,2})[-/. ](\d{1,2})[-/. ](1[89]\d\d|20\d\d)\b", text):
        found.append(f"{y}-{int(m):02d}-{int(d):02d}")
        found.append(f"{y}-{int(d):02d}-{int(m):02d}")
    found += re.findall(r"\b(1[89]\d\d|20\d\d)\b", text)
    good = []
    for f in found:
        try:
            if check_date(f) not in good:
                good.append(f)
        except Trouble:
            pass
    return good


def save_back(im, dpi, home, number):
    """Keep a scan of the back of a photo, with the writing on it."""
    path = photo_path(home, number)
    seen = find_photos(im, dpi)
    # a white back looks just like the lid; then keep the whole scan
    back = cut_out(im, max(seen, key=lambda p: p["w"] * p["h"]), dpi) if len(seen) == 1 else im
    folder = home / "Backs"
    folder.mkdir(exist_ok=True)
    target = folder / path.name
    write_png(back, target, dpi)
    text, turn = read_text(target)
    if turn:
        write_png(turned(back, turn), target, dpi)
    mine = set_details(home, path.stem, back=text) if text else {}
    return dict(text=text, dates=dates_in(text), file=target.name, details=mine)


# ---------------------------------------------------------------- how much is left

def progress(home, total=0):
    """How many are done, and a guess at the time left from the pace of recent scans."""
    done = len(numbers(home))
    out = dict(done=done, total=total, left=max(0, total - done) if total else None, minutes=None)
    full = home / "Full scans"
    times = sorted(f.stat().st_mtime for f in full.glob("*.png")) if full.exists() else []
    gaps = [b - a for a, b in zip(times, times[1:]) if 20 < b - a < 15 * 60][-20:]
    if out["left"] and len(gaps) >= 3 and done:
        out["minutes"] = round(out["left"] / max(1, done / len(times)) * statistics.median(gaps) / 60)
    return out


def progress_text(p):
    if not p["total"]:
        return f"{p['done']} photos done."
    if not p["left"]:
        return f"{p['done']} photos done. That is all of them!"
    text = f"{p['done']} of {p['total']} done, {p['left']} to go."
    if p["minutes"]:
        m = p["minutes"]
        left = (f"{m} minutes" if m < 60 else "1 hour" if m < 90 else f"{round(m / 60)} hours")
        text += f" About {left} left at this pace."
    return text


# ---------------------------------------------------------------- voice stories, and names for files

def file_name(title, other):
    """A title as a file name that works everywhere."""
    name = re.sub(r'[\x00-\x1f/\\:*?"<>|]+', " ", str(title))
    return re.sub(r"\s+", " ", name).strip(" .")[:60].strip(" .") or other


def free_name(folder, name, ending, also=None):
    """The first name that is not taken: Name, Name 2, Name 3..."""
    target, n = folder / (name + ending), 1
    while target.exists() or also and (folder / (target.name + also)).exists():
        n += 1
        target = folder / f"{name} {n}{ending}"
    return target


STORY_KINDS = {"audio/webm": ".webm", "audio/mp4": ".m4a", "audio/ogg": ".ogg", "audio/mpeg": ".mp3",
               "audio/wav": ".wav"}


def story_file(home, number):
    return next((f for f in sorted((home / "Stories").glob(f"{number}.*"))
                 if f.suffix in STORY_KINDS.values()), None)


def save_story(home, number, kind, sound):
    """Keep somebody's voice telling the story of a photo."""
    name = photo_path(home, number).stem
    ending = STORY_KINDS.get(kind.split(";")[0].strip().lower())
    if not ending or not sound:
        raise Trouble("That kind of recording does not work here.")
    folder = home / "Stories"
    folder.mkdir(exist_ok=True)
    old = story_file(home, name)
    if old:                                      # keep the earlier one, just in case
        n = 1
        while (folder / f"{name} earlier {n}{old.suffix}").exists():
            n += 1
        old.rename(folder / f"{name} earlier {n}{old.suffix}")
    (folder / (name + ending)).write_bytes(sound)
    return name + ending
