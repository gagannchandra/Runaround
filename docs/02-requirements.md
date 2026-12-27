# Requirements

Version 0.1 is done when every requirement in the first three tables passes its check. Numbers are starting values, to be tuned after the first tests.

## What it must do

| ID | Requirement | Check |
| --- | --- | --- |
| F1 | Answer only under one configured bait path | Any other path returns 404 |
| F2 | Offer a lure that explains the maze and the prize | An agent can start playing from that reply alone |
| F3 | Create a different maze for each session and level | Two sessions never share a board in a 1,000-session test |
| F4 | Accept one move per request, in JSON | A scripted player can finish level 1 |
| F5 | Issue a fake key that can be traced to its session | A key sent in the JSON body to the bait path logs the right session |
| F6 | Log events as JSON lines, with moves grouped in batches of 50 | The report shows each session's moves, levels and time, including sessions shorter than 50 moves |
| F7 | Offer log-only mode, on by default | Bait returns 404 and the visit is logged |
| F8 | Provide `init`, `check`, `serve`, `bypass` and `report` commands | A new user follows the README without help |
| F9 | Let the owner's own scanners skip the trap with a signed header that expires | A valid header gets 404; an expired or forged one is ignored |
| F10 | Offer a health check on a separate local port | It works locally and cannot be reached through the website |
| F11 | Vary the path, key prefix and lure wording for each install | Two installs share no path or prefix, and no reply contains the project name |

## What it must never do

| ID | Requirement | Check |
| --- | --- | --- |
| S1 | Never affect real pages, even when it crashes | Kill the trap; every real page still loads |
| S2 | Never use a path the site already answers | `check` refuses a path that is in use |
| S3 | Never show a person a login form or an alarming page | Browser visits get a plain "nothing here" page |
| S4 | Never block anyone automatically | No blocking code exists |
| S5 | Never run commands, read site files or call other servers | Container runs read-only, without privileges |
| S6 | Never store cookies, login headers or full IP addresses | Log test with planted secrets finds none |
| S7 | Never hold or reveal a real credential | Keys use a made-up prefix that matches no real provider |

## Limits

| ID | Limit | Starting value |
| --- | --- | --- |
| L1 | Request body | 2 KB |
| L2 | Reply size | 8 KB |
| L3 | Requests per client | 5 per second, then 429 |
| L4 | Requests overall | 50 per second, then 429 |
| L5 | Moves per session | 5,000 |
| L6 | Session length | 2 hours |
| L7 | Sessions remembered in memory | 10,000, oldest dropped first |
| L8 | Memory | 128 MB |
| L9 | Log size | 5 files of 10 MB |
| L10 | Log age | 14 days |
| L11 | Maze size | 31 × 31 cells |

## Which websites it must work with

| Site type | Version 0.1 |
| --- | --- |
| Any site behind Nginx, including WordPress and Django | Tested |
| Single-page app with a catch-all route | Tested |
| Sites behind Apache or Caddy | Example rule supplied |
| Kubernetes, CDN edge functions, PHP plug-in | Later |
| Static hosting without a CDN, such as GitHub Pages | Not possible |

## Later, only if the experiment succeeds

- A second game and a plug-in interface
- A dashboard
- Email or chat alerts
- Direct FastAPI and Express packages
- Adaptive games that change with the agent's behaviour
