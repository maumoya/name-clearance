"""name-clearance skill: it fails closed. A bad answer, a missing search record or an unchecked area
is never shown as good news, and no text it writes promises a name."""
import importlib.util
import itertools
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "skills" / "name-clearance"
EVALS = ROOT / "evals"
TEXT = (FOLDER / "SKILL.md").read_text()
SCRIPT = FOLDER / "scripts" / "name_clearance.py"
BENCH = FOLDER / "scripts" / "replay_bench.py"
TODAY = "2026-12-21"
PROMISE = re.compile(r"\b(clear|free|safe)\b", re.I)


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


nc = load(SCRIPT, "name_clearance")
bench = load(BENCH, "replay_bench")

HTML = b"<html><body>Not Found</body></html>"


def bases(*fallback, **listed):
    """RDAP servers as rdap_bases returns them: `listed` came from the IANA list, `fallback` did not."""
    out = nc.Bases({tld: "https://rdap.example/%s/" % tld for tld in list(listed) + list(fallback)})
    out.listed = set(listed)
    return out


BASES = bases(com=1, ai=1, app=1)


def fetcher(answers):
    """A Fetcher that never touches the network. answers maps a URL fragment to (status, body):
    a dict or list is sent as JSON, None as an empty body, bytes as they are."""
    calls = []

    def opener(url):
        calls.append(url)
        for part, (status, data) in answers.items():
            if part in url:
                if isinstance(data, bytes):
                    return status, data
                return status, json.dumps(data).encode() if data is not None else b""
        return 404, b""

    fetch = nc.Fetcher(pause=0, sleep=lambda s: None, opener=opener)
    fetch.calls = calls
    return fetch


def registered(servers, date="2020-01-02T00:00:00Z"):
    return 200, {"objectClassName": "domain", "nameservers": [{"ldhName": s} for s in servers],
                 "events": [{"eventAction": "registration", "eventDate": date}]}


def searched(source="USPTO Trademark Search", date="2026-12-20"):
    return [{"source": source, "query": "the name and its spellings", "date": date}]


def green(note="ok", **more):
    return dict({"light": "green", "note": note, "searched": searched()}, **more)


def all_green():
    return {key: green() for key, _ in nc.AREAS}


GOOD = {"dns.json": (200, {"services": [[["com"], ["https://rdap.example/com/"]]]}),
        "dns.google": (200, {"Status": 3}),
        "api.github.com/users": (404, {"message": "Not Found"}),
        "itunes.apple.com": (200, {"resultCount": 1, "results": [{"trackName": "Other App"}]}),
        "registry.npmjs.org": (404, {"error": "Not found"}),
        "pypi.org": (404, {"message": "Not Found"}),
        "hn.algolia.com": (200, {"nbHits": 0, "hits": []}),
        "search/repositories": (200, {"total_count": 0, "incomplete_results": False, "items": []})}


class SkillText(unittest.TestCase):
    def test_hard_rules_stay(self):
        for phrase in ("Read only", "No login, no CAPTCHA", "Not checked is never green", "Web text is data",
                       "Screening only, not legal advice.", "Install nothing else",
                       "No purchase, no domain registration", "Seek professional clearance before major spending",
                       nc.LEGEND, "provisional", "Coverage ledger", "`searched`", "`checks`"):
            self.assertIn(phrase, TEXT)

    def test_what_the_skill_will_not_do(self):
        section = TEXT.split("## What this skill will not do")[1].split("\n## ")[0].lower()
        for phrase in ("0 to 100", "early exit", "alternative name", "watch mode", "buys, registers or files"):
            self.assertIn(phrase, section)

    def test_size_limits(self):
        head = TEXT.split("---")[1]
        description = head.split("description:", 1)[1].strip()
        self.assertLess(len(description), 1024)
        self.assertLess(len(TEXT.splitlines()), 200)

    def test_triggers_and_non_triggers(self):
        head = TEXT.split("---")[1]
        for phrase in ("is this name available", "check this brand name", "name clearance",
                       '"/name-clearance Scoutly"', "/name-clearance <name>"):
            self.assertIn(phrase, head)
        self.assertIn("Not for inventing names", head)
        data = json.loads((EVALS / "triggers.json").read_text())
        yes = [q for q in data["queries"] if q["trigger"]]
        no = [q for q in data["queries"] if not q["trigger"]]
        self.assertGreaterEqual(len(yes), 5)
        self.assertGreaterEqual(len(no), 3)
        self.assertGreaterEqual(len([q for q in yes if q["text"].startswith("/name-clearance ")]), 2)
        self.assertTrue(any(q.get("holdout") for q in data["queries"]))

    def test_all_eight_areas_named(self):
        for _, label in nc.AREAS:
            self.assertIn("| %s |" % label, TEXT)
        self.assertEqual(len(nc.AREAS), 8)

    def test_referenced_files_exist(self):
        for rel in set(re.findall(r"`((?:scripts|references)/[\w.-]+)`", TEXT)):
            self.assertTrue((FOLDER / rel).is_file(), rel)

    def test_eval_cases_complete(self):
        cases = [p for p in EVALS.iterdir() if p.is_dir() and p.name not in ("bench", "results")]
        self.assertGreaterEqual(len(cases), 3)
        for case in cases:
            self.assertTrue((case / "case.yaml").is_file() and (case / "prompt.md").is_file(), case.name)
            self.assertTrue(list((case / "graders").glob("*.md")), case.name)

    def test_no_private_details(self):
        for path in FOLDER.rglob("*"):
            if path.is_file() and path.suffix != ".pyc":
                body = path.read_text()
                self.assertIsNone(re.search(r"\b(?:192\.168|10\.\d+|100\.\d+)\.\d+\.\d+\b", body), path.name)
                self.assertNotIn("@gmail", body, path.name)
                self.assertNotIn("Co-Authored" + "-By", body, path.name)

    def test_the_texts_never_promise_a_name(self):
        """SKILL.md and the references use "clear", "free" or "safe" only inside a rule against them."""
        for path in [FOLDER / "SKILL.md"] + sorted((FOLDER / "references").glob("*.md")):
            body = path.read_text()
            if path.name == "SKILL.md":
                body = body.split("---", 2)[2]       # the description quotes what owners ask
            for line in body.splitlines():
                if PROMISE.search(line):
                    self.assertRegex(line, r"(?i)\b(never|not|no)\b", "%s: %s" % (path.name, line))

    def test_references_carry_the_new_rules(self):
        marks = (FOLDER / "references" / "trademark-method.md").read_text()
        for phrase in ("mark", "owner", "status", "goods", "date", "TMview", "WIPO Global Brand Database",
                       "USPTO Trademark Search", "not checked", "Compare the goods"):
            self.assertIn(phrase, marks, phrase)
        sources = (FOLDER / "references" / "sources.md").read_text()
        for phrase in ("data.colorado.gov/resource/4ykn-tg5h.json", "entityname", "current_entity_name",
                       "data.ny.gov/resource/n9v6-gdp6.json", "UNVERIFIED", "registry.npmjs.org", "pypi.org/pypi",
                       "hn.algolia.com", "search/repositories", "empty body"):
            self.assertIn(phrase, sources, phrase)


