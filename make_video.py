#!/usr/bin/env python3
"""Astral Age — One Minute of Star Magic (v2).

Generates a 45-second vertical (720x1280, 24 fps) pilot for an 80s New Age
space-magic fantasy series, entirely from code: original nebula skies,
chrome geometry, glowing sigils, a hooded traveller, and an original
synth-pad score. No borrowed footage, art, music or characters.

Outputs in the current directory:
  video.mp4  — H.264 + AAC, vertical, 45 s
  audio.wav  — the synth score (intermediate, kept for inspection)

Run:  python3 make_video.py
Requires: numpy, Pillow, ffmpeg on PATH. Deterministic (fixed seed).
"""
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SEED = 20261207
W, H = 720, 1280
FPS = 24
DURATION = 45.0
N_FRAMES = int(DURATION * FPS)
SR = 44100

FONT_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
SHOTS = 8  # one shot per ~5.625 s; stills are sampled at the middle of each


def load_font(size, bold=False):
    for path in FONT_PATHS:
        try:
            if bold and "Bold" in path:
                return ImageFont.truetype(path, size)
            if not bold:
                return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def nebula_base(rng, palette):
    """Precompute a soft vertical-gradient nebula backdrop for one shot."""
    top = np.array(palette[0], dtype=np.float32)
    mid = np.array(palette[1], dtype=np.float32)
    bot = np.array(palette[2], dtype=np.float32)
    t = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    base = np.zeros((H, W, 3), dtype=np.float32)
    upper = t < 0.5
    base[:] = np.where(
        upper,
        top[None, None, :] * (1 - t * 2) + mid[None, None, :] * (t * 2),
        mid[None, None, :] * (1 - (t - 0.5) * 2) + bot[None, None, :] * ((t - 0.5) * 2),
    )
    # Soft glowing blobs of colour.
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    for _ in range(7):
        cx, cy = rng.uniform(0, W), rng.uniform(0, H)
        rad = rng.uniform(180, 420)
        col = np.array(palette[rng.integers(0, 3)], dtype=np.float32)
        glow = np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * rad * rad))
        base += glow[:, :, None] * col[None, None, :] * 0.35
    return np.clip(base, 0, 255).astype(np.uint8)


def make_stars(rng, count):
    x = rng.uniform(0, W, count)
    y = rng.uniform(0, H, count)
    r = rng.uniform(0.6, 2.6, count)
    phase = rng.uniform(0, 2 * math.pi, count)
    speed = rng.uniform(0.5, 2.0, count)
    return x, y, r, phase, speed


def draw_glow(draw, cx, cy, radius, colour, layers=5):
    """Soft halo: concentric translucent circles, brightest at the centre."""
    for k in range(layers, 0, -1):
        f = k / layers
        r = radius * f
        a = int(28 * (1 - f) + 18)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r],
                     fill=(colour[0], colour[1], colour[2], a))


def draw_traveller(draw, cx, cy, scale, cloak_sway, glow):
    """Original hooded traveller silhouette, standing, cloak and hood."""
    s = scale
    # Cloak: a long bell shape.
    cloak = [
        (cx - 52 * s, cy + 210 * s),
        (cx - 46 * s, cy + 40 * s),
        (cx - 30 * s, cy - 55 * s),
        (cx + 30 * s, cy - 55 * s),
        (cx + 46 * s, cy + 40 * s),
        (cx + 52 * s, cy + 210 * s),
    ]
    sway = cloak_sway * 8 * s
    cloak = [(x + sway * (y - cy) / (220 * s), y) for x, y in cloak]
    draw.polygon(cloak, fill=(16, 12, 34))
    # Hood: rounded head with a dark face opening.
    draw.ellipse([cx - 34 * s, cy - 118 * s, cx + 34 * s, cy - 52 * s],
                 fill=(16, 12, 34))
    draw.ellipse([cx - 20 * s, cy - 104 * s, cx + 20 * s, cy - 62 * s],
                 fill=(4, 2, 10))
    # Two small star-glow eyes.
    for ex in (-8 * s, 8 * s):
        draw.ellipse([cx + ex - 3 * s, cy - 88 * s, cx + ex + 3 * s, cy - 82 * s],
                     fill=(150, 220, 255))
    # Staff with a glowing orb, held to the traveller's right.
    sx = cx + 66 * s
    draw.line([sx, cy - 40 * s, sx, cy + 190 * s], fill=(120, 110, 160), width=max(2, int(3 * s)))
    draw_glow(draw, sx, cy - 64 * s, 46 * s, (140, 220, 255))
    draw.ellipse([sx - 14 * s, cy - 78 * s, sx + 14 * s, cy - 50 * s],
                 fill=(140, 220, 255))
    draw.ellipse([sx - 22 * s, cy - 86 * s, sx + 22 * s, cy - 42 * s],
                 outline=(140, 220, 255), width=2)


