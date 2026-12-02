---
title: Turn PHP Arrays Into Structs, Vec and Maps, and Mind the Order
impact: CRITICAL
impactDescription: Avoids unpredictable iteration order, panics on missing keys, and untyped maps where a struct belongs
tags: rust, php, laravel, arrays, vec, hashmap, btreemap, structs
---

## Turn PHP Arrays Into Structs, Vec and Maps, and Mind the Order

**Impact: CRITICAL (Avoids unpredictable iteration order, panics on missing keys, and untyped maps where a struct belongs)**

## In PHP

```php
$user = ['id' => 1, 'name' => 'Taylor', 'roles' => ['admin']];   // a record
$ids = [3, 1, 2];                                                 // a list
$totals = ['b' => 2, 'a' => 1];                                   // a map; foreach keeps insertion order
$missing = $totals['z'] ?? 0;                                     // no error for a missing key
```

One PHP array type plays four roles: record, list, map and ordered map.

## What Changes

| PHP array used as | Rust |
|---|---|
| A record with fixed keys | A `struct` with typed fields (derive `Serialize`/`Deserialize` with serde for JSON) |
| A list `[3, 1, 2]` | `Vec<T>`, or an array `[T; N]` for a fixed size |
| A map, order irrelevant | `HashMap<K, V>`: iteration order is unspecified ("in arbitrary order"), and with the default hasher it usually differs from run to run |
| A map whose order matters | `BTreeMap<K, V>` (sorted by key), or `Vec<(K, V)>` (insertion order) |

- **Missing keys and indexes panic**: `map["z"]` panics with "no entry found for key", and `v[5]` with "index out of bounds", in release builds too. Use `map.get("z")` and `v.get(5)`, which return `Option`
- **`$a[$k] ?? 0`** is `map.get(k).copied().unwrap_or(0)`; **`$a[$k] += 5`** with a default is `*map.entry(k).or_insert(0) += 5`
- **Comparisons are strict**: `v.contains(&x)` is like `in_array($x, $a, true)`; there is no loose comparison
- **JSON objects**: a `HashMap` serializes its keys in its unspecified order; a struct serializes fields in declaration order

## Incorrect

```rust
use std::collections::HashMap;

// ❌ A PHP associative array as HashMap: unpredictable order in the report, and a panic for a missing key
pub fn report(totals: &HashMap<String, i64>) -> Vec<String> {
    let mut lines: Vec<String> = totals.iter().map(|(k, v)| format!("{k}: {v}")).collect();
    lines.push(format!("refunds: {}", totals["refunds"]));
    lines
}
```

## Correct

```rust
use std::collections::BTreeMap;

// ✅ BTreeMap for a stable order; get() for keys that may be missing
pub fn report(totals: &BTreeMap<String, i64>) -> Vec<String> {
    let mut lines: Vec<String> = totals
        .iter()
        .filter(|(k, _)| k.as_str() != "refunds")
        .map(|(k, v)| format!("{k}: {v}"))
        .collect();
    let refunds = totals.get("refunds").copied().unwrap_or(0);
    lines.push(format!("refunds: {refunds}"));
    lines
}

// ✅ A record is a struct, not a map of strings
#[derive(serde::Serialize, serde::Deserialize)]
pub struct UserRecord {
    pub id: i64,
    pub name: String,
    pub roles: Vec<String>,
}
```

## Why

- **The type says which role the data plays**, and the compiler checks every field name
- **Stable output**: reports, JSON and tests do not change from run to run

Reference: The Rust Programming Language, chapters 5 (Structs), 8.1 (Vec), 8.3 (HashMap) · std `HashMap`, `BTreeMap` · PHP manual: Arrays · Internal: `coll-collection-to-iterators`