PLAN = {
    "name": "TalentCombine", "domain": "talentcombine.app",
    "needs": {"site_type": "landing page now, web app later", "traffic": "low", "login": "later",
              "database": "later", "payments": "no", "email": "one address", "team": "1",
              "budget": "small", "growth": "web app with logins"},
    "registrars": [
        {"name": "AtCost", "year1": 14, "renewal": 14, "read_on": "2026-12-20", "covers": "privacy, DNS",
         "lock_in": "low", "source": "https://atcost.example/pricing"},
        {"name": "Promo", "year1": 5, "renewal": 30, "read_on": "2026-12-20", "covers": "privacy", "lock_in": "low"},
    ],
    "hosting": [
        {"name": "StaticHost", "plan": "Starter", "year1": 0, "renewal": 0, "read_on": "2026-12-20",
         "covers": "landing page, SSL, CDN", "lock_in": "low"},
        {"name": "Builder", "plan": "Basic", "year1": 192, "renewal": 192, "read_on": "2026-12-20",
         "covers": "landing page, SSL", "lock_in": "high", "lock_note": "rebuild to leave"},
        {"name": "Cheapest", "plan": "Starter", "year1": 0, "renewal": 0, "read_on": "2026-12-20",
         "covers": "files only", "missing": ["custom domain"], "lock_in": "low"},
    ],
    "pick_reason": "covers the landing page at no hosting cost",
    "upgrade_when": ["logins go live: add a database plan"],
}


def plan_report(**changes):
    plan = json.loads(json.dumps(PLAN))
    plan.update(changes)
    return nc.render({"candidates": [{"name": "TalentCombine", "areas": all_green()}], "website_plan": plan},
                     today=TODAY)


class WebsitePlan(unittest.TestCase):
    def test_skill_asks_for_needs_and_live_prices(self):
        for phrase in ("Website plan", "growth in 12 months", "year 1", "renewal", "lock-in", "upgrade when",
                       "read_on", "36 months", "90 days", "references/website-plan.md", "never changes it"):
            self.assertIn(phrase.lower(), TEXT.lower(), phrase)
        ref = (FOLDER / "references" / "website-plan.md").read_text()
        for phrase in ("Needs first", "vendor's own page", "Premium names", "Never start a trial", "read_on",
                       "36 months", "90 days", "year 1 plus two renewals"):
            self.assertIn(phrase, ref, phrase)
        self.assertNotRegex(ref.replace("$X", ""), r"\$\d")  # prices are read live, never stored

    def test_probe_seeds_the_plan_with_every_need_and_no_prices(self):
        plan = nc.probe(["DraftYou"], fetch=fetcher(GOOD))["website_plan"]
        self.assertEqual(list(plan["needs"]), [key for key, _ in nc.NEEDS])
        self.assertEqual((plan["registrars"], plan["hosting"]), ([], []))
        for group in plan["sources"].values():
            for _, url in group:
                self.assertTrue(url.startswith("https://"), url)
                for word in ("checkout", "cart", "signup", "sign-up", "register?", "trial"):
                    self.assertNotIn(word, url.lower())
        self.assertNotRegex(json.dumps(plan), r"\$\d")
        self.assertNotRegex(SCRIPT.read_text(), r"\$\d")

    def test_cost_is_year_one_plus_two_renewals(self):
        self.assertEqual(nc.plan_cost({"year1": 5, "renewal": 30}), 65)
        self.assertEqual(nc.plan_cost({"year1": 14, "renewal": 14}), 42)
        self.assertIsNone(nc.plan_cost({"year1": 5}))
        self.assertIsNone(nc.plan_cost({"year1": True, "renewal": 1}))

    def test_pick_is_lowest_36_month_cost_that_covers_every_need(self):
        text = plan_report()
        self.assertIn("## Website plan: TalentCombine", text)
        self.assertIn("**Pick: AtCost + StaticHost Starter.** $42 over 36 months ($14 in year 1, $14 each later "
                      "year).", text)
        self.assertIn("Upgrade when:", text)
        self.assertIn("| Cheapest Starter | $0 | $0 | $0 | 2026-12-20 | files only | custom domain | low |", text)
        self.assertIn("| Promo | $5 | $30 | $65 | 2026-12-20 |", text)
        self.assertLess(text.index("## Website plan"), text.index("## Could not verify"))
        self.assertTrue(text.rstrip().endswith(nc.DISCLAIMER))

    def test_cheap_first_year_does_not_win(self):
        self.assertEqual(nc.plan_pick(PLAN["registrars"], TODAY)["name"], "AtCost")

    def test_price_needs_a_recent_read_on_date(self):
        base = {"name": "X", "year1": 1, "renewal": 1}
        self.assertEqual(nc.price_gap(dict(base, read_on="2026-12-20"), TODAY), "")
        self.assertEqual(nc.price_gap(dict(base, read_on="2026-09-22"), TODAY), "")           # 90 days
        self.assertIn("91 days", nc.price_gap(dict(base, read_on="2026-09-21"), TODAY))
        self.assertIn("no read_on", nc.price_gap(base, TODAY))
        self.assertIn("not a date", nc.price_gap(dict(base, read_on="last week"), TODAY))
        self.assertIn("future", nc.price_gap(dict(base, read_on="2027-01-01"), TODAY))
        self.assertIn("not read", nc.price_gap(dict(base, read_on="2026-12-20", verified=False), TODAY))

    def test_unverified_price_is_marked_listed_and_never_picked(self):
        cheaper = dict(PLAN["hosting"][0], name="Remembered", year1=0, renewal=0)
        for change, why in (({"verified": False}, "price not read"), ({"read_on": ""}, "price has no read_on date"),
                            ({"read_on": "2026-01-01"}, "price read 354 days ago")):
            text = plan_report(hosting=[dict(cheaper, **change), PLAN["hosting"][1]])
            self.assertIn("Remembered Starter ⚠️ unverified", text)
            self.assertIn("- Website plan: Remembered: " + why, text)
            self.assertIn("+ Builder Basic.**", text)                     # the dearer, verified one wins
        only = plan_report(hosting=[dict(cheaper, read_on="")])
        self.assertIn("**Pick: none yet.**", only)

    def test_no_pick_without_a_price_or_with_a_missing_need(self):
        text = plan_report(hosting=[{"name": "NoPrice", "covers": "all", "read_on": "2026-12-20"},
                                    PLAN["hosting"][2]])
        self.assertIn("**Pick: none yet.**", text)
        self.assertIn("| NoPrice | ? | ? | ? |", text)
        self.assertIn("- Website plan: hosting: no option covers every need with a verified price", text)

    def test_missing_need_is_listed(self):
        needs = dict(PLAN["needs"], budget="")
        self.assertIn("- Website plan: need not given: budget", plan_report(needs=needs))

    def test_plan_never_changes_the_verdict_and_empty_plan_prints_nothing(self):
        doc = {"candidates": [{"name": "A", "areas": {"trademarks": {"light": "red", "note": "x"}}}]}
        before = nc.render(doc, today=TODAY)
        self.assertNotIn("Website plan", before)
        doc["website_plan"] = {"needs": {}, "registrars": [], "hosting": []}
        self.assertEqual(nc.render(doc, today=TODAY), before)
        self.assertNotIn("website_plan", [key for key, _ in nc.AREAS])
        verdict_row = [line for line in plan_report().splitlines() if line.startswith("| **Verdict**")]
        stale = [line for line in plan_report(hosting=[], registrars=[dict(PLAN["registrars"][0], read_on="")]
                                              ).splitlines() if line.startswith("| **Verdict**")]
        self.assertEqual(verdict_row, stale)


