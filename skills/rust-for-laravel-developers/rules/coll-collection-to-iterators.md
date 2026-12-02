---
title: Turn Collection Chains Into Iterator Chains
impact: HIGH
impactDescription: Avoids iterator chains that never run, collect calls that do not compile, and keys that PHP kept but Rust drops
tags: rust, php, laravel, collections, iterators, map, filter, collect
---

## Turn Collection Chains Into Iterator Chains

**Impact: HIGH (Avoids iterator chains that never run, collect calls that do not compile, and keys that PHP kept but Rust drops)**

## In PHP

```php
$names = collect($users)
    ->filter(fn ($u) => $u->active)
    ->map(fn ($u) => mb_strtoupper($u->name))
    ->values()
    ->all();

collect([1, 2, 3, 4])->filter(fn ($n) => $n > 2)->all();   // [2 => 3, 3 => 4]: keys are kept
```

Laravel's docs: "In general, collections are immutable, meaning every Collection method returns an entirely new Collection instance" (a few, such as `push`, `put` and `transform`, change the collection itself). Each step runs eagerly. `filter`, `sortBy` and `unique` keep the original keys; `values()` resets them.

## What Changes

- **Iterators are lazy**: "iterators are lazy, meaning they have no effect until you call methods that consume the iterator." A chain ending in `.map(..)` does nothing, and the compiler warns: "iterators are lazy and do nothing unless consumed". Its suggestion, `let _ = ...`, only silences the warning: the chain still never runs. Laravel's `LazyCollection` is the closer PHP model
- **`collect()` needs a target type**: `let names: Vec<String> = ..collect();` or `.collect::<Vec<_>>()`. Without one: `error[E0283]: type annotations needed`
- **No keys to keep**: a `Vec` has positions, not keys, so `filter` simply drops items; there is no `values()` step and no JSON object surprise
- **`iter()`, `iter_mut()`, `into_iter()`**: borrow, borrow mutably, or consume the collection
- **Common methods**:

| Laravel | Rust |
|---|---|
| `map`, `filter`, `reject` | `map`, `filter`, `filter(\|x\| !..)` |
| `filter()` with no callback (drops `null`, `''`, `'0'`, `0`, `[]`) | No equivalent: Rust has no truthiness. Say which values to drop: `filter(\|s\| !s.is_empty())`, `flatten()` for `Option` items |
| `pluck('name')` | `map(\|u\| u.name.clone())` |
| `first(fn)`, `firstWhere` | `find(\|x\| ..)` (returns `Option`). `firstWhere('id', '1')` compares loosely, so it also matches `'01'`; Rust's `==` is strict, so normalise the values if the PHP code relied on that |
| `contains(fn)`, `every(fn)` | `any`, `all` |
| `sum`, `count`, `isEmpty` | `sum::<i64>()`, `count()`; `is_empty()` on the `Vec` or slice, `next().is_none()` on an iterator |
| `reduce` | `fold(init, \|acc, x\| ..)` |
| `flatMap`, `chunk(3)` | `flat_map` (for list results), `slice.chunks(3)` |
| `each` | a `for` loop (allows `break` and `?`) |
| `implode(', ')` | `collect::<Vec<_>>().join(", ")` |
| `keyBy('id')` | `map(\|u\| (u.id, u)).collect::<HashMap<_, _>>()` (last duplicate wins, as in Laravel, but Laravel keeps the first-seen key order and a `HashMap`'s order is unspecified: use the `indexmap` crate for that order, or a `BTreeMap` for sorted keys) |
| `partition` | `partition(\|x\| ..)` into two collections |

- **Collecting results**: `.map(|s| s.parse::<i64>()).collect::<Result<Vec<_>, _>>()` returns the first error; `.filter_map(|s| s.parse::<i64>().ok())` skips bad items

## Incorrect

```rust
pub struct User {
    pub name: String,
    pub active: bool,
}

// ❌ Laravel's eager each() habit: this map never runs
pub fn mark_seen(users: &[User], seen: &mut Vec<String>) {
    users.iter().map(|u| seen.push(u.name.clone()));
}
```

## Correct

```rust
pub struct User {
    pub name: String,
    pub active: bool,
}

// ✅ A consumed chain, with the target type named
pub fn active_names(users: &[User]) -> Vec<String> {
    users.iter().filter(|u| u.active).map(|u| u.name.to_uppercase()).collect()
}

// ✅ Side effects in a for loop
pub fn mark_seen(users: &[User], seen: &mut Vec<String>) {
    for user in users {
        seen.push(user.name.clone());
    }
}
```

## Why

- **Nothing runs by accident, or fails to run**: a consumed chain is explicit about when work happens
- **One pass**: lazy adapters fuse into a single loop, with no intermediate collections

Reference: The Rust Programming Language, chapter 13.2 (Processing a Series of Items with Iterators) · std `Iterator` · Laravel 13 docs: Collections · Internal: `coll-group-sort-unique`, `types-arrays-to-structs-and-maps`
