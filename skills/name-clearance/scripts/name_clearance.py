#!/usr/bin/env python3
"""name-clearance: read-only screen of 1-3 brand names.

Three commands, python3 standard library only, HTTP GET over https only:

  probe   live checks that need no login (domains over RDAP, GitHub handle and
          repositories, App Store, npm, PyPI, Hacker News), a log of every
          check, and a starter findings file
  links   the exact URL or query for every check a person has to run
  render  the traffic-light matrix, gated verdict, coverage ledger and top pick
          from a findings file, and the website plan (cost against needs)

It never buys, registers, signs up, files or posts a form. It fails closed: an
answer that is not exactly the expected shape (rate limit, error page, CAPTCHA,
cut-off or empty body) is "unknown", shown as "not checked", never good news.
"""
import argparse
import collections
import datetime
import http.client
import json
import re
import ssl
import sys
import time
import urllib.parse

AGENT = "name-clearance/2.0 (read-only screening)"
TLDS = ("com", "ai", "io", "app")
BOOTSTRAP_URL = "https://data.iana.org/rdap/dns.json"
# Used only when the IANA list cannot be read. Checked live 2026-12-20. A server taken from here can
# show that a name is registered; its 404 is never read as "no record".
RDAP_FALLBACK = {
    "com": "https://rdap.verisign.com/com/v1/",
    "ai": "https://rdap.identitydigital.services/rdap/",
    "app": "https://pubapi.registry.google/rdap/",
}
DOH_URL = "https://dns.google/resolve"
# Name-server fragments that usually mean a parked or for-sale domain.
PARKING = ("sedo", "udag", "afternic", "dan.com", "bodis", "parkingcrew", "above.com", "hugedomains",
           "uniregistry", "parklogic", "namebrightdns", "dsredirection", "undeveloped", "sav.com",
           "domaincontrol.com/park", "parkpage", "cashparking", "voodoo.com")
AREAS = (("domains", "Domains"), ("entity", "Legal entity"), ("logos", "Logo / slogan"), ("dba", "DBA"),
         ("patents", "Patents"), ("trademarks", "Trademarks"), ("handles", "Handles / stores"),
         ("use", "Real use"))
LIGHTS = {"green": "🟢", "yellow": "🟡", "red": "🔴", "unknown": "⚪"}
LEGEND = "🟢 no hit in listed searches · 🟡 review · 🔴 conflict · ⚪ not checked"
DISCLAIMER = "Screening only, not legal advice."
PROFESSIONAL = "Seek professional clearance before major spending."
# The only areas where a red light ends the candidate: someone else already holds the right.
BLOCKING = ("trademarks", "use")
# Which area each logged network check belongs to, for the coverage ledger.
CHECK_AREA = {"registry RDAP": "domains", "DNS name servers": "domains", "GitHub user": "handles",
              "App Store search": "handles", "npm registry": "handles", "PyPI": "handles",
              "Hacker News search": "use", "GitHub repository search": "use"}
# Manual trademark sources. One missing from the search record is shown as "not checked".
TM_SOURCES = (("USPTO Trademark Search", ("uspto",)), ("TMview", ("tmview", "tmdn")),
              ("WIPO Global Brand Database", ("wipo", "branddb")))
# Open-data sets whose field names are not confirmed: links only, never evidence for a green.
UNVERIFIED_HOSTS = ("data.colorado.gov", "data.ny.gov")
PRICE_MAX_AGE_DAYS = 90

# Area 9, the website plan. What the business needs from its site, asked before any price is read.
NEEDS = (("site_type", "Site type"), ("traffic", "Traffic"), ("login", "Logins"), ("database", "Database"),
         ("payments", "Payments"), ("email", "Email"), ("team", "Team"), ("budget", "Budget"),
         ("growth", "Growth in 12 months"))
LOCK_IN = {"low": 0, "medium": 1, "high": 2}
# Official price pages to read live. Prices are never written here: they change.
PLAN_SOURCES = {
    "registrars": [("Cloudflare Registrar", "https://www.cloudflare.com/products/registrar/"),
                   ("Porkbun", "https://porkbun.com/products/domains"),
                   ("Squarespace Domains", "https://domains.squarespace.com/")],
    "static or landing": [("Cloudflare Pages", "https://pages.cloudflare.com/"),
                          ("GitHub Pages", "https://docs.github.com/en/pages/getting-started-with-github-pages/"
                                           "github-pages-limits"),
                          ("Netlify", "https://www.netlify.com/pricing/")],
    "web app": [("Vercel", "https://vercel.com/pricing"), ("Render", "https://render.com/pricing"),
                ("Cloudflare Workers", "https://developers.cloudflare.com/workers/platform/pricing/"),
                ("Supabase (database and logins)", "https://supabase.com/pricing")],
    "e-commerce": [("Shopify", "https://www.shopify.com/pricing"),
                   ("Squarespace", "https://www.squarespace.com/pricing")],
    "email": [("Cloudflare Email Routing (forwarding only)", "https://developers.cloudflare.com/email-routing/"),
              ("Google Workspace", "https://workspace.google.com/pricing"),
              ("Zoho Mail", "https://www.zoho.com/mail/zohomail-pricing.html")],
}