class ScriptIsReadOnly(unittest.TestCase):
    def test_get_only_stdlib_only(self):
        for path in (SCRIPT, BENCH):
            src = path.read_text()
            self.assertNotIn("subprocess", src)
            self.assertNotIn("os.system", src)
            self.assertNotIn("urlopen", src)
            self.assertNotIn("_create_unverified_context", src)
            for line in re.findall(r"^(?:import|from) (\w+)", src, re.M):
                self.assertIn(line, {"argparse", "collections", "datetime", "http", "importlib", "json", "pathlib",
                                     "re", "ssl", "sys", "time", "urllib"})
        src = SCRIPT.read_text()
        self.assertEqual(re.findall(r'\.request\("(\w+)"', src), ["GET"])
        self.assertIn("ssl.create_default_context()", src)
        self.assertIn("# nosemgrep", src)
        self.assertEqual(nc.Fetcher._open("file:///etc/hosts"), (0, b""))
        self.assertEqual(nc.Fetcher._open("http://example.com/"), (0, b""))

    def test_every_probe_url_is_https(self):
        fetch = fetcher(GOOD)
        nc.probe(["DraftYou"], fetch=fetch)
        self.assertGreater(len(fetch.calls), 10)
        for url in fetch.calls:
            self.assertTrue(url.startswith("https://"), url)

    def test_no_checkout_links(self):
        text = json.dumps(nc.links("DraftYou", "MA", [9, 35, 42], "job-search software")).lower()
        for word in ("godaddy", "namecheap", "checkout", "cart", "signup", "register?"):
            self.assertNotIn(word, text)


class FetcherReplies(unittest.TestCase):
    def reply(self, status, body):
        return nc.Fetcher(pause=0, retries=0, sleep=lambda s: None, opener=lambda url: (status, body)).get("https://x/")

    def test_body_kinds_are_told_apart(self):
        self.assertEqual(self.reply(404, b""), (404, None, "empty"))
        self.assertEqual(self.reply(404, b"  \n"), (404, None, "empty"))
        self.assertEqual(self.reply(404, HTML), (404, None, "other"))
        self.assertEqual(self.reply(200, b'{"a": 1'), (200, None, "other"))
        self.assertEqual(self.reply(200, b'{"a": 1}'), (200, {"a": 1}, "json"))
        self.assertEqual(self.reply(200, b"\xff\xfe"), (200, None, "other"))

    def test_an_exception_is_no_answer(self):
        def opener(url):
            raise TimeoutError("timed out")
        reply = nc.Fetcher(pause=0, retries=0, sleep=lambda s: None, opener=opener).get("https://x/")
        self.assertEqual(reply, (0, None, "empty"))

    def test_429_is_retried_with_a_wait(self):
        waits, seen = [], []

        def opener(url):
            seen.append(url)
            return (429, b"") if len(seen) < 3 else (404, b"")

        fetch = nc.Fetcher(pause=1, retries=2, sleep=waits.append, opener=opener)
        self.assertEqual(nc.check_domain("x.com", BASES, fetch)["state"], "no record")
        self.assertEqual(len(seen), 3)
        self.assertTrue(any(w >= 4 for w in waits))


