"""Find every photo in a scan, cut it out and straighten it."""
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter


def hull(pts):
    pts = sorted(set(pts))
    def half(seq):
        out = []
        for p in seq:
            while len(out) > 1 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                    - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    return half(pts) + half(pts[::-1])


def tightest_box(h):
    """Smallest rectangle round the outline: angle, centre, width, height, fill."""
    best = None
    for (ax, ay), (bx, by) in zip(h, h[1:] + h[:1]):
        t = math.atan2(by - ay, bx - ax)
        t = (t + math.pi / 4) % (math.pi / 2) - math.pi / 4    # nearest upright
        c, s = math.cos(t), math.sin(t)
        us = [x * c + y * s for x, y in h]
        vs = [y * c - x * s for x, y in h]
        w, k = max(us) - min(us), max(vs) - min(vs)
        if best is None or w * k < best[0]:
            u, v = (max(us) + min(us)) / 2, (max(vs) + min(vs)) / 2
            best = (w * k, t, u * c - v * s, u * s + v * c, w, k)
    return best[1:]


DET = 150                                        # dpi used for finding edges


def blobs(mask):
    """Every connected, photo-sized patch in the mask."""
    w, h = mask.size
    todo = bytearray(mask.tobytes())
    mm = DET / 25.4
    found = []
    for start in range(w * h):
        if not todo[start]:
            continue
        todo[start] = 0
        stack, rows, area = [start], {}, 0
        while stack:
            i = stack.pop()
            y, x = divmod(i, w)
            area += 1
            lo, hi = rows.get(y, (x, x))
            rows[y] = (min(lo, x), max(hi, x))
            for j, ok in ((i - 1, x > 0), (i + 1, x < w - 1), (i - w, y > 0), (i + w, y < h - 1)):
                if ok and todo[j]:
                    todo[j] = 0
                    stack.append(j)
        if area < 40 * mm * mm:
            continue
        pts = [(x, y) for y, (lo, hi) in rows.items() for x in (lo, hi + 1)]
        pts += [(x, y + 1) for x, y in pts]
        outline = hull(pts)
        t, cx, cy, pw, ph = tightest_box(outline)
        if min(pw, ph) < 20 * mm:                # at least 2 cm each way
            continue
        hull_area = abs(sum(a[0] * b[1] - b[0] * a[1]
                            for a, b in zip(outline, outline[1:] + outline[:1]))) / 2
        xs, ys = [q[0] for q in outline], [q[1] for q in outline]
        found.append(dict(angle=t, cx=cx, cy=cy, w=pw, h=ph, odd=hull_area < 0.93 * pw * ph,
                          cut=max(xs) >= w - 3 or max(ys) >= h - 3 or min(ys) <= 2 or min(xs) <= 2,
                          outline=outline,
                          box=(min(xs), min(ys), max(xs), max(ys))))
    return found


def rejoin(found):
    """Put a photo back together when a pale part of it, looking just like the
    lid, left it in two pieces: they must make up one neat, print-sized photo."""
    mm = DET / 25.4
    for i, a in enumerate(found):
        for b in found[i + 1:]:
            if not (a["odd"] or b["odd"]):
                continue
            outline = hull(a["outline"] + b["outline"])
            t, cx, cy, w, h = tightest_box(outline)
            if max(w, h) > 137 * mm or min(w, h) > 97 * mm:
                continue
            area = abs(sum(p[0] * q[1] - q[0] * p[1]
                           for p, q in zip(outline, outline[1:] + outline[:1]))) / 2
            if area < 0.93 * w * h:
                continue
            xs, ys = [p[0] for p in outline], [p[1] for p in outline]
            one = dict(angle=t, cx=cx, cy=cy, w=w, h=h, odd=False, cut=a["cut"] or b["cut"],
                       outline=outline, box=(min(xs), min(ys), max(xs), max(ys)))
            return rejoin([p for p in found if p is not a and p is not b] + [one])
    return found


