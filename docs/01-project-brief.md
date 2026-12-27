# Project brief

26 December 2026 · Gagan Chandra

Runaround is an open-source add-on that lures AI hacking agents on a website into a pointless game. It wastes their time and tokens, and records the attempt for the site owner. The name comes from Isaac Asimov's 1942 story about a robot stuck running in circles.

## The problem

AI agents make it cheap to probe websites for weaknesses, around the clock. Site owners get little warning, and each extra probe costs the attacker almost nothing.

## The idea

A few bait URLs offer an emergency access key to anyone who finishes a maze. An attacking agent that takes the offer spends its budget on moves instead of the site. The key it wins is fake, and sending it back to the bait path is logged as strong evidence of an attack. Version 0.1 shows this in the log and in `runaround report`; it does not send messages.

Tracebit showed this can work inside an AWS account. We found no published test that isolates the effect of a game on an ordinary website. Answering that is the project's main contribution.

## Who it is for

- **Developers and small teams** who run a website and want early warning without a security product.
- **Security researchers** who want a repeatable way to test games against AI agents.

## Goals

1. Add to an existing website with one routing rule, one `robots.txt` line and no application code changes.
2. Never affect a normal visitor or slow a real page.
3. Measure honestly whether a game wastes more agent effort than a plain decoy.
4. Be small enough for one person to build, understand and explain.

## Not goals

- Blocking attacks or replacing security fixes
- Identifying who an attacker is
- Hitting back at an attacker's machine
- Hiding instructions for the AI (prompt injection)
- Trapping search engines or ordinary AI assistants

## What success looks like

| Measure | Target for version 0.1 |
| --- | --- |
| Time for a new user to install it | Under 5 minutes on a site already behind Nginx |
| Normal visits that reach the trap in testing | 0 |
| Added delay on real pages | None measurable |
| Experiment | 30 runs completed and published, whatever the result |
| Main result | Agents use more tokens in total with the game than with a plain decoy |

The project still succeeds if the game loses, provided the test was fair and the result is published.

## How it differs from Clewless

Clewless sits in front of the whole site, and its puzzle is one optional decoy among many. Runaround receives only bait URLs, makes the game the centre, and ships with the test that shows whether it works.

## Decisions so far

| Decision | Reason |
| --- | --- |
| Python with FastAPI | Small async service with input validation built in |
| Separate service, not a plug-in | Works with any website, and a crash cannot take the site down |
| One game in version 0.1 | The experiment comes before extra features |
| Original game, and the name Runaround | Avoids copying a known game; the name still needs a trademark check |

## Still to decide

- [ ] Trademark register check for Runaround in India, the US and WIPO; Emptysafe is the backup name
- [ ] Licence: MIT is shortest; Apache 2.0 adds a patent grant
- [ ] Money available for the 30 test runs
