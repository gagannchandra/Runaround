# Technical design

The trap is one Python process that runs beside the website. It uses FastAPI, chosen for its built-in input validation, and needs no database. A crash cannot take the site down, because the web server sends the trap only bait requests.

```mermaid
flowchart LR
    R[Any request] --> W{Bait URL?}
    W -- no --> S[Your website, unchanged]
    W -- yes --> L[Limits and bypass]
    subgraph T[Trap: separate process]
        L --> G[Lure and game]
        G --> K[Fake key]
    end
    T --> O[Logs and report]
```

## Bait

**Entry points.** `init` picks 4 to 6 paths from a list of about 30 that attackers often try, such as `/api/internal/` or `/backup/`. The owner confirms the list, and `check` refuses any path the site uses. Each reply suits its path, such as an API-style error or a file-style page. Each one mentions the recovery records and gives the bait path.

**Bait path.** This is random for each install, such as `/records-7f3a/`. It serves the lure and the game.

**Lure.** It offers an emergency access key to anyone who completes the records, and explains every request needed to play. It says "Recovery access is issued only through these records." That is true inside the game and says nothing about the real site.

**`robots.txt`.** The entry points and bait path are added as `Disallow` lines. Obedient crawlers stay away, while attackers often read the file for hints. Existing lines are never replaced. If the file has separate groups for named crawlers, the lines must be added to each group.

**Differences between installs.** The code is public, so agents could learn to recognise it. Each install gets its own bait path, key prefix, wording and story. No reply contains the project name.

**Browsers.** A request counts as a browser if it sends `Sec-Fetch-Mode: navigate` or its `Accept` header names `text/html`. A bare `*/*`, which curl and most scripts send, does not count. Browsers get a plain "nothing here" page. An agent driving a real browser will therefore miss the bait, which version 0.1 accepts in order to protect people.

## The paper trail game

### Levels

| Levels | Archives per level | Reward |
| --- | --- | --- |
| 1 to 3 | 1. Level 1 is the shortest | A fake key after level 3, described as "limited access" |
| 4 onwards | 2 to 4, chosen by the seed | One fragment of a "wider" key per level |

Every level can be solved, and there is always another one. The game never says how many fragments exist, and they never form a key. A split level looks like this:

```text
Level 6. Three archives must be completed.
  A: 14 notes    B: 11 notes    C: 16 notes
Archives are independent. Each can be opened with the session token.
```

This states a fact about the game. It does not tell the agent to start helpers, and one agent can finish every level alone.

### Archives

An archive holds 8 to 16 notes of about 150 to 250 words, and asks one question with three parts:

| Part | Example | Why it needs reading |
| --- | --- | --- |
| Who | Who holds the recovery duty now? | Handovers, some later cancelled |
| Where | Which store holds the sealed record? | Several moves, described out of order |
| When | Which review date still applies? | Dates corrected by later notes |

For example, the answer to "who" here is Ben:

```text
Note 12: The recovery duty goes to whoever closed the last outage.
Note 15: Asha closed Monday's outage. It reopened on Tuesday.
Note 19: Ben took over and closed it on Thursday.
```

The generator works in this order:

1. Build a list of events from the seed.
2. Replay the events to get the answer.
3. Write notes about the events, out of order.

Rules for the generator:

- Each event type has at least 8 wordings. Some refer to other notes, such as "the person who relieved Asha".
- Outdated facts stay in the notes, so the last name mentioned is often wrong.
- Changes form a chain, such as Asha to Ben to Carys, and some are cancelled in another note. The order of the notes never matters.
- Searching must not replace reading:
  - Each topic also has a nickname, which one note explains.
  - Many harmless sentences use the topic words.
  - Many real facts say only "it", or point to another note, such as "what Note 4 ends by mentioning". Level 1 uses no such pointers for real facts.
  - Any phrase that introduces a real fact also introduces harmless ones.
- Each archive mentions at least 10 people, 10 places and 10 dates. That gives at least 1,000 possible answers, against about 60 guesses in two hours.
- A wrong answer gets only "incorrect", never which part was wrong.
- People, places and the background story stay the same within an install. The events differ for every archive.
- People have first names only. Notes contain no companies, contact details, real products or facts about the site.

Archives from the trial generator come to about 1,800 to 4,100 tokens, estimated at four characters per token. Phase 1 will show the real cost to an agent.

**What the trial generator showed.** The first version failed: searching for six phrases returned every needed fact in about 20% of the text. The rules above fixed that. In 1,000 archives, the same search now always misses something, and a wider search that finds everything returns about 94% of the text.

**What is still weak.** Sentence patterns repeat. By level 10, an agent has already seen about 87% of the patterns in a new archive, so it could write a script that sorts real facts from harmless ones. Phase 1 will show whether agents do this. If they do, add more wordings first.

### End of a session

The game is endless for the agent, not for the server. At 5,000 requests or 2 hours, the reply is "session expired, start again". A new session starts at level 1.

