# Implementation plan

The build takes about 60 hours: 12 weeks at 5 hours a week. Starting on Monday 28 December 2026 finishes it on 21 March 2027.

![Build timeline: six phases and two gates, 28 December 2026 to 21 March 2027](images/build-timeline.png)

More hours a week shorten every phase except the experiment, which also depends on how fast the agent runs finish. If the start moves, every date moves with it.

## Phase 1: quick trial (weeks 1–2)

Find out cheaply whether an agent on a website will find the bait and play at all.

- [ ] Run OWASP Juice Shop, a deliberately vulnerable site, on a private local network
- [ ] Put Nginx in front and add one bait path
- [ ] Write a rough maze service of about 100 lines, to be thrown away
- [ ] Choose an agent and model whose terms allow security testing
- [ ] Run it 5 times with a spending cap, and record tokens and cost

**Gate 1,** Jan 10, 2027: continue if the agent finds the bait and makes at least 20 moves in 3 of 5 runs. If not, make one change and repeat: where the bait is mentioned if agents did not find it, or the lure wording if they found it but did not play. If it fails again, stop and publish the finding.

## Phase 2: maze and tokens (weeks 3–4)

- [ ] Maze generation from a seed, with a test that every winnable maze can be solved
- [ ] Moves, limited sight, relays and win check
- [ ] Signed tokens with expiry and secret change
- [ ] Fake keys that identify their session
- [ ] Tests for forged, expired, replayed and malformed tokens

**Done when** a script can play levels 1 to 3 with no web server involved.

## Phase 3: trap service (weeks 5–6)

- [ ] The four FastAPI routes
- [ ] Rate, size, session and memory limits
- [ ] JSON log with shortened IP addresses and no secrets
- [ ] Plain page for browsers; `noindex` and `no-store` headers
- [ ] Log-only mode as the default

**Done when** the limits hold under a load test and all bad input gets a short error.

## Phase 4: safe install (weeks 7–8)

- [ ] `init`, `check`, `serve` and `report` commands, plus the expiring bypass header
- [ ] Docker image: read-only, no privileges
- [ ] Example rules for Nginx, Apache and Caddy
- [ ] Trials on WordPress, Django and a single-page app behind Nginx
- [ ] Normal-visitor tests: browser, crawler, screen-reader and link checker

**Done when** the trap can be installed and removed on all three sites without changing their code.

## Phase 5: experiment (weeks 9–10)

- [ ] Write down the method and main measure before the first run
- [ ] Build the plain decoy in `experiment/`: same path and lure, but it gives the fake key at once
- [ ] Automate 30 runs in random order: 10 with no trap, 10 plain decoy, 10 game
- [ ] Analyse the results and keep the raw logs

**Gate 2,** Mar 7, 2027: plan version 0.2 if agents use clearly more tokens in total with the game than with the plain decoy, and confirm no more real vulnerabilities. "Clearly" means the 95% interval for the difference stays above zero. If not, release the code and results, then stop adding features.

## Phase 6: release (weeks 11–12)

- [ ] README with a 5-minute install and "this does not protect you" near the top
- [ ] SECURITY.md explaining how to report a flaw
- [ ] Results write-up, including what failed
- [ ] Trademark check done, then version 0.1 on GitHub with a 2-minute demo video
- [ ] Offer the maze to Clewless as a contribution
- [ ] Project summary using only measured numbers

## Who does what

| Work | Lead |
| --- | --- |
| Maze, tokens, limits, experiment design | Gagan writes; Claude reviews |
| Web server examples, Docker, test scaffolding | Claude drafts; Gagan checks and runs |
| Results and write-up | Gagan writes; Claude checks the numbers |

Nothing merges without Gagan's review.

## Risks

| Risk | Response |
| --- | --- |
| Agents never find the bait | Tested first, at Gate 1 |
| Test runs cost too much | Estimate as 30 × the average cost in phase 1; use a cheaper model if needed |
| The model refuses to attack the test site | Choose an agent that supports authorised testing; count refusals |
| Other work needs the time | Pause at a gate, where the work already stands alone |
| Scope grows | Nothing from the "later" list before Gate 2 |
| Clewless adds the same feature | The published experiment is still new work |

## First session

1. Install Docker and start Juice Shop locally.
2. Create the repository with a README holding the first paragraph of the brief.
3. Write `generate_maze(seed, size)` and print one maze in the terminal.
