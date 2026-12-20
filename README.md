<p align="center"><img src="icons/logo.png" width="96" alt="Marketing calendar logo: a crowing rooster"></p>

# Marketing calendar

A small local page that shows every marketing post you (or your coding agents) have scheduled: which app, which platform,
when, the exact text, a video preview, and afterwards whether it actually went out.

It runs at http://localhost:6464, needs only Python 3 (no packages), and never posts anything itself.

![The month view in the carbon black theme](docs/calendar-dark.png)

| Light theme | History | Failed posts |
|---|---|---|
| ![Light theme](docs/calendar-light.png) | ![History tab](docs/history-dark.png) | ![Failed tab](docs/failed-dark.png) |

The screenshots use made-up apps and posts from `examples/demo.py`.

## What it shows

- **Calendar**: a month grid. Each post shows its cover thumbnail, the app's icon and the platform logos.
- **Day panel**: one card per video with a playable preview, and a row per platform with account, status, link and text.
  When a post has a link, its status shows an arrow (↗ Posted) and opens the post in one click, here and in the lists.
- **Upcoming / History / Failed** tabs.
- **Filters**: apps, platforms and their post counts reflect the displayed month or list tab. Click one or more to filter
  the posts. The calendar stays in that month and remembers your picks while they're available in the view.
- **Themes**: carbon black and light, following the system by default; the switch is remembered per browser.
- One month per page, with ‹ › (or the arrow keys) to move to any month.
- **Any window size**: a narrower day cell shows less (cover, then logos, then only app icons) instead of cutting things
  off, and on a phone the lists stack and nothing is wider than the screen.
- **Statuses**
  - *scheduled*: queued on the platform's own scheduler. *automation*: an agent automation will post it. *not queued yet*.
  - *posted*: confirmed live, by an agent, by you ("Mark as posted"), or by its link ("Check links for unconfirmed", which
    works for YouTube, DEV and Mastodon status links).
  - *sent · unconfirmed*: it was on a platform scheduler and its time has passed, but nobody has checked.
  - *failed*: an agent reported it. *missed*: it was waiting on an automation and 30 minutes after its time there was
    still no result, or it was never queued and its time passed.
- **Copy retry prompt** (failed or missed) and **Copy check prompt** (unconfirmed) give a ready prompt to paste to an agent.
- **Clear** hides items; nothing is deleted and **Restore** brings them back.

## Run it

```
python3 server.py            # then open http://localhost:6464
```

To keep it running on macOS, copy `launchd/com.example.marketing-calendar.plist` to `~/Library/LaunchAgents/`, fix the
path and label, and `launchctl bootstrap gui/$(id -u) <that file>`.

## Data

Everything lives outside this repository, in `~/private-outreach/` (or the folder in `$MARKETING_CALENDAR_DATA`):

- `schedule.jsonl`: one JSON object per post. See `examples/schedule.sample.jsonl`.
- `schedule-hidden.json`, `schedule-confirmed.json`: what you cleared or confirmed from the page.
- `marketing-submissions.tsv` (optional): tab-separated log lines whose third column starts with `SCHEDULED`; read best-effort.

Add or update a post (agents call this whenever they schedule, post or fail to post something):

```
python3 add.py '{"date":"2027-01-04","time":"21:00","product":"Verceltics","platform":"X","account":"@me",
  "title":"Did it ship?","text":"...","status":"automation","video":"~/Downloads/.../01.mp4","cover":"~/Downloads/.../01.jpg"}'
```

`date` (YYYY-MM-DD) and `platform` are required; times are IST. A post is matched by product + platform + date + title, so
sending it again updates it. An update needs only those four fields and what changed (say `status` and `url`): the rest
of the saved post is kept, and a field sent as `null` is removed. Status is one of `scheduled`, `automation`, `pending`,
`posted` (add `url`) or `failed` (add `error`). `add.py` copies a small preview of `video` and `cover` into `media/`
(ffmpeg is used when installed), which is the only place the server reads media from.

Runs of `add.py` take turns through a lock file (`schedule.jsonl.lock`, beside the data) and replace the file in one
step, so agents reporting at the same moment do not overwrite each other and the calendar is never half-written.

## Try it with demo data

```
pip install pillow
python3 examples/demo.py
MARKETING_CALENDAR_DATA=examples/.demo MARKETING_CALENDAR_ICONS=examples/.demo/icons \
  MARKETING_CALENDAR_PORT=6465 python3 server.py        # http://localhost:6465
```

`MARKETING_CALENDAR_DATA`, `MARKETING_CALENDAR_ICONS` and `MARKETING_CALENDAR_PORT` set the data folder, the folder
of app icons and the port.

## Icons

`icons/<App name>.png` is shown for a product of that name; `icons/p-<slug>.svg` are the platform marks (from Simple
Icons, CC0, plus hand-drawn LinkedIn and Contra marks). The app icons here are my own apps'; replace them with yours.

## License

MIT. See `LICENSE`.
