#!/usr/bin/env python3
"""china-factory-check: score a Chinese supplier before you wire money.

A small, dependency-free CLI that walks overseas buyers through the
checks that actually separate a real factory from a trading company
or a scam listing, then produces a risk score and a Markdown report
you can attach to a purchase order.

Usage:
    python3 factory_check.py --interactive
    python3 factory_check.py --answers answers.json --report report.md
    python3 factory_check.py --answers answers.json --supplier "Example Factory Co." --json
    python3 factory_check.py --answers answers.json --fail-under 65
    python3 factory_check.py --example
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field

# Each check: id, question (EN), question (ZH), weight, red-flag note.
# Weights reflect how predictive the signal is in practice: identity and
# payment-route checks matter more than marketing polish.
CHECKS = [
    ("business_license", "Business license verified (name matches bank account)?",
     "营业执照已核验（与收款账户同名）？", 15,
     "License name != payment account name is the #1 scam pattern."),
    ("factory_vs_trader", "Confirmed actual factory (not a trading company)?",
     "已确认是真工厂（不是贸易公司）？", 10,
     "Traders are fine if disclosed; undisclosed traders inflate price and hide QC."),
    ("video_walkthrough", "Live video walkthrough of production line done?",
     "已做生产线实时视频巡厂？", 10,
     "Refusing a live walkthrough is a hard red flag."),
    ("sample_quality", "Paid sample received and inspected?",
     "已收到并检验付费样品？", 12,
     "Never skip the sample. Golden samples differ from mass production."),
    ("trade_assurance", "Order protected (Trade Assurance / escrow / LC)?",
     "订单有保障（信保/托管/信用证）？", 15,
     "100% T/T upfront to a personal account = walk away."),
    ("export_history", "Export history to your market verified?",
     "已核验对你所在市场的出口记录？", 8,
     "Ask for B/L copies or customs data; vague claims mean nothing."),
    ("moq_reasonable", "MOQ and lead time realistic for the product?",
     "起订量和交期对该产品合理？", 6,
     "Too-good MOQ/lead time usually means subcontracting or bait pricing."),
    ("price_sanity", "Price within ~15% of comparable quotes?",
     "价格与同类报价偏差在15%以内？", 8,
     "A quote 30%+ below market is bait, not a bargain."),
    ("qc_plan", "Pre-shipment inspection planned (third-party or video)?",
     "已安排出货前验货（第三方或视频）？", 10,
     "Inspect before balance payment, never after."),
    ("communication", "Direct contact with factory staff (not only sales agent)?",
     "能直接联系工厂人员（不只是销售）？", 6,
     "Single point of contact who blocks factory access hides problems."),
]

TOTAL_WEIGHT = sum(c[3] for c in CHECKS)


@dataclass
class Result:
    score: int
    grade: str
    passed: list = field(default_factory=list)
    failed: list = field(default_factory=list)


def evaluate(answers: dict) -> Result:
    """answers: {check_id: bool}. Missing answers count as failed.

    Values must be real booleans. A string like "false" is truthy in
    Python, so accepting it would silently mark a failed check as
    passed and inflate the score -- the dangerous direction for a
    scam-checking tool. Reject it loudly instead.
    """
    if not isinstance(answers, dict):
        raise ValueError(
            f"answers must be a JSON object of check_id: true/false, "
            f"got {type(answers).__name__}"
        )
    known = {c[0] for c in CHECKS}
    bad = [k for k, v in answers.items() if k in known and type(v) is not bool]
    if bad:
        raise ValueError(
            "answers values must be true/false (not strings or numbers) "
            f"for: {', '.join(sorted(bad))}"
        )
    earned = 0
    passed, failed = [], []
    for cid, q_en, q_zh, weight, note in CHECKS:
        if answers.get(cid):
            earned += weight
            passed.append((cid, q_en, weight))
        else:
            failed.append((cid, q_en, weight, note))
    score = round(earned / TOTAL_WEIGHT * 100)
    if score >= 85:
        grade = "LOW RISK - proceed with standard protections"
    elif score >= 65:
        grade = "MEDIUM RISK - close the gaps below before paying balance"
    elif score >= 40:
        grade = "HIGH RISK - do not wire deposit until major gaps close"
    else:
        grade = "DO NOT PROCEED - too many unverified signals"
    return Result(score=score, grade=grade, passed=passed, failed=failed)


def render_report(result: Result, supplier: str = "") -> str:
    lines = []
    title = f"# Supplier Check Report{': ' + supplier if supplier else ''}"
    lines += [title, "", f"**Score: {result.score}/100**", f"**Verdict: {result.grade}**", ""]
    if result.failed:
        lines += ["## Gaps to close", ""]
        for cid, q_en, weight, note in sorted(result.failed, key=lambda x: -x[2]):
            lines.append(f"- [ ] {q_en} (weight {weight})")
            lines.append(f"  - Why it matters: {note}")
        lines.append("")
    if result.passed:
        lines += ["## Verified", ""]
        for cid, q_en, weight in result.passed:
            lines.append(f"- [x] {q_en}")
        lines.append("")
    lines.append("_Generated by china-factory-check. A score is a checklist, not a guarantee._")
    return "\n".join(lines) + "\n"


def render_json(result: Result, supplier: str = "") -> str:
    passed_ids = {cid for cid, *_ in result.passed}
    payload = {
        "supplier": supplier,
        "score": result.score,
        "verdict": result.grade,
        "checks": [
            {
                "id": cid,
                "question": q_en,
                "weight": weight,
                "passed": cid in passed_ids,
                "note": note,
            }
            for cid, q_en, _q_zh, weight, note in CHECKS
        ],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def ask_interactive(lang: str = "en") -> dict:
    answers = {}
    for cid, q_en, q_zh, weight, note in CHECKS:
        q = q_zh if lang == "zh" else q_en
        while True:
            raw = input(f"{q} [y/n] ").strip().lower()
            if raw in ("y", "yes", "是"):
                answers[cid] = True
                break
            if raw in ("n", "no", "否"):
                answers[cid] = False
                break
            print("Please answer y or n.")
    return answers


EXAMPLE_ANSWERS = {
    "business_license": True,
    "factory_vs_trader": True,
    "video_walkthrough": True,
    "sample_quality": True,
    "trade_assurance": False,
    "export_history": True,
    "moq_reasonable": True,
    "price_sanity": True,
    "qc_plan": False,
    "communication": True,
}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Score a Chinese supplier before you wire money.")
    p.add_argument("--interactive", action="store_true", help="answer questions in the terminal")
    p.add_argument("--lang", choices=["en", "zh"], default="en")
    p.add_argument("--answers", help="JSON file: {check_id: true/false}")
    p.add_argument("--supplier", default="", help="supplier name for the report title")
    p.add_argument("--report", help="write Markdown report to this path")
    p.add_argument("--json", action="store_true", help="print machine-readable JSON to stdout")
    p.add_argument("--fail-under", type=int, metavar="SCORE",
                   help="exit 1 if the score is below SCORE (0-100); "
                        "for scripts/CI gating a payment on the result")
    p.add_argument("--example", action="store_true", help="run with example answers")
    args = p.parse_args(argv)
    if args.fail_under is not None and not 0 <= args.fail_under <= 100:
        p.error("--fail-under must be between 0 and 100")

    if args.example:
        answers = EXAMPLE_ANSWERS
    elif args.answers:
        try:
            with open(args.answers, encoding="utf-8") as f:
                answers = json.load(f)
        except OSError as e:
            print(f"error: cannot read answers file: {e}", file=sys.stderr)
            return 2
        except json.JSONDecodeError as e:
            print(f"error: answers file is not valid JSON: {e}", file=sys.stderr)
            return 2
    elif args.interactive:
        answers = ask_interactive(args.lang)
    else:
        p.print_help()
        return 2

    if isinstance(answers, dict):
        unknown = sorted(set(answers) - {c[0] for c in CHECKS})
        if unknown:
            print(
                f"warning: ignoring unknown check ids: {', '.join(unknown)}",
                file=sys.stderr,
            )
    try:
        result = evaluate(answers)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    report = render_report(result, args.supplier)
    if args.json:
        print(render_json(result, args.supplier))
    else:
        print(report)
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"Report written to {args.report}", file=sys.stderr)
    if args.fail_under is not None and result.score < args.fail_under:
        print(f"score {result.score} is below --fail-under {args.fail_under}",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
