#!/usr/bin/env python3
import datetime
import json
import math
import os
import random
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONT_PATH = ASSETS / "fonts" / "PressStart2P-Regular.ttf"
DATA_PATH = ASSETS / "contributions.json"
OUT_PATH = ASSETS / "banner.gif"

GRAPHQL_URL = "https://api.github.com/graphql"
PUBLIC_API_URL = "https://github-contributions-api.jogruber.de/v4/TheSushantKumbhar?y=last"

GRAPHQL_QUERY = """
query {
  viewer {
    login
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
      restrictedContributionsCount
    }
  }
}
"""

W, H = 600, 280
SCALE = 2

WHITE = (255, 255, 255)
GRAY = (165, 165, 165)
DIM = (85, 85, 85)
LABEL_DIM = (145, 145, 145)
LEVEL_COLORS = [(24, 24, 24), (82, 82, 82), (150, 150, 150), (205, 205, 205), (255, 255, 255)]

CELL = 7
CELL_GAP = 2
GRID_Y = 126


def fetch_graphql(token):
    body = json.dumps({"query": GRAPHQL_QUERY}).encode()
    req = urllib.request.Request(
        GRAPHQL_URL,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "profile-banner-updater",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode())
    if payload.get("errors"):
        raise RuntimeError(f"GraphQL errors: {payload['errors']}")
    viewer = payload["data"]["viewer"]
    cal = viewer["contributionsCollection"]["contributionCalendar"]
    days = []
    for week in cal["weeks"]:
        for day in week["contributionDays"]:
            days.append({"date": day["date"], "count": day["contributionCount"]})
    days.sort(key=lambda d: d["date"])
    today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    days = [d for d in days if d["date"] <= today]
    return {
        "source": "github-graphql",
        "account": viewer["login"],
        "calendar_total": cal["totalContributions"],
        "restricted": viewer["contributionsCollection"]["restrictedContributionsCount"],
        "days": days,
    }


def fetch_public():
    req = urllib.request.Request(PUBLIC_API_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode())
    days = [{"date": c["date"], "count": c["count"]} for c in data["contributions"]]
    return {"source": "public-api", "account": "TheSushantKumbhar", "days": days}


def fetch_data():
    token = os.environ.get("GH_TOKEN") or os.environ.get("PROFILE_TOKEN") or ""
    if token:
        data = fetch_graphql(token)
    elif os.environ.get("GITHUB_ACTIONS"):
        raise RuntimeError("PROFILE_TOKEN secret is not configured or is empty")
    else:
        print("warning: no GH_TOKEN; using public contribution data")
        data = fetch_public()

    counts = {d["date"]: d["count"] for d in data["days"]}
    data["total"] = sum(counts.values())

    days = sorted(counts)
    day = datetime.date.fromisoformat(days[-1])
    if counts.get(day.isoformat(), 0) == 0:
        day -= datetime.timedelta(days=1)
    current = 0
    while counts.get(day.isoformat(), 0) > 0:
        current += 1
        day -= datetime.timedelta(days=1)
    data["current_streak"] = current

    DATA_PATH.write_text(json.dumps(data, separators=(",", ":")))
    return data


def f(size):
    return ImageFont.truetype(str(FONT_PATH), size)


def center_at(draw, text, font, cx, y, fill):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    draw.text((cx - tw // 2 - bbox[0], y), text, font=font, fill=fill)


def level_for(count, max_count):
    if count <= 0 or max_count <= 0:
        return 0
    if max_count == 1:
        return 1
    return min(4, 1 + int(3 * math.log(count) / math.log(max_count)))


def build_grid(days):
    first = datetime.date.fromisoformat(days[0]["date"])
    offset = (first.weekday() + 1) % 7
    cells = [None] * offset + days
    return [(idx // 7, idx % 7, c) for idx, c in enumerate(cells)]


def render(data):
    days = data["days"]
    total = data["total"]
    current = data["current_streak"]

    grid = build_grid(days)
    cols = max(col for col, _, _ in grid) + 1
    grid_w = cols * CELL + (cols - 1) * CELL_GAP
    grid_x = (W - grid_w) // 2
    max_count = max((d["count"] for d in days), default=0)
    last_cell = grid[-1]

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
    center_at(d, "--[ CONTRIBUTION ACTIVITY ]--", f(8), W // 2, 108, WHITE)

    for col, day, contrib in grid:
        x = grid_x + col * (CELL + CELL_GAP)
        yy = GRID_Y + day * (CELL + CELL_GAP)
        level = 0 if contrib is None else level_for(contrib["count"], max_count)
        d.rectangle([x, yy, x + CELL - 1, yy + CELL - 1], fill=LEVEL_COLORS[level])

    for x in range(40, W - 40, 8):
        d.rectangle([x, 218, x + 1, 218], fill=DIM)

    segments = [
        ("TOTAL CONTRIBUTIONS: ", LABEL_DIM),
        (str(total), WHITE),
        ("  //  ", DIM),
        ("STREAK: ", LABEL_DIM),
        (f"{current}d", WHITE),
    ]
    total_chars = sum(len(t) for t, _ in segments)
    sx = (W - total_chars * 8) // 2
    stat_font = f(8)
    for text, color in segments:
        d.text((sx, 198), text, font=stat_font, fill=color)
        sx += len(text) * 8

    center_at(d, "KOLHAPUR, IN  //  BUILDING IN PUBLIC", f(8), W // 2, 258, DIM)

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
        frame_img = img.copy()

        if idx % 24 in (0, 1):
            for _ in range(3):
                sy = random.randint(32, 66)
                sh = random.randint(3, 8)
                dx = random.choice([-10, -6, 6, 10])
                strip = frame_img.crop((6, sy, W - 6, sy + sh))
                frame_img.paste(strip, (6 + dx, sy))

        y = 8 + (idx * 5) % (H - 20)
        band = Image.new("RGB", (W, 2), (110, 110, 110))
        mask = Image.new("L", (W, 2), 60)
        frame_img.paste(band, (0, y), mask)

        fd = ImageDraw.Draw(frame_img)
        if (idx // 5) % 2 == 0:
            col, day, _ = last_cell
            x = grid_x + col * (CELL + CELL_GAP)
            yy = GRID_Y + day * (CELL + CELL_GAP)
            fd.rectangle([x - 1, yy - 1, x + CELL, yy + CELL], outline=WHITE, width=1)

        fd.text((CMD_X, CMD_Y), PROMPT, font=CMD_FONT, fill=GRAY)
        if typed:
            fd.text((CMD_X + len(PROMPT) * 8, CMD_Y), typed, font=CMD_FONT, fill=WHITE)
        if cursor_on:
            cx = CMD_X + (len(PROMPT) + len(typed)) * 8
            fd.rectangle([cx, CMD_Y - 1, cx + 6, CMD_Y + 8], fill=WHITE)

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
    print(
        f"wrote {OUT_PATH}: source={data.get('source')} total={total} "
        f"streak={current} calendar_total={data.get('calendar_total')} "
        f"restricted={data.get('restricted')} frames={len(frames)}"
    )


if __name__ == "__main__":
    error_path = ASSETS / "error.txt"
    try:
        render(fetch_data())
        error_path.unlink(missing_ok=True)
    except Exception:
        import traceback

        error_path.write_text(traceback.format_exc())
        raise
