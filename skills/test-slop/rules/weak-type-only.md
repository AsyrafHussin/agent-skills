---
title: Check the Value, Not Just Its Type
impact: HIGH
impactDescription: "`toBeInstanceOf`, `toBeArray` and `not->toBeNull` pass for every wrong value of the right type"
tags: weak, assertions, types, instanceof
---

## Check the Value, Not Just Its Type

**Impact: HIGH (`toBeInstanceOf`, `toBeArray` and `not->toBeNull` pass for every wrong value of the right type)**

A type check is what an agent writes when it does not know the right answer: "it returns a collection", "the result is not null", "it resolves the service". With PHP 8 return types and PHPStan, most of these are already guaranteed before the test runs. The value is the behaviour.

## Incorrect

```php
// ❌ Every wrong answer of the right type passes
it('returns the monthly summary', function () {
    $summary = app(ReportService::class)->monthly(2026, 11);

    expect($summary)->toBeArray()->not->toBeEmpty();
});

it('resolves the sms gateway', function () {
    expect(app(SmsGateway::class))->toBeInstanceOf(SmsGateway::class);
});
```

**Why it's slop:**
- The summary test passes with last month's numbers, or with `['error' => true]`
- The container test asserts what the type system already promised

## Correct

```php
// ✅ Known input, exact output
it('totals November only', function () {
    Sale::factory()->create(['amount' => '10.00', 'sold_at' => '2026-11-03']);
    Sale::factory()->create(['amount' => '99.00', 'sold_at' => '2026-10-31']);

    expect(app(ReportService::class)->monthly(2026, 11))
        ->toMatchArray(['count' => 1, 'amount' => '10.00']);
});

// ✅ The binding that is a decision: which gateway in which environment
it('uses the log gateway outside production', function () {
    config(['services.sms.driver' => 'log']);

    expect(app(SmsGateway::class))->toBeInstanceOf(LogSmsGateway::class);
});
```

**Why it's better:**
- The October row makes the date range part of the test
- The container test now checks a choice (driver → class) instead of the interface

## Verdict

STRENGTHEN to the exact value. DELETE when the type check is a duplicate of a typed return (`: array`) and another test checks the value (holder).

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## type-only/,/^$/p'
```

Reference: [Pest — Expectations](https://pestphp.com/docs/expectations) · Internal: [`weak-no-assertion`](weak-no-assertion.md), [`redundant-framework-behaviour`](redundant-framework-behaviour.md)
