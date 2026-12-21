# Privacy

name-clearance is instructions and one local Python script. It has no tracking, no telemetry and no account.

To screen a name, the script sends that candidate name, and nothing else about you, in read-only requests to public
lookup services:

- domain registries over RDAP, for the name on .com, .ai, .io and .app (the list of registry servers comes from IANA);
- Google's public DNS, for a domain ending whose registry has no RDAP server;
- GitHub (user and repository search), the npm registry and PyPI;
- Hacker News search (Algolia) and the iTunes search.

Each of these services sees the request and your IP address, as with any web lookup, and applies its own privacy
policy. The script sends no API key, no cookie and no personal data.

For the other areas (trademarks, company names, real use) your agent runs web searches and opens public pages with
its own tools. Those searches carry the name and the product category you gave.

Results are written only to the files you name (`findings.json`, `report.md`) on your own machine.
