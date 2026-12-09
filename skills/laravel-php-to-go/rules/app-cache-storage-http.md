---
title: Port Cache, Storage, Http and Process Calls Knowing What Each Stores and Runs
impact: HIGH
impactDescription: Prevents cached models that lose their hidden fields on every hit, commands that never start, and failed HTTP calls treated as success
tags: laravel-go, laravel-php, porting, cache, storage, http-client, process, facades
---

## Port Cache, Storage, Http and Process Calls Knowing What Each Stores and Runs

**Impact: HIGH (Prevents cached models that lose their hidden fields on every hit, commands that never start, and failed HTTP calls treated as success)**

## In Laravel PHP

```php
$user = Cache::remember("user:{$email}", 3600, fn () => User::where('email', $email)->first());
$ok = Hash::check($password, $user->password);

Storage::disk('s3')->put('reports/monthly.csv', $csv);

$rates = Http::retry(3, 100)->timeout(5)->get('https://api.example.com/rates')->throw()->json();

$kernel = trim(Process::run('uname -s')->throw()->output());
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `Cache::get/put/remember/forget/flush` | `cache.Get[T]`, `cache.Put`, `cache.Remember`, `cache.Forget`, `cache.Flush`, each with `ctx` first |
| `Cache::flexible` | `cache.Flexible` |
| `Cache::lock(...)` | `cache.Lock(...)` |
| `Cache::store('redis')` | `cache.Use("redis")` |
| default store `database` (Laravel 11+) | `memory` when `CACHE_STORE` is unset; the starter's `.env` sets `database` |
| `Storage::put()` / `Storage::disk('s3')->put()` | `storage.Put(ctx, ...)` / `storage.Use("s3").Put(ctx, ...)` |
| `Storage::get()` | `storage.Get` (refuses files over 8 MiB) |
| `Storage::temporaryUrl()` | `storage.TemporaryURL(ctx, path, d)` |
| `Storage::fake('public')` | `laraveltest.FakeDisk("public")` |
| `php artisan storage:link` | none needed: the `public` disk is served at `/storage` by a route named `storage.public` |
| `Http::get/post` | `httpclient.Get/Post(ctx, url)` |
| `->throw()` (4xx and 5xx) | `EnsureSuccessful()` (anything outside 2xx, 3xx included) |
| `->retry(3, 100)` | `Retry(3, 100*time.Millisecond)` |
| `->timeout(5)` | `Timeout(5*time.Second)` |
| `Http::pool` | `task.Run` |
| `Http::fake()`, `preventStrayRequests()` | `httpclienttest.New(client)`, `PreventStrayRequests()` |
| `Process::run('uname -s')` | `process.Run(ctx, "uname", "-s")`; `process.Shell` for a shell line |
| `Process::fake()` | `processtest.New(client)` |

- **The cache stores JSON**: "Values are stored as JSON, so you may store anything that `encoding/json` can encode, and read it back as any type it decodes into." A model field tagged `json:"-"` (the password hash, the remember token) and every unexported field are dropped. A cached `models.User` works on the first call (a miss, straight from the database) and has an empty `Password` on every later call (a hit). Cache small structs made for the purpose, and read secrets from the database
- **No cache tags**: the cache guide has no tags. Use key prefixes you can forget one by one, or `cache.Use` for a separate store
- **The default store differs**: `memory` "In each process's memory, for as long as the process runs. Laravel uses it when `CACHE_STORE` isn't set." Locks and `queue:restart` need a shared store (see `deploy-binary`)
- **No shell in `process.Run`**: "No shell runs in between, so the program receives each argument exactly as you wrote it." A PHP command string such as `'uname -s'` becomes one program name. Pass the program and each argument separately; use `process.Shell` only for pipes, redirects or globs, and never with user input in the line
- **A 4xx or 5xx is not an error**, as in PHP without `throw()`: "A 4xx or 5xx response isn't an error by itself." Call `EnsureSuccessful`, which is stricter than `throw()`: it "returns a [*StatusError] wrapping r if the status code is outside the 2xx range", so a `304 Not Modified` (or a redirect the client was told not to follow) is an error in Go and not in PHP. Default timeouts: "a request waits up to 30 seconds for its whole response, and up to 10 seconds to connect"
- **Facades become package functions with a context**: pass `r` in a handler and the received `ctx` elsewhere (see `app-config-env-services`)
- **Tested on go.laravel.com v0.3.0**: the Incorrect `Check` returned `true` on the cache miss and `false` on the cache hit for the right password; the Correct one returned `true` twice, and the cached profile held the user's ID and name. The Incorrect `Kernel` failed with a `*process.StartError` that matched `exec.ErrNotFound` and contained `exec: "uname -s": executable file not found in $PATH`; the Correct one returned `Darwin` on macOS (the test compares with `Darwin` or `Linux` for the OS it runs on) without an error. A faked `304` came back from `httpclient.Get` with no error, and from `httpclient.EnsureSuccessful().Get` as a `*httpclient.StatusError`. `route:list` showed `GET|HEAD|PUT  /storage/{path...}` named `storage.public`, and a file put on the `public` disk at `lab/hello.txt` was served at `/storage/lab/hello.txt`. The other storage rows and the other HTTP client rows rest on the docs; no lab test ran them for this rule

## Incorrect

```go
package login

