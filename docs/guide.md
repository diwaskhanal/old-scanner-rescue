# The full guide

Everything Old Scanner Rescue can do, step by step.

> This project is finished and not maintained: no updates and no support. This guide is all the
> help there is, so it tries to cover everything. You are free to use and change it however you like.

**You do not have to read all of it.**

- **Not technical?** Do the [quick start](#quick-start) below, and stop there. Come back only if you
  want to do something more. After installing, you never have to type a command.
- **Technical?** Read chapters [2](#2-install-it), [4](#4-find-out-how-much-of-the-glass-it-can-scan)
  and [16](#16-for-technical-users), and `./scan --help`.

**All chapters**

- [Quick start](#quick-start)
- [1. Before you start](#1-before-you-start)
- [2. Install it](#2-install-it)
- [3. Choose your scanner](#3-choose-your-scanner)
- [4. Find out how much of the glass it can scan](#4-find-out-how-much-of-the-glass-it-can-scan)
- [5. Scan your photos](#5-scan-your-photos)
- [6. Check your photos](#6-check-your-photos)
- [7. Change the sounds](#7-change-the-sounds)
- [8. Change the settings](#8-change-the-settings)
- [9. Fix a problem](#9-fix-a-problem)
- [10. Questions](#10-questions)
- [11. Remove it](#11-remove-it)
- [12. Use the app](#12-use-the-app)
- [13. Choose how photos are saved](#13-choose-how-photos-are-saved)
- [14. Look after your photos](#14-look-after-your-photos)
- [15. Scan documents](#15-scan-documents)
- [16. For technical users](#16-for-technical-users)

## Quick start

For a Mac, using the mouse. Setting up is done once. It is mostly waiting for downloads.

### Set it up, once

1. **Check your scanner.** Look for its name on
   [this list](http://www.sane-project.org/sane-supported-devices.html). "Complete" or "good" means
   it should work. If it is not there, this program cannot help, sorry.
2. **Open Terminal.** Hold the Command key and press the space bar, type `Terminal`, and press Return. A
   window opens where you can paste text. You only need it for the next three steps.
3. **Install Homebrew,** which is a free helper that fetches other free programs. Go to [brew.sh](https://brew.sh),
   copy the line shown there, paste it into Terminal and press Return.
   - It asks for your Mac's password. **Nothing shows while you type it.** That is normal. Press
     Return when done.
   - At the end it may say **Next steps**, with a few lines to copy. Paste those in too, and press Return.
4. **Install this program.** Copy this whole line, paste it in and press Return:

   ```bash
   cd ~ && git clone https://github.com/diwaskhanal/old-scanner-rescue.git && cd old-scanner-rescue && ./install.sh
   ```

   When it asks whether you want the app, press Return for yes. It is finished when it says **Done**.
5. **Open the app.** Paste this in and press Return. It opens the program's folder:

   ```bash
   open ~/old-scanner-rescue
   ```

   Double-click **Old Scanner Rescue.command** in that folder. That is how you open the app from now on.
   The app shows in your browser. A small Terminal window opens too: leave it open while you work.
6. **Choose your scanner.** Plug it in, press **Look for my scanner**, choose the quality, and press **Save**. If
   you are not sure, take *Best for photos*.
7. **Test the glass.** Old scanners often cannot reach the far end any more. Cover the glass with a
   newspaper page, close the lid and press **Test the glass**. It then tells you how much of the
   glass to use. If you hear grinding, pull the plug out straight away.

### Scan, as often as you like

8. **Scan.** On the **Scan** page: lay a few photos face down, with small gaps between them, close the
   lid and press **Scan**. It takes a minute or two. Keep the lid closed until the horn, then swap the photos and press
   **Scan** again. A siren means it went wrong. The page says why.
9. **Check.** The new photos show on the page. Turn or remove any that need it. When you are done for
   the day, press **Quit** at the top.

Your photos are in **Pictures**, in **Scanned Photos**, in **Finished Photos**, unless you chose
another folder. They are normal picture files. **Copy that folder to a second place**, such as another
disk, so you do not lose them.

That is all you need. For more, see [names and dates](#names-dates-and-captions),
[albums](#albums), [better copies](#better-copies), [documents](#15-scan-documents) and
[fixing problems](#9-fix-a-problem).

## 1. Before you start

**Is your scanner supported?** Look for it on
[SANE's list](http://www.sane-project.org/sane-supported-devices.html). SANE is the free
driver project that talks to the scanner. The list says how well each model works:
"complete" and "good" are the ones to hope for. If it says a **firmware file** is needed,
follow SANE's page for that model first.

**Get the scanner ready:**

- Many flatbed scanners have a **lock switch** underneath, for moving house. Unlock it.
- Wipe the glass with a soft, dry cloth. Dust shows up in every scan.
- Look at the inside of the lid. It should be white or light. If it is dark, lay a sheet
  of white paper over your photos before you close it.
- An adapter is fine if your computer only has USB-C ports. A loose or weak connection is a
  common reason for damaged scans.

## 2. Install it

1. Install [Homebrew](https://brew.sh) if you do not have it. Its page shows one line to
   copy into Terminal.
2. Install Apple's command line tools. They are used to build the part that turns photos
   upright.

   ```bash
   xcode-select --install
   ```

3. Download this project and run its installer.

   ```bash
   git clone https://github.com/diwaskhanal/old-scanner-rescue.git
   cd old-scanner-rescue
   ./install.sh
   ```

It asks whether you want **the app**, to do everything with the mouse. Both ways do the same
things. If you say no, the app is never started or loaded. You can change your mind:

```bash
./install.sh --app
./install.sh --terminal
```

The installer adds SANE, and puts everything else inside the project's own folder. You can
run it again at any time.

**Where to type commands.** Every command below starts with `./scan`. Open **Terminal**, type the line
and press Return. It must be typed inside this folder. If you open
a new Terminal window, go back to it with `cd old-scanner-rescue` first.

## 3. Choose your scanner

Plug the scanner in and run:

```bash
./scan setup
```

It asks four things. Press Return to accept the answer shown in square brackets.

| Question | What to answer |
| --- | --- |
| **Which one?** | Only asked if several scanners are found. Type the number of yours |
| **Quality** | `1` is 300 dpi: faster, smaller files. `2` is 600 dpi: slower, and better if you may want to print or enlarge |
| **Folder for your photos** | Where to save. The normal place is `Scanned Photos` in your Pictures folder |
| **Press Return when ready** | This starts the check in the next chapter. Type `s` to skip it |

If your scanner cannot do exactly 300 or 600 dpi, the closest suitable setting is used.

**Changing to another scanner:** plug it in and run `./scan setup` again. Your finished
photos stay where they are, and the numbers carry on.

**To see what is connected**, without changing anything:

```bash
./scan list
```

Webcams are left out, because SANE sometimes lists them as scanners.

## 4. Find out how much of the glass it can scan

### Why this matters

A bar with a light moves along under the glass. On a worn scanner it can get stuck
partway, and **the scanner does not tell you**. It keeps sending the last line it saw, so
everything past that point comes out as long, smooth streaks. A photo lying there is lost.

### Do the check

It is part of setup. To run it again later:

```bash
./scan check
```

1. Take your photos off the glass.
2. Cover the **whole** glass with a newspaper or magazine page, with the busy side down.
   Lots of small print and pictures is best.
3. Close the lid and press Return.

It scans the page twice at low quality and looks for the place where the picture stops
changing.

> [!WARNING]
> If you hear grinding, unplug the scanner straight away.

### What the answer means

| What it says | What it means |
| --- | --- |
| *Your scanner can scan the whole glass* | Good news. Use all of it |
| *You can use the first 17.1 cm of 29.7 cm (58%)* | Only put photos in the first 17.1 cm. The rest is not scanned from now on |
| *It got stuck in a different place each time* | The scanner is wearing out. The shorter distance is used. Check again now and then |
| *That is too short for most photos* | Less than 9 cm works. The scanner may need repair |
| *The page was too plain to be sure* | Use a page with more print, and cover the glass right to the far end |
| *Room for at least 2 standard small prints* | How many 9 x 13 cm photos are sure to fit side by side. Turning some may fit more |

The distance already has 5 mm taken off, to be safe. **Measure from the end where scanning
starts.** Many scanners mark it with an arrow. If yours does not, watch where the light
begins to move.

If you skip the check, the whole glass is scanned.

Run it again if you see streaks at one end of a scan, or after the scanner has been dropped,
moved or repaired.

## 5. Scan your photos

Double-click **`Scan Photos.command`**, or run:

```bash
./scan
```

1. Lay the photos **face down**, inside the part of the glass that works.
2. Any angle is fine, and they do not need to line up. Leave a gap of about half a
   centimetre between them, and do not overlap them.
3. Close the lid, click in the window and press Return.
4. **Keep the lid closed until you hear a sound.** The scanner may go quiet and then start
   again by itself. That means it noticed damage and is repeating the scan.
5. **Horn:** done, swap the photos. **Siren:** it failed. Read the window, and leave the
   photos where they are.
6. Check that the number of photos found matches the number you put in.

In the window you can also type `o` to open your photo folder, or `q` to quit, and then
press Return.

Your Mac stays awake while the window is open.

**How long does it take?** It depends on the scanner. The CanoScan LiDE 25 takes a little
under 2 minutes for one scan at 600 dpi, usually with 3 photos.

## 6. Check your photos

Inside your photo folder:

| Name | What it is |
| --- | --- |
| `Finished Photos` | One file per photo: `0001.png`, `0002.png` and so on |
| `Full scans` | The whole glass from every scan. Keep this until you have checked everything |
| `Photos to check.txt` | A list of photos the program was not sure about. It is only there when needed |

Look through each batch **before you put the paper photos away**. Look for heads or edges
cut off, odd colours, and black or streaky bands.

**A photo is sideways or upside down.** Photos are turned by finding faces. Without a clear
face the program leaves the photo as it is and puts it on the list. Turn it
in the app, or type its number and which way:

```bash
./scan turn 12 left
```

Use `left`, `right`, or `over` for upside down. Nothing is lost by turning.

**A photo was cut badly.** The full scan still has all of it. Open it again under **Earlier
scans** in the app and move the box. Or let the program try again:

```bash
./scan recut "FULL-SCAN.png"
```

Type `./scan recut` and a space, then drag the file from `Full scans` into the Terminal
window. That fills in its name for you. The photos are saved again **with new numbers**. The
old ones are not changed, so remove the copies you do not want.

**You do not want a photo.** `./scan remove 12` moves it to `Removed photos`, so you can get it
back. Its number is not used again. You can also delete files yourself. Do not rename photos you
have added details to, or the details will no longer match.

**Space.** At 600 dpi, expect roughly 8 to 10 MB for each small photo, and about 30 MB for
each full scan. Files are PNG, which keeps all the detail.

## 7. Change the sounds

A horn plays when a scan is done, and a siren when it failed. They are made to stand out
from music and videos. To hear both:

```bash
./scan sounds
```

**In the app:** open **Settings**, find **Sounds** and press **Choose a sound**. **Use the normal one**
takes you back. Your earlier sounds are kept in the `my sounds` folder.

**By hand:**

1. Find or record a sound. MP3, M4A, WAV and AIFF files work.
2. Name it `finished` or `failed`, for example `finished.mp3`.
3. Put it in the `my sounds` folder, inside the `old-scanner-rescue` folder.
4. Run `./scan sounds` to hear it.

You can change just one of them. Only the first 15 seconds are played. If a file cannot be
played, the normal sound is used instead. To go back, take your file out of the folder.

Sounds follow your Mac's volume, so do not turn it down too low.

## 8. Change the settings

Run `./scan setup` again to change the scanner, quality or folder. Run `./scan check` to
change only how far it scans.

Your choices are kept in a small text file, `~/.config/old-scanner-rescue.json`. You can edit
it if you like:

| Setting | What it is |
| --- | --- |
| `vendor`, `model` | Your scanner. It is found again by name, so any USB port works |
| `dpi` | Quality |
| `folder` | Where photos are saved |
| `height` | How far down the glass to scan, in millimetres |
| `tested` | Whether the check has been done |
| `choose` | Whether you are shown each scan before it is saved |
| `total` | How many photos you have altogether |
| `caps` | What the scanner says it can do. Leave this alone |

If the file gets muddled, delete it and run `./scan setup`.

## 9. Fix a problem

| What you see | What to do |
| --- | --- |
| **No scanner found** | Check the cable and the lock switch. Unplug it, wait a few seconds, plug it in and run `./scan list`. Check that SANE supports it |
| **Cannot find the (your scanner)** | It is unplugged, or you changed scanners. Plug it in, or run `./scan setup` |
| **SANE is not installed**, or **Run ./install.sh first** | Run `./install.sh` in the project folder |
| **The scan failed** | Unplug the scanner, plug it back in and press Return |
| **It fails again and again** | Push the cable in firmly at both ends. Try another cable, adapter or port, and no hub if you can |
| **Grinding noise** | Unplug it straight away. Check the lock switch. Then run `./scan check` with your hand near the plug |
| **Long smooth streaks** | The moving part is stuck. Run `./scan check` |
| **Wrong colours, or a photo that jumps sideways** | Data was lost on the way. Most of these are noticed and scanned again. If one gets through, scan it again and check the cable |
| **Two photos came out as one** | They touched or overlapped. Leave a gap and scan again |
| **One photo came out as two** | Part of it is as pale as the lid. Open the scan again and join the two boxes ([chapter 13](#13-choose-how-photos-are-saved)) |
| **It found too few photos** | Very pale photos can be missed. They are still in `Full scans`. Open the scan again in the app and add a box |
| **"Please open the app again"** | Open the app from its file or with `./scan app`, not from a bookmark. It gets a new key each time |
| **The app stopped answering** | Its Terminal window was closed. Open the app again |
| **It is already open in another window** | Use the other window, or close it |

Still stuck? See whether somebody [wrote about the same problem](https://github.com/diwaskhanal/old-scanner-rescue/issues?q=is%3Aissue).
The project is not maintained, so a question will most likely not get an answer. You, or a friend
who codes, are free to fix anything. If you write there, leave private photos out, because everyone can see it.

## 10. Questions

**Are my photos sent anywhere?** No. Everything happens on your computer, including finding
faces and reading the backs. The app uses your browser only as its window, and other computers
cannot open it.

**Does it work on Windows?** No.

**Does it work on Linux?** Perhaps. The scanning and cutting may work, but photos are not
turned upright and the sounds do not play. Nobody has tried it with a real scanner.

**Can I scan documents?** Yes. See [chapter 15](#15-scan-documents).

**Will there be updates, or a Windows version?** No. This was a one-time project and nobody is working
on it. Anyone is free to make their own version.

**Does it cost anything? May I use it at work, or change it?** It is free, and you may do whatever you want
with it. The [licence](../LICENSE) only asks that its text stays with copies.

**Can I scan negatives or film?** No. They need a light shining through them, and a scanner or
a lab made for film. Never open a roll that has not been developed: light wipes it.

**Does it work with a sheet feeder?** Only the flat glass is used.

**How does it know a scan is damaged?** It looks for a place where the picture suddenly
slides sideways, and for solid black across the whole glass. It cannot notice everything, so
do look through your photos.

## 11. Remove it

1. Move your photos somewhere safe if you saved them inside the project folder.
2. Delete the `old-scanner-rescue` folder and `~/.config/old-scanner-rescue.json`.
3. If you do not need SANE for anything else:

   ```bash
   brew uninstall sane-backends
   ```

## 12. Use the app

Double-click **`Old Scanner Rescue.command`**, or run:

```bash
./scan app
```

A page opens in your browser. A small Terminal window opens too: leave it open while you work.
When you are done, press **Quit** at the top of the page.

| Page | What you do there |
| --- | --- |
| **Scan** | Scan, see your progress, and open earlier scans again |
| **Photos** | See, search, turn and remove photos, and add names, dates and stories |
| **Documents** | See your scanned papers, change how they look, save them as a PDF or pictures |
| **Tools** | Improve photos, make albums, find photos scanned twice |
| **Settings** | Choose the scanner, quality and folder, test the glass, hear the sounds |

The first time, start on **Settings**: pick your scanner, save, then test the glass
([chapter 4](#4-find-out-how-much-of-the-glass-it-can-scan) explains why).

You can use the app one day and the Terminal the next. They share the same photos and settings.
Only one of them can scan at a time.

After each scan, the new photos show big on the Scan page. Compare them with the paper ones, and
turn or remove one right there. They stay until the next scan is done, so you can check them while
it runs.

You do not have to wait for a scan. While it runs, you can use the Tools page, and look at, turn and
name the photos you already have. Only testing the glass, changing the scanner and scanning a back
have to wait, because they need the scanner too.

## 13. Choose how photos are saved

Normally every photo that is found is saved straight away, and in the app the Return key starts
the next scan. If you would rather look first, tick
**Show me each scan first** on the Scan page.

![The editor with two photos joined and a third one turned](pictures/editor.png)

Each box becomes one picture.

| To do this | Do that |
| --- | --- |
| Pick a box | Click it. Click again to let go |
| Move it | Drag it |
| Make it bigger or smaller | Drag a corner |
| Tilt it | Drag the round handle |
| Put two photos in one picture | Pick both, then **Join into one picture** |
| Choose which side is up | **Turn**. The arrow points to the top |
| Not save one | Pick it, then **Leave out** |
| Save one that was missed | **Add a box**, then drag it into place |
| Go back a step | **Undo** |

You can do this later too. Open any scan under **Earlier scans**. The new pictures get new
numbers and the old ones stay.

**In the Terminal**, turn it on with:

```bash
./scan choose on
```

After each scan, a picture opens with a number on every photo. Then type:

| You type | What is saved |
| --- | --- |
| Nothing, just Return | Every photo by itself |
| `1 3` | Only photos 1 and 3 |
| `1+2 3` | 1 and 2 together in one picture, and 3 by itself |
| `0` | Nothing. The full scan is still kept |

Moving and tilting boxes only works in the app.

## 14. Look after your photos

Click a photo on the **Photos** page to open it. Every tool also has a command.

![A photo opened in the app, with its caption, people, date and album](pictures/photo.png)

### Names, dates and captions

```bash
./scan details 12 --people "Anna, Ben" --date 1998-05 --place Lakeside --caption "At the lake" --album Holidays
./scan find anna
```

- A date can be a year, a year and month, or a full day: `1998`, `1998-05` or `1998-05-23`.
- To clear something, give it an empty value, like `--date ""`.
- They are kept in `details.json`, and the date, place, caption and names are also written into the
  picture file. The picture itself does not change. If you only know the year, the file says 1
  January, because picture files need a full date.

### The back of a photo

Lay **one** photo face up, so its back is on the glass, and press **Scan the back**, or:

```bash
./scan back 12
```

The picture is kept in `Backs`, and any writing it can read is kept with the photo. Dates are
only suggested, never filled in for you: `5/6/98` can mean two different days, and some
countries use another calendar. Check what it read, because handwriting often
comes out wrong. Only languages your Mac can read will work, and it needs a Mac.

### Voice stories

Open a photo in the app and press **Record**. Your browser asks to use the microphone. The
sound is kept in `Stories`, and goes into the family album. Recording again keeps the older one too.

### Better copies

```bash
./scan improve 12
```

Leave out the number to do them all. In the app, press **Choose photos** on the Tools page to go
through them and pick just some. It brings back faded colours and fills in small dust specks.
Specks on busy parts are left alone, so that eyes and jewellery stay as they are. Add
`--no-colour` or `--no-dust` to skip one of them.

The better copies go in `Improved photos`, and your finished photos stay as they are. You can
choose another folder, a new one or an empty one: `--folder "Nicer photos"`.

If you would rather have the better photo in place of the finished one, turn off **Keep my
originals as they are**, or add `--replace`. The original then moves to `Before improving`. To
get it back, copy it from there into `Finished Photos`.

### Photos scanned twice

```bash
./scan duplicates
```

It lists photos that look the same, even if one is turned. Nothing is removed until you do it.

### Progress

```bash
./scan progress --total 400
```

Tell it once roughly how many photos you have. It works out the time left from how fast you
have been scanning, without long breaks.

### Albums

On the **Tools** page, under **Make an album**, press **Choose photos**. You see one photo at a time.

| To do this | Do that |
| --- | --- |
| Go to the next or the last one | The arrow keys, the buttons, or click one in the strip |
| Put it in the album, or take it out | The space bar, or **Add to the album** |
| See many at once | **Show them all**, then click the ones you want |
| Change the order | The small arrows under the chosen photos, or **Order** |
| Use other pictures | The menu at the top: improved photos, documents, or any other folder |
| Stop and go on another day | **Close and finish later** |

Then give it a name, and some words for the first page if you like, and press **Make the album**.
It is saved in `Albums`:

- **Web page and zip**: a folder that opens in any browser, with captions, names and stories, and
  a zip file of it to send.
- **PDF**: just the pictures, one on each page.

**Album of everything** takes all your photos, sorted by album and date. In the Terminal:

```bash
./scan album --title "Our family"
./scan album 1 5 7 --title "Summer" --pdf
```

The photos in an album are smaller copies, so it is not a backup.

Anyone you send it to can see everything in it, so look through it first.

## 15. Scan documents

On the **Scan** page, choose **Documents** at the top. This works with every scanner the photos
work with. Lay the page face down and press **Scan this page**.

1. **Check the edges.** The box is what will be saved. White paper cannot be seen against a white
   lid, so the box may be the whole glass. Click it, then drag a corner.
   If there are several boxes and it is really one page, press **Make it one page**.
2. **Choose how it looks**: clear colour, as scanned, lighter, grey, black and white, or warm
   paper. The three sliders change the brightness, contrast and sharpness.
3. **Give it a name and save it.** For the next page, choose **Add to** and its name before you scan.

On the **Documents** page you can change the look of each page, turn it, move it or take it out,
and press **Save as PDF**. The page itself is always kept as it was scanned, so you can change
your mind later.

**Save as pictures (PNG)** saves every page as its own picture instead, which is best for drawings.

On a Mac, the words in the PDF can be searched and copied, in Preview or any other PDF program.
This works for printed and very clear writing, with some mistakes. Only languages your Mac can read will work.

### A page longer than the glass

If your scanner only reaches partway, an A4 page does not fit. Scan the top of the page first.
Then press **Scan the other end**, turn the page round so its other end lies where scanning
starts, and press OK. The two halves are joined where they show the same writing. If that does
not work, you are told, and can try again with the page lying straighter.

### In the Terminal

```bash
./scan document "Land papers" --look ink
```

Press Return for each page, and `q` at the end. The looks are `clear`, `original`, `light`,
`grey`, `ink` and `warm`. Joining halves only works in the app.

The files are in `Documents`. Whole scans of papers are kept in `Document scans`.

## 16. For technical users

Python 3.9 or newer, with Pillow as the only package. The app is Python's own web server and plain
JavaScript: no build step and no framework. Two small Swift programs use Apple's Vision framework.

### What happens to a scan

1. `scanimage`, from SANE, scans the usable part of the glass to a file.
2. **Damage check.** It looks for rows where the picture jumps sideways, and for solid black bands. A
   damaged scan is repeated.
3. **Cutting.** On a small copy, everything that differs from the light lid is marked, and a tilted
   box is fitted round each piece. The cut is then made from the full-size scan.
4. **Turning.** The photo is tried in all four directions. The one with the clearest faces wins. If none does,
   it is left alone and listed in `Photos to check.txt`.
5. **Saving.** It is written as a PNG under the next free number. Full scans are always kept.

### The glass test

`./scan check` scans a busy page twice at low quality and compares each line with one 3 mm further on.
Where the moving part sticks, the lines stop changing. The shorter of the two distances is used,
less 5 mm.

### The app

It listens on `127.0.0.1` only, on port 8737. Each start makes a new secret key, and every request needs
it, so other computers and other web pages cannot use it. Jobs that need the scanner run one at a time.
Everything else can run beside them.

### Files

- Settings: `~/.config/old-scanner-rescue.json` ([chapter 8](#8-change-the-settings)).
- Names, dates and albums: `details.json` in the photo folder. It is plain JSON, easy to use in other programs.
- The program itself stays in its own folder. Only SANE is installed outside it, by Homebrew.

### Settings for testing

| Environment variable | What it does |
| --- | --- |
| `SCANIMAGE` | Use another `scanimage`, such as a pretend one |
| `RESCUE_CONFIG` | Use another settings file |
| `RESCUE_PORT` | Use another port for the app |
| `RESCUE_QUIET` | Set to `1` for no sounds and no windows opening |

### Tests

```bash
.venv/bin/python -m unittest
```

They need no scanner and no real photos. [CONTRIBUTING.md](../CONTRIBUTING.md) lists what each file does.
