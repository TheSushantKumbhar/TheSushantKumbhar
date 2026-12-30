#!/usr/bin/env python3
import datetime
import json
import math
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONT_PATH = ASSETS / "fonts" / "PressStart2P-Regular.ttf"
DATA_PATH = ASSETS / "contributions.json"
OUT_PATH = ASSETS / "activity.gif"
API_URL = "https://github-contributions-api.jogruber.de/v4/TheSushantKumbhar?y=last"

W, H = 600, 150
SCALE = 2

WHITE = (255, 255, 255)
GRAY = (150, 150, 150)
DIM = (70, 70, 70)
LEVEL_COLORS = [(24, 24, 24), (82, 82, 82), (150, 150, 150), (205, 205, 205), (255, 255, 255)]

CELL = 8
CELL_GAP = 2


def fetch_contributions():
    try:
        req = urllib.request.Request(API_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
        if not data.get("contributions"):
            raise ValueError("empty contributions payload")
        DATA_PATH.write_text(json.dumps(data, separators=(",", ":")))
        return data
    except Exception as exc:
        if DATA_PATH.exists():
            print(f"warning: API fetch failed ({exc}); using cached {DATA_PATH.name}")
            return json.loads(DATA_PATH.read_text())
        raise


def compute_stats(contribs):
    counts = {c["date"]: c["count"] for c in contribs}
    total = sum(counts.values())

    last_day = datetime.date.fromisoformat(contribs[-1]["date"])
    if counts.get(last_day.isoformat(), 0) == 0:
        last_day -= datetime.timedelta(days=1)
    current = 0
    day = last_day
    while counts.get(day.isoformat(), 0) > 0:
        current += 1
        day -= datetime.timedelta(days=1)

    return {"total": total, "current": current}


def f(size):
    return ImageFont.truetype(str(FONT_PATH), size)


def center_at(draw, text, font, cx, y, fill):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    draw.text((cx - tw // 2 - bbox[0], y), text, font=font, fill=fill)


def build_grid(contribs):
    first = datetime.date.fromisoformat(contribs[0]["date"])
    offset = (first.weekday() + 1) % 7
    cells = [None] * offset + contribs
    grid = []
    for idx, c in enumerate(cells):
        grid.append((idx // 7, idx % 7, c))
    return grid


def render(data):
    contribs = data["contributions"]
    stats = compute_stats(contribs)
    grid = build_grid(contribs)
    last_cell = grid[-1]

    cols = max(col for col, _, _ in grid) + 1
    grid_w = cols * CELL + (cols - 1) * CELL_GAP
    grid_x = (W - grid_w) // 2
    grid_y = 34

    img = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(img)

    d.rectangle([6, 6, W - 7, H - 7], outline=WHITE, width=1)
    for cx, cy in [(6, 6), (W - 7, 6), (6, H - 7), (W - 7, H - 7)]:
        d.rectangle([cx - 1, cy - 1, cx + 2, cy + 2], fill=WHITE)

    center_at(d, "--[ CONTRIBUTION ACTIVITY ]--", f(8), W // 2, 14, WHITE)

    for col, day, contrib in grid:
        x = grid_x + col * (CELL + CELL_GAP)
        yy = grid_y + day * (CELL + CELL_GAP)
        level = 0 if contrib is None else max(0, min(4, contrib.get("level", 0)))
        d.rectangle([x, yy, x + CELL - 1, yy + CELL - 1], fill=LEVEL_COLORS[level])

    for x in range(40, W - 40, 8):
        d.rectangle([x, 110, x + 1, 110], fill=DIM)

    # stats line: TOTAL CONTRIBUTIONS + current STREAK
    segments = [
        ("TOTAL CONTRIBUTIONS: ", GRAY),
        (str(stats["total"]), WHITE),
        ("  //  ", DIM),
        ("STREAK: ", GRAY),
        (f"{stats['current']}d", WHITE),
    ]
    total_chars = sum(len(t) for t, _ in segments)
    x = (W - total_chars * 8) // 2
    stat_font = f(8)
    for text, color in segments:
        d.text((x, 122), text, font=stat_font, fill=color)
        x += len(text) * 8

    base = img

    frames = []
    pal = []
    for i in range(256):
        pal += [i, i, i]

    for idx in range(26):
        frame_img = base.copy()

        y = 8 + (idx * 5) % (H - 20)
        band = Image.new("RGB", (W, 2), (110, 110, 110))
        mask = Image.new("L", (W, 2), 60)
        frame_img.paste(band, (0, y), mask)

        fd = ImageDraw.Draw(frame_img)
        if (idx // 5) % 2 == 0:
            col, day, _ = last_cell
            x = grid_x + col * (CELL + CELL_GAP)
            yy = grid_y + day * (CELL + CELL_GAP)
            fd.rectangle([x - 1, yy - 1, x + CELL, yy + CELL], outline=WHITE, width=1)

        frame = frame_img.resize((W * SCALE, H * SCALE), Image.NEAREST).convert("L")
        p = Image.new("P", frame.size)
        p.putpalette(pal)
        p.putdata(list(frame.getdata()))
        frames.append(p)

    frames[0].save(
        OUT_PATH,
        save_all=True,
        append_images=frames[1:],
        duration=120,
        loop=0,
        optimize=True,
        disposal=2,
    )
    print(f"wrote {OUT_PATH} ({len(frames)} frames, stats={stats})")


if __name__ == "__main__":
    render(fetch_contributions())
