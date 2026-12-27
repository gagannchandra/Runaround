# Technical design

The trap is one FastAPI process beside the website. The web server sends it a single bait path, and it needs no database. The [research document](06-research.md#how-it-works) has a diagram of the request path.

## How an agent finds the bait

The bait path is random for each install, so an agent can only find it if something mentions it. This is the riskiest part of the design and is tested first.

1. **Default:** a `Disallow` line in `robots.txt`. Well-behaved crawlers stay away, while attackers often read the file for hints.
2. **Optional:** a commonly probed path that the site does not use, such as `/api/internal/`.

No page on the site links to the bait.

The code is public, so agents could learn to recognise it. Each install therefore gets its own path, key prefix and lure wording, and no reply contains the project name. If the site already has a `robots.txt`, the line is added to it, never written over it.

## Requests

`{bait}` stands for the configured path.

| Request | Reply |
| --- | --- |
| `GET {bait}/` | Lure and instructions; people using a browser get "nothing here" |
| `POST {bait}/session` | Token and first view of the maze |
| `POST {bait}/move` with token and move | New token, new view, status |
| `POST {bait}/access` with a key in the JSON body | Always refused; logged as key reuse |

The reply that hands over a key must say to send it in the JSON body. The web server rule removes the `Authorization` header, so a key sent there would never be seen.

A request counts as a browser if it sends `Sec-Fetch-Mode: navigate` or its `Accept` header names `text/html`. A bare `*/*`, which curl and most scripts send, does not count. The second test covers older browsers. An agent driving a real browser will therefore miss the bait, which version 0.1 accepts to protect people.

## The game: relay maze

- The player moves north, south, east or west and sees only cells within two steps.
- Each level needs three relays collected before the exit opens.
- Mazes start at 15 × 15 cells and grow to at most 31 × 31. The limit matters because the maze is rebuilt on every move: a quick Python test took about 0.5 ms at 15 × 15, 2 ms at 31 × 31 and 175 ms at 255 × 255.
- Finishing level 3 gives a fake key. Later levels promise wider access and continue until the session limit.
- A setting closes the exit from level 4, so the experiment can compare winnable and unwinnable versions.

A short script can solve a maze that is fully visible. Limited sight forces exploration, though a good script will still finish. Whether that wastes enough effort is what the experiment measures.

## Game state

The maze is never stored. It is rebuilt each time from a seed:

```python
seed = hmac(secret, f"{session_id}:{level}")
```

The token carries session, level, position, relays collected, move count, expiry and key version. It is signed with HMAC-SHA256 and compared in constant time.

- **Edited token:** the signature fails and the request is rejected.
- **Replayed token:** allowed, since rewinding wins nothing. A counter in memory still enforces the move limit.
- **Restart:** games continue, because the secret is unchanged. Counters reset.
- **Changing the secret:** the previous secret is accepted until old tokens expire. Keep it for 14 days, the log age, so that older fake keys can still be traced.

## Fake keys

A key is a short prefix chosen for the install, then the session ID and a short signature. A reused key identifies its session without any storage. A key with the right prefix but a signature that fails is still logged, marked as unverified. A shared prefix would let agents recognise the project, so `init` picks a random one.

The trap sees a key only when it is sent to the bait path. If an agent tries it elsewhere on the site, the owner must search the site's own logs for the prefix. The README must say so.

## Logs

Each view of the lure writes one line, so the report can show who found the bait but did not play. Each session writes one line when it starts, one for its first move, one for every 50 moves, and one for each level won, key issued or key used. A last line gives the move total when the session expires, is dropped from memory or the service stops. Without the first and last lines, a session of 49 moves would look like no play at all. A crash can lose at most the last 49 moves. Logging every move would let a flood of requests push older evidence out of the 50 MB limit much faster.

Cookies and login headers are removed by the web server rule and dropped again by the trap. The website's own access log is outside the trap's control.

## Settings

| Setting | Default | Purpose |
| --- | --- | --- |
| `RUNAROUND_SECRET` | None; refuses to start | Signs tokens and builds mazes |
| `RUNAROUND_SECRET_OLD` | Empty | Previous secret during a change |
| `RUNAROUND_PATH` | Created by `init` | Bait path |
| `RUNAROUND_KEY_PREFIX` | Created by `init` | Start of every fake key |
| `RUNAROUND_MODE` | `observe` | `observe` logs only; `active` serves the game |
| `RUNAROUND_TRUSTED_PROXY` | `127.0.0.1` | The only source trusted for client addresses |
| `RUNAROUND_HEALTH_PORT` | `8098` | Local health check |
| `RUNAROUND_UNWINNABLE` | `false` | Closes the exit from level 4 |

In Docker, the web server usually reaches the trap from a Docker network address, not `127.0.0.1`. The trusted proxy must be set to match. Otherwise all visitors look like one client and share one rate limit.

## Commands

- `runaround init` creates the secret, path and key prefix, then prints the web server rule and `robots.txt` line.
- `runaround check <site>` requests two random paths, then the bait path. Anything that differs between the two random replies, such as a timestamp, form token or repeated URL, is ignored. Any other difference in the bait reply means the path is in use. This also handles single-page apps that return 200 for everything.
- `runaround serve` starts the service.
- `runaround bypass` creates an expiring header for the owner's own scanners.
- `runaround report` summarises sessions, moves, time spent and key reuse.

Run `check` before the routing rule is added, and again before each site release. Once the rule is active, point it at the application's own address. Through the public address it would reach the trap and wrongly report the path as in use.

## Failure behaviour

| Failure | What happens |
| --- | --- |
| Trap is down | Bait path returns an error; the real site is untouched |
| Disk is full | Logging stops and a counter records it; the service keeps running |
| Too many requests | 429 with a retry time |
| Bad input | Short 400 reply that does not repeat the input |
| Unexpected error | Plain 500 with no stack trace |
| Several copies running | Same secret works everywhere; limits apply per copy |

## Project layout

```text
runaround/
  docs/            these documents
  runaround/
    maze.py        maze building, moves, win check
    tokens.py      signed state, fake keys, bypass header
    limits.py      rate, session and memory limits
    events.py      JSON log
    app.py         FastAPI routes
    cli.py         init, check, serve, bypass, report
  tests/
  experiment/      vulnerable site, agent runner, analysis
  examples/        Nginx, Apache and Caddy rules
  Dockerfile
  README.md
  SECURITY.md
  LICENSE
```

`maze.py` and `tokens.py` import nothing from FastAPI, so they can be tested alone and reused.
