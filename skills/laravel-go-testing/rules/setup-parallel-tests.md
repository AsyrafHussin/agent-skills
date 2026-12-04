---
title: Keep Test State per Application, Not in Package Variables
impact: MEDIUM
impactDescription: Prevents tests that pass alone and fail once they run in parallel
tags: laravel-go, testing, parallel, globals, services
---

## Keep Test State per Application, Not in Package Variables

**Impact: MEDIUM (Prevents tests that pass alone and fail once they run in parallel)**

## Why It Matters

- **Applications are isolated, packages are not**: each `tests.New` "builds a new application that has its own services, clock, sessions, and configuration", and "Each test's application has its own clock, so tests running in parallel don't move each other's time". A package-level variable is shared by every test in the binary
- **So before-and-after counts break under `t.Parallel()`**: another test's job moves the same counter between the two reads, and the assertion fails at random
- **Keep counters and recorded calls on the application**: on the app's services (built per application by `services.New`), in the database, or on a fake, and read them through the test's own client
- **Tested on go.laravel.com v0.2.0**: 20 parallel subtests that asserted a package-level counter moved by exactly 1 failed in 8, 8 and 9 of 10 runs in three batches (from 1 to 10 subtests per failed run; the other runs passed), and passed when run one at a time; the same check on a counter kept on the app's services passed in parallel in every run, with and without `-race`

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"

	"app/jobs"
	"app/tests"
)

// ❌ jobs.Counted is shared by every parallel test, so another test's run lands between the reads
func TestTheJobCountsEachRun(t *testing.T) {
	for i := range 20 {
		t.Run(fmt.Sprint(i), func(t *testing.T) {
			t.Parallel()
			client := tests.New(t)
			before := jobs.Counted.Load()

			client.Attempt(jobs.CountedJob{}).AssertSucceeded()

			if got := jobs.Counted.Load() - before; got != 1 {
				t.Fatalf("counter moved by %d, want 1", got)
			}
		})
	}
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"

	"app/jobs"
	"app/services"
	"app/tests"
)

// ✅ The count lives on this test's application, so parallel tests cannot touch it
func TestTheJobCountsEachRun(t *testing.T) {
	for i := range 20 {
		t.Run(fmt.Sprint(i), func(t *testing.T) {
			t.Parallel()
			client := tests.New(t)

			client.Attempt(jobs.CountedServiceJob{}).AssertSucceeded()

			if got := services.From(client.Context()).Runs.Load(); got != 1 {
				t.Fatalf("counter is %d, want 1", got)
			}
		})
	}
}
```

`jobs.CountedServiceJob` adds to `services.From(ctx).Runs`, an `*atomic.Int64` that `services.New` creates for each application.

## Why

- **Tests stay correct when someone adds `t.Parallel()`**

Reference: `<docs>/testing.md` (Writing tests, Time travel) · `<docs>/services.md` (Shared state and concurrency) · Internal: `setup-one-client-per-test`
