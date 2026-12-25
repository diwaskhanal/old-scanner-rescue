"""The app: a small web page served only to this computer. Needs nothing but Python.

Nobody else can use it: it listens on this computer only, and every request must
carry a secret that is made fresh each time the app starts.
"""
import glob
import hashlib
import http.server
import io
import json
import mimetypes
import os
import re
import secrets
import subprocess
import tempfile
import threading
import traceback
import urllib.parse
import webbrowser
from pathlib import Path

from PIL import Image, ImageOps

from rescue import __version__, albums, app, documents, scanner, store
from rescue.cutter import find_photos
from rescue.store import Trouble

PAGES = Path(__file__).parent
FILES = {"/": "page.html", "/app.js": "app.js", "/more.js": "more.js",
         "/style.css": "style.css"}
MAX_BODY = 60_000_000


class Lane:
    """One long job at a time, such as a scan. The page asks how it is going."""

    def __init__(self, name):
        self.name, self.count, self.lock = name, 0, threading.Lock()
        self.state = dict(id=None, kind=None, busy=False, message="", result=None, error=None)

    def say(self, text):
        self.state["message"] = text.strip()

    def start(self, kind, do):
        with self.lock:
            if self.state["busy"]:
                raise Trouble("Please wait until the scanner is finished." if self.name == "scanner" else
                              "Please wait until the last job is finished.")
            self.count += 1
            self.state = dict(id=f"{self.name}-{self.count}", kind=kind, busy=True, message="Starting...",
                              result=None, error=None)
        threading.Thread(target=self._run, args=(do,), daemon=True).start()
        return self.state["id"]

    def _run(self, do):
        try:
            result, error = do(self.say), None
        except (Trouble, scanner.ScanError) as e:
            result, error = None, str(e)
        except Exception as e:
            traceback.print_exc()
            result, error = None, f"Something went wrong: {e}"
        self.state = dict(self.state, busy=False, result=result, error=error)


class Work:
    """Two lanes, so the tools can be used while a scan is running."""

    def __init__(self):
        self.scanner, self.desk = Lane("scanner"), Lane("desk")

    def start(self, kind, do):
        return (self.scanner if kind in ("scan", "page", "back", "look", "setup", "glass") else self.desk).start(kind, do)

    def busy(self):
        return self.scanner.state["busy"] or self.desk.state["busy"]


work = Work()
secret = secrets.token_urlsafe(24)


# ---------------------------------------------------------------- what the page can ask for

def settings():
    return app.load()


def home():
    return app.home_of(settings())


def state(_):
    cfg = settings()
    out = dict(version=__version__, ready=bool(cfg.get("folder")), work=work.scanner.state,
               desk=work.desk.state)
    own = {n: app.own_sounds(n) for n in ("finished", "failed")}
    out["sounds"] = {n: f[0].name if f else None for n, f in own.items()}
    if out["ready"]:
        h = home()
        known, check = store.details(h), store.to_check(h)
        photos = []
        for n in store.numbers(h):
            story = store.story_file(h, n)
            photos.append(dict(known["photos"].get(n, {}), number=n, check=check.get(n, []),
                               changed=(store.finished(h) / f"{n}.png").stat().st_mtime_ns // 1_000_000,
                               story=story.name if story else None,
                               backs=(h / "Backs" / f"{n}.png").exists()))
        full = h / "Full scans"
        scans = sorted((f for f in full.glob("*.png")), key=lambda f: f.stat().st_mtime, reverse=True)
        p = store.progress(h, cfg.get("total", 0))
        out.update(photos=photos, folder=str(h), progress=dict(p, text=store.progress_text(p)),
                   scans=[dict(name=f.name, saved=known["scans"].get(f.name, [])) for f in scans[:60]],
                   settings={k: cfg.get(k) for k in
                             ("vendor", "model", "dpi", "height", "tested", "choose", "total")},
                   improve=improving(cfg), improved=improved(h, cfg), looks=documents.LOOKS,
                   documents=[dict(d, pdf=bool(d.get("pdf")) and (h / "Documents" / d["pdf"]).exists())
                              for d in documents.load(h)["documents"]],
                   glass=dict(width=cfg["caps"]["width"], height=cfg["caps"]["height"]))
    return out


def improving(cfg):
    """How photos are improved: what to do, and where the better ones go."""
    return dict(dict(colour=True, dust=True, keep=True, folder=app.IMPROVED), **cfg.get("improve", {}))