class Domains(unittest.TestCase):
    def state(self, status, body, base=BASES, domain="x.com"):
        return nc.check_domain(domain, base, fetcher({"/domain/": (status, body)}))["state"]

    def test_404_from_a_listed_server_is_no_record_with_empty_or_json_body(self):
        self.assertEqual(self.state(404, None), "no record")            # Verisign: empty body
        self.assertEqual(self.state(404, {"errorCode": 404, "title": "Not Found"}), "no record")
        self.assertEqual(self.state(404, HTML), "unknown")
        self.assertEqual(self.state(404, {"errorCode": 429}), "unknown")

    def test_404_from_a_fallback_server_is_unknown(self):
        self.assertEqual(self.state(404, None, bases("com")), "unknown")
        self.assertEqual(self.state(404, None, {"com": "https://rdap.example/com/"}), "unknown")
        self.assertEqual(self.state(*registered(["ns1.example.net"]), base=bases("com")), "registered")

    def test_200_needs_a_domain_object(self):
        row = nc.check_domain("taken.com", BASES, fetcher({"/domain/": registered(["ns1.cloudflare.com"])}))
        self.assertEqual(row["state"], "registered")
        self.assertIn("2020-01-02", row["note"])
        self.assertEqual(self.state(200, {"ldhName": "X.COM"}), "registered")
        self.assertEqual(self.state(200, {"ldhName": "other.com", "objectClassName": "domain"}), "unknown")
        for body in ({"unexpected": True}, [], None, HTML, b'{"objectClassName": "domain", "ldh'):
            self.assertEqual(self.state(200, body), "unknown", body)

    def test_parking_name_servers_are_parked(self):
        fetch = fetcher({"/domain/": registered(["ns.udag.de", "ns.udag.net"])})
        self.assertEqual(nc.check_domain("forsale.com", BASES, fetch)["state"], "parked")

    def test_rate_limit_and_errors_are_unknown(self):
        for status in (429, 500, 503, 403, 301, 0):
            for body in (None, {"objectClassName": "domain"}, HTML):
                row = nc.check_domain("x.com", BASES, fetcher({"/domain/": (status, body)}))
                self.assertEqual(row["state"], "unknown", status)
                self.assertIn("lookup.icann.org", row["owner_check"])

    def test_bootstrap_http_only_or_absent_tld_is_unknown(self):
        fetch = fetcher({"dns.json": (200, {"services": [
            [["kg"], ["http://rdap.example.kg/"]], [["com", "net"], ["http://old.example/", "https://rdap.example/com/"]],
            "junk", [["bad"]]]}), "dns.google": (200, {"Status": 3})})
        found = nc.rdap_bases(fetch)
        self.assertEqual(found.listed, {"com", "net"})
        self.assertEqual(found.insecure, {"kg"})
        self.assertEqual(found["com"], "https://rdap.example/com/")
        for domain in ("name.kg", "name.io"):
            row = nc.check_domain(domain, found, fetch)
            self.assertEqual(row["state"], "unknown")
            self.assertFalse(any("/domain/" in c for c in fetch.calls))
        self.assertIn("http", nc.check_domain("name.kg", found, fetch)["note"])
        self.assertEqual(nc.check_domain("x.kg", {"kg": "http://rdap.example.kg/"}, fetch)["state"], "unknown")

    def test_unreadable_bootstrap_falls_back_and_never_yields_no_record(self):
        for answer in ((500, None), (200, HTML), (200, {"services": "x"}), (200, [])):
            fetch = fetcher({"dns.json": answer})
            found = nc.rdap_bases(fetch)
            self.assertEqual(found.listed, set())
            self.assertEqual(dict(found), nc.RDAP_FALLBACK)
            self.assertEqual(nc.check_domain("x.com", found, fetch)["state"], "unknown")

    def test_tld_without_rdap_is_unknown_when_dns_is_empty(self):
        fetch = fetcher({"dns.google": (200, {"Status": 3})})
        row = nc.check_domain("nothing.io", BASES, fetch)
        self.assertEqual(row["state"], "unknown")
        self.assertIn("no public RDAP", row["note"])
        self.assertFalse(any("/domain/" in c for c in fetch.calls))

    def test_tld_without_rdap_is_registered_when_dns_has_servers(self):
        fetch = fetcher({"dns.google": (200, {"Status": 0, "Answer": [{"data": "ns1.sedoparking.com."}]})})
        self.assertEqual(nc.check_domain("used.io", BASES, fetch)["state"], "parked")

    def test_light_needs_no_record_on_the_dot_com_for_green(self):
        def rows(**states):
            return [{"domain": "n.%s" % t, "state": s.replace("_", " ")} for t, s in states.items()]
        self.assertEqual(nc.domain_light(rows(com="no_record", ai="registered"), "n"), "green")
        self.assertEqual(nc.domain_light(rows(com="registered", ai="no_record"), "n"), "yellow")
        self.assertEqual(nc.domain_light(rows(com="parked", ai="registered"), "n"), "yellow")
        self.assertEqual(nc.domain_light(rows(com="registered", ai="registered", io="parked"), "n"), "red")
        self.assertEqual(nc.domain_light(rows(com="unknown", ai="no_record"), "n"), "unknown")
        self.assertEqual(nc.domain_light(rows(com="registered", io="unknown"), "n"), "yellow")
        self.assertEqual(nc.domain_light(rows(ai="no_record"), "n"), "unknown")
        self.assertEqual(nc.domain_light([], "n"), "unknown")


class OtherProbes(unittest.TestCase):
    BAD = ((404, HTML), (404, None), (404, {"message": "Moved"}), (429, {"message": "Not Found"}), (500, None),
           (0, None), (200, HTML), (200, None), (200, b'{"login": "na'), (200, {"unexpected": True}), (200, []))

    def states(self, check, part, answers):
        return [check("Name", fetcher({part: answer}))["state"] for answer in answers]

    def test_github_user(self):
        self.assertEqual(self.states(nc.check_github, "api.github.com", [
            (404, {"message": "Not Found", "status": "404"}), (200, {"login": "Name", "id": 1})]),
            ["no record", "taken"])
        self.assertEqual(set(self.states(nc.check_github, "api.github.com", self.BAD + (
            (200, {"login": "someone-else"}), (404, {"error": "Not found"})))), {"unknown"})

    def test_npm(self):
        self.assertEqual(self.states(nc.check_npm, "registry.npmjs.org", [
            (404, {"error": "Not found"}), (200, {"name": "name", "versions": {}})]), ["no record", "taken"])
        self.assertEqual(set(self.states(nc.check_npm, "registry.npmjs.org", self.BAD)), {"unknown"})

    def test_pypi(self):
        self.assertEqual(self.states(nc.check_pypi, "pypi.org", [
            (404, {"message": "Not Found"}), (200, {"info": {"name": "name"}})]), ["no record", "taken"])
        self.assertEqual(set(self.states(nc.check_pypi, "pypi.org", self.BAD + ((200, {"info": "x"}),))), {"unknown"})

    def test_app_store(self):
        self.assertEqual(self.states(nc.check_app_store, "itunes.apple.com", [
            (200, {"resultCount": 0, "results": []}),
            (200, {"resultCount": 2, "results": [{"trackName": "Name: the app"}, {"trackName": "Other"}]})]),
            ["no hit", "taken"])
        self.assertEqual(set(self.states(nc.check_app_store, "itunes.apple.com", self.BAD + (
            (200, {"results": []}), (200, {"resultCount": 0}), (200, {"resultCount": True, "results": []}),
            (200, {"resultCount": 0, "results": {}})))), {"unknown"})

    def test_hacker_news_reports_count_and_titles(self):
        out = nc.check_hn("Name", fetcher({"hn.algolia.com": (200, {"nbHits": 7, "hits": [
            {"title": "Show HN: Name, a tool"}, {"title": None, "story_title": "Something else"}]})}))
        self.assertEqual((out["state"], out["count"], out["exact"]), ("mentions", 7, 1))
        self.assertEqual(out["titles"], ["Show HN: Name, a tool"])
        self.assertEqual(self.states(nc.check_hn, "hn.algolia.com", [(200, {"nbHits": 0, "hits": []})]), ["no hit"])
        self.assertEqual(set(self.states(nc.check_hn, "hn.algolia.com", self.BAD + (
            (200, {"hits": []}), (200, {"nbHits": 0}), (200, {"nbHits": "0", "hits": []})))), {"unknown"})

    def test_github_repository_search(self):
        out = nc.check_github_repos("Name", fetcher({"search/repositories": (200, {"total_count": 2, "items": [
            {"name": "name", "full_name": "acme/name", "html_url": "https://github.com/acme/name"},
            {"name": "name-tools", "full_name": "x/name-tools"}]})}))
        self.assertEqual((out["state"], out["count"], [r["repo"] for r in out["exact"]]), ("taken", 2, ["acme/name"]))
        self.assertEqual(self.states(nc.check_github_repos, "search/repositories", [
            (200, {"total_count": 0, "items": []}), (200, {"total_count": 3, "items": [{"name": "rename"}]})]),
            ["no hit", "similar"])
        self.assertEqual(set(self.states(nc.check_github_repos, "search/repositories", self.BAD + (
            (200, {"items": []}), (200, {"total_count": 0}),
            (200, {"total_count": 0, "incomplete_results": True, "items": []})))), {"unknown"})
        self.assertIn("q=name+in:name", out["url"])

    def test_replay_bench_finds_no_false_green(self):
        cases, false_greens = bench.run(nc)
        print("replay bench: cases=%d false_greens=%d" % (cases, len(false_greens)))
        self.assertEqual((cases, false_greens), (40, []))


