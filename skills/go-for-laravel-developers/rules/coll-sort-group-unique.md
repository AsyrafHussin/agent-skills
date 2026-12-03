---
title: Sort, Group and Deduplicate Without Laravel's Helpers
impact: HIGH
impactDescription: Avoids sorts that reorder equal rows, groups in a different order on every run, and dedup that keeps duplicates
tags: go, php, laravel, collections, sort, stable-sort, group-by, unique, compact
---

## Sort, Group and Deduplicate Without Laravel's Helpers

**Impact: HIGH (Avoids sorts that reorder equal rows, groups in a different order on every run, and dedup that keeps duplicates)**

## In PHP

```php
<?php

// 13 orders: odd ids are paid, even ids are open
$orders = [];
for ($id = 1; $id <= 13; $id++) {
    $orders[] = ['id' => $id, 'status' => $id % 2 === 0 ? 'open' : 'paid'];
}

// usort is stable (PHP 8.0+): equal statuses keep their original order
$sorted = $orders;
usort($sorted, fn ($a, $b) => strcmp($a['status'], $b['status']));
assert(array_column($sorted, 'id') === [2, 4, 6, 8, 10, 12, 1, 3, 5, 7, 9, 11, 13]);

// Grouping into an array keeps the keys in first-seen order
$groups = [];
foreach ($orders as $order) {
    $groups[$order['status']][] = $order['id'];
}
assert(array_keys($groups) === ['paid', 'open']);

// array_unique keeps the first of each, wherever the duplicates are
assert(array_values(array_unique(['php', 'go', 'php'])) === ['php', 'go']);
```

With `illuminate/collections` 13.45, `sortBy('status')` is also stable, `groupBy('status')` returns the groups in first-seen order, and `unique()` keeps the first of each value (comparing loosely, so `'01'` and `'1'` count as one; `uniqueStrict()` keeps both).

## What Changes

- **`slices.SortFunc` is not stable**: "This sort is not guaranteed to be stable." Rows with the same status can come out in any order, so a list sorted by status no longer shows each status's rows in date or id order. Use `slices.SortStableFunc`, which sorts "while keeping the original order of equal elements", or add a tie-breaker so no two rows compare equal: `cmp.Or(cmp.Compare(a.Status, b.Status), cmp.Compare(a.ID, b.ID))`. `cmp.Or` "returns the first of its arguments that is not equal to the zero value."
- **The compare function returns an `int`**: negative, zero or positive, like PHP's `<=>`. Use `cmp.Compare` or `strings.Compare`; for descending order swap the arguments, and still use `SortStableFunc` (Laravel's `sortByDesc` is stable too)
- **Sorting is in place**: `slices.SortFunc(orders, ...)` changes `orders` and returns nothing. Clone first if the caller needs the original order
- **`groupBy` becomes a `map[K][]V`, but a map has no order**: ranging over it gives the groups in a different order from run to run (`types-maps-are-unordered`). To keep Laravel's first-seen order, store the groups in a slice and use the map only to find a group's index. For groups sorted by key, sort the keys: `slices.Sorted(maps.Keys(groups))`
- **`slices.Compact` is not `unique()`**: "Compact replaces consecutive runs of equal elements with a single copy." Only neighbours are merged, so `[php go php]` stays as it is. Sort first (`slices.Sort` then `slices.Compact`) when sorted output is fine; keep the first of each with a `map[T]bool` when the original order matters
- **Go equality is strict**: a `map[string]bool` matches `uniqueStrict()`. If the PHP code relied on `'01'` matching `'1'`, convert the values first (for example with `strconv.Atoi`)

| Laravel / PHP | Go |
|---|---|
| `sortBy('status')`, `usort` (stable) | `slices.SortStableFunc` |
| `sortBy([['status', 'asc'], ['id', 'asc']])` | `slices.SortFunc` with `cmp.Or(...)` |
| `sortByDesc('status')` (stable) | `slices.SortStableFunc(s, func(a, b T) int { return cmp.Compare(b.Status, a.Status) })` |
| `groupBy('status')` | A `[]Group` plus a `map[string]int` of indexes |
| `groupBy('status')->sortKeys()` | `map[string][]T` + `slices.Sorted(maps.Keys(m))` |
| `uniqueStrict()->values()` | A loop with a `map[T]bool` of seen values |
| `unique()->sort()->values()` | `slices.Sort` + `slices.Compact` |

