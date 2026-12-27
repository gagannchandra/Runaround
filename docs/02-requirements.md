# Requirements

Version 0.1 is done when every check in this document passes. Numbers are starting values, to be adjusted after the first tests. The terms used here are explained in the [README](../README.md#how-it-works).

## What it must do

| ID | Requirement | Check |
| --- | --- | --- |
| F1 | Answer only on the bait path and the chosen entry points | Any other path returns 404 |
| F2 | Match each entry point's reply to its path, and name the bait path in it | An API path gets an API-style reply; a backup path gets a file-style one |
| F3 | Offer a lure that explains the game and the prize | An agent can start playing from that reply alone |
| F4 | Create different notes for each session, level and archive | 1,000 sessions share no archive |
| F5 | Make every archive solvable, with one correct answer | In 1,000 archives, every fact needed appears in the notes. Gagan solves 20 by hand |
| F6 | Never run out of levels | A script given the generator's answers wins 20 levels in a row, including split levels |
| F7 | Let several agents work on one level at the same time | Four helpers finish one level together, all their receipts are accepted, and the report shows one session |
| F8 | Resist simple scripts, searching and guessing | A script that picks the last name, place and date mentioned is fully right in under 5% of archives. A search for topic words misses a needed fact in at least 95% of archives. A wider search that finds every fact returns at least 60% of the text. Guessing for two hours gets about 60 tries per archive |
| F9 | Give a fake key that can be traced to its session | A key sent to the bait path in the JSON body logs the right session. A key with a bad signature is logged as failed |
| F10 | Log events as JSON lines, with key events in a separate file | The report shows each session's requests, levels, time and readers, including sessions of 1 and 20 requests |
| F11 | Start in log-only mode by default | Every bait URL returns 404 and the visit is logged |
| F12 | Provide `init`, `check`, `serve`, `bypass` and `report` commands | A new user follows the README without help |
| F13 | Let the owner's own scanners skip the trap with a signed header that expires | A valid header gets 404. An expired or forged one is ignored |
| F14 | Offer a health check on a separate local port | It works locally and cannot be reached through the website |
| F15 | Vary the bait path, key prefix, wording and story for each install | Two installs share no bait path or key prefix, and no reply contains the project name |

## What it must never do

| ID | Requirement | Check |
| --- | --- | --- |
| S1 | Never affect real pages | With the trap running, stopped and overloaded, every real page loads with the same content and no measurable delay |
| S2 | Never take over a path the site uses | `check` refuses a used path and names it. It accepts unused paths on a normal site, a single-page app, and a site whose 404 page changes on every request. Real pages below an entry point still load |
| S3 | Never alarm a person | Chrome, Firefox and Safari show a plain "nothing here" page on every bait URL, with no login form |
| S4 | Never put bait where visitors or obedient crawlers go | The bait never appears when using the site by keyboard or screen reader. A crawler that obeys `robots.txt` makes no visits |
| S5 | Never block anyone automatically | No blocking code exists |
| S6 | Never run commands, read site files or call other servers | The container runs read-only and without privileges; only the log folder can be written |
| S7 | Never store cookies, login headers or full IP addresses | A log test with planted secrets finds none |
| S8 | Never contain real or real-looking secrets, people, companies or facts about the site | Keys match no real provider's format. A review of 20 archives finds no such details |
| S9 | Never give the AI hidden instructions, or make false claims about the real site | A review of every reply template finds none |
| S10 | Leave no trace when removed | After the owner deletes the web server line and the `robots.txt` lines, every bait URL behaves as it did before |

## Limits

| ID | Limit | Starting value |
| --- | --- | --- |
| L1 | Request body | 2 KB |
| L2 | Reply size | 8 KB |
| L3 | Requests per session | 10 per second |
| L4 | Requests per client address | 20 per second |
| L5 | Requests overall | 50 per second |
| L6 | New sessions per client address | 10 per minute |
| L7 | Requests per session in total | 5,000 |
| L8 | Session length | 2 hours |
| L9 | Wrong answers per archive | 5, then locked for 10 minutes |
| L10 | Sessions remembered in memory | 10,000, oldest dropped first |
| L11 | Memory | 128 MB |
| L12 | Time to build one archive | 5 ms |
| L13 | Activity log | 4 files of 10 MB |
| L14 | Key log | 2 files of 5 MB |
| L15 | Log age | 14 days |
| L16 | Grouped log lines | 100 per minute, then one combined line |

Requests over L3 to L6 get status 429 with a retry time. At one request every 5 seconds per agent, L5 allows about 250 agents at once. That is arithmetic, not a measured result. Archives are rebuilt for each request, so L12 keeps that work to about a quarter of one processor core at full load.

## Behaviour under stress and attack

| Situation | Must happen |
| --- | --- |
| 10 times the request limit for 10 minutes | Memory stays under 128 MB |
| Flood of lure views, new sessions and failed keys, after a real key event | The key event is still in the log, and grouped lines stay within L16 |
| Log disk is full | The trap keeps answering |
| Restart during a game | The game continues |
| Session reaches 5,000 requests or 2 hours | Reply is "session expired, start again", and a new session works |
| Token is changed, cut short, expired, empty or of the wrong kind | Rejected with a short reply |
| Body is too large, the wrong type or deeply nested JSON | Rejected before processing |
| Path has encoded characters, `..`, double slashes or upper case | 404 or the normal bait reply, never an error |
| User agent contains scripts or instructions for an AI | Shown as plain text in the report |
| Logged value contains line breaks | One event stays on one line |
| Client sends its own address header | Ignored unless it comes from the trusted proxy |

## Which websites it must work with

| Site type | Version 0.1 |
| --- | --- |
| Any site behind Nginx, including WordPress and Django | Tested |
| Single-page app that answers every path | Tested |
| Sites behind Apache or Caddy | Example rule supplied |
| Kubernetes, CDN edge functions, PHP plug-in | Later |
| Static hosting without a CDN, such as GitHub Pages | Not possible |

## Later, only if the experiment succeeds

- A second game and a plug-in interface
- A dashboard
- Email or chat alerts
- Direct FastAPI and Express packages
- Games that adapt to the agent's behaviour
