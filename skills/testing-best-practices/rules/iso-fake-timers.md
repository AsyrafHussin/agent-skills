---
title: Fake Timers for Time-Dependent Code
impact: CRITICAL
impactDescription: "removes clock-based flakiness and real waiting from time-dependent tests"
tags: test-isolation, fake-timers, dates, debounce, vitest
---

## Fake Timers for Time-Dependent Code

**Impact: CRITICAL (removes clock-based flakiness and real waiting from time-dependent tests)**

When code reads the clock directly (`Date.now()`, `new Date()`) or schedules work (`setTimeout`, `setInterval`, debounce), control time with `vi.useFakeTimers()`. Pin the date with `vi.setSystemTime()`, move time with `vi.advanceTimersByTime()`, and restore real timers after each test. Where you own the design, injecting a clock (see `iso-deterministic`) is still the cleaner option.

## Incorrect

```typescript
// ❌ Bad: real clock and real waiting
import { describe, test, expect, vi } from 'vitest';
import { isOverdue, debounce } from './invoice';

describe('invoice timing', () => {
  test('marks an invoice overdue after its due date', () => {
    // Passes today, fails once the calendar moves past this date
    expect(isOverdue(new Date('2026-12-31T00:00:00Z'))).toBe(false);
  });

  test('searches once after typing stops', async () => {
    const search = vi.fn();
    const debounced = debounce(search, 300);

    debounced('in');
    debounced('invoice');

    // Real wait: slow, and flaky on a busy CI runner
    await new Promise(resolve => setTimeout(resolve, 350));
    expect(search).toHaveBeenCalledWith('invoice');
  });
});
```

**Problems:**
- The result depends on the day the suite runs
- Real `setTimeout` waits add up across the suite
- Timing margins (`350` vs `300`) fail under CPU load
- Fake timers left on leak into the next test

## Correct

```typescript
// ✅ Good: fake timers, a pinned date, and explicit time steps
import { describe, test, expect, vi, beforeEach, afterEach } from 'vitest';
import { isOverdue, debounce } from './invoice';

describe('invoice timing', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  test('marks an invoice overdue the day after its due date', () => {
    vi.setSystemTime(new Date('2026-03-02T09:00:00Z'));

    expect(isOverdue(new Date('2026-03-01T23:59:59Z'))).toBe(true);
  });

  test('searches once after typing stops for 300ms', () => {
    const search = vi.fn();
    const debounced = debounce(search, 300);

    debounced('in');
    debounced('inv');
    debounced('invoice');

    vi.advanceTimersByTime(299);
    expect(search).not.toHaveBeenCalled();

    vi.advanceTimersByTime(1);
    expect(search).toHaveBeenCalledExactlyOnceWith('invoice');
  });

  test('sends the reminder after 5 seconds', async () => {
    const sendReminder = vi.fn();
    setTimeout(sendReminder, 5000);

    // Async variant also flushes promises queued by the timer callbacks
    await vi.advanceTimersByTimeAsync(5000);

    expect(sendReminder).toHaveBeenCalledOnce();
  });
});
```

**Benefits:**
- `vi.setSystemTime()` fixes `Date.now()` and `new Date()` to one moment, so date logic gives the same answer every day
- `vi.advanceTimersByTime()` runs scheduled callbacks instantly: no real waiting
- Stepping to `299` then `1` proves the exact boundary, not just "roughly later"
- `vi.useRealTimers()` in `afterEach` keeps fake time from leaking into other tests

Guidelines:
- With Testing Library's `user-event`, pass `userEvent.setup({ advanceTimers: vi.advanceTimersByTime })` so its internal delays move with fake time. If a test still hangs (for example a `waitFor` polling loop), add `vi.useFakeTimers({ shouldAdvanceTime: true })`; that lets real time advance the clock too, so step the clock yourself in boundary assertions
- Prefer `vi.advanceTimersByTimeAsync()` / `vi.runAllTimersAsync()` when timer callbacks await promises
- In Jest the same calls are `jest.useFakeTimers()`, `jest.setSystemTime()` and `jest.advanceTimersByTime()`

Reference: [Vitest — Timers](https://vitest.dev/guide/mocking/timers) · [Vitest — vi API](https://vitest.dev/api/vi)
