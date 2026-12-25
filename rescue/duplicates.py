"""Find photos that were scanned twice, even if one of them is turned."""
from PIL import Image

SIZE = 20


def fingerprint(im):
    """A tiny grey version, with brightness and contrast taken out."""
    w, h = im.size                               # leave out the edge, where the cuts differ
    small = im.convert("L").resize((SIZE, SIZE), Image.BOX,
                                   box=(w * 0.04, h * 0.04, w * 0.96, h * 0.96))
    v = list(small.tobytes())
    mean = sum(v) / len(v)
    spread = (sum((x - mean) ** 2 for x in v) / len(v)) ** 0.5
    if spread < 3:                               # blank: tells us nothing
        return None
    return [(x - mean) / spread for x in v], w / h


def _turn(v):
    return [v[(SIZE - 1 - x) * SIZE + y] for y in range(SIZE) for x in range(SIZE)]


def alike(a, b):
    """0 = nothing in common, 1 = the same picture."""
    if not a or not b:
        return 0
    (one, shape), (two, other) = a, b
    best = 0
    for turn in range(4):
        if 0.88 < shape / other < 1.14:
            best = max(best, sum(x * y for x, y in zip(one, two)) / len(one))
        two, other = _turn(two), 1 / other
    return best


def find(prints, level=0.95):
    """prints: {name: fingerprint}. Returns groups of names that look the same."""
    names, group = list(prints), {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if alike(prints[a], prints[b]) >= level:
                mine = group.get(a) or group.get(b) or []
                for n in (a, b):
                    if n not in mine:
                        mine.append(n)
                    group[n] = mine
    out = []
    for g in group.values():
        if g not in out:
            out.append(g)
    return out
