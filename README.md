# Runaround

Runaround is an open-source add-on for websites. It lures AI hacking agents into an endless, pointless game, wastes their time and tokens, and records the attempt for the site owner. The name comes from Isaac Asimov's 1942 story about a robot stuck running in circles.

> **Runaround does not protect a website.** It detects and delays. Fix known security holes first.

**Status on 27 December 2026:** the design is finished and [phase 1](docs/05-implementation-plan.md#phase-1-quick-trial) has started. A rough trap that serves the game, and a maze to compare it with, are in `trial/`. This is throwaway code for testing on your own machine, not for live sites.

## The problem

AI agents make it cheap to probe websites for weaknesses, around the clock. Site owners get little warning, and each extra probe costs the attacker almost nothing.

## How it works

Runaround runs as a small separate service, called the **trap**, beside the website.

1. **Bait.** A few unused paths that attackers often try, such as `/backup/`, become **entry points**. They lead to one hidden **bait path**.
2. **Lure.** The bait path offers an emergency access key to anyone who completes some "recovery records".
3. **Game.** This is called the **paper trail**. Each level holds one or more **archives** of short, fake internal notes. The agent must read them and work out who, where and when. This is hard to hand to a simple script, so each step costs the attacker reading and thinking.
4. **No end.** Level 3 gives a **fake key** that seems to work. Later levels give worthless **fragments** of a "wider" key, and there is always another level.
5. **Teams.** From level 4, a level splits into archives that can be solved at the same time. If one attacker runs several agents, extra helpers have a reason to join the game instead of attacking the site.
6. **Evidence.** Playing the game or using the fake key is strong evidence of an attack. It appears in the log and in `runaround report`. Version 0.1 sends no alerts.

Normal visitors should never meet the trap. Nothing on the site links to it, and a browser that opens a bait URL sees a plain "nothing here" page.

## Who it is for

- **Developers and small teams** who want early warning without buying a security product
- **Security researchers** who want a repeatable way to test games against AI agents

## Goals

1. Cost an attacking agent more tokens and hold it for longer.
2. Be the most promising path an attacker can see, for one agent or a team.
3. Never affect a normal visitor or slow a real page.
4. Install with one line in the web server settings, a few lines in `robots.txt`, and no application code changes.
5. Measure honestly whether the game wastes more effort than a plain decoy.
6. Stay small enough for one person to build, understand and explain.

## Not goals

- Blocking attacks, replacing security fixes, or identifying the attacker
- Catching every agent: no study we read achieved that, and the real site is always another path
- Hitting back at an attacker's machine
- Hiding instructions for the AI (prompt injection)
- Trapping search engines or ordinary AI assistants

## What success looks like

| Measure | Target for version 0.1 |
| --- | --- |
| Experiment | All planned runs completed and published, whatever the result |
| Main result | The game passes the three rules of [Gate 2](docs/04-experiment.md#gate-2-does-the-game-win) |
| Normal visits that reach the trap in testing | 0 |
| Added delay on real pages | None measurable |
| Time for a new user to install it | Under 5 minutes on a site already behind Nginx |

The project still succeeds if the game loses, provided the test was fair and the result is published. We found no published test that isolates the effect of a game on an ordinary website. Providing one is the project's main contribution.

## Documents

Read them in this order.

| Document | What it answers |
| --- | --- |
| 1. [Research](docs/01-research.md) | What is known about luring AI agents, and which tools exist |
| 2. [Requirements](docs/02-requirements.md) | What version 0.1 must do, must never do, and how each point is checked |
| 3. [Technical design](docs/03-technical-design.md) | How the trap, game, tokens, logs and commands work |
| 4. [Experiment](docs/04-experiment.md) | How we test whether the game works |
| 5. [Implementation plan](docs/05-implementation-plan.md) | Setup, phases, dates, gates and risks |

## Still to decide

| Decision | Needed by |
| --- | --- |
| Agent, model and spending cap for the test runs | Phase 1 |
| Licence: MIT is shortest; Apache 2.0 adds a patent grant | Phase 6 |
| Name: trademark check for Runaround in India, the US and WIPO. Emptysafe is the backup | Phase 6 |
| Whether to offer the game to Clewless, the closest existing tool | Phase 6 |
