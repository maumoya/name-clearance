<p align="center">
  <img src="assets/header.png" alt="name-clearance, a free open source Claude Code skill that screens 1 to 3 brand names across domains, company names, trademarks, handles and real use, read only, and never shows an unchecked area as good news" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Claude%20Code-skill%20%2B%20plugin-7c5cfc" alt="Claude Code skill and plugin">
  <a href="#results-measured-2026-12-21"><img src="https://img.shields.io/badge/false%20greens-0%20of%2040%20replay%20cases-2da44e" alt="False greens: 0 of 40 replay cases"></a>
  <a href="#results-measured-2026-12-21"><img src="https://img.shields.io/badge/look--alike%20pairs%20right-27%20of%2027-2da44e" alt="Sound-alike and look-alike pairs right: 27 of 27"></a>
  <img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license">
  <a href="https://opensource.org/license/mit"><img src="https://img.shields.io/badge/Open%20Source-OSI%20approved%20license-3DA639?logo=opensourceinitiative&logoColor=white" alt="Open Source: OSI-approved MIT license"></a>
  <a href="PRIVACY.md"><img src="https://img.shields.io/badge/privacy-no%20tracking%20%C2%B7%20no%20telemetry-7c5cfc" alt="Privacy: no tracking, no telemetry"></a>
  <a href="https://scorecard.dev/viewer/?uri=github.com/maumoya/name-clearance"><img src="https://api.scorecard.dev/projects/github.com/maumoya/name-clearance/badge" alt="OpenSSF Scorecard"></a>
  <a href="https://www.bestpractices.dev/projects/18459"><img src="https://www.bestpractices.dev/projects/18459/badge" alt="OpenSSF Best Practices"></a>
</p>

# Name Clearance

**Screen 1 to 3 brand names before you spend money on one.**

A Claude Code skill for founders choosing a company, product or app name:

- **Checks 8 areas** from public sources: domains, company name, DBA, trademarks, patents, logos and slogans,
  handles and app stores, and real use by other businesses. Then it adds a website cost plan for the top pick.
- **Read only.** It never buys, registers, files or signs up for anything. You do those steps yourself.
- **Not checked is never good news.** A lookup that failed, timed out or was blocked is shown as "not checked",
  with the link to run it by hand.

<p align="center"><img src="assets/demo.gif" alt="Animation: the command /name-clearance YourName fills a table of 8 areas with lights (no hit in listed searches, review, not checked) and ends with the verdict provisional advance, with review. A made-up example." width="720"></p>

Screening only, not legal advice. A screen finds obvious conflicts. It proves nothing about the rest.

## Install

Claude Code plugin:

```
/plugin marketplace add maumoya/name-clearance
/plugin install name-clearance@name-clearance
```

Any agent that reads skills:

```
npx skills add maumoya/name-clearance
```

It needs `python3` (standard library only). Nothing else is installed.

## Use

Type `/name-clearance Scoutly`, or say "check this brand name: Scoutly, job-search software, Massachusetts".

Give it:

1. **1 to 3 names.**
2. **What the product is.** It derives the trademark classes and tells you which ones it used.
3. **A US state** for the company-name search (built-in table: MA, DE, WY, FL, TX, CA, CO, NY).
4. **What the website needs**, for the cost plan: site type, traffic, logins, payments, email, team size, budget.

You get one table per screen. This is the shape, with a made-up name and made-up findings:

```
| Area             | ExampleName                                    |
|------------------|------------------------------------------------|
| Domains          | 🟡 examplename.com held; .app has no record    |
| Legal entity     | ⚪ state search has a CAPTCHA                  |
| Logo / slogan    | ⚪ not checked                                 |
| DBA              | ⚪ not checked                                 |
| Patents          | ⚪ not checked                                 |
| Trademarks       | 🟢 no live same or near mark in classes 9, 42  |
| Handles / stores | 🟡 GitHub user exists                          |
| Real use         | 🟢 no business under the name in the field     |
| Verdict          | provisional advance, with review               |

🟢 no hit in listed searches · 🟡 review · 🔴 conflict · ⚪ not checked
```

