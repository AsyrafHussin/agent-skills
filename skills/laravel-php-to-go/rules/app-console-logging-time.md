---
title: Port now(), Log:: and Artisan Commands to date.Now, slog with ctx and Command Types
impact: HIGH
impactDescription: Prevents time checks that tests cannot move, log lines without their request or job tags, and local times read as UTC
tags: laravel-go, laravel-php, porting, time, carbon, logging, slog, console, commands
---

## Port now(), Log:: and Artisan Commands to date.Now, slog with ctx and Command Types

**Impact: HIGH (Prevents time checks that tests cannot move, log lines without their request or job tags, and local times read as UTC)**

## In Laravel PHP

```php
// app/Models/User.php
public function trialExpired(): bool
{
    return now()->greaterThan($this->created_at->addDays(30));
}

// tests/Feature/TrialTest.php
$this->travel(31)->days();
expect($user->trialExpired())->toBeTrue();

// app/Console/Commands/PrunePosts.php
protected $signature = 'posts:prune {--days=30}';

public function handle(): int
{
    Log::info('Pruning drafts', ['days' => $this->option('days')]);
    $this->info('Done.');
    return self::SUCCESS;
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `now()`, `Carbon::now()` | `date.Now(ctx)` |
| `today()` | `date.Today(ctx)`, or `date.TodayIn(ctx, loc)` |
| `config('app.timezone')` | none; the server's location, usually UTC; convert with `t.In(loc)` |
| `->format('Y-m-d')` | `t.Format(time.DateOnly)` (Go layouts, not PHP letters) |
| `addMonthNoOverflow()` | `date.AddMonths` |
| `diffForHumans()` | `date.ForHumans(ctx, t)` |
| `$this->travel(5)->days()`, `Carbon::setTestNow()` | `client.Travel(5*24*time.Hour)`, `client.TravelTo(t)`, `client.Freeze()`, `client.TravelBack()` |
| `protected $signature = 'posts:prune {--days=30}'` | `Name()` returns `"posts:prune"`; `Flags(*flag.FlagSet)` declares `--days`; arguments in `c.Args`, described by `Arguments()` |
| `handle(): int` | `Run(ctx, c) error`; `return console.Exit(3)` for a status of your own |
| `$this->info()`, `->table()`, `->ask()` | `c.Info`, `c.Table`, `c.Ask(ctx, ...)` |
| `implements Isolatable`, `--isolated` | an `Isolation(args []string) console.Isolation` method; Laravel adds `--isolated` (`Always: true` takes the lock on every run) |
| Laravel Prompts `search()` | `c.Search(ctx, label, fn)`; `laraveltest.AnswerSearch` in tests |
| `ConfirmableTrait`, `$this->confirmToProceed()` | `c.ConfirmToProceed(ctx, force)` |
| `$this->artisan('posts:prune --days=90')` | `client.Command("posts:prune --days=90")` |
| `Log::info('msg', ['order' => $id])` | `slog.InfoContext(ctx, "msg", "order", id)` |
| `Log::withContext([...])` | `log.With(ctx, key, value)` |
| `LOG_CHANNEL=stack`, `slack`, `papertrail` ... | `stderr` (default), `stdout`, `daily`; others through your own `slog.Handler` |
| `report($e)` | `r.Report(err)` in a handler, `laravel.Report(ctx, err)` elsewhere |

- **Read the time from the context**: "Always read the time with `date.Now`, not the standard library's `time.Now`, so your tests can move the clock." Carbon's `now()` follows `travel()`; `time.Now()` does not follow `client.Travel`, so a trial check written with it can't be tested and reads as never expired
- **No application timezone**: "Laravel has no application-wide timezone setting. `date.Now` returns the time in the server's location, which is usually UTC." A PHP app whose `config/app.php` sets `'timezone'` to a local zone gets local times from `now()`; in Go, calculate and store in UTC and convert for display. The scheduler is UTC too (`async-events-and-scheduling`)
- **Months stop at the month's end**: "When the new month is too short for the day, they stop at its last day, so a monthly subscription that started on January 31 renews on February 28. `AddDate` would overflow into March instead"
- **Log with the context**: "A message logged without a context (with `slog.Info`, for example) doesn't carry it, so always use the functions whose names end in `Context`." Pass `r` in a handler and the received `ctx` elsewhere, and give values as key and value pairs, not interpolated into the message
- **Commands are types listed in `commands.All`** (`port-plan`), and `make:command` adds them. There is no signature string; `Flags` uses the standard `flag` package
- **Isolation needs a shared cache**: with `--isolated`, the command takes a lock in the default cache store, and a run that finds it held prints `The [posts:prune] command is already running.` and exits `0` (or the code given as `--isolated=12`). "The `memory` store only coordinates runs within a single process"
- **No equivalent**: an app timezone, log channels other than `stderr`, `stdout` and `daily` without a handler of your own, and Symfony-style signature strings
- **Tested on go.laravel.com v0.4.0**: after `client.Travel(31 * 24 * time.Hour)` on a user created at the start, the Incorrect `Expired` returned `false` and the Correct one `true`. A command that logged one line with `slog.Info` and one with `slog.InfoContext`, run from the built app with `LOG_FORMAT=json`, so `laravel.Run` had set the app's log handler as the default logger, wrote a line with `"without context"` and no `"command"` field, and one with `"with context"` that contained `"command":"lab:log"`. A command with an `Isolation` method, run with `--isolated` while another run held the lock, printed `The [posts:prune] command is already running.` and exited 0, exited 12 with `--isolated=12`, and ran when called without the flag. The other console mapping rows rest on the docs; no lab test ran them for this rule

## Incorrect

```go
package trial

import (
	"time"

	"app/models"
)

// ❌ now() ported as time.Now(): the test clock (client.Travel) doesn't move it
func Expired(user models.User) bool {
	return time.Now().After(user.CreatedAt.AddDate(0, 0, 30))
}
```

## Correct

```go
package trial

import (
	"context"

	"go.laravel.com/date"

	"app/models"
)

// ✅ The application's clock, which client.Travel and TravelTo move in tests
func Expired(ctx context.Context, user models.User) bool {
	return date.Now(ctx).After(user.CreatedAt.AddDate(0, 0, 30))
}
```

A handler calls `trial.Expired(r, *user)`, and a job or command passes the `ctx` it received. The `ctx` argument is what lets the test's clock reach the code.

Reference: `<docs>/time.md` (The current time, Timezones, Date arithmetic, Testing) · `<docs>/logging.md` (Channels, Writing log messages, Adding context, Errors and panics) · `<docs>/console.md` (Writing commands, Arguments and options, Isolatable commands, Exit status, Writing output, Searching, Testing commands) · `<docs>/testing.md` (Time travel) · Internal: `async-events-and-scheduling`, `port-plan`, `test-pest-to-go-test`
