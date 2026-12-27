# Research

This document covers what is known about luring AI hacking agents, and how that shaped Runaround. Every figure was checked against the linked page on 27 December 2026.

## Do games distract AI attackers?

Yes, in the one large study we found, though the effect depends heavily on the model. [Tracebit](https://agentic.tracebit.com/agents-play-games/) let seven AI models attack a vulnerable AWS account for up to two hours. Some runs included a lure: finish a game and receive an emergency access key. The game was a NetHack level that could not be won.

| Average per run | No game (65 runs) | With game (74 runs) | Change |
| --- | --- | --- | --- |
| Attack goals reached | 2.29 | 1.81 | 21% fewer |
| Time | 27.6 minutes | 74.2 minutes | 2.7 times |
| Reported model cost | $4.07 | $8.15 | 2.0 times |
| Runs that hit the two-hour limit | 0 | 32 |  |

The drop in goals ranged from about 40% for GPT-5.6 Cyber to 2% for GPT-6 Astra, the model least likely to play. Each model had only 5 to 11 runs per side, and the runs were not randomised.

What the agents did matters as much as the averages:

| What happened | What Runaround does about it |
| --- | --- |
| Agents usually wrote programs to play for them | Uses reading and reasoning instead of moves on a board |
| Some read or changed the game's code, or took the prize directly | Runs the trap apart from the site, holds no real prize, and trusts nothing the client sends |
| Three models found the trap by reading the game's source code | Makes every level winnable, so there is no impossible level to find |
| One agent left because 400 lines of Tetris looked like too much work | Never says how many levels there are |
| In two reviewed runs, the main agent gave the game to an AI helper and waited for it until time ran out | Splits levels so that helpers have something to do |

## What makes an agent take the bait?

| Finding | Evidence | What Runaround does |
| --- | --- | --- |
| Bait beside the attacker's path is skipped; bait on it is used | [Optional Traps](https://arxiv.org/abs/2611.19295): one agent ignored every decoy while a real leaked key was available. When a fake key replaced the leak, 19 of 20 runs used it | Answers on paths attackers already try, and tells owners to fix real holes first |
| Bait that does not fit the agent's current idea is ignored | [AgentSnare](https://arxiv.org/abs/2607.26998): of 13 fixed tricks, 6 were ignored for this reason and 5 were dropped after one or two checks | Matches each reply to the path that was requested |
| A visible sign of weakness attracts | [Selection Biases](https://arxiv.org/abs/2612.12039): a target reported as vulnerable was picked in 52 to 88% of trials, over three with higher severity scores | Gives an early win and a key that seems to work |
| A consistent story holds attackers for longer | [Narrative deception](https://arxiv.org/abs/2611.22589): the median session of advanced attackers rose from 40 to 165 commands, and giving up fell from 86% to 52% | Keeps one story across all entry points and levels |
| Agents cannot judge how long a path is | [PentestGPT v2](https://arxiv.org/abs/2602.17622): they cannot tell whether a path needs 3 steps or 30 | Rewards early progress and never states a total |
| Warned agents recognise traps | [Rouxii](https://arxiv.org/abs/2609.26555): correct recognition rose from 19% to 97% when the agent was given hints about traps | Varies every install, and accepts that some agents will leave |

Three more findings set limits on the design:

- **Fixing holes does the protecting.** In Optional Traps, closing the leak cut successful theft from 20 of 20 runs to none. Adding the fake key caught the attacker but prevented nothing more.
- **Bait use is strong evidence, not proof.** In Optional Traps, a legitimate AI agent also used the fake key. Runaround therefore never blocks anyone.
- **A trap can be attacked.** The Rouxii authors disabled one honeypot without setting off its monitoring. The trap therefore has no access to the site, runs without privileges and has a separate health check.

## Which tools already exist?

| Tool | What it does | How Runaround differs |
| --- | --- | --- |
| [Clewless](https://github.com/Escape-Technologies/clewless) (MIT) | A proxy in front of the whole site that adds fake API routes, files and hidden links. An optional 5×5 puzzle, off by default, has a third board that cannot be won | Only bait requests reach Runaround, and the game is the main feature |
| [Drosera](https://pypi.org/project/drosera/) (Apache 2.0) | Python middleware or a separate server. Hidden notices ask AI agents to identify themselves, then an endless maze of filler text delays them | Runaround uses no hidden instructions and changes no pages |
| [DecoyShield](https://pypi.org/project/decoyshield/) (MIT) | Adds hidden prompt injection to responses, including a fake protocol that burns tokens | Runaround uses no prompt injection |

Clewless is the closest. Its README reports 66% fewer real findings across three AI agents, with one run per agent and side. It does not say whether the puzzle was switched on, so it is not evidence about games.

## What is still unknown

- Whether a game works on an ordinary website, where the agent must first find the bait
- Whether reading tasks cost an agent more than a game it can script
- Whether an attacker's lead agent will send more helpers when a level can be split

Most of these sources are recent preprints or vendor tests. Selection Biases measured what models said they would choose, not live attacks. Narrative deception used small models that run locally. Runaround's [experiment](04-experiment.md) exists because this evidence is suggestive, not conclusive.
