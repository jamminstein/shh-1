#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""SHH-1's download, as its landing page offers it (the folder ../shh, https://jamminstein.github.io/shh/):

    download/shh-1-X.Y.zip              the package for the FM-1 (shh1-X.Y.fwsc), how to install it (README.txt),
                                        the licence and the changelog
    download/shh-1-X.Y-source.tar.gz    the source it was built from: this repository at the commit built, without
                                        CLAUDE.md (working notes) and the film (3 MB that build nothing)
    download/SHA256SUMS

The GPL lets nobody be handed the package without a way to its source from the same place: so the two are written
together, always, and from a clean tree (what is built is what is archived). Run twice on one commit, it writes
the same bytes twice.

    python3 tools/site_download.py X.Y [--out ../shh]      (needs Docker on a Mac, cc, git)
"""
import argparse
import gzip
import hashlib
import io
import os
import platform
import re
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEFT_OUT = ["CLAUDE.md", "docs/shh-1-demo.mp4"]
PAGE = "https://jamminstein.github.io/shh/"

NOTES = """\
SHH-1 {version}
A white noise machine for babies, as a firmware.            {page}


WHAT THIS IS

shh1-{version}.fwsc is a firmware for the M-VAVE FM-1. Once it is installed, the FM-1 is SHH-1 until you install
something else: switched on, it plays a soft noise that breathes, a mobile of five pendants chimes a lullaby over
it, and the keys are a quiet xylophone. The page above says the rest, and plays it.

SHH-1 is a personal project. It is not made or endorsed by M-VAVE, it is not for sale, and it is not a certified
baby product or a medical device.


BEFORE YOU INSTALL IT

  * It has never run on a real FM-1. It is built for one and every check of the build passes; it starts, draws
    and sounds in an FM-1 emulator; {tests} tests listen to it on a computer; and the platform under it
    (Dinghy 0.6.1) does run on the device. But nobody has installed this yet. If you do, you are the first,
    and you do it at your own risk.
  * It takes the place of the firmware that is on the FM-1 now. To go back, install that firmware again the
    same way: have its package at hand before you start.
  * If it does not start: the platform's notes (docs/RULES.md in the source) say that an FM-1 whose firmware
    crashes twice while starting goes into a USB rescue by itself, where an installer still works, and that
    holding OCT- while switching on forces that rescue.
  * There is no warranty of any kind (sections 15 and 16 of the licence).


INSTALLING

Connect the FM-1 to a computer by USB and switch it on. Then either

    python3 tools/fm1_install.py shh1-{version}.fwsc

with the installer that is in the source (it needs Python 3 and mido with python-rtmidi), or one of the web
installers for FM-1 firmware that take a .fwsc file. Afterwards the FM-1 reports the identity {identity}.

  shh1-{version}.fwsc   {size} bytes
  SHA-256           {sha}


USING IT

  KNOB 1 noise     how loud the shh is, 0 to 10 (0: only the mobile)
  KNOB 2 tone      shh (white noise), soft (the hiss taken off), rain (pink noise), deep (a rumble)
  KNOB 3 mobile    how often the pendants chime, still to 9
  KNOB 4 sleep     night (it never stops), or 15, 30, 45, 60, 90, 120 minutes: the last minute fades out
  SELECT breath    how much the noise swells and sinks, 0 to 9; a breath every 7 seconds
  MASTER           the volume
  white keys       a xylophone, 16 bars of one gentle scale
  black keys       the mobile's own bells
  OCT - / +        the keys an octave down / up
  PLAY             hush, and shh again
  HOME, held 1.5 s locks keys and knobs; held again, unlocks
  SAVE             keeps the settings

The screen goes dark 30 seconds after the last knob or button, and no light is ever lit: it is for a bedroom.


A WORD ABOUT VOLUME

SHH-1 has no idea how loud it is in your room: that is MASTER, the speaker or whatever it is plugged into, and
the distance. The usual advice for any sound machine near a baby: across the room, not in the cot, and quiet,
around 50 decibels where the baby lies (a phone app measures that well enough). Start with MASTER low.


LICENCE AND SOURCE

SHH-1 is free software under the GNU General Public License, version 3 only (the file LICENSE). It is built on
Dinghy by zvenson, which stands on Felucca by Leo Kuroshita (Hugelton Instruments) as SLOOP (isod89) carries
it: LICENSING.md says who made what.

The complete source of this build is shh-1-{version}-source.tar.gz, where this file came from:

    {page}download/shh-1-{version}-source.tar.gz

