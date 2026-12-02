"""Render the compact Matrix-themed tech stack panel from local SVG icons."""

from __future__ import annotations

import argparse
from io import BytesIO
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageFont


WIDTH = 680
BG = (3, 9, 7)
PANEL = (3, 11, 8)
BORDER = (29, 77, 44)
TEXT = (220, 242, 225)

FONT_PATHS = (
    "/usr/share/fonts/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)

STACK_ITEMS = (
    ("Arch Linux", "archlinux.svg"),
    ("Python", "python.svg"),
    ("C", "c.svg"),
    ("C++", "cplusplus.svg"),
    ("Java", "java.svg"),
    ("Go", "go.svg"),
    ("Rust", "rust.svg"),
    ("Ruby", "ruby.svg"),
    ("Elixir", "elixir.svg"),
    ("Godot", "godot.svg"),
    ("GDScript", "gdscript.svg"),
    ("TypeScript", "typescript.svg"),
    ("JavaScript", "javascript.svg"),
    ("Node.js", "nodejs.svg"),
    ("React", "react.svg"),
    ("Next.js", "nextjs.svg"),
    ("Svelte", "svelte.svg"),
    ("Vite", "vite.svg"),
    ("Tailwind CSS", "tailwindcss.svg"),
    ("HTML", "html5.svg"),
    ("CSS", "css3.svg"),
    ("PostgreSQL", "postgresql.svg"),
    ("SQLite", "sqlite.svg"),
    ("Redis", "redis.svg"),
    ("Docker", "docker.svg"),
    ("Git", "git.svg"),
    ("Bash", "bash.svg"),
    ("Qt", "qt.svg"),
    ("QML", "qml.svg"),
    ("Phoenix", "phoenix.svg"),
    ("Blender", "blender.svg"),
    ("Fusion 360", "fusion360.svg"),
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


def render_stack(icons_dir: Path, output_path: Path) -> None:
    cols = 4
    rows = (len(STACK_ITEMS) + cols - 1) // cols
    pad_x = 34
    pad_y = 32
    row_h = 44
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
    parser.add_argument("--output", type=Path, default=root / "assets" / "stack-matrix.png")
    args = parser.parse_args()
    render_stack(args.icons_dir, args.output)
    print(f"Rendered {len(STACK_ITEMS)} stack items to {args.output}")


if __name__ == "__main__":
    main()