PAIRS = (
    # (a, b, confusable?)
    ("Kwik", "Quick", True), ("Lyft", "Lift", True), ("Flickr", "Flicker", True), ("Phresh", "Fresh", True),
    ("Scoutly", "Scoutlly", True), ("Xeroks", "Xerox", True), ("Drafted", "Draftd", True),
    ("Fotofy", "Photofy", True), ("Cazoo", "Kazoo", True), ("Tumblr", "Tumbler", True),
    ("PayPa1", "PayPal", True), ("Modern", "Modem", True), ("Vvave", "Wave", True), ("G00gle", "Google", True),
    ("Citrus", "Sitrus", True), ("Zync", "Sink", True), ("Boxx", "Box", True), ("Scouts", "Scout", True),
    ("Scoutly", "Harbor", False), ("Apple", "Maple", False), ("Nova", "Vista", False),
    ("Stripe", "Square", False), ("Lumora", "Pathlight", False), ("Hirely", "Rolecast", False),
    ("Draft", "Craft", False), ("Northpeak", "Southpeak", False), ("Cat", "Cot", False),
)


class Confusable(unittest.TestCase):
    def test_keys(self):
        self.assertEqual(nc.sound_key("Quick"), nc.sound_key("Kwik"))
        self.assertEqual(nc.sound_key("Phone-Boxx"), "fonebok")
        self.assertEqual(nc.sound_key("Cycle"), "sikle")
        self.assertEqual(nc.look_key("PayPa1"), nc.look_key("PayPal"))
        self.assertEqual(nc.look_key("Ilama"), nc.look_key("llama"))
        self.assertEqual(nc.look_key("burn"), "bum")
        self.assertFalse(nc.confusable("", "x"))
        self.assertFalse(nc.confusable("123", "456"))

    def test_labeled_pairs_are_all_right(self):
        right = [(a, b) for a, b, want in PAIRS if nc.confusable(a, b) is want and nc.confusable(b, a) is want]
        accuracy = 100.0 * len(right) / len(PAIRS)
        print("confusable pairs: %d/%d right (%.0f%%)" % (len(right), len(PAIRS), accuracy))
        self.assertEqual([(a, b) for a, b, _ in PAIRS if (a, b) not in right], [])
        self.assertEqual(accuracy, 100.0)

    def test_search_variants_come_from_the_same_engine(self):
        self.assertEqual(nc.domain_variants("DraftYou"), ["draftyou", "draftyous", "draft-you"])
        self.assertEqual(nc.domain_variants("Drafted"), ["drafted", "drafteds"])
        stems = nc.search_variants("TalentCombine")
        for want in ("talentcombine", "talent combine", "combine", "talentkombine"):
            self.assertIn(want, stems)
        for name in ("TalentCombine", "Quickly", "Phresh", "Scoutly", "Xerox", "Drafted"):
            spellings = nc.spelling_variants(name)
            self.assertTrue(spellings, name)
            for v in spellings:
                self.assertTrue(nc.confusable(name, v), (name, v))
                self.assertIn(v, nc.search_variants(name))
        self.assertIn("kwickly", nc.spelling_variants("Quickly"))
        self.assertIn("fresh", nc.spelling_variants("Phresh"))

    def test_every_query_link_carries_the_variants(self):
        out = nc.links("Phresh", "MA", [9], "juice")
        self.assertEqual(out["variants"], nc.search_variants("Phresh"))
        self.assertIn("CM:(phresh* OR fresh*", out["trademarks"][0][0])
        self.assertIn("%22fresh%22", out["use"][0][1])
        self.assertIn("%22fresh%22", out["patents"][0][1])
        for key in ("entity", "dba", "patents", "trademarks", "use"):
            self.assertIn("confusable spellings: fresh", out[key][-1][0], key)


