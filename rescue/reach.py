"""Work out how far down the glass a scanner can really scan.

On a worn scanner the head can stick partway. The scanner does not notice: it
keeps sending the last line it saw, which looks like long smooth streaks, and
may then go black. So we scan something busy, like a newspaper, and look for
the point after which the picture stops changing.
"""
from PIL import Image

MARGIN_MM = 5        # stay this far away from where it got stuck
STILL = 1.2          # lines closer than this (0-255) count as "the same line"
CREEP = 0.25         # changing this much less than usual means it is slipping
MIN_STALL_MM = 8     # shorter still patches are just part of the page


def measure(im, dpi):
    """Return dict(end=mm, stalled=bool, clear=bool) for one test scan.

    `clear` is False when the page was too plain to be sure either way.
    """
    mm = dpi / 25.4
    grey = im.convert("L").resize((160, im.height), Image.BOX)
    data, w, h = grey.tobytes(), 160, im.height
    rows = [data[y * w:(y + 1) * w] for y in range(h)]

    last = h                                     # leave out black at the end
    while last > 1 and sum(rows[last - 1]) / w < 14:
        last -= 1
    black = h - last >= 3 * mm
    last = max(1, round(last - 5 * mm)) if black else h      # and its fading edge

    gap = max(1, round(3 * mm))
    change = [sum(abs(a - b) for a, b in zip(rows[y], rows[y + gap])) / w
              for y in range(max(0, last - gap))]
    # A slipping head creeps before it stops, so compare with how much this page
    # normally changes, taken from the first part of the scan.
    start = sorted(change[:max(1, round(60 * mm))])
    usual = start[len(start) // 2] if start else 0
    limit = max(STILL, usual * CREEP)
    def moving_until(level):
        y = len(change)
        while y and change[y - 1] < level:
            y -= 1
        return y

    y = moving_until(limit)
    still_mm = (last - y) / mm
    stalled = still_mm >= MIN_STALL_MM or black
    end = y if still_mm >= MIN_STALL_MM else last
    # a long faint stretch is a plain patch of page, not a slipping head
    clear = usual > 4 * STILL and y >= 10 * mm and moving_until(STILL) - y < 40 * mm
    return dict(end=end / mm, stalled=stalled, clear=clear)


def verdict(results, full_mm):
    """Combine several test scans into one safe answer."""
    ends = [r["end"] for r in results]
    stalled = any(r["stalled"] for r in results)
    usable = max(0, int(min(ends) - MARGIN_MM)) if stalled else int(full_mm)
    return dict(usable=usable, full=full_mm, stalled=stalled,
                sure=all(r["clear"] for r in results),
                varies=max(ends) - min(ends) > 10)


def photos_that_fit(width, height, photo=(89, 127)):
    """How many standard small prints fit side by side."""
    a, b = photo
    return max(int(width // a) * int(height // b), int(width // b) * int(height // a))
