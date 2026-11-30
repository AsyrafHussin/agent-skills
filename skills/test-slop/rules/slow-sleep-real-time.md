---
title: Fake the Clock and the Sleep
impact: MEDIUM
impactDescription: "A real sleep costs its full length on every run, and a real clock makes the test depend on when it runs"
tags: slow, sleep, time, travel, Sleep::fake, fake-timers
---

## Fake the Clock and the Sleep

**Impact: MEDIUM (A real sleep costs its full length on every run, and a real clock makes the test depend on when it runs)**

`sleep(2)` to wait for a retry, `usleep()` around a rate limiter, `await new Promise(r => setTimeout(r, 1000))` in a component test, or a test that waits for a real minute to pass a cache TTL. Laravel and the JS runners can move time instead: `travel()`/`travelTo()`, `Sleep::fake()`, `vi.useFakeTimers()`. Slow is never a reason to delete; it is a reason to fake time.

## Incorrect

```php
// ❌ Waits for real
it('retries the gateway after a pause', function () {
    Http::fakeSequence()->pushStatus(503)->push(['ok' => true]);

    app(GatewayClient::class)->send($payload);   // calls sleep(2) between tries

    Http::assertSentCount(2);
});

it('expires the code after five minutes', function () {
    $code = app(OtpService::class)->issue($this->user);
    sleep(301);
    expect(app(OtpService::class)->check($this->user, $code))->toBeFalse();
});
```

```ts
// ❌ A real second per run
it('hides the toast', async () => {
  render(<Toast />);
  await new Promise((r) => setTimeout(r, 1000));
  expect(screen.queryByRole('status')).toBeNull();
});
```

## Correct

```php
// ✅ Laravel's Sleep facade (the client calls Sleep::for(2)->seconds()) and time travel
it('retries the gateway after a two-second pause', function () {
    Sleep::fake();
    Http::fakeSequence()->pushStatus(503)->push(['ok' => true]);

    app(GatewayClient::class)->send($payload);

    Http::assertSentCount(2);
    Sleep::assertSlept(fn ($duration) => (int) $duration->totalSeconds === 2, times: 1);
});

it('expires the code after five minutes, not before', function () {
    $code = app(OtpService::class)->issue($this->user);

    $this->travel(299)->seconds();
    expect(app(OtpService::class)->check($this->user, $code))->toBeTrue();

    $this->travel(2)->seconds();
    expect(app(OtpService::class)->check($this->user, $code))->toBeFalse();
});
```

```ts
// ✅ Fake timers
beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());   // restored even when an assertion fails

it('hides the toast after a second', () => {
  render(<Toast />);
  act(() => { vi.advanceTimersByTime(1000); });
  expect(screen.queryByRole('status')).toBeNull();
});
```

**Why it's better:**
- Milliseconds instead of minutes, and the boundary (299 vs 301 seconds) is now checked
- The app code must use `Sleep::for()` instead of `sleep()` for the fake to work, which is a small, worthwhile change

## Verdict

STRENGTHEN (fake time). Never DELETE for speed.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## sleeps/,/^$/p'
grep -rnE "\bu?sleep\(" app | head      # app code that the tests cannot fake
```

Reference: [Laravel — Helpers (Sleep)](https://laravel.com/docs/13.x/helpers) · [Laravel — Mocking (time)](https://laravel.com/docs/13.x/mocking) · Internal: [`dead-flaky`](dead-flaky.md)
