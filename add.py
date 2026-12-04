"""add.py '<json>' [...]  or  add.py --file posts.jsonl  [--replace-product "Name"]

Adds or updates planned posts in ~/private-outreach/schedule.jsonl (the calendar at http://localhost:6464 reads it).
A post is matched by product + platform + date + title, so running this again updates it instead of duplicating it.

Fields: date (YYYY-MM-DD, IST) and platform are required. Useful: time (HH:MM, IST), product, account, title, text,
status (scheduled | automation | pending | posted | failed), method, url, video, cover, notes.
"""
import hashlib
import json
import shutil
import subprocess as sp
import sys
from pathlib import Path

import os

PATH = Path(os.environ.get("MARKETING_CALENDAR_DATA", Path.home() / "private-outreach")).expanduser() / "schedule.jsonl"
MEDIA = Path(__file__).resolve().parent / "media"


def preview(item):
    """Small copies of the video and cover in media/, which is all the calendar's server can read."""
    MEDIA.mkdir(exist_ok=True)
    for field, suffix in (("video", ".mp4"), ("cover", ".jpg")):
        if not item.get(field):
            continue
        source = Path(str(item[field]).replace("~", str(Path.home()), 1))
        if not source.is_file():
            continue
        name = hashlib.sha1(f"{source}|{source.stat().st_mtime_ns}".encode()).hexdigest()[:16] + suffix
        target = MEDIA / name
        if not target.exists():
            if field == "video" and shutil.which("ffmpeg"):
                done = sp.run(["ffmpeg", "-v", "error", "-y", "-i", str(source), "-vf", "scale=-2:640", "-c:v", "libx264", "-crf", "30",
                               "-preset", "veryfast", "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", str(target)])
                if done.returncode:
                    shutil.copy(source, target)
            else:
                shutil.copy(source, target)
        item[field + "Preview"] = name
    if item.get("videoPreview") and not item.get("coverPreview") and shutil.which("ffmpeg"):   # no cover given: use a frame
        name = item["videoPreview"].replace(".mp4", ".jpg")
        if not (MEDIA / name).exists():
            sp.run(["ffmpeg", "-v", "error", "-y", "-ss", "1.2", "-i", str(MEDIA / item["videoPreview"]), "-frames:v", "1", "-q:v", "4", str(MEDIA / name)])
        if (MEDIA / name).exists():
            item["coverPreview"] = name


def key(i):
    return (i.get("product"), i.get("platform"), i.get("date"), i.get("title"))


def main():
    args = sys.argv[1:]
    replace = args[args.index("--replace-product") + 1] if "--replace-product" in args else None
    new = []
    if "--file" in args:
        new = [json.loads(l) for l in Path(args[args.index("--file") + 1]).read_text().splitlines() if l.strip()]
    else:
        new = [json.loads(a) for a in args if a.startswith("{")]
    for item in new:
        if not item.get("date") or not item.get("platform"):
            raise SystemExit(f"date and platform are required: {item}")
        preview(item)
    old = [json.loads(l) for l in PATH.read_text().splitlines() if l.strip() and not l.startswith("#")] if PATH.exists() else []
    if replace:
        old = [i for i in old if i.get("product") != replace]
    keys = {key(i) for i in new}
    merged = [i for i in old if key(i) not in keys] + new
    merged.sort(key=lambda i: (i["date"], i.get("time", ""), i.get("product") or "", i["platform"]))
    PATH.parent.mkdir(exist_ok=True)
    PATH.write_text("\n".join(json.dumps(i, ensure_ascii=False) for i in merged) + "\n")
    print(f"{len(new)} added or updated; {len(merged)} in the calendar")


if __name__ == "__main__":
    main()