- **Tested with Go 1.27**: with 13 orders (odd ids paid, even ids open), the incorrect `SortByStatus` gave ids `[10 2 4 6 8 12 3 5 7 9 1 11 13]`; the incorrect `Statuses` returned both `paid,open` and `open,paid` within 100 runs; the incorrect `UniqueTags` on `[php go php]` returned `[php go php]`; the correct `SortByStatus` and `SortByStatusThenID` both gave `[2 4 6 8 10 12 1 3 5 7 9 11 13]`, and `SortByStatusDesc` gave `[1 3 5 7 9 11 13 2 4 6 8 10 12]`, the same as Laravel's `sortByDesc('status')`; `GroupByStatus` returned `paid` then `open` in all 100 runs, with paid ids `[1 3 5 7 9 11 13]`; `UniqueTags` gave `[php go]` and `SortedUniqueTags` gave `[go php]` without changing the input. The PHP and Laravel claims were checked on PHP 8.4 and `illuminate/collections` 13.45

## Incorrect

```go
package incorrect

import (
	"slices"
	"strings"
)

type Order struct {
	ID     int
	Status string
}

// ❌ sortBy() ported as SortFunc: orders with the same status can come out in any order
func SortByStatus(orders []Order) {
	slices.SortFunc(orders, func(a, b Order) int { return strings.Compare(a.Status, b.Status) })
}

// ❌ groupBy()->keys() ported as a range over a map: the order changes from run to run
func Statuses(orders []Order) []string {
	groups := make(map[string][]Order)
	for _, o := range orders {
		groups[o.Status] = append(groups[o.Status], o)
	}
	var statuses []string
	for status := range groups {
		statuses = append(statuses, status)
	}
	return statuses
}

// ❌ unique() ported as Compact: only neighbouring duplicates are removed
func UniqueTags(tags []string) []string {
	return slices.Compact(tags)
}
```

## Correct

```go
package correct

import (
	"cmp"
	"slices"
)

type Order struct {
	ID     int
	Status string
}

// ✅ SortStableFunc keeps equal elements in their original order, like sortBy()
func SortByStatus(orders []Order) {
	slices.SortStableFunc(orders, func(a, b Order) int { return cmp.Compare(a.Status, b.Status) })
}

// ✅ sortByDesc('status'): swap the arguments, and keep the sort stable
func SortByStatusDesc(orders []Order) {
	slices.SortStableFunc(orders, func(a, b Order) int { return cmp.Compare(b.Status, a.Status) })
}

// ✅ Or make the order total with a tie-breaker: status, then ID
func SortByStatusThenID(orders []Order) {
	slices.SortFunc(orders, func(a, b Order) int {
		return cmp.Or(cmp.Compare(a.Status, b.Status), cmp.Compare(a.ID, b.ID))
	})
}

type Group struct {
	Status string
	Orders []Order
}

// ✅ groupBy(): a map finds the group, a slice keeps the first-seen order
func GroupByStatus(orders []Order) []Group {
	index := make(map[string]int)
	var groups []Group
	for _, o := range orders {
		i, ok := index[o.Status]
		if !ok {
			i = len(groups)
			index[o.Status] = i
			groups = append(groups, Group{Status: o.Status})
		}
		groups[i].Orders = append(groups[i].Orders, o)
	}
	return groups
}

// ✅ unique(): keep the first of each, in the original order
func UniqueTags(tags []string) []string {
	seen := make(map[string]bool, len(tags))
	var unique []string
	for _, tag := range tags {
		if !seen[tag] {
			seen[tag] = true
			unique = append(unique, tag)
		}
	}
	return unique
}

// ✅ Or sort a copy and Compact it, when sorted output is fine
func SortedUniqueTags(tags []string) []string {
	sorted := slices.Clone(tags)
	slices.Sort(sorted)
	return slices.Compact(sorted)
}
```

Reference: The Go Specification (Map types, For statements with range clause) · package `slices` · package `cmp` · package `maps` · Internal: `coll-collection-to-loops-and-slices`, `types-maps-are-unordered`
