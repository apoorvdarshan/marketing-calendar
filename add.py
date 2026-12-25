"""add.py '<json>' [...]  or  add.py --file posts.jsonl  [--replace-product "Name"]

Adds or updates planned posts in schedule.jsonl (the calendar at http://localhost:6464 reads it).
A post is matched by product + platform + date + title, so running this again updates it instead of duplicating it.
An update needs only those four fields and what changed: the rest of the saved post is kept. A field sent as null is removed.
Runs take turns (a lock file beside the data), so agents reporting at the same moment do not overwrite each other.

Fields: date (YYYY-MM-DD) and platform are required. Useful: time (HH:MM, your time), product, account, title, text,
status (scheduled | automation | pending | posted | failed), method, url, video, cover, notes.
"""
import contextlib
import hashlib
import json
import os
import shutil
import subprocess as sp
import sys
import tempfile
from pathlib import Path

try:
    import fcntl
except ImportError:   # Windows has no flock: runs do not take turns there, but every write is still all or nothing
    fcntl = None

try:
    from . import config      # installed with pip or uv
except ImportError:
    import config             # run from a checkout

PATH, MEDIA = config.SCHEDULE, config.MEDIA
SIZES = (96, 480)   # heights of the small covers: in the month and the lists, and in the day panel


def tool(name):
    """Where ffmpeg or sips is. A background service on macOS starts without Homebrew's folder in its PATH."""
    return shutil.which(name) or shutil.which(name, path="/opt/homebrew/bin:/usr/local/bin:/usr/bin")


def small(name, height):
    """A small copy of a cover, made once in media/thumbs, so the page does not open full-size pictures; None when it cannot be made."""
    target = MEDIA / "thumbs" / f"{Path(name).stem}-{height}.jpg"
    if target.is_file():
        return target
    source, part = MEDIA / name, None
    try:
        target.parent.mkdir(exist_ok=True)
        handle, part = tempfile.mkstemp(suffix=".jpg", dir=target.parent)
        os.close(handle)
        for command in (["ffmpeg", "-v", "error", "-y", "-i", str(source), "-vf", f"scale=-2:'min({height},ih)'", "-frames:v", "1", "-q:v", "3", part],
                        ["sips", "-s", "format", "jpeg", "--resampleHeight", str(height), str(source), "--out", part]):
            program = tool(command[0])
            if program and not sp.run([program, *command[1:]], stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL, timeout=30).returncode \
                    and os.path.getsize(part):
                os.replace(part, target)
                return target
    except (OSError, sp.SubprocessError):
        pass
    finally:
        if part and os.path.exists(part):
            os.unlink(part)
    return None


def preview(item):
    """Small copies of the video and cover in media/, which is all the calendar's server can read."""
    MEDIA.mkdir(parents=True, exist_ok=True)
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
    if item.get("coverPreview"):
        for height in SIZES:
            small(item["coverPreview"], height)


def key(i):
    return (i.get("product"), i.get("platform"), i.get("date"), i.get("title"))


def merge(saved, new):
    """The saved post with the new fields on top, so an update that carries only what changed keeps the rest."""
    item = {**saved, **new}
    if "error" not in new and item.get("status") != "failed":   # an old error does not outlive a retry that worked
        item.pop("error", None)
    return {k: v for k, v in item.items() if v is not None}


@contextlib.contextmanager
def locked():
    """Hold the calendar for one read, change and write, so runs at the same moment take turns."""
    PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(f"{PATH}.lock", "w") as lock:
        if fcntl:
            fcntl.flock(lock, fcntl.LOCK_EX)   # let go when the file closes, even if this run dies
        yield


def save(posts):
    """Written beside the calendar and moved into place, so the calendar is never empty or half-written, even for a moment."""
    part = PATH.with_name(f"{PATH.name}.{os.getpid()}.tmp")
    try:
        with part.open("w") as f:
            f.write("\n".join(json.dumps(i, ensure_ascii=False) for i in posts) + "\n")
            f.flush()
            os.fsync(f.fileno())
        if PATH.exists():
            shutil.copymode(PATH, part)
        os.replace(part, PATH)
    finally:
        part.unlink(missing_ok=True)


def main(args=None):
    args = sys.argv[1:] if args is None else args
    if not args or args[0] in ("-h", "--help"):
        print(__doc__.strip())
        return
    replace = args[args.index("--replace-product") + 1] if "--replace-product" in args else None
    new = []
    if "--file" in args:
        new = [json.loads(l) for l in Path(args[args.index("--file") + 1]).read_text().splitlines() if l.strip()]
    else:
        new = [json.loads(a) for a in args if a.startswith("{")]
    for item in new:
        if not item.get("date") or not item.get("platform"):
            raise SystemExit(f"date and platform are required: {item}")
        preview(item)   # before the lock: making a video preview can take a while
    with locked():
        old = [json.loads(l) for l in PATH.read_text().splitlines() if l.strip() and not l.startswith("#")] if PATH.exists() else []
        if replace:
            old = [i for i in old if i.get("product") != replace]
        saved = {key(i): i for i in old}
        fresh = {}
        for item in new:   # the same post twice in one run: the later fields go on top of the earlier ones
            fresh[key(item)] = merge(fresh.get(key(item)) or saved.get(key(item), {}), item)
        merged = [i for i in old if key(i) not in fresh] + list(fresh.values())
        merged.sort(key=lambda i: (i["date"], i.get("time") or "", i.get("product") or "", i["platform"]))
        save(merged)
    print(f"{len(new)} added or updated; {len(merged)} in the calendar")


if __name__ == "__main__":
    main()
