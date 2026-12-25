"""Runs without a scanner: every picture is made up, and a pretend `scanimage` is used."""
import json
import os
import random
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

from rescue import app, cutter, reach, scanner

ROOT = Path(__file__).resolve().parent.parent
LID = (232, 234, 230)


def noise(w, h, seed, colour):
    random.seed(seed)
    small = Image.frombytes("RGB", (w // 12 + 1, h // 12 + 1), bytes(
        max(0, min(255, c + random.randint(-45, 45)))
        for _ in range((w // 12 + 1) * (h // 12 + 1)) for c in colour))
    return small.resize((w, h), Image.BICUBIC)


def page(photos, w=2540, h=2008, frame=True):
    """A 300 dpi scan of the glass. photos: (x, y, w, h, angle, colour)."""
    im = Image.new("RGB", (w, h), LID)
    if frame:
        im.paste((8, 8, 8), (0, 0, 28, h))
    for n, (x, y, pw, ph, angle, colour) in enumerate(photos):
        p = noise(pw, ph, n, colour).convert("RGBA").rotate(angle, expand=True, resample=Image.BICUBIC)
        im.paste(p, (x, y), p)
    return im


def newspaper(w, h, stuck_at=None, black_from=None):
    im = noise(w, h, 7, (128, 128, 128)).convert("RGB")
    d = ImageDraw.Draw(im)
    for y in range(4, h, 9):
        for x in range(random.randint(0, 20), w, 31):
            d.rectangle((x, y, x + random.randint(6, 26), y + 4), fill=(30, 30, 30))
    if stuck_at:
        line = im.crop((0, stuck_at, w, stuck_at + 1))
        im.paste(line.resize((w, h - stuck_at)), (0, stuck_at))
    if black_from:
        im.paste((0, 0, 0), (0, black_from, w, h))
    return im


class Cutting(unittest.TestCase):
    def sizes(self, im):
        return sorted((round(max(p["w"], p["h"])), round(min(p["w"], p["h"])))
                      for p in cutter.find_photos(im, 300))

    def check(self, im, want):
        got = self.sizes(im)
        self.assertEqual(len(got), len(want), got)
        for g, w in zip(got, sorted(want)):
            self.assertAlmostEqual(g[0], w[0], delta=16)
            self.assertAlmostEqual(g[1], w[1], delta=16)

    def test_empty_glass(self):
        self.check(page([]), [])

    def test_photos_at_any_angle(self):
        im = page([(100, 60, 900, 620, 0, (90, 60, 50)), (1150, 60, 900, 620, 90, (40, 90, 60)),
                   (150, 850, 900, 620, 17, (120, 40, 60)), (1250, 1000, 800, 560, -31, (50, 60, 120))])
        self.check(im, [(900, 620), (900, 620), (900, 620), (800, 560)])

    def test_touching_photos(self):
        im = page([(100, 20, 1480, 960, 0, (150, 60, 50)), (100, 980, 1480, 960, 0, (40, 60, 90))])
        self.check(im, [(1480, 960), (1480, 960)])

    def test_photo_against_the_dark_frame(self):
        self.check(page([(0, 300, 1480, 1000, 0, (110, 70, 60))]), [(1480, 1000)])

    def test_pale_photo(self):
        self.check(page([(300, 300, 1200, 900, 0, (215, 200, 185))]), [(1200, 900)])

    def test_photo_with_a_pale_wall_stays_whole(self):
        im = page([(300, 300, 1480, 1000, 0, (110, 60, 60))])
        d = ImageDraw.Draw(im)
        d.rectangle((1000, 306, 1772, 760), fill=(226, 230, 228))    # as white as the lid
        d.line((300, 760, 1780, 760), fill=(40, 40, 40), width=6)    # and a straight edge
        self.check(im, [(1480, 1000)])

    def test_photo_in_two_pieces_is_rejoined(self):
        im = page([(300, 300, 1480, 1000, 0, (110, 60, 60))])
        d = ImageDraw.Draw(im)                   # lid-white from side to side, like a pale wall
        d.polygon([(300, 860), (1000, 860), (1000, 600), (1782, 600), (1782, 640), (1040, 640),
                   (1040, 900), (300, 900)], fill=(226, 230, 228))
        self.check(im, [(1480, 1000)])

    def test_missing_data_is_noticed(self):
        im = page([(100, 20, 1480, 960, 0, (150, 60, 50)), (1650, 20, 860, 1400, 0, (40, 60, 90))])
        self.assertFalse(cutter.slipped(im))
        w = im.width
        lower = im.crop((0, 700, w, im.height))
        r, g, b = ImageChops.offset(lower, w // 3, 0).split()
        im.paste(Image.merge("RGB", (g, b, r)), (0, 700))
        self.assertTrue(cutter.slipped(im))


    def test_missing_data_beside_bare_lid(self):
        im = page([(100, 20, 1480, 960, 0, (150, 60, 50)), (100, 990, 1480, 960, 0, (40, 60, 90))])
        self.assertFalse(cutter.slipped(im))
        w, top = im.width, 1500                  # lose part of a line, sent colour by colour
        rows = b"".join(c.tobytes() for y in range(top, im.height)
                        for c in im.crop((0, y, w, y + 1)).split())
        rows = rows[1700:] + bytes(1700)
        for y in range(top, im.height):
            line = rows[(y - top) * w * 3:(y - top + 1) * w * 3]
            im.paste(Image.merge("RGB", [Image.frombytes("L", (w, 1), line[c * w:(c + 1) * w])
                                         for c in range(3)]), (0, y))
        self.assertTrue(cutter.slipped(im))

    def test_black_band_is_noticed(self):
        im = page([(100, 100, 1480, 960, 0, (8, 8, 10))])    # a night photo is fine
        self.assertFalse(cutter.slipped(im))
        im.paste((0, 0, 0), (0, 1300, im.width, 1330))
        self.assertTrue(cutter.slipped(im))


class Reach(unittest.TestCase):
    W, H, DPI = 634, 876, 75                     # an A4 glass, 297 mm

    def run_check(self, **kw):
        r = reach.measure(newspaper(self.W, self.H, **kw), self.DPI)
        return r, reach.verdict([r, r], 297)

    def test_whole_page_works(self):
        r, v = self.run_check()
        self.assertTrue(r["clear"])
        self.assertFalse(v["stalled"])
        self.assertEqual(v["usable"], 297)

    def test_stuck_at_different_places(self):
        for mm in (50, 120, 175, 250):
            with self.subTest(mm=mm):
                r, v = self.run_check(stuck_at=round(mm * 75 / 25.4))
                self.assertTrue(v["stalled"] and v["sure"])
                self.assertAlmostEqual(r["end"], mm, delta=2)
                self.assertLess(v["usable"], mm)

    def test_stuck_then_black(self):
        r, v = self.run_check(stuck_at=520, black_from=720)
        self.assertTrue(v["stalled"])
        self.assertAlmostEqual(r["end"], 176, delta=2)

    def test_plain_page_is_not_trusted(self):
        r = reach.measure(Image.new("RGB", (self.W, self.H), LID), self.DPI)
        self.assertFalse(r["clear"])

    def test_uses_the_worst_run(self):
        a = dict(end=176, stalled=True, clear=True)
        b = dict(end=190, stalled=True, clear=True)
        v = reach.verdict([a, b], 297)
        self.assertEqual(v["usable"], 171)
        self.assertTrue(v["varies"])


class Options(unittest.TestCase):
    def test_range_scanner(self):
        c = scanner.parse_options("""
    --mode Lineart|Gray|Color [Color]
    --source Normal|Transparency|Negative [inactive]
    --resolution 50..2400dpi [50]
    -x 0..215mm [103]
    -y 0..297mm [76.21]
""")
        self.assertEqual((c["mode"], c["source"], c["width"], c["height"]), ("Color", None, 215, 297))
        self.assertEqual(scanner.nearest_dpi(c, 600), 600)

    def test_list_scanner_with_feeder(self):
        c = scanner.parse_options("""
    --mode Black & White|Gray|24bit Color [24bit Color]
    --source ADF|Flatbed [ADF]
    --resolution 75|150|300|1200dpi [75]
    -x 0..215.9mm (in steps of 0.0999908) [215.9]
    -y 0..355.6mm (in steps of 0.0999908) [297]
""")
        self.assertEqual((c["mode"], c["source"]), ("24bit Color", "Flatbed"))
        self.assertEqual((c["width"], c["height"]), (215.9, 355.6))
        self.assertEqual(scanner.nearest_dpi(c, 600), 1200)
        self.assertEqual(scanner.nearest_dpi(c, 2400), 1200)

    def test_grey_only(self):
        c = scanner.parse_options("    --mode Lineart|Gray [Gray]\n    --resolution 300dpi [300]\n")
        self.assertEqual((c["mode"], c["height"]), ("Gray", None))
        self.assertEqual(scanner.nearest_dpi(c, 600), 300)


FAKE = '''#!%s
import shutil, sys
a = sys.argv[1:]
if a[0] == "-f":
    print("cam:0\\tAcme\\tWebcam\\tvirtual camera")
    print("old:usb:1\\tAcme\\tOldScan 100\\tflatbed scanner")
    print("old:usb:2\\tAcme\\tOldScan 200\\tflatbed scanner")
elif "-A" in a:
    print("    --mode Gray|Color [Color]\\n    --resolution 75|300dpi [75]")
    print("    -x 0..215mm [215]\\n    -y 0..297mm [297]")
else:
    f = "news.png" if a[a.index("--resolution") + 1] == "75" else "photos.png"
    shutil.copyfileobj(open(%r + "/" + f, "rb"), sys.stdout.buffer)
'''


class Sounds(unittest.TestCase):
    def test_own_sound_first_then_ours(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "my sounds").mkdir()
            old, app.__file__ = app.__file__, d + "/rescue/app.py"
            try:
                self.assertEqual([f.name for f in app.sounds_for("failed")], ["failed.wav"])
                for n in ("Finished.MP3", "finished.txt", "README.txt"):
                    (root / "my sounds" / n).touch()
                self.assertEqual([f.name for f in app.sounds_for("finished")],
                                 ["Finished.MP3", "finished.wav"])
            finally:
                app.__file__ = old

    def test_sounds_are_in_the_project(self):
        for n in ("finished", "failed"):
            self.assertTrue((ROOT / "sounds" / f"{n}.wav").exists())


class WholeProgram(unittest.TestCase):
    def test_setup_then_scan(self):
        with tempfile.TemporaryDirectory() as d:
            newspaper(634, 876, stuck_at=520).save(d + "/news.png")
            page([(100, 20, 1480, 960, 0, (150, 60, 50)),
                  (100, 990, 1480, 960, 0, (40, 60, 90))]).save(d + "/photos.png")
            fake = Path(d, "scanimage")
            fake.write_text(FAKE % (sys.executable, d))
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            env = dict(os.environ, SCANIMAGE=str(fake), RESCUE_CONFIG=d + "/c.json", RESCUE_QUIET="1")

            def run(args, typed):
                r = subprocess.run([sys.executable, "-m", "rescue.app", *args], input=typed, text=True,
                                   capture_output=True, env=env, cwd=ROOT)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                return r.stdout

            out = run(["setup"], f"2\n1\n{d}/out\n\n")
            self.assertNotIn("Webcam", out)
            self.assertIn("gets stuck partway", out)
            cfg = json.loads(Path(d, "c.json").read_text())
            self.assertEqual((cfg["model"], cfg["dpi"]), ("OldScan 200", 300))
            self.assertAlmostEqual(cfg["height"], 171, delta=3)

            out = run([], "\nq\n")
            self.assertIn("Found 2 photos", out)
            names = sorted(p.name for p in Path(d, "out", "Finished Photos").iterdir())
            self.assertEqual(names, ["0001.png", "0002.png"])


if __name__ == "__main__":
    unittest.main()
