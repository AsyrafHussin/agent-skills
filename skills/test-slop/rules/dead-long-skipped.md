---
title: Fix or Delete Tests Skipped for More Than a Month
impact: MEDIUM
impactDescription: "A test skipped with no owner is a deleted test that still looks like coverage"
tags: dead, skip, todo, incomplete, ownership
---

## Fix or Delete Tests Skipped for More Than a Month

**Impact: MEDIUM (A test skipped with no owner is a deleted test that still looks like coverage)**

`->skip('flaky, fix later')`, `->todo()`, `markTestIncomplete()`, `it.skip(`. Each was meant to be temporary. After a month nobody remembers why, the code it covered has moved on, and un-skipping it now means rewriting it. Treat a skip like a TODO with a deadline: an owner and a date, or a decision.

## Incorrect

```php
// ❌ Skipped since spring, reason gone stale
it('syncs the stock with the warehouse', function () {
    // ...
})->skip('warehouse sandbox down');

it('refunds a partial shipment')->todo();
```

## Correct

```php
// ✅ Either it runs (with the edge faked) ...
it('syncs the stock with the warehouse', function () {
    Http::fake(['warehouse.example.test/*' => Http::response(['A1' => 7])]);

    $this->artisan('stock:sync')->assertSuccessful();

    expect(Product::whereSku('A1')->value('stock'))->toBe(7);
});

// ✅ ... or the gap is an issue, not a test that never runs
// (refund of a partial shipment: tracked in the issue tracker, no ->todo() in the suite)
```

**Why it's better:**
- The skip was hiding a missing fake, not an impossible test
- A `todo()` in the suite reads as coverage in reports; an issue reads as work

## Verdict

STRENGTHEN (make it run) when the behaviour exists; DELETE when it does not (`dead-removed-feature`) or the todo was never written. Skips that depend on the environment only (`weak-silent-skip`) are fine.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## skipped/,/^$/p'
# Age of each skip
grep -rnE -e "->skip\(|->todo\(|markTestSkipped|markTestIncomplete|it\.skip\(|it\.todo\(" tests | cut -d: -f1,2 | \
  while IFS=: read f l; do echo "$(git blame -L $l,$l --date=short -- "$f" | grep -oE '[0-9]{4}-[0-9]{2}-[0-9]{2}') $f:$l"; done | sort
```

Reference: [Pest — Skipping Tests](https://pestphp.com/docs/skipping-tests) · [qa.tech — When to kill a test (disabled for a month or more)](https://qa.tech/blog/when-kill-test-how-prune-test-suite-that-s-slowing) · Internal: [`weak-silent-skip`](weak-silent-skip.md)
