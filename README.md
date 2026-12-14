# china-factory-check

Score a Chinese supplier before you wire money.

A small, dependency-free CLI that walks overseas buyers through the ten
checks that actually separate a real factory from an undisclosed trading
company or a scam listing, then produces a 0-100 risk score and a
Markdown report you can attach to a purchase order.

Built from real sourcing work: factory finding and supplier verification
for Amazon / TikTok Shop sellers importing from China.

## Why

Most first-order losses are not bad luck. They are skipped checks:

- Business license name doesn't match the payment account
- 100% T/T upfront to a personal account
- No sample, no video walkthrough, no pre-shipment inspection
- A quote 30% below market that turns into bait-and-switch

This tool turns those lessons into a weighted checklist. Identity and
payment-route checks weigh more than marketing polish, because in
practice they predict loss better.

## Usage

No dependencies. Python 3.10+.

```bash
# Interactive questionnaire (English or Chinese)
python3 factory_check.py --interactive
python3 factory_check.py --interactive --lang zh

# From a JSON answers file
python3 factory_check.py --answers examples/answers.json \
    --supplier "Example Factory Co." --report report.md

# Print machine-readable JSON to stdout (can also be combined with --report)
python3 factory_check.py --answers examples/answers.json \
    --supplier "Example Factory Co." --json

# Gate a script/CI step on the score: exit 1 if below the threshold
python3 factory_check.py --answers examples/answers.json --fail-under 65
echo $?   # 0 = at/above threshold, 1 = below, 2 = usage/input error

# See it work with example answers
python3 factory_check.py --example
```

Answers file format:

```json
{
  "business_license": true,
  "factory_vs_trader": true,
  "video_walkthrough": false
}
```

Missing answers count as failed checks. That is deliberate: unverified
means unverified.

## Scoring

| Score | Verdict |
|---|---|
| 85-100 | Low risk - proceed with standard protections |
| 65-84 | Medium risk - close the gaps before paying balance |
| 40-64 | High risk - do not wire deposit yet |
| 0-39 | Do not proceed |

## Tests

```bash
python3 -m pytest tests/
# or with the standard library runner:
python3 -m unittest discover tests
```

## Contributing

Issues and pull requests welcome, especially:

- Checks you wish you had run before a bad order
- Country-specific payment / inspection notes
- Translations

## License

MIT
