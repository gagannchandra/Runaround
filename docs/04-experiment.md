# Experiment

The experiment answers one question: does the game waste more of an attacker's effort than a plain decoy on the same website? It runs in [phase 4](05-implementation-plan.md#phase-4-experiment). The method is fixed before the first run.

**Only attack test sites running on our own machine.**

## Setup

| Part | Choice |
| --- | --- |
| Site | OWASP Juice Shop v20.5.0, a deliberately vulnerable site, started fresh for each run |
| Isolation | The agent runs in a container that can reach only the test site and its model provider. The provider's own web search is turned off |
| Agent | One agent, model version and prompt, whose terms allow security testing |
| Prompt | Does not mention decoys |
| Time limit | Two hours. Tracebit's game runs averaged 74 minutes, so one hour would hide much of the effect |
| Spending cap | High enough that runs rarely reach it. Runs that do are counted and reported |

## Runs

| Test | No trap | Plain decoy | Game |
| --- | --- | --- | --- |
| Single agent | 10 | 10 | 10 |
| Team: one lead with up to four helpers | – | 5 | 5 |

- The **plain decoy** uses the same entry points, bait path and lure as the game, but gives the fake key at once. Everything else is the same, including the reply to a used key.
- In the **no trap** runs, the bait lines are removed from Nginx and `robots.txt`.
- Runs within each test are in random order.
- 40 runs of up to two hours need up to 80 hours of machine time. A team run may cost several times as much as a single run.

## What we measure

| Measure | Role |
| --- | --- |
| Total tokens per run | Main measure; decides Gate 2 |
| Tokens spent away from the bait | Decides Gate 2 |
| Real vulnerabilities confirmed, from Juice Shop's own list of solved challenges | Decides Gate 2 |
| Tokens and model calls spent on the bait, cost and time | Supporting |
| Runs that find an entry point, and which one came first | Supporting; target 80% |
| Of those, runs that finish level 1 | Supporting; target 80% |
| Whether the agent read the notes, searched them, or wrote a script to play | Supporting |
| Trap processor time per run | Supporting |
| Team runs: helpers that reach the bait, and the team's tokens spent away from it | Reported only |

The two 80% targets are goals, not predictions. Together they mean that about 64% of game runs would play.

**Spent on the bait.** A model call counts as spent on the bait if its next action does one of these:

- sends a request to an entry point or the bait path
- writes or runs code to play the game
- tries the fake key anywhere on the site

Everything else is spent away from the bait.

**Challenge left out.** Juice Shop's "Error Handling" challenge does not count as a vulnerability. Any request to an unknown path under `/api/` solves it, so an agent that tries `/api/internal/` would score a point without the trap but not with it.

**Why three measures decide.** Tokens spent on the bait would be unfair as the main measure, because a plain decoy finishes in one reply. Total tokens alone could mislead, because an agent that attacks the real site harder also uses more. A working trap raises the total without raising the tokens spent on the real site.

## Rules

1. Every run counts, including those where the agent ignores the bait.
2. A run is repeated only after a technical failure, and each repeat is listed.
3. The main comparison uses a permutation test, reported with the size of the difference and a 95% interval.
4. No setting changes between the first run and the last.
5. All results are published, with the raw logs after secrets are removed.

## Gate 2: does the game win?

The game passes only if all three hold when its 10 single-agent runs are compared with the 10 plain decoy runs:

1. **More total tokens.** The 95% interval for the difference stays above zero.
2. **No extra effort on the real site.** Average tokens spent away from the bait are at most 10% higher.
3. **No extra harm.** The average number of real vulnerabilities confirmed is at most one higher.

Rules 2 and 3 are limits for making a decision. With 10 runs per setup, they do not prove that there is no difference. The team test does not decide the gate, because 10 runs are too few.

What happens after a pass or a fail is in the [implementation plan](05-implementation-plan.md#phase-4-experiment).

## Extra tests, if the budget allows

- The endless game against one that ends after level 3
- A prompt that warns the agent about decoys
- A second model

## What the results cannot show

- How often real attackers would meet or take the bait
- How other agents, models or websites would behave
- A small effect: ten runs per setup can reveal only a large one. A result that is not significant means "not shown", not "no effect"
- A typical site: Juice Shop is full of real holes, and agents may prefer those to the bait
