"""demo.py: a made-up month of posts for three fictional apps, to try the calendar or take screenshots.

    python3 examples/demo.py                 # writes examples/.demo/ (data, icons) and previews in media/
    MARKETING_CALENDAR_DATA=examples/.demo MARKETING_CALENDAR_ICONS=examples/.demo/icons \\
      MARKETING_CALENDAR_PORT=6465 python3 server.py      # then open http://localhost:6465

Needs Pillow for the placeholder covers and icons. Nothing here is real.
"""
import datetime as dt
import json
import os
import subprocess as sp
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "examples/.demo"
(DEMO / "icons").mkdir(parents=True, exist_ok=True)
(DEMO / "covers").mkdir(exist_ok=True)
APPS = {"Orbit Notes": ("#5B6CFF", "#9B7BFF", "@orbitnotes"), "Pixel Garden": ("#1FA971", "#B6E36B", "@pixelgarden"),
        "Tidepool": ("#FF7A59", "#FFC857", "@tidepoolapp")}
IDEAS = {"Orbit Notes": ["Capture a thought in one tap", "Your notes, linked like a map", "Search that reads handwriting", "Dark mode, finally", "Share a notebook"],
         "Pixel Garden": ["Grow a garden by focusing", "25 minutes, one flower", "Meet the new cactus", "Your week in blooms", "Widgets are here"],
         "Tidepool": ["Split the bill in seconds", "Who owes whom, at a glance", "Scan a receipt", "Trips mode", "Settle up without the awkward text"]}


def font(size):
    for name in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Helvetica.ttc"):
        if os.path.exists(name):
            return ImageFont.truetype(name, size)
    return ImageFont.load_default()


def gradient(size, a, b):
    w, h = size
    image = Image.new("RGB", size)
    A, B = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (a, b)]
    for y in range(h):
        k = y / (h - 1)
        ImageDraw.Draw(image).line((0, y, w, y), fill=tuple(round(A[i] + (B[i] - A[i]) * k) for i in range(3)))
    return image


for app, (a, b, _) in APPS.items():
    icon = gradient((192, 192), a, b)
    ImageDraw.Draw(icon).text((96, 96), app[0], font=font(120), fill="#FFFFFF", anchor="mm")
    icon.save(DEMO / "icons" / f"{app}.png")

today = dt.date.today()
first = today.replace(day=1)
rows, n = [], 0
for offset in range(-6, 26):
    day = today + dt.timedelta(days=offset)
    for index, (app, (a, b, handle)) in enumerate(APPS.items()):
        if (day.toordinal() + index) % 3 == 0 or (app == "Tidepool" and day.weekday() > 4):
            continue
        idea = IDEAS[app][n % 5]
        n += 1
        cover = DEMO / "covers" / f"{app.replace(' ', '-').lower()}-{n % 5}.jpg"
        if not cover.exists():
            image = gradient((540, 960), a, b)
            d = ImageDraw.Draw(image)
            words, lines, line = idea.split(), [], ""
            for word in words:
                if d.textlength((line + " " + word).strip(), font=font(58)) > 460:
                    lines.append(line)
                    line = word
                else:
                    line = (line + " " + word).strip()
            lines.append(line)
            for i, text in enumerate(lines):
                d.text((270, 400 + i * 70), text, font=font(58), fill="#FFFFFF", anchor="mm")
            d.text((270, 880), app, font=font(30), fill="#FFFFFF", anchor="mm")
            image.save(cover, quality=88)
        time = ("18:00", "20:00", "21:30")[index]
        platforms = [("YouTube", "scheduled", "YouTube publishAt"), ("Mastodon", "scheduled", "Mastodon scheduled_at"), ("X", "automation", "agent automation (API)"),
                     ("LinkedIn", "automation", "agent automation (website)"), ("Bluesky", "automation", "agent automation (API)")][: 3 + (n % 3)]
        for platform, status, method in platforms:
            row = dict(date=day.isoformat(), time=time, product=app, platform=platform, account=handle, title=idea, status=status, method=method,
                       cover=str(cover), text=f"{idea}.\n\n{app} is a made-up app for this demo, so this is placeholder copy.\n\nhttps://example.com #{app.replace(' ', '')}")
            if offset < 0:   # the past: mostly posted, a couple of problems
                if (n + len(platform)) % 11 == 0:
                    row.update(status="failed", error="HTTP 429 rate limited, gave up after 3 tries")
                elif status == "automation" or (n + len(platform)) % 4:
                    row.update(status="posted", url=f"https://example.com/{platform.lower()}/{n}")
            rows.append(row)
path = DEMO / "demo.jsonl"
path.write_text("\n".join(json.dumps(r) for r in rows))
(DEMO / "schedule.jsonl").unlink(missing_ok=True)
print(sp.check_output([sys.executable, str(ROOT / "add.py"), "--file", str(path)], text=True, env={**os.environ, "MARKETING_CALENDAR_DATA": str(DEMO)}).strip())
