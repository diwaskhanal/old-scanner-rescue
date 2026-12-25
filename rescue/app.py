"""Family photo scanner for old scanners. See README.md and docs/guide.md."""
import argparse
import datetime
import fcntl
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image

from . import __version__, albums, documents, duplicates, improve, reach, scanner, store
from .cutter import find_photos, slipped
from .store import Trouble

CONFIG = Path(os.environ.get("RESCUE_CONFIG", "~/.config/old-scanner-rescue.json")).expanduser()
MAC = sys.platform == "darwin"


# ---------------------------------------------------------------- settings

def load():
    try:
        return json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        return {}


def save(cfg):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, indent=2) + "\n")


def home_of(cfg):
    if not cfg.get("folder"):
        raise Trouble("Run ./scan setup first.")
    home = Path(cfg["folder"]).expanduser()
    home.mkdir(parents=True, exist_ok=True)
    return home


def ask(question, default=""):
    return input(f"{question} [{default}]: " if default else f"{question}: ").strip() or default


def only_one():
    """Two windows must not use the scanner at once. Keep what this returns."""
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    lock = open(CONFIG.with_suffix(".lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise Trouble("The scanner tool is already open in another window. Use that one.")
    return lock


def stay_awake():
    if MAC and not os.environ.get("RESCUE_QUIET"):
        subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])


# ---------------------------------------------------------------- sounds

SOUND_KINDS = (".mp3", ".m4a", ".wav", ".aif", ".aiff")


def own_sounds(name):
    folder = Path(__file__).resolve().parent.parent / "my sounds"
    return [f for f in sorted(folder.glob("*"))
            if f.stem.lower() == name and f.suffix.lower() in SOUND_KINDS]


def sounds_for(name):
    """The sound files to try, best first: the user's own, then the one we ship."""
    return own_sounds(name) + [Path(__file__).resolve().parent.parent / "sounds" / f"{name}.wav"]


def set_sound(name, kind=None, data=None):
    """Use somebody's own sound, or without one go back to ours. The earlier one is kept."""
    if name not in ("finished", "failed"):
        raise Trouble("There is no such sound.")
    folder = Path(__file__).resolve().parent.parent / "my sounds"
    folder.mkdir(exist_ok=True)
    new = None
    if data is not None:
        if kind not in SOUND_KINDS:
            raise Trouble("Choose an MP3, M4A, WAV or AIFF file.")
        new = folder / f"new {name}{kind}"
        new.write_bytes(data)
        if not data or (MAC and subprocess.run(["afinfo", str(new)], capture_output=True).returncode):
            new.unlink()
            raise Trouble("That file cannot be played. Try another one.")
    for f in own_sounds(name):
        n = 1
        while (folder / f"earlier {name} {n}{f.suffix}").exists():
            n += 1
        f.rename(folder / f"earlier {name} {n}{f.suffix}")
    if new:
        new.rename(folder / f"{name}{kind}")


def play(name):
    """Play a sound, for 15 seconds at most. Returns the file that worked."""
    for f in sounds_for(name):
        if subprocess.run(["afplay", "-t", "15", str(f)], capture_output=True).returncode == 0:
            return f
        print(f"Could not play {f.name}.")


def try_sounds():
    if not MAC:
        print("Sounds only work on a Mac for now.")
        return
    for name, when in (("finished", "a scan is done"), ("failed", "a scan went wrong")):
        print(f"When {when}: {sounds_for(name)[0].name}", flush=True)
        play(name)
    print("To use your own, put files named finished and failed in the 'my sounds' folder.")


def alert(good, text):
    """Pop-up and sound: a horn when all is well, a siren when it is not."""
    if os.environ.get("RESCUE_QUIET"):
        return
    try:
        if MAC:
            subprocess.run(["osascript", "-e", "on run a", "-e",
                            'display notification (item 1 of a) with title "Photo scanner"',
                            "-e", "end run", text], capture_output=True)
            play("finished" if good else "failed")
        else:
            print("\a", end="", flush=True)
            if shutil.which("notify-send"):
                subprocess.run(["notify-send", "Photo scanner", text], capture_output=True)
    except OSError:
        pass


# ---------------------------------------------------------------- choosing a scanner

