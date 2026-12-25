# Changing it yourself

**This project is not maintained.** It was a one-time project and is shared as it is. There will be
no updates, and issues and pull requests will most likely not be answered. You do not need permission to change it: press **Fork** on GitHub to make your own copy,
and share that with anyone. The [licence](LICENSE) only asks you to keep its text.

## Please do not post private photos

You can still open an issue so that others can see it. Issues are public. If a photo is cut wrong, try to show the problem with a
picture you do not mind everyone seeing, or describe it in words.

## Changing the code

1. Run `./install.sh` once.
2. Make your change. The only Python package needed is Pillow, and it should stay so.
3. Add a test. The tests draw their own photos and use a pretend scanner.
4. Run `.venv/bin/python -m unittest`, and check that they all pass.

## Where things are

[How it works inside](docs/guide.md#16-for-technical-users) explains the ideas behind these.

| File | What it does |
| --- | --- |
| `rescue/app.py` | The commands, scanning, sounds |
| `rescue/scanner.py` | Talks to the scanner through SANE |
| `rescue/cutter.py` | Finds and cuts out photos, notices damaged scans |
| `rescue/reach.py` | Works out how far down the glass the scanner can go |
| `rescue/upright.swift` | Finds which way up a photo is |
| `rescue/store.py` | The photo folder: numbers, names, dates, albums |
| `rescue/improve.py` | Better colours, less dust |
| `rescue/duplicates.py` | Finds photos scanned twice |
| `rescue/documents.py` | Paper pages: finding, looks, joining halves |
| `rescue/pdf.py` | Writes PDF files |
| `rescue/albums.py` | Albums to share |
| `rescue/readtext.swift` | Reads the backs of photos and the words in PDFs |
| `ui/` | The app. Everything else works without it |
