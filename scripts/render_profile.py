"""Render the profile's animated header and real GitHub contribution calendar."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import urllib.request

from PIL import Image, ImageDraw, ImageFont


LOGIN = "MohammadJunedMalik"
WIDTH = 680
BG = (3, 9, 7)
PANEL = (3, 11, 8)
BORDER = (29, 77, 44)
GREEN = (70, 240, 132)
PALE = (220, 242, 225)
MUTED = (128, 166, 138)
FONT_PATHS = (
    "/usr/share/fonts/liberation/LiberationMono-Regular.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationMono-Regular.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
)
ART = (
    "#####  #   #  #   #  #####  #### ",
    "    #  #   #  ##  #  #      #   #",
    "    #  #   #  # # #  ####   #   #",
    "#   #  #   #  #  ##  #      #   #",
    " ###    ###   #   #  #####  #### ",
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


def overlaps(x: int, y: int, w: int, h: int, rects: tuple[tuple[int, int, int, int], ...]) -> bool:
    for rx1, ry1, rx2, ry2 in rects:
        if x + w > rx1 and x < rx2 and y + h > ry1 and y < ry2:
            return True
    return False


def rain(
    draw: ImageDraw.ImageDraw,
    frame: int,
    height: int,
    safe_rects: tuple[tuple[int, int, int, int], ...],
) -> None:
    small = font(13)
    for col in range(27):
        x = 24 + col * 24
        phase = (col * 37) % (height - 44)
        for j in range(9):
            y = 20 + (phase + j * 26 + frame * 10) % (height - 48)
            if overlaps(x, y, 9, 14, safe_rects):
                continue
            char = "01"[(col * 3 + j * 7) % 2]
            shade = 24 + ((col * 17 + j * 11) % 30)
            if j == (frame + col) % 9:
                shade = 74
            draw.text((x, y), char, font=small, fill=(13, shade, 28))


def hero_frame(frame: int) -> Image.Image:
    height = 260
    img = Image.new("RGB", (WIDTH, height), BG)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((17, 16, WIDTH - 17, height - 16), radius=9, fill=PANEL, outline=BORDER, width=1)
    safe = (
        (34, 24, 148, 54),
        (72, 62, 608, 200),
        (34, 206, 644, 242),
    )
    rain(d, frame, height, safe)

    d.text((40, 30), "$ whoami", font=font(17), fill=GREEN)
    face = font(21)
    active_row = frame % len(ART)
    for row, line in enumerate(ART):
        color = (122, 234, 154) if row == active_row else PALE
        d.text((130, 69 + row * 25), line, font=face, fill=color)
    d.line((40, 210, 640, 210), fill=(28, 69, 42), width=1)
    d.text((40, 219), "i'm juned. i run arch and make stuff.", font=font(15), fill=MUTED)
    d.rectangle((624, 221, 632, 236), fill=GREEN if frame % 2 else (20, 54, 31))
    return img


def contribution_frame(calendar: dict, frame: int) -> Image.Image:
    height = 252
    img = Image.new("RGB", (WIDTH, height), BG)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((17, 16, WIDTH - 17, height - 16), radius=9, fill=PANEL, outline=BORDER, width=1)

    total = calendar["totalContributions"]
    count_label = f"{total} this year"
    count_font = font(15)
    count_width = d.textlength(count_label, font=count_font)

    safe = (
        (34, 25, 224, 58),
        (int(640 - count_width - 12), 29, 646, 56),
        (34, 68, 644, 206),
        (34, 208, 386, 234),
    )
    rain(d, frame, height, safe)

    d.text((40, 31), "contributions", font=font(20), fill=PALE)
    d.text((640 - count_width, 35), count_label, font=count_font, fill=GREEN)

    weeks = calendar["weeks"][-30:]
    sweep_x = 47 + frame * 20
    if frame >= 2:
        d.line((sweep_x - 40, 74, sweep_x - 40, 200), fill=(12, 34, 21), width=1)
    if frame >= 1:
        d.line((sweep_x - 20, 74, sweep_x - 20, 200), fill=(22, 62, 36), width=1)
    d.line((sweep_x, 73, sweep_x, 201), fill=(52, 138, 78), width=1)

    for col, week in enumerate(weeks):
        for row, day in enumerate(week["contributionDays"]):
            value = day["contributionCount"]
            if value == 0:
                fill = (17, 37, 25)
            elif value == 1:
                fill = (37, 104, 60)
            elif value < 4:
                fill = (51, 161, 83)
            else:
                fill = (70, 217, 111)
            x = 40 + col * 20
            y = 78 + row * 18
            d.rounded_rectangle((x, y, x + 15, y + 13), radius=2, fill=fill)
            if col == frame and value:
                d.rounded_rectangle((x - 2, y - 2, x + 17, y + 15), radius=3, outline=GREEN, width=2)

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
    save_gif([hero_frame(i) for i in range(26)], args.output_dir / "matrix-hero.gif", 100)
    save_gif([contribution_frame(calendar, i) for i in range(30)], args.output_dir / "contributions.gif", 95)
    print(f"Rendered {calendar['totalContributions']} real contributions")


if __name__ == "__main__":
    main()
