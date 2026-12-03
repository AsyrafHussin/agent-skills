---
title: Write Table-Driven Tests With go test, t.Run and t.Cleanup
impact: MEDIUM
impactDescription: Avoids parallel subtests that run after their teardown, cached results mistaken for fresh runs, and hunting for an assertion library
tags: go, php, laravel, testing, go-test, table-driven, subtests, parallel, phpunit, pest
---

## Write Table-Driven Tests With go test, t.Run and t.Cleanup

**Impact: MEDIUM (Avoids parallel subtests that run after their teardown, cached results mistaken for fresh runs, and hunting for an assertion library)**

## In PHP

```php
<?php
// A Pest dataset is a table of cases run through one test body; here the same idea with plain asserts
function priceOf(string $sku): int
{
    return ['tea' => 450, 'coffee' => 900][$sku] ?? throw new InvalidArgumentException("unknown sku $sku");
}

$cases = ['tea' => [450], 'coffee' => [900]];
foreach ($cases as $sku => [$want]) {
    assert(priceOf($sku) === $want, "price of $sku");
}

try {
    priceOf('cake');
    assert(false);
} catch (InvalidArgumentException $e) {
    assert($e->getMessage() === 'unknown sku cake');
}
```

PHPUnit and Pest bring assertions (`assertSame`, `expect()->toBe()`), datasets or data providers, and `setUp`/`tearDown` (`beforeEach`/`afterEach`); Laravel adds HTTP and database assertions on top.

## What Changes

- **Tests live beside the code**: a file ending in `_test.go` in the same directory, with functions `func TestXxx(t *testing.T)`. "The file will be excluded from regular package builds but will be included when the 'go test' command is run." Use `package price` to test unexported names, or `package price_test` to test only the exported API
- **There is no assertion library in the standard library**: compare and report with `t.Errorf` (the test keeps going) or `t.Fatalf` (it stops). "Error is equivalent to Log followed by Fail." "Fatal is equivalent to Log followed by FailNow." Write the message yourself: `PriceOf("tea") = 400, want 450`. `assertSame`, `assertDatabaseHas` and friends do not exist; for HTTP tests use `net/http/httptest` (see `laravel-go-testing`)
- **Datasets become tables**: a slice of structs and a loop, with `t.Run(name, func(t *testing.T) {...})` for each case. Each subtest reports on its own, and `go test -run 'TestPrices/tea'` runs one case
- **Helpers**: call `t.Helper()` first. "Helper marks the calling function as a test helper function." A failure is then reported at the caller's line
- **`t.Parallel` changes when a subtest runs**: `t.Run` "blocks until f returns or calls t.Parallel". A parallel subtest pauses, and runs only after the parent test function has returned, so a `defer db.Close()` in the parent (the `tearDown` habit) runs first. Use `t.Cleanup`: "Cleanup registers a function to be called when the test (or subtest) and all its subtests complete." `t.Setenv` and `t.Chdir` cannot be used in a parallel test: the test panics
- **Results are cached**: when you name packages (`go test ./...`), a passing package is not run again until its code or inputs change, and `go test` prints `(cached)`. "The idiomatic way to disable test caching explicitly is to use -count=1."
- **Run with `-race` in CI**: parallel subtests and goroutines in the code under test can race (see `conc-shared-state-and-races`)
- **Benchmarks and fuzzing are built in**: `func BenchmarkXxx(b *testing.B)` with a `for b.Loop() { ... }` body runs with `go test -bench .`; `func FuzzXxx(f *testing.F)` with `f.Fuzz(...)` runs with `go test -fuzz FuzzXxx`

| PHPUnit / Pest | Go |
|---|---|
| `tests/Unit/PriceTest.php` | `price_test.go` next to `price.go` |
| `it('...')` / `public function test...()` | `func TestXxx(t *testing.T)` |
| `assertSame($want, $got)` / `expect($got)->toBe($want)` | `if got != want { t.Errorf(...) }` |
| Dataset / data provider | Table of structs + `t.Run` per case |
| `setUp` / `tearDown`, `afterEach` | Code at the top of the test, `t.Cleanup` |
| `--filter` | `-run 'TestPrices/tea'` |
| `--parallel` | `t.Parallel()` per test |
| (no cache) | `(cached)`; `-count=1` to rerun |

- **Tested with Go 1.27**: `go test` on the incorrect test failed with `--- FAIL: TestPrices/tea` and `--- FAIL: TestPrices/coffee`, both `db is closed`; the correct tests passed under `go test -race` (`TestPrices/tea`, `TestPrices/coffee`, `TestUnknownSKU`); a second plain `go test` run of the correct package printed `(cached)`, and a run with `-count=1` did not

## Incorrect

```go
package teardown

import "testing"

// ❌ setUp/tearDown habit: the deferred Close runs when TestPrices returns,
// and parallel subtests only start after that, so every subtest finds the DB closed
func TestPrices(t *testing.T) {
	db := &DB{}
	defer db.Close()

	tests := []struct {
		sku  string
		want int
	}{
		{"tea", 450},
		{"coffee", 900},
	}
	for _, tc := range tests {
		t.Run(tc.sku, func(t *testing.T) {
			t.Parallel()
			got, err := db.PriceOf(tc.sku)
			if err != nil {
				t.Fatal(err)
			}
			if got != tc.want {
				t.Errorf("PriceOf(%q) = %d, want %d", tc.sku, got, tc.want)
			}
		})
	}
}
```

## Correct

The code under test (`db.go`; the incorrect test uses the same `DB`):

```go
package correct

import "errors"

// DB stands in for a database connection that tests open and close
type DB struct {
	closed bool
}

func (db *DB) Close() {
	db.closed = true
}

func (db *DB) PriceOf(sku string) (int, error) {
	if db.closed {
		return 0, errors.New("db is closed")
	}
	prices := map[string]int{"tea": 450, "coffee": 900}
	price, ok := prices[sku]
	if !ok {
		return 0, errors.New("unknown sku " + sku)
	}
	return price, nil
}
```

The tests (`db_test.go`):

```go
package correct

import "testing"

// ✅ A table of cases, one named subtest each, and cleanup that waits for the subtests
func TestPrices(t *testing.T) {
	db := &DB{}
	t.Cleanup(db.Close) // runs after this test and all its subtests complete

	tests := []struct {
		sku  string
		want int
	}{
		{"tea", 450},
		{"coffee", 900},
	}
	for _, tc := range tests {
		t.Run(tc.sku, func(t *testing.T) {
			t.Parallel()
			if got := priceOf(t, db, tc.sku); got != tc.want {
				t.Errorf("PriceOf(%q) = %d, want %d", tc.sku, got, tc.want)
			}
		})
	}
}

func TestUnknownSKU(t *testing.T) {
	db := &DB{}
	if _, err := db.PriceOf("cake"); err == nil || err.Error() != "unknown sku cake" {
		t.Errorf("err = %v, want unknown sku cake", err)
	}
}

// priceOf fails the test on an error; t.Helper makes the failure point at the caller's line
func priceOf(t *testing.T, db *DB, sku string) int {
	t.Helper()
	got, err := db.PriceOf(sku)
	if err != nil {
		t.Fatalf("PriceOf(%q): %v", sku, err)
	}
	return got
}
```

Reference: package `testing` · package `cmd/go` (go test, Testing flags) · Internal: `tool-vet-fmt-lint`, `conc-shared-state-and-races`, `laravel-go-testing`
