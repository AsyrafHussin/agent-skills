---
title: Pass context.Context First and Stop When It Is Done
impact: HIGH
impactDescription: Avoids work that keeps running after the client has gone or the deadline has passed
tags: go, php, laravel, context, cancellation, timeout, deadline, concurrency
---

## Pass context.Context First and Stop When It Is Done

**Impact: HIGH (Avoids work that keeps running after the client has gone or the deadline has passed)**

## In PHP

```php
<?php
// PHP has no context object: a time limit is passed down by hand (or max_execution_time stops the whole script)
function exportRows(array $rows, float $deadline, callable $write): int
{
    $written = 0;
    foreach ($rows as $row) {
        if (microtime(true) >= $deadline) {
            break;
        }
        $write($row);
        $written++;
    }

    return $written;
}

$out = [];
$write = function (string $row) use (&$out): void {
    $out[] = $row;
};

assert(exportRows(['a', 'b', 'c'], microtime(true) + 60, $write) === 3);
assert(exportRows(['a', 'b', 'c'], microtime(true) - 1, $write) === 0);
assert($out === ['a', 'b', 'c']);
```

In PHP, a time limit for one call is an argument you pass by hand (as above, or `Http::timeout(5)` in Laravel), and `max_execution_time` ends the whole script.

## What Changes

- **`context.Context` carries the deadline and the cancel signal**: the package "carries deadlines, cancellation signals, and other request-scoped values across API boundaries and between processes."
- **Every request already has one**: `r.Context()` in a handler. "For incoming server requests, the context is canceled when the client's connection closes, the request is canceled (with HTTP/2), or when the ServeHTTP method returns."
- **Pass it first, never store it**: "The Context should be the first parameter, typically named ctx". "Do not store Contexts inside a struct type; instead, pass a Context explicitly to each function that needs it." Database and HTTP client calls take it too (`QueryContext`, `http.NewRequestWithContext`)
- **Taking `ctx` is not enough: check it**: nothing stops your code for you. In loops, check `ctx.Err()`: "If Done is not yet closed, Err returns nil." Otherwise it is `context.Canceled` or `context.DeadlineExceeded`. While waiting, `select` on `ctx.Done()`, which "returns a channel that's closed when work done on behalf of this context should be canceled". `time.Sleep` cannot be interrupted
- **Always call `cancel`**: `ctx, cancel := context.WithTimeout(parent, 5*time.Second)` then `defer cancel()`. "Failing to call the CancelFunc leaks the child and its children until the parent is canceled." `go vet` reports a discarded cancel: `the cancel function returned by context.WithTimeout should be called, not discarded, to avoid a context leak`
- **Return the context error**: callers can then tell a timeout from a real failure with `errors.Is(err, context.DeadlineExceeded)`

| PHP | Go |
|---|---|
| `max_execution_time` for the script | `context.WithTimeout` for one call tree |
| A `$deadline` argument passed by hand | `ctx context.Context` as the first parameter |
| `Http::timeout(5)` | `http.NewRequestWithContext(ctx, ...)` |
| `sleep(1)` | `select` on a timer and `ctx.Done()` |

- **Tested with Go 1.27**: with an already canceled context, the incorrect `Export` still wrote all 3 rows, returned `nil` and took at least 600ms; the correct one wrote 0 rows and returned an error matching `context.Canceled`; with a 300ms timeout it wrote 2 rows, returned an error matching `context.DeadlineExceeded` and finished in under 600ms; without a deadline it wrote all 3; `go vet` on a file that discards the cancel function printed the message above and failed

## Incorrect

```go
package incorrect

import (
	"context"
	"time"
)

// ❌ Takes a ctx but never looks at it: after the request is canceled
// it still writes every row, and each pause ignores the deadline
func Export(ctx context.Context, rows []string, write func(row string) error) error {
	for _, row := range rows {
		if err := write(row); err != nil {
			return err
		}
		time.Sleep(200 * time.Millisecond)
	}
	return nil
}
```

## Correct

```go
package correct

import (
	"context"
	"time"
)

// ✅ Checks ctx before each row and stops waiting as soon as ctx is done
func Export(ctx context.Context, rows []string, write func(row string) error) error {
	for _, row := range rows {
		if err := ctx.Err(); err != nil {
			return err // context.Canceled or context.DeadlineExceeded
		}
		if err := write(row); err != nil {
			return err
		}
		if err := pause(ctx, 200*time.Millisecond); err != nil {
			return err
		}
	}
	return nil
}

func pause(ctx context.Context, d time.Duration) error {
	timer := time.NewTimer(d)
	defer timer.Stop()
	select {
	case <-timer.C:
		return nil
	case <-ctx.Done():
		return ctx.Err()
	}
}
```

Reference: The Go Specification (Select statements) · package `context` · package `net/http` · package `time` · Internal: `conc-goroutines-wait-and-errors`, `err-wrapping-is-and-as`, `laravel-go-best-practices`
