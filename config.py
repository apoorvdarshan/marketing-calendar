"""Where the calendar keeps its data, and the optional settings in calendar.json beside it.

  ~/.marketing-calendar/calendar.json
    {"timezone": "Europe/Berlin",                 your computer's time zone when left out
     "legacy": [["my app", "My App"]]}            words in an old log line, and the app they mean
"""
import datetime as dt
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent

DATA_DIR = Path(os.environ.get("MARKETING_CALENDAR_DATA") or Path.home() / ".marketing-calendar").expanduser()
SCHEDULE = DATA_DIR / "schedule.jsonl"
MEDIA = HERE / "media" if (HERE / "media").is_dir() else DATA_DIR / "media"   # previews copied here by add.py


def settings():
    try:
        found = json.loads((DATA_DIR / "calendar.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def now():
    """The time where you are, or in the time zone set in calendar.json."""
    name = settings().get("timezone")
    if name:
        from zoneinfo import ZoneInfo
        try:
            return dt.datetime.now(ZoneInfo(name))
        except (KeyError, ValueError, OSError):
            pass
    return dt.datetime.now().astimezone()