def choose_scanner():
    print("Looking for scanners. This can take a minute...", flush=True)
    found = scanner.list_scanners()
    if not found:
        raise scanner.ScanError(
            "No scanner found. Check the cable, and any lock switch under the scanner.\n"
            "See whether yours is supported: http://www.sane-project.org/sane-supported-devices.html")
    for n, s in enumerate(found, 1):
        print(f"  {n}. {s['vendor']} {s['model']}")
    pick = "1"
    if len(found) > 1:
        pick = ask("Which one? Type its number", "1")
    if not pick.isdigit() or not 1 <= int(pick) <= len(found):
        raise scanner.ScanError("That is not one of the numbers.")
    return found[int(pick) - 1]


def connected(cfg):
    """The saved scanner's address now. It changes when it is plugged in again."""
    for s in scanner.list_scanners():
        if (s["vendor"], s["model"]) == (cfg["vendor"], cfg["model"]):
            return s["name"]
    raise scanner.ScanError(f"Cannot find the {cfg['vendor']} {cfg['model']}. Is it plugged in?")


# ---------------------------------------------------------------- how far can it scan?

def reach_runs(device, caps, runs=2, say=print):
    """Scan the whole glass a few times and work out how much of it is good."""
    dpi, results = scanner.nearest_dpi(caps, 75), []
    with tempfile.TemporaryDirectory() as tmp:
        for n in range(1, runs + 1):
            say(f"Test {n} of {runs}...")
            path = os.path.join(tmp, "test.png")
            scanner.scan(device, caps, dpi, caps["height"], path)
            with Image.open(path) as im:
                results.append(reach.measure(im, dpi))
    return reach.verdict(results, caps["height"])


def reach_test(device, caps):
    """Ask for a newspaper page and test the glass. Returns a verdict, or None if unknown."""
    if not caps["height"]:
        print("This scanner does not say how long its glass is, so I will scan all of it.")
        return None
    print("\nHOW FAR CAN IT SCAN?")
    print("Old scanners sometimes get stuck partway down. Let's check yours.")
    print("  1. Take any photos off the glass.")
    print("  2. Cover the WHOLE glass with a newspaper or magazine page, busy side down.")
    print("  3. Close the lid.")
    print("If you hear grinding, unplug the scanner straight away.\n")
    while True:
        if ask("Press Return when ready, or type s to skip").lower() == "s":
            return None
        try:
            answer = reach_runs(device, caps, say=lambda t: print(t, flush=True))
        except scanner.ScanError as e:
            print("The test scan failed:", e)
            return None
        if answer["sure"]:
            return answer
        print("\nThe page was too plain to be sure. Try one with more print and pictures,")
        print("covering the glass right to the far end.")


def describe(answer, width, print=print):
    cm = answer["usable"] / 10
    if not answer["stalled"]:
        print(f"\nYour scanner can scan the whole glass ({cm:.1f} cm).")
    else:
        share = round(100 * answer["usable"] / answer["full"])
        print(f"\nYour scanner gets stuck partway. You can use the first {cm:.1f} cm of "
              f"{answer['full'] / 10:.1f} cm ({share}%).")
        print("Measure from the end where scanning starts. Often an arrow marks it.")
        if answer["varies"]:
            print("It got stuck in a different place each time, so this may get worse.")
        if answer["usable"] < 90:
            print("That is too short for most photos. It may need repair.")
    n = reach.photos_that_fit(width or 210, answer["usable"])
    if n:
        print(f"Room for at least {n} standard small print{'s' if n > 1 else ''} (9 x 13 cm) at a time.")


# ---------------------------------------------------------------- setup

def setup():
    chosen = choose_scanner()
    print(f"\nUsing: {chosen['vendor']} {chosen['model']}")
    caps = scanner.capabilities(chosen["name"])
    old = load()
    cfg = dict(vendor=chosen["vendor"], model=chosen["model"], caps=caps,
               choose=old.get("choose", False), total=old.get("total", 0))
    quality = ask("Quality: 1 = good and fast (300 dpi), 2 = best for photos (600 dpi)", "2")
    cfg["dpi"] = scanner.nearest_dpi(caps, 300 if quality == "1" else 600)
    cfg["folder"] = ask("Folder for your photos", old.get("folder", "~/Pictures/Scanned Photos"))
    answer = reach_test(chosen["name"], caps)
    if answer:
        describe(answer, caps["width"])
    cfg["height"] = answer["usable"] if answer else caps["height"]
    cfg["tested"] = bool(answer)
    save(cfg)
    print("\nSaved. You can change this any time with: ./scan setup")
    return cfg


def check():
    cfg = load() or setup()
    answer = reach_test(connected(cfg), cfg["caps"])
    if answer:
        describe(answer, cfg["caps"]["width"])
        cfg.update(height=answer["usable"], tested=True)
        save(cfg)


