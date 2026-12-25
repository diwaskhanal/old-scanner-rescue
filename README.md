# Old Scanner Rescue

[![Tests](https://github.com/diwaskhanal/old-scanner-rescue/actions/workflows/tests.yml/badge.svg)](https://github.com/diwaskhanal/old-scanner-rescue/actions/workflows/tests.yml)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)
![Not maintained](https://img.shields.io/badge/maintained-no-red.svg)
![Platform: macOS](https://img.shields.io/badge/platform-macOS-lightgrey.svg)

**Digitise boxes of family photos with an old scanner whose maker stopped supporting it.**

![The app: scan, check the boxes, join two photos, and see them all saved and numbered](docs/pictures/demo.gif)

Put several photos on the glass and press Scan. Each one is found, cut out,
straightened, turned the right way up, numbered and saved. A horn tells you when to
swap in the next ones, so you can do something else meanwhile.

It was made to get a Canon CanoScan LiDE 25, from the Windows Vista days, working on
a newer Mac.

Use **the app**, where everything is done with the mouse, or **the Terminal**, if you like it
plain. They do the same things, and you choose which when you install.

> [!IMPORTANT]
> **This project is finished and is not maintained.** It was a one-time project. There will be no
> updates, no fixes and no support. It is open source, so
> [take it and do whatever you want with it](#not-maintained-and-yours-to-use).

## Where to start

| You | Read this |
| --- | --- |
| **Just want to save your photos** | [The quick start](docs/guide.md#quick-start). Nine steps, no coding, and then it is all done with the mouse |
| **Know your way around a Terminal** | [Set up](#set-up) and [all commands](#all-commands), on this page |
| **Want to change the code** | [How it works inside](docs/guide.md#16-for-technical-users) and [where things are](CONTRIBUTING.md) |
| **Are stuck** | [Fix a problem](docs/guide.md#9-fix-a-problem) |

## Features

- **Several photos per scan**, at any angle, each saved as its own file.
- **Turned upright** by finding faces, using the Mac's own face detection.
- **Checks how far your scanner can reach.** On worn scanners the moving part can
  stick partway. The check finds the good part of the glass and uses only that.
- **Choose how each scan is saved**, if you want to. Move the boxes, join two photos into
  one picture, or leave one out.
- **Remember who and when.** Add names, dates, places, captions and albums. They are written into the
  picture file too, so other photo programs can show them.
- **Voice stories.** Record somebody telling the story of a photo.
- **The backs too.** Scan the back of a photo and have printed or clear writing read for you.
- **Documents too.** Scan letters and papers, make them clear or black and white, and save them
  as a PDF you can search, or as pictures. Pages longer than the glass can be scanned in two halves and joined.
- **Better copies** of all photos or just some, with faded colours brought back and small dust
  specks removed. The originals are kept.
- **Finds photos scanned twice**, and shows how many are left and how long they may take.
- **Albums.** Go through your photos one by one, pick the ones you want, and get an album that
  opens in any browser, ready to send as one zip file, or a PDF.
- **Notices damaged scans.** Old USB scanners can lose data on the way, which shifts the
  picture and swaps its colours. When that is spotted, the scan is repeated.
- **Works with many scanners.** Pick yours from a list. Anything SANE supports should do.
- **Your own sounds**, if you do not like the horn and siren.
- **Keeps a backup** of the whole glass from every scan.
- **Private.** Nothing is uploaded. The app opens in your browser, but only on your computer. Everything happens on your computer.

![A faded, dusty picture before, and the improved copy after](docs/pictures/improve.jpg)

<sub>All pictures here are drawings made for this page, not real photos.</sub>

## What you need

- A Mac with [Homebrew](https://brew.sh).
- Apple's command line tools, to turn photos upright: `xcode-select --install`.
- A scanner that [SANE](http://www.sane-project.org/sane-supported-devices.html)
  supports. SANE is the free driver project that does the real work of talking to
  old scanners. Look yours up there first. Some models need an extra firmware file.

## Set up

Paste this one line into Terminal:

```bash
git clone https://github.com/diwaskhanal/old-scanner-rescue.git && cd old-scanner-rescue && ./install.sh
```

It asks whether you want the app. Then:

- **With the app:** double-click `Old Scanner Rescue.command`, or run `./scan app`.
- **In the Terminal:** run `./scan setup`.

You choose the scanner, the quality and where to save. Then it scans a newspaper page twice to see how much of the glass works, and tells you, for example:
"You can use the first 17.1 cm of 29.7 cm".

> [!WARNING]
> If the scanner makes a grinding noise, unplug it straight away.

## Scan

Open the app, or double-click `Scan Photos.command`, or run `./scan`.

1. Lay photos face down at the end where scanning starts. Any angle is fine, but leave
   a small gap between them.
2. Close the lid and press Scan (Return in the Terminal).
3. Wait for the horn. A siren means something went wrong: read the message.
4. Check that the number of photos found matches what you put in.

| In your photo folder | What it is |
| --- | --- |
| `Finished Photos` | Each photo, cut out, upright and numbered |
| `Full scans` | The whole glass from every scan. Your backup |
| `Photos to check.txt` | Photos the program was not sure about |
| `details.json` | Names, dates, captions and albums |
| `Improved photos`, `Backs`, `Stories`, `Removed photos`, `Albums`, `Documents`, `Document scans`, `Before improving` | Made when you use those tools |

### All commands

| Command | What it does |
| --- | --- |
| `./scan` | Scan photos |
| `./scan setup` | Choose the scanner, quality and folder |
| `./scan check` | Test again how far the scanner can reach |
| `./scan list` | Show connected scanners |
| `./scan app` | Open the app |
| `./scan choose on` | Decide yourself how each scan is saved. `off` to stop |
| `./scan recut FILE` | Cut a saved full scan again. Add `--choose` to decide how |
| `./scan turn 12 left` | Turn photo 12. Also `right` and `over` |
| `./scan remove 12` | Move photo 12 to `Removed photos` |
| `./scan details 12` | Show or change its date, place, caption, people and album |
| `./scan find WORDS` | Find photos by name, album, date or words |
| `./scan back 12` | Scan the back of photo 12 and read it |
| `./scan improve 12` | Make a better copy. Without a number: all of them |
| `./scan duplicates` | Look for photos scanned twice |
| `./scan progress` | How many are done, and how long the rest may take |
| `./scan album` | Make an album of all photos. Give numbers to pick some, and `--pdf` for a PDF |
| `./scan document "Tax 1999"` | Scan paper pages into a PDF. Add `--pictures` for PNG pictures |
| `./scan sounds` | Hear the two sounds |

### Learn more

- [Choose your scanner](docs/guide.md#3-choose-your-scanner)
- [Find out how much of the glass it can scan](docs/guide.md#4-find-out-how-much-of-the-glass-it-can-scan)
- [Check and fix your photos](docs/guide.md#6-check-your-photos)
- [Change the sounds](docs/guide.md#7-change-the-sounds)
- [Use the app](docs/guide.md#12-use-the-app)
- [Choose how photos are saved](docs/guide.md#13-choose-how-photos-are-saved)
- [Names, dates, stories, better copies and albums](docs/guide.md#14-look-after-your-photos)
- [Scan documents](docs/guide.md#15-scan-documents)
- [How it works inside](docs/guide.md#16-for-technical-users)
- [What changed in each version](CHANGELOG.md)

## Scanners people have tried

| Scanner | Computer | Result |
| --- | --- | --- |
| Canon CanoScan LiDE 25 | Mac with Apple silicon | Scanning and cutting work. This one sticks at about 17.5 cm, so only the first 17 cm is used |

Scanning with the app has been tried on that same scanner. The setup steps and the test of the
glass have only been tried with a pretend one. You can
[share how yours did](https://github.com/diwaskhanal/old-scanner-rescue/issues/new?template=scanner-report.yml),
so others with the same model can see.

## If something goes wrong

| Problem | Try this |
| --- | --- |
| No scanner is found | Unplug it and plug it back in, then run `./scan list`. Check that SANE supports it |
| The siren keeps sounding | Push the cable in firmly at both ends, and try another cable, adapter or USB port |
| Streaks at one end of the scan | The moving part is sticking. Run `./scan check` |
| Two photos came out as one | Leave a bigger gap and scan them again |
| A photo is sideways | It had no clear faces. Turn it in the app, or with `./scan turn 12 left` |

There is a [longer list in the guide](docs/guide.md#9-fix-a-problem).

## Known limits

- Made for macOS. On Linux the scanning and cutting may work, but photos are not turned
  upright, the sounds do not play, and nobody has tried it with a real scanner.
- The inside of the lid must be white or light. If yours is dark, lay white paper
  over the photos.
- Very pale photos, or photos with white borders, may be cut wrong.
- Handwriting is often read wrongly, and many languages cannot be read at all. The
  picture of the back is always kept.
- Better copies fix fading and small specks. They cannot repair tears, long scratches or
  missing parts.
- Joining a long page in two halves needs writing or pictures in the part both halves show. It has
  been tested with made-up pages, not yet with a real scanner.
- Words in PDFs can only be searched if they were made on a Mac, and only printed or clear
  writing, in the languages your Mac can read.
- It does not recognise who is in a photo. You type the names.
- Not every damaged scan can be spotted. Look through your photos before you put the
  originals away.

## Not maintained, and yours to use

This was a **one-time project**, made to save a box of old photos. That job is done. It is shared
**as it is**, for anyone who finds it useful:

- **No updates, no fixes, no support.** Issues and pull requests will most likely not be answered. A new
  version of macOS may break something one day, and nobody is planning to repair it.
- **Do whatever you want with it.** Use it, copy it, change it, share it, sell it, or build something
  new from it. You do not need to ask. The [licence](LICENSE) only wants its text kept with copies.
- **To fix or add something,** press **Fork** on GitHub to get your own copy, and change that.
  [CONTRIBUTING.md](CONTRIBUTING.md) shows where things are. If you want to look after your own
  version for other people, please do.

The tests need no scanner and no real photos:

```bash
.venv/bin/python -m unittest
```

## Licence

[MIT](LICENSE). SANE is a separate project with its own licence. It is installed by
Homebrew and is not part of this repository.
