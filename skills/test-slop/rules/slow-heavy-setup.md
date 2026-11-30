---
title: Build Only the Rows the Test Needs
impact: MEDIUM
impactDescription: "Seeding the whole database or a 200-row world for each test multiplies suite time for no added checking"
tags: slow, setup, seeders, factories, database, refresh-database
---

## Build Only the Rows the Test Needs

**Impact: MEDIUM (Seeding the whole database or a 200-row world for each test multiplies suite time for no added checking)**

`$this->seed()` in `beforeEach`, `Model::factory()->count(200)` to "be realistic", a factory that creates five related models nobody asserts on, a unit test that boots the database for a pure function. Each costs milliseconds; across thousands of tests it is the difference between a three-minute and a twenty-minute suite. Find the slow files with the JUnit log, then cut the setup to what the assertion reads.

## Incorrect

```php
// ❌ The whole seeder for one row
beforeEach(fn () => $this->seed());

it('formats the invoice number', function () {
    expect(Invoice::factory()->create(['seq' => 7])->number)->toBe('INV-0007');
});
```

```php
// ❌ A pure function test that boots the app and the database
uses(Tests\TestCase::class, RefreshDatabase::class)->in('Unit');

it('pads the sequence', fn () => expect(InvoiceNumber::format(7))->toBe('INV-0007'));
```

## Correct

```php
// ✅ No database for a pure function: a plain unit test
it('pads the sequence', fn () => expect(InvoiceNumber::format(7))->toBe('INV-0007'));

// ✅ Only what the assertion reads; make() when it does not need to be saved
it('formats the invoice number', function () {
    expect(Invoice::factory()->make(['seq' => 7])->number)->toBe('INV-0007');
});

// ✅ Shared reference data seeded once, in the one place that needs it
beforeEach(fn () => $this->seed(CurrencySeeder::class));
```

**Why it's better:**
- The pure test runs in microseconds and needs no database at all
- `make()` skips the insert; a targeted seeder seeds 3 rows, not 3,000

## Verdict

STRENGTHEN (cut the setup). Never DELETE for speed; measure before and after with the JUnit log.

## Detection

```bash
vendor/bin/pest --parallel --log-junit .test-slop/junit.xml
python3 $TEST_SLOP/scripts/slowest.py .test-slop/junit.xml --top 20
grep -rn "seed()" tests | head; grep -rnE "count\([0-9]{3,}\)" tests | head
```

Reference: [Pest — Optimizing Tests](https://pestphp.com/docs/optimizing-tests) · [Laravel — Database Testing](https://laravel.com/docs/13.x/database-testing) · Internal: [`slow-not-parallel`](slow-not-parallel.md), [`bloat-copied-setup`](bloat-copied-setup.md)
