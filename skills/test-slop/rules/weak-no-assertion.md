---
title: Every Test Asserts Something It Could Get Wrong
impact: HIGH
impactDescription: "A test with no assertion passes whenever the code does not throw, which is almost always"
tags: weak, assertions, risky-tests, doesnt-throw
---

## Every Test Asserts Something It Could Get Wrong

**Impact: HIGH (A test with no assertion passes whenever the code does not throw, which is almost always)**

"It runs the import", "it handles the webhook", "it processes the queue": the body calls the code and ends. PHPUnit marks such a test *risky* only when it makes no assertion at all, and many suites silence that. Before acting, rule out the false positives the scanner already skips: `->throws()`, `expectException()`, mock expectations (`shouldReceive`, `shouldNotHaveReceived`), artisan `expectsOutput`, Playwright `waitForURL`, and helpers named `assert*`/`expect*`.

## Incorrect

```php
// ❌ Green as long as nothing throws
it('processes the payment webhook', function () {
    $this->postJson('/webhooks/payments', ['id' => 'evt_1', 'status' => 'paid']);
});

it('runs the nightly import', function () {
    $this->artisan('import:products');
});
```

**Why it's slop:**
- The webhook test passes when the controller ignores the payload, and when it answers 500 (no status check)
- The import passes when it imports nothing

## Correct

```php
// ✅ The effect, and the response the sender relies on
it('marks the order paid when the payment webhook says paid', function () {
    $order = Order::factory()->pending()->create(['payment_ref' => 'evt_1']);

    $this->postJson('/webhooks/payments', ['id' => 'evt_1', 'status' => 'paid'])->assertNoContent();

    expect($order->fresh()->status)->toBe(OrderStatus::Paid);
});

it('imports each product in the feed once', function () {
    Http::fake(['feed.example.test/*' => Http::response([['sku' => 'A1'], ['sku' => 'B2']])]);

    $this->artisan('import:products')->assertSuccessful();
    $this->artisan('import:products')->assertSuccessful();

    expect(Product::pluck('sku')->sort()->values()->all())->toBe(['A1', 'B2']);
});
```

**Why it's better:**
- Each test names the effect it protects, so mutants that drop the effect die
- Running the import twice turns "idempotent" from a hope into a check

## Verdict

STRENGTHEN (almost always: the test was written for a reason, it just never checked it). DELETE only when the same call is asserted elsewhere (holder).

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## no-assertion/,/^$/p'
# PHPUnit: do not hide risky tests
grep -n "beStrictAboutTestsThatDoNotTestAnything" phpunit.xml   # should not be "false"
```

Reference: [PHPUnit — Risky tests](https://docs.phpunit.de/en/12.5/risky-tests.html) · Internal: [`weak-status-only`](weak-status-only.md), [`weak-type-only`](weak-type-only.md)