def draw_sigil(draw, cx, cy, radius, angle, colour):
    """A glowing circular sigil: rings, spokes and orbiting runes."""
    draw_glow(draw, cx, cy, radius * 1.15, colour)
    draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius],
                 outline=colour, width=3)
    draw.ellipse([cx - radius * 0.72, cy - radius * 0.72,
                  cx + radius * 0.72, cy + radius * 0.72],
                 outline=colour, width=2)
    for k in range(8):
        a = angle + k * math.pi / 4
        x1 = cx + math.cos(a) * radius * 0.72
        y1 = cy + math.sin(a) * radius * 0.72
        x2 = cx + math.cos(a) * radius
        y2 = cy + math.sin(a) * radius
        draw.line([x1, y1, x2, y2], fill=colour, width=2)
    for k in range(6):
        a = angle * 1.7 + k * math.pi / 3
        rx = cx + math.cos(a) * radius * 1.12
        ry = cy + math.sin(a) * radius * 1.12
        draw.ellipse([rx - 5, ry - 5, rx + 5, ry + 5], fill=colour)


def draw_text_centred(draw, text, y, font, fill, spacing=6):
    widths = [draw.textlength(ch, font=font) for ch in text]
    total = sum(widths) + spacing * (len(text) - 1)
    x = (W - total) / 2
    for ch, w in zip(text, widths):
        draw.text((x, y), ch, font=font, fill=fill)
        x += w + spacing


_VIGNETTE = None


