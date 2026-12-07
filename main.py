#!/usr/bin/env python3
"""Astral Age Sprint — entrypoint (v2).

make.fun runs this program in a sandbox with only the standard library.
It hands in the still sheet of the video: it copies keyframes.jpg (the
8-still sheet made from video.mp4 with the kit's ffmpeg commands) to
/output/entry.png and prints that path.

The video itself (video.mp4) and the program that made it
(make_video.py) ship in this repository; this file only delivers the
sheet the judge sees.
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))

# The gate's caps for /output/entry.png: at most 1024x1024 px, 1 MiB.
MAX_BYTES = 1_048_576
MAX_SIDE = 1024


def sheet_size(path):
    """Read a JPEG's pixel size from its SOF0 marker (no decoder needed)."""
    with open(path, "rb") as fh:
        data = fh.read()
    i = 2
    while i < len(data) - 1:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            height = int.from_bytes(data[i + 5:i + 7], "big")
            width = int.from_bytes(data[i + 7:i + 9], "big")
            return width, height
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        size = int.from_bytes(data[i + 2:i + 4], "big")
        i += 2 + size
    raise ValueError("no JPEG frame header found in keyframes.jpg")


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    src = os.path.join(HERE, "keyframes.jpg")
    width, height = sheet_size(src)
    nbytes = os.path.getsize(src)
    if width > MAX_SIDE or height > MAX_SIDE:
        raise SystemExit(f"sheet too large: {width}x{height} (max {MAX_SIDE})")
    if nbytes > MAX_BYTES:
        raise SystemExit(f"sheet too big: {nbytes} bytes (max {MAX_BYTES})")
    out = os.path.join(out_dir, "entry.png")
    shutil.copyfile(src, out)
    print(f"sheet {width}x{height}, {nbytes} bytes")
    print(out)


if __name__ == "__main__":
    main()