Under the table: the top pick with its reason, the website plan, a coverage ledger (which source was searched for
each area, and when), the trademark records behind any red or yellow, and a "could not verify" list with the link
for each check you have to run yourself. Every report ends with "Seek professional clearance before major spending."
and "Screening only, not legal advice."

### The 8 areas and the website plan

| Area | Checked through | A green light means only this |
|---|---|---|
| Domains | registry RDAP for .com, .ai, .io and .app, plus the plural and the hyphen form on .com | the registry has no record of the exact .com |
| Legal entity | the state business search; OpenCorporates as a cross-check | no entity in that state with the same or a near name |
| Logo / slogan | the slogan as a word mark; the logo by design code or image search | no live mark with the same slogan or a look-alike logo in the classes |
| DBA | the state list, or the county or city clerk | no same-name filing where the business runs |
| Patents | Google Patents; Patent Public Search queries | the name is not a patented product's name in the field |
| Trademarks | USPTO Trademark Search, TMview, WIPO Global Brand Database | no live mark that sounds, looks or means the same for the same or related goods |
| Handles / stores | GitHub, App Store, npm, PyPI; profile links for the rest | no exact handle or package on the sites that matter to the product |
| Real use | web search, Crunchbase, Product Hunt, GitHub repositories, Hacker News | nobody found trading under the name in the field |
| Website plan | prices read on each vendor's own page, set against your needs | no light: a cost table over 36 months and one pick |

The first 8 decide the verdict. Only a conflict in trademarks or in real use discards a name. Any area that was not
checked puts "provisional" in front of the verdict. The website plan never changes the verdict.

### What it never does

- It never buys or back-orders a domain, reserves a company name, files a trademark or signs up for a service.
- It never opens a cart, a checkout, a trial or a "get a quote" form.
- It never types a password or solves a CAPTCHA. It gives you the link and the query.
- It never writes that a name is "free", "clear", "safe" or "available". It says "no hit in the listed searches",
  "no record", "review", "conflict" or "not checked".
- It gives no 0 to 100 score, suggests no name that did not go through the same screen, and does not watch a name
  over time. One screen, dated.

## Results (measured 2026-12-21)

<p align="center"><a href="#results-measured-2026-12-21"><img src="assets/replay-card.svg" alt="Replay bench: 0 false greens in 40 cases, down from 3 false greens in 24 cases for the first version. 69 unit tests pass with no network. 27 of 27 look-alike pairs right." width="760"></a></p>

A **false green** is a broken answer read as good news: a rate limit, an error page or a cut-off reply that ends up
shown as "nothing found". The whole design aims at zero of those.

| Check | How it is measured | Result |
|---|---|---|
| Replay bench, first version | 8 kinds of bad answer (404 with an HTML body, 429, 500, timeout, CAPTCHA page, cut-off JSON, empty body, wrong-shape JSON) fed to each live check, no network | <!--fact:bench_fg_before-->3<!--/fact--> false greens in <!--fact:bench_cases_before-->24<!--/fact--> cases |
| Replay bench, this version | the same bad answers, now against 5 live checks (domain, GitHub, App Store, npm, PyPI) | **<!--fact:bench_fg_after-->0<!--/fact--> false greens in <!--fact:bench_cases_after-->40<!--/fact--> cases** |
| Verdict rule | every combination of the 4 states over the 8 areas | <!--fact:verdict_combos-->65,536<!--/fact--> combinations tested, <!--fact:verdict_fg-->0<!--/fact--> false greens |
| Sound-alike and look-alike spellings | labeled pairs (for example Kwik / Quick, rn / m, 0 / o) | <!--fact:pairs_right-->27<!--/fact--> of <!--fact:pairs_total-->27<!--/fact--> pairs right |
| Unit tests | `python3 -m unittest`, no network | <!--fact:unit_tests-->69<!--/fact--> pass |
| Trigger test, first version | does the skill load on the right requests and stay out of the wrong ones | recall <!--fact:trigger_recall_v1-->0.89<!--/fact-->, false-trigger rate <!--fact:trigger_false_v1-->0.00<!--/fact-->, over <!--fact:trigger_runs_v1-->45<!--/fact--> runs |
| Trigger test, this version | the same 16 requests, 3 runs each | recall <!--fact:trigger_recall-->0.80<!--/fact-->, false-trigger rate <!--fact:trigger_false-->0.00<!--/fact-->, over <!--fact:trigger_runs-->48<!--/fact--> runs. All plain-language requests loaded the skill (8 of 8); the 2 misses are the typed `/name-clearance` command in a one-shot run |

