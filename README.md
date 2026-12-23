# uptime-pulse

A tiny, dependency-free HTTP uptime monitor: check your sites, keep the
history in SQLite, generate a status dashboard, and optionally get a
Telegram alert when something goes down.

## Why

Hosted uptime services are great until you want to monitor a local dev
server, a school project, or a small VPS without signing up for anything.
uptime-pulse is one Python package, standard library only — clone it, run
it from cron, and you own your history in a single SQLite file.

## Features

- **HTTP checks** with latency measurement; any 2xx/3xx counts as UP, or
  pin exact expected status codes per target (useful for health endpoints
  that legitimately answer 404/401).
- **SQLite history** — every check is stored; per-target uptime % and
  average latency are computed from it.
- **Status dashboard** — one self-contained `dashboard.html` (inline CSS,
  no external assets) you can open locally or drop on any static host.
- **Optional Telegram alerts** on UP/DOWN *changes* only (no spam during a
  long outage), configured purely through environment variables and
  disabled by default.
- **Cron-friendly** — `check` exits `0` when everything is UP, `1` when a
  target is DOWN, `2` on usage/config errors.
- **Zero dependencies** — Python 3.10+ standard library only.

## Quickstart

```bash
git clone https://github.com/MHETOS/uptime-pulse.git
cd uptime-pulse

# Check one URL (creates uptime.db on first run)
python3 -m uptime_pulse check https://example.com

# Check several targets from a config file
cp targets.example.json targets.json   # edit the URLs
python3 -m uptime_pulse check --config targets.json

# Generate the dashboard and look at recent history
python3 -m uptime_pulse dashboard --out dashboard.html
python3 -m uptime_pulse history --limit 20
```

No install step, no `pip install`. On Windows, use `python` instead of
`python3` if that is how Python is registered on your machine.

### Example output

```text
$ python3 -m uptime_pulse check http://127.0.0.1:8765/
[UP  ] http://127.0.0.1:8765/  http://127.0.0.1:8765/  status=200  32 ms

$ python3 -m uptime_pulse dashboard --out dashboard.html
dashboard written to dashboard.html

$ python3 -m uptime_pulse history
2026-12-23T02:11:43+00:00  [UP  ]  http://127.0.0.1:8765/  status=200
```

A DOWN target looks like:

```text
[DOWN] My site  https://example.com  status=404  1 ms  (HTTP 404)
```

### Config file

```json
{
  "targets": [
    { "name": "Example site", "url": "https://example.com" },
    { "name": "Local dev server", "url": "http://127.0.0.1:8000/", "expected_status": [200] }
  ]
}
```

### Run it on a schedule

```cron
# every 5 minutes: check, alert on changes, refresh the dashboard
*/5 * * * * cd /path/to/uptime-pulse && python3 -m uptime_pulse check --config targets.json --alert && python3 -m uptime_pulse dashboard --out dashboard.html
```

### Telegram alerts (optional)

Alerts are **off by default**. To enable them, create a bot with
[@BotFather](https://t.me/BotFather), then set two environment variables —
never put the token in code or in a file committed to git:

```bash
export UPTIME_PULSE_TELEGRAM_TOKEN="123456:your-bot-token"
export UPTIME_PULSE_TELEGRAM_CHAT_ID="your-chat-id"
python3 -m uptime_pulse check --config targets.json --alert
```

You get one message when a target goes DOWN and one when it recovers.

## Tests

Tests spin up a local HTTP server on `127.0.0.1` — no external network and
no secrets needed:

```bash
python3 -m unittest discover -s tests -v
```

```text
Ran 8 tests in 0.558s

OK
```

## Tech

- Python 3.10+ standard library (`urllib`, `sqlite3`, `argparse`)
- SQLite for history, generated static HTML for the dashboard
- `unittest` with a local `ThreadingHTTPServer` for tests

## Project layout

```text
uptime_pulse/
  checker.py    one HTTP check -> CheckResult
  store.py      SQLite history + uptime summary
  dashboard.py  self-contained HTML status page
  telegram.py   optional alerts (env vars only)
  cli.py        check / dashboard / history commands
tests/
  test_uptime_pulse.py
targets.example.json
```

## Roadmap

- Response-body keyword checks ("page must contain …")
- TLS certificate expiry warnings
- Per-target check intervals and a built-in `watch` loop
- JSON export of the summary for other dashboards

## License

MIT © 2026 WAHBI Mohamed Amine — see [LICENSE](LICENSE).
