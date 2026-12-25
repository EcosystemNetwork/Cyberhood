"""Turns tools/blender/ui_icons.py renders into the game's UI images.

    python3 tools/ui/pack_icons.py <raw_dir>

Icons get a thin dark outline (so they read on the violet HUD and on shop parchment alike) and
are saved as 128 px WebP in game/assets/icons/. Frames and rings keep their render size and get no
outline: CSS border-image slices them.
"""
import sys
from pathlib import Path

from PIL import Image, ImageFilter

RAW = Path(sys.argv[1])
OUT = Path(__file__).resolve().parents[2] / "game/assets/icons"
OUT.mkdir(parents=True, exist_ok=True)
SIZE, INK, WIDTH = 128, (34, 14, 48), 5  # outline width in render pixels (256 px)

total = 0
for f in sorted(RAW.glob("*.png")):
    im = Image.open(f).convert("RGBA")
    if not f.stem.startswith(("frame_", "ring_")):
        pad = WIDTH + 1
        big = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad))
        big.paste(im, (pad, pad))
        a = big.getchannel("A").filter(ImageFilter.MaxFilter(2 * WIDTH - 1)).filter(ImageFilter.GaussianBlur(1.6))
        line = Image.new("RGBA", big.size, INK + (0,))
        line.putalpha(a.point(lambda v: int(v * 0.92)))
        im = Image.alpha_composite(line, big).resize((SIZE, SIZE), Image.LANCZOS)
    dst = OUT / f"{f.stem}.webp"
    im.save(dst, "WEBP", quality=88, method=6)
    total += dst.stat().st_size
print(f"{len(list(OUT.glob('*.webp')))} images, {total / 1024:.0f} KB")