import (
	"context"
	"time"

	"go.laravel.com/cache"
	"go.laravel.com/hash"
	"go.laravel.com/model"

	"app/models"
)

func Check(ctx context.Context, email, password string) (bool, error) {
	// ❌ Cache::remember of a whole model: the cache keeps JSON, and Password is `json:"-"`,
	// so every cache hit has an empty hash and the check fails
	user, err := cache.Remember(ctx, "user:"+email, time.Hour, func(ctx context.Context) (models.User, error) {
		return model.Query[models.User]().WhereEq("email", email).First(ctx)
	})
	if err != nil {
		return false, err
	}
	return hash.Check(password, user.Password), nil
}
```

```go
package system

import (
	"context"
	"strings"

	"go.laravel.com/process"
)

func Kernel(ctx context.Context) (string, error) {
	// ❌ Process::run('uname -s'): no shell splits the line, so "uname -s" is the program's name
	res, err := process.EnsureSuccessful().Run(ctx, "uname -s")
	if err != nil {
		return "", err
	}
	return strings.TrimSpace(res.Output), nil
}
```

## Correct

```go
package login

import (
	"context"
	"time"

	"go.laravel.com/cache"
	"go.laravel.com/hash"
	"go.laravel.com/model"

	"app/models"
)

// Profile is what the cache keeps: exported fields that survive JSON, and no secrets
type Profile struct {
	ID   int64  `json:"id"`
	Name string `json:"name"`
}

func CachedProfile(ctx context.Context, email string) (Profile, error) {
	return cache.Remember(ctx, "profile:"+email, time.Hour, func(ctx context.Context) (Profile, error) {
		user, err := model.Query[models.User]().WhereEq("email", email).First(ctx)
		return Profile{ID: user.ID, Name: user.Name}, err
	})
}

// ✅ The password hash is read from the database every time
func Check(ctx context.Context, email, password string) (bool, error) {
	user, err := model.Query[models.User]().WhereEq("email", email).First(ctx)
	if err != nil {
		return false, err
	}
	return hash.Check(password, user.Password), nil
}
```

```go
package system

import (
	"context"
	"strings"

	"go.laravel.com/process"
)

func Kernel(ctx context.Context) (string, error) {
	// ✅ The program, then each argument
	res, err := process.EnsureSuccessful().Run(ctx, "uname", "-s")
	if err != nil {
		return "", err
	}
	return strings.TrimSpace(res.Output), nil
}
```

The starter's `models.User` tags `Password` with `json:"-"`. A real login also needs throttling and the session work in `auth-login-and-guards`; this example shows only the cache.

Reference: `<docs>/cache.md` (Configuration, Retrieve and store, Storing items, Using several stores) · `<docs>/processes.md` (Running processes, Shell commands) · `<docs>/filesystem.md` (The public disk, Obtaining disk instances, Retrieving files, Temporary URLs, Testing) · `<docs>/http-client.md` (Timeouts, Retries, Error handling, Testing) · Internal: `app-config-env-services`, `auth-login-and-guards`, `deploy-binary`
