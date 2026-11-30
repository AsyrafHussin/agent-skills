---
title: Find Tests Whose Kills Are a Subset of Another's
impact: HIGH
impactDescription: "A test that runs the same lines and kills no mutant the others miss is pure run time"
tags: redundant, coverage, mutation-testing, minimization
---

## Find Tests Whose Kills Are a Subset of Another's

**Impact: HIGH (A test that runs the same lines and kills no mutant the others miss is pure run time)**

Not all duplicates look alike. Two tests can be written differently and still check the same thing: the "happy path" test and the "shows the total" test both create an order, open the page and assert the total. Redundancy is a property of what a test *catches*, not how it reads. The test whose killed mutants are all killed by others is the candidate; which one to remove is chosen by readability, not by order in the file.

## Incorrect

```php
// ❌ Three tests, one behaviour
it('shows the order page', function () {
    $order = Order::factory()->withItems(2, price: '10.00')->create();
    $this->actingAs($order->user)->get("/orders/{$order->id}")->assertOk()->assertSee('20.00');
});

it('calculates the order total', function () {
    $order = Order::factory()->withItems(2, price: '10.00')->create();
    expect($order->total())->toBe('20.00');
});

it('displays the total on the page', function () {
    $order = Order::factory()->withItems(2, price: '10.00')->create();
    $this->actingAs($order->user)->get("/orders/{$order->id}")->assertSee('20.00');
});
```

**Why it's slop:**
- Test 3 is test 1 without the status check: every mutant it kills, test 1 kills
- The real rule (totals, discounts, rounding) has one example; the suite has three copies of that one example

## Correct

```php
// ✅ One page test (it renders, with the total) and one rule test with real cases
it('shows the order with its total', function () {
    $order = Order::factory()->withItems(2, price: '10.00')->create();

    $this->actingAs($order->user)->get("/orders/{$order->id}")
        ->assertOk()
        ->assertInertia(fn ($page) => $page->where('order.total', '20.00'));
});

it('totals the items after the discount', function (array $prices, ?string $code, string $total) {
    $order = Order::factory()->withItemPrices($prices)->create(['discount_code' => $code]);

    expect($order->total())->toBe($total);
})->with([
    'two items'       => [['10.00', '10.00'], null, '20.00'],
    '10% off'         => [['10.00', '10.00'], 'TEN', '18.00'],
    'rounds the cent' => [['0.335'], null, '0.34'],
]);
```

**Why it's better:**
- The duplicate is gone and the freed effort went into cases that kill new mutants (discount, rounding)
- `mutate-gate check` shows `killed` equal or higher

## Verdict

DELETE the subset test (holder: the superset test), or MERGE when each holds one distinct assertion. Confirm with the mutation gate; coverage overlap alone is not enough (`gate-mutation-before-delete`).

## Detection

```bash
# Per-test coverage is not built into Pest; use the mutation gate as the oracle:
bash $TEST_SLOP/scripts/mutate-gate.sh baseline 'App\Models\Order' tests/Feature/Orders
# remove the candidate, then
bash $TEST_SLOP/scripts/mutate-gate.sh check    'App\Models\Order' tests/Feature/Orders
```

Reference: [Gyori et al. — Comparing coverage- and mutation-based test-suite reduction](https://mir.cs.illinois.edu/gyori/pubs/fse14reduction.pdf) · Internal: [`redundant-same-shape-dataset`](redundant-same-shape-dataset.md), [`redundant-same-flow-twice`](redundant-same-flow-twice.md)
