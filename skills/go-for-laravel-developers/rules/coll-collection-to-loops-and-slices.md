---
title: Replace Collection Chains With Loops and the slices and maps Packages
impact: HIGH
impactDescription: Avoids in-place helpers that change the caller's data, and helper libraries that hide simple loops
tags: go, php, laravel, collections, filter, map, slices, maps, iterators
---

## Replace Collection Chains With Loops and the slices and maps Packages

**Impact: HIGH (Avoids in-place helpers that change the caller's data, and helper libraries that hide simple loops)**

## In PHP

```php
<?php

$orders = [
    ['id' => 1, 'status' => 'paid', 'cents' => 500],
    ['id' => 2, 'status' => 'open', 'cents' => 300],
    ['id' => 3, 'status' => 'paid', 'cents' => 200],
];

$paid = array_filter($orders, fn ($o) => $o['status'] === 'paid');

assert(array_keys($paid) === [0, 2]); // keys are kept, like filter() before values()
assert(count($orders) === 3);         // the input array is not changed
assert(array_sum(array_column($paid, 'cents')) === 700);
assert(array_map(fn ($o) => $o['id'], $orders) === [1, 2, 3]);
assert(in_array('open', array_column($orders, 'status'), true));
```

With `illuminate/collections` 13.45, `collect($orders)->filter(...)` also keeps the keys (`[1 => 2, 3 => 4]` for the even numbers of `[1, 2, 3, 4]`) until `->values()`, and returns a new collection without changing the original.

## What Changes

- **Go has no Collection class**: `filter`, `map`, `pluck`, `sum` and `reduce` are `for` loops over a slice. They are short, typed, and the compiler checks them; a hand-written `Filter`/`Map` helper library adds little
- **A filtered slice has no gaps**: `append` builds a new slice indexed from 0, so there is no `values()` step
- **Some `slices` functions work in place**: "DeleteFunc modifies s in place by removing any elements for which del returns true, and returns the modified slice." and "DeleteFunc zeroes the elements between the new length and the original length." Ported as `filter()`, it rearranges the caller's slice and zeroes its tail. `slices.Sort`, `slices.Compact` and `slices.Reverse` also change their argument. Clone first (`slices.Clone`) when the caller still needs the original
- **Size a mapped slice up front**: `make([]int, 0, len(orders))` for `pluck` and `map`, since the length is known
- **Search helpers**: `slices.Contains(s, v)` and `slices.Index(s, v)` compare with `==`, so they are strict like `containsStrict()`; Laravel's `contains('1')` matches the integer `1`. `slices.ContainsFunc` and `slices.IndexFunc` take a callback, like `contains(fn)` and `search(fn)`
- **`maps.Keys` returns an iterator, not a slice**: "Keys returns an iterator over keys in m. The iteration order is not specified and is not guaranteed to be the same from one call to the next." `len(maps.Keys(m))` fails with `invalid argument: keys (variable of func type iter.Seq[string]) for built-in len`. Collect it with `slices.Collect(maps.Keys(m))`, or `slices.Sorted(maps.Keys(m))` for a stable order
- **Long chains become one loop**: `where(...)->pluck(...)->sum()` is one `for` with an `if` and a `+=`, with no intermediate slices

| Laravel Collection | Go |
|---|---|
| `filter(fn)->values()` | `for` + `if` + `append` to a new slice |
| `map(fn)`, `pluck('id')` | `make([]T, 0, len(s))` + `for` + `append` |
| `sum('cents')`, `reduce(fn, 0)` | `for` + `+=` |
| `contains($v)` / `containsStrict($v)` | `slices.Contains(s, v)` (always strict) |
| `contains(fn)`, `first(fn)` | `slices.ContainsFunc`, `slices.IndexFunc` |
| `keys()` of an associative array | `slices.Sorted(maps.Keys(m))` |
| `isEmpty()` | `len(s) == 0` |

- **Tested with Go 1.27**: the incorrect `Paid` returned the two paid orders but changed the caller's slice to `[{1 paid 500} {3 paid 200} {0  0}]`; the correct `Paid` returned the same two orders and left the input unchanged, and `Paid(nil)` returned `nil`; `Total` gave `700`; `IDs` gave `[1 2 3]`; `HasOpen` and `FirstOpen` found order 2 and found nothing in the paid orders; `Statuses` gave `[draft open paid]`; `slices.Contains` found `open` and `slices.Index` returned `-1` for a missing value; `go build` on `len(maps.Keys(counts))` failed with the message above. The Laravel claims were checked with `illuminate/collections` 13.45

## Incorrect

```go
package incorrect

import "slices"

type Order struct {
	ID     int
	Status string
	Cents  int
}

// ❌ filter() ported as slices.DeleteFunc: it works in place, so the caller's
// slice is rearranged and its tail is zeroed
func Paid(orders []Order) []Order {
	return slices.DeleteFunc(orders, func(o Order) bool { return o.Status != "paid" })
}
```

## Correct

```go
package correct

import (
	"maps"
	"slices"
)

type Order struct {
	ID     int
	Status string
	Cents  int
}

// ✅ filter(): a loop that appends to a new slice; the input is not changed
func Paid(orders []Order) []Order {
	var paid []Order
	for _, o := range orders {
		if o.Status == "paid" {
			paid = append(paid, o)
		}
	}
	return paid
}

// ✅ sum('cents')
func Total(orders []Order) int {
	total := 0
	for _, o := range orders {
		total += o.Cents
	}
	return total
}

// ✅ pluck('id') / map(): size the new slice up front
func IDs(orders []Order) []int {
	ids := make([]int, 0, len(orders))
	for _, o := range orders {
		ids = append(ids, o.ID)
	}
	return ids
}

// ✅ contains() with a callback, and first() as an index
func HasOpen(orders []Order) bool {
	return slices.ContainsFunc(orders, func(o Order) bool { return o.Status == "open" })
}

func FirstOpen(orders []Order) (Order, bool) {
	i := slices.IndexFunc(orders, func(o Order) bool { return o.Status == "open" })
	if i < 0 {
		return Order{}, false
	}
	return orders[i], true
}

// ✅ keys(): maps.Keys returns an iterator; slices.Sorted collects it into a sorted slice
func Statuses(counts map[string]int) []string {
	return slices.Sorted(maps.Keys(counts))
}
```

Reference: The Go Specification (For statements with range clause, Appending to and copying slices) · package `slices` · package `maps` · package `iter` · Internal: `coll-sort-group-unique`, `val-slices-share-backing-arrays`, `types-maps-are-unordered`
