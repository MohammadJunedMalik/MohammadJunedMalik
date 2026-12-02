"""Render the Venom-themed real GitHub contribution calendar."""

from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import urllib.request

from PIL import Image, ImageDraw, ImageFont


LOGIN = "MohammadJunedMalik"
WIDTH = 680
BG = (5, 7, 10)
PANEL = (0, 0, 0)
BORDER = (43, 52, 66)
CHROME = (232, 240, 250)
PALE = (224, 232, 242)
SILVER = (176, 192, 212)
MUTED = (118, 130, 148)
FONT_PATHS = (
    "/usr/share/fonts/liberation/LiberationMono-Regular.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationMono-Regular.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
)


def font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in FONT_PATHS:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def calendar_from_github() -> dict:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("Set GITHUB_TOKEN or pass --calendar-json")
    query = """query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks { contributionDays { date contributionCount } }
          }
        }
      }
    }"""
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": LOGIN}}).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "juned-profile-renderer",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.load(response)
    if data.get("errors"):
        raise RuntimeError(f"GitHub GraphQL error: {data['errors']}")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def draw_symbiote_veins(draw: ImageDraw.ImageDraw, frame: int, total_frames: int, height: int) -> None:
    """Draw subtle flowing symbiote tendril veins in empty margins without touching text."""
    phase = (frame / total_frames) * 2.0 * math.pi
    for strand in range(5):
        pts_top = []
        pts_bot = []
        for step in range(18):
            t = step / 17.0
            # Top middle-right gap (between 'contributions' and '31 this year')
            x_top = 490 - t * (130 + strand * 22)
            y_top = 24 + strand * 3 + math.sin(t * 4.5 + phase + strand * 0.9) * (2.0 + t * 3.0)
            pts_top.append((x_top, y_top))

            # Bottom-right empty area (well clear of bottom-left caption)
            x_bot = WIDTH - 28 - t * (165 + strand * 26)
            y_bot = height - 24 - strand * 3 + math.cos(t * 4.2 - phase + strand * 1.1) * (2.2 + t * 3.2)
            pts_bot.append((x_bot, y_bot))

        shade = 24 + (strand % 3) * 10
        col = (shade, shade + 5, shade + 12)
        draw.line(pts_top, fill=col, width=1)
        draw.line(pts_bot, fill=col, width=1)


def contribution_frame(calendar: dict, frame: int, total_frames: int) -> Image.Image:
    height = 252
    img = Image.new("RGB", (WIDTH, height), BG)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((17, 16, WIDTH - 17, height - 16), radius=9, fill=PANEL, outline=BORDER, width=1)

    draw_symbiote_veins(d, frame, total_frames, height)

    total = calendar["totalContributions"]
    count_label = f"{total} this year"
    count_font = font(15)
    count_width = d.textlength(count_label, font=count_font)

    d.text((40, 31), "contributions", font=font(20), fill=PALE)
    d.text((640 - count_width, 35), count_label, font=count_font, fill=SILVER)

    weeks = calendar["weeks"][-30:]
    sweep_x = 47 + frame * 20
    if frame >= 2:
        d.line((sweep_x - 40, 74, sweep_x - 40, 200), fill=(24, 30, 38), width=1)
    if frame >= 1:
        d.line((sweep_x - 20, 74, sweep_x - 20, 200), fill=(54, 66, 82), width=1)
    d.line((sweep_x, 73, sweep_x, 201), fill=(138, 158, 184), width=1)

    for col, week in enumerate(weeks):
        for row, day in enumerate(week["contributionDays"]):
            value = day["contributionCount"]
            if value == 0:
                fill = (16, 20, 26)
            elif value == 1:
                fill = (54, 66, 84)
            elif value < 4:
                fill = (122, 142, 168)
            else:
                fill = (214, 228, 245)
            x = 40 + col * 20
            y = 78 + row * 18
            d.rounded_rectangle((x, y, x + 15, y + 13), radius=2, fill=fill)
            if col == frame and value:
                d.rounded_rectangle((x - 2, y - 2, x + 17, y + 15), radius=3, outline=CHROME, width=2)

    d.text((40, 215), "the past 30 weeks of public work", font=font(14), fill=MUTED)
    return img


def save_gif(frames: list[Image.Image], path: Path, duration: int) -> None:
    converted = [im.quantize(colors=64, method=Image.Quantize.FASTOCTREE) for im in frames]
    converted[0].save(
        path, save_all=True, append_images=converted[1:], duration=duration,
        loop=0, optimize=True, disposal=2,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--calendar-json", type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parents[1] / "assets")
    args = parser.parse_args()
    calendar = json.loads(args.calendar_json.read_text()) if args.calendar_json else calendar_from_github()
    if "data" in calendar:
        calendar = calendar["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    total_frames = 30
    save_gif(
        [contribution_frame(calendar, i, total_frames) for i in range(total_frames)],
        args.output_dir / "contributions-venom.gif",
        95,
    )
    print(f"Rendered {calendar['totalContributions']} real contributions")


if __name__ == "__main__":
    main()
