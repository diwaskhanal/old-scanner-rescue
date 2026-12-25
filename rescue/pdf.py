"""Write a PDF with one picture on each page. Pictures go in one at a time, so long ones are fine."""
import io


def _text(words):
    return b"<FEFF" + words.encode("utf-16-be").hex().upper().encode() + b">"


def _hidden(lines, w, h):
    """The words of a page, there to be found and copied but not seen."""
    out = []
    for x, y, wide, high, words in lines:
        data = words.encode("cp1252", "replace")
        size = max(1.0, high * h * 0.8)
        # every letter of Courier is 0.6 wide, so the words can be stretched to fit exactly
        stretch = 100 * wide * w / (0.6 * size * len(data))
        out.append(b"BT 3 Tr /F %.2f Tf %.2f Tz 1 0 0 1 %.2f %.2f Tm <%s> Tj ET" % (
            size, stretch, x * w, h - (y + high * 0.8) * h, data.hex().encode()))
    return b"\n".join(out)


def write(target, title, pages):
    """pages gives (picture, dpi) pairs, or (picture, dpi, lines of writing). Returns how many pages were written."""
    part, places, kids = target.with_name(target.name + ".part"), {}, []

    def thing(n, body, data=None):
        places[n] = f.tell()
        f.write(b"%d 0 obj\n" % n + body)
        if data is not None:
            f.write(b"\nstream\n" + data + b"\nendstream")
        f.write(b"\nendobj\n")
    try:
        with open(part, "wb") as f:
            f.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
            for im, dpi, *lines in pages:
                grey = im.mode in ("1", "L")
                im, jpeg = im.convert("L" if grey else "RGB"), io.BytesIO()
                im.save(jpeg, "JPEG", quality=85)
                n, (w, h) = 5 + 3 * len(kids), im.size
                size = (w * 72 / dpi, h * 72 / dpi)
                thing(n, b"<</Type/XObject/Subtype/Image/Width %d/Height %d/ColorSpace/%s/BitsPerComponent 8"
                      b"/Filter/DCTDecode/Length %d>>" % (w, h, b"DeviceGray" if grey else b"DeviceRGB",
                                                         len(jpeg.getvalue())), jpeg.getvalue())
                draw = b"q %.2f 0 0 %.2f 0 0 cm /P Do Q\n" % size + _hidden(lines[0] if lines else [], *size)
                thing(n + 1, b"<</Length %d>>" % len(draw), draw)
                thing(n + 2, b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 %.2f %.2f]/Contents %d 0 R"
                      b"/Resources<</XObject<</P %d 0 R>>/Font<</F 4 0 R>>>>>>" % (*size, n + 1, n))
                kids.append(n + 2)
            thing(1, b"<</Type/Catalog/Pages 2 0 R>>")
            thing(2, b"<</Type/Pages/Count %d/Kids[%s]>>" % (
                len(kids), b" ".join(b"%d 0 R" % k for k in kids)))
            thing(3, b"<</Title " + _text(title) + b"/Producer(Old Scanner Rescue)>>")
            thing(4, b"<</Type/Font/Subtype/Type1/BaseFont/Courier/Encoding/WinAnsiEncoding>>")
            start, last = f.tell(), max(places)
            f.write(b"xref\n0 %d\n0000000000 65535 f \n" % (last + 1))
            for n in range(1, last + 1):
                f.write(b"%010d 00000 n \n" % places[n])
            f.write(b"trailer\n<</Size %d/Root 1 0 R/Info 3 0 R>>\nstartxref\n%d\n%%%%EOF\n" % (last + 1, start))
        if kids:
            part.replace(target)
    finally:
        if part.exists():
            part.unlink()
    return len(kids)
