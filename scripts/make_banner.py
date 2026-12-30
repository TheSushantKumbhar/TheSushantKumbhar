#!/usr/bin/env python3
import datetime
import json
import math
import random
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONT_PATH = ASSETS / "fonts" / "PressStart2P-Regular.ttf"
DATA_PATH = ASSETS / "contributions.json"
OUT_PATH = ASSETS / "banner.gif"
API_URL = "https://github-contributions-api.jogruber.de/v4/TheSushantKumbhar?y=last"

W, H = 600, 280
SCALE = 2

WHITE = (255, 255, 255)
GRAY = (185, 185, 185)
DIM = (85, 85, 85)
LABEL_DIM = (120, 120, 120)
STAT_LABEL = (140, 140, 140)
LEVEL_COLORS = [(24, 24, 24), (82, 82, 82), (150, 150, 150), (205, 205, 205), (255, 255, 255)]

STACK = [
    ("LANGUAGES", "Python, JavaScript, SQL"),
    ("BACKEND", "FastAPI, Flask, REST APIs"),
    ("AI", "LangGraph, MCP, RAG, LLMs"),
    ("DATABASES", "PostgreSQL, Pinecone, Neon"),
    ("TOOLS", "Docker, Git, Linux, GitHub"),
]

LEFT_X = 22
ROW_Y = 134
ROW_H = 17
CELL = 3
CELL_GAP = 1
GRID_X = 356
GRID_Y = 134
STAT_COL1 = 356
STAT_COL2 = 468
STAT_Y = [174, 188, 202]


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
    active_days = sum(1 for v in counts.values() if v > 0)

    longest = run = 0
    for c in contribs:
        if c["count"] > 0:
            run += 1
            longest = max(longest, run)
        else:
            run = 0

    last_day = datetime.date.fromisoformat(contribs[-1]["date"])
    if counts.get(last_day.isoformat(), 0) == 0:
        last_day -= datetime.timedelta(days=1)
    current = 0
    day = last_day
    while counts.get(day.isoformat(), 0) > 0:
        current += 1
        day -= datetime.timedelta(days=1)

    peak = max(contribs, key=lambda c: c["count"])
    peak_date = datetime.date.fromisoformat(peak["date"])
    return {
        "total": total,
        "active": active_days,
        "current": current,
        "longest": longest,
        "peak": peak["count"],
        "peak_date": peak_date.strftime("%m/%d"),
    }


def f(size):
    return ImageFont.truetype(str(FONT_PATH), size)


