# World Cup 2026 → Discord

A small Python service that posts FIFA World Cup 2026 updates to one Discord
channel through a single **incoming webhook** — post-only, no bot token, no
gateway, no slash commands.

It posts exactly **two messages a day**:

| Post | When |
|---|---|
| 📋 Daily schedule (matchups, kickoff in PT/ET, group, venue, US TV) | every day at 06:00 America/Los_Angeles |
| 🏁 Daily results (final scores, FT / AET / Pens with shootout score) | every day at 22:00 America/Los_Angeles |

Data comes from ESPN's public JSON API (no key needed) behind a swappable
`DataProvider` interface. All state is tracked in SQLite so restarts and
redeploys never double-post.

## Quick start

```bash
git clone <this repo> && cd fifa
python3 -m venv venv
./venv/bin/pip install -r requirements.txt

cp .env.example .env          # then paste your webhook URL into .env

# See what would be posted, without posting anything:
./venv/bin/python -m wcbot --dry-run post-schedule
./venv/bin/python -m wcbot --dry-run post-results

# Run the real service in the foreground:
./venv/bin/python -m wcbot run
```

Python 3.11+ required. `--dry-run` prints embeds to the console and uses an
in-memory state DB, so experimenting never affects the real channel or the
real dedup state.

### CLI

```
python -m wcbot run                       # long-running scheduler service (default)
python -m wcbot post-schedule             # post one day's schedule and exit
python -m wcbot post-schedule --date 20260613
python -m wcbot post-results              # post one day's results and exit
python -m wcbot post-results --date 20260613
       --dry-run                          # print instead of posting (any command)
       -v                                 # debug logging
```

## Creating the Discord webhook

1. In Discord, open the target channel → ⚙️ **Edit Channel** → **Integrations**.
2. **Webhooks** → **New Webhook**, give it a name/avatar, pick the channel.
3. **Copy Webhook URL** and put it in `.env`:

   ```
   DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/…
   ```

The `.env` file is gitignored — never commit it. If the URL ever leaks,
delete the webhook in Discord and create a new one.

## Configuration (.env)

`DISCORD_WEBHOOK_URL` is the only required value. Everything else has a
default — see [.env.example](.env.example) for the full annotated list:

- `DAILY_POST_TIME` (06:00) — morning schedule post time, America/Los_Angeles
- `RESULTS_POST_TIME` (22:00) — evening results post time, America/Los_Angeles
- `POST_REST_DAY` (true) — post a short schedule note on days without matches
- `STATE_DB_PATH`, `BROADCASTS_OVERRIDE_PATH`

Set `RESULTS_POST_TIME` late enough that the day's matches have finished; any
match still in progress when the results post fires is shown as **LIVE** with
its current score rather than a final result.

**Timezones:** everything is stored and compared in UTC; only rendering uses
America/Los_Angeles (and America/New_York for the ET column). The zone
database handles DST, so during the tournament the "6 am" post fires at
06:00 **PDT** (13:00 UTC) and in winter at 06:00 PST. There is a unit test
pinning this behavior.

## Deploying with systemd (Ubuntu)

```bash
# 1. Dedicated user + app directory
sudo useradd --system --create-home --home-dir /opt/wcbot wcbot
sudo rsync -a --exclude venv --exclude .env ./ /opt/wcbot/app-src/   # or git clone
sudo -u wcbot bash -c '
  cd /opt/wcbot &&
  cp -r app-src/wcbot app-src/requirements.txt . &&
  python3 -m venv venv &&
  ./venv/bin/pip install -r requirements.txt
'

# 2. Config
sudo -u wcbot cp app-src/.env.example /opt/wcbot/.env
sudo -u wcbot nano /opt/wcbot/.env        # paste the webhook URL
sudo chmod 600 /opt/wcbot/.env

# 3. Install + start the unit
sudo cp app-src/systemd/worldcup-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now worldcup-bot

# 4. Watch it
systemctl status worldcup-bot
journalctl -u worldcup-bot -f
```

