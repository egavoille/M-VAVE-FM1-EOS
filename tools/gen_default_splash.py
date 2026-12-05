#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Draws the startup animation (assets/splash.gif) from the logos assets/logo-mvave.png and
assets/logo-eos.png (white on black or transparent):

  1. a slit of light switches on in the centre;
  2. it opens like a shutter and reveals the eos logo;
  3. a glint sweeps the logo, and the M-VAVE logo appears above it.

The version number is not in the animation: the firmware draws it on top, at the bottom (always correct).

  python3 tools/gen_default_splash.py          -> assets/splash.gif   (then tools/make_splash.py assets/splash.gif)
  python3 tools/gen_default_splash.py --logos M-VAVE.png EOS.png   (to use other logo files)
"""
import argparse
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
W = 240
FPS = 20
N = 44
LIGHT = (255, 226, 178)          # the light: warm white

EOS_W, EOS_Y = 196, 104          # the eos logo: width, top
MV_W, MV_Y = 124, 64             # the M-VAVE logo: width, top


def mask_of(path):
    """white logo (on black or transparent) -> greyscale mask"""
    im = Image.open(path).convert("RGBA")
    bg = Image.new("RGBA", im.size, (0, 0, 0, 255))
    bg.alpha_composite(im)
    m = bg.convert("L").point(lambda v: 0 if v < 70 else min(255, (v - 70) * 255 // 150))   # the grey background: black
    box = m.point(lambda v: 255 if v > 40 else 0).getbbox()      # tight crop
    return m.crop(box) if box else m


def scaled(mask, width):
    h = round(mask.height * width / mask.width)
    return mask.resize((width, h), Image.LANCZOS)


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def frame(i, eos, mv):
    t = i / (N - 1)
    img = Image.new("RGB", (W, W), (0, 0, 0))
    cy = EOS_Y + eos.height // 2                                 # the centre of the eos logo

    # 1-2: the slit of light, then the shutter opening
    slit = ease(t / 0.14)                                        # the slit grows
    openk = ease((t - 0.14) / 0.36)                              # then opens vertically
    half = int(1 + openk * (eos.height // 2 + 10))
    if slit > 0:
        glow = Image.new("L", (W, W), 0)
        gl = int(slit * 118)
        x0, x1 = W // 2 - gl, W // 2 + gl
        g = Image.new("L", (x1 - x0, 2), 255)
        glow.paste(g, (x0, cy - half - 1))
        glow.paste(g, (x0, cy + half - 1))
        k = 1.0 - ease((t - 0.55) / 0.2)                         # the light edges then fade out
        glow = glow.filter(ImageFilter.GaussianBlur(2.2)).point(lambda v, k=k: int(min(255, v * 2.4) * k))
        sharp = Image.new("L", (W, W), 0)
        sharp.paste(Image.new("L", (x1 - x0, 1), int(255 * k)), (x0, cy - half))
        sharp.paste(Image.new("L", (x1 - x0, 1), int(255 * k)), (x0, cy + half - 1))
        lips = ImageChops.lighter(glow, sharp)
        img = ImageChops.add(img, Image.merge("RGB", [lips.point(lambda v, c=c: v * c // 255) for c in LIGHT]))

    # the eos logo, visible through the open shutter
    if openk > 0:
        win = Image.new("L", (W, W), 0)
        win.paste(Image.new("L", (W, 2 * half), 255), (0, cy - half))
        logo = Image.new("L", (W, W), 0)
        logo.paste(eos, ((W - eos.width) // 2, EOS_Y))
        vis = ImageChops.multiply(logo, win)
        # 3: the glint sweeping the letters
        sweep = (t - 0.52) / 0.3
        if 0 < sweep < 1:
            band = Image.linear_gradient("L").rotate(90, expand=True).resize((W, W))
            sx = int(-60 + sweep * (W + 120))
            hl = Image.new("L", (W, W), 0)
            hl.paste(Image.new("L", (34, W), 255), (sx, 0))
            hl = hl.filter(ImageFilter.GaussianBlur(9))
            warm = ImageChops.multiply(vis, hl)
            base = Image.merge("RGB", [vis.point(lambda v: v * 222 // 255)] * 3)
            img = ImageChops.add(img, ImageChops.add(base, Image.merge("RGB", [warm.point(lambda v, c=c: v * c // 300) for c in LIGHT])))
        else:
            lvl = 222 if t < 0.52 else 255 if t > 0.82 else 236
            img = ImageChops.add(img, Image.merge("RGB", [vis.point(lambda v, l=lvl: v * l // 255)] * 3))

    # the M-VAVE logo, sliding down slightly as it appears
    a = ease((t - 0.6) / 0.25)
    if a > 0:
        dy = int((1 - a) * -6)
        lay = Image.new("L", (W, W), 0)
        lay.paste(mv, ((W - mv.width) // 2, MV_Y + dy))
        img = ImageChops.add(img, Image.merge("RGB", [lay.point(lambda v, a=a: int(v * a))] * 3))
    return img


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--logos", nargs=2, metavar=("MVAVE", "EOS"),
                    default=[str(ROOT / "assets" / "logo-mvave.png"), str(ROOT / "assets" / "logo-eos.png")])
    ap.add_argument("--out", default=str(ROOT / "assets" / "splash.gif"))
    a = ap.parse_args()
    mv = scaled(mask_of(a.logos[0]), MV_W)
    eos = scaled(mask_of(a.logos[1]), EOS_W)
    frames = [frame(i, eos, mv) for i in range(N)]
    frames[0].save(a.out, save_all=True, append_images=frames[1:], duration=int(1000 / FPS), loop=0)
    print(f"{a.out}: {N} frames, {FPS} fps")


if __name__ == "__main__":
    main()
