"""Marketing calendar: every scheduled or posted marketing item, by day, at http://localhost:6464

Data in ~/.marketing-calendar (see config.py), read on every page load (nothing is cached):
  schedule.jsonl             one JSON object per planned post (the format agents write, see README.md)

The page shows schedule.jsonl and nothing else, so a post removed there is gone. import_legacy.py copies older "SCHEDULED ..." lines
from marketing-submissions.tsv into it, once, by hand.

The page never posts or edits anything. "Clear" only hides items (ids kept in schedule-hidden.json); "Restore" brings them back.
"""
import datetime as dt
import hashlib
import json
import mimetypes
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

try:
    from . import add, config      # installed with pip or uv
except ImportError:
    import add                     # run from a checkout
    import config

DATA_DIR, SCHEDULE, MEDIA = config.DATA_DIR, config.SCHEDULE, config.MEDIA
PORT = int(os.environ.get("MARKETING_CALENDAR_PORT", "6464"))
LEGACY = DATA_DIR / "marketing-submissions.tsv"
HIDDEN = DATA_DIR / "schedule-hidden.json"         # ids cleared from the page; nothing is deleted
CONFIRMED = DATA_DIR / "schedule-confirmed.json"   # id -> {url, at, how}: posts confirmed as live from the page
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))   # what the older log lines are written in
GRACE = dt.timedelta(minutes=30)   # how long an automation gets to post and report back before its post counts as missed
ICONS = Path(__file__).resolve().parent / "icons"   # <App name>.png and p-<platform>.svg
APP_ICONS = Path(os.environ.get("MARKETING_CALENDAR_ICONS") or (DATA_DIR / "icons" if (DATA_DIR / "icons").is_dir() else ICONS)).expanduser()
MEDIA_TYPES = {".mp4", ".mov", ".jpg", ".jpeg", ".png", ".webp", ".gif"}
KEEP = "private, max-age=31536000, immutable"   # for addresses that change when the file does, so the browser asks once
SHRINKING = threading.Semaphore(2)   # small covers made at the same time


def structured():
    out = []
    if SCHEDULE.exists():
        for line in SCHEDULE.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                item = json.loads(line)
            except ValueError:
                continue
            if item.get("date") and item.get("platform"):
                out.append(item)
    return out


def legacy():
    """Older log lines: date logged, platform, 'SCHEDULED (...): title', url, notes."""
    out = []
    if not LEGACY.exists():
        return out
    words = [(str(word).lower(), name) for word, name in config.settings().get("legacy", [])]
    for line in LEGACY.read_text().splitlines():
        cells = line.split("\t")
        if len(cells) < 5 or not cells[2].startswith("SCHEDULED"):
            continue
        logged, platform, what, url, notes = cells[:5]
        blob = what + " " + notes
        when = None
        match = re.search(r"(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2})(?::\d{2})?(?:\.\d+)?Z", blob)
        if match:
            when = dt.datetime.fromisoformat(f"{match.group(1)}T{match.group(2)}:{match.group(3)}:00+00:00").astimezone(IST)
        else:
            day = re.search(r"(\d{4}-\d{2}-\d{2})", what.split("):")[0]) or re.search(r"(\d{4}-\d{2}-\d{2}) \d{2}:\d{2} IST", notes)
            clock = re.search(r"(\d{1,2}):(\d{2})\s*([ap]m) IST", blob, re.I) or re.search(r"\b(\d{2}):(\d{2})() IST", blob)
            date = day.group(1) if day else logged
            if clock:
                hour = int(clock.group(1)) % 12 + (12 if clock.group(3).lower() == "pm" else 0) if clock.group(3) else int(clock.group(1))
                when = dt.datetime.fromisoformat(f"{date}T{hour:02d}:{clock.group(2)}:00+05:30")
            else:
                when = dt.datetime.fromisoformat(f"{date}T00:00:00+05:30")
        title = what.split("): ", 1)[1] if "): " in what else what
        product = next((name for word, name in words if word in (notes + " " + title).lower()), "Other")
        out.append(dict(date=when.date().isoformat(), time=when.strftime("%H:%M") if when.hour or when.minute else "", product=product,
                        platform=platform.replace("YouTube Short", "YouTube").replace("Instagram Reel", "Instagram"), title=title, url=url, notes=notes,
                        status="scheduled", method="platform scheduler", source="log"))
    return out


def hidden():
    try:
        return set(json.loads(HIDDEN.read_text()))
    except (OSError, ValueError):
        return set()