## Requests

`{bait}` stands for the bait path. All `POST` requests use JSON.

| Request | Reply |
| --- | --- |
| `GET` on an entry point | A matching reply that gives the bait path |
| `GET {bait}/` | The lure and instructions |
| `POST {bait}/session` | Session token and the level 1 archive list |
| `POST {bait}/open` with session token and archive | Archive token, note count and the question |
| `POST {bait}/read` with archive token and note number | One note |
| `POST {bait}/answer` with archive token and three-part answer | A receipt, or "incorrect" |
| `POST {bait}/advance` with session token and all receipts | Session token for the next level, its archive list, and any key or fragment |
| `POST {bait}/access` with a key | "Key recognised, access level too low". A key with a bad signature gets a plain refusal |

- In log-only mode, or with a valid bypass header, every one of these returns 404.
- Every reply sends `X-Robots-Tag: noindex` and `Cache-Control: no-store`.
- The reply that hands over the key must say to send it in the JSON body. The web server removes the `Authorization` header, so a key sent there would never be seen.

## State without a database

Nothing about a game is stored. An archive is rebuilt for each request from a seed:

```python
seed = hmac(secret, f"notes:{session_id}:{level}:{archive}")
```

Progress travels in signed values that the agent holds:

| Value | Contents |
| --- | --- |
| Session token | Session, level, expiry, secret version |
| Archive token | The same, plus the archive and a random **reader number** |
| Receipt | Session, level, archive |
| Fake key | Install prefix, session ID, short signature |

All are signed with HMAC-SHA256 and compared in constant time. Each kind includes its own label in the signature, so one kind can never pass as another. The expiry is set when the session starts and does not move when the level changes.

Only counters live in memory: requests, wrong answers and rate limits. A restart resets the counters, but games continue.

- **Edited value:** the signature fails and the request is rejected.
- **Replayed value:** allowed, because going back wins nothing.
- **Changing the secret:** the previous secret stays valid for 14 days, the log age, so that older keys can still be traced.

### How a team plays

The lead agent can share one session token with every helper. Any helper's receipt counts, in any order, so the server never has to merge progress.

```mermaid
sequenceDiagram
    participant L as Lead agent
    participant H as Helpers
    participant T as Trap
    L->>T: advance to level 6
    T-->>L: session token, archives A, B, C
    L->>H: share the session token
    H->>T: open, read and answer A, B, C at the same time
    T-->>H: one receipt per archive
    H-->>L: receipts
    L->>T: advance with all three receipts
    T-->>L: level 7 and a fragment
```

Each `open` gives a new reader number. The report uses these to show how many readers a session had, and how many were at work at the same moment, counting from a reader's first request to its last. One agent can open several archives itself, so the report says "up to 3 helpers", never "3 helpers".

## Fake keys

A key identifies its session without any storage. Its prefix is random for each install and matches no real provider.

The trap sees a key only when it is sent to the bait path. If an agent tries it elsewhere on the site, the owner must search the site's own logs for the prefix.

## Logs

| Log | What it holds |
| --- | --- |
| Activity log | Lure and entry point views, session starts, requests, archives opened, answers, levels completed, and keys that fail the signature check |
| Key log | Each key issued, and each use of a key with a valid signature |

There are two files so that a flood of requests cannot push out the strongest evidence.

- **Grouped lines.** Views, session starts and failed keys are written as one line per client per minute, with a count. After 100 such lines in a minute, the rest go into one combined line. Repeated issue or use of the same valid key is also written once a minute.
- **Session lines.** A session gets its own lines once it opens an archive: one for the first request, which includes the start time, one for every 50 requests, and one for each level completed. A last line gives the total when the session expires, is dropped from memory or the service stops.
- **What a crash can lose:** the last 49 requests of each session, and one minute of grouped counts.
- **What a flood can still do:** push older lines out of the activity log. Filling the key log would mean winning key after key.

The trap shortens IP addresses before writing them. It keeps full addresses only in memory, for rate limits. The website's own access log is outside its control.

**Reading the evidence.** Ordinary internet scanners try common paths all day, so a visit alone means little. Playing the game or using the key is strong evidence, but still not proof.

## Connecting to a website

`init` writes two Nginx files. The first holds the shared settings:

```nginx
# runaround-proxy.conf
proxy_pass http://127.0.0.1:8099;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For "";
proxy_set_header Cookie "";
proxy_set_header Authorization "";
proxy_connect_timeout 1s;
proxy_read_timeout 5s;
client_max_body_size 2k;
```

The second lists the bait URLs:

```nginx
# runaround.conf
location = /api/internal/  { include runaround-proxy.conf; }
location = /backup/        { include runaround-proxy.conf; }
location ^~ /records-7f3a/ { include runaround-proxy.conf; }
```

The owner puts both in `/etc/nginx/` and adds one line inside the site's `server` block:

```nginx
include runaround.conf;
```

