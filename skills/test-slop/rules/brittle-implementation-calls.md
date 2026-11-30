---
title: Assert Outcomes, Not Which Internal Methods Were Called
impact: MEDIUM
impactDescription: "Expecting exact internal calls locks the implementation in place: every refactor breaks the test, no bug does"
tags: brittle, change-detector, mocks, shouldReceive, reflection, private-methods
---

## Assert Outcomes, Not Which Internal Methods Were Called

**Impact: MEDIUM (Expecting exact internal calls locks the implementation in place: every refactor breaks the test, no bug does)**

`shouldReceive('loadRates')->once()`, `shouldReceive('applyDiscount')->with(...)` on your own collaborators, or calling a private method through reflection: the test now describes *how* the code works today. Merge two methods, cache a call, reorder steps, and it goes red while the result is identical. Call expectations are right at the edges you do not own (a gateway charged once, a mail sent, a job dispatched), where the call *is* the outcome.

## Incorrect

```php
// ❌ The internal steps, in order
it('checks out the cart', function () {
    $pricing = Mockery::mock(PricingService::class);
    $pricing->shouldReceive('loadRates')->once()->ordered();
    $pricing->shouldReceive('applyDiscount')->once()->ordered()->andReturn('45.00');
    app()->instance(PricingService::class, $pricing);

    app(CheckoutService::class)->checkout($this->cart);
});

// ❌ A private method through reflection
it('rounds in the helper', function () {
    $m = new ReflectionMethod(CheckoutService::class, 'roundCents');

    expect($m->invoke(app(CheckoutService::class), '0.335'))->toBe('0.34');
});
```

**Why it's slop:**
- Caching `loadRates` or folding it into `applyDiscount` breaks the test; charging the wrong amount does not
- The private helper's test survives deleting the only caller

## Correct

```php
// ✅ What the customer and the gateway see
it('charges the discounted total once and records the order', function () {
    $gateway = $this->mock(PaymentGateway::class);   // an edge we do not own: the call is the outcome
    $gateway->shouldReceive('charge')->once()->with('45.00', 'tok_1')->andReturn('ch_1');

    $order = app(CheckoutService::class)->checkout($this->cartWorth('50.00'), token: 'tok_1');

    expect($order->total)->toBe('45.00')->and($order->gateway_ref)->toBe('ch_1');
});

// ✅ The rounding through the public path
it('rounds the total to the cent, half up', function () {
    expect(app(CheckoutService::class)->checkout($this->cartWorth('0.335'))->total)->toBe('0.34');
});
```

**Why it's better:**
- Internals can be refactored freely; the test fails only when the amount or the charge is wrong
- The private helper is covered by the behaviour that uses it

## Verdict

STRENGTHEN (move the assertion to the outcome). DELETE a reflection test when a public-path test covers the helper (holder + mutation gate).

## Detection

```bash
grep -rnE "ReflectionMethod|ReflectionProperty|setAccessible\(true\)" tests | head
grep -rnE -e "->ordered\(\)|shouldReceive\('[a-z]\w+'\)->once\(\)" tests | head   # then check: own class or an edge?
```

Reference: [Google Testing Blog — Prefer testing public APIs over implementation-detail classes](https://testing.googleblog.com/2015/01/testing-on-toilet-prefer-testing-public.html) · Internal: [`circular-mock-is-the-behaviour`](circular-mock-is-the-behaviour.md)