def confirmed():
    try:
        return json.loads(CONFIRMED.read_text())
    except (OSError, ValueError):
        return {}


def looks_live(url):
    """True / False when the link itself can tell whether the post is public, None when it cannot."""
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen
    host = urlsplit(url).hostname or ""
    try:
        if host.endswith(("youtube.com", "youtu.be")):   # oEmbed answers only for public videos
            check = "https://www.youtube.com/oembed?format=json&url=" + quote(url, safe="")
        elif host.endswith("dev.to") and url.rstrip("/").count("/") >= 4:
            check = url
        elif re.search(r"/@[^/]+/\d+$", url.rstrip("/")):   # a Mastodon status page
            check = url
        else:
            return None
        with urlopen(Request(check, headers={"User-Agent": "Mozilla/5.0 marketing-calendar"}), timeout=12) as response:
            return response.status == 200
    except HTTPError as error:
        return False if error.code in (401, 403, 404) else None
    except OSError:
        return None


def post_id(i):
    return hashlib.sha1("|".join(str(i.get(k) or "") for k in ("product", "platform", "date", "title")).encode()).hexdigest()[:16]


def items(with_hidden=False):
    merged = structured()
    moment = config.now()
    today = moment.date().isoformat()
    cleared = hidden()
    sure = confirmed()
    now = moment.strftime("%Y-%m-%dT%H:%M")
    previews = on_disk()
    late = (moment - GRACE).strftime("%Y-%m-%dT%H:%M")   # an automation due by then has had its grace
    for i in merged:
        i.setdefault("time", "")
        i.setdefault("status", "scheduled")
        i["past"] = i["date"] < today
        i["id"] = post_id(i)
        i["hidden"] = i["id"] in cleared
        at = f"{i['date']}T{i['time'] or '23:59'}"
        waiting = i["status"] in ("automation", "pending")
        # what happened: posted and failed are reported by the agent; a queued post whose time has passed is only assumed sent;
        # one still waiting when its time has passed is missed, but an automation first gets GRACE to post and report back
        i["state"] = (i["status"] if i["status"] in ("posted", "failed") else
                      "missed" if waiting and at <= (late if i["status"] == "automation" else now) else
                      "upcoming" if waiting or at > now else "sent")
        if i["id"] in sure and i["state"] in ("sent", "missed"):
            i["state"], i["confirmed"] = "posted", sure[i["id"]]
            i["url"] = sure[i["id"]].get("url") or i.get("url")
        for key in ("video", "cover"):
            name = i.get(key + "Preview")
            if name in previews:
                i[key + "Url"] = "/media?p=" + quote(name)
    if not with_hidden:
        merged = [i for i in merged if not i["hidden"]]
    merged.sort(key=lambda i: (i["date"], i["time"], i.get("product") or "", i["platform"]))
    return merged


def on_disk():
    """The names in media/ the page may show, read in one go instead of one lookup per post."""
    try:
        with os.scandir(MEDIA) as found:
            return {f.name for f in found if os.path.splitext(f.name)[1].lower() in MEDIA_TYPES and f.is_file(follow_symlinks=False)}
    except OSError:
        return set()


def allowed(path):
    try:
        real = path.resolve()
    except OSError:
        return False
    return real.suffix.lower() in MEDIA_TYPES and real.is_file() and real.parent == MEDIA.resolve()