def improved(h, cfg):
    try:
        folder = app.improved_folder(h, improving(cfg)["folder"])
        return [dict(number=n, changed=(folder / f"{n}.png").stat().st_mtime_ns // 1_000_000)
                for n in store.numbers(h) if (folder / f"{n}.png").exists()]
    except (Trouble, OSError):
        return []


def scan_file(name, place="Full scans"):
    f = home() / place / str(name)
    if f.parent != home() / place or f.suffix != ".png" or not f.exists():
        raise Trouble("That scan is not there any more.")
    return f


def open_scan(name, place="Full scans"):
    with Image.open(scan_file(name, place)) as im:
        im.load()
    return im, round(im.info.get("dpi", (settings().get("dpi", 600),))[0])


def boxes_in(name):
    im, dpi = open_scan(name)
    return dict(scan=name, width=im.width, height=im.height, dpi=dpi, boxes=found(im, dpi))


def found(im, dpi):
    return [{k: p[k] for k in ("cx", "cy", "w", "h", "angle", "odd", "cut")} for p in find_photos(im, dpi)]


def start_scan(_):
    cfg, h = settings(), home()

    def do(say):
        try:
            path, im = app.take_scan(cfg, h, say)
        except scanner.ScanError as e:
            app.alert(False, "The scan failed. Unplug the scanner and plug it back in.")
            raise scanner.ScanError(f"The scan failed: {e}\nLeave the photos where they are, unplug the "
                                    "scanner, plug it back in, and try again.")
        say("Finding the photos...")
        out = dict(scan=path.name, width=im.width, height=im.height, dpi=cfg["dpi"])
        if cfg.get("choose"):
            out["boxes"] = found(im, cfg["dpi"])
        else:
            out["saved"] = store.save_photos(im, cfg["dpi"], h, say=say, scan=path.name)
        n = len(out.get("boxes", out.get("saved")))
        threading.Thread(target=app.alert, args=(n > 0, f"Found {n}. Ready for the next batch."),
                         daemon=True).start()
        return out
    return dict(id=work.start("scan", do))


def scan_page(q):
    """Scan paper. The person then chooses the edges and the look."""
    cfg, h = settings(), home()
    first = scan_file(q["rest_of"], "Document scans") if q.get("rest_of") else None

    def do(say):
        try:
            path, im, dpi, joined = app.scan_document(cfg, h, say, first)
        except scanner.ScanError as e:
            app.alert(False, "The scan failed. Unplug the scanner and plug it back in.")
            raise scanner.ScanError(f"The scan failed: {e}\nLeave the page where it is, unplug the scanner, "
                                    "plug it back in, and try again.")
        threading.Thread(target=app.alert, args=(True, "The page is scanned."), daemon=True).start()
        boxes = [{k: p[k] for k in ("cx", "cy", "w", "h", "angle", "odd", "cut")}
                 for p in documents.find_pages(im, dpi)]
        return dict(scan=path.name, width=im.width, height=im.height, dpi=dpi, boxes=boxes, joined=joined,
                    document=q.get("document"), paper=True)
    return dict(id=work.start("page", do))


def save_pages(q):
    name, wanted = q["scan"], q["boxes"]
    scan_file(name, "Document scans")
    if not wanted or len(wanted) > 20:
        raise Trouble("There is nothing to save.")
    looks = documents.clean_look(q)

    def do(say):
        im, dpi = open_scan(name, "Document scans")
        doc = documents.add_pages(home(), im, dpi, [clean_box(b, im) for b in wanted], q.get("document"),
                                  q.get("title", ""), say=say, **looks)
        return dict(document=doc["id"], count=len(doc["pages"]))
    return dict(id=work.start("save", do))


def change_page(q):
    more = {k: q[k] for k in ("look", "bright", "contrast", "sharp", "turn", "move", "everywhere") if k in q}
    documents.change_page(home(), q["page"], **more)


def make_pdf(q):
    def do(say):
        return dict(file=documents.make_pdf(home(), q["document"], say).name)
    return dict(id=work.start("pdf", do))


def save_pictures(q):
    def do(say):
        made = documents.save_pictures(home(), q["document"], say)
        app.show_folder(home() / "Documents")
        return dict(names=[f.name for f in made])
    return dict(id=work.start("pictures", do))


def clean_box(b, im):
    try:
        out = {k: float(b[k]) for k in ("cx", "cy", "w", "h", "angle")}
        turn = b.get("turn")
        turn = None if turn is None else int(turn)
    except (KeyError, TypeError, ValueError):
        raise Trouble("One of the boxes is not right. Please try again.")
    good = (all(abs(v) < 1e6 for v in out.values()) and min(out["w"], out["h"]) >= 20
            and max(out["w"], out["h"]) <= 2 * max(im.size)
            and 0 <= out["cx"] <= im.width and 0 <= out["cy"] <= im.height
            and turn in (None, 0, 90, 180, 270))
    if not good:
        raise Trouble("One of the boxes is too small or lies outside the scan.")
    return dict(out, turn=turn)


def save_boxes(q):
    name, wanted = q["scan"], q["boxes"]
    scan_file(name)
    if not wanted or len(wanted) > 60:
        raise Trouble("There is nothing to save.")

    def do(say):
        im, dpi = open_scan(name)
        boxes = [clean_box(b, im) for b in wanted]
        return dict(saved=store.save_photos(im, dpi, home(), boxes, say=say, scan=name))
    return dict(id=work.start("save", do))


def join_boxes(q):
    boxes = [{k: float(b[k]) for k in ("cx", "cy", "w", "h", "angle")} for b in q["boxes"]]
    if len(boxes) < 2:
        raise Trouble("Pick at least two boxes to join.")
    b = store.join(boxes)
    return {k: b[k] for k in ("cx", "cy", "w", "h", "angle")}


def choose_scanner(q):
    """Save the scanner, quality and folder. The glass is tested afterwards."""
    old, picked = settings(), q.get("scanner")
    if not picked and not old.get("caps"):
        raise Trouble("Look for your scanner first, so I can check it is there.")
    folder = str(q["folder"]).strip()
    path = Path(folder).expanduser()
    if not folder or not path.is_absolute():
        raise Trouble("Write the whole folder name, for example ~/Pictures/Scanned Photos")
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise Trouble(f"I cannot use that folder: {e.strerror}")

    def do(say):
        if not picked:                           # only the quality or folder changed
            app.save(dict(settings(), folder=folder, dpi=scanner.nearest_dpi(
                old["caps"], 300 if q["quality"] == "good" else 600)))
            return dict(ok=True)
        say("Asking the scanner what it can do...")
        match = [s for s in scanner.list_scanners() if s["name"] == picked]
        if not match:
            raise Trouble("That scanner has gone. Plug it in and look again.")
        s, caps = match[0], scanner.capabilities(picked)
        same = (old.get("vendor"), old.get("model")) == (s["vendor"], s["model"])
        app.save(dict(vendor=s["vendor"], model=s["model"], caps=caps, folder=folder,
                      dpi=scanner.nearest_dpi(caps, 300 if q["quality"] == "good" else 600),
                      height=old["height"] if same else caps["height"],
                      tested=bool(same and old.get("tested")),
                      choose=old.get("choose", False), total=old.get("total", 0)))
        return dict(ok=True)
    return dict(id=work.start("setup", do))


def test_glass(_):
    cfg = settings()
    if not cfg["caps"]["height"]:
        raise Trouble("This scanner does not say how long its glass is, so all of it is scanned.")

    def do(say):
        answer = app.reach_runs(app.connected(cfg), cfg["caps"], say=say)
        lines = []
        if answer["sure"]:
            app.describe(answer, cfg["caps"]["width"], print=lines.append)
            app.save(dict(settings(), height=answer["usable"], tested=True))
        else:
            lines.append("The page was too plain to be sure. Try one with more print and pictures, "
                         "covering the glass right to the far end.")
        threading.Thread(target=app.alert, args=(answer["sure"], "The glass test is finished."),
                         daemon=True).start()
        return dict(answer, text="\n".join(lines).strip())
    return dict(id=work.start("glass", do))


def change_settings(q):
    cfg = settings()
    home()
    if "choose" in q:
        cfg["choose"] = bool(q["choose"])
    if "total" in q:
        cfg["total"] = max(0, min(1_000_000, int(q["total"] or 0)))
    if "improve" in q:
        new = q["improve"]
        folder = str(new.get("folder") or app.IMPROVED).strip()
        app.improved_folder(home(), folder)      # complain now, not after the work
        cfg["improve"] = dict({k: bool(new.get(k, True)) for k in ("colour", "dust", "keep")}, folder=folder)
    app.save(cfg)
    return dict(ok=True)


def improve(q):
    h, how = home(), improving(settings())
    names = [store.photo_path(h, n).stem for n in q.get("numbers") or store.numbers(h)]
    keep = how["keep"] or bool(q.get("copy"))    # looking at one better copy never changes the photo

    def do(say):
        count = [0]

        def tell(text):
            count[0] += 1
            say(f"{text} ({count[0]} of {len(names)})")
        folder = app.improve_photos(h, names, how["colour"], how["dust"], tell, how["folder"], keep)
        return dict(count=count[0], folder=folder.name, kept=keep)
    return dict(id=work.start("improve", do))


# ---------------------------------------------------------------- albums, from any pictures

listed = {}                                      # files in other folders that the person asked to see


def look_in(q):
    """The pictures in a folder the person chose."""
    path = Path(str(q["folder"]).strip()).expanduser()
    if not path.is_absolute() or not path.is_dir():
        raise Trouble("I cannot find that folder. Write the whole name, for example ~/Pictures/Holiday")
    try:
        files = albums.pictures_in(path)
    except OSError as e:
        raise Trouble(f"I cannot open that folder: {e.strerror}")
    out = []
    for f in files[:5000]:
        key = hashlib.sha256(str(f).encode("utf-8", "surrogateescape")).hexdigest()[:20]
        listed[key] = f
        out.append(dict(key=f"file:{key}", name=f.name, pdf=f.suffix.lower() == ".pdf"))
    if not out:
        raise Trouble("There are no pictures in that folder.")
    return dict(folder=str(path), items=out)


def listed_file(key):
    if key not in listed or not listed[key].exists():
        raise Trouble("That file is not there any more. Open its folder again.")
    return listed[key]


def album_item(h, cfg, key):
    kind, _, name = str(key).partition(":")
    if kind == "photo":
        return albums.photo(h, name)
    if kind == "better":
        return albums.photo(h, name, app.improved_folder(h, improving(cfg)["folder"]))
    if kind == "page":
        return albums.page(h, name)
    if kind == "file":
        return albums.file(listed_file(name))
    raise Trouble("I do not know that kind of picture.")


def album(q):
    h, cfg = home(), settings()
    title, as_pdf = str(q.get("title") or "Our family album")[:200], bool(q.get("pdf"))
    items = [album_item(h, cfg, k) for k in q["items"]] if "items" in q else None

    def do(say):
        if items is None:
            made = app.make_album(h, title, None, as_pdf, say)
        else:
            made = albums.export(h, title, items, str(q.get("note") or "")[:5000],
                                 str(q.get("order") or "picked"), as_pdf, say=say)
        app.show_folder(made.parent if as_pdf else made)
        return dict(name=made.name, pdf=as_pdf, count=len(items) if items else len(store.numbers(h)))
    return dict(id=work.start("album", do))


def show(q):
    places = dict(folder="", finished="Finished Photos", scans="Full scans", removed="Removed photos",
                  backs="Backs", stories="Stories", documents="Documents", albums="Albums",
                  before="Before improving")
    if q["what"] == "improved":
        path = app.improved_folder(home(), improving(settings())["folder"])
    else:
        path = home() / places[q["what"]]
    if not path.exists():
        raise Trouble("That folder is not there yet. It is made when it is needed.")
    app.show_folder(path)


def look_for_scanners(_):
    def do(say):
        say("Looking for scanners. This can take a minute...")
        return dict(scanners=scanner.list_scanners())
    return dict(id=work.start("look", do))


def play_sound(q):
    if q["name"] not in ("finished", "failed"):
        raise Trouble("There is no such sound.")
    if not app.MAC:
        raise Trouble("Sounds only work on a Mac for now.")
    threading.Thread(target=app.play, args=(q["name"],), daemon=True).start()


ASK = {
    "state": state,
    "look": look_for_scanners,
    "setup": choose_scanner,
    "settings": change_settings,
    "glass": test_glass,
    "scan": start_scan,
    "boxes": lambda q: boxes_in(q["scan"]),
    "join": join_boxes,
    "save": save_boxes,
    "turn": lambda q: store.turn_photo(home(), q["number"], int(q["degrees"])),
    "remove": lambda q: dict(moved=store.remove_photo(home(), q["number"]).name),
    "details": lambda q: store.set_details(home(), q["number"],
                                           **{k: q[k] for k in store.FIELDS if k in q}),
    "checked": lambda q: store.unnote(home(), store.photo_path(home(), q["number"]).stem),
    "back": lambda q: dict(id=work.start("back", lambda say: app.scan_back(
        settings(), home(), store.photo_path(home(), q["number"]).stem, say))),
    "duplicates": lambda q: dict(id=work.start("duplicates", lambda say: (
        say("Comparing your photos..."), dict(groups=app.find_duplicates(home())))[1])),
    "improve": improve,
    "folder": look_in,
    "album": album,
    "page": scan_page,
    "save-pages": save_pages,
    "change-page": change_page,
    "name-document": lambda q: documents.rename(home(), q["document"], q["title"]),
    "remove-page": lambda q: documents.remove(home(), page=q["page"]),
    "remove-document": lambda q: documents.remove(home(), q["document"]),
    "pdf": make_pdf,
    "pictures": save_pictures,
    "show": show,
    "normal-sound": lambda q: app.set_sound(q["name"]),
    "sound": play_sound,
}


# ---------------------------------------------------------------- pictures

def first_page(path):
    """A picture of the first page of a PDF. Macs can make one; elsewhere there is none."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "page.png"
        try:
            subprocess.run(["sips", "-s", "format", "png", "-Z", "1800", str(path), "--out", str(out)],
                           capture_output=True, timeout=60)
            with Image.open(out) as im:
                im.load()
        except (OSError, subprocess.SubprocessError):
            raise Trouble("I cannot show that PDF.")
    white = Image.new("RGB", im.size, "white")
    white.paste(im, mask=im.getchannel("A") if im.mode == "RGBA" else None)
    return white


def small_picture(path, size, name=None):
    """A smaller JPEG of a picture, kept so that it only has to be made once."""
    changed = path.stat().st_mtime_ns
    keep, name = home() / ".thumbs", name or f"{path.parent.name}-{path.stem}"
    target = keep / f"{name}-{size}-{changed}.jpg"
    if not target.exists():
        keep.mkdir(exist_ok=True)
        with first_page(path) if path.suffix.lower() == ".pdf" else Image.open(path) as im:
            im = im.reduce(max(1, max(im.size) // (size * 2))) if max(im.size) > size * 2 else im
            im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((size, size), Image.LANCZOS)
        part = target.with_name(f"{target.name}.{threading.get_ident()}")
        im.save(part, "JPEG", quality=86)
        part.replace(target)
        for old in keep.glob(f"{glob.escape(name)}-{size}-*.jpg"):
            if old != target:
                old.unlink()
    return target


def with_look(path, size, page):
    """A page of a document the way it was chosen to look."""
    with Image.open(small_picture(path, 1600, f"paper-{path.parent.name}-{path.stem}")) as im:
        im.load()
    if size < 1600:
        im.thumbnail((size, size), Image.LANCZOS)
    out = io.BytesIO()
    documents.finish(im, page).convert("RGB").save(out, "JPEG", quality=88)
    return out.getvalue()


def picture(parts, ask=None):
    """A file, or the picture itself."""
    kind, name = parts
    h = home()
    if kind in ("item", "small"):                # anything that can go in an album
        what, _, name = name.partition(":")
        size = 1800 if kind == "item" else 480
        if what == "photo":
            return small_picture(store.photo_path(h, name), size)
        if what == "better":
            f = app.improved_folder(h, improving(settings())["folder"]) / store.photo_path(h, name).name
            return small_picture(f, size, f"better-{f.stem}")
        if what == "page":
            page = documents.find_page(documents.load(h), name)[1]
            return with_look(documents.page_file(h, name), size, page)
        if what == "file":
            return small_picture(listed_file(name), size, f"file-{name}")
        return None
    if kind == "paper":                          # a scan of paper, with a look put on to try it
        looks = documents.clean_look({k: v[0] for k, v in (ask or {}).items()})
        return with_look(scan_file(name, "Document scans"), 300 if "small" in (ask or {}) else 1600, looks)
    if kind == "pdf":
        return documents.pdf_file(h, name) if name.isdigit() else listed_file(name)
    if kind in ("thumb", "photo"):
        return small_picture(store.photo_path(h, name), 480 if kind == "thumb" else 1800)
    if kind == "scan":
        return small_picture(scan_file(name), 1800)
    if kind == "back":
        f = h / "Backs" / store.photo_path(h, name).name
        return small_picture(f, 1400) if f.exists() else None
    if kind == "better":
        f = app.improved_folder(h, improving(settings())["folder"]) / store.photo_path(h, name).name
        return small_picture(f, 1800, f"better-{f.stem}") if f.exists() else None
    if kind == "story":
        return store.story_file(h, store.photo_path(h, name).stem)


# ---------------------------------------------------------------- the web server

class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "OldScannerRescue"
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def reply(self, code, body=b"", kind="application/json", extra=()):
        frame = "'self'" if kind == "application/pdf" else "'none'"
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; "
                         # a PDF is shown in a frame, but only inside our own page
                         f"frame-ancestors {frame}; base-uri 'none'; form-action 'none'")
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def allowed(self):
        """Only this app's own page, on this computer, may ask for anything."""
        port = self.server.server_address[1]
        if self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return False
        crumbs = re.findall(r"rescue=([\w-]+)", self.headers.get("Cookie", ""))
        return any(secrets.compare_digest(c, secret) for c in crumbs)

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        given = urllib.parse.parse_qs(url.query).get("key", [""])[0]
        if url.path == "/" and secrets.compare_digest(given.encode(), secret.encode()):
            return self.reply(303, extra=[("Location", "/"), (
                "Set-Cookie", f"rescue={secret}; HttpOnly; SameSite=Strict; Path=/")])
        if not self.allowed():
            return self.reply(403, b"Please open the app again from the Terminal or its icon.",
                              "text/plain")
        try:
            if url.path in FILES:
                f = PAGES / FILES[url.path]
            else:
                parts = [urllib.parse.unquote(p) for p in url.path.strip("/").split("/")]
                f = picture(parts, urllib.parse.parse_qs(url.query)) if len(parts) == 2 else None
            if not f:
                return self.reply(404)
            if isinstance(f, bytes):
                return self.reply(200, f, "image/jpeg")
            kind = {".m4a": "audio/mp4", ".webm": "audio/webm"}.get(f.suffix)
            kind = kind or mimetypes.guess_type(f.name)[0] or "application/octet-stream"
            self.reply(200, f.read_bytes(), kind + ("; charset=utf-8" if kind.startswith("text") else ""))
        except (Trouble, OSError, ValueError):
            self.reply(404)

    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0)
        # other web pages cannot send this header, so they cannot press our buttons
        if not self.allowed() or self.headers.get("X-Rescue") != "1" or not 0 <= size <= MAX_BODY:
            self.close_connection = True
            return self.reply(403)
        body = self.rfile.read(size)
        what = self.path.strip("/")
        try:
            if what == "quit":
                if work.busy():
                    raise Trouble("Please wait until the last job is finished.")
                self.reply(200, b"{}")
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            if what.startswith("story/"):
                out = dict(story=store.save_story(home(), what[6:], self.headers.get("Content-Type", ""),
                                                  body))
            elif what.startswith("own-sound/"):
                name, _, kind = what[10:].partition("/")
                out = app.set_sound(name, "." + kind.lower(), body)
            elif what in ASK:
                out = ASK[what](json.loads(body or b"{}"))
            else:
                return self.reply(404)
            self.reply(200, json.dumps(out if out is not None else {}).encode())
        except (Trouble, scanner.ScanError) as e:
            self.reply(400, json.dumps(dict(error=str(e))).encode())
        except (KeyError, TypeError, ValueError):
            self.reply(400, json.dumps(dict(error="I did not understand that.")).encode())
        except Exception as e:
            traceback.print_exc()
            self.reply(500, json.dumps(dict(error=f"Something went wrong: {e}")).encode())


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_server(port=8737):
    for p in (port, 0):                          # if that port is taken, any free one will do
        try:
            return Server(("127.0.0.1", p), Handler)
        except OSError:
            if not p:
                raise


def serve():
    lock = app.only_one()                        # noqa: F841  (held until we finish)
    app.stay_awake()
    web = make_server(int(os.environ.get("RESCUE_PORT", "8737")))
    address = f"http://127.0.0.1:{web.server_address[1]}/?key={secret}"
    print("\n  The app is open in your browser. Keep this window open while you use it.")
    print(f"  If it did not open, go to:\n  {address}\n")
    print("  To stop, press Quit in the app, or Control-C here.", flush=True)
    if not os.environ.get("RESCUE_QUIET"):
        webbrowser.open(address)
    try:
        web.serve_forever()
    finally:
        web.server_close()
    print("Closed.")
