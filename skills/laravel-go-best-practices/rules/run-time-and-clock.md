---
title: Read the Time with date.Now, Store UTC, Convert Only to Show It
impact: MEDIUM
impactDescription: Prevents expiry logic that time-travel tests cannot reach, and times shown in UTC or compared against values the database changed
tags: laravel-go, time, date-now, travel, utc, timezones, testing
---

## Read the Time with date.Now, Store UTC, Convert Only to Show It

**Impact: MEDIUM (Prevents expiry logic that time-travel tests cannot reach, and times shown in UTC or compared against values the database changed)**

## Why It Matters

- **Tests move Laravel's clock, not Go's**: "Always read the time with `date.Now`, not the standard library's `time.Now`, so your tests can move the clock". An `Expired()` method that calls `time.Now()` never sees `client.Travel`, so a test of the expiry cannot pass without waiting
- **Times come back in UTC**: "Laravel writes every `time.Time` in UTC, whatever its location, and reads times back in UTC". "Laravel has no application-wide timezone setting ... Keep your dates in UTC while you calculate and store them, and convert them with the time's `In` method when you show a user their local time"
- **And truncated**: "Before a query writes a `time.Time`, Laravel truncates it to the connection's precision". A time read back is not `==` the value you wrote (location and nanoseconds differ); compare with `Equal`, after truncating to the connection's precision (microseconds by default)
- **The scheduler is UTC too**: see `jobs-schedule-utc-names-and-locks`
- **Tested on go.laravel.com v0.1.0**: after `client.Travel(2 * time.Hour)`, an invitation that expires in one hour was still valid by `time.Now()` and expired by `date.Now(ctx)`; a `published_at` written as 09:30:00.123456789 in Asia/Kuala_Lumpur read back as 01:30:00.123456 UTC, not `==` the original and `Equal` to it truncated to microseconds

## Incorrect

```go
package invites

import (
	"time"
)

type Invite struct {
	ExpiresAt time.Time `json:"expires_at"`
}

// ❌ Go's clock: client.Travel cannot move it, so the expiry cannot be tested
func (i Invite) Expired() bool {
	return time.Now().After(i.ExpiresAt)
}

// ❌ A stored time is UTC, so this shows the wrong hour to everyone outside UTC
func ExpiryLabel(i Invite) string {
	return i.ExpiresAt.Format("2 Jan 15:04")
}
```

## Correct

```go
package invites

import (
	"context"
	"time"

	"go.laravel.com/date"
)

type Invite struct {
	ExpiresAt time.Time `json:"expires_at"`
}

// ✅ Laravel's clock: the same code moves with client.Travel in tests
func (i Invite) Expired(ctx context.Context) bool {
	return date.Now(ctx).After(i.ExpiresAt)
}

// ✅ Converted to the reader's location only to show it
func ExpiryLabel(i Invite, reader *time.Location) string {
	return i.ExpiresAt.In(reader).Format("2 Jan 15:04")
}
```

## Why

- **Time-dependent code is testable** with `client.Travel` and `client.TravelTo`
- **Every stored time means one instant**, and each user sees it in their own zone

Reference: `<docs>/time.md` (The current time, Timezones, Storing dates, Testing) · `<docs>/database.md` (Time precision, Dates, times, and decimals) · `<docs>/testing.md` (Time travel) · Internal: `jobs-schedule-utc-names-and-locks`