# ---------------------------------------------------------------- scanning

def take_scan(cfg, home, say=print, place="Full scans"):
    """Scan the glass, again if it came out damaged. Returns the file and the picture."""
    full = home / place
    full.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H.%M.%S")
    part, final = full / f"{stamp}.part", full / f"{stamp}.png"
    say("Scanning... keep the lid closed.")
    try:
        for attempt in (1, 2):                   # old scanners often fail just once
            try:
                scanner.scan(connected(cfg), cfg["caps"], cfg["dpi"], cfg["height"], part)
                with Image.open(part) as im:
                    im.load()
                if slipped(im):
                    raise scanner.ScanError("Part of the picture got lost on the way.")
                break
            except (scanner.ScanError, OSError) as e:
                if attempt == 2:
                    raise scanner.ScanError(str(e))
                say(f"{e}\nTrying once more. Leave the photos where they are...")
                time.sleep(3)
        part.rename(final)
    finally:
        if part.exists():
            part.unlink()
    return final, im


def choose_boxes(im, boxes):
    """Show what was found and let the person decide how to save it."""
    if not boxes:
        return boxes
    with tempfile.TemporaryDirectory() as tmp:
        picture = Path(tmp) / "What I found.jpg"
        store.preview(im, boxes).save(picture, quality=88)
        if MAC and not os.environ.get("RESCUE_QUIET"):
            subprocess.run(["open", str(picture)])
        print(f"\nI found {len(boxes)}. The numbers are on the picture that just opened.")
        print("  Return   save them all, each in its own file")
        print("  1+2 3    save 1 and 2 together as one picture, save 3, leave out the rest")
        print("  0        save nothing")
        while True:
            answer = ask("How should I save them?")
            if answer == "0":
                return []
            try:
                groups = store.parse_choice(answer, len(boxes))
                return [store.join([boxes[n] for n in g]) for g in groups]
            except Trouble as e:
                print(e)


def scan_batch(cfg, home):
    try:
        path, im = take_scan(cfg, home, say=lambda t: print(t, flush=True))
    except scanner.ScanError as e:
        print(f"\nThe scan failed: {e}")
        print("Unplug the scanner, plug it back in, and try again.")
        alert(False, "The scan failed. Unplug the scanner and plug it back in.")
        return False
    boxes = None
    if cfg.get("choose"):
        boxes = find_photos(im, cfg["dpi"])
        alert(bool(boxes), f"Found {len(boxes)}. Choose how to save them.")
        chosen = choose_boxes(im, boxes)
        if boxes and not chosen:
            print("Nothing saved. The whole scan is still in Full scans.")
            return False
        boxes = chosen
    n = len(store.save_photos(im, cfg["dpi"], home, boxes, scan=path.name))
    what = f"Found {n} photo" + ("" if n == 1 else "s") if boxes is None else f"Saved {n}"
    print(f"\n  DONE. {what}.", end=" ")
    print("" if boxes is not None else
          "If that is not how many you put in, spread them out and scan again.")
    if cfg.get("total"):
        print(" ", store.progress_text(store.progress(home, cfg["total"])))
    if boxes is None:
        alert(n > 0, f"{what}. Ready for the next batch.")
    return n > 0


def loop():
    cfg = load() or setup()
    home = home_of(cfg)
    lock = only_one()                            # noqa: F841  (held until we finish)
    stay_awake()
    print(f"\n  PHOTO SCANNER: {cfg['vendor']} {cfg['model']}\n")
    print("  1. Lay photos face down at the end where scanning starts. Close the lid.")
    if cfg["height"]:
        print(f"     Only the first {cfg['height'] / 10:.1f} cm of the glass is scanned.")
    print("  2. Press Return here.")
    print("  3. Do something else until you hear the horn.\n")
    while True:
        print("Ready. Press Return to scan ('o' opens the folder, 'q' quits).", flush=True)
        line = sys.stdin.readline()
        key = line.strip().lower()
        if not line or key == "q":
            return
        if key == "o":
            show_folder(home)
        elif not key:
            scan_batch(cfg, home)
            print()


def show_folder(path):
    if os.environ.get("RESCUE_QUIET"):
        return
    subprocess.run(["open" if MAC else "xdg-open", str(path)])


# ---------------------------------------------------------------- looking after the photos

