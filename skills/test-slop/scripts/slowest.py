#!/usr/bin/env python3
"""
test-slop: the slowest tests and files from a JUnit XML log (Pest, PHPUnit, Vitest, Jest, Playwright).

    vendor/bin/pest --parallel --log-junit junit.xml        # or: phpunit --log-junit, vitest --reporter=junit
    python3 slowest.py junit.xml [--top 20]

Slow is a reason to make a test faster or move it, never a reason to delete it (rules/slow-*.md).
Standard library only, read-only.
"""
from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict


def main() -> int:
    ap = argparse.ArgumentParser(description="Slowest tests from a JUnit XML log.")
    ap.add_argument("junit")
    ap.add_argument("--top", type=int, default=20)
    a = ap.parse_args()

    root = ET.parse(a.junit).getroot()
    cases = []
    for tc in (el for el in root.iter() if el.tag.rsplit("}", 1)[-1] == "testcase"):   # with or without an XML namespace
        try:
            seconds = float(tc.get("time", "0") or 0)
        except ValueError:
            seconds = 0.0
        # Pest writes "tests/Foo/BarTest.php::it does x" into file=; keep the path only.
        where = (tc.get("file") or tc.get("classname") or "?").split("::")[0]
        cases.append((seconds, where, tc.get("name", "?")))

    if not cases:
        print("No <testcase> elements in", a.junit)
        return 1

    total = sum(c[0] for c in cases)
    by_file: dict[str, float] = defaultdict(float)
    for s, where, _ in cases:
        by_file[where] += s

    cases.sort(reverse=True)
    print(f"# {len(cases)} tests, {total:.1f}s of test time summed (not wall time: a parallel run spreads it over processes)\n")
    print("## Slowest tests\n\n| Seconds | Test | File |\n|---:|---|---|")
    for s, where, name in cases[: a.top]:
        print(f"| {s:.2f} | {name[:90]} | {where} |")
    top_share = sum(c[0] for c in cases[: max(1, len(cases) // 20)]) / total * 100 if total else 0
    print(f"\nThe slowest 5% of tests take {top_share:.0f}% of the summed time.\n")
    print("## Slowest files\n\n| Seconds | File |\n|---:|---|")
    for where, s in sorted(by_file.items(), key=lambda x: -x[1])[: a.top]:
        print(f"| {s:.2f} | {where} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
