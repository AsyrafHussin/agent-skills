---
title: Keep panic for Bugs, and recover Only in the Goroutine That Panics
impact: CRITICAL
impactDescription: Stops one failing background job from crashing the whole server process
tags: go, php, laravel, panic, recover, goroutines, throwable
---

## Keep panic for Bugs, and recover Only in the Goroutine That Panics

**Impact: CRITICAL (Stops one failing background job from crashing the whole server process)**

## In PHP

```php
<?php

function average(int $total, int $count): int
{
    return intdiv($total, $count);
}

try {
    average(10, 0);
} catch (Throwable $e) {
    $caught = $e;
}

// Engine errors are thrown like exceptions, and catch (Throwable) catches them
assert($caught instanceof DivisionByZeroError);
assert(!($caught instanceof Exception));
assert($caught->getMessage() === 'Division by zero');
```

In PHP, engine errors are thrown and `catch (Throwable)` catches them, and a crash ends only the current request.

## What Changes

- **A panic is not an exception to throw on purpose**: run-time faults (a nil map write, an index out of range, integer division by zero) panic, and `panic(v)` does the same by hand. Use them for bugs. Expected failures such as bad input or a missing record are `error` values (`err-exceptions-to-errors`)
- **An unrecovered panic ends the program, not the request**: the deferred functions run "up to any deferred by the top-level function in the executing goroutine. At that point, the program is terminated and the error condition is reported, including the value of the argument to panic." In a Go server that is every request at once
- **`recover` works only in the same goroutine**: the spec describes D, a deferred function that calls `recover`, catching "a panic occurs in a function on the same goroutine in which G is executing". A `recover` around code that starts goroutines does not see their panics. `sync.WaitGroup.Go` (Go 1.25+) says: "The function f must not panic."
- **`recover` must be called directly by the deferred function**: "The return value of recover is nil when the goroutine is not panicking or recover was not called directly by a deferred function." A helper that calls `recover` from inside a deferred closure gets `nil` and the panic carries on
- **`net/http` recovers a handler's panic, not its goroutines'**: "If ServeHTTP panics, the server (the caller of ServeHTTP) assumes that the effect of the panic was isolated to the active request." A goroutine the handler starts has no such guard
- **Recover at the top of each goroutine you start and turn the value into an `error`**, so the caller sees it and the process keeps running

| PHP | Go |
|---|---|
| `throw` for an expected failure | `return ..., err` |
| `DivisionByZeroError`, `TypeError` | A run-time panic |
| `catch (Throwable $e)` | `defer func() { if r := recover(); r != nil { ... } }()` in the same goroutine |
| A failed job ends that job | A panic in a goroutine ends the process unless that goroutine recovers |

- **`sync.WaitGroup.Go` needs Go 1.25+**: the examples use it; on older versions use `wg.Add(1)` and `go func() { defer wg.Done(); ... }()`
- **Tested with Go 1.27**: the incorrect `RunJobs` with a job that writes to a nil map, run in a child process, exited with status 2 and printed `panic: assignment to entry in nil map`; the incorrect `Safe` did not stop the panic, which reached the test's own `recover` as `assignment to entry in nil map`; the correct `RunJobs` returned `job 1 panicked: assignment to entry in nil map` and `nil` when no job panicked; `Average(10, 0)` returned `average of zero items` and `Average(10, 4)` returned `2`; `10 / zero` panicked with `runtime error: integer divide by zero`; `recover()` outside a panic returned `nil`

## Incorrect

```go
package incorrect

import (
	"fmt"
	"sync"
)

// ❌ The recover runs in RunJobs' goroutine, but a job panics in its own goroutine:
// nothing recovers it and the whole program exits
func RunJobs(jobs []func()) (err error) {
	defer func() {
		if r := recover(); r != nil {
			err = fmt.Errorf("job panicked: %v", r)
		}
	}()
	var wg sync.WaitGroup
	for _, job := range jobs {
		wg.Go(job)
	}
	wg.Wait()
	return nil
}

func logPanic(err *error) {
	if r := recover(); r != nil {
		*err = fmt.Errorf("panicked: %v", r)
	}
}

// ❌ recover is called by logPanic, not directly by the deferred function, so it returns nil
func Safe(f func()) (err error) {
	defer func() { logPanic(&err) }()
	f()
	return nil
}
```

## Correct

```go
package correct

import (
	"errors"
	"fmt"
	"sync"
)

// ✅ Each goroutine recovers its own panic and turns it into an error (wg.Go is Go 1.25+)
func RunJobs(jobs []func()) error {
	errs := make([]error, len(jobs))
	var wg sync.WaitGroup
	for i, job := range jobs {
		wg.Go(func() {
			defer func() {
				if r := recover(); r != nil {
					errs[i] = fmt.Errorf("job %d panicked: %v", i, r)
				}
			}()
			job()
		})
	}
	wg.Wait()
	return errors.Join(errs...)
}

// ✅ An expected failure is an error value, not a panic
func Average(total, count int) (int, error) {
	if count == 0 {
		return 0, errors.New("average of zero items")
	}
	return total / count, nil
}
```

Reference: The Go Specification (Handling panics, Defer statements, Run-time panics) · package `sync` · package `net/http` · Internal: `err-exceptions-to-errors`, `conc-goroutines-wait-and-errors`
