#!/usr/bin/env python3
"""Draws the boot animation: arranque.png (background) and luz-00..27.png (one lit LED each).

    python scripts/kiosk/splash/dibujar.py CARPETA_CON_LATO

Only needed to change the artwork; needs Pillow and the Lato fonts (Raspberry Pi OS has them in
/usr/share/fonts/truetype/lato). piano-led.script and show_splash.py place the lights with the
same numbers as here: LEDS, LEFT, STEP, LED_Y and the size of each light."""
import colorsys
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
W, H = 800, 480
LEDS, LEFT, STEP, LED_Y = 28, 100, 600 / 28, 262   # LED i is centred on LEFT + STEP * (i + 0.5)
LIGHT_W, LIGHT_H, LIGHT_TOP = 90, 170, 45          # the LED is LIGHT_TOP px below the light's top
KEYS_TOP, KEYS_H, KEYS = 278, 92, 14
BACK, TOP, INK, MUTED, AMBER = "#0f1218", "#1a2130", "#f2efe8", "#8f98aa", "#f5b942"
S = 4  # supersampling


def color(i):
    """Blue to violet, rose and amber along the strip."""
    h = (205 + (400 - 205) * i / (LEDS - 1)) % 360
    return tuple(round(c * 255) for c in colorsys.hls_to_rgb(h / 360, 0.66, 0.85))


def background(fonts):
    img = Image.new("RGB", (W * S, H * S), BACK)
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse((60, -190, 740, 250), fill=150)
    glow = glow.filter(ImageFilter.GaussianBlur(90)).resize(img.size)
    img.paste(Image.new("RGB", img.size, TOP), (0, 0), glow)
    d = ImageDraw.Draw(img)

    light = ImageFont.truetype(str(fonts / "Lato-Light.ttf"), 68 * S)
    bold = ImageFont.truetype(str(fonts / "Lato-Bold.ttf"), 68 * S)
    gap = 18 * S
    x = (W * S - light.getlength("Piano") - gap - bold.getlength("LED")) / 2
    d.text((x, 178 * S), "Piano", font=light, fill=INK, anchor="ls")
    d.text((x + light.getlength("Piano") + gap, 178 * S), "LED", font=bold, fill=AMBER, anchor="ls")

    key = 600 / KEYS
    for k in range(KEYS):
        x = LEFT + k * key
        d.rounded_rectangle([v * S for v in (x + 1, KEYS_TOP, x + key - 1, KEYS_TOP + KEYS_H)],
                            radius=4 * S, fill="#262d3b", corners=(False, False, True, True))
    for k in range(KEYS):
        if k % 7 in (0, 1, 3, 4, 5):
            x = LEFT + (k + 1) * key
            d.rounded_rectangle([v * S for v in (x - 12, KEYS_TOP, x + 12, KEYS_TOP + 56)],
                                radius=3 * S, fill="#0f1218", corners=(False, False, True, True))
    d.rounded_rectangle([v * S for v in (LEFT - 8, LED_Y - 8, LEFT + 608, LED_Y + 8)], radius=8 * S, fill="#090b10")
    for i in range(LEDS):
        x = LEFT + STEP * (i + 0.5)
        d.rounded_rectangle([v * S for v in (x - 5, LED_Y - 3, x + 5, LED_Y + 3)], radius=3 * S, fill="#2c3444")

    small = ImageFont.truetype(str(fonts / "Lato-Regular.ttf"), 19 * S)
    d.text((W * S / 2, 424 * S), "Cargando…", font=small, fill=MUTED, anchor="ms")
    return img.resize((W, H), Image.LANCZOS)


def light(i):
    """The LED, its halo and the light it throws on the keys below."""
    c, cx, cy = color(i), LIGHT_W * S / 2, LIGHT_TOP * S
    size = (LIGHT_W * S, LIGHT_H * S)
    beam = Image.new("L", size, 0)
    ImageDraw.Draw(beam).polygon([(cx - 8 * S, cy), (cx + 8 * S, cy), (cx + 20 * S, cy + 100 * S),
                                  (cx - 20 * S, cy + 100 * S)], fill=105)
    fade = Image.linear_gradient("L").transpose(Image.FLIP_TOP_BOTTOM).resize((size[0], 108 * S))
    mask = Image.new("L", size, 0)
    mask.paste(fade, (0, int(cy)))
    beam = ImageChops.multiply(beam.filter(ImageFilter.GaussianBlur(5 * S)), mask)
    halo = Image.new("L", size, 0)
    ImageDraw.Draw(halo).ellipse((cx - 14 * S, cy - 11 * S, cx + 14 * S, cy + 11 * S), fill=190)
    halo = halo.filter(ImageFilter.GaussianBlur(8 * S))
    alpha = ImageChops.lighter(beam, halo)
    core = Image.new("L", size, 0)
    ImageDraw.Draw(core).rounded_rectangle((cx - 5 * S, cy - 3 * S, cx + 5 * S, cy + 3 * S), radius=3 * S, fill=255)
    img = Image.new("RGB", size, c)
    img.paste(tuple((v + 2 * 255) // 3 for v in c), (0, 0), core)
    img.putalpha(ImageChops.lighter(alpha, core))
    return img.resize((LIGHT_W, LIGHT_H), Image.LANCZOS)


if __name__ == "__main__":
    background(Path(sys.argv[1])).save(HERE / "arranque.png", optimize=True)
    for n in range(LEDS):
        light(n).save(HERE / f"luz-{n:02d}.png", optimize=True)