def best_seam(small, blob):
    """The straightest edge running right across a blob: where two photos meet."""
    x0, y0, x1, y1 = blob["box"]
    part = small.crop((x0, y0, x1, y1))
    side = int(30 * DET / 25.4)                  # each piece at least 3 cm
    best = (0,)
    for upright in (False, True):
        im = part.transpose(Image.TRANSPOSE) if upright else part
        w, h = im.size
        if h < 2 * side:
            continue
        for step in range(-8, 9):                # tilts up to about 2.3 degrees
            k = math.tan(math.radians(step * 0.29))
            level = im.transform((w, h), Image.AFFINE, (1, 0, 0, k, 1, -k * w / 2))
            up = level.transform((w, h), Image.AFFINE, (1, 0, 0, 0, 1, -4))
            down = level.transform((w, h), Image.AFFINE, (1, 0, 0, 0, 1, 4))
            # a seam is a change of picture, or a bright gap. A thin dark line is
            # only dust in the scanner, so it does not count.
            r, g, b = ImageChops.difference(up, down).split()
            d = ImageChops.lighter(ImageChops.lighter(r, g), b)
            gap = ImageChops.subtract(level.convert("L").filter(ImageFilter.MaxFilter(3)),
                                      ImageChops.lighter(up.convert("L"), down.convert("L")))
            d = ImageChops.lighter(d, gap).point(lambda v: 255 if v > 16 else 0)
            score = d.resize((1, h), Image.BOX).tobytes()
            for y in range(side, h - side):
                if score[y] > best[0]:
                    best = (score[y], upright, y, k, w)
    if best[0] < 0.85 * 255:
        return None
    _, upright, y, k, w = best
    ends = [(0, y - k * w / 2), (w, y + k * w / 2)]
    return [(x0 + v, y0 + u) if upright else (x0 + u, y0 + v) for u, v in ends]


def slipped(im):
    """Did data go missing during the scan?

    Then everything below one line has slid sideways, and its colours may have
    swapped. So at each sudden change, see whether sliding the lower line back
    makes it fit the upper one. The edge of a photo never fits like that.
    """
    rgb, h, w = im.convert("RGB"), im.height, 240
    # solid black right across the glass: the scanner sent nothing for a while
    small = rgb.resize((100, 500), Image.BOX).tobytes()
    rows = [small[i:i + 300] for i in range(0, len(small), 300)]
    if sum(sum(max(r[i:i + 3]) < 12 for i in range(0, 300, 3)) >= 90 for r in rows) >= 3:
        return True
    page = rgb.resize((w, h), Image.BOX).tobytes()
    n = w * 3

    def planes(y):
        row = page[y * n:(y + 1) * n]
        return [row[c::3] for c in range(3)]

    def apart(p, q):
        return sum(abs(i - j) for i, j in zip(p, q)) / len(p)

    diff = ImageChops.difference(rgb.crop((0, 0, im.width, h - 1)), rgb.crop((0, 1, im.width, h)))
    bands = diff.resize((12, h - 1), Image.BOX).tobytes()
    jumps = []
    for y in range(h - 1):
        row = bands[y * 36:(y + 1) * 36]
        if sum(max(row[i:i + 3]) > 15 for i in range(0, 36, 3)) >= 4:
            jumps.append((sum(row), y))
    for _, y in sorted(jumps, reverse=True)[:12]:
        if y < 3 or y + 4 >= h:
            continue
        above, below = planes(y - 2), planes(y + 3)
        one, two = b"".join(above), b"".join(below)
        before = apart(one, two)
        if before < 15 or max(one) - min(one) < 60:
            continue
        # some scanners send a line as all red, all green, all blue; others mix them
        best = min(apart(one[::3], (two[s:] + two[:s])[::3]) for s in range(n))
        for turn in range(3):
            mixed = below[turn:] + below[:turn]
            for s in range(0, w):
                best = min(best, sum(apart(p[::3], (q[s:] + q[:s])[::3])
                                     for p, q in zip(above, mixed)) / 3)
        if best < 0.35 * before:
            return True
    return False


