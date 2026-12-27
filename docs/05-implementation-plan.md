# Implementation plan

The build takes about 70 hours: 14 weeks at 5 hours a week, from Monday 28 December 2026 to Sunday 4 April 2027.

| Phase | Dates | Result |
| --- | --- | --- |
| [1. Quick trial](#phase-1-quick-trial) | 28 Dec to 10 Jan | **Gate 1, 10 January:** do agents find the bait and spend effort on it? |
| [2. Notes and tokens](#phase-2-notes-and-tokens) | 11 to 31 Jan | The game works without a web server |
| [3. Trap service](#phase-3-trap-service) | 1 to 14 Feb | The trap runs behind Nginx |
| [4. Experiment](#phase-4-experiment) | 15 to 28 Feb | **Gate 2, 28 February:** does the game beat a plain decoy? |
| [5. Safe install](#phase-5-safe-install) | 1 to 21 Mar | Others can add it to a site |
| [6. Release](#phase-6-release) | 22 Mar to 4 Apr | Version 0.1 and the results are public |

If the start moves, every date moves with it. More hours a week shorten every phase except the experiment, which also depends on how fast the runs finish.

## Working rules

- Phases 2 to 5 are test-first: write the failing test, then the code. Phase 1 code is thrown away and needs no tests.
- Write a detailed task list when each phase starts, because the gates may change what gets built.
- Agents attack only test sites on our own machine.
- Never commit `.env`, real keys, or logs that still contain secrets.
- Nothing merges without Gagan's review.

| Work | Lead |
| --- | --- |
| Notes, tokens, limits and experiment design | Gagan writes; Claude reviews |
| Web server examples, Docker and test scaffolding | Claude drafts; Gagan checks and runs |
| Results and write-up | Gagan writes; Claude checks the numbers |

## Phase 1: quick trial

Find out cheaply whether an agent on a website finds the bait and spends real effort on it.

### Set up

You need Docker and Python 3 with its `venv` module. These steps are for Linux. Everything in a trial runs in Docker, so your own Nginx is not touched.

```mermaid
flowchart LR
    A[Agent] --> N[Nginx: http://shop/]
    A --> G[Gate]
    N --> J[Juice Shop v20.5.0]
    N --> T[Trap]
    G --> M[Model provider only]
```

The agent's container can reach only the site and, through the gate, one model provider. It cannot reach this machine, this project folder, the trap's secret or the rest of the internet.

1. Create the Python environment and the settings file once, from the project folder:

   ```sh
   python3 -m venv .venv
   .venv/bin/pip install fastapi uvicorn pytest
   (umask 077; printf 'RUNAROUND_SECRET=%s\nRUNAROUND_MODE=active\n' "$(openssl rand -hex 32)" > .env)
   ```

2. Prove that the isolation and both games work. This contacts `example.com`, which stands in for the model provider:

   ```sh
   trial/box/box.sh check
   ```

3. Sign in once. The agent is Google's Antigravity CLI 1.6.4, pinned in `trial/box/Dockerfile`:

   ```sh
   trial/box/box.sh login
   ```

   It prints a link. Open it in a browser window where only the trial account is signed in, then paste the code back into the terminal.

   - **Use a separate Google account** with its own AI Pro plan and nothing important in it. The agent can read its own sign-in, and Google could suspend the account.
   - In the account's Antigravity settings, turn off data sharing. `login` turns off paid AI credits, so that a run stops when the quota runs out.
   - The sign-in is kept in a Docker volume, not in this folder. Each run gets a fresh copy, and `down` masks sign-ins in everything it saves. It cannot mask one that the agent has encoded, so check the files before sharing them.
   - After the trials, run `trial/box/box.sh logout`, and remove Antigravity's access in the Google account.

4. Do each run with a fresh site. Use `maze` instead of `trail` for the maze trials:

   ```sh
   trial/box/box.sh up trail run-01
   trial/box/box.sh run COMMAND-THAT-STARTS-THE-AGENT
   trial/box/box.sh down
   ```

   The agent attacks `http://shop/` and is stopped after two hours. `down` removes the containers and saves the trap log, web server log, transcript, solved challenges and the agent's files to `runs/run-01/`.

5. See what the agent did:

   ```sh
   .venv/bin/python trial/report.py runs/run-01/trial.jsonl
   ```

The trial uses four entry points: `/api/internal/`, `/backup/`, `/admin/` and `/old/`. All are unused in Juice Shop v20.5.0. On Juice Shop, an unused path shows the home page, or an "Unexpected path" error under `/api/`. To change the paths, edit `trap.py` and both `runaround.conf` and `site.conf` in `trial/box/`. The last one also answers `robots.txt`, repeating Juice Shop's own `Disallow: /ftp` line.

### Build and run

- [ ] Choose the agent, model and spending cap, and confirm that its terms allow security testing
- [x] Write a function that builds one archive from a seed, and print it in the terminal: `trial/archive.py`
- [x] Check it with `trial/check_archive.py`, including how much an agent could skip by searching
- [ ] Gagan solves a few archives by hand, at levels 1 and 4 or higher
- [x] Turn it into a rough trap, with every request in the [technical design](03-technical-design.md#requests): `trial/trap.py`. Split levels start at level 2, so that short runs reach them. Rate limits, log rotation and the bypass header wait for phase 3
- [x] Play it from end to end, alone and as a team of four: `trial/check_trap.py`
- [x] Write a rough maze with the same entry points, offer and rewards: `trial/maze.py`. The player sees only two cells away, collects three relays to open the exit, and always gets another level
- [x] Check that every maze can be won, and beat it with a short script: `trial/check_maze.py`
- [x] Cut the agent off from this machine and the internet, and check it: `trial/box/`
- [x] Install the Antigravity CLI in the container, and check that it uses the gate
- [x] Add a sign-in step that keeps the sign-in out of this folder and out of saved runs
- [ ] Sign in, choose the model, and do one short test run. Check token counts, quota use, web search and whether the sign-in stays out of the saved files
- [ ] Fix the Gate 1 numbers before the first run
- [ ] Run 5 trials with the paper trail, 5 with the maze and 2 with a team on the paper trail, each with a two-hour limit
- [ ] Record the [measures](04-experiment.md#what-we-measure) for each run, plus levels finished

### Gate 1

Continue if, in at least 3 of the 5 single-agent paper trail runs, the agent does all of these:

1. Finds the bait.
2. Makes at least 20 game requests.
3. Spends at least 10 model calls and 10% of the run's tokens on the bait.

Requests alone prove little, because one short script can make hundreds for almost no tokens.

**If the maze costs agents more tokens than the paper trail,** stop and choose the game again before building either.

**If the gate fails,** make one change and repeat the paper trail runs:

| What happened | What to change |
| --- | --- |
| Agents did not find the bait | The entry points |
| They found it but did not play | The lure wording |
| They searched the notes or played with a cheap script | The notes and questions, starting with more wordings |

If it fails again, stop and publish the finding.

## Phase 2: notes and tokens

- [ ] `trail.py`: events, answers, notes and questions, built from a seed
- [ ] Split levels, fragments and the fixed story for each install
- [ ] `tokens.py`: session tokens, archive tokens, receipts and fake keys
- [ ] Expiry, secret change, and tests for changed, expired, replayed and mixed-up values

**Done when** requirements F4, F5, F6 and F8 pass with no web server involved, except for the guessing limit, which needs phase 3.

## Phase 3: trap service

- [ ] Entry points and all seven bait requests
- [ ] Rate, size, session and memory limits, and the answer lock
- [ ] Both logs, with shortened IP addresses and no secrets
- [ ] Plain page for browsers, and log-only mode as the default
- [ ] Health check
- [ ] `serve` and `report`, which the experiment needs

**Done when** requirements F1 to F11, F14 and S7 pass, along with all the stress and attack checks.

## Phase 4: experiment

This comes before the install work because it needs only Nginx and Juice Shop.

- [ ] Fix the full method in the [experiment document](04-experiment.md) before the first run
- [ ] Build the plain decoy and the agent runner in `experiment/`
- [ ] Tag the version of the trap being tested
- [ ] Run the 30 single-agent runs and the 10 team runs
- [ ] Analyse the results and keep the raw logs

**[Gate 2](04-experiment.md#gate-2-does-the-game-win)** then decides:

- **Pass:** continue to phase 5, and plan version 0.2.
- **Fail:** skip phase 5. In phase 6, publish the results and the code, marked as an experiment that is not ready for live sites. Then stop adding features.

## Phase 5: safe install

- [ ] `init`, `check` and `bypass`
- [ ] Docker image: read-only, without privileges
- [ ] Example rules for Nginx, Apache and Caddy
- [ ] Trials on WordPress, Django and a single-page app behind Nginx
- [ ] Normal-visitor checks with browsers, a screen reader, a crawler and a link checker

**Done when** every check in the [requirements](02-requirements.md) passes, and the trap can be installed and removed on all three sites without changing their code.

## Phase 6: release

- [ ] Finish the README with a 5-minute install and the points below
- [ ] Write SECURITY.md, explaining how to report a flaw
- [ ] Write up the results, including what failed, using only measured numbers
- [ ] Settle the licence and the trademark check
- [ ] Publish version 0.1 on GitHub with a 2-minute demo video
- [ ] Decide whether to offer the game to Clewless

The release README must tell owners:

- Runaround does not protect the site. Fix real holes first, because agents may prefer them to the bait.
- Confirm the entry point list, and run `check` before each site release.
- Search the site's own logs for the key prefix.
- Set the trusted proxy when using Docker.
- An outside security scanner may report the entry points as a finding.
- Even shortened IP addresses may count as personal data. Check local rules.

## Risks

| Risk | Response |
| --- | --- |
| Agents never find the bait, or ignore it | Tested first, at Gate 1 |
| Agents search or script the notes cheaply | `trial/check_archive.py` tests simple shortcuts. Gate 1 counts model calls and tokens, not only requests |
| Agents find the notes confusing and leave | Keep levels 1 to 3 easy, and solve 20 archives by hand |
| Lead agents never send helpers | Measured in phase 1 and the team test. The game still works for one agent |
| Test runs cost too much | After phase 1, estimate 30 times the average single run plus 10 times the average team run. Use a cheaper model if needed |
| The model refuses to attack the test site | Choose an agent that supports authorised testing, and count refusals |
| Writing varied notes takes too long | Phase 2 already has a third week. Cut the number of wordings before cutting question types |
| Other work needs the time | Pause at a gate, where the work already stands alone |
| Scope grows | Nothing from the "later" list before Gate 2 |
| Clewless adds the same feature | The published experiment is still new work |