It is the tree at commit {commit}. Build it (its README.md says how) and you get this package.
"""


SDK = Path(os.environ.get("AC79_SDK") or Path.home() / "fw-AC79_AIoT_SDK")        # as build.sh looks for it
if not SDK.is_dir():
    SDK = Path.home() / ".jieli" / "ac79-sdk"                                     # (or just its three files)


def sh(*cmd):
    return subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True, text=True,
                          env=dict(os.environ, AC79_SDK=str(SDK))).stdout


def build(version):
    """The release package, built here and now. (JieLi's clang, emulated, now and then falls over a file that is
    fine: three tries.)"""
    cmd = ["tools/build_in_docker.sh"] if platform.system() == "Darwin" else ["sh", "build.sh"]
    for attempt in range(3):
        r = subprocess.run([*cmd, "--release", version], cwd=ROOT, capture_output=True, text=True)
        if r.returncode == 0:
            break
        print(f"build: try {attempt + 1} failed", file=sys.stderr)
    else:
        sys.exit(r.stdout + r.stderr)
    identity = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.startswith("package ")][-1].rsplit("identity ", 1)[1]
    return ROOT / "build" / f"shh1-{version}.fwsc", identity.strip()


def checked(pkg):
    """The package through the platform's own tests of a package (as tests/run_tests.sh runs them on a build): the
    running firmware takes it for an update, and the update loader writes it over another app."""
    host = ROOT / "build" / "host"
    host.mkdir(parents=True, exist_ok=True)
    cc = ["cc", "-O1", "-Wall", "-Wno-unused-function"]
    sh(*cc, "-o", str(host / "ota_test"), "tests/ota_test.c")
    sh(str(host / "ota_test"), str(pkg))
    (host / "old_app.bin").write_bytes((ROOT / "build" / "shh1.bin").read_bytes()[:30000])
    sh(sys.executable, "tools/fm1pkg_make.py", str(host / "old_app.bin"), "build/loader/ota.bin", str(host / "old.fwsc"))
    sh(*cc, "-o", str(host / "ldr_test"), "tests/ldr_test.c")
    sh(str(host / "ldr_test"), str(host / "old.fwsc"), str(pkg))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("version", help="X.Y, as in CHANGELOG.md")
    ap.add_argument("--out", type=Path, default=ROOT.parent / "shh")
    a = ap.parse_args()
    if sh("git", "status", "--porcelain").strip():
        sys.exit("the tree has changes: commit them first (the source that is published is the commit)")
    if f"\n## {a.version}\n" not in (ROOT / "CHANGELOG.md").read_text():
        sys.exit(f"CHANGELOG.md says nothing of {a.version}")
    commit = sh("git", "rev-parse", "HEAD").strip()
    when = datetime.fromtimestamp(int(sh("git", "log", "-1", "--format=%ct")), timezone.utc)
    pkg, identity = build(a.version)
    checked(pkg)
    data = pkg.read_bytes()
    r = subprocess.run([sys.executable, "tests/shh_test.py"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:                                                      # (the tests pass, or nothing is written)
        sys.exit(r.stderr)
    tests = int(re.search(r"Ran (\d+) tests", r.stderr)[1])
    notes = NOTES.format(version=a.version, page=PAGE, identity=identity, size=len(data), commit=commit, tests=tests,
                         sha=hashlib.sha256(data).hexdigest())

    out = a.out / "download"
    out.mkdir(parents=True, exist_ok=True)
    name = f"shh-1-{a.version}"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for inside, content in ((f"shh1-{a.version}.fwsc", data), ("README.txt", notes.encode()),
                                ("LICENSE", (ROOT / "LICENSE").read_bytes()),
                                ("LICENSING.md", (ROOT / "LICENSING.md").read_bytes()),
                                ("CHANGELOG.md", (ROOT / "CHANGELOG.md").read_bytes())):
            info = zipfile.ZipInfo(f"{name}/{inside}", when.timetuple()[:6])
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, content)
    (out / f"{name}.zip").write_bytes(buf.getvalue())

    tar = subprocess.run(["git", "archive", "--format=tar", f"--prefix={name}/", commit, "--", ".",
                          *(f":(exclude){p}" for p in LEFT_OUT)], cwd=ROOT, check=True, capture_output=True).stdout
    buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buf, compresslevel=9, mtime=0) as g:
        g.write(tar)
    (out / f"{name}-source.tar.gz").write_bytes(buf.getvalue())

    files = [out / f"{name}.zip", out / f"{name}-source.tar.gz"]
    (out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in files))
    for p in files:
        print(f"{p.stat().st_size:9d}  {p.relative_to(a.out)}")
    print(f"identity {identity}, commit {commit[:7]}, {tests} host tests; the page's download section names these files and sizes")


if __name__ == "__main__":
    main()
