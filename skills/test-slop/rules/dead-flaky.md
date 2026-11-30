---
title: Fix the Cause of a Flaky Test, or Quarantine It
impact: MEDIUM
impactDescription: "A test that fails one run in ten teaches everyone to re-run red builds, which hides the real failures too"
tags: dead, flaky, time, randomness, order-dependence, parallel
---

## Fix the Cause of a Flaky Test, or Quarantine It

**Impact: MEDIUM (A test that fails one run in ten teaches everyone to re-run red builds, which hides the real failures too)**

Flakiness almost always has one of five causes: the real clock (`now()` crossing midnight or a month end), randomness (`fake()->randomFloat()` hitting an edge), order (a test relying on another's data or a static cache), shared state in parallel runs (the same file path or cache key), or a real network or timer. Retrying hides it. Find the cause, fix it, and if it cannot be fixed today, move it to a quarantine group that does not block merges and has an owner.

## Incorrect

```php
// ❌ Fails on the last day of the month and when the factory rolls 0
it('counts this month sales', function () {
    Sale::factory()->count(3)->create(['amount' => fake()->randomFloat(2, 0, 100)]);

    expect(app(ReportService::class)->thisMonth()['count'])->toBe(3);   // created_at = now(), month may roll
});
```

```ts
// ❌ "Fixed" with retries
test.describe.configure({ retries: 3 });
```

## Correct

```php
// ✅ Fixed clock, fixed values
it('counts this month sales', function () {
    $this->travelTo('2026-11-15 12:00');
    Sale::factory()->count(3)->create(['amount' => '10.00']);
    Sale::factory()->create(['amount' => '10.00', 'created_at' => '2026-10-31 23:59']);

    expect(app(ReportService::class)->thisMonth()['count'])->toBe(3);
});
```

```php
// ✅ When it cannot be fixed today: quarantined, owned, dated
it('renders the PDF with the embedded font', function () { /* ... */ })
    ->group('quarantine');   // owner: payments team, since 2026-11-30, cause: PDF temp dir shared across processes
// CI: vendor/bin/pest --exclude-group=quarantine   (blocking)
//     vendor/bin/pest --group=quarantine           (non-blocking, reported)
```

**Why it's better:**
- The clock and the data are fixed, so the result is the same every run, in any order
- Quarantine keeps the signal without blocking everyone, and the owner and date stop it living forever

## Verdict

STRENGTHEN (fix the cause). Quarantine is a holding state with an owner and a date; a quarantined test older than a month is `dead-long-skipped`.

## Detection

```bash
# Run the folder several times in random order; anything that changes result is flaky
for i in 1 2 3 4 5; do vendor/bin/pest tests/Feature/Reports --order-by=random --parallel 2>&1 | tail -1; done
grep -rnE "fake\(\)->random|rand\(|mt_rand|now\(\)" tests | grep -v travel | head
```

Reference: [Martin Fowler — Eradicating Non-Determinism in Tests](https://martinfowler.com/articles/nonDeterminism.html) · Internal: [`slow-sleep-real-time`](slow-sleep-real-time.md), [`brittle-incidental-detail`](brittle-incidental-detail.md)
