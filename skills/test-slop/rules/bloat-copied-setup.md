---
title: Move Repeated Setup Into Factory States and Helpers
impact: MEDIUM
impactDescription: "The same twelve setup lines pasted into forty tests turn one schema change into forty edits"
tags: bloat, setup, factories, helpers, beforeEach
---

## Move Repeated Setup Into Factory States and Helpers

**Impact: MEDIUM (The same twelve setup lines pasted into forty tests turn one schema change into forty edits)**

The arrange block an agent wrote once is copied into every test after it: create the shop, the owner, the plan, the wallet, attach the role, set three settings. When the schema changes, forty tests break for one reason. Worse, a fixture copied with one value changed hides which value the test is about. Put the common world in a factory state or a named helper; leave in the test only the value it is about.

## Incorrect

```php
// ❌ Pasted into every test in the file, one value different in some
it('refunds a paid order', function () {
    $shop = Shop::factory()->create(['currency' => 'EUR']);
    $owner = User::factory()->create();
    $shop->owners()->attach($owner, ['role' => 'owner']);
    config(['refunds.enabled' => true, 'refunds.window_days' => 14]);
    $customer = User::factory()->create();
    $order = Order::factory()->for($shop)->for($customer)->create(['status' => 'paid', 'total' => '50.00', 'paid_at' => now()->subDays(3)]);
    // ... the test
});
```

## Correct

```php
// ✅ tests/Pest.php: a named helper for the common world
function paidOrder(array $attributes = []): Order
{
    config(['refunds.enabled' => true, 'refunds.window_days' => 14]);

    return Order::factory()->forShopWithOwner()->paid()->create($attributes);
}

// ✅ Each test shows only the value it is about
it('refunds a paid order inside the window', function () {
    $order = paidOrder(['paid_at' => now()->subDays(3)]);
    // ...
});

it('refuses a refund after the window', function () {
    $order = paidOrder(['paid_at' => now()->subDays(15)]);
    // ...
});
```

**Why it's better:**
- A schema change is one edit in the factory state
- The difference between the two tests (3 days vs 15) is the only thing visible, which is the rule

## Verdict

Not a deletion reason. Restructure; often it reveals that two "different" tests were the same (`redundant-same-shape-dataset`).

## Detection

```bash
# The most repeated setup lines across tests
grep -rhE "^[[:space:]]+[$][a-zA-Z_]+ = [A-Za-z_]+::factory\(\)" tests | sed 's/^[[:space:]]*//' | sort | uniq -c | sort -rn | head
```

Reference: [Laravel — Database Testing (factory states)](https://laravel.com/docs/13.x/eloquent-factories) · Internal: [`bloat-giant-file`](bloat-giant-file.md), [`slow-heavy-setup`](slow-heavy-setup.md)