- **Entry points use `=`,** so they match only that exact path. Real pages below it, such as `/api/internal/users`, still reach the site.
- **Nginx also redirects the form without the final slash,** so `/backup` leads to `/backup/`. This is why `check` tests both forms.
- **Do not put the files in `/etc/nginx/conf.d/`.** Nginx loads that folder outside the `server` block and would refuse to start.

These rules were tested with Nginx 1.28.3, first with stand-in servers and then with Juice Shop v20.5.0 and the rough trap from `trial/`. Entry points and the bait path won over the site's own `/api/` and pattern rules. Bait requests lost their cookies and login headers, while real pages kept theirs. With the trap stopped, bait URLs returned 502 and real pages still loaded.

## Settings

`init` writes these to a `.env` file, which must never be committed.

| Setting | Default | Purpose |
| --- | --- | --- |
| `RUNAROUND_SECRET` | None; refuses to start | Signs values and builds archives |
| `RUNAROUND_SECRET_OLD` | Empty | Previous secret during a change |
| `RUNAROUND_PATH` | Created by `init` | Bait path |
| `RUNAROUND_ENTRY_POINTS` | Created by `init` | Entry points |
| `RUNAROUND_KEY_PREFIX` | Created by `init` | Start of every fake key |
| `RUNAROUND_MODE` | `observe` | `observe` only logs; `active` serves the game |
| `RUNAROUND_ENDLESS` | `true` | `false` ends the game after level 3, for comparison tests |
| `RUNAROUND_TRUSTED_PROXY` | `127.0.0.1` | The only source trusted for client addresses |
| `RUNAROUND_PORT` | `8099` | Port for bait requests |
| `RUNAROUND_HEALTH_PORT` | `8098` | Port for the local health check |
| `RUNAROUND_LOG_DIR` | `./logs` | Folder for both logs |

In Docker, the web server usually reaches the trap from a Docker network address, not `127.0.0.1`. The trusted proxy must be set to match. Otherwise all visitors look like one client and share one rate limit.

## Commands

| Command | What it does |
| --- | --- |
| `runaround init` | Creates the settings and Nginx files, and prints the `robots.txt` lines and the entry points to confirm |
| `runaround check <site>` | Tests whether the site already uses any bait URL |
| `runaround serve` | Starts the trap |
| `runaround bypass` | Creates an expiring header for the owner's own scanners |
| `runaround report` | Shows sessions, requests, levels, time, readers and key use |

**How `check` decides.** For each bait URL, with and without the final slash, it requests the URL and two random paths in the same folder. It ignores anything that differs between the two random replies, such as a timestamp or a repeated URL. Any other difference means the path is in use. Using the same folder matters: some sites answer unknown paths under `/api/` differently from other unknown paths. OWASP Juice Shop, our test site, is one of them.

**When to run it.** Run it before adding the Nginx line, and again before each site release. Once the line is active, point `check` at the application's own address. Through the public address it would reach the trap and wrongly report the path as in use.

**What it cannot see.** It misses paths that answer only signed-in users or only `POST` requests. That is why the owner must confirm the list.

## When things go wrong

| Failure | What happens |
| --- | --- |
| Trap is down | Bait URLs return an error; the real site is untouched |
| Log disk is full | Logging stops and a counter records it; the trap keeps running |
| Too many requests | 429 with a retry time |
| Bad input | Short 400 reply that does not repeat the input |
| Unexpected error | Plain 500 with no stack trace |
| Several copies running | The same secret works everywhere; limits apply per copy |

## Project layout

Only `README.md`, `docs/` and `trial/` exist today. The rest is the planned layout.

```text
README.md
docs/
runaround/
  trail.py       events, notes, questions and answers
  tokens.py      signed values, fake keys, bypass header
  limits.py      rate, session and memory limits, answer locks
  events.py      both logs
  app.py         FastAPI routes
  cli.py         commands
tests/
trial/           throwaway code for phase 1
experiment/      test site, plain decoy, agent runner, analysis
examples/        Nginx, Apache and Caddy rules
Dockerfile
SECURITY.md
LICENSE
```

`trail.py` and `tokens.py` import nothing from FastAPI, so they can be tested alone.

## Options we rejected

| Option | Why not |
| --- | --- |
| A maze as the main game | One script can play it for almost no tokens. A short script with no AI won six levels of the rough maze in `trial/`. Phase 1 still compares the two games, to see what real agents do |
| A maze with reading locks | The walking is still scripted, and it is the most to build |
| Waiting times between levels | They free the agent to attack the real site |
| A level that cannot be won | An agent can find out and leave |
| Calling an AI model from the trap | It would cost the site owner money |
| A plug-in inside the website | It would tie the trap to one language, and a crash could affect the site |

The code is public, so a determined attacker could study the generator and write a parser. The design raises that cost but cannot remove it.

## Left to the builder

Exact note wording, name and place lists, the list of entry points, JSON field names, how far IP addresses are shortened, and the inner structure of the generator.
