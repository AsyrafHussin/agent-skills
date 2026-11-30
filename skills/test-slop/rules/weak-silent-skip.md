---
title: A Test Must Not Skip Itself When the Code Breaks
impact: HIGH
impactDescription: "A test that catches its own failure and marks itself skipped reports green on the exact day the feature breaks"
tags: weak, skip, try-catch, conditional-skip, database
---

## A Test Must Not Skip Itself When the Code Breaks

**Impact: HIGH (A test that catches its own failure and marks itself skipped reports green on the exact day the feature breaks)**

When an agent cannot make a test pass in the test environment (SQLite instead of MySQL, a missing extension, a route that only exists behind a flag), it often wraps the body in `try { … } catch { markTestSkipped() }` or adds `->skip(fn () => …)`. The suite turns green and nobody notices that the test has not run in months. A skip must be visible and for a reason outside the code under test; otherwise, fix the environment or delete the test.

## Incorrect

```php
// ❌ Any query error, including a real bug, becomes a skip
test('analytics returns the overview', function () {
    try {
        $data = app(AnalyticsService::class)->overview();
        expect($data)->toHaveKey('totalRevenue');
    } catch (QueryException $e) {
        $this->markTestSkipped('MySQL-specific SQL not supported on SQLite');
    }
});

// ❌ Skips forever once the route is renamed
it('opens the beta reports page', function () { /* ... */ })
    ->skip(fn () => ! Route::has('reports.beta'), 'no beta reports route');
```

**Why it's slop:**
- A typo in the SQL throws `QueryException` too, so the bug is reported as "skipped"
- Renaming the route turns the test off instead of red

## Correct

```php
// ✅ Run it where it can run: a MySQL group in CI, skipped by an explicit, environment-only check
test('analytics returns the overview totals', function () {
    Sale::factory()->count(2)->create(['amount' => '10.00']);

    expect(app(AnalyticsService::class)->overview())
        ->toMatchArray(['totalRevenue' => '20.00', 'totalOrders' => 2]);
})->group('mysql')
  ->skip(fn () => DB::connection()->getDriverName() !== 'mysql', 'needs MySQL; run with --group=mysql in CI');

// ✅ A feature behind a switch: test both states instead of skipping one
it('opens the beta reports page when the flag is on and 404s when it is off', function () {
    Feature::activateForEveryone('beta-reports');      // Laravel Pennant
    $this->actingAs($this->user)->get(route('reports.beta'))->assertOk();

    Feature::deactivateForEveryone('beta-reports');
    $this->actingAs($this->user)->get(route('reports.beta'))->assertNotFound();
});
```

**Why it's better:**
- The skip condition is the environment, never the outcome of the code
- `route('reports.beta')` throws if the route is renamed, so the test goes red instead of quiet

## Verdict

STRENGTHEN (make it run, or make the skip depend on the environment only). DELETE if the feature is gone (`dead-removed-feature`). A skip older than a month without an owner is `dead-long-skipped`.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## skipped/,/^$/p'
grep -rnB3 "markTestSkipped" tests | grep -E "catch \(" # skips inside a catch
vendor/bin/pest --list-tests | wc -l; vendor/bin/pest 2>&1 | grep -E "skipped"   # how many never run
```

Reference: [Pest — Skipping Tests](https://pestphp.com/docs/skipping-tests) · Internal: [`dead-long-skipped`](dead-long-skipped.md), [`weak-no-assertion`](weak-no-assertion.md)
