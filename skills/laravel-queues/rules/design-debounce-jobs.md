---
title: "#[DebounceFor] — Collapse Bursts of the Same Job"
impact: MEDIUM
impactDescription: "A job dispatched on every save runs once per save; a burst of 200 edits becomes 200 identical rebuilds"
tags: design, debounce, attributes, duplicates
---

## #[DebounceFor] — Collapse Bursts of the Same Job

**Impact: MEDIUM (A job dispatched on every save runs once per save; a burst of 200 edits becomes 200 identical rebuilds)**

Some jobs only need the **latest** state: rebuild a search index entry, recalculate a report total, push a product to a sales channel. When they are dispatched from a model event or a busy endpoint, a burst of changes queues the same work many times. Each run is wasted except the last.

`#[DebounceFor(seconds)]` (Laravel 13) makes the job wait that many seconds after a dispatch. If the same job (same class and `debounceId()`) is dispatched again inside the window, the earlier one is removed from the queue and only the newest runs. Add `maxWait` so a job that keeps being re-dispatched still runs eventually.

## Incorrect

```php
// ❌ One rebuild per save

class Product extends Model
{
    protected static function booted(): void
    {
        static::saved(fn (Product $product) => RebuildProductIndex::dispatch($product->id));
    }
}

// A bulk price update saves the product 200 times in a minute
// → 200 RebuildProductIndex jobs, 199 of them pointless.
```

```php
// ❌ ShouldBeUnique used for "only the latest" — it keeps the FIRST dispatch
class RebuildProductIndex implements ShouldQueue, ShouldBeUnique
{
    // Later dispatches are dropped while the first is queued, so the job may
    // run before the last change is saved and index stale data.
}
```

## Correct

```php
// ✅ Only the latest dispatch per product runs, 30s after the last change

use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Queue\Queueable;
use Illuminate\Queue\Attributes\DebounceFor;

#[DebounceFor(30, maxWait: 120)]   // run at most 120s after the first dispatch in a burst
class RebuildProductIndex implements ShouldQueue
{
    use Queueable;

    public function __construct(public int $productId) {}

    public function debounceId(): string
    {
        return (string) $this->productId;   // debounce per product, not across all products
    }

    public function handle(SearchIndex $index): void
    {
        $index->upsert(Product::findOrFail($this->productId));
    }
}
```

**Why it works:**
- Each dispatch inside the window replaces the previous one; the job runs once, with the latest data
- `debounceId()` scopes the debounce — without it, all products share one key and only one product would be rebuilt
- `maxWait` caps the delay when changes never stop

## Rules of use

- **Not with `ShouldBeUnique`.** They are mutually exclusive — dispatching a debounced job that implements `ShouldBeUnique` throws a `LogicException`.
- **Shared cache.** Debounce state lives in the cache. With several web servers or containers, all must use the same central cache store. Use `debounceVia()` to pick the store:

```php
use Illuminate\Contracts\Cache\Repository;
use Illuminate\Support\Facades\Cache;

public function debounceVia(): Repository
{
    return Cache::driver('redis');
}
```

- **Observable.** When a dispatch is superseded, Laravel fires `Illuminate\Queue\Events\JobDebounced` and removes the superseded job from the queue.
- **Choose unique vs debounce by which dispatch must win:** `ShouldBeUnique` keeps the first, `#[DebounceFor]` keeps the last.

## Detection

```bash
# Jobs dispatched from model events — candidates for debouncing
grep -rEn 'static::(saved|updated|created)\(.*::dispatch' --include='*.php' app/Models/

# Debounced jobs that also implement ShouldBeUnique (throws at dispatch)
grep -rl 'DebounceFor' --include='*.php' app/Jobs/ | xargs grep -l 'ShouldBeUnique'

# Debounced jobs without debounceId() (one key for every instance)
grep -rl 'DebounceFor' --include='*.php' app/Jobs/ | xargs grep -L 'function debounceId'
```

Reference: [Laravel 13 — Queues: Debounced Jobs](https://laravel.com/docs/13.x/queues#debounced-jobs) · [Laravel 13 — Queues: Unique Jobs](https://laravel.com/docs/13.x/queues#unique-jobs)