def center_at(draw, text, font, cx, y, fill):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    draw.text((cx - tw // 2 - bbox[0], y), text, font=font, fill=fill)


def stat(draw, x, y, label, value):
    draw.text((x, y), label, font=f(8), fill=STAT_LABEL)
    draw.text((x + (len(label) + 1) * 8, y), str(value), font=f(8), fill=WHITE)


def make_base(stats):
    img = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(img)

    d.rectangle([6, 6, W - 7, H - 7], outline=WHITE, width=1)
    for cx, cy in [(6, 6), (W - 7, 6), (6, H - 7), (W - 7, H - 7)]:
        d.rectangle([cx - 1, cy - 1, cx + 2, cy + 2], fill=WHITE)

    center_at(d, "[ SYSTEM ONLINE ]", f(8), W // 2, 14, WHITE)
    center_at(d, "SUSHANT KUMBHAR", f(28), W // 2, 34, WHITE)
    center_at(d, "AI / GENAI DEVELOPER", f(10), W // 2, 74, GRAY)

    for x in range(40, W - 40, 8):
        d.rectangle([x, 96, x + 1, 96], fill=DIM)

    center_at(d, "--[ TECH STACK ]--", f(8), 170, 108, WHITE)
    center_at(d, "--[ CONTRIBUTIONS ]--", f(8), 461, 108, WHITE)

    for y in range(108, 216, 5):
        d.rectangle([334, y, 334, y + 1], fill=(42, 42, 42))

    for x in range(40, W - 40, 8):
        d.rectangle([x, 222, x + 1, 222], fill=DIM)

    center_at(d, "KOLHAPUR, IN  //  BUILDING IN PUBLIC", f(8), W // 2, 258, DIM)

    stat(d, STAT_COL1, STAT_Y[0], "TOTAL", stats["total"])
    stat(d, STAT_COL2, STAT_Y[0], "ACTIVE", stats["active"])
    stat(d, STAT_COL1, STAT_Y[1], "STREAK", f"{stats['current']}d")
    stat(d, STAT_COL2, STAT_Y[1], "BEST", f"{stats['longest']}d")
    stat(d, STAT_COL1, STAT_Y[2], "PEAK", stats["peak"])
    stat(d, STAT_COL2, STAT_Y[2], "ON", stats["peak_date"])
    return img


def build_grid(contribs):
    first = datetime.date.fromisoformat(contribs[0]["date"])
    offset = (first.weekday() + 1) % 7
    cells = [None] * offset + contribs
    cols = math.ceil(len(cells) / 7)
    grid = []
    for c in cells:
        idx = len(grid)
        grid.append((idx // 7, idx % 7, c))
    return grid, cols


def render(data):
    contribs = data["contributions"]
    stats = compute_stats(contribs)
    base = make_base(stats)
    grid, cols = build_grid(contribs)
    last_cell = grid[-1]

    PROMPT = "$ sushant@github:~$ "
    COMMANDS = ["whoami", "run genie", "build --agentic"]
    CMD_FONT = f(8)
    CMD_Y = 234
    CMD_X = (W - (len(PROMPT) + max(len(c) for c in COMMANDS) + 1) * 8) // 2

    states = []
    for cmd in COMMANDS:
        for i in range(len(cmd) + 1):
            states.append((cmd[:i], True))
        for j in range(11):
            states.append((cmd, j % 4 != 3))
        states.append(("", False))
        states.append(("", False))

    random.seed(7)
    frames = []
    pal = []
    for i in range(256):
        pal += [i, i, i]

    for idx, (typed, cursor_on) in enumerate(states):
        img = base.copy()

        if idx % 24 in (0, 1):
            for _ in range(3):
                sy = random.randint(32, 66)
                sh = random.randint(3, 8)
                dx = random.choice([-10, -6, 6, 10])
                strip = img.crop((6, sy, W - 6, sy + sh))
                img.paste(strip, (6 + dx, sy))

        y = 8 + (idx * 5) % (H - 20)
        band = Image.new("RGB", (W, 2), (110, 110, 110))
        mask = Image.new("L", (W, 2), 60)
        img.paste(band, (0, y), mask)

        d = ImageDraw.Draw(img)

        active = (idx // 5) % len(STACK)
        for i, (label, value) in enumerate(STACK):
            ry = ROW_Y + i * ROW_H
            is_active = i == active
            if is_active:
                d.rectangle([16, ry - 3, 324, ry + 10], fill=WHITE)
                lc = (0, 0, 0)
                vc = (0, 0, 0)
            else:
                lc = LABEL_DIM
                vc = GRAY
            d.text((LEFT_X, ry), f"{label:<9}: {value}", font=f(8), fill=vc if not is_active else lc)
            if not is_active:
                d.text((LEFT_X, ry), f"{label:<9}", font=f(8), fill=lc)

        for col, day, contrib in grid:
            if contrib is None:
                continue
            x = GRID_X + col * (CELL + CELL_GAP)
            yy = GRID_Y + day * (CELL + CELL_GAP)
            level = max(0, min(4, contrib.get("level", 0)))
            d.rectangle([x, yy, x + CELL - 1, yy + CELL - 1], fill=LEVEL_COLORS[level])

        if (idx // 4) % 2 == 0:
            col, day, _ = last_cell
            x = GRID_X + col * (CELL + CELL_GAP)
            yy = GRID_Y + day * (CELL + CELL_GAP)
            d.rectangle([x - 1, yy - 1, x + CELL, yy + CELL], outline=WHITE, width=1)

        d.text((CMD_X, CMD_Y), PROMPT, font=CMD_FONT, fill=GRAY)
        if typed:
            d.text((CMD_X + len(PROMPT) * 8, CMD_Y), typed, font=CMD_FONT, fill=WHITE)
        if cursor_on:
            cx = CMD_X + (len(PROMPT) + len(typed)) * 8
            d.rectangle([cx, CMD_Y - 1, cx + 6, CMD_Y + 8], fill=WHITE)

        frame = img.resize((W * SCALE, H * SCALE), Image.NEAREST).convert("L")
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
    print(f"wrote {OUT_PATH} ({len(frames)} frames, {cols} weeks, stats={stats})")


if __name__ == "__main__":
    render(fetch_contributions())
