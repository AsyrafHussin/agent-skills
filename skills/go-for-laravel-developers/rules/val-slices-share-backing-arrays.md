---
title: Slices Share a Backing Array; PHP Arrays Do Not
impact: CRITICAL
impactDescription: Prevents sorting or appending in a function from changing the caller's data
tags: go, php, laravel, slices, append, copy, clone, aliasing
---

## Slices Share a Backing Array; PHP Arrays Do Not

**Impact: CRITICAL (Prevents sorting or appending in a function from changing the caller's data)**

## In PHP

```php
<?php
function sorted(array $scores): array
{
    sort($scores); // sorts the function's copy
    return $scores;
}

function withTag(array $tags, string $tag): array
{
    $tags[] = $tag;
    return $tags;
}

$scores = [30, 10, 20];
assert(sorted($scores) === [10, 20, 30]);
assert($scores === [30, 10, 20]); // the caller's array is unchanged

$base = ['go'];
$a = withTag($base, 'php');
$b = withTag($base, 'rust');
assert($a === ['go', 'php'] && $b === ['go', 'rust']);
```

PHP arrays are copied on assignment and when passed to a function (copy on write), so a function can sort or add to its array without touching the caller's.

## What Changes

- **A slice is a small header that points to an array**: "A slice value contains the slice length, capacity, and a reference to its underlying array." Assigning or passing a slice copies the header, not the elements: "the assignment copies the reference but does not make a copy of the referenced data (such as the underlying array of a slice)"
- **Changing an element changes it for everyone**: "changing an element of a slice will change that element in the underlying array for all slices that share the array". `slices.Sort` on a passed-in slice reorders the caller's slice
- **`append` may or may not copy**: "If the capacity of s is not large enough to fit the additional values, append allocates a new, sufficiently large underlying array". "Otherwise, append re-uses the underlying array." So two `append` calls on the same slice with spare capacity write to the same place, and the second overwrites the first
- **Always use the result of `append`**: write `s = append(s, x)`; the old `s` may still point to the old array
- **Copy when the caller's slice must not change**: `slices.Clone` "returns a copy of the slice"; `slices.Clip` "removes unused capacity from the slice", so the next `append` must allocate. `copy(dst, src)` and `append([]T(nil), s...)` also copy
- **Maps are shared the same way**: "A map or channel value is a reference to the implementation-specific data structure of the map or channel." Use `maps.Clone` for a copy
- **Tested with Go 1.27**: the Incorrect `Sorted([]int{30, 10, 20})` leaves the caller's slice as `[10 20 30]`; with `base` of length 1 and capacity 4, `a := WithTag(base, "php")` then `b := WithTag(base, "rust")` makes `a[1]` `"rust"`; with capacity 1 the two results stay separate; the Correct versions leave `[30 10 20]` and give `a[1] == "php"`

## Incorrect

```go
package incorrect

import "slices"

// ❌ PHP habit: $sorted = $scores; sort($sorted); leaves $scores alone
func Sorted(scores []int) []int {
	sorted := scores
	slices.Sort(sorted)
	return sorted
}

// ❌ PHP habit: $tags[] = $tag inside a function only changes the function's copy
func WithTag(tags []string, tag string) []string {
	return append(tags, tag)
}
```

## Correct

```go
package correct

import "slices"

// ✅ Copy first when the caller's slice must not change
func Sorted(scores []int) []int {
	sorted := slices.Clone(scores)
	slices.Sort(sorted)
	return sorted
}

// ✅ Clip removes spare capacity, so append always allocates a new array
func WithTag(tags []string, tag string) []string {
	return append(slices.Clip(tags), tag)
}
```

Reference: The Go Specification (Representation of values, Assignment statements, Appending to and copying slices) · package `slices` · package `maps` · Internal: `val-structs-copy-and-pointers`, `coll-collection-to-loops-and-slices`
