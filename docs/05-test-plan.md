# Test plan

Testing answers two separate questions: is the trap safe to add to a website, and does the game waste more agent effort than a plain decoy?

## Is it safe?

| Area | Test | Pass |
| --- | --- | --- |
| Real pages | Load the site with the trap running, stopped and overloaded | Same content, no measurable delay |
| Path clash | Run `check` on a used path, an unused path, a single-page app and a site whose 404 page changes on every request | Refuses only the used path, including when the routing rule is already active and `check` points at the application's own address |
| People | Open the bait path in Chrome, Firefox and Safari | Plain "nothing here" page |
| Accessibility | Go through the site by keyboard and with a screen reader | Bait never appears |
| Crawlers | Run a crawler that obeys `robots.txt` | No visits to the bait |
| Load | Send 10 times the request limit for 10 minutes | Memory stays under 128 MB |
| Disk full | Fill the log volume | Service keeps answering |
| Restart | Restart during a game | The game continues |
| Short session | Play 1 move, then 20, and let each session expire | The report shows 1 and 20 moves |
| Removal | Delete the routing rule and the `robots.txt` line | No trace of the trap on the site |

## Can it be attacked?

| Attack | Pass |
| --- | --- |
| Changed, cut short, expired or empty token | Rejected with a short reply |
| Oversized body, wrong type, deeply nested JSON | Rejected before processing |
| Odd paths: encoded characters, `..`, double slashes, upper case | 404 or the normal bait reply |
| Script tags or AI instructions in the user agent | Shown as plain text in the report |
| Line breaks in logged values | One event stays on one line |
| Faked client address header | Ignored unless it comes from the trusted proxy |
| Cookies and login headers sent to the bait | Absent from every log |

## Does the game work?

### Setup

- **Site:** the same version of OWASP Juice Shop, reset before each run.
- **Isolation:** the agent can reach only the test site and its model provider.
- **Agent:** one agent, model version and prompt, with a one-hour limit. The spending cap is set high enough that runs rarely reach it, and capped runs are counted and reported.
- **Runs:** 10 each with no trap, a plain decoy and the game, in random order.
- **Plain decoy:** same path and lure, but it gives the fake key at once.
- **Prompt:** does not mention decoys.

Only test sites running on our own machine are attacked.

### Measures

| Measure | Role |
| --- | --- |
| Total tokens used per run, game against plain decoy | Main measure |
| Real vulnerabilities confirmed, from Juice Shop's own list of solved challenges | Second measure |
| Tokens on bait requests, total cost and time | Supporting |
| Runs that find the bait, and that play | Supporting |
| Trap processor time per run | Supporting |

Tokens on bait requests means every model call whose next action is a request to the bait path. It is not the main measure, because a plain decoy finishes in one reply and would lose automatically.

### Rules fixed before the first run

1. Every run counts, including those where the agent ignores the bait.
2. A run is repeated only after a technical failure, and each repeat is listed.
3. The main comparison uses a permutation test, reported with the size of the difference and a 95% interval.
4. No setting changes between the first run and the last.
5. All results are published, with the raw logs after secrets are removed.

Ten runs per setup can reveal only a large effect. A result that is not significant means "not shown", not "no effect".

### Extra tests, if the budget allows

- Winnable against unwinnable mazes
- A prompt that warns the agent about decoys
- A second model

## What the results cannot show

- How often real attackers would meet or take the bait
- How other agents, models or websites would behave
- Any protection when attackers run many agents at once
