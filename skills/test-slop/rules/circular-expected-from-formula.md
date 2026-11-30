---
title: Write the Expected Answer, Not the Formula
impact: HIGH
impactDescription: "When the test computes its expected value the way the code does, a wrong formula passes on both sides"
tags: circular, mirror, expected-values, money, mutation-testing
---

## Write the Expected Answer, Not the Formula

**Impact: HIGH (When the test computes its expected value the way the code does, a wrong formula passes on both sides)**

The agent reads the method, sees `seats * rate * months`, and writes `expect($total)->toBe($seats * $rate * $months)`. Both sides are the same expression, so the test checks `x === x`. Worse, the test often calls the app's own helper or constant to build the expected value (`Fee::RATE`, `Money::round()`), so changing the constant changes both sides. A real expected value is a literal someone worked out from the rule: by hand, from a spreadsheet, or from the spec. This rule goes deeper than `code-slop`'s `test-mirror-implementation` on the PHP money cases.

## Incorrect

```php
// ❌ The same formula on both sides
it('computes the monthly fee', function () {
    $plan = Plan::factory()->create(['seats' => 10, 'rate' => '0.30']);

    expect($plan->monthlyFee())->toBe(round(10 * 0.30 * (1 + Fee::TAX), 2));
});

// ❌ The expected value comes from the class under test
it('totals the cart', function () {
    $cart = Cart::factory()->withItems(['19.90', '5.10'])->create();

    expect($cart->total())->toBe($cart->items->sum('price'));
});
```

**Why it's slop:**
- If `Fee::TAX` is wrong, or the rounding is wrong, the expected value is wrong in the same way
- `items->sum('price')` is the implementation; the test cannot disagree with it

## Correct

```php
// ✅ Worked answers, with the rule in the row name
it('charges the monthly fee with tax, rounded to the cent', function (int $seats, string $rate, string $fee) {
    $plan = Plan::factory()->create(['seats' => $seats, 'rate' => $rate]);

    expect($plan->monthlyFee())->toBe($fee);
})->with([
    '10 seats at 0.30 + 6% tax' => [10, '0.30', '3.18'],
    '0.3445 rounds to 0.34' => [1, '0.325', '0.34'],
    '0.3975 rounds to 0.40' => [1, '0.375', '0.40'],
    'zero seats'            => [0, '0.30', '0.00'],
]);

it('totals the cart', function () {
    $cart = Cart::factory()->withItems(['19.90', '5.10'])->create();

    expect($cart->total())->toBe('25.00');
});
```

**Why it's better:**
- A wrong tax constant fails `'3.18'`; truncating instead of rounding fails `'0.40'` (0.3975 would become 0.39)
- The row names document the rule for the next reader

## Verdict

STRENGTHEN (replace the computed side with literals). On money, ledger and payout code this is always worth doing; the rule is protected (`keep-protected-contracts`).

## Detection

```bash
# Expected values built from app constants or arithmetic
grep -rnE "toBe\([^)'\"]*([*/+]|-[^>])[^)]*\)|assert(Same|Equals)\([^,'\"]*([*/+]|-[^>])" tests | head   # "-[^>]" skips ->
grep -rnE "toBe\([A-Z]\w+::[A-Z_]+" tests | head          # expected = an app constant
```

Reference: [Infection — Mutation testing guide](https://infection.github.io/guide/) · Internal: [`circular-mock-is-the-behaviour`](circular-mock-is-the-behaviour.md), [`gate-mutation-before-delete`](gate-mutation-before-delete.md)
