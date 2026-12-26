"""Generate multi-resolution Windows .ico and macOS .iconset badges for MyoVigil."""

from __future__ import annotations

import argparse
from pathlib import Path
from PIL import Image, ImageDraw


def render_icon_image(size: int = 1024) -> Image.Image:
    """Render MyoVigil's dark-navy tile, crescent moon, and pulse waveform."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    scale = size / 512.0

    # Rounded dark-navy tile (#0e1629) with subtle indigo border (#4f46e5)
    pad = round(24 * scale)
    draw.rounded_rectangle(
        [pad, pad, size - pad, size - pad],
        radius=round(110 * scale),
        fill=(14, 22, 41, 255),
        outline=(99, 102, 241, 160),
        width=max(2, round(12 * scale)),
    )

    # Soft crescent moon (#818CF8) using mask subtraction
    moon_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    md = ImageDraw.Draw(moon_layer)
    md.ellipse(
        [round(110 * scale), round(100 * scale), round(390 * scale), round(380 * scale)],
        fill=(129, 140, 248, 255),
    )
    md.ellipse(
        [round(195 * scale), round(76 * scale), round(445 * scale), round(326 * scale)],
        fill=(0, 0, 0, 0),
    )
    img = Image.alpha_composite(img, moon_layer)

    # Crisp pulse waveform (#E0E7FF) across lower-center
    draw = ImageDraw.Draw(img)
    pts = [
        (round(96 * scale), round(296 * scale)),
        (round(164 * scale), round(296 * scale)),
        (round(200 * scale), round(228 * scale)),
        (round(248 * scale), round(368 * scale)),
        (round(288 * scale), round(260 * scale)),
        (round(320 * scale), round(296 * scale)),
        (round(416 * scale), round(296 * scale)),
    ]
    draw.line(pts, fill=(224, 231, 255, 255), width=max(4, round(26 * scale)), joint="curve")
    return img


def build_ico(out_path: Path) -> None:
    img = render_icon_image(512)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(
        out_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )


def build_macos_iconset(iconset_dir: Path) -> None:
    """Create a standard Apple .iconset folder ready for `iconutil -c icns`."""
    iconset_dir.mkdir(parents=True, exist_ok=True)
    base = render_icon_image(1024)
    specs = [
        ("icon_16x16.png", 16),
        ("icon_16x16@2x.png", 32),
        ("icon_32x32.png", 32),
        ("icon_32x32@2x.png", 64),
        ("icon_128x128.png", 128),
        ("icon_128x128@2x.png", 256),
        ("icon_256x256.png", 256),
        ("icon_256x256@2x.png", 512),
        ("icon_512x512.png", 512),
        ("icon_512x512@2x.png", 1024),
    ]
    for filename, px in specs:
        resized = base.resize((px, px), Image.Resampling.LANCZOS)
        resized.save(iconset_dir / filename, format="PNG")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate MyoVigil app icons.")
    parser.add_argument(
        "--macos-iconset",
        type=Path,
        default=None,
        help="Optional directory path to write a macOS .iconset PNG set.",
    )
    args = parser.parse_args()

    ico_target = Path(__file__).resolve().parent / "myovigil.ico"
    build_ico(ico_target)
    print(f"Generated {ico_target}")

    if args.macos_iconset is not None:
        build_macos_iconset(args.macos_iconset)
        print(f"Generated macOS iconset at {args.macos_iconset}")
