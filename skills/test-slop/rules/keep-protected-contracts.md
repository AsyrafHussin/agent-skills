---
title: Never Delete Tests That Guard a Contract
impact: CRITICAL
impactDescription: "Money, permission and data-shape tests look repetitive and slow; deleting one is how a pruning pass causes an incident"
tags: keep, money, ledger, auth, migrations, regression, contracts
---

## Never Delete Tests That Guard a Contract

**Impact: CRITICAL (Money, permission and data-shape tests look repetitive and slow; deleting one is how a pruning pass causes an incident)**

Some tests exist because being wrong is expensive or irreversible. They often *look* like slop: long setup, many near-identical cases, odd edge values, slow. For these, the only verdicts are KEEP, MERGE (into a dataset that keeps every case) and STRENGTHEN. "Static or slow is not a deletion reason."

## The protected list

| Area | Examples | Why |
|---|---|---|
| Money and ledgers | balances, payouts, refunds, rounding, currency, idempotency of a charge | a wrong number is paid out and hard to claw back |
| Auth and permissions | policies, gates, role middleware, "user A cannot see user B's record" | a missed 403 is a data leak |
| Data shape | migrations, casts, unique keys, append-only tables | a bad migration is not undone by a revert |
| External contracts | webhook signatures, API responses an app or partner reads, file exports | the other side breaks, not your suite |
| Real-bug regressions | a test named for an incident, ticket or date | the bug already happened once |
| State machines | an order or subscription that may only move pending → active → closed | an illegal jump corrupts later steps |

Projects add their own entries in `.test-slop/protected.txt` (one path or test-name fragment per line, `#` for comments); `scan.py` marks matching tests `[protected]` and the audit reads the file first.

## Incorrect

```php
// ❌ Flagged "same-shape" and "long", so deleted
it('rounds a 0.005 refund half-up to the customer', function () { /* 40 lines of fixtures */ });
it('rounds a 0.004 refund down', function () { /* the same 40 lines, one number different */ });
```

**Why it's slop (the deletion, not the tests):**
- The two tests differ by one number because the rule is *about* that number
- The duplication is the honest shape of a boundary test; deleting one leaves the boundary unchecked

## Correct

```php
// ✅ MERGE: one test, every boundary kept as a named row
it('rounds a refund to the cent, half up', function (string $raw, string $paid) {
    $refund = RefundService::issue(Order::factory()->paid('100.00')->create(), $raw);

    expect($refund->amount)->toBe($paid);
})->with([
    'half rounds up'   => ['0.005', '0.01'],
    'below half down'  => ['0.004', '0.00'],
    'whole cents kept' => ['12.30', '12.30'],
]);
```

**Why it's better:**
- Same cases, same mutants killed, one body to maintain
- The row names say what the rule is, which the two copies never did

## Verdict

KEEP, MERGE or STRENGTHEN only. A ledger line that says DELETE for anything on this list is a review failure.

## Detection

```bash
# Tests touching protected areas (adjust the words to the project)
grep -rlE "Ledger|Payout|Refund|Balance|Policy|Gate::|authorize|Schema::|webhook|signature" tests | sort
```

Reference: [explainx — OpenClaw test-audit (retention list: public API, protocol, migration, storage, security)](https://explainx.ai/blog/openclaw-test-audit-skill-deleted-400k-lines-tests-2026) · [Pest — Datasets](https://pestphp.com/docs/datasets) · Internal: [`keep-when-unsure`](keep-when-unsure.md), [`redundant-same-shape-dataset`](redundant-same-shape-dataset.md)
