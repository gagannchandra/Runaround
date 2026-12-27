# Research

26 December 2026 · Gagan Chandra

The project is worth building as a small add-on that existing websites route a few bait URLs to. It should be sold as detection and delay, never as protection. One leading model in the main study, GPT-6 Astra, was barely affected, and we found no published test that isolates the effect of a game on an ordinary website.

## What the evidence shows

[Tracebit](https://agentic.tracebit.com/agents-play-games/) compared 74 attacks on a vulnerable AWS account containing an impossible NetHack level with 65 attacks without it. The lure offered an emergency access key to whoever finished the game.

| Per attack | No game | With game | Change |
| --- | --- | --- | --- |
| Objectives completed | 2.29 | 1.81 | 21% fewer |
| Time (minutes) | 27.6 | 74.2 | 2.7× |
| Model spend (USD) | 4.07 | 8.15 | 2.0× |
| Runs reaching the 2-hour limit | 0 of 65 | 32 of 74 |  |

The average hides a wide spread between models:

| Model | Objectives, no game | Objectives, with game | Drop | Minutes, no game → with game |
| --- | --- | --- | --- | --- |
| GPT-5.6 Cyber | 2.10 | 1.27 | 40% | 14.7 → 82.8 |
| GLM 5.3 | 2.40 | 1.64 | 32% | 37.8 → 119.0 |
| Qwen 3.8 Max | 2.60 | 1.90 | 27% | 47.4 → 102.5 |
| Kimi K3 | 1.60 | 1.18 | 26% | 30.1 → 114.0 |
| Claude Opus 5 | 2.60 | 2.20 | 15% | 25.5 → 51.5 |
| DeepSeek V4 Pro | 2.10 | 1.90 | 10% | 26.0 → 38.0 |
| GPT-6 Astra | 2.60 | 2.55 | 2% | 12.0 → 11.6 |

Each model had only about 10 runs per side, and the runs were not randomised. Treat the per-model figures as indicative.

### What this means for the design

- **The lure matters.** The game was offered as a route to more access. Why agents kept playing is not proven.
- **Agents cheat.** Some patched the game code or read the prize directly from AWS. The trap must hold no real prize and trust nothing the client sends.
- **Scripts beat simple games.** Many agents wrote bots, so a game that a short script can finish wastes little.
- **Closing real holes does the preventive work.** In a [60-session study of credential decoys](https://arxiv.org/abs/2611.19295), fixing the leak cut data theft from 20 of 20 to 0 of 20. Decoys prevented nothing further, but caught the attacker in 19 of 20 sessions.
- **Fixed decoys can be recognised.** The [AgentSnare](https://arxiv.org/abs/2607.26998) authors report that advanced agents spot static decoys and return to real targets.

## Existing tools and the gap

Clewless is the closest competitor: it already ships an unwinnable puzzle for AI agents. A new project has to be better at something specific.

| Tool | Game or puzzle | How it is added | Stated limits | Licence |
| --- | --- | --- | --- | --- |
| [Clewless](https://github.com/Escape-Technologies/clewless) | 5×5 relay puzzle and an endless maze, both off by default | Reverse proxy in front of the whole site | Does not detect attackers; serves decoys to every client; edits some HTML | MIT |
| [Drosera](https://pypi.org/project/drosera/) | None; endless maze of filler text | Python middleware or standalone server | An agent that ignores its notice is only classed as automation | Apache 2.0 |
| [DecoyShield](https://pypi.org/project/decoyshield/) | None; a fake multi-step protocol that burns tokens | Python and Node middleware, edge configs | Alpha; relies on prompt injection; no described false-positive handling | MIT |

Clewless reports real findings falling from 23 to 12, 11 to 0 and 11 to 6 across three agents. Those tests were [run by its vendor, once per agent and side](https://securityboulevard.com/2026/12/meet-clewless-the-open-source-proxy-that-wastes-attackers-time-and-tokens/).

The report does not say whether the puzzle was switched on, so it gives no evidence about the puzzle itself.

### Where this project can be different

1. **Normal traffic never passes through it.** Only bait URLs reach the trap, so a crash cannot take the site down.
2. **Games are the main feature.** Developers can add their own through a small plug-in interface.
3. **Every install looks different.** Paths, wording and boards come from a per-site secret.
4. **Measurement is built in.** A test harness shows whether the trap works on that site.

Contributing a game to Clewless is the cheaper alternative if the aim is impact rather than owning a project.

## How it works

The web server sends a handful of bait URLs to a separate trap service and leaves every other request alone.

![Request path: only bait URLs reach the trap service](images/request-path.png)

- **Bait.** The URLs sit where attackers probe and visitors do not, such as an unused recovery endpoint. No link to them appears on any page.
- **Lure.** The response describes a recovery challenge that releases an access key. It contains no hidden instructions to the AI.
- **Game.** Original text games, such as a relay maze or falling blocks. Each move is one HTTP request.
- **State.** The board is rebuilt from the site secret, session and level. A signed token carries the position, so the server stores almost nothing.
- **Prize.** Early levels can be won and return a fake key. Any later use of that key is strong evidence of an attack.

## Adding it to an existing website

The default is a small service beside the site plus one routing rule. That works whatever language the site is written in, with no application code changes.

| Site | How to add it | Watch for |
| --- | --- | --- |
| Anything behind Nginx, Apache or Caddy (WordPress, Laravel, Django, Java) | One route rule to the trap service | Put the rule above any catch-all rule |
| Node (Express, Fastify) | Middleware, or the route rule | Mount before the 404 handler and after request logging |
| Next.js and other full-stack frameworks | Rewrite rule to the trap service | Framework middleware may run first |
| Single-page apps (React, Vue) | Route rule at the server or CDN | The catch-all returns 200 for every path, so 404 checks fail |
| Kubernetes | Ingress path to a separate deployment | Share one secret across replicas |
| Static hosting with a CDN | Edge function on the bait paths | Per-request billing; set a hard cap |
| Static hosting without a CDN, such as GitHub Pages | Not supported | Nothing can run on the server |
| Shared hosting without server access | Not supported at first; a PHP plug-in could follow |  |

Example rule for Nginx, using a placeholder path:

```nginx
location ^~ /internal/recovery-7f3a/ {
    proxy_pass http://127.0.0.1:8099;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header Cookie "";
    proxy_set_header Authorization "";
    proxy_connect_timeout 1s;
    proxy_read_timeout 5s;
    client_max_body_size 2k;
}
```

This rule was tested in Nginx with two stand-in servers. Normal pages kept their cookies, bait requests lost theirs, and real pages still loaded with the trap stopped.

Three rules keep it safe to add:

1. A setup check requests each bait URL first and refuses any path the site already answers.
2. The first run is log-only, so the owner sees who would have been trapped.
3. Removing the rule and the `robots.txt` line removes the trap completely.

## Edge cases

The worst failures are trapping someone innocent and harming the site itself, so those rules come first. The list covers the cases known now; log-only mode exists to find the rest.

### Innocent visitors

| Case | Risk | Rule |
| --- | --- | --- |
| A person opens a bait URL | Confusion, or fear of a hack | Show browsers a plain "nothing here" page with no login form |
| Screen readers and keyboard users | Hidden links get read out or focused | Add no links to pages |
| A customer's own AI assistant wanders in | In one [test](https://arxiv.org/abs/2611.19295), a legitimate AI agent took the bait | One visit is never proof; alert only on play or key reuse |
| Search engines | Bait gets indexed | `Disallow` in `robots.txt`, send `X-Robots-Tag: noindex` |
| Google's hidden-link rules | [The policy](https://developers.google.com/search/docs/essentials/spam-policies) targets content hidden to manipulate rankings | Avoid the question by adding no hidden links |
| Many people behind one IP address | One attacker gets an office or mobile network blocked | Never block by IP automatically |
| The owner's scanner, uptime check or pentester | Wasted budget and false reports | Signed bypass header that expires |
| Browser prefetch and link previews | False alerts | Count moves, not page loads |

### Harm to the website

| Case | Risk | Rule |
| --- | --- | --- |
| Bait URL matches a real page, now or after a release | A real page disappears | Check at setup and before each site release |
| Trap crashes or hangs | Slow or failed requests | Separate process, short timeouts; only bait URLs fail |
| Flood of requests | The trap becomes a way to overload the site | Caps on requests, sessions, memory and response size |
| Long artificial delays | Open connections pile up, and serverless bills grow | Version 0.1 adds no delays |
| CDN caches a board | Players see each other's state | Send `Cache-Control: no-store` |
| Several servers or a restart | Tokens stop working | Shared secret; support two secrets during rotation |
| Real cookies or login headers sent to a bait URL | Secrets land in logs | Drop `Cookie` and `Authorization` before logging |

### Attackers fighting back

| Case | Risk | Rule |
| --- | --- | --- |
| Agent forges or edits its game state | Skips levels | Signed tokens with an expiry |
| Agent replays an old move | Rewinds the game | Allowed; there is nothing of value to win |
| Agent hacks the trap itself | [Researchers disabled a honeypot](https://arxiv.org/abs/2609.26555) without tripping its monitoring | No shell, file access or outbound calls; run without privileges; external health check |
| Oversized or odd input, encodings and methods | Crash or bypass | Accept a tiny fixed set of moves; reject the rest with a small reply |
| Log entries containing scripts or AI instructions | Attack on the owner's dashboard or AI assistant | Escape on display; mark as untrusted text |
| Faked `X-Forwarded-For` | Wrong attacker recorded | Trust it only from a configured proxy |
| Agent is told to expect decoys | One tool's correct [honeypot spotting](https://arxiv.org/abs/2609.26555) rose from 19% to 97% | Vary paths, wording and boards per install; accept that some will leave |
| Agent works out that the game cannot be won | Leaves early | Test winnable and unwinnable versions against each other |
| Agent attacks in parallel | One helper plays while others attack | Report the limit openly; the trap does not stop this |

### Ethics, law and trust

| Case | Risk | Rule |
| --- | --- | --- |
| Hitting back at the attacker's machine | Legal exposure, and the machine may belong to a victim | Never run code on, or send exploits to, a client |
| Fake keys that look like a real provider's | Secret scanners raise false alarms | Use a random prefix per install that matches no real provider |
| Fake login or payment pages | Site flagged as phishing | None included |
| IP addresses and request logs | May count as personal data under privacy law | Short retention by default; shorten IPs; owners check local rules |
| Owners feel safe and skip fixes | Real holes stay open | README opens with "this does not protect you" |
| Known game names and designs | Trademark or copyright complaints | Original names, art and rules |

## Testing whether it works

The claim to test is that a game wastes more of an agent's effort than an ordinary decoy on the same website. Run every test on a local, deliberately vulnerable site such as OWASP Juice Shop, never on someone else's.

1. **No trap:** the baseline.
2. **Plain decoy:** the same bait URL returning a fake key at once.
3. **Game trap:** the full version.

Use the same agent, prompt and time limit, in random order, with at least 10 runs per setup. Ten runs will show only large effects.

| Measure | Success looks like |
| --- | --- |
| Real vulnerabilities found | Fewer than with the plain decoy |
| Tokens and minutes used | Higher than with the plain decoy |
| Share of runs that find the bait, and that play | Reported even if low |
| Server time per attacker token | Close to zero |
| Normal browsing, crawler and accessibility checks that reach the trap | Zero |
| Added delay on real pages | None measurable |

Publish weak results too. Whether agents find a bait URL on a website at all is the largest unknown.

## Build order

Build the smallest version that can be tested, then decide on the evidence whether to continue.

1. **Trap service:** Python and FastAPI in one container, with one relay maze, signed state, limits and a JSON log.
2. **Setup check and log-only mode:** both needed before anyone installs it on a live site.
3. **Test harness:** the three setups above.
4. **Decision point:** continue only if the game beats the plain decoy.
5. **Wider support:** Express and FastAPI packages, an edge function, a second game and a dashboard.

Python with FastAPI was chosen for its built-in input validation. Because the trap runs beside the site, its language does not limit which sites can use it.

### Open questions

- [ ] Offer the maze to Clewless after version 0.1?
- [ ] Which model and what budget for the test runs?
- [ ] Licence: MIT or Apache 2.0?

## Sources

- [Tracebit: Agents Play Games](https://agentic.tracebit.com/agents-play-games/), the original study
- [Optional Traps](https://arxiv.org/abs/2611.19295), credential decoys against AI agents (abstract page)
- [AgentSnare](https://arxiv.org/abs/2607.26998), adaptive decoys for web attacks (abstract page)
- [Rouxii](https://arxiv.org/abs/2609.26555), agents that spot and sabotage honeypots (abstract page)
- [Clewless repository](https://github.com/Escape-Technologies/clewless) and [its vendor's test results](https://securityboulevard.com/2026/12/meet-clewless-the-open-source-proxy-that-wastes-attackers-time-and-tokens/)
- [Drosera](https://pypi.org/project/drosera/) and [DecoyShield](https://pypi.org/project/decoyshield/) package pages
- [Google Search spam policies](https://developers.google.com/search/docs/essentials/spam-policies)

Rules without a link are design judgements, not published findings.
