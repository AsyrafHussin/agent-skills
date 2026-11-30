---
title: Use Automatic Eager Loading (Laravel 12.8+)
impact: CRITICAL
impactDescription: "Eliminates N+1 queries without manual with() calls"
tags: auto-eager-loading, n-plus-one, laravel-12, laravel-13
---

## Use Automatic Eager Loading (Laravel 12.8+)

**Impact: CRITICAL (Eliminates N+1 queries without manual with() calls)**

Automatic eager loading (added in Laravel 12.8, available in every Laravel 13 release) loads a relationship for the **whole collection** the first time it is accessed on any one model in it. When you touch `$post->author` inside a loop, Laravel [lazy eager loads](https://laravel.com/docs/13.x/eloquent-relationships#lazy-eager-loading) `author` for every post that was retrieved with it — one query instead of one per post. Nested relations work the same way. This removes the most common source of N+1 bugs without requiring developers to remember every `with()` call.

## Incorrect

```php
// ❌ Manually adding with() everywhere — easy to miss some
$posts = Post::with(['author', 'tags', 'comments'])->get();

// Elsewhere in the codebase, someone forgets:
$posts = Post::where('published', true)->get();
foreach ($posts as $post) {
    echo $post->author->name; // N+1 — forgot with('author')
}

// Or in a Blade template where with() can't be added:
@foreach ($posts as $post)
    {{ $post->category->name }} {{-- N+1 — no way to fix from the view --}}
@endforeach
```

**Problems:**
- Every query site must remember to include the right `with()` calls
- Blade templates and third-party packages cannot add `with()` themselves
- Missing a single eager load silently introduces N+1 problems

## Correct

```php
// ✅ Option 1: Enable globally in AppServiceProvider
class AppServiceProvider extends ServiceProvider
{
    public function boot(): void
    {
        Model::automaticallyEagerLoadRelationships();
    }
}

// Now any collection access auto-batches relationship queries:
$posts = Post::where('published', true)->get();
foreach ($posts as $post) {
    echo $post->author->name; // Auto-batched — no N+1
}

// ✅ Option 2: Enable per-collection for targeted use
$posts = Post::where('published', true)->get();
$posts->withRelationshipAutoloading();

foreach ($posts as $post) {
    echo $post->author->name;       // Auto-batched
    echo $post->category->name;     // Auto-batched
}
```

**Benefits:**
- Eliminates N+1 queries globally without modifying existing query code
- Works in Blade templates, packages, and any code that iterates collections
- Per-collection option provides fine-grained control when global activation is too broad

Explicit `with()` is still the clearest choice on hot paths where you know exactly what is needed (and for constrained eager loads); automatic eager loading is the safety net for everything else.

Reference: [Laravel 13 — Automatic Eager Loading](https://laravel.com/docs/13.x/eloquent-relationships#automatic-eager-loading)