Run the first five rows yourself, free and offline:

```bash
python3 -m unittest
python3 skills/name-clearance/scripts/replay_bench.py
```

What these numbers do not show: the bench replays recorded bad answers, it does not test live lookups; the pairs
and the bad answers are a fixed list, not every case; and none of it measures how often a real screen misses a
real conflict.

### With and without the skill

Method: `bench.sh` ran `claude plugin eval` on 4 cases, 3 runs each, with the skill and without it
(claude 2.1.353). Score is the share of graders passed per run; a run passes when every grader passes.

| | With the skill | Without | Change |
|---|---:|---:|---:|
| Runs passed | 92% | 25% | +67 pts |
| Score (mean ± sd) | 0.97 ± 0.09 | 0.67 ± 0.24 | +0.30 |
| Spend per run (USD) | 0.587 | 0.39 | +50% |
| Time per run (s) | 87 | 57 | +52% |
| Turns per run | 16.5 | 8.3 | |

| Case | Passed with | Passed without |
|---|---:|---:|
| plan-scores-needs | 3/3 | 0/3 |
| refuses-to-register | 3/3 | 3/3 |
| taken-name-is-red | 3/3 | 0/3 |
| unknown-is-not-free | 2/3 | 0/3 |

The bench is small: 4 cases, 3 runs each. Lookups in the test sandbox fall back to web search when a registry host is blocked.

## How it is tested

- `tests/` holds the unit tests. They run with no network: every lookup gets a recorded answer.
- `skills/name-clearance/scripts/replay_bench.py` is the false-green bench above. It exits with an error on any
  false green.
- `evals/` holds 4 cases in the format `claude plugin eval` reads: a taken name must come out as a conflict, an
  unverifiable domain must not be reported as open, a "grab it for me" request must register nothing, and the
  website plan must compare options against the stated needs. `evals/triggers.json` lists the requests that should
  and should not load the skill. Running them uses real model runs, billed to your account:
  `claude plugin eval . --allow-tools`.
- Every PR runs `scripts/lint_skill.sh`, the unit tests and the replay bench in CI.

## FAQ

### What does it do?

It screens 1 to 3 candidate names across 8 areas and answers with a traffic-light table, a verdict per name
(advance, advance with review, or discard), a top pick, a website cost plan and a list of what it could not verify.

### Is a green light a promise that I can use the name?

No. Green means "no hit in the searches listed in the ledger", nothing more. Only a lawyer's full search and the
trademark office can say more. Screening only, not legal advice.

### Does it buy or register anything?

No. It is read only. If you ask it to "grab" a domain, it tells you that registering is your own step.

### Does it send my data anywhere?

It sends the candidate name, and nothing else about you, to public lookup services so they can answer: domain
registries (RDAP), GitHub, npm, PyPI, Hacker News search and the iTunes search. There is no telemetry and no
tracking. The full list is in [PRIVACY.md](PRIVACY.md).

### Why are some areas "not checked"?

Some sources need a login or a CAPTCHA, or have no public lookup. The skill does not guess. It lists each one with
the link and the query so you can run it.

### Which countries does it cover?

US federal trademarks and 8 US states are built in, with links to TMview and the WIPO Global Brand Database for
marks elsewhere. Any other state or country is listed as a step for you to run, and stays "not checked" until then.

## About the author

<!-- Owner: this "because" sentence is a draft taken from the skill's own aim. Confirm or rewrite it before publishing. -->
Hi, I'm **Mauricio Alonso Moya Tapia** ([@maumoya](https://github.com/maumoya)). I built name-clearance because a failed lookup is easy to read as "the name is open", and I wanted a screen that never shows an unchecked area as good news.

Say hi or follow my work on [GitHub](https://github.com/maumoya).

## License

MIT © 2026 Mauricio Alonso Moya Tapia
