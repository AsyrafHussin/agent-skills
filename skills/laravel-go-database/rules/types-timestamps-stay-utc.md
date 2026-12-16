---
title: Keep Database Sessions in UTC, and Compare Times With Values From Go
impact: HIGH
impactDescription: Prevents invites that expire hours early and default timestamps that are hours off when a session runs in another time zone
tags: laravel-go, postgresql, column-types, timestamps, time-zones, utc
---

## Keep Database Sessions in UTC, and Compare Times With Values From Go

**Impact: HIGH (Prevents invites that expire hours early and default timestamps that are hours off when a session runs in another time zone)**

## Why It Matters

- **`Timestamp` columns have no time zone on PostgreSQL**: `Timestamp` is "A moment in time, which Laravel writes in UTC: `timestamp` on PostgreSQL", and "Laravel writes every `time.Time` in UTC, whatever its location, and reads times back in UTC"
- **The driver starts the app's sessions in UTC, and session settings can change that**: the source comments of the PostgreSQL driver (`db/postgres/postgres.go`) say connections default to the UTC session time zone unless the URL sets a `timezone` parameter, so that `CURRENT_TIMESTAMP` is the time Go reads back. Add `timezone=` to `DATABASE_URL` (or a `set timezone` in `Init`) and PostgreSQL converts between `timestamp` columns and `now()` in that zone: comparisons shift, and `UseCurrent()` defaults store local wall-clock times in a column that has no zone to say so
- **Compare with the app's clock, bound as a value**: `WherePast`, `WhereFuture` and `WhereGe(.., date.Now(ctx))` send the time from Go: "These conditions read Laravel's clock in UTC from the context when the query runs", which also follows `client.Travel` in tests. Raw `now()` follows neither
- **Tools connect with their own zone**: a `psql` session on a server whose `TimeZone` is not UTC compares these columns the same wrong way; run `set time zone 'UTC'` first
- **Tested on go.laravel.com v0.4.0 on PostgreSQL 18** (server `TimeZone` `Asia/Kuala_Lumpur`): the app's own sessions reported `UTC`. With `?timezone=Asia/Kuala_Lumpur` in `DATABASE_URL`, an invite that expires in 2 hours was returned by the Incorrect `Expired` (`expires_at < now()`) and not by the Correct one, and a `UseCurrent()` column read back 8 hours ahead of `date.Now`. `set timezone to 'Asia/Kuala_Lumpur'` in `Init` also changed the app's sessions from `UTC`. With the default URL both functions agreed, and after `client.Travel` 3 hours forward the Correct one returned the invite while the Incorrect one did not. In `psql` with the server's zone, `expires_at < now()` counted the invite as expired; after `set time zone 'UTC'` it did not. A `TimestampTZ("expires_at")` column was created as `timestamp with time zone`, and the same comparison with `now()` did not count an invite that expires in 2 hours as expired, in an app session with the zone in the URL or in `psql` in the server's zone

## Incorrect

```go
package invites

import (
	"context"

	"go.laravel.com/db"
)

// ❌ now() is a timestamptz; compared with the zone-less expires_at, PostgreSQL reads
// expires_at in the session's zone, hours off when that is not UTC. Blind to client.Travel
func Expired(ctx context.Context) ([]int64, error) {
	return db.Select[int64](ctx, "select id from invites where expires_at < now() order by id")
}
```

## Correct

```go
package invites

import (
	"context"

	"go.laravel.com/db"
)

// ✅ WherePast binds Laravel's clock, in UTC, as the comparison value
func Expired(ctx context.Context) ([]int64, error) {
	return db.Table("invites").WherePast("expires_at").OrderBy("id").Pluck[int64](ctx, "id")
}
```

## Why

- **Every time the app writes means UTC**. A `timestamp` column does not enforce it: other writers (a `psql` session, another service) must write UTC too. For columns other systems also write, a column with a time zone records the instant itself: since v0.4.0 the schema builder has `TimestampTZ`, `TimestampsTZ()` and `SoftDeletesTZ()`, "`timestamp with time zone` on PostgreSQL", which read back as `time.Time`
- **Times written by Go stay correct even with a zone in the URL**; it is SQL-side times (`now()`, `current_timestamp`, `UseCurrent()`) whose conversion to or from these columns shifts, so leave `timezone` out of `DATABASE_URL`
- **Show times in the user's zone in Go**, with `In(location)` (laravel-go-best-practices `run-time-and-clock`)

Reference: `<docs>/schema.md` (Column types, Column modifiers) · `<docs>/database.md` (Dates, times, and decimals, Driver options) · `<docs>/queries.md` (Dates) · `<docs>/testing.md` (Time travel) · lab tests `TestTypesTimestampsStayUTC` · Internal: `query-ranges-not-date-functions`
