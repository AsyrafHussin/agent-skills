---
title: Use Type Parameters Instead of any and Docblock Generics
impact: HIGH
impactDescription: Moves type mistakes from run-time panics to compile errors
tags: go, php, laravel, generics, type-parameters, constraints, any, phpstan-template
---

## Use Type Parameters Instead of any and Docblock Generics

**Impact: HIGH (Moves type mistakes from run-time panics to compile errors)**

## In PHP

```php
<?php

/**
 * @template T
 * @param list<T> $items
 * @return T
 */
function maxOf(array $items): mixed
{
    return max($items);
}

assert(maxOf([3, 9, 2]) === 9);
assert(maxOf([1.5, 0.5]) === 1.5);

// The @template is only a docblock for PHPStan: PHP itself accepts a mixed list
// and compares across types without complaint
assert(maxOf(['apple', 9]) === 'apple');
```

PHP has no generics. `@template` is a comment that PHPStan reads; at run time the function takes and returns `mixed`.

## What Changes

- **`any` is PHP's `mixed`**: a `[]any` holds anything, and every use needs a type assertion (`item.(int)`) that panics when the type is wrong. The caller also gets an `any` back and must assert again
- **Type parameters are checked by the compiler**: `func Max[T cmp.Ordered](items []T) (T, bool)` works for `[]int`, `[]float64` and `[]string`, and returns a `T`. A call with `[]any{1, "a"}` does not compile: `any does not satisfy cmp.Ordered`
- **The constraint says what you can do with `T`**: "A type constraint is an interface that defines the set of permissible type arguments for the respective type parameter and controls the operations supported by values of that type parameter"
  - `any`: any type, but the function can only store, pass and return the values; use it for containers
  - `comparable`: `==` and `!=`, so `T` can be a map key
  - `cmp.Ordered`: "a constraint that permits any ordered type: any type that supports the operators < <= >= >." For floats, mind NaN: "An operator such as == or < will always report false when comparing a NaN value with any other value, NaN or not."
- **Type inference works from the arguments**: `Max([]int{3, 9, 2})` needs no `[int]`. It cannot infer a type that appears only in the result, so `Zero()` for `func Zero[T any]() T` fails with `in call to Zero, cannot infer T`; write `Zero[int]()`. An untyped `nil` gives no type either (`in call to Max, cannot infer T`): write `Max[int](nil)`
- **Go 1.27 adds generic methods**: "If the method declaration specifies type parameters (possibly in addition to type parameters declared by the receiver specification), the method name denotes a generic method". That allows a Collection-style `List[E].Map[F]`. Interface methods still cannot: "Interface methods cannot declare type parameters". Before 1.27, write `Map` as a function
- **Check the standard library first**: `slices.Max`, `slices.Contains`, `slices.SortFunc` and `maps.Keys` are already generic (`coll-collection-to-loops-and-slices`). `slices.Max` "panics if x is empty", which is why the `Max` below returns a `bool`
- **Do not make everything generic**: a function used with one type does not need a type parameter, and behaviour that differs per type is often better as an ordinary interface (`iface-implicit-small-interfaces`)

| PHP | Go |
|---|---|
| `mixed` | `any` |
| `@template T` + `@param list<T>` | `func F[T any](items []T)` |
| `@template T of int\|float\|string` | `[T cmp.Ordered]` |
| `array_count_values($items)` | `func Count[T comparable](items []T) map[T]int` |
| `Collection<T>::map()` | `List[E].Map[F]` (Go 1.27+) or a plain function |

- **Tested with Go 1.27**: the incorrect `Max([]any{3, 9, 2})` returned `9`, `Max([]any{1.5, 0.5})` panicked with `interface conversion: interface {} is float64, not int`, and `Max(nil)` panicked with `runtime error: index out of range [0] with length 0`; `go vet` passed on the incorrect package; the correct `Max` returned `9, true`, `1.5, true`, `apple, true` and `0, false` for `nil`; `Count` gave `map[go:2 php:1]`; `List[int]{1, 2, 3}.Map(strconv.Itoa)` gave `[1 2 3]` as strings; `go build` failed with `any does not satisfy cmp.Ordered`, `in call to Zero, cannot infer T` and `in call to Max, cannot infer T` for the three calls above

## Incorrect

```go
package incorrect

// ❌ PHP's mixed ported as any: the caller gets an any back, and a wrong element panics at run time
func Max(items []any) any {
	best := items[0]
	for _, item := range items[1:] {
		if item.(int) > best.(int) {
			best = item
		}
	}
	return best
}
```

## Correct

```go
package correct

import "cmp"

// ✅ A type parameter constrained by cmp.Ordered: every call is checked when it compiles
func Max[T cmp.Ordered](items []T) (T, bool) {
	var best T
	if len(items) == 0 {
		return best, false
	}
	best = items[0]
	for _, item := range items[1:] {
		best = max(best, item)
	}
	return best, true
}

// ✅ comparable allows == and use as a map key
func Count[T comparable](items []T) map[T]int {
	counts := make(map[T]int)
	for _, item := range items {
		counts[item]++
	}
	return counts
}

// ✅ Go 1.27: a method can declare its own type parameters
type List[E any] []E

func (l List[E]) Map[F any](f func(E) F) List[F] {
	out := make(List[F], 0, len(l))
	for _, item := range l {
		out = append(out, f(item))
	}
	return out
}
```

Reference: The Go Specification (Type parameter declarations, Type constraints, Type inference, Method declarations, Basic interfaces) · package `cmp` · package `slices` · Internal: `iface-implicit-small-interfaces`, `coll-collection-to-loops-and-slices`
