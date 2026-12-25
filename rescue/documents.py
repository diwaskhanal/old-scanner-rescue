"""Paper documents: pages, looks (such as black and white), and PDF files.

The scanned page is always kept as it was. A look is only put on when a page is
shown or saved as a PDF, so it can be changed at any time.
"""
import json
import math
import re

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps

from . import pdf, store
from .cutter import cut_out, find_photos
from .store import Trouble

LOOKS = dict(clear="Clear colour", original="As scanned", light="Lighter", grey="Grey",
             ink="Black and white", warm="Warm paper")
SLIDERS = dict(bright=(-50, 50), contrast=(-50, 50), sharp=(0, 100))


# ---------------------------------------------------------------- looks

def _flat(im):
    """Make the paper white everywhere, also where it was grey, yellow or in shadow."""
    small = im.reduce(max(1, max(im.size) // 300))
    paper = small.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(6))
    paper = paper.resize(im.size, Image.BILINEAR).point(lambda v: max(v, 110))
    return ImageChops.add(im, ImageChops.invert(paper))


def _stretch(im, low, high):
    return im.point([max(0, min(255, round((v - low) * 255 / (high - low)))) for v in range(256)]
                    * len(im.getbands()))


def look(im, name="clear", bright=0, contrast=0, sharp=0):
    im = im.convert("RGB")
    if name == "clear":
        im = ImageEnhance.Color(_stretch(_flat(im), 40, 235)).enhance(1.25)
    elif name == "light":
        im = _stretch(Image.blend(im, _flat(im), 0.6), 10, 240)
    elif name == "grey":
        im = _stretch(_flat(im.convert("L")), 20, 240)
    elif name == "ink":
        im = _stretch(_flat(im.convert("L")), 125, 200)
    elif name == "warm":
        im = ImageOps.colorize(_stretch(_flat(im.convert("L")), 20, 240), "#2b2118", "#f7eed9")
    elif name != "original":
        raise Trouble("There is no such look.")
    if bright:
        im = ImageEnhance.Brightness(im).enhance(1 + bright / 100)
    if contrast:
        im = ImageEnhance.Contrast(im).enhance(1 + contrast / 100)
    if sharp:
        im = im.filter(ImageFilter.UnsharpMask(max(im.size) / 1500, round(sharp * 2.5), 2))
    return im


def clean_look(q):
    """Only looks that exist, with the sliders kept inside their ends."""
    out = {}
    if "look" in q:
        if q["look"] not in LOOKS:
            raise Trouble("There is no such look.")
        out["look"] = q["look"]
    for k, (low, high) in SLIDERS.items():
        if k in q:
            out[k] = max(low, min(high, int(q[k])))
    return out


# ---------------------------------------------------------------- the list of documents

def load(home):
    try:
        return json.loads((home / "documents.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return dict(next=1, page=1, documents=[])
    except ValueError:
        raise Trouble("documents.json is damaged. Rename it, and a new one will be started.")


def _write(home, d):
    f = home / "documents.json"
    part = f.with_name("documents.json.part")
    part.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
    part.replace(f)


def find(d, number):
    for doc in d["documents"]:
        if doc["id"] == int(number):
            return doc
    raise Trouble("That document is not there any more.")


def find_page(d, name):
    for doc in d["documents"]:
        for p in doc["pages"]:
            if p["page"] == str(name):
                return doc, p
    raise Trouble("That page is not there any more.")


def page_file(home, name):
    f = home / "Documents" / "Pages" / f"{name}.png"
    if not re.fullmatch(r"\d{4,9}", str(name)) or not f.exists():
        raise Trouble("That page is not there any more.")
    return f


def _dpi(im):
    return round(im.info.get("dpi", (300,))[0]) or 300


# ---------------------------------------------------------------- adding pages

def find_pages(im, dpi):
    """The sheets on the glass. White paper cannot be seen against a white lid: then all of it."""
    whole = dict(cx=im.width / 2, cy=im.height / 2, w=im.width, h=im.height, angle=0.0, odd=False, cut=False)
    seen = find_photos(im, dpi)
    if sum(p["w"] * p["h"] for p in seen) <= 0.45 * im.width * im.height:
        return [whole]                           # a picture or a stamp on a white sheet is not the sheet
    if not any(p["odd"] for p in seen):
        # many neat boxes are a drawing or a form on one sheet, not a lot of small papers
        return seen if len(seen) <= 4 else [whole]
    # torn paper, or a drawing that was found in pieces: one box round all of it
    corners = []
    for p in seen:
        c, s, w, h = math.cos(p["angle"]), math.sin(p["angle"]), p["w"] / 2, p["h"] / 2
        corners += [(p["cx"] + c * x - s * y, p["cy"] + s * x + c * y) for x in (-w, w) for y in (-h, h)]
    x0, x1 = max(0, min(x for x, _ in corners)), min(im.width, max(x for x, _ in corners))
    y0, y1 = max(0, min(y for _, y in corners)), min(im.height, max(y for _, y in corners))
    if _ink_outside(im, dpi, (x0, y0, x1, y1)):
        return [whole]                           # there is more on the paper, so nothing may be cut off
    return [dict(whole, cx=(x0 + x1) / 2, cy=(y0 + y1) / 2, w=x1 - x0, h=y1 - y0)]


def _ink_outside(im, dpi, box):
    """Is there writing outside the box? The outer 5 mm do not count: old scanners make dark edges there."""
    f = max(1, dpi // 75)
    g = im.convert("L").reduce(f)
    edge, near = round(5 * dpi / 25.4 / f), round(2 * dpi / 25.4 / f)
    g.paste(255, (round(box[0] / f) - near, round(box[1] / f) - near, round(box[2] / f) + near, round(box[3] / f) + near))
    g = g.crop((edge, edge, g.width - edge, g.height - edge))
    return sum(g.histogram()[:150]) > 12


def add_pages(home, im, dpi, boxes, number=None, title="", say=print, **looks):
    """Cut the pages out of a scan and put them in a document, a new one unless number is given."""
    looks, names = dict(dict(look="clear"), **clean_look(looks)), []
    if number:
        find(load(home), number)
    folder = home / "Documents" / "Pages"
    folder.mkdir(parents=True, exist_ok=True)
    for b in boxes:
        say(f"Saving page {len(names) + 1} of {len(boxes)}...")
        page = cut_out(im, b, dpi)
        with store._lock:
            d = load(home)
            name = f"{d['page']:04d}"
            while (folder / f"{name}.png").exists():
                name = f"{int(name) + 1:04d}"
            d["page"] = int(name) + 1
            store.write_png(page, folder / f"{name}.png", dpi)
            _write(home, d)
        turn = b.get("turn")
        if turn is None:                         # the writing itself says which way is up
            text, turn = store.read_text(folder / f"{name}.png")
            turn = turn if sum(c.isalnum() for c in text) > 20 else 0
        names.append(dict(looks, page=name, turn=turn))
    with store._lock:
        d = load(home)
        if number:
            doc = find(d, number)
        else:
            doc = dict(id=d["next"], title=str(title).strip()[:120] or f"Document {d['next']}", pages=[])
            d["next"] += 1
            d["documents"].append(doc)
        doc["pages"] += names
        _write(home, d)
    return doc


# ---------------------------------------------------------------- changing them

def change_page(home, name, turn=None, move=0, everywhere=False, **looks):
    looks = clean_look(looks)
    with store._lock:
        d = load(home)
        doc, page = find_page(d, name)
        for p in doc["pages"] if everywhere else [page]:
            p.update(looks)
        if turn is not None:
            page["turn"] = (page.get("turn", 0) + int(turn) // 90 * 90) % 360
        if move:
            at = doc["pages"].index(page)
            doc["pages"].insert(max(0, at + int(move)), doc["pages"].pop(at))
        _write(home, d)
    return doc


def rename(home, number, title):
    title = str(title).strip()[:120]
    if not title:
        raise Trouble("Write a name for the document.")
    with store._lock:
        d = load(home)
        find(d, number)["title"] = title
        _write(home, d)


def _put_away(home, names):
    away = home / "Documents" / "Removed pages"
    away.mkdir(parents=True, exist_ok=True)
    for name in names:
        f, target, n = home / "Documents" / "Pages" / f"{name}.png", away / f"{name}.png", 2
        while target.exists():
            target, n = away / f"{name} ({n}).png", n + 1
        if f.exists():
            f.rename(target)


def remove(home, number=None, page=None):
    """Take out a page or a whole document. The pages move to their own folder; nothing is deleted."""
    with store._lock:
        d = load(home)
        if page:
            doc, p = find_page(d, page)
            doc["pages"].remove(p)
            names = [p["page"]]
        else:
            doc = find(d, number)
            d["documents"].remove(doc)
            names = [p["page"] for p in doc["pages"]]
        _put_away(home, names)
        _write(home, d)


# ---------------------------------------------------------------- showing and saving

def finish(im, page):
    return store.turned(look(im, page.get("look", "clear"), *(page.get(k, 0) for k in SLIDERS)),
                        page.get("turn", 0))


def picture(home, name):
    """A page the way it was chosen to look, and its dpi."""
    page = find_page(load(home), name)[1]
    with Image.open(page_file(home, name)) as im:
        im.load()
    return finish(im, page), _dpi(im)


def make_pdf(home, number, say=print):
    doc = find(load(home), number)
    if not doc["pages"]:
        raise Trouble("There are no pages in this document yet.")

    def pages():
        for n, p in enumerate(doc["pages"], 1):
            say(f"Making the PDF, page {n} of {len(doc['pages'])}...")
            im, dpi = picture(home, p["page"])
            yield im, dpi, store.text_places(im)
    folder = home / "Documents"
    # only this document's own earlier PDF may be replaced
    wanted, old = store.file_name(doc["title"], "Document"), doc.get("pdf", "")
    fits = re.fullmatch(re.escape(wanted) + r"( \d+)?\.pdf", old)
    target = folder / old if fits else store.free_name(folder, wanted, ".pdf")
    pdf.write(target, doc["title"], pages())
    with store._lock:
        d = load(home)
        find(d, number)["pdf"] = target.name
        _write(home, d)
    return target


def save_pictures(home, number, say=print):
    """Every page as its own PNG, next to the PDFs. Never replaces anything."""
    doc = find(load(home), number)
    if not doc["pages"]:
        raise Trouble("There are no pages in this document yet.")
    title, made = store.file_name(doc["title"], "Document"), []
    for n, p in enumerate(doc["pages"], 1):
        say(f"Saving picture {n} of {len(doc['pages'])}...")
        im, dpi = picture(home, p["page"])
        name = title if len(doc["pages"]) == 1 else f"{title} - page {n}"
        made.append(store.free_name(home / "Documents", name, ".png"))
        store.write_png(im, made[-1], dpi)
    return made


def pdf_file(home, number):
    f = home / "Documents" / find(load(home), number).get("pdf", "")
    if f.suffix != ".pdf" or not f.exists():
        raise Trouble("There is no PDF of this document yet.")
    return f


# ---------------------------------------------------------------- a page longer than the glass

def _marks(im, dpi, want):
    """Just the ink: the writing is bright and the paper black, at a smaller size."""
    g = im.convert("L")
    g = _flat(g.resize((max(1, round(g.width * want / dpi)), max(1, round(g.height * want / dpi))), Image.BOX))
    return _stretch(ImageChops.invert(g), 15, 150).filter(ImageFilter.GaussianBlur(0.8))


def _ink(im):
    return sum(v * n for v, n in enumerate(im.histogram()))


def _differ(a, strip, x, y):
    """0 when the strip fits here exactly, 1 when nothing agrees."""
    there = a.crop((x, y, x + strip.width, y + strip.height))
    both = _ink(there) + _ink(strip)
    return _ink(ImageChops.difference(there, strip)) / both if both else 1


def join_halves(first, second, dpi):
    """One page from two scans. The second was made with the page turned round. None if unsure."""
    second = second.rotate(180, expand=True)
    size = 25                                    # look roughly first, then closer and closer
    mm = size / 25.4
    b = _marks(second, dpi, size)
    # the strip near the top of the second half with the most writing in it
    side, tall = round(12 * mm), round(22 * mm)
    tops = [round(t * mm) for t in range(3, 17, 2)]
    top = max(tops, key=lambda t: _ink(b.crop((side, t, b.width - side, t + tall))))
    box = [side / size, top / size, (b.width - side) / size, (top + tall) / size]        # in inches
    a = _marks(first, dpi, size)
    if _ink(b.crop((side, top, b.width - side, top + tall))) < 255 * 0.01 * tall * b.width:
        return None                              # nearly blank, so nothing to go by

    def strip(marks, dots, angle):
        turned = marks.rotate(angle, Image.BICUBIC) if angle else marks
        return turned.crop([round(v * dots) for v in box])
    best = (2, 0, 0, 0)
    for step in range(-6, 7):
        s = strip(b, size, step / 2)
        for y in range(0, a.height - s.height + 1):
            for x in range(0, min(2 * side, a.width - s.width) + 1):
                best = min(best, (_differ(a, s, x, y), x, y, step / 2))
    spread = 0.5
    for dots in (50, 100, min(200, dpi)):
        near, (_, x0, y0, angle0) = best, best
        grow = dots / size
        a, b, best, spread = _marks(first, dpi, dots), _marks(second, dpi, dots), (2, 0, 0, 0), spread / 2
        for step in range(-2, 3):
            s = strip(b, dots, angle0 + step * spread / 2)
            for y in range(round(y0 * grow) - 3, round(y0 * grow) + 4):
                for x in range(round(x0 * grow) - 3, round(x0 * grow) + 4):
                    best = min(best, (_differ(a, s, x, y), x, y, angle0 + step * spread / 2))
        size = dots
    score, x, y, angle = best
    if score > 0.5:
        return None
    k = dpi / size
    dx, dy = round(x * k - box[0] * dpi), round(y * k - box[1] * dpi)     # where the second half goes
    if dy <= 0:
        return None
    second = second.convert("RGB").rotate(angle, Image.BICUBIC, fillcolor="white")
    seam = min(first.height, round(dy + (box[1] + box[3]) / 2 * dpi))
    out = Image.new("RGB", (first.width, dy + second.height), "white")
    out.paste(second, (dx, dy))
    out.paste(first.convert("RGB").crop((0, 0, first.width, seam)), (0, 0))
    return out
