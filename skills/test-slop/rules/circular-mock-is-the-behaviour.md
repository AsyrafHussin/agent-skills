---
title: Do Not Mock the Thing You Are Testing
impact: HIGH
impactDescription: "When the mock performs the behaviour, the test passes with the real code deleted"
tags: circular, mocks, partial-mock, mockery, vi.mock
---

## Do Not Mock the Thing You Are Testing

**Impact: HIGH (When the mock performs the behaviour, the test passes with the real code deleted)**

An agent that cannot get the setup right mocks its way past it, and sometimes mocks the very method the test is about: a partial mock of the service with `calculate()` stubbed, a `vi.mock` of the module whose function is asserted, a fake repository that returns the answer the test expects. Mock the edges you do not own (HTTP, the clock, a payment gateway), never the unit under test. `code-slop`'s `test-mock-everything` covers the general overuse; this rule is the circular case.

## Incorrect

```php
// ❌ The method under test is stubbed
it('applies the member discount', function () {
    $pricing = Mockery::mock(PricingService::class)->makePartial();
    $pricing->shouldReceive('discountFor')->andReturn('5.00');

    expect($pricing->priceFor(Member::factory()->create(), '50.00'))->toBe('45.00');
});
```

```ts
// ❌ The module under test is mocked, then asserted
vi.mock('./total', () => ({ total: () => 25 }));
import { total } from './total';

it('totals the cart', () => {
  expect(total([19.9, 5.1])).toBe(25);
});
```

**Why it's slop:**
- `discountFor` is the discount rule; with it stubbed, the test checks one subtraction
- The TS test asserts the mock's own return value: delete `total.ts`'s body and it stays green

## Correct

```php
// ✅ Real service; only the edge it does not own is faked
it('gives a premium member 10% off', function () {
    $member = Member::factory()->tier('premium')->create();

    expect(app(PricingService::class)->priceFor($member, '50.00'))->toBe('45.00');
});

it('prices in the local currency at the provider rate', function () {
    Http::fake(['rates.example.test/*' => Http::response(['EUR' => '0.92'])]);

    expect(app(PricingService::class)->localPrice('10.00', 'EUR'))->toBe('9.20');
});
```

```ts
// ✅ Import the real function
import { total } from './total';

it('totals the cart to the cent', () => {
  expect(total(['19.90', '5.10'])).toBe('25.00');
});
```

**Why it's better:**
- The discount and total rules run for real, so their mutants die
- The only fake is the network, which the test does not own

## Verdict

STRENGTHEN (remove the mock of the unit, fake only the edge). If the test cannot run without mocking its own subject, it is testing nothing: DELETE with a holder, or rewrite through the public path.

## Detection

```bash
grep -rnE "makePartial\(\)|partialMock\(" tests | head
grep -rnE "vi\.mock\('\./|jest\.mock\('\./" --include=*.test.* -r . | head   # mocks of a sibling module
```

Reference: [Laravel — Mocking](https://laravel.com/docs/13.x/mocking) · [Google Testing Blog — Change-detector tests](https://testing.googleblog.com/2015/01/testing-on-toilet-change-detector-tests.html) · Internal: [`weak-asserts-the-fixture`](weak-asserts-the-fixture.md), [`brittle-implementation-calls`](brittle-implementation-calls.md)
