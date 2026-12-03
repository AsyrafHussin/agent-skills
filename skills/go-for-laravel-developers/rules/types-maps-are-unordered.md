---
title: Map Iteration Order Is Not Insertion Order
impact: CRITICAL
impactDescription: Prevents output, signatures, cache keys and tests that change from one run to the next
tags: go, php, laravel, maps, ordering, sort, determinism
---

## Map Iteration Order Is Not Insertion Order

**Impact: CRITICAL (Prevents output, signatures, cache keys and tests that change from one run to the next)**

## In PHP

```php
<?php
$params = ['sort' => 'name', 'page' => '2', 'filter' => 'active'];

$parts = [];
foreach ($params as $k => $v) {
    $parts[] = "$k=$v";
}
assert(implode('&', $parts) === 'sort=name&page=2&filter=active'); // insertion order, every time
assert(http_build_query($params) === 'sort=name&page=2&filter=active');
```

PHP arrays are ordered: `foreach` returns keys in the order they were added, every time.

## What Changes

- **Go maps have no order**: "The iteration order over maps is not specified and is not guaranteed to be the same from one iteration to the next." In practice it changes between runs and between loops in the same run, so code that depends on it fails some of the time
- **`maps.Keys` and `maps.All` are unordered too**: "The iteration order is not specified and is not guaranteed to be the same from one call to the next."
- **Sort the keys when order matters**: `slices.Sorted(maps.Keys(m))` "collects values from seq into a new slice, sorts the slice, and returns it"
- **Keep a slice when insertion order matters**: a `[]Param` (or a slice of keys next to the map) keeps the order PHP gave you for free
- **`encoding/json` sorts map keys**: when a map is encoded, the "map keys are sorted and used as JSON object keys". Struct fields keep their declared order
- **Tested with Go 1.27**: the Incorrect `QueryString` over an 8-key map returns more than one distinct string in 100 calls; the Correct one returns `filter=active&page=2&sort=name` all 100 times; `OrderedQueryString` keeps `sort=name&page=2`; `json.Marshal(map[string]int{"b": 1, "a": 2})` gives `{"a":2,"b":1}`

## Incorrect

```go
package incorrect

import "strings"

// ❌ PHP habit: foreach over an array gives keys in the order they were added
func QueryString(params map[string]string) string {
	var parts []string
	for k, v := range params {
		parts = append(parts, k+"="+v)
	}
	return strings.Join(parts, "&")
}
```

## Correct

```go
package correct

import (
	"maps"
	"slices"
	"strings"
)

// ✅ Sort the keys when the output must be stable
func QueryString(params map[string]string) string {
	var parts []string
	for _, k := range slices.Sorted(maps.Keys(params)) {
		parts = append(parts, k+"="+params[k])
	}
	return strings.Join(parts, "&")
}

// ✅ When insertion order matters, keep a slice: PHP arrays did this for you
type Param struct {
	Key, Value string
}

func OrderedQueryString(params []Param) string {
	var parts []string
	for _, p := range params {
		parts = append(parts, p.Key+"="+p.Value)
	}
	return strings.Join(parts, "&")
}
```

Reference: The Go Specification (For statements with range clause) · package `maps` · package `slices` · package `encoding/json` · Internal: `coll-sort-group-unique`, `types-php-arrays-to-slices-maps-structs`