The unit file ([systemd/worldcup-bot.service](systemd/worldcup-bot.service))
runs `python -m wcbot run` with `WorkingDirectory=/opt/wcbot`, so `.env`,
`state.db`, and `broadcasts_override.json` all live in `/opt/wcbot`. It
restarts on failure; on startup the service catches up on either daily post
if its scheduled time has already passed and it wasn't sent.

<details>
<summary>Optional: Docker instead of systemd</summary>

Docker is not required, but if you prefer it:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY wcbot ./wcbot
CMD ["python", "-m", "wcbot", "run"]
```

```bash
docker build -t wcbot .
docker run -d --restart unless-stopped --env-file .env \
  -v "$PWD/data:/app" --name wcbot wcbot
```
</details>

## Broadcast overrides

US English TV networks come from the ESPN scoreboard's `broadcasts` field
(FOX / FS1 / …). If ESPN leaves a match blank, the schedule shows **TBD** —
unless you add a manual entry to `broadcasts_override.json` (path
configurable via `BROADCASTS_OVERRIDE_PATH`):

```json
{
  "760416": "FOX",
  "760431": "FS1"
}
```

Keys are ESPN **event ids**. To find one, open
`https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/scoreboard?dates=20260612`
and copy the `id` of the event. Overrides win over ESPN data; no restart
needed for daily posts made after the edit (the file is read at startup, so
restart the service after editing: `sudo systemctl restart worldcup-bot`).

## How it works

```
wcbot/
├── models.py            # provider-agnostic dataclasses (Match, Goal, GroupTable…)
├── providers/
│   ├── base.py          # DataProvider interface + ProviderError
│   └── espn.py          # ESPN adapter: HTTP w/ cache+backoff, defensive parsers
├── embeds.py            # Discord embed builders (pure functions)
├── daily.py             # the two daily posts + missed-post catch-up
├── state.py             # SQLite idempotency (claim/release per post)
├── webhook.py           # webhook POST w/ rate-limit handling + dry-run renderer
├── app.py               # wiring + APScheduler jobs
└── __main__.py          # CLI
```

- **Scheduling** — APScheduler runs two cron jobs (06:00 PT schedule, 22:00 PT
  results), each paired with a 10-minute catch-up job that recovers a post
  missed during downtime.
- **Idempotency** — each of the two daily posts is recorded per PT date in
  SQLite (`claim` = atomic INSERT OR IGNORE; failed sends are released for
  retry). Restarts and redeploys never re-send; the catch-up only fires if the
  post is genuinely missing.
- **Etiquette toward the unofficial ESPN API** — identifying User-Agent,
  response caching, exponential backoff with jitter, stale-cache fallback, and
  fully defensive parsing (schema surprises degrade, never crash).
- **Swappable data source** — implement `DataProvider.get_matches /
  get_standings` and pass it in `app.build()`; no formatting code changes
  needed. (`get_standings` supplies the "Group A" labels on the schedule.)

## Tests

```bash
./venv/bin/pip install -r requirements-dev.txt
./venv/bin/python -m pytest tests/
```

Covers: state/dedup (incl. restart simulation), embed formatting (schedule
fields, results with FT/AET/Pens labels and live/not-started lines, broadcast
overrides), the schedule/results daily posters and their idempotency, ESPN
response parsing from fixtures, and the 06:00 America/Los_Angeles → 13:00 UTC
(PDT) trigger math.

## ESPN endpoint reference

| Need | Endpoint |
|---|---|
| Day schedule / final scores / broadcasts | `https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/scoreboard?dates=YYYYMMDD` |
| Group standings (for "Group A" labels) ⚠️ `/apis/v2/`, not `/apis/site/v2/` | `https://site.api.espn.com/apis/v2/sports/soccer/fifa.world/standings` |

These are unofficial, undocumented endpoints — be polite (this service is),
and expect occasional gaps in the data.
