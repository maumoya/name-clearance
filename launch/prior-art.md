# Prior art and outside review

Read 2026-12-20. Seven similar skills and tools; none covers company name, DBA, patents, real-world use and a
website plan together.

| Name | Link | What it does well | What it lacks |
|---|---|---|---|
| brand-name-checker | https://skills.sh/luongnv89/skills/brand-name-checker | Quick domain and handle sweep | No trademark method, no company-name or real-use check |
| checkname | https://skillsmp.com/skills/nvk-checkname-claude-plugin-skills-checkname-skill-md | Many handles and registries in one run | A failed lookup can read as available |
| Namera | https://github.com/siddmax/Namera | Hard filters by business type | Filters drop names before any trademark look |
| dibs | https://github.com/avigoldman/dibs | Failed lookups do not count against a name; suggests alternatives | Suggested names are not screened to the same depth |
| chktm | https://github.com/nickschuetz/chktm | Risk tier by trademark class overlap; diff between two runs | Trademarks only |
| trademark-search | https://claudemarketplaces.com/skills/dylanfeltus/skills/trademark-search | Guided trademark search | Trademarks only |
| name-clearance-verdict | https://apify.com/shane_reich/name-clearance-verdict.md | Never shows a pass when a trademark source failed | Paid actor; no company name, DBA or real-use check |

**Gate 0:** this skill helps a founder choosing between 1 to 3 names see every place a name can collide, better
than the single-area checkers above because it never turns a failed or missing check into a green light.

## The description the owner saw (2026-12-20)

You give it 1 to 3 brand names plus what the business does and where. It screens each name across domains, state
company name, DBA, trademarks, patents, logos and slogans, handles and app stores, and real unregistered use, and
adds a website plan (registrar and hosting cost against the business's needs). Output: one traffic-light table per
name, a verdict, a top pick and a "not checked" list. It never buys, registers or files anything, and it is
screening only, not legal advice.

## Outside review (council of ten model seats, 2026-12-21)

Decision: make this the skill that never gives a false green.

## Adopted

- Fail closed: four states (conflict, review, no hit in listed searches, not checked); only a valid, complete
  response counts as "no hit"; every check is logged with its address and time.
- Honest domains: the IANA bootstrap first; an unsupported ending is "not checked"; a missing record is "no
  record", never "available to buy".
- One confusable-variant list (sound-alikes, look-alikes, plurals, spacing) reused in every search, tested on
  labeled pairs.
- Guided trademark review: mark, owner, status, goods and date; goods compared, not only classes.
- Real-world use probes: app store, Hacker News, GitHub, npm, PyPI, plus dated web-search links.
- A coverage ledger: what was searched and what was skipped.
- A gated verdict: only a trademark or real-use conflict rules a name out; any unchecked area makes the verdict
  provisional. Tested over every combination of results.
- Website plan priced over 36 months from dated pages; a missing or old price is unverified.
- From the prior art: a failed lookup never counts as a pass (dibs, name-clearance-verdict); risk by goods overlap
  (chktm).

## Rejected

- A 0 to 100 score: it hides which area failed.
- Hard filters by business type (Namera) and early exit on a taken handle: a handle alone cannot rule out a name.
- Suggesting alternative names (dibs): an unscreened suggestion looks like a recommendation.
- Watch mode and diffs between runs (chktm): later, not in the first release.
- Automated trademark scraping: the official search pages are read by hand, with the record noted.
- Three claims in the review were wrong and were not used: a bulk domain endpoint, a patent tool named as a
  trademark source, and getting past a CAPTCHA.
