# Sources per area, and what to do when one is closed

Facts here were checked on 2026-12-20 and 2026-12-21. Sites change: when a source behaves
differently, trust what you see, put the check on the "could not verify" list and tell the owner
the note is stale.

`probe` writes a `links` block per name with these URLs already filled in, and a `checks` log
with one line per network call: `source`, `url`, `status`, `outcome`, `at` (UTC).

## The rule for every automated check

An answer counts only when it has exactly the expected status **and** the expected shape.
Anything else is `unknown`, shown as "not checked": a 429, a 5xx, a timeout, a redirect, an HTML
or CAPTCHA page, a cut-off body, an empty body with 200, JSON of another shape. The script never
guesses from a status code alone. `scripts/replay_bench.py` replays those bad answers through
every check and must print `false_greens=0`.

| Check | Counts as "no record" / "no hit" | Counts as taken / found |
|---|---|---|
| Domain (RDAP) | 404 from the server the IANA list named for that TLD in this run, with an empty body or a JSON body | 200, JSON object with `objectClassName` "domain" or an `ldhName` equal to the name asked |
| GitHub user | 404 with JSON `{"message": "Not Found"}` | 200 with a `login` equal to the name asked |
| npm (`registry.npmjs.org/<name>`) | 404 with JSON `{"error": "Not found"}` | 200, JSON object with `name` |
| PyPI (`pypi.org/pypi/<name>/json`) | 404 with JSON `{"message": "Not Found"}` | 200, JSON object with `info` |
| App Store (iTunes search) | 200 with a `results` list and a `resultCount`, no title holding the name | same, with a title that holds the name |
| Hacker News (`hn.algolia.com/api/v1/search`) | 200 with a `hits` list and `nbHits` of 0 | `nbHits` above 0: the count and top titles are reported |
| GitHub repositories (`api.github.com/search/repositories?q=<name>+in:name`) | 200 with `total_count` 0 and an `items` list | an item whose name equals the name asked |

## 1. Domains

- **Source**: the registry's own RDAP server, found through the IANA list
  (`https://data.iana.org/rdap/dns.json`). `https://rdap.org/domain/<name>` redirects to the same
  servers but answers 429 after about five quick calls, so the script goes to the registry
  directly and waits between calls.
- **404 with an empty body is normal for .com**: Verisign answers an unregistered .com with 404
  and no body (seen live). Other registries send RDAP error JSON. A 404 with an HTML page is an
  error page, not an answer: `unknown`.
- **The server must come from the IANA list in this run.** If the list cannot be read the script
  uses a short built-in table; a 200 from such a server still shows "registered", but its 404 is
  `unknown`.
- **http-only servers**: the IANA list gives some TLDs (for example .kg) only an `http://`
  server. The script asks over https only, so those TLDs are `unknown`.
- **.io has no public RDAP** (absent from the IANA list). The script falls back to a DNS
  name-server lookup: name servers present = registered; none = `unknown`, because a registered
  name can have no DNS. DNS alone never gives "no record".
- **Parked or for sale**: name servers of a parking or broker service (Sedo, UDAG, Afternic,
  Dan, Bodis, HugeDomains and similar). It is registered, the owner could buy it at a price;
  that is yellow, not green. Open the page once to read the asking price if shown; never click
  "buy" or "make offer".
- **Premium registry prices** do not show in RDAP: a .ai or .app with no record can still cost
  far more than the list price. Say "no record, price not checked".
- **Fallback**: `https://lookup.icann.org/en/lookup?name=<domain>` for the owner.
- **Never**: registrar "search" pages that push a checkout, backorders, or any registration.

## 2. Legal entity name

- **Source**: the Secretary of State business search of the chosen state. The test is the
  state's own: the new name must be "distinguishable on the record" from every existing one.
  Adding or dropping "LLC", "Inc.", "The", punctuation or a plural usually does **not** make a
  name distinguishable.
- **Built-in states**: MA (Corporations Division search), DE (entity search, CAPTCHA),
  WY (filing search), FL (Sunbiz), TX (Comptroller search at no charge; SOSDirect is a paid
  login), CA (bizfile Online), CO (Secretary of State business search), NY (Department of State
  entity search). These are web forms with no query URL: open the form in the browser and type
  the name, or hand the owner the URL plus the words to type. The CO and NY form URLs were not
  opened in a test run: confirm the page before relying on it.
- **Open data, UNVERIFIED** (links only; `render` never counts them toward a green):
  - Colorado: `https://data.colorado.gov/resource/4ykn-tg5h.json`, name field `entityname`
  - New York: `https://data.ny.gov/resource/n9v6-gdp6.json`, name field `current_entity_name`

  Both are Socrata data sets. The field names above are **not confirmed**, so `links` uses the
  full-text parameter (`?$q=<name>`), which needs no field name. A hit is a lead for yellow or
  red after you read the record; "no rows" proves nothing (the set can lag, the field can be
  another one). Confirm on the state's own search.
- **Cross-check**: OpenCorporates (`opencorporates.com/companies?q=<name>&jurisdiction_code=us_ma`).
  It can lag the state by weeks and may ask for a login on heavy use; it never replaces the state.
- **Fallback**: CAPTCHA or login = the owner runs it. Name reservation is a paid filing: never start it.

## 3. Logos, isotypes, slogans, taglines

- **Slogan or tagline**: search it as a word mark, in quotes, in USPTO Trademark Search, then
  the first three distinctive words.
