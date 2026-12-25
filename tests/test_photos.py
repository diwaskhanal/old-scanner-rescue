"""The photo folder, the extras, the commands and the app. No scanner or real photos needed."""
import http.client
import json
import os
import random
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat

from rescue import albums, app, cutter, documents, duplicates, improve, pdf, store
from rescue.store import Trouble
from tests.test_all import FAKE, LID, ROOT, newspaper, noise, page

TWO = [(100, 20, 1480, 960, 0, (150, 60, 50)), (100, 990, 1480, 960, 0, (40, 60, 90))]


def box(cx, cy, w, h, angle=0.0, **more):
    return dict(cx=cx, cy=cy, w=w, h=h, angle=angle, odd=False, cut=False, **more)


class Folder(unittest.TestCase):
    """A photo folder with three small photos in it."""

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name).resolve()
        self.glass = page([(100, 100, 700, 500, 0, (150, 60, 50)), (1000, 100, 700, 500, 0, (40, 60, 90)),
                           (100, 800, 700, 500, 0, (60, 140, 60))], w=1900, h=1400)
        self.boxes = [box(450, 350, 700, 500, turn=0), box(1350, 350, 700, 500, turn=0),
                      box(450, 1050, 700, 500, turn=0)]
        self.quiet = lambda *_: None
        store.save_photos(self.glass, 300, self.home, self.boxes, say=self.quiet, scan="a.png")

    def pixels(self, n):
        with Image.open(store.photo_path(self.home, n)) as im:
            return im.convert("RGB")


class Photos(Folder):
    def test_saved_with_numbers_and_remembered(self):
        self.assertEqual(store.numbers(self.home), ["0001", "0002", "0003"])
        self.assertEqual(store.details(self.home)["scans"]["a.png"], ["0001", "0002", "0003"])

    def test_turning_loses_nothing(self):
        before = self.pixels(1)
        store.note(self.home, "0001.png: may need turning")
        store.turn_photo(self.home, 1, 90)
        self.assertEqual(self.pixels(1).tobytes(), before.transpose(Image.ROTATE_270).tobytes())
        self.assertEqual(store.to_check(self.home), {})
        store.turn_photo(self.home, 1, 270)
        self.assertEqual(self.pixels(1).tobytes(), before.tobytes())

    def test_removed_photo_is_kept_and_its_number_not_reused(self):
        store.set_details(self.home, 3, caption="Last one")
        store.remove_photo(self.home, 3)
        self.assertTrue((self.home / "Removed photos" / "0003.png").exists())
        store.save_photos(self.glass, 300, self.home, self.boxes[:1], say=self.quiet)
        self.assertEqual(store.numbers(self.home), ["0001", "0002", "0004"])

    def test_wrong_numbers(self):
        for n in ("9", "../x", "", "1.5"):
            with self.assertRaises(Trouble):
                store.photo_path(self.home, n)

    def test_joined_photos_become_one(self):
        both = store.join(self.boxes[:2])
        self.assertAlmostEqual(max(both["w"], both["h"]), 1600, delta=2)
        names = store.save_photos(self.glass, 300, self.home, [dict(both, turn=0)], say=self.quiet)
        self.assertEqual(names, ["0004"])
        self.assertGreater(max(self.pixels(4).size), 1590)

    def test_choices(self):
        self.assertEqual(store.parse_choice("", 3), [[0], [1], [2]])
        self.assertEqual(store.parse_choice("1+3, 2", 3), [[0, 2], [1]])
        for bad in ("4", "1 1", "a", "1++2", "0"):
            with self.assertRaises(Trouble):
                store.parse_choice(bad, 3)

    def test_preview_shows_every_box(self):
        self.assertEqual(max(store.preview(self.glass, self.boxes).size), 1400)

    def test_turned_boxes(self):
        b = box(500, 500, 400, 200, 0.5)
        xs, ys = zip(*store.corners(b))
        self.assertAlmostEqual(sum(xs) / 4, 500)
        t, cx, cy, w, h = cutter.tightest_box(cutter.hull(store.corners(b)))
        self.assertAlmostEqual(max(w, h), 400, delta=1)
        self.assertAlmostEqual(min(w, h), 200, delta=1)


