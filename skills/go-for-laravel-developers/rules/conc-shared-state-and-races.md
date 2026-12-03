---
title: Guard Shared State With a Mutex, Atomics or Channels
impact: HIGH
impactDescription: Avoids data races, corrupted counts and "concurrent map writes" crashes that stop the server
tags: go, php, laravel, mutex, atomic, race-detector, maps, concurrency
---

## Guard Shared State With a Mutex, Atomics or Channels

**Impact: HIGH (Avoids data races, corrupted counts and "concurrent map writes" crashes that stop the server)**

## In PHP

```php
<?php
// One PHP request runs on one thread: nothing else can touch $views while this loop runs
$views = [];
foreach (['/home', '/home', '/about'] as $path) {
    $views[$path] = ($views[$path] ?? 0) + 1;
}

assert($views === ['/home' => 2, '/about' => 1]);

// Counts shared by every request go to Redis or the database, e.g. Cache::increment('views:/home')
```

Under PHP-FPM each request has its own memory, so a PHP variable is never written by two requests at once. State that every request sees lives in Redis, the cache or the database.

## What Changes

- **One process, many goroutines, one memory**: a Go server keeps a value in a package variable or a struct field for its whole life, and `net/http` accepts connections "creating a new service goroutine for each". Two requests can read and write the same map or counter at the same moment (see `mind-long-running-process`)
- **That is a data race**: "A data race is defined as a write to a memory location happening concurrently with another read or write to that same location, unless all the accesses involved are atomic data accesses as provided by the sync/atomic package." The memory model's advice: "Programs that modify data being simultaneously accessed by multiple goroutines must serialize such access."
- **A racy map can crash the process**: the runtime may detect concurrent writes to a plain map and stop the program with `fatal error: concurrent map writes`. That is a fatal error, not a panic: a `recover` in the goroutine does not catch it. Without a crash, races can still give wrong values ("races on multiword data structures can lead to inconsistent values not corresponding to a single write")
- **Find races with `-race`**: `go test -race` and `go build -race` add the race detector. "Any implementation can, upon detecting a data race, report the race and halt execution of the program." Tests pass without `-race` while the race is still there; run `-race` in CI
- **The tools**:

| Need | Go |
|---|---|
| A map or struct that requests change | `sync.Mutex` ("A Mutex is a mutual exclusion lock.") held around every read and write |
| Many readers, few writers | `sync.RWMutex` |
| A counter or flag | `atomic.Int64`, `atomic.Bool` from `sync/atomic` |
| Hand work from one goroutine to another | A channel |
| State every server must see | Redis, cache or database, as in PHP |

- **Prefer passing data over sharing it**: the `sync/atomic` docs: "Except for special, low-level applications, synchronization is better done with channels or the facilities of the [sync] package." and "Share memory by communicating; don't communicate by sharing memory."
- **Do not copy a struct that holds a lock**: "A Mutex must not be copied after first use." Use pointer receivers (`func (v *Views)`); `go vet` reports a copy (see `tool-vet-fmt-lint`)
- **Tested with Go 1.27**: the incorrect `Views` counted 2 with one goroutine; with 8 goroutines recording 10000 views each, the program exited with status 2 and stderr starting `fatal error: concurrent map writes`, and the `recover` in each goroutine printed nothing; built with `-race`, two goroutines recording once exited with status 66 and `WARNING: DATA RACE`; the correct `Views` printed `80000` under `-race` with no race report, and counted `/home` 2, `/about` 1, total 3

## Incorrect

```go
package incorrect

// ❌ One plain map shared by every request goroutine, read and written without a lock
type Views struct {
	counts map[string]int
}

func NewViews() *Views {
	return &Views{counts: map[string]int{}}
}

func (v *Views) Record(path string) {
	v.counts[path]++
}

func (v *Views) Count(path string) int {
	return v.counts[path]
}
```

## Correct

```go
package correct

import (
	"sync"
	"sync/atomic"
)

// ✅ The mutex guards the map; the total is an atomic counter that needs no lock
type Views struct {
	mu     sync.Mutex
	counts map[string]int
	total  atomic.Int64
}

func NewViews() *Views {
	return &Views{counts: map[string]int{}}
}

func (v *Views) Record(path string) {
	v.mu.Lock()
	defer v.mu.Unlock()
	v.counts[path]++
	v.total.Add(1)
}

func (v *Views) Count(path string) int {
	v.mu.Lock()
	defer v.mu.Unlock()
	return v.counts[path]
}

func (v *Views) Total() int64 {
	return v.total.Load()
}
```

Reference: The Go Memory Model (Advice, Informal Overview, Implementation Restrictions for Programs Containing Data Races) · package `sync` · package `sync/atomic` · package `net/http` · Internal: `mind-long-running-process`, `conc-goroutines-wait-and-errors`, `tool-vet-fmt-lint`, `tool-tests`
