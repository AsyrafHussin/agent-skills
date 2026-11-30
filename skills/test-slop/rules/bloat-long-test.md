---
title: Split a Test That Checks Five Rules
impact: MEDIUM
impactDescription: "An 80-line test that walks a whole flow fails at line 61 and tells you nothing about which rule broke"
tags: bloat, long-tests, eager-test, readability, structure
---

## Split a Test That Checks Five Rules

**Impact: MEDIUM (An 80-line test that walks a whole flow fails at line 61 and tells you nothing about which rule broke)**

Agents grow one test per feature: open, submit, approve, pay, refund, check the email, all in one body with twenty assertions. When it fails, the name ("handles the order lifecycle") does not say what broke, and every later step is untested until the first is fixed. Split by rule when the steps are independent rules. Keep one walk-through when the *sequence* is the behaviour (a state machine), and then name the steps.

Note: research finds "Eager Test" is a contested smell; length alone is not the problem. The question is whether a failure would point at one rule.

## Incorrect

```php
// ❌ One name, five rules, 80 lines
it('handles the order lifecycle', function () {
    // create, 12 lines ... assert pending
    // pay, 10 lines ... assert paid, assert mail
    // ship, 15 lines ... assert shipped, assert stock
    // refund, 20 lines ... assert refunded, assert balance, assert ledger
    // reorder, 15 lines ... assert new order
});
```

## Correct

```php
// ✅ One rule per test, shared setup in a helper or factory state
it('takes the stock when the order is paid', function () { /* 8 lines */ });
it('emails the receipt once when the order is paid', function () { /* 7 lines */ });
it('refunds to the original payment and writes one ledger line', function () { /* 10 lines */ });

// ✅ The sequence is the rule: one test, steps named in the dataset or the assertions
it('moves an order only forward: pending → paid → shipped → refunded', function () {
    $order = Order::factory()->pending()->create();

    foreach (['pay', 'ship', 'refund'] as $step) {
        app(OrderFlow::class)->{$step}($order);
    }

    expect($order->fresh()->history->pluck('status')->all())->toBe(['pending', 'paid', 'shipped', 'refunded'])
        ->and(fn () => app(OrderFlow::class)->ship($order->fresh()))->toThrow(IllegalTransition::class);
});
```

**Why it's better:**
- A failure names the rule; the other rules still run and report
- The one kept walk-through is short because it checks the sequence, not every side effect

## Verdict

Not a deletion reason. MERGE-split (one test becomes several); run the mutation gate on the classes it covered so no assertion is lost in the split.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . --long 60 | sed -n '/## long/,/^$/p'
```

Reference: [Panichella et al. — Test smells 20 years later (Eager Test contested)](https://link.springer.com/article/10.1007/s10664-022-10207-5) · Internal: [`bloat-copied-setup`](bloat-copied-setup.md), [`bloat-giant-file`](bloat-giant-file.md)