class Details(Folder):
    def test_written_into_the_picture_without_changing_it(self):
        before = self.pixels(2).tobytes()
        store.set_details(self.home, 2, date="1998-05", caption="Tea & <b>cake</b> été ☀", people="Ben, Anna, Ben")
        path = store.photo_path(self.home, 2)
        with Image.open(path) as im:
            self.assertEqual(im.convert("RGB").tobytes(), before)
            self.assertEqual(im.getexif().get_ifd(0x8769)[0x9003], "1998:05:01 12:00:00")
            self.assertAlmostEqual(im.info["dpi"][0], 300, delta=1)
        raw = path.read_bytes().decode("utf-8", "ignore")
        self.assertIn("Tea &amp; &lt;b&gt;cake&lt;/b&gt; été ☀", raw)
        self.assertEqual(store.details(self.home)["photos"]["0002"]["people"], ["Ben", "Anna"])
        store.turn_photo(self.home, 2, 180)      # still there after turning
        self.assertIn("été ☀", path.read_bytes().decode("utf-8", "ignore"))
        store.set_details(self.home, 2, date="", caption="", people="")
        self.assertNotIn(b"xmpmeta", path.read_bytes())
        self.assertEqual(store.details(self.home)["photos"]["0002"], {})

    def test_dates(self):
        for good in ("1998", "1998-05", "1998-05-23", ""):
            store.set_details(self.home, 1, date=good)
        for bad in ("98", "1998-13", "1998-02-30", "May 1998"):
            with self.assertRaises(Trouble):
                store.set_details(self.home, 1, date=bad)

    def test_damaged_list_is_not_overwritten(self):
        (self.home / "details.json").write_text("{oops")
        with self.assertRaises(Trouble):
            store.set_details(self.home, 1, caption="x")
        self.assertEqual((self.home / "details.json").read_text(), "{oops")

    def test_find(self):
        store.set_details(self.home, 1, people="Anna", album="Lakeside")
        store.set_details(self.home, 2, people="Anna")
        self.assertEqual(app.find_words(self.home, ["anna"]), ["0001", "0002"])
        self.assertEqual(app.find_words(self.home, ["anna", "lake"]), ["0001"])

    def test_dates_on_the_back(self):
        self.assertEqual(store.dates_in("Lakeside 23/5/1998")[0], "1998-05-23")
        self.assertIn("1987", store.dates_in("summer 1987, all of us"))
        self.assertEqual(store.dates_in("Kodak 4502 31/31/1998 no"), ["1998"])

    def test_back_is_kept(self):
        with mock.patch.object(store, "read_text", return_value=("Mum 1987", 90)):
            got = store.save_back(self.glass, 300, self.home, 1)
        self.assertEqual((got["text"], got["dates"]), ("Mum 1987", ["1987"]))
        self.assertTrue((self.home / "Backs" / "0001.png").exists())
        self.assertEqual(store.details(self.home)["photos"]["0001"]["back"], "Mum 1987")
        self.assertNotIn("date", store.details(self.home)["photos"]["0001"])    # only suggested


