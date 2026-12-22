---
title: Port Cache, Storage and Http Facade Calls, Minding the Defaults
impact: HIGH
impactDescription: Avoids failed HTTP calls treated as success, a cache that is not shared between processes, and locks that never release
tags: laravel-rust, laravel-php, porting, cache, storage, http-client, process
---

## Port Cache, Storage and Http Facade Calls, Minding the Defaults

**Impact: HIGH (Avoids failed HTTP calls treated as success, a cache that is not shared between processes, and locks that never release)**

## In Laravel PHP

```php
$titles = Cache::remember('posts:titles', 3600, fn () => Post::pluck('title'));

Cache::tags(['posts'])->flush();

Storage::disk('public')->put('avatars/1.png', $contents);

$response = Http::withToken($token)->retry(3, 100)->post($url, $payload)->throw();
```

## What Changes

- **Cache**: `cache::remember(key, 1.hour(), async || ..)`, `cache::put(key, value, ttl)`, `cache::forget`, `cache::lock(..)`. "Every cached item requires an expiration duration." There are no tags
- **The default cache store is `memory`**: it is per process, so two servers or a web process and a worker do not share it. Rate limits, locks, reset tokens and `queue:restart` all depend on the cache; set `CACHE_STORE=database` or `redis` in production
- **Locks are not released on drop**: "Dropping a lock or panicking does not release it"; call `release`, or use `get(..)` which releases for you
- **Storage**: `storage::put`, `storage::get`, `storage::disk("s3")?`, `.url(..)`, `temporary_url(..)`. The `public` disk is served at `/storage`; there is no `storage:link`. `get` rejects files over 8 MiB; paths with `..` or a leading `/` are rejected
- **HTTP client**: `client::get(url)`, `client::post(url).json(..)`, `.token(..)`, `.retry(3, 100.milliseconds())`. "HTTP error statuses like `404` or `500` still return `Ok(response)`." PHP's `->throw()` is `.ensure_successful()`, which is stricter: it turns "any non-2xx status into `Error::Status`", so a `304` or a redirect the client did not follow is an error too, where PHP threw only on 4xx and 5xx. When those statuses are expected, check `response.status()` first and call `response.ensure_successful()?` after
- **Processes**: `process::run([..])`; "A non-zero exit code returns `Ok(result)` rather than an error", and the default timeout is 60 seconds

## Incorrect

```rust
use laravel::http::client;

// ❌ PHP habit: assume a failed call throws. A 500 from the API returns Ok here
pub async fn sync_order() -> laravel::Result<&'static str> {
    client::post("https://api.example.com/orders").json(serde_json::json!({ "id": 1 })).await?;

    Ok("synced")
}
```

Tested on laravel-rust 0.5.0: with the API faked to answer `500`, this handler returned `200 synced`; the version below returned `500`.

## Correct

```rust
use laravel::http::client;

// ✅ ensure_successful is the port of PHP's ->throw(): any non-2xx status becomes an error
pub async fn sync_order() -> laravel::Result<&'static str> {
    client::post("https://api.example.com/orders")
        .json(serde_json::json!({ "id": 1 }))
        .ensure_successful()
        .await?;

    Ok("synced")
}
```

## Why

- **Failures are visible**: the handler, job or workflow step fails, retries or reports, instead of recording success
- **Shared state is really shared**: a database or Redis cache store makes locks, limits and tokens work across processes

Reference: `<docs>/cache.md` · `<docs>/filesystem.md` · `<docs>/http-client.md` (Error handling) · `<docs>/processes.md` · Internal: `app-config-env-container`, `async-jobs-and-queues`
