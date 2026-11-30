---
title: Do Not Assert the Value You Just Set
impact: HIGH
impactDescription: "A test that creates a row with status 'paid' and asserts the status is 'paid' tests the factory"
tags: weak, fixtures, factories, tautology
---

## Do Not Assert the Value You Just Set

**Impact: HIGH (A test that creates a row with status 'paid' and asserts the status is 'paid' tests the factory)**

The arrange step writes a value, the act step does nothing to it, and the assert step reads it back. It looks like a test because it has all three parts, but no application code ran between the write and the read. Common forms: assert the factory's attributes, assert the request payload echoed in the database row the controller just copied, assert a mock's return value.

## Incorrect

```php
// ❌ Reads back what the arrange step wrote
it('creates a paid order', function () {
    $order = Order::factory()->create(['status' => 'paid', 'total' => '50.00']);

    expect($order->status)->toBe('paid')
        ->and($order->total)->toBe('50.00');
});

// ❌ Asserts the stub's own answer
it('gets the rate', function () {
    $rates = Mockery::mock(RateProvider::class);
    $rates->shouldReceive('rate')->andReturn('0.92');

    expect($rates->rate('EUR'))->toBe('0.92');
});
```

**Why it's slop:**
- No line of `app/` changes the outcome; mutation testing reports every mutant in the model as surviving
- The mock test calls the mock

## Correct

```php
// ✅ The app decides the value
it('marks the order paid and stamps the time when the payment succeeds', function () {
    $this->travelTo('2026-11-30 10:00');
    $order = Order::factory()->pending()->create(['total' => '50.00']);

    app(PaymentService::class)->capture($order, gatewayRef: 'ch_1');

    $order->refresh();
    expect($order->status)->toBe(OrderStatus::Paid)
        ->and($order->paid_at->toDateTimeString())->toBe('2026-11-30 10:00:00');
});

// ✅ The stub is input; the assertion is on what your code did with it
it('converts the price at the provider rate, rounded to the cent', function () {
    $this->mock(RateProvider::class)->shouldReceive('rate')->with('EUR')->andReturn('0.9234');

    expect(app(PriceConverter::class)->toLocal('10.00', 'EUR'))->toBe('9.23');
});
```

**Why it's better:**
- The asserted values are produced by `PaymentService` and `PriceConverter`, so their mutants die
- The fixture values stay as inputs, not as answers

## Verdict

STRENGTHEN by putting the real act step in (usually what the test name promised). DELETE when the act step already has a test (holder).

## Detection

```bash
# Values written in arrange and read back unchanged: review by hand; mutation survivors in the model confirm it
bash $TEST_SLOP/scripts/mutate-gate.sh baseline 'App\Models\Order' tests/Feature/Orders    # untested mutants in the model are the leads
```

Reference: [Infection — Mutation testing explained](https://infection.github.io/guide/) · Internal: [`circular-mock-is-the-behaviour`](circular-mock-is-the-behaviour.md), [`redundant-framework-behaviour`](redundant-framework-behaviour.md)