class Extras(Folder):
    def test_faded_colours_come_back(self):
        good = noise(500, 400, 3, (120, 120, 120))
        faded = Image.merge("RGB", [b.point(lambda v, a=a: a + v * 90 // 255)
                                    for b, a in zip(good.split(), (140, 110, 80))])

        def spread(im):
            return [hi - lo for lo, hi in im.getextrema()]
        self.assertGreater(min(spread(improve.restore_colour(faded))), 1.5 * max(spread(faded)))

    def test_dust_goes_and_detail_stays(self):
        clean = Image.new("RGB", (900, 700), (120, 150, 190))
        d = ImageDraw.Draw(clean)
        for x in range(500, 880, 8):             # a striped shirt
            d.line((x, 300, x, 660), fill=(30, 30, 30), width=3)
        clean = clean.filter(ImageFilter.GaussianBlur(0.6))
        dusty = clean.copy()
        for x, y in ((80, 80), (200, 300), (340, 120), (120, 560)):
            ImageDraw.Draw(dusty).rectangle((x, y, x + 1, y + 1), fill=(250, 250, 250))
        fixed = improve.remove_dust(dusty)
        for x, y in ((80, 80), (200, 300), (340, 120), (120, 560)):
            self.assertLess(abs(fixed.getpixel((x, y))[0] - 120), 12)
        shirt = (510, 310, 870, 650)
        self.assertIsNone(ImageChops.difference(fixed.crop(shirt), dusty.crop(shirt)).getbbox())

    def test_improving_leaves_the_photo_alone(self):
        before = store.photo_path(self.home, 1).read_bytes()
        app.improve_photos(self.home, ["0001"], say=self.quiet)
        self.assertEqual(store.photo_path(self.home, 1).read_bytes(), before)
        self.assertTrue((self.home / "Improved photos" / "0001.png").exists())

    def test_duplicates_even_when_turned(self):
        again = store.save_photos(self.glass.point(lambda v: min(255, v + 12)), 300, self.home,
                                  [box(452, 349, 694, 496, turn=90)], say=self.quiet)
        self.assertEqual(app.find_duplicates(self.home), [["0001"] + again])

    def test_blank_photos_are_not_duplicates(self):
        blank = duplicates.fingerprint(Image.new("RGB", (300, 200), "white"))
        self.assertEqual(duplicates.alike(blank, blank), 0)

    def test_progress(self):
        full = self.home / "Full scans"
        full.mkdir()
        now = time.time()
        for n in range(5):                       # five scans, two minutes apart
            (full / f"{n}.png").touch()
            os.utime(full / f"{n}.png", (now + 120 * n, now + 120 * n))
        p = store.progress(self.home, 33)
        self.assertEqual((p["done"], p["left"], p["minutes"]), (3, 30, 60))
        self.assertEqual(store.progress_text(p), "3 of 33 done, 30 to go. About 1 hour left at this pace.")
        self.assertIn("all of them", store.progress_text(store.progress(self.home, 3)))

    def test_album(self):
        store.set_details(self.home, 1, caption="<script>x</script>", album="Wedding", date="1990")
        store.save_story(self.home, 1, "audio/webm;codecs=opus", b"sound")
        first = app.make_album(self.home, "Us & them")
        text = (first / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("<script", text)
        self.assertIn("Us &amp; them", text)
        self.assertLess(text.index("Wedding"), text.index("More photos"))
        self.assertTrue((first / "stories" / "0001.webm").exists())
        with zipfile.ZipFile(str(first) + ".zip") as z:
            self.assertIn("Us & them/photos/0003.jpg", z.namelist())
        self.assertEqual(app.make_album(self.home, "Us & them").name, "Us & them 2")

    def test_album_of_chosen_photos(self):
        items = [albums.photo(self.home, n) for n in (3, 1)]
        text = (albums.export(self.home, "A/B: c", items, note="Hi <b>", order="picked") / "index.html").read_text()
        self.assertLess(text.index("0003.jpg"), text.index("0001.jpg"))
        self.assertNotIn("0002.jpg", text)
        self.assertIn("Hi &lt;b&gt;", text)
        self.assertTrue((self.home / "Albums" / "A B c.zip").exists())
        text = (albums.export(self.home, "x", items, order="number") / "index.html").read_text()
        self.assertLess(text.index("0001.jpg"), text.index("0003.jpg"))
        made = albums.export(self.home, "x", items, as_pdf=True)
        self.assertEqual(made.read_bytes().count(b"/Type/Page/"), 2)
        with self.assertRaises(Trouble):
            albums.export(self.home, "x", [])

    def test_improving_keeps_the_originals(self):
        before = self.pixels(1).tobytes()
        app.improve_photos(self.home, ["0001"], say=self.quiet, folder="Better/ones")
        self.assertEqual(self.pixels(1).tobytes(), before)
        self.assertTrue((self.home / "Better" / "ones" / "0001.png").exists())
        app.improve_photos(self.home, ["0001"], say=self.quiet, keep=False)
        self.assertNotEqual(self.pixels(1).tobytes(), before)
        with Image.open(self.home / "Before improving" / "0001.png") as im:
            self.assertEqual(im.convert("RGB").tobytes(), before)

    def test_improved_folder_is_never_one_with_other_files(self):
        theirs = self.home.parent / (self.home.name + " theirs")
        theirs.mkdir()
        self.addCleanup(shutil.rmtree, theirs)
        (theirs / "0001.png").write_bytes(b"mine")
        for bad in (theirs, "Finished Photos", "finished photos/x", ".", "..", "/", "Backs", "details.json"):
            with self.assertRaises(Trouble, msg=bad):
                app.improve_photos(self.home, ["0001"], say=self.quiet, folder=bad)
        self.assertEqual((theirs / "0001.png").read_bytes(), b"mine")

    def test_earlier_story_is_kept(self):
        for sound in (b"one", b"two", b"three"):
            store.save_story(self.home, 1, "audio/mp4", sound)
        self.assertEqual(sorted(f.read_bytes() for f in (self.home / "Stories").iterdir()),
                         [b"one", b"three", b"two"])
        self.assertEqual(store.story_file(self.home, "0001").read_bytes(), b"three")


class Machine(unittest.TestCase):
    """The commands and the app with a pretend scanner."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = cls.d = str(Path(cls.tmp.name).resolve())
        newspaper(634, 876, stuck_at=520).save(d + "/news.png")
        page(TWO).save(d + "/photos.png")
        fake = Path(d, "scanimage")
        fake.write_text(FAKE % (sys.executable, d))
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        cls.env = dict(os.environ, SCANIMAGE=str(fake), RESCUE_CONFIG=d + "/c.json", RESCUE_QUIET="1")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()


def letter(w=2480, h=3508):
    """An A4 page at 300 dpi with lines of made-up writing, on slightly yellow paper."""
    random.seed(3)
    im = Image.new("RGB", (w, h), (232, 226, 206))
    d = ImageDraw.Draw(im)
    for y in range(200, h - 200, 62):
        x = 220
        while x < w - 320:
            long = random.randint(25, 150)
            if random.random() < 0.9:
                for k in range(x, x + long, 14):
                    d.rectangle((k, y + random.randint(0, 14), k + 8, y + 30), fill=(40, 40, 70))
            x += long + 28
    return im


class Documents(Folder):
    def test_looks(self):
        im = letter(1240, 1754)
        for name in documents.LOOKS:
            self.assertEqual(documents.look(im, name, 10, 10, 50).size, im.size)
        clear, ink = documents.look(im, "clear"), documents.look(im, "ink")
        self.assertGreater(min(clear.getpixel((60, 60))), 245)       # the paper turns white
        counts = ink.convert("L").histogram()
        self.assertGreater(sum(counts[:30]) + sum(counts[225:]), 0.93 * im.width * im.height)

    def test_pages_and_pdf(self):
        im = letter(1240, 1754)
        whole = documents.find_pages(im, 150)
        self.assertEqual((len(whole), whole[0]["w"]), (1, 1240))
        doc = documents.add_pages(self.home, im, 150, whole * 2, title="घर / Deed", say=self.quiet, look="grey")
        documents.add_pages(self.home, im, 150, whole, doc["id"], say=self.quiet)
        first, second, third = [p["page"] for p in documents.load(self.home)["documents"][0]["pages"]]
        kept = documents.page_file(self.home, first).read_bytes()
        documents.change_page(self.home, first, look="ink", turn=90, move=1)
        self.assertEqual(documents.page_file(self.home, first).read_bytes(), kept)       # only the look changed
        pages = documents.load(self.home)["documents"][0]["pages"]
        self.assertEqual([p["page"] for p in pages], [second, first, third])
        made = documents.make_pdf(self.home, doc["id"], say=self.quiet)
        self.assertEqual(made.name, "घर Deed.pdf")
        self.assertEqual(documents.make_pdf(self.home, doc["id"], say=self.quiet), made)      # its own one again
        data = made.read_bytes()
        self.assertEqual(data.count(b"/Type/Page/"), 3)
        start = int(data.rsplit(b"startxref\n", 1)[1].split()[0])
        self.assertEqual(data[start:start + 4], b"xref")
        documents.remove(self.home, page=second)
        documents.remove(self.home, doc["id"])
        self.assertEqual(len(list((self.home / "Documents" / "Removed pages").iterdir())), 3)

    def test_words_can_be_found_in_the_pdf(self):
        lines = [(0.1, 0.1, 0.5, 0.02, "Land (deed) 1999"), (0.1, 0.2, 0.3, 0.02, "caf\u00e9 \u0918\u0930")]
        im, target = letter(620, 877), self.home / "x.pdf"
        with mock.patch.object(store, "text_places", return_value=lines):
            doc = documents.add_pages(self.home, im, 75, documents.find_pages(im, 75), title="W", say=self.quiet)
            data = documents.make_pdf(self.home, doc["id"], say=self.quiet).read_bytes()
        self.assertIn(b"3 Tr", data)
        self.assertIn(b"Land (deed) 1999".hex().encode(), data)
        self.assertIn("caf\u00e9 ??".encode("cp1252").hex().encode(), data)
        self.assertEqual(pdf.write(target, "t", [(im, 75)]), 1)          # without words is fine too

    def test_somebody_elses_pdf_is_kept(self):
        im = letter(620, 877)
        (self.home / "Documents").mkdir()
        (self.home / "Documents" / "Will.pdf").write_bytes(b"mine")
        doc = documents.add_pages(self.home, im, 75, documents.find_pages(im, 75), title="Will", say=self.quiet)
        self.assertEqual(documents.make_pdf(self.home, doc["id"], say=self.quiet).name, "Will 2.pdf")

    def test_pages_as_pictures(self):
        im = letter(620, 877)
        doc = documents.add_pages(self.home, im, 75, documents.find_pages(im, 75) * 2, title="Art / 1", say=self.quiet)
        documents.change_page(self.home, doc["pages"][1]["page"], turn=90, look="original")
        made = documents.save_pictures(self.home, doc["id"], say=self.quiet)
        self.assertEqual([f.name for f in made], ["Art 1 - page 1.png", "Art 1 - page 2.png"])
        with Image.open(made[1]) as turned:
            self.assertEqual((turned.format, turned.size), ("PNG", (877, 620)))
        again = documents.save_pictures(self.home, doc["id"], say=self.quiet)
        self.assertFalse(set(again) & set(made))                                 # nothing is replaced

    def test_drawings_stay_whole(self):
        def sheet(boxes, dot=None):
            im = Image.new("RGB", (1270, 1004), LID)
            for b in boxes:
                ImageDraw.Draw(im).polygon(b, fill=(60, 70, 90))
            if dot:
                ImageDraw.Draw(im).rectangle(dot, fill=(20, 20, 20))
            return documents.find_pages(im, 150)
        square = lambda x, y, w, h: [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
        many = sheet([square(30 + x * 310, 30 + y * 320, 270, 280) for x in range(4) for y in range(3)])
        self.assertEqual([(p["w"], p["h"]) for p in many], [(1270, 1004)])       # one sheet, not twelve
        torn = [(200, 100), (1000, 60), (900, 500), (1100, 850), (250, 400)]
        piece, = sheet([torn])
        self.assertLess(piece["w"], 1000)                                # cropped to the paper
        self.assertGreater(piece["w"], 880)
        self.assertEqual(sheet([torn], (150, 850, 190, 870))[0]["w"], 1270)      # a signature is never cut off

    def halves(self, tilt=1.2, shift=40, seed=0):
        """A4 on a glass 215 x 170 mm: the top, then the other end with the page turned round."""
        paper, glass = letter(), (2540, 2008)
        top = Image.new("RGB", glass, LID)
        top.paste(paper, (30, 0))
        end = Image.new("RGB", (glass[0], paper.height), LID)
        end.paste(paper, (30 + shift, 0))
        end = end.rotate(tilt, Image.BICUBIC, fillcolor=LID).crop((0, paper.height - glass[1], glass[0], paper.height))
        return top, end.rotate(180), paper

    def test_long_page_in_two_halves(self):
        top, end, paper = self.halves()
        whole = documents.join_halves(top, end, 300)
        self.assertIsNotNone(whole)
        self.assertAlmostEqual(whole.height, paper.height, delta=30)
        a = whole.convert("L").resize((254, 351)).crop((10, 5, 240, 340))
        want = Image.new("RGB", (2540, 3508), LID)
        want.paste(paper, (30, 0))
        b = want.convert("L").resize((254, 351)).crop((10, 5, 240, 340))
        self.assertLess(ImageStat.Stat(ImageChops.difference(a, b)).mean[0], 7)

    def test_halves_that_do_not_belong_together(self):
        top, _, _ = self.halves()
        self.assertIsNone(documents.join_halves(top, page([(300, 300, 900, 600, 0, (90, 60, 50))]), 300))
        self.assertIsNone(documents.join_halves(top, Image.new("RGB", (2540, 2008), LID), 300))


class Commands(Machine):
    def scan(self, *args, typed="", root=ROOT, code=0):
        r = subprocess.run([sys.executable, "-m", "rescue.app", *args], input=typed, text=True,
                           capture_output=True, env=self.env, cwd=root)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        return r.stdout + r.stderr

    def test_everything_in_the_terminal(self):
        home = Path(self.d, "out")
        self.assertIn("setup first", self.scan("progress", code=1))
        self.scan("setup", typed=f"2\n1\n{home}\ns\n")
        self.scan("choose", "on")
        out = self.scan(typed="\n1+2\nq\n")      # scan once, both photos in one picture
        self.assertIn("I found 2", out)
        self.assertEqual(store.numbers(home), ["0001"])
        self.assertIn("Nothing saved", self.scan(typed="\n0\nq\n"))
        self.scan("choose", "off")
        self.assertIn("Found 2 photos", self.scan(typed="\nq\n"))
        self.assertEqual(store.numbers(home), ["0001", "0002", "0003"])
        full = sorted((home / "Full scans").glob("*.png"))[0]
        self.scan("recut", str(full), "--choose", typed="2\n")
        self.assertEqual(store.numbers(home), ["0001", "0002", "0003", "0004"])
        self.assertIn("Look the same: 0003 0004", self.scan("duplicates"))
        self.scan("remove", "4")
        self.scan("turn", "2", "left")
        self.assertIn("Anna", self.scan("details", "2", "--people", "Anna", "--date", "1998"))
        self.assertIn("0002", self.scan("find", "anna"))
        self.assertIn("1998-05-23", self.scan("details", "2", "--date", "soon", code=1))
        self.assertIn("3 of 10 done", self.scan("progress", "--total", "10"))
        self.scan("improve", "2")
        self.assertIn("Backs/0002.png", self.scan("back", "2", typed="\n"))
        self.assertIn("Our family album", self.scan("album"))
        self.assertIn("Two.pdf", self.scan("album", "3", "1", "--title", "Two", "--pdf"))
        self.scan("improve", "2", "--folder", "Nicer")
        self.assertTrue((home / "Nicer" / "0002.png").exists())
        self.assertIn("used for something else", self.scan("improve", "2", "--folder", "Backs", code=1))
        self.assertIn("Tax 1999.pdf", self.scan("document", "Tax 1999", "--look", "ink", typed="\n\nq\n"))

    def test_works_without_the_app(self):
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(ROOT / "rescue", d + "/rescue")
            self.assertIn("not installed", self.scan("app", root=d, code=1))
            self.assertIn("OldScan 200", self.scan("list", root=d))


@unittest.skipUnless((ROOT / "ui").exists(), "the app is not here")
class App(Machine):
    def setUp(self):
        from ui import server
        self.server = server
        for target, name, value in ((app, "CONFIG", Path(self.d, "app.json")),):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.dict(os.environ, self.env)
        p.start()
        self.addCleanup(p.stop)
        self.web = server.make_server(0)
        self.port = self.web.server_address[1]
        threading.Thread(target=self.web.serve_forever, daemon=True).start()
        self.addCleanup(self.web.server_close)
        self.addCleanup(self.web.shutdown)

    def call(self, method, path, body=None, headers=None, key=True):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        h = {"X-Rescue": "1", **({"Cookie": "rescue=" + self.server.secret} if key else {}), **(headers or {})}
        c.request(method, path, body, h)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, data

    def ask(self, what, code=200, **q):
        status, data = self.call("POST", "/" + what, json.dumps(q))
        self.assertEqual(status, code, data)
        return json.loads(data)

    def job(self, what, **q):
        mine = self.ask(what, **q)["id"]
        for _ in range(600):
            s = self.ask("state")
            w = s["work"] if s["work"]["id"] == mine else s["desk"]
            self.assertEqual(w["id"], mine)
            if not w["busy"]:
                self.assertIsNone(w["error"])
                return w["result"]
            time.sleep(0.1)
        self.fail("took too long")

    def test_from_setup_to_saved_photos(self):
        self.assertFalse(self.ask("state")["ready"])
        found = self.job("look")["scanners"]
        self.assertEqual([s["model"] for s in found], ["OldScan 100", "OldScan 200"])
        self.job("setup", scanner=found[1]["name"], quality="good", folder=self.d + "/photos")
        self.job("setup", quality="best", folder=self.d + "/photos")     # without looking again
        self.assertGreater(self.ask("state")["settings"]["dpi"], 299)
        self.job("setup", scanner=found[1]["name"], quality="good", folder=self.d + "/photos")
        self.assertTrue(self.job("glass")["stalled"])
        self.assertAlmostEqual(self.ask("state")["settings"]["height"], 171, delta=3)
        self.assertFalse(self.ask("state")["settings"]["choose"])    # saving by itself is normal
        self.ask("settings", choose=True)
        r = self.job("scan")                     # it shows the scan first
        self.assertEqual((len(r["boxes"]), self.ask("state")["photos"]), (2, []))
        one = self.ask("join", boxes=r["boxes"])
        self.assertEqual(self.job("save", scan=r["scan"], boxes=[dict(one, turn=90)])["saved"], ["0001"])
        self.ask("settings", choose=False, total=9)
        self.assertEqual(self.job("scan")["saved"], ["0002", "0003"])
        self.assertIn("3 of 9", self.ask("state")["progress"]["text"])
        self.ask("details", number="0002", caption="Hello", people="Ben", place="Lakeside")
        self.ask("turn", number="0002", degrees=90)
        for kind in ("thumb", "photo"):
            self.assertEqual(self.call("GET", f"/{kind}/0002")[1][:2], b"\xff\xd8")
        self.assertEqual(self.call("POST", "/story/0002", b"sound", {"Content-Type": "audio/webm"})[0], 200)
        self.assertEqual(self.call("GET", "/story/0002")[1], b"sound")
        self.job("improve", numbers=["0002"])
        self.job("back", number="0002")
        self.ask("remove", number="0003")
        photos = self.ask("state")["photos"]
        self.assertEqual([p["number"] for p in photos], ["0001", "0002"])
        self.assertTrue(photos[1]["story"] and photos[1]["backs"])
        self.assertEqual(photos[1]["place"], "Lakeside")
        self.assertEqual(self.job("album", title="Us")["count"], 2)

        # some photos only, from more than one place, as a web page and as a PDF
        other = Path(self.d, "other")
        other.mkdir()
        Image.new("RGB", (60, 40), "red").save(other / "10.jpg")
        Image.new("RGB", (60, 40), "blue").save(other / "2.png")
        (other / "notes.txt").write_text("no")
        items = self.ask("folder", folder=str(other))["items"]
        self.assertEqual([i["name"] for i in items], ["2.png", "10.jpg"])
        keys = ["better:0002", items[0]["key"], "photo:0001"]
        self.assertEqual(self.ask("state")["improved"][0]["number"], "0002")
        for k in keys:
            self.assertEqual(self.call("GET", "/item/" + k)[1][:2], b"\xff\xd8", k)
        for as_pdf in (False, True):
            self.assertEqual(self.job("album", title="Some", items=keys, pdf=as_pdf)["count"], 3)
        for bad in ("file:nothing", "file:/etc/hosts", "photo:../x", "page:0001", "what"):
            self.ask("album", code=400, items=[bad])
            self.assertEqual(self.call("GET", "/item/" + bad)[0], 404)
        self.ask("folder", code=400, folder="/etc/hosts")

        # a document: scan, choose the look, save as a PDF
        r1 = self.job("page")
        self.assertEqual(self.call("GET", f"/paper/{r1['scan'].replace(' ', '%20')}?look=ink")[1][:2], b"\xff\xd8")
        one = self.job("save-pages", scan=r1["scan"], boxes=r1["boxes"][:1], title="Deed", look="ink")
        self.job("save-pages", scan=r1["scan"], boxes=r1["boxes"][:1], document=one["document"])
        doc = self.ask("state")["documents"][0]
        self.assertEqual((doc["title"], len(doc["pages"]), doc["pdf"]), ("Deed", 2, False))
        name = doc["pages"][0]["page"]
        self.ask("change-page", page=name, look="warm", bright=999, turn=90)
        self.ask("change-page", code=400, page=name, look="odd")
        self.assertEqual(self.ask("state")["documents"][0]["pages"][0]["bright"], 50)
        self.assertEqual(self.call("GET", "/small/page:" + name)[1][:2], b"\xff\xd8")
        self.assertEqual(self.job("pdf", document=doc["id"])["file"], "Deed.pdf")
        self.assertEqual(self.call("GET", f"/pdf/{doc['id']}")[1][:4], b"%PDF")
        self.assertEqual(len(self.ask("state")["scans"]), 2)          # paper is not in the list of photo scans
        self.ask("settings", code=400, improve={"folder": "Full scans"})
        self.ask("settings", improve={"folder": "Nice ones", "keep": False})
        self.assertEqual(self.job("improve", numbers=["0001"], copy=True)["folder"], "Nice ones")
        self.assertFalse(Path(self.d, "photos", "Before improving").exists())

        # boxes that make no sense, and files outside the folder
        good = r["boxes"][0]
        for bad in (dict(good, w=3), dict(good, cx=-9), dict(good, turn=45), dict(good, h=1e9), {"cx": 1}):
            self.ask("save", scan=r["scan"], boxes=[bad])
            while self.ask("state")["desk"]["busy"]:
                time.sleep(0.05)
            self.assertTrue(self.ask("state")["desk"]["error"])
        for name in ("../details.json", "../Finished Photos/0001.png", "/etc/hosts", ""):
            self.ask("boxes", code=400, scan=name)
        self.assertEqual(self.call("GET", "/scan/..%2FFinished Photos%2F0001.png".replace(" ", "%20"))[0], 404)
        self.ask("turn", code=400, number="../x", degrees=90)

    def test_tools_work_during_a_scan(self):
        found = self.job("look")["scanners"]
        self.job("setup", scanner=found[1]["name"], quality="good", folder=self.d + "/both")
        self.job("scan")
        go_on, real = threading.Event(), app.take_scan

        def slow(*a):
            go_on.wait(60)
            return real(*a)
        with mock.patch.object(app, "take_scan", slow):
            self.ask("scan")
            self.assertEqual(self.job("duplicates")["groups"], [])
            self.assertEqual(self.job("improve", numbers=["0001"])["count"], 1)
            self.ask("scan", code=400)                   # but only one scan at a time
            self.ask("back", code=400, number="0001")
            self.assertTrue(self.ask("state")["work"]["busy"])
            self.ask("quit", code=400)
            again = self.ask("state")["scans"][0]["name"]
            boxes = self.ask("boxes", scan=again)["boxes"]
            go_on.set()                                  # both save at the same moment
            self.job("save", scan=again, boxes=boxes)
            while self.ask("state")["work"]["busy"]:
                time.sleep(0.05)
        photos = [p["number"] for p in self.ask("state")["photos"]]
        self.assertEqual(photos, ["0001", "0002", "0003", "0004", "0005", "0006"])
        saved = [n for s in self.ask("state")["scans"] for n in s["saved"]]
        self.assertEqual(sorted(saved), photos)

    def test_own_sounds(self):
        good = (ROOT / "sounds" / "finished.wav").read_bytes()
        with tempfile.TemporaryDirectory() as d, mock.patch.object(app, "__file__", d + "/rescue/app.py"):
            for body in (good, good[:-2]):
                self.assertEqual(self.call("POST", "/own-sound/finished/WAV", body)[0], 200)
            self.assertEqual(self.ask("state")["sounds"], {"finished": "finished.wav", "failed": None})
            for path, body in (("finished/txt", good), ("finished/wav", b""), ("other/wav", good),
                               ("finished/..%2Fx", good), ("../x/wav", good)):
                self.assertEqual(self.call("POST", "/own-sound/" + path, body)[0], 400, path)
            self.ask("normal-sound", name="finished")
            self.assertIsNone(self.ask("state")["sounds"]["finished"])
            self.assertEqual(sorted(f.name for f in Path(d, "my sounds").iterdir()),
                             ["earlier finished 1.wav", "earlier finished 2.wav"])

    def test_strangers_are_kept_out(self):
        self.assertEqual(self.call("GET", "/", key=False)[0], 403)
        self.assertEqual(self.call("GET", "/?key=wrong", key=False)[0], 403)
        self.assertEqual(self.call("GET", "/?key=" + self.server.secret, key=False)[0], 303)
        self.assertEqual(self.call("GET", "/")[0], 200)
        self.assertEqual(self.call("GET", "/", headers={"Host": "evil.example"})[0], 403)
        self.assertEqual(self.call("POST", "/state", "{}", {"X-Rescue": ""})[0], 403)
        self.assertEqual(self.call("POST", "/state", "{}", key=False)[0], 403)
        self.assertEqual(self.web.server_address[0], "127.0.0.1")


if __name__ == "__main__":
    unittest.main()
