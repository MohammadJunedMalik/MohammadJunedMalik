"""Render the compact Venom-themed tech stack panel from local SVG icons."""

from __future__ import annotations

import argparse
from io import BytesIO
import math
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageFont


WIDTH = 680
BG = (5, 7, 10)
PANEL = (0, 0, 0)
BORDER = (43, 52, 66)
TEXT = (224, 232, 242)

FONT_PATHS = (
    "/usr/share/fonts/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)

STACK_ITEMS = (
    ("Arch Linux", "archlinux.svg"),
    ("Python", "python.svg"),
    ("JavaScript", "javascript.svg"),
    ("HTML", "html5.svg"),
    ("CSS", "css3.svg"),
    ("SQLite", "sqlite.svg"),
    ("TryHackMe", "tryhackme.svg"),
    ("Hack The Box", "hackthebox.svg"),
)


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in FONT_PATHS:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def rasterize_svg(svg_path: Path, size: int) -> Image.Image:
    scale_size = size * 2
    png_bytes = subprocess.check_output(
        ["rsvg-convert", "-w", str(scale_size), "-h", str(scale_size), str(svg_path)]
    )
    icon = Image.open(BytesIO(png_bytes)).convert("RGBA")
    return icon.resize((size, size), Image.Resampling.LANCZOS)


def draw_corner_tendrils(draw: ImageDraw.ImageDraw, height: int) -> None:
    """Add subtle obsidian-silver corner tendril accents inside the panel margins."""
    for strand in range(4):
        tl_pts = []
        br_pts = []
        for step in range(14):
            t = step / 13.0
            tl_pts.append((28 + t * (44 + strand * 12), 21 + strand * 2 + math.sin(t * 4.0 + strand) * 2.0))
            br_pts.append((WIDTH - 28 - t * (50 + strand * 14), height - 21 - strand * 2 + math.cos(t * 4.0 + strand) * 2.0))
        shade = 24 + strand * 7
        col = (shade, shade + 5, shade + 12)
        draw.line(tl_pts, fill=col, width=1)
        draw.line(br_pts, fill=col, width=1)


def render_stack(icons_dir: Path, output_path: Path) -> None:
    cols = 4
    rows = (len(STACK_ITEMS) + cols - 1) // cols
    pad_x = 34
    pad_y = 30
    row_h = 46
    icon_size = 26
    col_w = (WIDTH - pad_x * 2) // cols
    height = pad_y * 2 + rows * row_h

    img = Image.new("RGB", (WIDTH, height), BG)
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(
        (17, 16, WIDTH - 17, height - 16),
        radius=9,
        fill=PANEL,
        outline=BORDER,
        width=1,
    )
    draw_corner_tendrils(draw, height)

    label_font = load_font(15)
    for idx, (label, icon_file) in enumerate(STACK_ITEMS):
        row = idx // cols
        col = idx % cols
        x = pad_x + col * col_w
        y = pad_y + row * row_h

        icon = rasterize_svg(icons_dir / icon_file, icon_size)
        img.paste(icon, (x, y + (row_h - icon_size) // 2), icon)

        text_x = x + icon_size + 10
        text_y = y + (row_h - 15) // 2 - 1
        draw.text((text_x, text_y), label, font=label_font, fill=TEXT)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, optimize=True)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--icons-dir", type=Path, default=Path(__file__).resolve().parent / "icons")
    parser.add_argument("--output", type=Path, default=root / "assets" / "stack-venom.png")
    args = parser.parse_args()
    render_stack(args.icons_dir, args.output)
    print(f"Rendered {len(STACK_ITEMS)} stack items to {args.output}")


if __name__ == "__main__":
    main()
