---
title: Wait for Goroutines and Collect Their Errors
impact: HIGH
impactDescription: Avoids work that never finishes, errors that vanish, and one panic that stops the whole server
tags: go, php, laravel, goroutines, waitgroup, errors, concurrency
---

## Wait for Goroutines and Collect Their Errors

**Impact: HIGH (Avoids work that never finishes, errors that vanish, and one panic that stops the whole server)**

## In PHP

```php
<?php
// Plain PHP runs one statement after another: when the loop ends, every send has run
function send(string $email): void
{
    if ($email === 'bad@example.com') {
        throw new RuntimeException('mailbox full');
    }
}

$sent = 0;
$errors = [];
foreach (['a@example.com', 'bad@example.com', 'c@example.com'] as $email) {
    try {
        send($email);
        $sent++;
    } catch (RuntimeException $e) {
        $errors[] = $e->getMessage();
    }
}

assert($sent === 2);
assert($errors === ['mailbox full']);
```

In PHP a function call finishes before the next line runs, so "the loop ended" means "the work is done". Background work goes to a queue worker, not to the same request.

## What Changes

- **`go f()` does not wait**: with a `go` statement, "program execution does not wait for the invoked function to complete". The caller keeps going, and may return before the goroutine has even started
- **Return values are lost**: "If the function has any return values, they are discarded when the function completes". `go send(email)` throws away the `error` that `send` returns
- **Nothing waits at the end either**: when `main` returns, the program exits, and "It does not wait for other (non-main) goroutines to complete." The same is true of a test function: goroutines it started can still be running, or never run, when it ends
- **Wait with `sync.WaitGroup`**: `wg.Go(f)` starts `f` in a goroutine and counts it; `wg.Wait()` blocks until every counted goroutine has returned. `WaitGroup.Go` was added in Go 1.25; older code writes `wg.Add(1)`, `go func() { defer wg.Done(); ... }()`
- **Collect errors yourself**: give each goroutine its own slot in a slice (no two goroutines write the same element, so no lock is needed), then return `errors.Join(errs...)`. Join keeps the non-nil ones ("Any nil error values are discarded.") and "Join returns nil if every value in errs is nil." `errors.Is` still finds each joined error
- **A panic in a goroutine stops the whole process**: `recover` only works for "a panic occurs in a function on the same goroutine in which G is executing". A `recover` in `main` (or in middleware on another goroutine) does not catch it, so the program exits. For `WaitGroup.Go` the docs say: "The function f must not panic." With the older `defer wg.Done()` pattern a panic is worse: as the source puts it, "Calling Done will unblock Wait in the main goroutine, allowing it to race with the fatal panic", so `main` can carry on (or exit 0) while the process is crashing
- **PHP-FPM vs a Go server**: in PHP-FPM an uncaught exception ends one request. `net/http` does recover a panic in the handler itself ("It recovers the panic, logs a stack trace to the server error log"), but not in a goroutine the handler starts: that panic ends the process and every request in flight. Recover inside the goroutine, or return an error instead (see `err-panic-and-recover`)
- **Background work that must survive a restart** still belongs in a queue, not a goroutine (see `laravel-go-best-practices`)

| PHP | Go |
|---|---|
| Call, then the next line | `go f()` runs `f` alongside the caller |
| Work done when the loop ends | `wg.Go(...)` per task, then `wg.Wait()` |
| `try`/`catch` around each call | Each goroutine stores its `error`; `errors.Join` |
| Uncaught exception ends one request | Uncaught panic in a goroutine you start ends the process |

- **Tested with Go 1.27**: the incorrect `NotifyAll` returned while 0 of 3 sends had finished; the correct one returned after all 3 finished, with `err.Error() == "mailbox full"`, `errors.Is(err, errBounce)` true, and `nil` when every send succeeded; its test passed under `go test -race`; a program whose `wg.Go` goroutine panics, with a `recover` in `main`, exited with status 2, stderr starting `panic: mail server down`, and printed neither `recovered` nor `finished`

## Incorrect

```go
package incorrect

// ❌ Starts one goroutine per email and returns at once:
// nothing waits for the sends, and each error from send is thrown away
func NotifyAll(emails []string, send func(email string) error) {
	for _, email := range emails {
		go send(email)
	}
}
```

## Correct

```go
package correct

import (
	"errors"
	"sync"
)

// ✅ Waits for every send and returns all of their errors
func NotifyAll(emails []string, send func(email string) error) error {
	errs := make([]error, len(emails)) // one slot per goroutine: no two write the same element
	var wg sync.WaitGroup
	for i, email := range emails {
		wg.Go(func() {
			errs[i] = send(email)
		})
	}
	wg.Wait()
	return errors.Join(errs...) // nil when every send succeeded
}
```

Reference: The Go Specification (Go statements, Program execution, Handling panics) · package `sync` · package `errors` · package `net/http` · Internal: `conc-shared-state-and-races`, `conc-context-cancellation`, `err-panic-and-recover`, `laravel-go-best-practices`