STATES = {
    "MA": {"name": "Massachusetts", "oc": "us_ma",
           "entity": "https://corp.sec.state.ma.us/corpweb/CorpSearch/CorpSearch.aspx",
           "entity_how": "Search by entity name; try the name alone and with LLC / Inc.",
           "dba": "City or town clerk where the business is run (business certificate, M.G.L. c. 110 s. 5). "
                  "There is no statewide DBA list: search or call that clerk's office."},
    "DE": {"name": "Delaware", "oc": "us_de",
           "entity": "https://icis.corp.delaware.gov/ecorp/entitysearch/namesearch.aspx",
           "entity_how": "Has a CAPTCHA: the owner runs it. Name reservation is a paid filing, do not start it.",
           "dba": "Trade names: Delaware One Stop / Division of Revenue trade-name search "
                  "(https://onestop.delaware.gov). Confirm the current office before relying on it."},
    "WY": {"name": "Wyoming", "oc": "us_wy",
           "entity": "https://wyobiz.wyo.gov/Business/FilingSearch.aspx",
           "entity_how": "Filing search covers entities and trade names in one list.",
           "dba": "State level: trade names are filed with the Secretary of State (same filing search)."},
    "FL": {"name": "Florida", "oc": "us_fl",
           "entity": "https://search.sunbiz.org/Inquiry/CorporationSearch/ByName",
           "entity_how": "Sunbiz search by name.",
           "dba": "State level: Sunbiz fictitious name search "
                  "(https://dos.sunbiz.org/ficinam.html)."},
    "TX": {"name": "Texas", "oc": "us_tx",
           "entity": "https://comptroller.texas.gov/taxes/franchise/account-status/search",
           "entity_how": "No-cost Comptroller taxable-entity search. The Secretary of State's SOSDirect is a "
                         "paid login: the owner runs it if needed.",
           "dba": "Assumed name: county clerk of each county where business is done; corporations and LLCs "
                  "also file with the Secretary of State."},
    "CA": {"name": "California", "oc": "us_ca",
           "entity": "https://bizfileonline.sos.ca.gov/search/business",
           "entity_how": "bizfile Online business search.",
           "dba": "Fictitious business name: county clerk-recorder of the principal county."},
    "CO": {"name": "Colorado", "oc": "us_co",
           "entity": "https://www.sos.state.co.us/biz/BusinessEntityCriteriaExt.do",
           "entity_how": "Secretary of State business search by name. Confirm the page before relying on it.",
           "dba": "State level: trade names are filed with the Secretary of State (same business search).",
           "open_data": ("https://data.colorado.gov/resource/4ykn-tg5h.json", "entityname")},
    "NY": {"name": "New York", "oc": "us_ny",
           "entity": "https://apps.dos.ny.gov/publicInquiry/",
           "entity_how": "Department of State corporation and business entity search. Confirm the page before "
                         "relying on it.",
           "dba": "Assumed name: corporations and LLCs file with the Department of State; sole owners and "
                  "partnerships with the county clerk of each county of business.",
           "open_data": ("https://data.ny.gov/resource/n9v6-gdp6.json", "current_entity_name")},
}


def split_words(name):
    """DraftYou -> ['draft', 'you']; 'talent draft' -> ['talent', 'draft']."""
    parts = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", name.replace("-", " ").replace("_", " "))
    return [p.lower() for p in parts] or [slug(name)]


