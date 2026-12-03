---
title: Remember the Server Never Restarts Between Requests
impact: CRITICAL
impactDescription: Prevents one user's data leaking into another user's response, and data races on package variables
tags: go, php, laravel, php-fpm, octane, globals, state, race
---

## Remember the Server Never Restarts Between Requests

**Impact: CRITICAL (Prevents one user's data leaking into another user's response, and data races on package variables)**

## In PHP

```php
<?php
// Each run of this script is a new PHP process, as each PHP-FPM request is
$request = 'static $seen = []; $seen[] = "ana"; echo count($seen);';

$first = shell_exec(escapeshellarg(PHP_BINARY) . ' -r ' . escapeshellarg($request));
$second = shell_exec(escapeshellarg(PHP_BINARY) . ' -r ' . escapeshellarg($request));

assert($first === '1' && $second === '1'); // statics and globals start over every request
```

Under PHP-FPM, each request runs a fresh copy of your script, so statics and globals start over. Laravel Octane is the exception PHP developers learn about the hard way.

## What Changes

- **A Go web server is one long-running process**: `http.Server` "accepts incoming connections on the Listener l, creating a new service goroutine for each". Every request runs in the same process, often at the same time, until the process restarts. A package-level `var` is shared by all of them
- **Package variables are not per request**: a value written by one request is still there for the next, and another request running at the same moment can overwrite it before you read it back. Pass request data as arguments, keep it in a struct made for the request, or put it in the request's `context.Context` (`conc-context-cancellation`)
- **Shared writes are data races**: "Programs that modify data being simultaneously accessed by multiple goroutines must serialize such access." State that really is shared (a cache, a counter) needs a `sync.Mutex` or `sync/atomic` (`conc-shared-state-and-races`). Run tests with `go test -race` to find the ones you missed
- **Memory is kept until the process ends**: a package-level map or slice that only grows is a memory leak, as a static array is under Octane
- **Tested with Go 1.27**: after one request with `X-User: ana`, the Incorrect package variable still holds `"ana"`; 16 concurrent requests under `go test -race` make the race detector print `WARNING: DATA RACE` and fail the test with `race detected during execution of test` (the lab allows up to 5 tries, since the detector sees only accesses that overlap); the Correct handler passes the same test under `-race` with no report in 3 runs. The PHP file runs two child PHP processes and both start with an empty static

## Incorrect

```go
package incorrect

import (
	"fmt"
	"net/http"
)

// ❌ PHP habit: a global for "the current user", as if each request got a fresh copy
var currentUser string

func Hello(w http.ResponseWriter, r *http.Request) {
	currentUser = r.Header.Get("X-User")
	writeGreeting(w)
}

func writeGreeting(w http.ResponseWriter) {
	fmt.Fprintf(w, "Hello, %s", currentUser)
}
```

## Correct

```go
package correct

import (
	"fmt"
	"net/http"
)

// ✅ Request data travels as arguments; nothing about one request lives in a package variable
func Hello(w http.ResponseWriter, r *http.Request) {
	writeGreeting(w, r.Header.Get("X-User"))
}

func writeGreeting(w http.ResponseWriter, user string) {
	fmt.Fprintf(w, "Hello, %s", user)
}
```

Reference: The Go Memory Model (Advice) · package `net/http` · package `sync` · Internal: `conc-shared-state-and-races`, `conc-context-cancellation`, `laravel-go-best-practices`
