#!/usr/bin/env python3
"""Regenerate every Pomegr icon/logo bitmap in the Android project from branding/pomegr_logo.svg.

Needs rsvg-convert and ImageMagick 7 (`magick`). Run from anywhere:
    python3 branding/make_assets.py
"""
import os
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "app", "src")
LOGO = os.path.join(HERE, "pomegr_logo.svg")
BG = "#1B1B1F"          # launcher / splash background
TEXT = "#F6EEF0"        # wordmark colour
FONT = "Fira Sans"
WORD = "pomegr"

DENSITIES = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}

tmp = tempfile.mkdtemp(prefix="pomegr-assets-")


def run(*args):
    subprocess.run(args, check=True, stderr=subprocess.DEVNULL)


def out(*parts):
    path = os.path.join(SRC, *parts)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


# Logo rendered big and trimmed to its visible bounds, so every layout below can place it exactly.
TRIM = os.path.join(tmp, "logo_trim.png")
run("rsvg-convert", "-w", "2048", LOGO, "-o", os.path.join(tmp, "logo_big.png"))
run("magick", os.path.join(tmp, "logo_big.png"), "-trim", "+repage", TRIM)


def logo_on(canvas, size, frac, bg="none", shape=None, dst=None):
    """Logo fitted into frac*size, centred on a size x size canvas; shape = None|'round'|'rounded'."""
    inner = int(size * frac)
    layer = os.path.join(tmp, "layer.png")
    run("magick", "-size", f"{size}x{size}", f"xc:{bg}",
        "(", TRIM, "-resize", f"{inner}x{inner}", ")", "-gravity", "center", "-composite", layer)
    if shape:
        mask = os.path.join(tmp, "mask.png")
        if shape == "round":
            draw = f"circle {size/2},{size/2} {size/2},{size*0.02}"
        else:
            r = size * 0.18
            draw = f"roundrectangle {size*0.02},{size*0.02} {size*0.98},{size*0.98} {r},{r}"
        run("magick", "-size", f"{size}x{size}", "xc:none", "-fill", "white", "-draw", draw, mask)
        run("magick", layer, "-alpha", "set", mask, "-compose", "DstIn", "-composite", dst)
    else:
        run("magick", layer, dst)


def wordmark(height, dst):
    svg = os.path.join(tmp, "word.svg")
    h = 200
    with open(svg, "w") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{h*1.4:.0f}">'
                f'<text x="10" y="{h:.0f}" font-family="{FONT}" font-weight="600" font-size="{h:.0f}" '
                f'fill="{TEXT}" letter-spacing="2">{WORD}</text></svg>')
    big = os.path.join(tmp, "word_big.png")
    run("rsvg-convert", "-z", "2", svg, "-o", big)
    run("magick", big, "-trim", "+repage", "-resize", f"x{height}", dst)


def lockup(w, h, dst, vertical):
    """Logo + wordmark on a transparent w x h canvas."""
    word = os.path.join(tmp, "word.png")
    logo = os.path.join(tmp, "lockup_logo.png")
    if vertical:
        run("magick", TRIM, "-resize", f"x{int(h*0.62)}", logo)
        wordmark(int(h * 0.2), word)
        run("magick", "-size", f"{w}x{h}", "xc:none",
            "(", logo, ")", "-gravity", "north", "-geometry", "+0+0", "-composite",
            "(", word, ")", "-gravity", "south", "-geometry", f"+0+{int(h*0.04)}", "-composite", dst)
    else:
        run("magick", TRIM, "-resize", f"x{int(h*0.9)}", logo)
        wordmark(int(h * 0.42), word)
        run("magick", "-size", f"{w}x{h}", "xc:none",
            "(", logo, ")", "-gravity", "west", "-geometry", f"+{int(w*0.02)}+0", "-composite",
            "(", word, ")", "-gravity", "west", "-geometry", f"+{int(h*0.98)}+{int(h*0.04)}", "-composite", dst)


def launcher_set(flavor, name="ic_launcher", round_name="ic_launcher_round", ext="png", foreground=True):
    for d, s in DENSITIES.items():
        px = int(48 * s)
        logo_on(None, px, 0.78, BG, "rounded", out(flavor, "res", f"mipmap-{d}", f"{name}.{ext}"))
        logo_on(None, px, 0.70, BG, "round", out(flavor, "res", f"mipmap-{d}", f"{round_name}.{ext}"))
        if foreground:
            # adaptive foreground: 108dp canvas, keep the art inside the 66dp safe zone
            logo_on(None, int(108 * s), 0.58, "none", None,
                    out(flavor, "res", f"mipmap-{d}", f"ic_launcher_foreground.{ext}"))


# --- main (all flavours) ---
launcher_set("main")
logo_on(None, 512, 0.80, BG, None, out("main", "ic_launcher-playstore.png"))
logo_on(None, 512, 0.80, BG, "rounded", out("main", "ic_launcher-web.png"))
logo_on(None, 801, 0.96, "none", None, out("main", "res", "drawable", "pomegr_logo.png"))
lockup(1420, 511, out("main", "res", "drawable", "pomegr_header.png"), vertical=False)
lockup(1024, 670, out("main", "assets", "logo.png"), vertical=True)   # VR splash screen texture

# --- other headset flavours that ship their own launcher art ---
for d, s in DENSITIES.items():
    px = int(48 * s)
    logo_on(None, px, 0.78, BG, "rounded", out("lynx", "res", f"mipmap-{d}", "ic_launcher_lynx.png"))
    logo_on(None, px, 0.70, BG, "round", out("lynx", "res", f"mipmap-{d}", "ic_launcher_round_lynx.png"))
launcher_set("visionglass", ext="webp")
logo_on(None, 512, 0.80, BG, None, out("visionglass", "ic_launcher-playstore.png"))
run("magick", "-size", "512x512", f"xc:{BG}", out("pfdmxr", "res", "mipmap-anydpi-v26", "ic_launcher_background.png"))

print("assets written under", os.path.normpath(SRC))
