# Contributing

Thanks for helping. name-clearance is one skill file, three reference files and one Python script, so changes are small.

## How to contribute

- **Bugs and ideas:** open an [issue](https://github.com/maumoya/name-clearance/issues). Say what you asked, what
  the skill replied, and what you expected. Leave out any name you want to keep private.
- **Security problems:** do not open a public issue; follow [SECURITY.md](SECURITY.md).
- **Changes:** fork, branch, and open a pull request against `main`.

## Requirements for a pull request

- English only, plain words, short sentences.
- Keep the skill's promise: read only, and a failed or missing check is never shown as good news.
- Python standard library only, GET over https only. No new dependency.
- No tracking and no telemetry. A new lookup service must be listed in [PRIVACY.md](PRIVACY.md).
- The Lint and CodeQL checks must pass before merge.
- Commits name only their human authors.

## Tests

Free and offline, from the repository root:

```bash
python3 -m unittest
python3 skills/name-clearance/scripts/replay_bench.py
bash scripts/lint_skill.sh .
python3 launch/sync.py check . --no-outward
```

The `evals/` folder holds the cases `claude plugin eval` reads. They use real model runs, billed to your account:

```bash
claude plugin eval . --allow-tools
```

**Policy:** every change to the script adds or updates a unit test that would fail without the change. A new kind
of bad answer goes into `replay_bench.py`. A change to what the skill promises adds or updates a case in `evals/`.

## Numbers

Every published number lives in `launch/facts.json` with its source and date. Change it there, then run
`python3 launch/sync.py apply . --run`.

## License

By contributing you agree that your contribution is licensed under the [MIT License](LICENSE).
