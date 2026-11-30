---
title: Use Cache::remember() Pattern
impact: HIGH
impactDescription: "One call for get-or-store removes hand-written cache bugs; flexible() or a lock is needed to stop stampedes"
tags: cache, redis, remember, flexible, locks, stampede, performance
---

## Use Cache::remember() Pattern

**Impact: HIGH (One call for get-or-store removes hand-written cache bugs; flexible() or a lock is needed to stop stampedes)**

Manually checking the cache and repopulating it in separate steps is more code and easy to get wrong (missing TTL, caching `null`, different keys for get and put). `Cache::remember()` does get-or-store in one call.

`remember()` is **not atomic and takes no lock**: it is a `get`, then — on a miss — your closure, then a `put`. When a hot key expires, every request that misses at the same moment runs the closure (a cache stampede). For expensive or high-traffic values, use `Cache::flexible()` (stale-while-revalidate) or wrap the rebuild in `Cache::lock()`.

## Incorrect

```php
// ❌ Manual get/put — race condition on cache miss
$products = Cache::get('products:featured');

if ($products === null) {
    // Multiple concurrent requests can reach here simultaneously
    $products = Product::where('featured', true)
        ->with('category')
        ->get();

    Cache::put('products:featured', $products, 3600);
}

return $products;
```

**Problems:**
- More code to maintain and more opportunities for bugs (e.g., forgetting to set TTL, mistyping the key in `put`)
- Concurrent requests during a miss all execute the expensive query (stampede) — `remember()` alone has the same problem

## Correct

```php
// ✅ Cache::remember() — get-or-store with TTL in one call (no lock; see below)
$products = Cache::remember('products:featured', 3600, function () {
    return Product::where('featured', true)
        ->with('category')
        ->get();
});

// ✅ Cache::rememberForever() — for rarely-changing reference data
$countries = Cache::rememberForever('reference:countries', function () {
    return Country::orderBy('name')->get();
});

// ✅ With dynamic keys for per-user or per-entity caching
$userStats = Cache::remember(
    "users:{$user->id}:stats",
    now()->addMinutes(15),
    function () use ($user) {
        return [
            'posts_count' => $user->posts()->count(),
            'followers_count' => $user->followers()->count(),
            'total_likes' => $user->posts()->withSum('reactions', 'count')->sum('reactions_sum_count'),
        ];
    }
);
```

**Benefits:**
- Cleaner, less error-prone code with TTL and closure in a single call
- `rememberForever()` variant for data that changes only via explicit invalidation
- `rememberWithWarmth()` returns `[$value, $warm]` when you need to know whether it was a hit

## Hot keys — stop the stampede

```php
// ✅ Stale-while-revalidate: fresh for 5 min, served stale up to 10 min while
//    ONE deferred refresh (behind a lock) rebuilds it after the response is sent
$products = Cache::flexible('products:featured', [300, 600], function () {
    return Product::where('featured', true)
        ->with('category')
        ->get();
});
```

`flexible()` only protects a key that is already cached. On a **cold** cache (first request, or after the stale window has passed) every concurrent request still runs the closure.

```php
// ✅ Cold cache or very expensive rebuild: one process rebuilds, the others wait
use Illuminate\Contracts\Cache\LockTimeoutException;

$report = Cache::get('reports:monthly');

if ($report === null) {
    try {
        $report = Cache::lock('reports:monthly:rebuild', 30)->block(10, function () {
            // Re-check: another process may have rebuilt it while we waited
            return Cache::remember('reports:monthly', 3600, fn () => MonthlyReport::build());
        });
    } catch (LockTimeoutException $e) {
        $report = MonthlyReport::build();   // or serve a fallback / 503
    }
}
```

Locks need a store that supports them (`redis`, `memcached`, `dynamodb`, `database`, `file`, or `array`), shared by all servers.

| Value | Use |
|---|---|
| Cheap query, low traffic | `remember()` |
| Hot key, slightly stale data acceptable | `flexible()` |
| Expensive rebuild, cold starts matter | `lock()->block()` + re-check inside the lock |

Reference: [Laravel 13 — Cache: Retrieve and Store](https://laravel.com/docs/13.x/cache#retrieve-store) · [Laravel 13 — Cache: Stale While Revalidate](https://laravel.com/docs/13.x/cache#swr) · [Laravel 13 — Cache: Atomic Locks](https://laravel.com/docs/13.x/cache#atomic-locks)