def vignette(img):
    """Darken the frame edges slightly, for a soft 80s film feel."""
    global _VIGNETTE
    if _VIGNETTE is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        dx = (xx - W / 2) / (W / 2)
        dy = (yy - H / 2) / (H / 2)
        d = np.sqrt(dx * dx + dy * dy)
        _VIGNETTE = np.clip(1.0 - 0.28 * np.clip(d - 0.55, 0, None) ** 2,
                            0.72, 1.0).astype(np.float32)
    arr = np.asarray(img, dtype=np.float32) * _VIGNETTE[:, :, None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def render_frame(t, bases, stars):
    """Render one frame at time t (seconds)."""
    shot = min(SHOTS - 1, int(t / (DURATION / SHOTS)))
    local = (t - shot * (DURATION / SHOTS)) / (DURATION / SHOTS)
    img = Image.fromarray(bases[shot]).convert("RGB")
    draw = ImageDraw.Draw(img, "RGBA")
    x, y, r, phase, speed = stars
    tw = 0.55 + 0.45 * np.sin(phase + t * speed)
    for xi, yi, ri, twi in zip(x, y, r, tw):
        v = int(120 + 135 * twi)
        draw.ellipse([xi - ri, yi - ri, xi + ri, yi + ri],
                     fill=(v, v, min(255, v + 30)))
    title_font = load_font(64, bold=True)
    small_font = load_font(30)
    if shot == 0:
        # Opening: the hooded traveller appears under a rising sigil.
        fade = min(1.0, local * 2.5)
        draw_traveller(draw, W / 2, H * 0.52, 1.15, math.sin(t * 0.8), fade)
        draw_sigil(draw, W / 2, H * 0.22, 110, t * 0.25, (120, 200, 255))
        if local > 0.45:
            a = int(255 * min(1.0, (local - 0.45) * 3))
            draw_text_centred(draw, "ASTRAL AGE", H * 0.80, title_font,
                              (235, 225, 255, a))
            draw_text_centred(draw, "one minute of star magic", H * 0.86,
                              small_font, (190, 200, 235, a))
    elif shot == 1:
        # Chrome geometry: concentric rings turning over the nebula.
        for k, rad in enumerate((300, 220, 140)):
            a0 = t * (0.4 + 0.15 * k)
            draw.ellipse([W / 2 - rad, H / 2 - rad, W / 2 + rad, H / 2 + rad],
                         outline=(200, 210, 230), width=4)
            for m in range(3):
                a = a0 + m * 2 * math.pi / 3
                px = W / 2 + math.cos(a) * rad
                py = H / 2 + math.sin(a) * rad
                draw.ellipse([px - 12, py - 12, px + 12, py + 12],
                             fill=(220, 230, 255))
        draw_text_centred(draw, "the chrome gates", H * 0.82, small_font,
                          (210, 215, 245))
    elif shot == 2:
        # A great glowing sigil fills the sky.
        draw_sigil(draw, W / 2, H * 0.42, 250, t * 0.3, (150, 210, 255))
        draw_sigil(draw, W / 2, H * 0.42, 150, -t * 0.45, (255, 190, 220))
        draw_text_centred(draw, "the sigil remembers", H * 0.82, small_font,
                          (210, 215, 245))
    elif shot == 3:
        # A comet streaks across a deep starfield.
        cx = W * (0.15 + 0.7 * local)
        cy = H * (0.25 + 0.25 * local)
        for k in range(12):
            f = k / 12
            px = cx - f * 260
            py = cy - f * 120
            draw.ellipse([px - 6 + f * 4, py - 6 + f * 4, px + 6 - f * 4, py + 6 - f * 4],
                         fill=(255, 240, 200))
        draw.ellipse([cx - 16, cy - 16, cx + 16, cy + 16], fill=(255, 250, 225))
        draw_glow(draw, cx, cy, 60, (255, 240, 200))
        draw_text_centred(draw, "a star falls upward", H * 0.82, small_font,
                          (210, 215, 245))
    elif shot == 4:
        # The traveller walks across the frame, left to right.
        cx = W * (0.18 + 0.64 * local)
        draw_traveller(draw, cx, H * 0.52, 1.0, math.sin(t * 2.2), 1.0)
        draw_sigil(draw, W * 0.82, H * 0.2, 70, t * 0.5, (120, 200, 255))
        draw_text_centred(draw, "the traveller walks on", H * 0.82, small_font,
                          (210, 215, 245))
    elif shot == 5:
        # A ringed planet rises over the horizon glow.
        py = H * (0.62 - 0.10 * local)
        draw_glow(draw, W / 2, py, 260, (170, 130, 220))
        draw.ellipse([W / 2 - 190, py - 190, W / 2 + 190, py + 190],
                     fill=(150, 120, 190))
        # Crescent shadow: a dark disc offset to one side.
        draw.ellipse([W / 2 - 90, py - 190, W / 2 + 250, py + 190],
                     fill=(96, 72, 130))
        draw.ellipse([W / 2 - 190, py - 190, W / 2 + 190, py + 190],
                     outline=(220, 190, 255), width=3)
        draw.line([W / 2 - 280, py + 60, W / 2 + 280, py - 60],
                  fill=(220, 210, 255), width=6)
        draw_text_centred(draw, "the world below wakes", H * 0.82, small_font,
                          (210, 215, 245))
    elif shot == 6:
        # The traveller reaches for the sigil; light answers.
        draw_sigil(draw, W / 2, H * 0.30, 150, t * 0.35, (170, 220, 255))
        draw_traveller(draw, W / 2, H * 0.58, 1.05, math.sin(t * 1.4), 1.0)
        beam = int(60 + 40 * math.sin(t * 2))
        draw.line([W / 2 + 60, H * 0.55, W / 2, H * 0.30],
                  fill=(180, 230, 255, beam + 120), width=4)
        draw_text_centred(draw, "the light answers", H * 0.82, small_font,
                          (210, 215, 245))
    else:
        # Closing: the traveller, remembered from the first shot.
        draw_traveller(draw, W / 2, H * 0.52, 1.15, math.sin(t * 0.8), 1.0)
        draw_sigil(draw, W / 2, H * 0.22, 110, t * 0.25, (120, 200, 255))
        if local > 0.35:
            a = int(255 * min(1.0, (local - 0.35) * 3))
            draw_text_centred(draw, "ASTRAL AGE", H * 0.80, title_font,
                              (235, 225, 255, a))
            draw_text_centred(draw, "the journey begins", H * 0.86,
                              small_font, (190, 200, 235, a))
    return vignette(img)


def make_audio(path):
    """Original synth-pad score: slow chords, detuned saws, soft plucks."""
    n = int(SR * DURATION)
    t = np.arange(n, dtype=np.float32) / SR
    chords = [
        (0.0, [110.0, 164.81, 220.0, 261.63]),   # Am
        (11.25, [87.31, 130.81, 174.61, 220.0]),  # F
        (22.5, [130.81, 164.81, 196.0, 261.63]),  # C
        (33.75, [98.0, 146.83, 196.0, 246.94]),   # G
    ]
    sig = np.zeros(n, dtype=np.float32)
    for start, freqs in chords:
        seg = (t >= start) & (t < start + 11.25)
        tt = t - start
        env = np.minimum(1.0, tt / 2.0) * np.minimum(1.0, (11.25 - tt) / 3.0)
        for f in freqs:
            sig += np.where(seg, 0.05 * env * np.sin(2 * np.pi * f * tt)
                            + 0.03 * env * np.sin(2 * np.pi * f * 1.005 * tt), 0)
    # Gentle arpeggio plucks, one note every half second.
    notes = [440.0, 523.25, 659.25, 880.0, 783.99, 659.25, 523.25, 440.0]
    for k, f in enumerate(notes * 12):
        start = k * 0.5
        if start >= DURATION:
            break
        seg = (t >= start) & (t < start + 0.45)
        tt = t - start
        env = np.exp(-tt * 6.0)
        sig += np.where(seg, 0.08 * env * np.sin(2 * np.pi * f * tt), 0)
    sig = np.clip(sig * 0.9, -0.95, 0.95)
    stereo = np.stack([sig, sig], axis=1)
    pcm = (stereo * 32767).astype(np.int16)
    import wave
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    return path


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    rng = np.random.default_rng(SEED)
    palettes = [
        [(10, 8, 40), (48, 24, 90), (8, 6, 26)],
        [(8, 10, 44), (30, 40, 110), (60, 20, 80)],
        [(16, 6, 48), (70, 30, 110), (10, 8, 30)],
        [(6, 8, 36), (24, 30, 90), (40, 16, 70)],
        [(10, 10, 42), (50, 26, 96), (8, 6, 26)],
        [(12, 8, 46), (80, 40, 100), (20, 10, 40)],
        [(8, 8, 40), (40, 28, 100), (70, 24, 80)],
        [(10, 8, 40), (48, 24, 90), (8, 6, 26)],
    ]
    bases = [nebula_base(rng, p) for p in palettes]
    stars = make_stars(rng, 260)
    audio = make_audio(os.path.join(here, "audio.wav"))
    out = os.path.join(here, "video.mp4")
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "pipe:0",
        "-i", audio,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
        "-preset", "medium", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "128k", "-shortest", out,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(N_FRAMES):
        frame = render_frame(i / FPS, bases, stars)
        proc.stdin.write(np.asarray(frame, dtype=np.uint8).tobytes())
        if i % 240 == 0:
            print(f"frame {i}/{N_FRAMES}", flush=True)
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        print("ffmpeg failed", file=sys.stderr)
        sys.exit(1)
    print(out)
    print(f"wrote {out} ({DURATION}s, {W}x{H}, {FPS} fps)")


if __name__ == "__main__":
    main()