def recut(cfg, home, files, choose=False):
    for f in files:
        with Image.open(f) as im:
            im.load()
        dpi = round(im.info.get("dpi", (cfg.get("dpi", 600),))[0])
        boxes = choose_boxes(im, find_photos(im, dpi)) if choose else None
        if boxes != []:
            store.save_photos(im, dpi, home, boxes, scan=Path(f).name)


OURS = ".made by Old Scanner Rescue"
IMPROVED = "Improved photos"
TAKEN = ("Finished Photos", "Full scans", "Backs", "Removed photos", "Stories", "Documents", "Document scans",
         "Albums", "Before improving", "Tool files", "Old test scans", ".thumbs")


def improved_folder(home, name=None, make=False):
    """Where better copies go: a name inside the photo folder, or a whole path.

    Copies are called 0001.png and so on, so a folder with other files in it is refused.
    """
    path = Path(str(name or IMPROVED).strip()).expanduser()
    path = path if path.is_absolute() else home / path
    real, base = Path(os.path.realpath(path)), Path(os.path.realpath(home))
    low = str(real).lower() + "/"                # Macs do not tell big and small letters apart
    if (str(base).lower() + "/").startswith(low) or any(
            low.startswith(str(base / t).lower() + "/") for t in TAKEN):
        raise Trouble("That folder is used for something else. Choose another name.")
    if real.exists() and not real.is_dir():
        raise Trouble("That is a file, not a folder.")
    theirs = real.exists() and any(f.name != ".DS_Store" for f in real.iterdir())
    if theirs and real != base / IMPROVED and not (real / OURS).exists():
        raise Trouble("That folder already has other files in it. Choose a new or an empty one.")
    if make:
        try:
            real.mkdir(parents=True, exist_ok=True)
            (real / OURS).touch()
        except OSError as e:
            raise Trouble(f"I cannot use that folder: {e.strerror}")
    return real


def improve_photos(home, names, colour=True, dust=True, say=print, folder=None, keep=True):
    """Save better copies in their own folder, and leave the finished photos as they are.

    With keep off the better photo takes the place of the finished one. The original
    then moves to "Before improving", so it can always be put back.
    """
    if not colour and not dust:
        raise Trouble("Choose at least one thing to improve.")
    folder = improved_folder(home, folder, make=True) if keep else store.finished(home)
    for n in names:
        path = store.finished(home) / f"{int(n):04d}.png"
        while path.exists():
            seen = path.stat().st_mtime_ns
            with Image.open(path) as im:
                im.load()
            better, dpi = improve.improve(im, colour, dust), round(im.info.get("dpi", (600,))[0])
            with store._lock:
                if not path.exists():            # taken out while we were busy
                    break
                if path.stat().st_mtime_ns != seen:
                    continue                     # turned while we were busy, so start again
                if not keep:
                    away = home / "Before improving"
                    away.mkdir(exist_ok=True)
                    shutil.copy2(path, store.free_name(away, path.stem, ".png"))
                store.write_png(better, folder / path.name, dpi)
                store._stamp(folder / path.name, store.details(home)["photos"].get(path.stem, {}))
            say(f"Improved: {path.name}")
            break
    return folder


def make_album(home, title="Our family album", numbers=None, as_pdf=False, say=lambda *_: None):
    """An album of all photos, or of some, grouped by their album names."""
    items = [albums.photo(home, n) for n in (store.numbers(home) if numbers is None else numbers)]
    return albums.export(home, title, items, order="date" if numbers is None else "picked", as_pdf=as_pdf,
                         groups=numbers is None, say=say)


# ---------------------------------------------------------------- documents

def document_settings(cfg):
    """Writing is clear at 300 dpi, and the files stay small."""
    return dict(cfg, dpi=scanner.nearest_dpi(cfg["caps"], 300))


def scan_document(cfg, home, say=print, rest_of=None):
    """Scan paper. With rest_of, this is the other end of a page that is longer than the glass."""
    cfg = document_settings(cfg)
    path, im = take_scan(cfg, home, say, "Document scans")
    joined = None
    if rest_of:
        say("Joining the two halves...")
        with Image.open(rest_of) as first:
            first.load()
        whole = documents.join_halves(first, im, cfg["dpi"])
        joined = whole is not None
        if joined:
            path = path.with_name(f"{path.stem} joined.png")
            store.write_png(whole, path, cfg["dpi"])
            im = whole
    return path, im, cfg["dpi"], joined


