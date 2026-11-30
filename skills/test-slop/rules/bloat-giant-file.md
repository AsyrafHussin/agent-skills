---
title: Give a 1,000-Line Test File a Structure or Split It
impact: MEDIUM
impactDescription: "A test file nobody can scroll through collects duplicates, because nobody sees the test that already exists"
tags: bloat, file-size, describe, organisation
---

## Give a 1,000-Line Test File a Structure or Split It

**Impact: MEDIUM (A test file nobody can scroll through collects duplicates, because nobody sees the test that already exists)**

Agents append. A feature's test file grows by one test per change until it is 1,500 lines with sixty `it()` blocks in the order they were written. Nobody reads it end to end, so the next change adds a sixty-first test that duplicates the fourth. Group by rule with `describe()`, or split into one file per area, so the existing test is where the next person looks.

## Incorrect

```text
❌ tests/Feature/CheckoutTest.php   1,500 lines, 60 tests, no describe, setup repeated in 40 of them
```

## Correct

```php
// ✅ tests/Feature/Checkout/PricingTest.php, PaymentTest.php, StockTest.php — or one file with describes:
describe('pricing', function () {
    beforeEach(fn () => $this->cart = Cart::factory()->withItems(['10.00', '5.00'])->create());

    it('totals the items', fn () => expect($this->cart->total())->toBe('15.00'));
    it('applies one discount code only', function () { /* ... */ });
});

describe('payment', function () {
    it('charges the total once', function () { /* ... */ });
    it('releases the stock when the charge fails', function () { /* ... */ });
});
```

**Why it's better:**
- The next pricing test goes next to the other pricing tests, where its duplicate would be visible
- `beforeEach` per group removes the repeated setup (`bloat-copied-setup`)

## Verdict

Not a deletion reason. Restructure in the campaign step for that folder; the scan then shows the duplicates the split made visible.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## Giant files/,$p'
```

Reference: [Pest — Writing tests (describe)](https://pestphp.com/docs/writing-tests) · Internal: [`bloat-copied-setup`](bloat-copied-setup.md), [`redundant-same-shape-dataset`](redundant-same-shape-dataset.md)
