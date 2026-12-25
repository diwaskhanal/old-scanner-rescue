"""Talk to any scanner that SANE supports, through its `scanimage` program."""
import os
import re
import shutil
import subprocess


class ScanError(Exception):
    pass


def scanimage():
    path = os.environ.get("SCANIMAGE") or shutil.which("scanimage")
    for guess in ("/opt/homebrew/bin/scanimage", "/usr/local/bin/scanimage"):
        path = path or (guess if os.path.exists(guess) else None)
    if not path:
        raise ScanError("SANE is not installed. Run ./install.sh first.")
    return path


def list_scanners():
    """Every scanner SANE can see: dicts with name, vendor and model."""
    try:
        out = subprocess.run([scanimage(), "-f", "%d\t%v\t%m\t%t%n"], timeout=90,
                             capture_output=True, text=True).stdout
    except subprocess.TimeoutExpired:
        raise ScanError("Looking for scanners took too long. Unplug it and plug it back in.")
    found = []
    for line in out.splitlines():
        part = line.split("\t")
        if len(part) == 4 and not re.search(r"camera|video", part[3], re.I):
            found.append(dict(name=part[0], vendor=part[1].strip(), model=part[2].strip()))
    return found


def parse_options(text):
    """Turn the output of `scanimage -A` into the few settings we need."""
    raw = {}
    for m in re.finditer(r"^\s+--?([\w-]+)[ =]?(.*?) \[([^\]]*)\](?: \[[^\]]*\])*\s*$", text, re.M):
        if m.group(3) != "inactive":
            raw.setdefault(m.group(1), (m.group(2).strip(), m.group(3)))
    caps = dict(mode=None, source=None, dpi_list=[], dpi_range=None, width=None, height=None)

    modes = raw.get("mode", ("", ""))[0].split("|")
    colour = [m for m in modes if "colo" in m.lower()]
    if colour:
        caps["mode"] = min(colour, key=len)
    elif modes != [""]:
        caps["mode"] = next((m for m in modes if "gr" in m.lower()), modes[-1])

    sources = raw.get("source", ("", ""))[0].split("|")
    caps["source"] = next((s for s in sources if "flatbed" in s.lower()), None)

    res = raw.get("resolution", raw.get("x-resolution", ("", "")))[0]
    m = re.match(r"([\d.]+)\.\.([\d.]+)", res)
    if m:
        caps["dpi_range"] = (int(float(m.group(1))), int(float(m.group(2))))
    else:
        caps["dpi_list"] = sorted(int(n) for n in re.findall(r"\d+", res))

    for key, name in (("x", "width"), ("y", "height")):
        m = re.match(r"[\d.-]+\.\.([\d.]+)mm", raw.get(key, ("", ""))[0])
        if m:
            caps[name] = float(m.group(1))
    return caps


def capabilities(device):
    run = subprocess.run([scanimage(), "-d", device, "-A"], timeout=90,
                         capture_output=True, text=True)
    if run.returncode:
        raise ScanError(run.stderr.strip() or "The scanner did not answer.")
    return parse_options(run.stdout)


def nearest_dpi(caps, want):
    if caps["dpi_range"]:
        low, high = caps["dpi_range"]
        return max(low, min(high, want))
    if caps["dpi_list"]:
        enough = [d for d in caps["dpi_list"] if d >= want]
        return enough[0] if enough else caps["dpi_list"][-1]
    return want


def scan(device, caps, dpi, height, target):
    """Scan the glass from the start down to `height` mm into a PNG file."""
    cmd = [scanimage(), "-d", device, "--format=png"]
    if caps["source"]:
        cmd += ["--source", caps["source"]]
    if caps["mode"]:
        cmd += ["--mode", caps["mode"]]
    if caps["dpi_range"] or caps["dpi_list"]:
        cmd += ["--resolution", str(dpi)]
    if caps["width"]:
        cmd += ["-x", str(caps["width"])]
    if caps["height"] and height:
        cmd += ["-y", str(height)]
    with open(target, "wb") as out:
        run = subprocess.run(cmd, stdout=out, stderr=subprocess.PIPE, text=True)
    if run.returncode or not os.path.getsize(target):
        raise ScanError(run.stderr.strip() or "The scanner stopped early.")