def clean_sides(mask):
    """Remove the scanner's own dark frame, which can show down either side.

    A photo reaches further in than the frame does. So close to the side, keep
    only the lines where there is also something a little further in.
    """
    w, h = mask.size
    near, far = int(5 * DET / 25.4), int(10 * DET / 25.4)
    for side in ((0, near, near, far), (w - near, w, w - far, w - near)):
        x0, x1, i0, i1 = side
        inner = mask.crop((i0, 0, i1, h)).resize((1, h), Image.BOX).point(lambda v: 255 if v > 60 else 0)
        inner = inner.resize((9, h)).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))
        mask.paste(ImageChops.darker(mask.crop((x0, 0, x1, h)), inner.resize((x1 - x0, h))), (x0, 0))


def find_photos(im, dpi):
    """Every photo-sized thing on the white lid, at any angle, even if touching."""
    f = dpi / DET
    small = im.convert("RGB").resize((round(im.width / f), round(im.height / f)), Image.BOX)
    w, h = small.size
    r, g, b = small.split()
    mask = Image.new("L", (w, h))
    mask.putdata([255 if min(p) < 195 or max(p) - min(p) > 17 else 0
                  for p in zip(r.getdata(), g.getdata(), b.getdata())])
    clean_sides(mask)
    # drop dust and scratches
    mask = mask.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(3))
    mm = DET / 25.4
    tried = set()
    for _ in range(12):
        found = blobs(mask)
        for p in found:
            long, short = max(p["w"], p["h"]), min(p["w"], p["h"])
            big = long > 160 * mm or short > 115 * mm
            # an odd shape no bigger than one print is one photo with a pale part
            two = p["odd"] and (long > 137 * mm or short > 97 * mm)
            if not (big or two) or p["box"] in tried:
                continue
            tried.add(p["box"])
            seam = best_seam(small, p)
            if seam:
                trial = mask.copy()
                ImageDraw.Draw(trial).line(seam, fill=0, width=5)
                # a neat rectangle must fall into neat rectangles, or it was one photo
                x0, y0, x1, y1 = p["box"]
                crooked = [q["odd"] for q in blobs(trial)
                           if x0 <= q["cx"] <= x1 and y0 <= q["cy"] <= y1]
                if all(crooked) or (any(crooked) and not p["odd"]):
                    continue
                mask = trial
                break
        else:
            break
    found = rejoin(found)
    # drop anything whose centre lies inside a bigger photo
    def inside(a, b):
        c, s = math.cos(b["angle"]), math.sin(b["angle"])
        dx, dy = a["cx"] - b["cx"], a["cy"] - b["cy"]
        return (abs(dx * c + dy * s) < b["w"] / 2 and abs(dy * c - dx * s) < b["h"] / 2
                and a["w"] * a["h"] < b["w"] * b["h"])
    found = [a for a in found if not any(inside(a, b) for b in found if b is not a)]
    for p in found:
        for key in ("cx", "cy", "w", "h"):
            p[key] *= f
    return sorted(found, key=lambda p: (p["cy"], p["cx"]))


def cut_out(im, p, dpi):
    m = dpi / 25.4                               # 1 mm of margin all round
    w, h = p["w"] + 2 * m, p["h"] + 2 * m
    if abs(math.degrees(p["angle"])) < 0.3:      # already straight: no resampling
        x, y = p["cx"] - w / 2, p["cy"] - h / 2
        return im.crop((round(max(0, x)), round(max(0, y)),
                        round(min(im.width, x + w)), round(min(im.height, y + h))))
    c, s = math.cos(p["angle"]), math.sin(p["angle"])
    return im.transform((round(w), round(h)), Image.AFFINE,
                        (c, -s, p["cx"] - c * w / 2 + s * h / 2,
                         s, c, p["cy"] - s * w / 2 - c * h / 2),
                        Image.BICUBIC, fillcolor=(235, 235, 235))
