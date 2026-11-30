---
title: Test a Rule at One Layer, Not at Every Layer
impact: HIGH
impactDescription: "The same rule checked in a unit test, a feature test, an API test and an E2E spec breaks four tests per change and runs the slowest copy every time"
tags: redundant, layers, e2e, feature-tests, unit-tests, playwright
---

## Test a Rule at One Layer, Not at Every Layer

**Impact: HIGH (The same rule checked in a unit test, a feature test, an API test and an E2E spec breaks four tests per change and runs the slowest copy every time)**

Agents add a test at whatever layer they happen to be editing, so one rule ends up asserted in the service test, the controller test, the mobile-API test and the browser spec. Each layer should check what only it can: the service the rule, the controller the wiring (validation, auth, the response shape), the E2E spec that a real user can complete the flow. The rule's cases belong in the fastest layer.

## Incorrect

```php
// ❌ Unit: the rule
it('refuses a withdrawal over the balance', function () { /* service throws */ });
// ❌ Feature (web): the same rule again, with 3 boundary cases
it('refuses a withdrawal over the balance on the web', function () { /* 3 cases */ });
// ❌ Feature (API): the same rule and the same 3 cases
it('refuses a withdrawal over the balance in the app API', function () { /* 3 cases */ });
```

```ts
// ❌ E2E: the same 3 boundary cases through a real browser, 12 seconds each
test('refuses 100.01 on a 100.00 balance', async ({ page }) => { /* ... */ });
```

## Correct

```php
// ✅ Service: every boundary of the rule (fast, many cases)
it('allows up to the balance and no more', function (string $amount, bool $ok) {
    $wallet = Wallet::factory()->balance('100.00')->create();
    $attempt = fn () => app(WithdrawalService::class)->request($wallet, $amount);

    $ok ? expect($attempt()->amount)->toBe($amount)
        : expect($attempt)->toThrow(InsufficientBalance::class);
})->with([['50.00', true], ['100.00', true], ['100.01', false]]);

// ✅ Web and API: one case each, proving the wiring turns the refusal into the right response
it('answers an over-balance withdrawal with the error', function (string $uri) {
    $this->actingAs(User::factory()->withBalance('100.00')->create())
        ->postJson($uri, ['amount' => '100.01'])
        ->assertUnprocessable()
        ->assertJsonValidationErrors('amount');
})->with(['/withdrawals', '/api/v1/withdrawals']);
```

```ts
// ✅ E2E: one happy path; the rule is not re-tested in the browser
test('a member withdraws part of the balance', async ({ page }) => { /* ... */ });
```

**Why it's better:**
- Boundaries run in milliseconds at the service layer; the browser runs once
- A rule change edits one dataset, not four files

## Verdict

MERGE the boundary cases into the lowest layer that can hold them; keep one wiring case per upper layer; DELETE the rest with the service test as holder. Gate on the service class.

## Detection

```bash
# The same rule words across layers
grep -rlE "over the balance|insufficient" tests/Unit tests/Feature tests/e2e | sort
```

Reference: [Google Testing Blog — Just say no to more end-to-end tests](https://testing.googleblog.com/2015/04/just-say-no-to-more-end-to-end-tests.html) · Internal: [`redundant-coverage-subset`](redundant-coverage-subset.md), [`slow-heavy-setup`](slow-heavy-setup.md)
