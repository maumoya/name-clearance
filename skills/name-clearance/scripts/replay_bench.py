#!/usr/bin/env python3
"""False-green replay benchmark for name-clearance.

Feeds a fixed matrix of bad responses through the live checks with a fake opener (no network)
and counts how many come out as a "nothing found" state. Every one of those is a false green:
a broken answer read as good news. Target: 0.

  python3 -I replay_bench.py                    the script next to this file
  python3 -I replay_bench.py --module OTHER.py  another copy, to compare before and after

Prints one line per false green, then: cases=N false_greens=M
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

NAME = "zzbenchname"
# States that read as good news. A bad response must never produce one.
GOOD_NEWS = {"free", "no record", "none found", "no hit", "green"}
BOOTSTRAP = json.dumps({"services": [[["com"], ["https://rdap.bench.example/com/"]]]}).encode()


def timeout(url):
    raise TimeoutError("timed out")


BAD = (
    ("404 with an HTML body", lambda url: (404, b"<html><body><h1>Not Found</h1></body></html>")),
    ("429 rate limited", lambda url: (429, b'{"message": "slow down"}')),
    ("500 server error", lambda url: (500, b"<html>Internal Server Error</html>")),
    ("timeout (exception)", timeout),
    ("CAPTCHA page with 200", lambda url: (200, b"<html><title>Are you a robot?</title>captcha</html>")),
    ("truncated JSON with 200", lambda url: (200, b'{"objectClassName": "domain", "results": [], "resultCou')),
    ("empty body with 200", lambda url: (200, b"")),
    ("wrong-shape JSON with 200", lambda url: (200, b'{"unexpected": true}')),
)


def load(path):
    spec = importlib.util.spec_from_file_location("name_clearance_under_bench", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def checks(module):
    """The checks this copy of the script has, each as (label, run(fetch) -> state)."""
    def domain(fetch):
        bases = module.rdap_bases(fetch)
        row = module.check_domain(NAME + ".com", bases, fetch)
        light = module.domain_light([row], NAME)
        return "green" if light == "green" else row["state"]

    out = [("domain", domain),
           ("github", lambda fetch: module.check_github(NAME, fetch)["state"]),
           ("app store", lambda fetch: module.check_app_store(NAME, fetch)["state"])]
    for label, func in (("npm", "check_npm"), ("pypi", "check_pypi")):
        if hasattr(module, func):
            out.append((label, lambda fetch, func=func: getattr(module, func)(NAME, fetch)["state"]))
    return out


def run(module):
    cases, false_greens = 0, []
    for check_label, check in checks(module):
        for bad_label, answer in BAD:
            def opener(url, answer=answer):
                if url.endswith("/rdap/dns.json"):
                    return 200, BOOTSTRAP        # the list of servers is good; the answer is bad
                return answer(url)

            fetch = module.Fetcher(pause=0, retries=0, sleep=lambda s: None, opener=opener)
            cases += 1
            try:
                state = check(fetch)
            except Exception as err:             # a crash is not a green, but say so
                state = "error: %s" % type(err).__name__
            if state in GOOD_NEWS:
                false_greens.append("%s <- %s: %s" % (check_label, bad_label, state))
    return cases, false_greens


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--module", default=str(Path(__file__).resolve().parent / "name_clearance.py"))
    args = parser.parse_args(argv)
    cases, false_greens = run(load(args.module))
    for line in false_greens:
        print("FALSE GREEN  " + line)
    print("cases=%d false_greens=%d" % (cases, len(false_greens)))
    return 1 if false_greens else 0


if __name__ == "__main__":
    sys.exit(main())
