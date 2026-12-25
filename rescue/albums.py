"""Albums to share: a folder that opens in any browser with a zip of it, or a PDF."""
import html
import re
import shutil

from PIL import Image, ImageOps

from . import documents, pdf, store
from .store import Trouble

PICTURES = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".bmp", ".gif")

ALBUM = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><style>
body{{margin:0;background:#f7f4ee;color:#2b2622;font:17px/1.5 Georgia,serif}}
header{{text-align:center;padding:56px 20px 20px}}h1{{font-size:40px;margin:0}}
header p{{max-width:700px;margin:12px auto;white-space:pre-line}}
h2{{max-width:1200px;margin:40px auto 0;padding:0 24px;font-size:26px}}
main{{max-width:1200px;margin:auto;padding:16px 24px 60px;display:grid;gap:28px;
grid-template-columns:repeat(auto-fill,minmax(260px,1fr));align-items:start}}
figure{{margin:0;background:#fff;padding:12px 12px 14px;box-shadow:0 1px 5px #0003}}
img{{width:100%;display:block}}figcaption{{padding-top:10px}}small{{color:#75695d;display:block}}
audio{{width:100%;margin-top:8px}}@media print{{figure{{break-inside:avoid;box-shadow:none}}audio{{display:none}}}}
</style><header><h1>{title}</h1>{note}<p>{count}</p></header>{body}</html>
"""


def in_order(text):
    """2 comes before 10, whatever the files are called."""
    return [(0, int(x), "") if x.isdigit() else (1, 0, x) for x in re.split(r"(\d+)", str(text).lower()) if x]


def pictures_in(folder):
    """The pictures and PDFs in any folder, by number or name."""
    files = [f for f in folder.iterdir() if f.is_file() and not f.name.startswith(".")
             and f.suffix.lower() in PICTURES + (".pdf",)]
    return sorted(files, key=lambda f: in_order(f.name))


# ---------------------------------------------------------------- things that can go in an album

def open_picture(path):
    with Image.open(path) as im:
        im.load()
        return ImageOps.exif_transpose(im), round(float((im.info.get("dpi") or (300,))[0])) or 300


def photo(home, number, folder=None):
    """A finished photo, or the improved copy of it when a folder is given."""
    path = store.photo_path(home, number)
    mine = store.details(home)["photos"].get(path.stem, {})
    better = folder / path.name if folder else path
    if not better.exists():
        raise Trouble(f"There is no improved copy of photo {path.stem}.")
    return dict(mine, name=path.stem, open=lambda: open_picture(better), story=store.story_file(home, path.stem))


def page(home, name):
    documents.page_file(home, name)
    return dict(name=f"page {name}", open=lambda: documents.picture(home, name))


def file(path):
    if path.suffix.lower() == ".pdf":
        return dict(name=path.stem, pdf=path)
    return dict(name=path.stem, open=lambda: open_picture(path))


# ---------------------------------------------------------------- making one

def _sorted(items, order):
    if order == "number":
        return sorted(items, key=lambda i: in_order(i["name"]))
    if order == "date":
        return sorted(items, key=lambda i: (i.get("date") or "9999", in_order(i["name"])))
    return list(items)


def export(home, title, items, note="", order="date", as_pdf=False, groups=False, say=lambda *_: None):
    """Make an album from the chosen things. Never replaces an earlier album."""
    if not items:
        raise Trouble("There are no photos to put in the album.")
    title, items = title.strip() or "Our family album", _sorted(items, order)
    folder = home / "Albums"
    if as_pdf:
        if any("pdf" in i for i in items):
            raise Trouble("A PDF file cannot go inside a PDF album. Take it out, or make a web page album.")
        folder.mkdir(exist_ok=True)
        target = store.free_name(folder, store.file_name(title, "Album"), ".pdf")

        def pages():
            for n, i in enumerate(items, 1):
                say(f"Making the album, {n} of {len(items)}...")
                try:
                    im, dpi = i["open"]()
                except FileNotFoundError:        # taken out while we were busy
                    continue
                full = max(im.size)
                im = im.convert("RGB")
                im.thumbnail((2400, 2400), Image.LANCZOS)
                yield im, dpi * max(im.size) / full
        if not pdf.write(target, title, pages()):
            raise Trouble("Those photos are not there any more.")
        return target
    target = store.free_name(folder, store.file_name(title, "Album"), "", also=".zip")
    (target / "photos").mkdir(parents=True)
    parts, used, count, esc = {}, set(), 0, html.escape
    for n, i in enumerate(items, 1):
        say(f"Making the album, {n} of {len(items)}...")
        name = base = store.file_name(i["name"], "photo")
        again = 2
        while name.lower() in used:
            name, again = f"{base} {again}", again + 1
        used.add(name.lower())
        src = f"photos/{esc(name.replace('%', '%25').replace('#', '%23').replace('?', '%3F'), quote=True)}"
        if "pdf" in i:
            shutil.copy(i["pdf"], target / "photos" / f"{name}.pdf")
            show = f'<a href="{src}.pdf">{esc(i["name"])} (PDF)</a>'
        else:
            try:
                im = i["open"]()[0].convert("RGB")
            except FileNotFoundError:            # taken out while we were busy
                continue
            im.thumbnail((2000, 2000), Image.LANCZOS)
            im.save(target / "photos" / f"{name}.jpg", quality=88)
            alt = esc(i.get("caption") or f"Photo {i['name']}", quote=True)
            show = f'<a href="{src}.jpg"><img loading="lazy" alt="{alt}" src="{src}.jpg"></a>'
        words = [f"<div>{esc(i['caption'])}</div>"] if i.get("caption") else []
        line = " · ".join(x for x in (i.get("date", ""), i.get("place", ""), ", ".join(i.get("people", []))) if x)
        if line:
            words.append(f"<small>{esc(line)}</small>")
        if i.get("story"):
            (target / "stories").mkdir(exist_ok=True)
            shutil.copy(i["story"], target / "stories" / i["story"].name)
            words.append(f'<audio controls preload="none" src="stories/{i["story"].name}"></audio>')
        caption = f"<figcaption>{''.join(words)}</figcaption>" if words else ""
        parts.setdefault(i.get("album", "") if groups else "", []).append(f"<figure>{show}{caption}</figure>")
        count += 1
    body = ""
    for album in sorted(parts, key=lambda a: (a == "", a.lower())):
        if len(parts) > 1 or album:
            body += f"<h2>{esc(album or 'More photos')}</h2>"
        body += "<main>" + "".join(parts[album]) + "</main>"
    what = "photo" if all("pdf" not in i for i in items) else "item"
    (target / "index.html").write_text(ALBUM.format(
        title=esc(title), note=f"<p>{esc(note.strip())}</p>" if note.strip() else "",
        count=f"{count} {what}{'' if count == 1 else 's'}", body=body), encoding="utf-8")
    shutil.make_archive(str(target), "zip", folder, target.name)
    return target