- **Logo**: two official routes, both for the owner:
  1. Design search codes: find the six-digit code for what the logo shows in the Design Search
     Code Manual (`uspto.gov/DesignSearchCodes`), then search that code in Trademark Search.
     USPTO still recommends this route.
  2. The image-upload search in Trademark Search, a beta opened in spring 2026 that needs a
     **USPTO.gov account**. Hand the owner the steps: sign in, open Trademark Search, upload
     the logo, filter to live marks and the classes. Its results are a supplement, not a full search.
- **Reverse image**: Google Lens and TinEye, the owner uploads the file. They find copies and
  look-alikes on the web, not registered marks.
- No logo or slogan given: mark the area `unknown` with the note "no logo or slogan supplied".

## 4. DBA / fictitious name

Where the filing lives depends on the state:

| State | Level | Where |
|---|---|---|
| MA | city or town | clerk of the city or town where the business is run (business certificate) |
| FL | state | Sunbiz fictitious name search |
| WY | state | Secretary of State filing search (trade names) |
| DE | state | trade-name search through Delaware One Stop (confirm the office, it moved from the counties) |
| TX | county (+ state for corporations and LLCs) | county clerk of each county of business |
| CA | county | county clerk-recorder of the principal county |
| CO | state | Secretary of State business search (trade names) |
| NY | state for corporations and LLCs, county for the rest | Department of State; county clerk of each county of business |

- **Fallback**: most clerk searches are small local sites or phone-only. Give the owner the
  office name and the words to search; mark the area `unknown`, not green.

## 5. Patents

- **Source**: Google Patents, no login: `patents.google.com/?q="<name>"`. Look for the name used
  as a product or system name in the same field.
- **Patent Public Search** (`ppubs.uspto.gov`): no charge. USPTO announced that it would need a
  USPTO.gov account from 2026-12-04, then postponed that until further notice. Try it; if it
  asks for a login, list the query for the owner.
- A patent protects an invention, not a name. This area is rarely red and never discards a name
  by itself: it warns that a company in the field uses the word, which feeds areas 6 and 8.

## 6. Trademarks

- **Official**: USPTO Trademark Search (`tmsearch.uspto.gov`). It is a JavaScript app: use the
  browser. Word searches work without a login; if it asks for one, the owner runs the queries.
- **Also manual**: TMview (`tmdn.org/tmview`, EU and partner offices) and the WIPO Global Brand
  Database (`branddb.wipo.int`). The ledger names all three; one that is missing from `searched`
  reads "not checked".
- **Quick references**: Justia (`trademarks.justia.com/search?q=`) and Trademarkia. They copy
  USPTO data with a delay and often block automated reads. Use them to find a serial or
  registration number, then confirm status, owner and goods on USPTO (TSDR) before calling
  anything red.
- **Record for each hit**: mark, owner, status (live or dead, number), goods and services text,
  date. A dead mark does not block by itself, but check that the owner is not still trading
  under it (area 8).
- **Optional**: SENAPI for Bolivia (portal search, the owner runs it).
- Method: `references/trademark-method.md`.

## 7. Social and developer handles, app stores

- **Automated, validated**: GitHub user, npm, PyPI and the App Store (Apple's public search API,
  apps whose title contains the name). See the table at the top for what each answer must hold.
- **A probe never makes this area green.** An exact-name hit makes it yellow; no hit leaves it
  "not checked" until the profiles below are opened.
- **Profile URLs** for Instagram, Facebook, TikTok, YouTube, Snapchat, LinkedIn company and X:
  these sites often show a login wall or a generic page to automated reads, so a fetch that
  "finds nothing" proves nothing. Open each in the browser; if the page is a login wall, put
  the URL on the "could not verify" list.
- **Google Play**: search page in the browser.
- A taken handle is yellow, not red, unless the account is an active business in the same
  field (then it is evidence for area 8). A red here alone never discards the name.
- Never start a sign-up to "see if the handle is open".

## 8. Real use (common law)

- **Source**: web search for the exact phrase in quotes and each confusable spelling, then
  name + industry, then Crunchbase, Product Hunt and both app stores.
- **Probe signals**: GitHub repositories with the exact name and Hacker News titles that hold
  the name. They are leads to read, shown as yellow: not a conflict by themselves, and never a
  green. The area stays "not checked" until the web search is run and recorded.
- In the US, rights come from use, not only registration: an unregistered company already
  trading under the name in the field is a real conflict. Red = an active business, same or
  related field, same or near-same name. Yellow = same name in an unrelated field, or a dead
  project.
- Give the link and one line on what they sell for every red or yellow.

## 9. Website plan

Not a clearance check: see `website-plan.md`. Prices come from each vendor's own pricing page,
read on the day; `probe` lists the pages under `website_plan.sources`.

## When a page will not open

Seen in test runs (2026-12-20), with a plain page fetch and no browser:

- **Justia, Trademarkia, OpenCorporates, Crunchbase**: answer 403. Search the web for the name
  plus "trademark" (or "company"): a result that shows the number and owner counts as read (see
  SKILL.md). Otherwise the area is unknown.
- **Google Patents** (`patents.google.com/?q=`): returns an empty page shell. Empty here is not
  "no patents": the area is unknown until someone opens it in a browser.
- **USPTO status pages** (`tsdr.uspto.gov/#caseNumber=<serial>&caseType=SERIAL_NO`): sometimes
  open, sometimes 403. When a serial or registration number is known, try once; this is the
  official record and settles live or dead.
- **Social profiles**: login walls. Never count a login page as "no such handle".
