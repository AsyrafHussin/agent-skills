---
title: Move the Clock and Compare With client.Now, Not the Wall Clock
impact: MEDIUM
impactDescription: Prevents time tests that pass while the app reads time.Now and ignores the test's clock
tags: laravel-go, testing, time, travel, date-now, clock
---

## Move the Clock and Compare With client.Now, Not the Wall Clock

**Impact: MEDIUM (Prevents time tests that pass while the app reads time.Now and ignores the test's clock)**

## Why It Matters

- **App code must read the app's clock**: "Always read the time with `date.Now`, not the standard library's `time.Now`, so your tests can move the clock". "In your own code, read the time with `date.Now(ctx)` rather than `time.Now()`, so tests can move it"
- **A wall-clock window cannot tell them apart**: a test that checks the time is set and later than the start of the test passes for code that stamps `time.Now()`, because both clocks agree when the test does not move them
- **Move the clock, then compare exactly**: travel to a fixed time far from now and compare with `client.Now()` ("`Now()` returns the application's current time"). "After it travels, the application's time stands still until you call `TravelBack`", so the comparison is exact; use a whole-second time for columns that store seconds
- **Tested on go.laravel.com v0.1.0**: with a handler that stamped `time.Now()`, the Incorrect test passed; the Correct test failed with the real date of the run instead of 2 January 2030

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"
	"time"

	"go.laravel.com/model"

	"app/database/factories"
	"app/models"
	"app/tests"
)

// ❌ Both clocks agree, so time.Now in the handler passes
func TestPublishingStampsTheTime(t *testing.T) {
	client := tests.New(t)
	post := client.Create(factories.Post)
	start := time.Now().Add(-time.Second)

	client.Post(fmt.Sprintf("/posts/%d/publish-now", post.ID), nil).AssertNoContent()

	got, err := model.Find[models.Post](client.Context(), post.ID)
	if err != nil {
		t.Fatal(err)
	}
	if got.PublishedAt == nil || got.PublishedAt.Before(start) {
		t.Fatalf("published_at = %v", got.PublishedAt)
	}
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"
	"time"

	"go.laravel.com/model"

	"app/database/factories"
	"app/models"
	"app/tests"
)

// ✅ The app's clock is moved, and the stamp must be exactly the app's time
func TestPublishingStampsTheAppsTime(t *testing.T) {
	client := tests.New(t)
	post := client.Create(factories.Post)
	client.TravelTo(time.Date(2030, time.January, 2, 3, 4, 5, 0, time.UTC))

	client.Post(fmt.Sprintf("/posts/%d/publish-now", post.ID), nil).AssertNoContent()

	got, err := model.Find[models.Post](client.Context(), post.ID)
	if err != nil {
		t.Fatal(err)
	}
	if got.PublishedAt == nil || !got.PublishedAt.Equal(client.Now()) {
		t.Fatalf("published_at = %v, want %v", got.PublishedAt, client.Now())
	}
}
```

## Why

- **The test fails if this request stamps the time from the wall clock**; test each place that stores a time the same way

Reference: `<docs>/time.md` (The current time, Testing) · `<docs>/testing.md` (Time travel)