def slug(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def domain_variants(name):
    """Exact label first, then the close variants: plural and hyphenated."""
    base, words = slug(name), split_words(name)
    out = [base]
    if not base.endswith("s"):
        out.append(base + "s")
    if len(words) > 1:
        out.append("-".join(words))
    return out


# ---- One confusable-variant engine: the same rules decide "sounds alike", "looks alike" and
# ---- which spellings every search is repeated with.

def sound_key(name):
    """A simple phonetic key: names that read the same aloud get the same key (Kwik = Quick)."""
    key = re.sub(r"[^a-z]", "", name.lower())
    key = re.sub(r"(.)\1+", r"\1", key)          # doubled letters, as written
    key = key.replace("ph", "f")
    key = re.sub(r"c(?=[eiy])", "s", key)
    key = key.replace("ck", "k").replace("q", "k").replace("c", "k")
    key = key.replace("x", "ks").replace("z", "s").replace("y", "i")
    key = key.replace("w", "u")                  # vowel folding: kw / qu / ku read the same
    key = re.sub(r"(.)\1+", r"\1", key)          # and as heard
    if len(key) > 3 and key.endswith("s"):       # plural
        key = key[:-1]
    return key


def look_key(name):
    """A key for names that look the same on a screen: 0/o, 1/l/I, rn/m, vv/w, 5/s."""
    key = re.sub(r"[^A-Za-z0-9]", "", name)
    key = key.replace("I", "l").replace("1", "l").replace("0", "o").replace("5", "s").lower()
    return key.replace("rn", "m").replace("vv", "w")


def within_one_edit(a, b):
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    if len(a) == len(b):
        return a[i + 1:] == b[i + 1:]
    return a[i:] == b[i + 1:]


def confusable(a, b):
    """True when two names sound alike, look alike, or differ by one sound.

    The one-sound rule needs keys of 4 or more letters and the same first sound, so Apple and
    Maple stay apart while Flickr and Flicker do not.
    """
    sa, sb = sound_key(a), sound_key(b)
    if not sa or not sb:
        return bool(slug(a)) and slug(a) == slug(b)
    if sa == sb or look_key(a) == look_key(b):
        return True
    return min(len(sa), len(sb)) >= 4 and sa[0] == sb[0] and within_one_edit(sa, sb)


SWAPS = (("ph", "f"), ("ck", "k"), ("c", "k"), ("qu", "kw"), ("y", "i"), ("z", "s"), ("x", "ks"), ("ou", "u"),
         ("ee", "ea"), ("ed", "d"), ("er", "r"), ("rn", "m"), ("l", "1"), ("o", "0"))


def spelling_variants(name):
    """Other spellings a buyer could confuse with the name. Each one passes confusable()."""
    base = slug(name)
    tries = []
    for a, b in SWAPS:
        for src, dst in ((a, b), (b, a)):
            if src in base:
                tries.append(base.replace(src, dst, 1))
    tries.append(re.sub(r"(.)\1", r"\1", base))                      # doubled letter dropped
    tries.append(base[:-1] if base.endswith("s") else base + "s")    # plural
    out = []
    for v in tries:
        if v and v != base and v not in out and confusable(base, v):
            out.append(v)
    return out


def search_variants(name):
    """What to type in every search: the name, its words, and its confusable spellings."""
    base, words = slug(name), split_words(name)
    out = [base]
    if len(words) > 1:
        out.append(" ".join(words))
        out.extend(w for w in words if len(w) > 3)
    out.extend(spelling_variants(name))
    if len(words) > 2:
        out.append("".join(w[0] for w in words))                     # abbreviation
    seen, uniq = set(), []
    for v in out:
        if v and v not in seen:
            seen.add(v)
            uniq.append(v)
    return uniq


# ---- Network: GET only, and every answer is validated before it means anything.

# status 0 = no answer. body: "empty", "json" (data holds it) or "other" (HTML, cut-off JSON, ...).
Reply = collections.namedtuple("Reply", "status data body")


class Fetcher:
    """GET only, paced per host, with a short retry on 429."""

    def __init__(self, pause=1.5, retries=2, sleep=time.sleep, opener=None):
        self.pause, self.retries, self.sleep = pause, retries, sleep
        self.last = {}
        self.opener = opener or self._open

    @staticmethod
    def _open(url):
        """One HTTPS GET. https only: no file or other scheme can reach this, and no redirect is followed."""
        parts = urllib.parse.urlsplit(url)
        if parts.scheme != "https" or not parts.hostname:
            return 0, b""
        # https only (checked above), certificates verified by the default context
        conn = http.client.HTTPSConnection(  # nosemgrep: python.lang.security.audit.httpsconnection-detected.httpsconnection-detected
            parts.hostname, timeout=20, context=ssl.create_default_context())
        try:
            conn.request("GET", parts.path + ("?" + parts.query if parts.query else ""), headers={
                "User-Agent": AGENT, "Accept": "application/rdap+json, application/json"})
            resp = conn.getresponse()
            return resp.status, resp.read(2_000_000)
        except (http.client.HTTPException, OSError, ValueError):
            return 0, b""
        finally:
            conn.close()

    def get(self, url):
        """Returns Reply(status, data, body). A timeout or any other failure is status 0."""
        host = urllib.parse.urlsplit(url).netloc
        status, body = 0, b""
        for attempt in range(self.retries + 1):
            wait = self.pause - (time.monotonic() - self.last.get(host, -1e9))
            if wait > 0:
                self.sleep(wait)
            try:
                status, body = self.opener(url)
            except Exception:                     # fail closed: no answer, whatever went wrong
                status, body = 0, b""
            self.last[host] = time.monotonic()
            if status != 429:
                break
            self.sleep(self.pause * 4 * (attempt + 1))
        if not isinstance(status, int) or isinstance(status, bool):
            status = 0
        if isinstance(body, str):
            body = body.encode()
        if not isinstance(body, (bytes, bytearray)) or not body.strip():
            return Reply(status, None, "empty")
        try:
            return Reply(status, json.loads(body), "json")
        except ValueError:
            return Reply(status, None, "other")


def now_utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def record(log, source, url, reply, outcome):
    """One line of the evidence log per network check."""
    if log is not None:
        log.append({"source": source, "url": url, "status": reply.status, "outcome": outcome, "at": now_utc()})
    return outcome


def problem(reply):
    """Why an answer could not be used, in a few words."""
    if reply.status == 429:
        return "rate limited (429)"
    if reply.status == 0:
        return "no answer"
    if reply.status == 200:
        return "200 with %s" % {"empty": "an empty body", "other": "a body that is not JSON"}.get(
            reply.body, "JSON of an unexpected shape")
    if reply.status == 404:
        return "404 with %s" % {"other": "a body that is not JSON"}.get(reply.body, "an unexpected body")
    return "HTTP %s" % reply.status


class Bases(dict):
    """TLD -> RDAP server. `listed`: TLDs read from the IANA list in this run. `insecure`: TLDs the
    list gives only an http server for (no https, so not asked)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.listed, self.insecure = set(), set()


def rdap_bases(fetch, log=None):
    reply = fetch.get(BOOTSTRAP_URL)
    bases = Bases()
    services = reply.data.get("services") if reply.status == 200 and isinstance(reply.data, dict) else None
    for entry in services if isinstance(services, list) else []:
        if not (isinstance(entry, list) and len(entry) == 2 and all(isinstance(x, list) for x in entry)):
            continue
        tlds, urls = entry
        secure = [u for u in urls if isinstance(u, str) and u.startswith("https://")]
        for tld in (t.lower() for t in tlds if isinstance(t, str)):
            if secure:
                bases[tld] = secure[0]
                bases.listed.add(tld)
            elif urls:
                bases.insecure.add(tld)
    record(log, "IANA RDAP list", BOOTSTRAP_URL, reply, "read" if bases.listed else "unknown")
    if not bases.listed:
        bases.update(RDAP_FALLBACK)
    return bases


def check_domain(domain, bases, fetch, log=None):
    """no record | registered | parked | unknown, with the evidence it rests on."""
    tld = domain.rsplit(".", 1)[-1]
    base = bases.get(tld)
    if tld in getattr(bases, "insecure", ()) or (base and not base.startswith("https://")):
        return dns_only(domain, fetch, log, "the IANA list gives only an http RDAP server for this TLD")
    if not base:
        return dns_only(domain, fetch, log, "this TLD has no public RDAP")
    url = base.rstrip("/") + "/domain/" + domain
    reply = fetch.get(url)
    data = reply.data
    row = {"domain": domain, "url": url}
    if reply.status == 200 and isinstance(data, dict) and (
            data.get("objectClassName") == "domain" or isinstance(data.get("ldhName"), str)) and (
            str(data.get("ldhName") or domain).rstrip(".").lower() == domain):
        servers = sorted(ns["ldhName"].lower() for ns in data.get("nameservers") or []
                         if isinstance(ns, dict) and isinstance(ns.get("ldhName"), str))
        events = {e.get("eventAction"): str(e.get("eventDate") or "")[:10] for e in data.get("events") or []
                  if isinstance(e, dict)}
        parked = any(p in ns for ns in servers for p in PARKING)
        note = "registered %s" % events.get("registration", "date n/a")
        if events.get("expiration"):
            note += ", expires %s" % events["expiration"]
        if parked:
            note += "; name servers look parked or for sale (%s)" % ", ".join(servers[:2])
        state = record(log, "registry RDAP", url, reply, "parked" if parked else "registered")
        return dict(row, state=state, source="registry RDAP 200", nameservers=servers, note=note)
    if reply.status == 404:
        # Verisign answers 404 with an EMPTY body for an unregistered .com; others send RDAP error JSON.
        if tld not in getattr(bases, "listed", ()):
            reason = "404 from a server the IANA list did not confirm in this run"
        elif reply.body == "other":
            reason = problem(reply)
        elif isinstance(data, dict) and data.get("errorCode") not in (None, 404, "404"):
            reason = "404 with another error code in the body"
        else:
            record(log, "registry RDAP", url, reply, "no record")
            return dict(row, state="no record", source="registry RDAP 404",
                        note="the registry has no record; a premium registry price is not visible here")
    else:
        reason = problem(reply)
    record(log, "registry RDAP", url, reply, "unknown")
    return dict(row, state="unknown", source="registry RDAP", note=reason,
                owner_check="https://lookup.icann.org/en/lookup?name=" + domain)


def dns_only(domain, fetch, log=None, why="this TLD has no public RDAP"):
    """No usable RDAP for the TLD (.io on 2026-12-20). DNS can show use, never the absence of an owner."""
    url = DOH_URL + "?" + urllib.parse.urlencode({"name": domain, "type": "NS"})
    reply = fetch.get(url)
    data = reply.data
    check = "https://lookup.icann.org/en/lookup?name=" + domain
    ok = reply.status == 200 and isinstance(data, dict)
    answers = data.get("Answer") if ok else None
    if ok and data.get("Status") == 0 and isinstance(answers, list) and answers:
        servers = sorted(str(a.get("data", "")).rstrip(".").lower() for a in answers if isinstance(a, dict))
        parked = any(p in ns for ns in servers for p in PARKING)
        state = record(log, "DNS name servers", url, reply, "parked" if parked else "registered")
        return {"domain": domain, "url": url, "state": state, "source": "DNS name servers", "nameservers": servers,
                "note": "has name servers" + ("; look parked or for sale" if parked else "")}
    note = why
    if ok and data.get("Status") == 3:
        note += "; DNS has no record (a registered name can have no DNS)"
    record(log, "DNS name servers", url, reply, "unknown")
    return {"domain": domain, "url": url, "state": "unknown", "source": "DNS only", "note": note,
            "owner_check": check}


def domain_light(rows, base):
    """Green needs "no record" for the exact .com. Unknown never counts as good news."""
    exact = {r["domain"].rsplit(".", 1)[-1]: r["state"] for r in rows if r["domain"].rsplit(".", 1)[0] == base}
    if exact.get("com") == "no record":
        return "green"
    if exact.get("com") in ("unknown", None):
        return "unknown"
    if any(state == "no record" for tld, state in exact.items() if tld != "com") or exact.get("com") == "parked":
        return "yellow"
    if any(state == "unknown" for state in exact.values()):
        return "yellow"
    return "red"


def named_lookup(source, url, page, fetch, log, taken, absent):
    """A 200/404 lookup of one exact name. taken(data) and absent(data) validate the two answers."""
    reply = fetch.get(url)
    data = reply.data if isinstance(reply.data, dict) else {}
    if reply.status == 200 and taken(data):
        state = "taken"
    elif reply.status == 404 and absent(data):
        state = "no record"
    else:
        state = "unknown"
    out = {"site": source, "state": record(log, source, url, reply, state), "url": page}
    if state == "unknown":
        out["note"] = problem(reply)
    return out


def same_text(value, expected):
    return isinstance(value, str) and value.strip().lower() == expected


def check_github(handle, fetch, log=None):
    """GitHub user or organisation. 404 must be GitHub's own JSON; 200 must carry the login."""
    out = named_lookup("GitHub user", "https://api.github.com/users/" + handle, "https://github.com/" + handle,
                       fetch, log, lambda d: same_text(d.get("login"), handle.lower()),
                       lambda d: same_text(d.get("message"), "not found"))
    return dict(out, site="GitHub", handle=handle)


def check_npm(name, fetch, log=None):
    key = slug(name)
    return named_lookup("npm registry", "https://registry.npmjs.org/" + key, "https://www.npmjs.com/package/" + key,
                        fetch, log, lambda d: isinstance(d.get("name"), str) and bool(d["name"]),
                        lambda d: same_text(d.get("error"), "not found"))


def check_pypi(name, fetch, log=None):
    key = slug(name)
    return named_lookup("PyPI", "https://pypi.org/pypi/%s/json" % key, "https://pypi.org/project/%s/" % key,
                        fetch, log, lambda d: isinstance(d.get("info"), dict),
                        lambda d: same_text(d.get("message"), "not found"))


def is_count(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def check_app_store(name, fetch, log=None):
    """Apple's public search API: apps whose title contains the name."""
    url = "https://itunes.apple.com/search?" + urllib.parse.urlencode(
        {"term": name, "entity": "software", "country": "us", "limit": 25})
    reply = fetch.get(url)
    data = reply.data
    if not (reply.status == 200 and isinstance(data, dict) and isinstance(data.get("results"), list)
            and is_count(data.get("resultCount"))):
        record(log, "App Store search", url, reply, "unknown")
        return {"state": "unknown", "hits": [], "url": url, "note": problem(reply)}
    key = slug(name)
    hits = [{"app": r.get("trackName"), "seller": r.get("sellerName"), "url": r.get("trackViewUrl")}
            for r in data["results"] if isinstance(r, dict) and key in slug(str(r.get("trackName") or ""))]
    state = record(log, "App Store search", url, reply, "taken" if hits else "no hit")
    return {"state": state, "hits": hits[:5], "url": url}


def check_hn(name, fetch, log=None):
    """Hacker News search: how often the name shows up, and the top titles. A review signal, not a conflict."""
    url = "https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode({"query": name})
    reply = fetch.get(url)
    data = reply.data
    if not (reply.status == 200 and isinstance(data, dict) and isinstance(data.get("hits"), list)
            and is_count(data.get("nbHits"))):
        record(log, "Hacker News search", url, reply, "unknown")
        return {"state": "unknown", "count": 0, "exact": 0, "titles": [], "url": url, "note": problem(reply)}
    titles = [str(h.get("title") or h.get("story_title") or "") for h in data["hits"] if isinstance(h, dict)]
    titles = [t for t in titles if t]
    exact = [t for t in titles if slug(name) in slug(t)]
    state = record(log, "Hacker News search", url, reply, "mentions" if data["nbHits"] else "no hit")
    return {"state": state, "count": data["nbHits"], "exact": len(exact), "titles": (exact or titles)[:5],
            "url": url}


def check_github_repos(name, fetch, log=None):
    """GitHub repository search by name: projects already using the word."""
    key = slug(name)
    url = "https://api.github.com/search/repositories?q=%s+in:name&per_page=20" % urllib.parse.quote(key)
    reply = fetch.get(url)
    data = reply.data
    if not (reply.status == 200 and isinstance(data, dict) and isinstance(data.get("items"), list)
            and is_count(data.get("total_count")) and data.get("incomplete_results") is not True):
        record(log, "GitHub repository search", url, reply, "unknown")
        return {"state": "unknown", "count": 0, "exact": [], "url": url, "note": problem(reply)}
    exact = [{"repo": r.get("full_name"), "url": r.get("html_url"), "stars": r.get("stargazers_count")}
             for r in data["items"] if isinstance(r, dict) and slug(str(r.get("name") or "")) == key]
    state = "taken" if exact else "similar" if data["total_count"] else "no hit"
    record(log, "GitHub repository search", url, reply, state)
    return {"state": state, "count": data["total_count"], "exact": exact[:5], "url": url}


HANDLE_PROBES = (("github", "GitHub"), ("app_store", "App Store"), ("npm", "npm"), ("pypi", "PyPI"))


def probe_hits(evidence):
    """Exact-name hits the probes found: (handles and stores, real use)."""
    evidence = evidence or {}
    handles = [label for key, label in HANDLE_PROBES if (evidence.get(key) or {}).get("state") == "taken"]
    use = []
    repos, news = evidence.get("github_repos") or {}, evidence.get("hacker_news") or {}
    if repos.get("exact"):
        use.append("%d GitHub repositories with the exact name" % len(repos["exact"]))
    if news.get("exact"):
        use.append("%d Hacker News titles with the name" % news["exact"])
    return handles, use


def probe_areas(evidence):
    """What the probes alone can say about handles and real use: review, or not checked. Never green."""
    handles, use = probe_hits(evidence)
    news = evidence.get("hacker_news") or {}
    out = {"handles": {"light": "yellow" if handles else "unknown", "by": "probe",
                       "note": ("exact name on " + ", ".join(handles) + "; " if handles else "")
                       + "social profiles not checked"},
           "use": {"light": "yellow" if use else "unknown", "by": "probe",
                   "note": ("; ".join(use) + "; " if use else "") + "web search not run"
                   + ("; %d Hacker News mentions" % news["count"] if news.get("count") and not use else "")}}
    return out


def or_query(stems):
    return " OR ".join('"%s"' % s for s in stems)


def links(name, state="MA", classes=(), category="", country=""):
    """Every check a person may have to run, as a ready URL or a query to paste."""
    q, base = urllib.parse.quote, slug(name)
    phrase = " ".join(split_words(name)) if len(split_words(name)) > 1 else name
    st = STATES.get(state.upper())
    ic = " OR ".join("%03d" % int(c) for c in classes)
    stems = search_variants(name)
    spellings = spelling_variants(name)
    exact_or = or_query([phrase] + spellings[:4])
    repeat = ("Repeat each search with the confusable spellings: %s" % ", ".join(spellings), "") if spellings else None
    out = {
        "domains": [("ICANN lookup", "https://lookup.icann.org/en/lookup?name=%s.com" % base),
                    ("ICANN lookup (.io has no RDAP)", "https://lookup.icann.org/en/lookup?name=%s.io" % base)],
        "entity": [("OpenCorporates", "https://opencorporates.com/companies?q=%s%s" % (
            q(name), "&jurisdiction_code=" + st["oc"] if st else ""))],
        "logos": [("USPTO Trademark Search, image search beta (USPTO.gov account: owner signs in, uploads the logo)",
                   "https://tmsearch.uspto.gov/search/search-information"),
                  ("USPTO design search codes (find the code for the logo's shapes, then search DC:<code>)",
                   "https://www.uspto.gov/DesignSearchCodes"),
                  ("Google Lens (owner uploads the logo)", "https://lens.google.com/"),
                  ("TinEye (owner uploads the logo)", "https://tineye.com/"),
                  ("Slogan: search it as a word mark, in quotes", "https://tmsearch.uspto.gov/search/search-information")],
        "dba": [],
        "patents": [("Google Patents (no login)", "https://patents.google.com/?q=%s" % q(exact_or)),
                    ("USPTO Patent Public Search (no charge; an account rule was announced for 2026-12-04 and "
                     "postponed, so it may ask for a login) query: %s" % exact_or,
                     "https://ppubs.uspto.gov/pubwebapp/")],
        "trademarks": [("USPTO Trademark Search (official) query: CM:(%s)%s" % (
                            " OR ".join(s.replace(" ", "") + "*" for s in [stems[0]] + spellings[:4]),
                            " AND IC:(%s)" % ic if ic else ""),
                        "https://tmsearch.uspto.gov/search/search-information"),
                       ("TMview (EU and partner offices; type the name and each spelling)",
                        "https://www.tmdn.org/tmview/"),
                       ("WIPO Global Brand Database", "https://branddb.wipo.int/en/quicksearch?by=brandName&v=%s" % q(phrase)),
                       ("Justia (quick reference)", "https://trademarks.justia.com/search?q=%s" % q(phrase)),
                       ("Trademarkia (quick reference)", "https://www.trademarkia.com/search/trademarks?q=%s" % q(phrase))],
        "handles": [(site, url % base) for site, url in (
            ("Instagram", "https://www.instagram.com/%s/"), ("Facebook", "https://www.facebook.com/%s"),
            ("TikTok", "https://www.tiktok.com/@%s"), ("YouTube", "https://www.youtube.com/@%s"),
            ("Snapchat", "https://www.snapchat.com/add/%s"), ("LinkedIn company", "https://www.linkedin.com/company/%s"),
            ("GitHub", "https://github.com/%s"), ("X", "https://x.com/%s"),
            ("npm", "https://www.npmjs.com/package/%s"), ("PyPI", "https://pypi.org/project/%s/"))] + [
            ("App Store", "https://www.apple.com/us/search/%s?src=serp" % q(phrase)),
            ("Google Play", "https://play.google.com/store/search?q=%s&c=apps" % q(phrase))],
        "use": [("Web, exact phrase and confusable spellings", "https://www.google.com/search?q=%s" % q(exact_or)),
                ("Web, name + industry", "https://www.google.com/search?q=%s" % q('"%s" %s' % (phrase, category))),
                ("Crunchbase", "https://www.crunchbase.com/textsearch?q=%s" % q(phrase)),
                ("Product Hunt", "https://www.producthunt.com/search?q=%s" % q(phrase)),
                ("Hacker News", "https://hn.algolia.com/?q=%s" % q(phrase))],
        "variants": stems,
        "trademark_stems": stems,
    }
    if st:
        out["entity"].insert(0, ("%s entity search. %s" % (st["name"], st["entity_how"]), st["entity"]))
        out["dba"].append((st["dba"], ""))
        if st.get("open_data"):
            url, field = st["open_data"]
            out["entity"].append((
                "%s open data (Socrata). UNVERIFIED: the name field `%s` is not confirmed. Cross-check only; "
                "it never supports a green" % (st["name"], field), "%s?$q=%s" % (url, q(name))))
    else:
        out["entity"].insert(0, ("Secretary of State business search for %s (not in the built-in table)" % state, ""))
        out["dba"].append(("Ask whether %s files DBAs at state, county or city level, then search there" % state, ""))
    if country.upper() in ("BO", "BOLIVIA"):
        out["trademarks"].append(("SENAPI, Bolivia (search portal, owner runs it)", "https://www.senapi.gob.bo/"))
    if repeat:
        for key in ("entity", "dba", "patents", "trademarks", "use"):
            out[key].append(repeat)
    return out


def probe(names, state="MA", classes=(), category="", country="", fetch=None, all_tlds=False):
    fetch = fetch or Fetcher()
    setup = []
    bases = rdap_bases(fetch, setup)
    doc = {"category": category, "classes": list(classes), "state": state, "country": country,
           "checked": time.strftime("%Y-%m-%d"), "checks": setup, "candidates": [],
           "website_plan": {"name": "", "domain": "", "needs": {key: "" for key, _ in NEEDS},
                            "registrars": [], "hosting": [], "pick_reason": "", "upgrade_when": [],
                            "sources": PLAN_SOURCES}}
    for name in names:
        base, log = slug(name), []
        labels = domain_variants(name)
        rows = [check_domain("%s.%s" % (base, tld), bases, fetch, log) for tld in TLDS]
        for label in labels[1:]:
            for tld in (TLDS if all_tlds else ("com",)):
                rows.append(check_domain("%s.%s" % (label, tld), bases, fetch, log))
        evidence = {"domains": rows, "github": check_github(base, fetch, log),
                    "app_store": check_app_store(name, fetch, log), "npm": check_npm(name, fetch, log),
                    "pypi": check_pypi(name, fetch, log), "hacker_news": check_hn(name, fetch, log),
                    "github_repos": check_github_repos(name, fetch, log)}
        unknown = ["%s: %s. Check: %s" % (r["domain"], r["note"], r.get("owner_check", "")) for r in rows
                   if r["state"] == "unknown"]
        for key, label in HANDLE_PROBES + (("hacker_news", "Hacker News"), ("github_repos", "GitHub repositories")):
            if evidence[key]["state"] == "unknown":
                unknown.append("%s check for %s: %s. Check: %s" % (
                    label, name, evidence[key].get("note", "no usable answer"), evidence[key]["url"]))
        areas = {"domains": {"light": domain_light(rows, base), "by": "probe",
                             "note": "; ".join("%s %s" % (r["domain"], r["state"]) for r in rows)}}
        areas.update(probe_areas(evidence))
        doc["candidates"].append({"name": name, "areas": areas, "evidence": evidence, "checks": log,
                                  "links": links(name, state, classes, category, country),
                                  "could_not_verify": unknown})
    return doc


# ---- Render: evidence gate, gated verdict, coverage ledger.

def as_date(value):
    try:
        return datetime.date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def search_ok(item):
    """A search record counts when it says where, what and when."""
    return (isinstance(item, dict) and bool(str(item.get("source") or item.get("url") or "").strip())
            and bool(str(item.get("query") or "").strip()) and as_date(item.get("date")) is not None)


def search_place(item):
    return ("%s %s" % (item.get("source") or "", item.get("url") or "")).strip()


def green_gap(key, area, candidate):
    """Why a recorded green has no evidence behind it, or "" when it has."""
    if area.get("by") == "probe":
        if key != "domains":
            return "a probe alone cannot make this area green"
        want = "/domain/%s.com" % slug(candidate.get("name", ""))
        if any(c.get("source") == "registry RDAP" and c.get("outcome") == "no record" and c.get("status") == 404
               and str(c.get("url", "")).endswith(want) for c in candidate.get("checks") or [] if isinstance(c, dict)):
            return ""
        return "the check log has no registry answer for the exact .com"
    found = [s for s in area.get("searched") or [] if search_ok(s)]
    if not found:
        return "green without a search record (source or url, query, date)"
    counted = [s for s in found if not any(h in search_place(s).lower() for h in UNVERIFIED_HOSTS)]
    if not counted:
        return "the search record holds only unverified sources"
    if key == "trademarks" and not any("uspto" in search_place(s).lower() for s in counted):
        return "the official USPTO search is not in the search record"
    return ""


def effective(candidate):
    """The lights render uses: a green with no evidence behind it is shown as not checked."""
    handle_hits, use_hits = probe_hits(candidate.get("evidence"))
    out = {}
    for key, _ in AREAS:
        area = (candidate.get("areas") or {}).get(key) or {}
        light = area.get("light") if area.get("light") in LIGHTS else "unknown"
        note, gap = str(area.get("note") or ""), ""
        if light == "green":
            gap = green_gap(key, area, candidate)
            floor = {"handles": handle_hits, "use": use_hits}.get(key)
            if gap:
                light, note = "unknown", "not checked: " + gap
            elif floor:
                light, note = "yellow", (note + "; " if note else "") + "probe: " + ", ".join(floor)
        out[key] = {"light": light, "note": note or ("not checked" if light == "unknown" else ""), "gap": gap}
    return out


def verdict(areas):
    """(verdict, reason). Only trademarks and real use can discard; anything not checked makes it provisional."""
    names = dict(AREAS)
    lights = {key: (areas.get(key) or {}).get("light", "unknown") for key, _ in AREAS}
    lights = {key: light if light in LIGHTS else "unknown" for key, light in lights.items()}
    pick = lambda want, keys=None: [names[k].lower() for k, v in lights.items()
                                    if v == want and (keys is None or (k in BLOCKING) == keys)]
    blockers, other_red, yellow, unknown = pick("red", True), pick("red", False), pick("yellow"), pick("unknown")
    reasons = []
    if blockers:
        label = "discard"
        reasons.append("conflict in " + ", ".join(blockers))
    elif other_red or yellow:
        label = "advance, with review"
        if other_red:
            reasons.append("conflict in " + ", ".join(other_red))
        if yellow:
            reasons.append("review " + ", ".join(yellow))
    else:
        label = "advance"
        if not unknown:
            reasons.append("no hit in the listed searches of all 8 areas")
    if unknown:
        label = "provisional " + label
        reasons.append("not checked: " + ", ".join(unknown))
    return label, "; ".join(reasons)


def discarded(candidate):
    return verdict(effective(candidate))[0].endswith("discard")


def rank_key(candidate):
    lights = [area["light"] for area in effective(candidate).values()]
    return (discarded(candidate), lights.count("red"), lights.count("yellow"), lights.count("unknown"))


def money(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "?"
    return "$%d" % value if float(value).is_integer() else "$%.2f" % value


def plan_cost(option):
    """Cost over 36 months: year 1 plus two renewals. A low first-year price cannot hide in it."""
    costs = [option.get("year1"), option.get("renewal")]
    if any(isinstance(c, bool) or not isinstance(c, (int, float)) for c in costs):
        return None
    return costs[0] + 2 * costs[1]


def price_gap(option, today=None):
    """Why a price is unverified, or "" when it was read on a known, recent date."""
    today = as_date(today) or datetime.date.today()
    if option.get("verified") is False:
        return "price not read on the vendor's page"
    if not option.get("read_on"):
        return "price has no read_on date"
    read = as_date(option["read_on"])
    if read is None:
        return "read_on is not a date"
    if read > today:
        return "read_on is in the future"
    if (today - read).days > PRICE_MAX_AGE_DAYS:
        return "price read %d days ago (limit %d)" % ((today - read).days, PRICE_MAX_AGE_DAYS)
    return ""


def plan_pick(options, today=None):
    """The option that covers every need of today at the lowest 36-month cost, verified prices only."""
    fit = [o for o in options if not o.get("missing") and plan_cost(o) is not None and not price_gap(o, today)]
    if not fit:
        return None
    return min(fit, key=lambda o: (plan_cost(o), LOCK_IN.get(o.get("lock_in"), 3)))


def render_plan(plan, today=None):
    """Website plan section and its unverified items. Returns ([], []) when no option was recorded."""
    plan = plan or {}
    groups = [("Domain registrar", plan.get("registrars") or []), ("Hosting", plan.get("hosting") or [])]
    if not any(options for _, options in groups):
        return [], []
    needs = plan.get("needs") or {}
    lines = ["## Website plan: %s" % (plan.get("name") or "top pick"), ""]
    if plan.get("domain"):
        lines += ["Domain: %s" % plan["domain"], ""]
    lines += ["Needs: " + "; ".join("%s: %s" % (label.lower(), needs[key]) for key, label in NEEDS
                                    if needs.get(key)), ""]
    open_items = ["need not given: %s" % label.lower() for key, label in NEEDS if not needs.get(key)]
    picks = []
    for title, options in groups:
        lines += ["### %s" % title, "",
                  "| Option | Year 1 | Renewal | 36 months | Read on | What the needs get | Missing | Lock-in |",
                  "|---|---|---|---|---|---|---|---|"]
        for o in options:
            label = " ".join(x for x in (o.get("name"), o.get("plan")) if x)
            gap = price_gap(o, today)
            if gap:
                label += " ⚠️ unverified"
                open_items.append("%s: %s. Check: %s" % (o.get("name"), gap, o.get("source") or "its price page"))
            cells = [label, money(o.get("year1")), money(o.get("renewal")), money(plan_cost(o)),
                     o.get("read_on") or "?", o.get("covers") or "?",
                     ", ".join(o.get("missing") or []) or "nothing", ": ".join(
                         x for x in (o.get("lock_in") or "?", o.get("lock_note")) if x)]
            lines.append("| " + " | ".join(str(c).replace("|", "/") for c in cells) + " |")
        lines.append("")
        pick = plan_pick(options, today)
        if pick is None and options:
            open_items.append("%s: no option covers every need with a verified price" % title.lower())
        picks.append(pick)
    if all(picks):
        reason = plan.get("pick_reason") or "lowest 36-month cost that covers every need of today"
        lines.append("**Pick: %s.** %s over 36 months (%s in year 1, %s each later year). %s" % (
            " + ".join(" ".join(x for x in (p.get("name"), p.get("plan")) if x) for p in picks),
            money(sum(plan_cost(p) for p in picks)), money(sum(p["year1"] for p in picks)),
            money(sum(p["renewal"] for p in picks)), reason[0].upper() + reason[1:]))
    else:
        lines.append("**Pick: none yet.** An option needs a verified price and no missing need to be picked.")
    lines.append("")
    if plan.get("upgrade_when"):
        lines += ["Upgrade when:", ""] + ["- " + item for item in plan["upgrade_when"]] + [""]
    lines += ["Prices in US dollars per year, each read on the date shown. A price with no date, or read more "
              "than %d days ago, is unverified and is not picked. Nothing was bought." % PRICE_MAX_AGE_DAYS, ""]
    return lines, open_items + list(plan.get("unverified") or [])


def ledger(candidate, state=""):
    """Per area: what was searched (source and date) or that it was skipped."""
    by_area = {key: collections.OrderedDict() for key, _ in AREAS}
    for check in candidate.get("checks") or []:
        key = CHECK_AREA.get(check.get("source")) if isinstance(check, dict) else None
        if key:
            entry = by_area[key].setdefault(check["source"], {"n": 0, "bad": 0, "date": ""})
            entry["n"] += 1
            entry["bad"] += check.get("outcome") == "unknown"
            entry["date"] = max(entry["date"], str(check.get("at") or "")[:10])
    lines = []
    for key, label in AREAS:
        area = (candidate.get("areas") or {}).get(key) or {}
        if key in ("entity", "dba") and state:
            label += " (%s)" % state
        parts = ["%s (%s, %d checks%s)" % (source, e["date"] or "no date", e["n"],
                                           ", %d without a usable answer" % e["bad"] if e["bad"] else "")
                 for source, e in by_area[key].items()]
        found = [s for s in area.get("searched") or [] if search_ok(s)]
        rest = list(found)
        if key == "trademarks":
            for source, words in TM_SOURCES:
                hit = [s for s in found if any(w in search_place(s).lower() for w in words)]
                rest = [s for s in rest if s not in hit]
                parts.append("%s: %s" % (source, "searched %s" % max(str(s["date"])[:10] for s in hit)
                                         if hit else "not checked"))
        for s in rest:
            weak = any(h in search_place(s).lower() for h in UNVERIFIED_HOSTS)
            parts.append("%s (%s)%s" % (s.get("source") or s.get("url"), str(s["date"])[:10],
                                        " [unverified source, does not count]" if weak else ""))
        if not by_area[key] and not found:
            text = "skipped" if area.get("light", "unknown") == "unknown" else "skipped: light recorded with no search record"
            if key == "trademarks":
                text += " (%s)" % "; ".join(parts)
        else:
            text = "searched: " + "; ".join(parts)
        lines.append("- %s: %s" % (label, text.replace("|", "/")))
    return lines


TM_FIELDS = ("mark", "owner", "status", "goods", "date")


def trademark_records(candidate):
    """Lines for the recorded marks, and what each record still lacks."""
    area = (candidate.get("areas") or {}).get("trademarks") or {}
    records = [r for r in area.get("records") or [] if isinstance(r, dict)]
    lines, gaps = [], []
    for r in records:
        lines.append("- %s: %s" % (candidate["name"], " · ".join(
            "%s: %s" % (f, str(r.get(f) or "?").replace("|", "/")) for f in TM_FIELDS)))
        lacking = [f for f in TM_FIELDS if not r.get(f)]
        if lacking:
            gaps.append("Trademarks: record for %s lacks %s" % (r.get("mark") or "a mark", ", ".join(lacking)))
    if area.get("light") in ("red", "yellow") and not records:
        gaps.append("Trademarks: light recorded with no mark record (mark, owner, status, goods, date)")
    return lines, gaps


def render(doc, today=None):
    cands = doc.get("candidates", [])
    shown = {id(c): effective(c) for c in cands}
    lines = ["# Name clearance: %s" % ", ".join(c["name"] for c in cands), ""]
    meta = [("Category", doc.get("category")), ("Nice classes", ", ".join(str(c) for c in doc.get("classes", []))),
            ("State", doc.get("state")), ("Checked", doc.get("checked"))]
    lines += [" · ".join("%s: %s" % (k, v) for k, v in meta if v), ""]
    lines += ["| Area | " + " | ".join(c["name"] for c in cands) + " |", "|---|" + "---|" * len(cands)]
    for key, label in AREAS:
        cells = ["%s %s" % (LIGHTS[shown[id(c)][key]["light"]], shown[id(c)][key]["note"].replace("|", "/"))
                 for c in cands]
        lines.append("| %s | %s |" % (label, " | ".join(cells)))
    lines.append("| **Verdict** | " + " | ".join("**%s** (%s)" % verdict(shown[id(c)]) for c in cands) + " |")
    lines += ["", LEGEND, ""]
    alive = [c for c in cands if not discarded(c)]
    if alive:
        top = min(alive, key=rank_key)
        label, why = verdict(shown[id(top)])
        reason = doc.get("top_reason") or why
        lines.append("**Top pick: %s (%s).** %s" % (top["name"], label, reason[0].upper() + reason[1:]))
    else:
        lines.append("**No pick: every candidate has a conflict.**")
    plan_lines, plan_open = render_plan(doc.get("website_plan"), today)
    lines += [""] + plan_lines + ["## Coverage ledger", ""]
    marks, missing = [], []
    for c in cands:
        lines += ["### %s" % c["name"], ""] + ledger(c, doc.get("state") or "")
        checks = [x for x in c.get("checks") or [] if isinstance(x, dict)]
        if checks:
            lines.append("- Evidence log: %d network checks, %d without a usable answer (`checks` in the "
                         "findings file)" % (len(checks), sum(x.get("outcome") == "unknown" for x in checks)))
        lines.append("")
        mark_lines, mark_gaps = trademark_records(c)
        marks += mark_lines
        listed = [re.sub(r"[^a-z]", "", item.lower()) for item in c.get("could_not_verify", [])]
        for key, label in AREAS:
            tag = re.sub(r"[^a-z]", "", label.lower())
            area = shown[id(c)][key]
            if area["gap"]:
                missing.append("%s: %s: %s, shown as not checked" % (c["name"], label.lower(), area["gap"]))
            elif area["light"] == "unknown" and not any(item.startswith(tag) for item in listed):
                missing.append("%s: %s was not checked" % (c["name"], label.lower()))
        missing += ["%s: %s" % (c["name"], item) for item in list(c.get("could_not_verify", [])) + mark_gaps]
    if marks:
        lines += ["## Trademark records", ""] + marks + [""]
    lines += ["## Could not verify", ""]
    missing += ["Website plan: " + item for item in plan_open]
    lines += ["- " + m for m in missing] or ["- Nothing: every check ran."]
    lines += ["", PROFESSIONAL, DISCLAIMER, ""]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    for cmd in ("probe", "links"):
        p = sub.add_parser(cmd)
        p.add_argument("names", nargs="+", help="1 to 3 names, e.g. DraftYou TalentDraft")
        p.add_argument("--state", default="MA")
        p.add_argument("--classes", default="", help="Nice classes, e.g. 9,35,42")
        p.add_argument("--category", default="")
        p.add_argument("--country", default="")
        if cmd == "probe":
            p.add_argument("--out", help="write the findings file here")
            p.add_argument("--all-tlds", action="store_true", help="check the variants on every TLD, not only .com")
    r = sub.add_parser("render")
    r.add_argument("findings")
    r.add_argument("--out", help="also write the report to this file")
    args = parser.parse_args(argv)
    if args.cmd == "render":
        with open(args.findings) as handle:
            text = render(json.load(handle))
        if args.out:
            with open(args.out, "w") as handle:
                handle.write(text)
        print(text)
        return 0
    if not 1 <= len(args.names) <= 3:
        parser.error("give 1 to 3 names (screen a longer list in batches)")
    classes = [int(c) for c in re.findall(r"\d+", args.classes)]
    if args.cmd == "links":
        print(json.dumps({n: links(n, args.state, classes, args.category, args.country) for n in args.names},
                         indent=1, ensure_ascii=False))
        return 0
    doc = probe(args.names, args.state, classes, args.category, args.country, all_tlds=args.all_tlds)
    text = json.dumps(doc, indent=1, ensure_ascii=False)
    if args.out:
        with open(args.out, "w") as handle:
            handle.write(text + "\n")
        for c in doc["candidates"]:
            ev = c["evidence"]
            print("%s: domains %s (%s)" % (c["name"], c["areas"]["domains"]["light"], c["areas"]["domains"]["note"]))
            print("  GitHub %s · App Store %s · npm %s · PyPI %s · repositories %s · Hacker News %s" % tuple(
                ev[k]["state"] for k in ("github", "app_store", "npm", "pypi", "github_repos", "hacker_news")))
            print("  checks logged: %d, without a usable answer: %d" % (
                len(c["checks"]), sum(x["outcome"] == "unknown" for x in c["checks"])))
        print("findings file: %s" % args.out)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