def document_loop(cfg, home, title, look, pictures=False):
    lock = only_one()                            # noqa: F841  (held until we finish)
    stay_awake()
    doc = None
    print("Lay a page face down at the end where scanning starts, and close the lid.")
    while True:
        print("Press Return to scan a page, or q to finish.", flush=True)
        line = sys.stdin.readline()
        if not line or line.strip().lower() == "q":
            break
        try:
            _, im, dpi, _ = scan_document(cfg, home, say=lambda t: print(t, flush=True))
        except scanner.ScanError as e:
            print(f"\nThe scan failed: {e}\nUnplug the scanner, plug it back in, and try again.")
            alert(False, "The scan failed. Unplug the scanner and plug it back in.")
            continue
        doc = documents.add_pages(home, im, dpi, documents.find_pages(im, dpi), doc and doc["id"], title,
                                  look=look)
        print(f"Saved. {len(doc['pages'])} in this document.")
        alert(True, "The page is saved. Ready for the next one.")
    if doc:
        if pictures:
            print("The pictures are here:", *documents.save_pictures(home, doc["id"], say=lambda *_: None), sep="\n")
        else:
            print("The PDF is here:", documents.make_pdf(home, doc["id"], say=lambda *_: None))


_prints = {}


def find_duplicates(home):
    prints = {}
    for n in store.numbers(home):
        path = store.finished(home) / f"{n}.png"
        try:
            key = (str(path), path.stat().st_mtime_ns)
            if key not in _prints:
                with Image.open(path) as im:
                    _prints[key] = duplicates.fingerprint(im.reduce(max(1, min(im.size) // 200)))
        except FileNotFoundError:                # taken out while we were busy
            continue
        prints[n] = _prints[key]
    return duplicates.find(prints)


def scan_back(cfg, home, number, say=print):
    store.photo_path(home, number)               # complain before scanning, not after
    path, im = take_scan(cfg, home, say)
    folder = home / "Full scans" / "Backs"
    folder.mkdir(exist_ok=True)
    path.rename(folder / path.name)
    return store.save_back(im, cfg["dpi"], home, number)


def show_details(home, number):
    name = store.photo_path(home, number).stem
    mine = store.details(home)["photos"].get(name, {})
    print(f"Photo {name}")
    for key in store.FIELDS:
        value = mine.get(key, "")
        print(f"  {key + ':':9} {', '.join(value) if isinstance(value, list) else value or '-'}")


# ---------------------------------------------------------------- commands

def parser():
    p = argparse.ArgumentParser(prog="scan", description="Scan family photos with an old scanner. "
                                "With no command it starts scanning.")
    p.add_argument("--version", action="version", version=f"Old Scanner Rescue {__version__}")
    c = p.add_subparsers(dest="command", metavar="command")
    c.add_parser("app", help="open the app in your browser, to do everything with the mouse")
    c.add_parser("setup", help="choose the scanner, quality and folder")
    c.add_parser("check", help="test how much of the glass works")
    c.add_parser("list", help="show connected scanners")
    c.add_parser("sounds", help="hear the two sounds")
    q = c.add_parser("choose", help="decide yourself how each scan is saved: on or off")
    q.add_argument("state", choices=["on", "off"])
    q = c.add_parser("recut", help="cut saved full scans again")
    q.add_argument("files", nargs="+")
    q.add_argument("--choose", action="store_true", help="decide yourself how they are saved")
    q = c.add_parser("turn", help="turn a photo")
    q.add_argument("number")
    q.add_argument("way", choices=["left", "right", "over"])
    q = c.add_parser("remove", help="move photos to the Removed photos folder")
    q.add_argument("numbers", nargs="+")
    q = c.add_parser("details", help="show or change the date, place, caption, people and album of a photo")
    q.add_argument("number")
    q.add_argument("--date", help="1998, 1998-05 or 1998-05-23")
    q.add_argument("--place", help="where it was")
    q.add_argument("--caption")
    q.add_argument("--people", help="names with commas between them")
    q.add_argument("--album")
    q = c.add_parser("find", help="find photos by name, album, date or words")
    q.add_argument("words", nargs="+")
    q = c.add_parser("back", help="scan the back of a photo and read the writing on it")
    q.add_argument("number")
    q = c.add_parser("improve", help="make copies with better colours and less dust")
    q.add_argument("numbers", nargs="*", help="which photos (default: all)")
    q.add_argument("--no-colour", action="store_true")
    q.add_argument("--no-dust", action="store_true")
    q.add_argument("--folder", help="where the copies go (default: Improved photos)")
    q.add_argument("--replace", action="store_true",
                   help="use them in place of the finished photos; the originals move to Before improving")
    c.add_parser("duplicates", help="look for photos scanned twice")
    q = c.add_parser("progress", help="how many are done, and how long the rest may take")
    q.add_argument("--total", type=int, help="how many photos you have altogether")
    q = c.add_parser("album", help="make a family album to share")
    q.add_argument("numbers", nargs="*", help="which photos, in the order you want (default: all)")
    q.add_argument("--title", default="Our family album")
    q.add_argument("--pdf", action="store_true", help="make a PDF instead of a web page and a zip")
    q = c.add_parser("document", help="scan paper pages into a PDF or pictures")
    q.add_argument("title")
    q.add_argument("--pictures", action="store_true", help="save the pages as PNG pictures instead of a PDF")
    q.add_argument("--look", choices=list(documents.LOOKS), default="clear")
    return p


def find_words(home, words):
    """Photos whose details have all of these words in them."""
    known = store.details(home)["photos"]
    out = []
    for n in store.numbers(home):
        text = " ".join(", ".join(v) if isinstance(v, list) else v for v in known.get(n, {}).values())
        if all(w.lower() in f"{n} {text}".lower() for w in words):
            out.append(n)
    return out


def run(a):
    do = a.command
    if do is None:
        return loop()
    if do == "app":
        try:
            from ui import server
        except ImportError:
            raise Trouble("The app is not installed. Everything still works here in the Terminal.")
        return server.serve()
    if do == "setup":
        return setup() and None
    if do == "check":
        return check()
    if do == "sounds":
        return try_sounds()
    if do == "list":
        for s in scanner.list_scanners():
            print(f"{s['vendor']} {s['model']}  ({s['name']})")
        return
    cfg = load()
    home = home_of(cfg)
    if do == "choose":
        cfg["choose"] = a.state == "on"
        save(cfg)
        print("After each scan you decide how the photos are saved." if cfg["choose"]
              else "Each photo is saved in its own file.")
    elif do == "recut":
        recut(cfg, home, a.files, a.choose)
    elif do == "turn":
        store.turn_photo(home, a.number, {"left": 270, "right": 90, "over": 180}[a.way])
        print("Turned.")
    elif do == "remove":
        for n in a.numbers:
            print("Moved to", store.remove_photo(home, n).relative_to(home))
    elif do == "details":
        new = {k: getattr(a, k) for k in ("date", "place", "caption", "people", "album")
               if getattr(a, k) is not None}
        if new:
            store.set_details(home, a.number, **new)
        show_details(home, a.number)
    elif do == "find":
        found = find_words(home, a.words)
        print(" ".join(found) if found else "Nothing found.")
    elif do == "back":
        lock = only_one()                        # noqa: F841
        print("Put just that one photo on the glass, with its BACK facing down.")
        ask("Close the lid and press Return")
        got = scan_back(cfg, home, a.number, say=lambda t: print(t, flush=True))
        print(f"\nSaved: Backs/{got['file']}\nThe writing: {got['text'] or 'none that I could read'}")
        if got["dates"]:
            print("It may say:", " or ".join(got["dates"]))
            print(f"If that is right:  ./scan details {a.number} --date {got['dates'][0]}")
    elif do == "improve":
        names = [store.photo_path(home, n).stem for n in a.numbers] or store.numbers(home)
        folder = improve_photos(home, names, not a.no_colour, not a.no_dust, folder=a.folder,
                                keep=not a.replace)
        print("The better photos are in:", folder)
        if a.replace:
            print("The originals are in:", home / "Before improving")
    elif do == "duplicates":
        groups = find_duplicates(home)
        for g in groups:
            print("Look the same:", " ".join(g))
        print("To take one out:  ./scan remove NUMBER" if groups else "No photos look the same.")
    elif do == "progress":
        if a.total is not None:
            cfg["total"] = max(0, a.total)
            save(cfg)
        print(store.progress_text(store.progress(home, cfg.get("total", 0))))
        if not cfg.get("total"):
            print("To see the time left, count your photos:  ./scan progress --total 400")
    elif do == "album":
        print("Working...", flush=True)
        made = make_album(home, a.title, a.numbers or None, a.pdf)
        print(f"Made: {made}")
        if not a.pdf:
            print(f"Send them: {made.name}.zip. They unzip it and open index.html.")
    elif do == "document":
        document_loop(cfg, home, a.title, a.look, a.pictures)


def main():
    try:
        run(parser().parse_args())
    except (scanner.ScanError, Trouble) as e:
        sys.exit(f"\n{e}")
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")


if __name__ == "__main__":
    main()