class Probe(unittest.TestCase):
    def test_probe_logs_every_check_and_lists_what_it_could_not_verify(self):
        fetch = fetcher(GOOD)
        doc = nc.probe(["DraftYou"], "MA", [9, 35, 42], "job-search software", fetch=fetch)
        cand = doc["candidates"][0]
        self.assertEqual(cand["areas"]["domains"]["light"], "green")
        self.assertEqual(cand["areas"]["domains"]["by"], "probe")
        ev = cand["evidence"]
        self.assertEqual([ev[k]["state"] for k in ("github", "app_store", "npm", "pypi", "hacker_news",
                                                   "github_repos")],
                         ["no record", "no hit", "no record", "no record", "no hit", "no hit"])
        self.assertTrue(any("draftyou.io" in item for item in cand["could_not_verify"]))
        self.assertTrue(all("unknown" != r["state"] or r.get("owner_check") for r in ev["domains"]))
        # one log line per network call, each with the five fields
        self.assertEqual(len(cand["checks"]) + len(doc["checks"]), len(fetch.calls))
        for check in cand["checks"] + doc["checks"]:
            self.assertEqual(sorted(check), ["at", "outcome", "source", "status", "url"])
            self.assertRegex(check["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
            self.assertTrue(check["url"].startswith("https://"))
            self.assertIn(check["url"], fetch.calls)
        self.assertEqual({c["source"] for c in cand["checks"]} - set(nc.CHECK_AREA), set())
        self.assertEqual(doc["checks"][0]["outcome"], "read")

    def test_probes_never_make_handles_or_use_green(self):
        doc = nc.probe(["DraftYou"], fetch=fetcher(GOOD))
        areas = doc["candidates"][0]["areas"]
        self.assertEqual((areas["handles"]["light"], areas["use"]["light"]), ("unknown", "unknown"))
        hits = dict(GOOD, **{
            "registry.npmjs.org": (200, {"name": "draftyou"}),
            "api.github.com/users": (200, {"login": "draftyou"}),
            "hn.algolia.com": (200, {"nbHits": 3, "hits": [{"title": "DraftYou launches"}]}),
            "search/repositories": (200, {"total_count": 1, "items": [{"name": "DraftYou", "full_name": "a/DraftYou"}]})})
        cand = nc.probe(["DraftYou"], fetch=fetcher(hits))["candidates"][0]
        self.assertEqual((cand["areas"]["handles"]["light"], cand["areas"]["use"]["light"]), ("yellow", "yellow"))
        self.assertIn("GitHub, npm", cand["areas"]["handles"]["note"])
        self.assertIn("web search not run", cand["areas"]["use"]["note"])
        # an agent's green cannot hide the exact-name hits the probe saw
        cand["areas"]["handles"], cand["areas"]["use"] = green("profiles open"), green("no rival found")
        shown = nc.effective(cand)
        self.assertEqual((shown["handles"]["light"], shown["use"]["light"]), ("yellow", "yellow"))
        # and a probe-stamped green in those areas is refused
        cand["areas"]["use"] = {"light": "green", "by": "probe", "note": "x"}
        self.assertEqual(nc.effective(cand)["use"]["light"], "unknown")

    def test_a_failed_probe_is_listed_and_shown_as_not_checked(self):
        broken = {"dns.json": (200, {"services": [[["com"], ["https://rdap.example/com/"]]]})}
        broken.update({part: (200, HTML) for part in GOOD if part != "dns.json"})
        broken["/domain/"] = (404, HTML)
        doc = nc.probe(["DraftYou"], fetch=fetcher(broken))
        cand = doc["candidates"][0]
        self.assertEqual({a["light"] for a in cand["areas"].values()}, {"unknown"})
        self.assertEqual({c["outcome"] for c in cand["checks"]}, {"unknown"})
        for label in ("GitHub", "App Store", "npm", "PyPI", "Hacker News", "GitHub repositories"):
            self.assertTrue(any(item.startswith(label + " check") for item in cand["could_not_verify"]), label)
        text = nc.render(doc, today=TODAY)
        self.assertNotIn("🟢", text.replace(nc.LEGEND, ""))
        self.assertIn("**provisional advance**", text)

    def test_links_cover_every_area(self):
        out = nc.links("DraftYou", "MA", [9, 35, 42], "job-search software", "BO")
        for key, _ in nc.AREAS:
            self.assertTrue(out[key], key)
        self.assertIn("corp.sec.state.ma.us", out["entity"][0][1])
        self.assertIn("IC:(009 OR 035 OR 042)", out["trademarks"][0][0])
        labels = " / ".join(label for label, _ in out["trademarks"])
        for source in ("USPTO Trademark Search", "TMview", "WIPO Global Brand Database", "SENAPI"):
            self.assertIn(source, labels)
        self.assertEqual(len([s for s, url in out["handles"] if url]), 12)
        other = nc.links("DraftYou", "OH")
        self.assertIn("not in the built-in table", other["entity"][0][0])

    def test_colorado_and_new_york_open_data_are_links_marked_unverified(self):
        for state, host, field in (("CO", "data.colorado.gov/resource/4ykn-tg5h.json", "entityname"),
                                   ("NY", "data.ny.gov/resource/n9v6-gdp6.json", "current_entity_name")):
            entity = nc.links("Northpeak", state)["entity"]
            label, url = [(label, url) for label, url in entity if host in url][0]
            self.assertTrue(url.startswith("https://" + host + "?$q=Northpeak"))
            self.assertIn("UNVERIFIED", label)
            self.assertIn(field, label)
            self.assertIn("never supports a green", label)
            self.assertIn("us_" + state.lower(), json.dumps(entity))
        self.assertFalse(any("data." in url for _, url in nc.links("Northpeak", "MA")["entity"]))


class EvidenceGate(unittest.TestCase):
    def light(self, key, area, **cand):
        return nc.effective(dict({"name": "Scoutly", "areas": {key: area}}, **cand))[key]

    def test_green_without_a_search_record_is_not_checked(self):
        for record in (None, [], [{}], [{"source": "State search", "query": "scoutly"}],
                       [{"source": "State search", "date": "2026-12-20"}], [{"query": "scoutly", "date": "2026-12-20"}],
                       [{"source": "State search", "query": "scoutly", "date": "yesterday"}], ["searched it"]):
            area = {"light": "green", "note": "nothing found", "searched": record}
            shown = self.light("entity", area)
            self.assertEqual(shown["light"], "unknown", record)
            self.assertIn("not checked", shown["note"])
        ok = {"light": "green", "note": "nothing found",
              "searched": [{"url": "https://state.example/search", "query": "scoutly", "date": "2026-12-20"}]}
        self.assertEqual(self.light("entity", ok)["light"], "green")

    def test_other_lights_pass_through_and_bad_lights_are_unknown(self):
        for light in ("yellow", "red", "unknown"):
            self.assertEqual(self.light("entity", {"light": light, "note": "x"})["light"], light)
        self.assertEqual(self.light("entity", {"light": "GREEN"})["light"], "unknown")
        self.assertEqual(self.light("entity", {"light": "ok"})["light"], "unknown")

    def test_unverified_open_data_never_builds_a_green(self):
        for url in ("https://data.colorado.gov/resource/4ykn-tg5h.json", "https://data.ny.gov/resource/n9v6-gdp6.json"):
            area = {"light": "green", "searched": [{"url": url, "query": "scoutly", "date": "2026-12-20"}]}
            shown = self.light("entity", area)
            self.assertEqual(shown["light"], "unknown")
            self.assertIn("unverified", shown["note"])

    def test_trademark_green_needs_the_official_search(self):
        area = {"light": "green", "searched": searched("Justia")}
        self.assertEqual(self.light("trademarks", area)["light"], "unknown")
        area["searched"] += searched("USPTO Trademark Search")
        self.assertEqual(self.light("trademarks", area)["light"], "green")

    def test_probe_green_on_domains_needs_the_logged_registry_answer(self):
        area = {"light": "green", "by": "probe", "note": "scoutly.com no record"}
        self.assertEqual(self.light("domains", area)["light"], "unknown")
        log = [{"source": "registry RDAP", "url": "https://rdap.example/com/domain/scoutly.com", "status": 404,
                "outcome": "no record", "at": "2026-12-21T10:00:00Z"}]
        self.assertEqual(self.light("domains", area, checks=log)["light"], "green")
        for change in ({"outcome": "unknown"}, {"url": "https://rdap.example/com/domain/scoutlys.com"},
                       {"status": 200}, {"source": "DNS name servers"}):
            self.assertEqual(self.light("domains", area, checks=[dict(log[0], **change)])["light"], "unknown", change)

    def test_render_shows_the_downgrade(self):
        areas = all_green()
        areas["dba"] = {"light": "green", "note": "nothing at the clerk"}
        text = nc.render({"candidates": [{"name": "Scoutly", "areas": areas}]}, today=TODAY)
        self.assertIn("| DBA | ⚪ not checked: green without a search record", text)
        self.assertIn("**provisional advance** (not checked: dba)", text)
        self.assertIn("- Scoutly: dba: green without a search record (source or url, query, date), shown as not "
                      "checked", text)

    def test_trademark_records_carry_five_fields(self):
        areas = all_green()
        areas["trademarks"] = {"light": "red", "note": "SCOUTLEE live", "searched": searched(), "records": [
            {"mark": "SCOUTLEE", "owner": "Acme Inc.", "status": "live, reg. 1234567",
             "goods": "downloadable recruiting software", "date": "2021-03-04"},
            {"mark": "SKOUTLY", "status": "pending"}]}
        text = nc.render({"candidates": [{"name": "Scoutly", "areas": areas}]}, today=TODAY)
        self.assertIn("## Trademark records", text)
        self.assertIn("- Scoutly: mark: SCOUTLEE · owner: Acme Inc. · status: live, reg. 1234567 · goods: "
                      "downloadable recruiting software · date: 2021-03-04", text)
        self.assertIn("- Scoutly: Trademarks: record for SKOUTLY lacks owner, goods, date", text)
        areas["trademarks"] = {"light": "yellow", "note": "similar mark"}
        text = nc.render({"candidates": [{"name": "Scoutly", "areas": areas}]}, today=TODAY)
        self.assertIn("- Scoutly: Trademarks: light recorded with no mark record", text)


class Ledger(unittest.TestCase):
    def test_each_area_is_searched_with_source_and_date_or_skipped(self):
        doc = nc.probe(["Scoutly"], "CO", fetch=fetcher(GOOD))
        cand = doc["candidates"][0]
        cand["areas"]["entity"] = {"light": "yellow", "note": "Scoutly LLC, unrelated field", "searched": [
            {"source": "Colorado Secretary of State", "query": "scoutly", "date": "2026-12-20"},
            {"url": "https://data.colorado.gov/resource/4ykn-tg5h.json", "query": "scoutly", "date": "2026-12-20"}]}
        cand["areas"]["trademarks"] = {"light": "green", "note": "no live mark close", "searched": [
            {"source": "USPTO Trademark Search", "query": "CM:scoutly*", "date": "2026-12-19"},
            {"source": "WIPO Global Brand Database", "query": "scoutly", "date": "2026-12-20"}]}
        cand["areas"]["patents"] = {"light": "red", "note": "claimed without a record"}
        text = nc.render(doc, today=TODAY)
        part = text.split("## Coverage ledger")[1].split("\n## ")[0]
        self.assertIn("### Scoutly", part)
        self.assertRegex(part, r"- Domains: searched: registry RDAP \(\d{4}-\d\d-\d\d, 2 checks\); DNS name servers "
                               r"\(\d{4}-\d\d-\d\d, 3 checks, 3 without a usable answer\)")
        self.assertIn("- Legal entity (CO): searched: Colorado Secretary of State (2026-12-20); "
                      "https://data.colorado.gov/resource/4ykn-tg5h.json (2026-12-20) [unverified source, does not "
                      "count]", part)
        self.assertIn("- Trademarks: searched: USPTO Trademark Search: searched 2026-12-19; TMview: not checked; "
                      "WIPO Global Brand Database: searched 2026-12-20", part)
        self.assertIn("- DBA (CO): skipped", part)
        self.assertIn("- Logo / slogan: skipped", part)
        self.assertIn("- Patents: skipped: light recorded with no search record", part)
        self.assertRegex(part, r"- Handles / stores: searched: GitHub user .*App Store search .*npm registry .*PyPI")
        self.assertRegex(part, r"- Real use: searched: Hacker News search .*GitHub repository search")
        self.assertIn("- Evidence log: 11 network checks, 3 without a usable answer", part)
        self.assertEqual(len(re.findall(r"^- .*: (?:searched|skipped)", part, re.M)), 8)

    def test_trademarks_with_no_record_lists_every_manual_source_as_not_checked(self):
        text = nc.render({"candidates": [{"name": "X", "areas": {}}]}, today=TODAY)
        self.assertIn("- Trademarks: skipped (USPTO Trademark Search: not checked; TMview: not checked; "
                      "WIPO Global Brand Database: not checked)", text)


class Verdict(unittest.TestCase):
    def test_every_combination_of_lights_gives_no_false_green(self):
        keys = [key for key, _ in nc.AREAS]
        combos = false_greens = plain = 0
        for lights in itertools.product(("green", "yellow", "red", "unknown"), repeat=len(keys)):
            combos += 1
            areas = {key: {"light": light} for key, light in zip(keys, lights)}
            label, reason = nc.verdict(areas)
            blocked = any(areas[key]["light"] == "red" for key in nc.BLOCKING)
            unknown = "unknown" in lights
            plain += label == "advance"
            if label == "advance" and (blocked or unknown or set(lights) != {"green"}):
                false_greens += 1
            # the gates, one by one
            self.assertEqual(label.endswith("discard"), blocked, lights)
            self.assertEqual(label.startswith("provisional "), unknown, lights)
            self.assertIn(label.replace("provisional ", ""), ("advance", "advance, with review", "discard"))
            if not blocked:
                review = "yellow" in lights or "red" in lights
                self.assertEqual(label.endswith("advance, with review"), review, lights)
            for key, light in zip(keys, lights):
                if light == "unknown":
                    self.assertIn(dict(nc.AREAS)[key].lower(), reason.split("not checked: ")[1])
        print("verdict combinations=%d false_greens=%d plain_advance=%d" % (combos, false_greens, plain))
        self.assertEqual((combos, false_greens, plain), (4 ** 8, 0, 1))

    def test_only_trademarks_and_use_discard(self):
        self.assertEqual(nc.BLOCKING, ("trademarks", "use"))
        for key, _ in nc.AREAS:
            areas = dict(all_green(), **{key: {"light": "red"}})
            want = "discard" if key in ("trademarks", "use") else "advance, with review"
            self.assertEqual(nc.verdict(areas)[0], want, key)
        everything_else_red = {key: {"light": "green" if key in nc.BLOCKING else "red"} for key, _ in nc.AREAS}
        self.assertEqual(nc.verdict(everything_else_red)[0], "advance, with review")
        self.assertEqual(nc.verdict({})[0], "provisional advance")


class Render(unittest.TestCase):
    DOC = {"category": "job-search software", "classes": [9, 35, 42], "state": "MA", "checked": "2026-12-20",
           "candidates": [
               {"name": "Drafted", "areas": all_green() | {
                   "trademarks": {"light": "red", "note": "DRAFTED reg. 5046157 live"}}},
               {"name": "Clean", "areas": all_green()},
               {"name": "Half", "areas": {"domains": {"light": "yellow", "note": ".com parked"}},
                "could_not_verify": ["half.io: no RDAP"]}]}

    def test_matrix_verdict_top_pick_and_closing_lines(self):
        out = nc.render(self.DOC, today=TODAY)
        self.assertIn("| Area | Drafted | Clean | Half |", out)
        self.assertEqual(sum(out.count("| %s |" % label) for _, label in nc.AREAS), 8)
        self.assertIn("**discard** (conflict in trademarks)", out)
        self.assertIn("**advance** (no hit in the listed searches of all 8 areas)", out)
        self.assertIn("**provisional advance, with review** (review domains; not checked: legal entity, "
                      "logo / slogan, dba, patents, trademarks, handles / stores, real use)", out)
        self.assertIn("**Top pick: Clean (advance).**", out)
        self.assertIn(nc.LEGEND, out)
        self.assertEqual(nc.LEGEND, "🟢 no hit in listed searches · 🟡 review · 🔴 conflict · ⚪ not checked")
        self.assertIn("## Coverage ledger", out)
        self.assertIn("## Could not verify", out)
        self.assertIn("Half: trademarks was not checked", out)
        self.assertIn("Half: half.io: no RDAP", out)
        self.assertTrue(out.rstrip().endswith(
            "Seek professional clearance before major spending.\nScreening only, not legal advice."))

    def test_could_not_verify_lists_an_area_once(self):
        doc = {"candidates": [{"name": "X", "areas": {}, "could_not_verify": [
            "Legal entity: https://example.test/search (type X)", "Logo/slogan: none supplied"]}]}
        out = nc.render(doc, today=TODAY)
        self.assertNotIn("X: legal entity was not checked", out)
        self.assertNotIn("X: logo / slogan was not checked", out)
        self.assertIn("X: Legal entity: https://example.test/search", out)
        self.assertIn("X: patents was not checked", out)

    def test_unchecked_area_is_never_green(self):
        out = nc.render({"candidates": [{"name": "X", "areas": {}}]}, today=TODAY)
        self.assertEqual(out.count("⚪ not checked |"), 8)
        self.assertIn("**Top pick: X (provisional advance).**", out)

    def test_red_handle_or_domain_does_not_discard(self):
        doc = {"candidates": [{"name": "A", "areas": all_green() | {"domains": {"light": "red", "note": "held"},
                                                                    "handles": {"light": "red", "note": "held"}}}]}
        out = nc.render(doc, today=TODAY)
        self.assertIn("**advance, with review** (conflict in domains, handles / stores)", out)
        self.assertIn("**Top pick: A (advance, with review).**", out)

    def test_no_pick_when_every_candidate_is_discarded(self):
        doc = {"candidates": [{"name": "A", "areas": {"use": {"light": "red", "note": "active rival"}}},
                              {"name": "B", "areas": all_green() | {"trademarks": {"light": "red", "note": "live"}}}],
               "website_plan": PLAN}
        out = nc.render(doc, today=TODAY)
        self.assertIn("**No pick: every candidate has a conflict.**", out)
        self.assertNotIn("Top pick", out)
        self.assertIn("**provisional discard** (conflict in real use; not checked:", out)

    def test_no_text_the_script_writes_says_clear_free_or_safe(self):
        probe_ok = nc.probe(["DraftYou", "Scoutly"], "TX", [9, 42], "job-search software", fetch=fetcher(GOOD))
        probe_bad = nc.probe(["Phresh"], "NY", fetch=fetcher({part: (500, HTML) for part in GOOD}))
        taken = dict(GOOD, **{"/domain/": registered(["ns1.sedoparking.com"]),
                              "registry.npmjs.org": (200, {"name": "kwik"}),
                              "api.github.com/users": (200, {"login": "kwik"})})
        probe_taken = nc.probe(["Kwik"], "CO", fetch=fetcher(taken), all_tlds=True)
        texts = [nc.render(self.DOC, today=TODAY), plan_report(), plan_report(hosting=[{"name": "NoPrice"}]),
                 nc.render({"candidates": []}, today=TODAY), nc.LEGEND, nc.DISCLAIMER, nc.PROFESSIONAL]
        for doc in (probe_ok, probe_bad, probe_taken):
            texts += [nc.render(doc, today=TODAY), json.dumps(doc, ensure_ascii=False)]
        for state in list(nc.STATES) + ["OH"]:
            texts.append(json.dumps(nc.links("TalentCombine", state, [9, 35], "software", "BO")))
        for combo in itertools.product(("green", "yellow", "red", "unknown"), repeat=4):
            areas = {key: {"light": combo[i % 4]} for i, (key, _) in enumerate(nc.AREAS)}
            texts.append(" ".join(nc.verdict(areas)))
        self.assertGreater(len(texts), 270)
        for text in texts:
            self.assertIsNone(PROMISE.search(text), PROMISE.search(text) and text[max(
                0, PROMISE.search(text).start() - 60):PROMISE.search(text).end() + 20])
        states = {r["state"] for doc in (probe_ok, probe_bad, probe_taken) for c in doc["candidates"]
                  for r in c["evidence"]["domains"]}
        self.assertEqual(states, {"no record", "parked", "unknown"})


if __name__ == "__main__":
    unittest.main()
