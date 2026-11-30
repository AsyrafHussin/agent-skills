---
title: No Test Reaches the Real Network
impact: MEDIUM
impactDescription: "A real HTTP call makes the test slow, flaky, dependent on someone else's uptime, and sometimes it charges or messages for real"
tags: slow, network, http, preventStrayRequests, msw
---

## No Test Reaches the Real Network

**Impact: MEDIUM (A real HTTP call makes the test slow, flaky, dependent on someone else's uptime, and sometimes it charges or messages for real)**

One forgotten `Http::fake()` and the test calls the payment provider's sandbox, the SMS gateway or a currency API on every run. It passes until the sandbox is down, the rate limit hits, or the "sandbox" key was a live one. Turn stray requests into failures for the whole suite, then fake per test.

## Incorrect

```php
// ❌ Calls the real rates API
it('converts at today rate', function () {
    expect(app(Rates::class)->usdToEur('10.00'))->not->toBeNull();
});
```

## Correct

```php
// ✅ tests/TestCase.php: every Laravel HTTP client request that is not faked fails the test (Pest and PHPUnit alike)
protected function setUp(): void
{
    parent::setUp();
    Http::preventStrayRequests();
}

// ✅ The test fakes the one call it needs, and checks the value
it('converts at the provider rate', function () {
    Http::fake(['rates.example.test/*' => Http::response(['EUR' => '0.92'])]);

    expect(app(Rates::class)->usdToEur('10.00'))->toBe('9.20');
});
```

```ts
// ✅ Vitest/Jest + MSW: unhandled requests are errors
const server = setupServer(http.get('https://rates.example.test/*', () => HttpResponse.json({ EUR: '0.92' })));
beforeAll(() => server.listen({ onUnhandledRequest: 'error' }));
afterEach(() => server.resetHandlers());   // a test's own handlers do not leak into the next
afterAll(() => server.close());
```

**Why it's better:**
- The suite fails loudly the first time a test would have gone out through `Http::`; code that builds its own Guzzle client or calls `curl_*` is not covered, so fake or wrap it too
- The fake makes the value known, so the test can check it instead of `not->toBeNull()`

## Verdict

STRENGTHEN (add the fake and a real assertion). A test whose only purpose was to "ping" a live service is a monitoring check, not a test: move it out of the suite.

## Detection

```bash
grep -rn "preventStrayRequests" tests/Pest.php tests/TestCase.php    # should exist
grep -rLE "Http::fake|preventStrayRequests" $(grep -rlE "Http::|Guzzle|curl_" tests) 2>/dev/null | head   # HTTP-using tests with no fake
```

Reference: [Laravel — HTTP Client (testing, preventing stray requests)](https://laravel.com/docs/13.x/http-client) · Internal: [`dead-flaky`](dead-flaky.md), [`weak-type-only`](weak-type-only.md)
