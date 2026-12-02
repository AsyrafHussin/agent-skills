---
title: Group, Sort and Deduplicate Without Laravel's Helpers
impact: MEDIUM
impactDescription: Avoids dedup that only removes neighbours, sorts that do not compile on floats, and groups in an unexpected order
tags: rust, php, laravel, collections, group-by, sort, unique, dedup
---

## Group, Sort and Deduplicate Without Laravel's Helpers

**Impact: MEDIUM (Avoids dedup that only removes neighbours, sorts that do not compile on floats, and groups in an unexpected order)**

## In PHP

```php
collect($orders)->groupBy('status');          // groups in first-seen order: ['paid' => [...], 'open' => [...]]
collect($users)->sortBy('age')->values();     // a sorted copy
collect([1, 1, 2, 1])->unique()->values();    // [1, 2]
collect(['01', '1'])->unique()->values();     // ['01']: loose comparison; uniqueStrict() keeps both
collect($prices)->max();                       // works on floats
```

## What Changes

- **No `group_by` on iterators**: build a map with the entry API. Laravel keeps groups in first-seen order; a `BTreeMap` sorts them by key (like `groupBy(..)->sortKeys()`), and a `HashMap`'s order is unspecified. For first-seen order, collect the keys in a `Vec` as you go, or use the `indexmap` crate. `slice::chunk_by` exists, but it only groups **neighbouring** equal items
- **Derived `Ord` on an enum sorts by discriminant, which is declaration order unless you set values**, not by name: a `BTreeMap<Status, _>` with `Paid, Open` declared in that order lists `Paid` first, while `sortKeys()` on the strings gives `open, paid`. Key by the string (`status.as_str()`) when the PHP code sorted names. The `BTreeMap<&str, _>` below matches `sortKeys()` for names such as `paid` and `open`. Numeric-looking keys differ: PHP turns the key `"2"` into the integer `2` but keeps `"010"` a string, so on Laravel 13 statuses `"010"`, `"2"`, `"10"` sort as `2, "010", 10`, while string keys sort byte by byte (`"010"`, `"10"`, `"2"`) and parsing them all as integers merges `"010"` with `"10"`. Port such keys with a key type and comparison written for them
- **Sorting is in place**: `v.sort_by_key(|u| u.age)` sorts the `Vec` itself and returns `()`; it is stable. Descending: `sort_by_key(|u| std::cmp::Reverse(u.age))`. Several keys: `sort_by(|a, b| a.x.cmp(&b.x).then_with(|| a.y.cmp(&b.y)))`
- **Floats do not sort with `sort()`**: `f64` has no total order (`the trait bound f64: Ord is not satisfied`); use `sort_by(|a, b| a.total_cmp(b))`, and `max_by(|a, b| a.total_cmp(b))` for the maximum
- **`dedup()` is not `unique()`**: it removes only **consecutive** duplicates: `[1, 1, 2, 1]` becomes `[1, 2, 1]`. Sort first, or keep the first of each with a `HashSet`
- **Rust equality is strict**: a `HashSet` matches `uniqueStrict()`. Laravel's `unique()` compares loosely, so `'01'` and `'1'` count as one; normalise the values first if the PHP code relied on that
- **Ties**: `max_by_key` returns the last of equal maxima; `min_by_key` returns the first

## Incorrect

```rust
// ❌ PHP's unique() ported as dedup(): only neighbours are removed
pub fn unique_tags(mut tags: Vec<String>) -> Vec<String> {
    tags.dedup();
    tags
}
```

`["php", "rust", "php"]` stays `["php", "rust", "php"]`.

## Correct

```rust
use std::collections::{BTreeMap, HashSet};

// ✅ Keep the first of each, in the original order (like uniqueStrict()->values())
pub fn unique_tags(tags: Vec<String>) -> Vec<String> {
    let mut seen = HashSet::new();
    tags.into_iter().filter(|t| seen.insert(t.clone())).collect()
}

pub struct Order {
    pub status: String,
    pub cents: i64,
}

// ✅ groupBy('status')->sortKeys() for named statuses (paid, open): groups sorted by key
pub fn by_status(orders: &[Order]) -> BTreeMap<&str, Vec<&Order>> {
    let mut groups: BTreeMap<&str, Vec<&Order>> = BTreeMap::new();
    for order in orders {
        groups.entry(order.status.as_str()).or_default().push(order);
    }
    groups
}
```

## Why

- **Results you can predict**: the order and the equality rule are chosen in the code, not left to `dedup` or a `HashMap`
- **Explicit cost**: an in-place sort and one map build, instead of hidden copies

Reference: std `slice::sort_by_key`, `slice::dedup`, `slice::chunk_by`, `f64::total_cmp`, `BTreeMap::entry` · Laravel 13 docs: Collections · Internal: `coll-collection-to-iterators`, `types-arrays-to-structs-and-maps`
