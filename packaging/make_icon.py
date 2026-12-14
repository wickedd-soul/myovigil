"""Generate a multi-resolution Windows .ico badge matching SleepWatch's crescent + pulse icon."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw


def build_icon(out_path: Path) -> None:
    size = 512
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Rounded dark-navy tile (#0e1629) with subtle indigo border (#4f46e5)
    pad = 24
    draw.rounded_rectangle(
        [pad, pad, size - pad, size - pad],
        radius=110,
        fill=(14, 22, 41, 255),
        outline=(99, 102, 241, 160),
        width=12,
    )

    # Soft crescent moon (#818CF8) using mask subtraction
    moon_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    md = ImageDraw.Draw(moon_layer)
    md.ellipse([110, 100, 390, 380], fill=(129, 140, 248, 255))
    md.ellipse([195, 76, 445, 326], fill=(0, 0, 0, 0))
    img = Image.alpha_composite(img, moon_layer)

    # Crisp pulse waveform (#E0E7FF) across lower-center
    draw = ImageDraw.Draw(img)
    pts = [
        (96, 296),
        (164, 296),
        (200, 228),
        (248, 368),
        (288, 260),
        (320, 296),
        (416, 296),
    ]
    draw.line(pts, fill=(224, 231, 255, 255), width=26, joint="curve")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(
        out_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )


if __name__ == "__main__":
    target = Path(__file__).resolve().parent / "sleepwatch.ico"
    build_icon(target)
    print(f"Generated {target}")
