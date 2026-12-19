"""Generate the QuickResize application icon (assets/quickresize.ico + .png).

Requires Pillow (build-time only):  python tools/make_icon.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

S = 1024
ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"


def vertical_gradient(size: int, top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    image = Image.new("RGB", (1, size))
    pixels = image.load()
    for y in range(size):
        t = y / max(1, size - 1)
        pixels[0, y] = tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
    return image.resize((size, size))


def build_master() -> Image.Image:
    # Blue rounded-square background.
    gradient = vertical_gradient(S, (59, 130, 246), (29, 78, 216)).convert("RGBA")
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((56, 56, 968, 968), radius=210, fill=255)
    icon = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    icon.paste(gradient, (0, 0), mask)

    draw = ImageDraw.Draw(icon)
    # Soft top highlight along the rounded edge.
    draw.rounded_rectangle((76, 76, 948, 948), radius=192, outline=(147, 197, 253, 110), width=8)

    white = (255, 255, 255, 255)
    # Window outline with title bar.
    draw.rounded_rectangle((168, 206, 668, 648), radius=44, outline=white, width=52)
    draw.line((168, 330, 668, 330), fill=white, width=44)
    for dot_x in (232, 292):
        draw.ellipse((dot_x - 17, 262 - 17, dot_x + 17, 262 + 17), fill=white)

    # Diagonal resize shaft + arrow head pointing to the lower-right.
    draw.line((560, 560, 812, 812), fill=white, width=82)
    draw.ellipse((560 - 41, 560 - 41, 560 + 41, 560 + 41), fill=white)
    draw.polygon([(900, 900), (716, 900), (900, 716)], fill=white)

    return icon


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    master = build_master()
    png = master.resize((256, 256), Image.Resampling.LANCZOS)
    png.save(ASSETS / "quickresize.png")

    sizes = [16, 24, 32, 48, 64, 128, 256]
    frames = [master.resize((s, s), Image.Resampling.LANCZOS) for s in sizes]
    frames[-1].save(
        ASSETS / "quickresize.ico",
        format="ICO",
        sizes=[(s, s) for s in sizes],
        append_images=frames[:-1],
    )
    print(f"Wrote {ASSETS / 'quickresize.ico'} and {ASSETS / 'quickresize.png'}")


if __name__ == "__main__":
    main()
