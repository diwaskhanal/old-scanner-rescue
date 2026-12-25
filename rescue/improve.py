"""Bring back faded colours and take away dust. Always on a copy, never the original."""
from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageStat


def restore_colour(im, strength=0.65):
    """Stretch each colour back to its full range, which undoes most fading."""
    im = im.convert("RGB")
    small = im.copy()
    small.thumbnail((400, 400))
    w, h = small.size                            # leave the paper's edge out of the sums
    small = small.crop((w // 20, h // 20, w - w // 20, h - h // 20))
    out = []
    for band, shape in zip(im.split(), small.split()):
        counts, total = shape.histogram(), shape.width * shape.height
        low = high = seen = 0
        for v, n in enumerate(counts):
            if seen <= total * 0.005:
                low = v
            if seen < total * 0.995:
                high = v
            seen += n
        # a photo of one thing in one colour must not be pushed to extremes
        low, high = min(low, 80), max(high, 170)
        out.append(band.point([max(0, min(255, round(
            v + strength * ((v - low) * 255 / (high - low) - v)))) for v in range(256)]))
    new = Image.merge("RGB", out)
    dull = ImageStat.Stat(new.resize((64, 64)).convert("HSV")).mean[1] < 70
    return ImageEnhance.Color(new).enhance(1.12) if dull else new


def remove_dust(im):
    """Fill in small specks lying on smooth parts of the photo.

    Specks on busy parts are left alone, so eyes, jewellery and patterns stay.
    """
    im = im.convert("RGB")
    small = im.reduce(2) if max(im.size) > 1800 else im      # four times less work
    calm = small.filter(ImageFilter.MedianFilter(5))
    r, g, b = ImageChops.difference(small, calm).split()
    spots = ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda v: 255 if v > 24 else 0)
    if not spots.getbbox():
        return im
    grey = calm.convert("L")
    busy = ImageChops.difference(grey.filter(ImageFilter.MaxFilter(5)),
                                 grey.filter(ImageFilter.MinFilter(5)))
    smooth = busy.point(lambda v: 255 if v < 22 else 0)
    # many marks close together are a pattern, not dust
    crowd = spots.reduce(4).filter(ImageFilter.BoxBlur(5)).resize(small.size)
    alone = crowd.point(lambda v: 255 if v < 14 else 0)
    mask = ImageChops.multiply(ImageChops.multiply(spots, smooth), alone)
    mask = mask.filter(ImageFilter.MaxFilter(3)).resize(im.size).filter(ImageFilter.GaussianBlur(0.7))
    return Image.composite(calm.resize(im.size, Image.BICUBIC), im, mask)


def improve(im, colour=True, dust=True):
    if dust:
        im = remove_dust(im)
    return restore_colour(im) if colour else im
