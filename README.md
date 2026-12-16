<p align="center"><img src="icons/logo.png" width="96" alt="Marketing calendar logo: a crowing rooster"></p>

# Marketing calendar

See what’s queued across your apps and social accounts, what went live, and which posts need attention.
Open a day to preview a video and compare the exact copy, account, and result for each platform.

The calendar runs locally with Python 3 and its standard library. You or your agents record posts with
`add.py`. Publishing stays with the platform or automation you already use.

## Quick start

```sh
git clone https://github.com/apoorvdarshan/marketing-calendar.git
cd marketing-calendar
python3 server.py
```

Open http://localhost:6464. A new schedule starts empty. [Record a post](#record-a-post) or try the sample month below.

<details>
<summary>Explore a month of fictional posts on a separate port</summary>

From the repository root in a second terminal, run:

```sh
python3 -m venv examples/.demo/venv
examples/.demo/venv/bin/python -m pip install Pillow
examples/.demo/venv/bin/python examples/demo.py
MARKETING_CALENDAR_DATA=examples/.demo MARKETING_CALENDAR_ICONS=examples/.demo/icons \
  MARKETING_CALENDAR_PORT=6465 python3 server.py
```

Open http://localhost:6465. Filter by product, then open **History** or **Failed** to see what happened.
Only the demo generator needs Pillow. Rerunning it replaces the demo schedule in `examples/.demo/`.
Both servers share the local `media/` folder for previews.

</details>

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
- **Filters**: click an app or platform to show only it (click more to add them). The calendar jumps to the next matching
  post, says what it is showing, and remembers the pick.
- **Themes**: carbon black and light, following the system by default; the switch is remembered per browser.
- One month per page, with ‹ › (or the arrow keys) to move to any month.
- **Any window size**: a narrower day cell shows less (cover, then logos, then only app icons) instead of cutting things
  off, and on a phone the lists stack and nothing is wider than the screen.

## Record a post

From the repository root in another terminal, add a plan and then record a failed attempt:

```sh
python3 add.py '{"date":"2027-01-04","time":"21:00","product":"Verceltics","platform":"X",
  "title":"Did it ship?","text":"You pushed to main. Did it ship?","status":"automation"}'

python3 add.py '{"date":"2027-01-04","product":"Verceltics","platform":"X",
  "title":"Did it ship?","status":"failed","error":"HTTP 429 rate limited"}'
```

Refresh the page and open **Failed**. You’ll see one post with the original time and copy alongside the error.

- **Required:** `date` (`YYYY-MM-DD`) and `platform`. Times use `HH:MM` in India Standard Time (UTC+05:30).
  Without a time, the calendar uses 23:59 to decide when a post is due.
- **Updates:** Keep **product + platform + date + title** identical. Changing any of these creates a separate entry.
  Account and time are outside this key, so use distinct titles for same-day posts across accounts on one platform.
- **Partial changes:** Omitted fields stay intact. Send `null` to remove a field. After a successful retry, send
  `"status":"posted"` and the live `url`; the old error clears automatically.
- **Batch import:** Use `python3 add.py --file posts.jsonl` with one object per line, as in the
  [sample schedule](examples/schedule.sample.jsonl).

## Read the results

| Recorded status | What the calendar shows |
|---|---|
| `scheduled` (default) | The platform has it queued. At the due time it becomes **Sent, unconfirmed** in History. |
| `automation` | An agent is due to publish. After 30 minutes without a result, it becomes **Missed**. |
| `pending` | **Not queued yet**. It becomes **Missed** at the due time. |
| `posted` | **Posted** in History. Include the live `url` to open it from the status. |
| `failed` | **Failed** with the reported `error`. |

In **History**, use **Check links** to verify unconfirmed YouTube, DEV, and Mastodon posts, or **Copy check prompt**
to ask an agent. If you verify a sent or missed post yourself, choose **Mark as posted**.

For a failed or missed post, check the account before using **Copy retry prompt**. A post can go live without
the agent reporting back. The prompt asks an agent to publish immediately.

**Clear** hides entries without deleting them. **Restore** brings them back.

## Local data and settings

Set `MARKETING_CALENDAR_DATA` in **both** the writer and server terminals to use a custom data folder.
The default is `~/private-outreach/`:

- `schedule.jsonl`: one JSON object per post. See `examples/schedule.sample.jsonl`.
- `schedule-hidden.json`, `schedule-confirmed.json`: what you cleared or confirmed from the page.
- `marketing-submissions.tsv` (optional): tab-separated log lines whose third column starts with `SCHEDULED`; read best-effort.

Each write replaces the schedule atomically. On systems with `fcntl`, concurrent writers take turns using
`schedule.jsonl.lock`. On Windows, run one writer at a time.

**Media:** Pass local file paths in `video` and `cover`. The server serves previews only from the repository’s
Git-ignored `media/` folder. With FFmpeg installed, `add.py` can shrink videos and extract a missing cover.
Without it, the original files are copied, so large videos can use extra disk space.

**Server:** Set `MARKETING_CALENDAR_PORT` to change the port. To run at login on macOS, copy the
[LaunchAgent template](launchd/com.example.marketing-calendar.plist) to `~/Library/LaunchAgents/`, adjust
the script path and label, then run:

```sh
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.example.marketing-calendar.plist
```

## Icons

Set `MARKETING_CALENDAR_ICONS` to use your own product icon directory. By default,
`icons/<App name>.png` is shown for a product of that name; `icons/p-<slug>.svg` are the platform marks (from Simple
Icons, CC0, plus hand-drawn LinkedIn and Contra marks). The app icons here are my own apps'; replace them with yours.

## License

MIT. See [LICENSE](LICENSE).
