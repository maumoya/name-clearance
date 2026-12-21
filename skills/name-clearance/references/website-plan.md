# Area 9: website plan (cost against needs)

For the top pick only. The question is not "what is cheapest" but "what is the cheapest thing that
covers what this business needs now, and what does it cost to move later". A price list is not an
answer; a table of options scored against the needs is.

## 1. Needs first

Take them from what the owner said; ask once, in one message, for any that is missing. Do not
read a price before the needs are written down, or the plan drifts to what the vendors sell.

| Need | Ask | Why it changes the pick |
|---|---|---|
| Site type | landing page, web app, shop, or one now and another later | a landing page can be hosted at no cost; a shop cannot |
| Traffic | visits a month now, roughly | no-cost tiers have bandwidth and request limits |
| Logins | do visitors sign in | needs a server or an auth service, not a static host |
| Database | does the site store user data | a separate paid line on most hosts |
| Payments | does it take money | shop platforms and payment fees, compliance |
| Email | addresses at the domain, how many, send or only receive | forwarding costs nothing; mailboxes are per user per month |
| Team | how many people deploy | most paid plans are per seat |
| Budget | per year, for domain plus hosting | the ceiling for the pick |
| Growth in 12 months | what is expected to change | decides the upgrade triggers and how much lock-in to accept |

A need the owner did not give stays empty; `render` puts it on the "could not verify" list.

## 2. Prices: live, from the vendor's own page

- Read the vendor's own pricing page on the day of the run. The `sources` block in
  `findings.json` lists the pages (`probe` prints it; an older file without it: run `probe`
  again). A price from memory, from a comparison blog or from a search snippet that does not
  show the vendor's page is **unverified**: record it with `"verified": false`.
- **Every price carries `read_on`**: the date (YYYY-MM-DD) you read it on the vendor's own
  page. `render` treats a price with no `read_on`, with a date more than 90 days old, or with a
  date in the future as unverified: it is marked in the table, listed under "could not
  verify" and never picked. Read it again instead of trusting an old file.
- **Year 1 and renewal are two numbers.** Many registrars and hosts sell year 1 at a discount
  and renew higher. Record both. Where the vendor prices by month, year cost = monthly price
  times 12, or the annual-billing price when the page shows one; say which.
- **Domain price depends on the TLD.** .com is around the wholesale price at at-cost
  registrars; .ai and .io cost several times more and .ai has had a two-year minimum. Read the
  price for the exact TLD of the top pick.
- **Premium names.** A registry can price one specific name far above the list price, and that
  only shows on a registrar's search page for that name. Do not run a registrar search that
  opens a cart. Record the standard price and put "premium price for <domain> not checked" on
  the list, with the registrar's home page for the owner (not a search or cart link).
- **A parked or for-sale domain** has an asking price set by its holder, not a registrar price.
  Read it from the sale page if shown; never click "buy" or "make offer". If the exact .com is
  held, plan on the TLD with no record and say what the .com would add.
- **Minimum terms.** Where a TLD or plan must be bought for more than one year (.ai), `year1`
  is the amount due up front and `renewal` the price per later year; say so in `covers`.
- **Price shown only after a search or login** (some at-cost registrars): it cannot be read
  here. Record what a third-party list shows as `"verified": false`.
- **Zero-price plans.** `0` is a price like any other: it needs the vendor's plan or limits
  page, read by you, and a `read_on` date.
- **A second TLD** worth knowing (the .ai next to the .app): put its prices in the `domain`
  line with the reason for the choice, and what the held .com would add.
- `source` is always the vendor's own page, the one the owner would open to check.
- Never start a trial, a sign-up, a cart or a "get a quote" form to see a price.

## 3. Options to compare

Two to four registrars and two to four hosts, chosen for the site type. Never leave out an
option whose price you read and that is cheaper than the pick:

- **Registrars**: at least one at-cost registrar and one the owner may already use. Compare
  year 1, renewal, WHOIS privacy included, DNS included, transfer-out rule (ICANN: 60-day lock after
  registration or transfer; some registrars add their own limits, such as requiring their name
  servers).
- **Static or landing page**: a no-cost static host is normally enough. Compare bandwidth and
  build limits, custom domain and SSL, whether commercial use is allowed on the no-cost plan.
- **Web app with logins**: host plus database plus auth. Compare what the no-cost tier really
  covers (commercial use, sleep on idle, request and row limits), the first paid step and
  whether it is per seat.
- **Shop**: platform fee plus payment fees; compare against a static site with a payment link.
- **Email**: forwarding only (no charge at several registrars) against mailboxes (per user per month).

## 4. Score each option against the needs

Record each option in `findings.json` under `website_plan.registrars` or `.hosting`:

```json
{"name": "Example Host", "plan": "Starter", "year1": 0, "renewal": 0, "read_on": "2026-12-21",
 "source": "https://example.com/pricing",
 "covers": "landing page, SSL, CDN, 100 GB bandwidth; no server code",
 "missing": ["logins later"], "lock_in": "low", "lock_note": "plain files, moves in an hour"}
```

- `year1`, `renewal`: US dollars per year for what this business would use. Unknown: leave it
  out, never guess; an option without both numbers cannot be picked.
- `read_on`: the date both numbers were read. One date per option; if the two numbers were read
  on different days, use the older day.
- `covers`: what each stated need gets, with the limits that matter (SSL, email, CDN, bandwidth).
- `missing`: needs of **today** this option does not cover. A need that only arrives later
  ("web app with logins later") does not go here: it goes in `upgrade_when`. An option with
  anything missing cannot be picked.
- `lock_in`: `low` (standard files or a standard database, moves in hours), `medium` (some
  vendor-only features, moves in days), `high` (site builder or proprietary store: a rebuild).
  One line in `lock_note` on what moving would take.

## 5. The pick

`render` computes it, so the table and the pick cannot disagree. The cost that is compared is
the cost over 36 months: **year 1 plus two renewals** (`year1 + 2 x renewal`), so a low
first-year price cannot hide a high renewal. Among options with nothing missing, both prices
known and a verified price (read in the last 90 days), the lowest 36-month cost wins, then the
lower lock-in. An unverified option is shown but left out of the ranking. One registrar and one
host. Then write:

- `pick_reason`: one sentence on why it fits these needs at the lowest cost.
- `upgrade_when`: the measurable events that end the pick, each with the next step and its
  price: "logins go live: add <plan>, $X a month", "past <limit> visits a month: <plan>".
- `unverified`: anything else not confirmed, with the URL to check.

If the cheapest covering option costs more than the budget, say so plainly; do not pick an
option that misses a need to fit the budget.

## When a pricing page will not open

A pricing page that is a JavaScript shell, blocks automation or shows prices only after a region
or login choice is **not read**. Try the vendor's docs or plain-text pricing page, then the
browser. Still closed: record what a search result shows with `"verified": false` and list the
URL for the owner.