PAGE = (Path(__file__).resolve().parent / "page.html")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, body, kind, cache="no-store"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        try:
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):   # the page was closed or reloaded meanwhile
            pass

    def do_POST(self):
        """Clear items from the page, or bring cleared ones back. Only the page itself may call this."""
        origin = self.headers.get("Origin", "")
        if self.headers.get("Host") not in (f"localhost:{PORT}", f"127.0.0.1:{PORT}") or (origin and urlsplit(origin).netloc != self.headers.get("Host")):
            return self.send(403, b"forbidden", "text/plain")
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0")) or 0) or b"{}")
        except ValueError:
            return self.send(400, b"bad request", "text/plain")
        cleared = hidden()
        if self.path == "/clear":
            everything = items(with_hidden=True)
            scope = body.get("scope")
            ids = set(body.get("ids") or [])
            if scope in ("posted", "sent", "failed", "missed"):
                ids |= {i["id"] for i in everything if i["state"] == scope}
            elif scope == "history":
                ids |= {i["id"] for i in everything if i["state"] in ("posted", "sent")}
            cleared |= ids & {i["id"] for i in everything}
        elif self.path in ("/confirm", "/unconfirm", "/check"):
            everything = {i["id"]: i for i in items(with_hidden=True)}
            sure = confirmed()
            stamp = config.now().isoformat(timespec="minutes")
            if self.path == "/confirm" and body.get("id") in everything:
                sure[body["id"]] = {"url": (body.get("url") or "").strip() or None, "at": stamp, "how": "confirmed by hand"}
                result = {"confirmed": 1}
            elif self.path == "/unconfirm":
                sure.pop(body.get("id"), None)
                result = {"confirmed": 0}
            else:   # check every unconfirmed sent post whose link can answer for itself
                result = {"live": 0, "notLive": 0, "cannotTell": 0}
                for i in everything.values():
                    if i["state"] != "sent" or (body.get("id") and body["id"] != i["id"]):
                        continue
                    live = looks_live(i["url"]) if i.get("url") else None
                    result["live" if live else "cannotTell" if live is None else "notLive"] += 1
                    if live:
                        sure[i["id"]] = {"url": i["url"], "at": stamp, "how": "link checked"}
            CONFIRMED.write_text(json.dumps(sure, indent=1))
            return self.send(200, json.dumps(result).encode(), "application/json")
        elif self.path == "/restore":
            cleared = set()
        else:
            return self.send(404, b"not found", "text/plain")
        HIDDEN.write_text(json.dumps(sorted(cleared)))
        return self.send(200, json.dumps({"hidden": len(cleared)}).encode(), "application/json")

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/":
            apps = {p.stem: f"/icons/{quote(p.name)}?v={p.stat().st_mtime_ns}" for p in APP_ICONS.glob("*.png") if p.stem not in ("logo", "favicon")}
            marks = {p.stem[2:]: re.sub(r"\s+", " ", p.read_text()).replace('fill="#ffffff"', 'fill="currentColor"') for p in ICONS.glob("p-*.svg")}
            data = json.dumps(dict(items=items(), hidden=len(hidden()), apps=apps, marks=marks, today=config.now().date().isoformat(),
                                   zone=config.now().tzname(), built=config.now().strftime("%d %b %Y, %H:%M %Z")), ensure_ascii=False)
            page = PAGE.read_text().replace("/*DATA*/null", data.replace("</", "<\\/"))
            return self.send(200, page.encode(), "text/html; charset=utf-8")
        if url.path == "/data.json":
            return self.send(200, json.dumps(items(), ensure_ascii=False, indent=1).encode(), "application/json")
        if url.path in ("/favicon.png", "/favicon.ico", "/favicon.svg"):
            return self.send(200, (ICONS / "favicon.png").read_bytes(), "image/png")
        if url.path == "/logo.png":
            return self.send(200, (ICONS / "logo.png").read_bytes(), "image/png")
        if url.path.startswith("/icons/"):
            from urllib.parse import unquote
            path = APP_ICONS / Path(unquote(url.path)).name
            if path.suffix != ".png" or not path.is_file():
                return self.send(404, b"not found", "text/plain")
            return self.send(200, path.read_bytes(), "image/png", KEEP if url.query else "no-store")
        if url.path in ("/media", "/thumb"):
            query = parse_qs(url.query)
            path = MEDIA / Path(query.get("p", [""])[0]).name
            if not allowed(path):
                return self.send(404, b"not found", "text/plain")
            if url.path == "/thumb":
                height = query.get("h", [""])[0]
                if height not in map(str, add.SIZES):
                    return self.send(404, b"not found", "text/plain")
                with SHRINKING:
                    thumb = add.small(path.name, int(height))
                if thumb:
                    return self.send(200, thumb.read_bytes(), "image/jpeg", KEEP)
                # it could not be made: the full picture below, and the browser asks again next time
            size = path.stat().st_size
            start, end = 0, size - 1
            span = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
            if span and (span.group(1) or span.group(2)):
                start = int(span.group(1)) if span.group(1) else max(0, size - int(span.group(2)))
                end = min(size - 1, int(span.group(2))) if span.group(1) and span.group(2) else size - 1
            self.send_response(206 if span else 200)
            self.send_header("Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Cache-Control", KEEP if url.path == "/media" else "no-store")
            self.send_header("Content-Length", str(end - start + 1))
            if span:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            with path.open("rb") as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = f.read(min(1 << 16, left))
                    if not chunk:
                        break
                    try:
                        self.wfile.write(chunk)
                    except (BrokenPipeError, ConnectionResetError):
                        return
                    left -= len(chunk)
            return
        self.send(404, b"not found", "text/plain")


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Marketing calendar at http://localhost:{PORT} (data: {DATA_DIR})", flush=True)
    try:
        ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
