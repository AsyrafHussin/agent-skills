---
title: Replace null with Zero Values, nil and the ok Idiom
impact: CRITICAL
impactDescription: Prevents nil map panics, and a field that was not sent being mistaken for an empty one
tags: go, php, laravel, null, nil, zero-value, maps, pointers, json
---

## Replace null with Zero Values, nil and the ok Idiom

**Impact: CRITICAL (Prevents nil map panics, and a field that was not sent being mistaken for an empty one)**

## In PHP

```php
<?php
$counts = null;
$counts['go'] = 1;                    // writing to null makes an array
assert($counts === ['go' => 1]);

$missing = json_decode('{}', true);
$empty = json_decode('{"bio":""}', true);
assert(!array_key_exists('bio', $missing)); // "not sent"
assert($empty['bio'] === '');               // "cleared"
assert(($missing['bio'] ?? null) === null);
```

## What Changes

- **Every variable starts at its zero value, never null**: it is set to `false`, `0` or `""` for booleans, numbers and strings, and "nil for pointers, functions, interfaces, slices, channels, and maps". A `string` can never be `nil`, so `""` must stand for both "empty" and "not set"
- **A nil map can be read, not written**: "A nil map is equivalent to an empty map except that no elements may be added." Reading a missing key gives the zero value, but "Assigning to an element of a nil map causes a run-time panic." PHP made an array for you; Go needs `make(map[K]V)` or a map literal first
- **A nil slice is fine**: `append`, `len` and `range` work on it. But `encoding/json` encodes a nil slice as `null` (`types-php-arrays-to-slices-maps-structs`)
- **Missing or zero? Use the comma-ok form**: `v, ok := m[k]` is `array_key_exists`; "The value of ok is true if the key x is present in the map, and false otherwise."
- **"Not sent" versus "empty" needs a pointer**: decoding `{}` and `{"bio":""}` into a `string` field gives the same struct. With `*string`, `nil` means the field was absent and a pointer to `""` means it was sent empty. JSON `null` also gives `nil`, so a pointer cannot tell `null` from absent
- **Make the zero value useful**: a type whose zero value works (as `TagCounter` below, or `sync.Mutex`) needs no constructor; otherwise provide a `New...` function and use it everywhere
- **Tested with Go 1.27**: the Incorrect `var c TagCounter; c.Add("go")` panics with `assignment to entry in nil map`; `{}` and `{"bio":""}` decode to equal `ProfileUpdate` values; `append` to a nil slice and reading a nil map work; the Correct `TagCounter` counts `go` twice with `ok` true and returns `0, false` for `php`; the Correct `ProfileUpdate` gives a nil `Bio` for `{}` and `{"bio":null}` and a pointer to `""` for `{"bio":""}`

## Incorrect

```go
package incorrect

// ❌ PHP habit: $this->counts[$tag]++ works on an unset array
type TagCounter struct {
	counts map[string]int
}

func (c *TagCounter) Add(tag string) {
	c.counts[tag]++
}

// ❌ PHP habit: null means "not sent"; here a missing bio and an empty bio are both ""
type ProfileUpdate struct {
	Bio string `json:"bio"`
}
```

## Correct

```go
package correct

// ✅ Make the map before writing (a nil map can be read, not written)
type TagCounter struct {
	counts map[string]int
}

func (c *TagCounter) Add(tag string) {
	if c.counts == nil {
		c.counts = map[string]int{}
	}
	c.counts[tag]++
}

// Count uses the comma-ok form, like array_key_exists
func (c *TagCounter) Count(tag string) (int, bool) {
	n, ok := c.counts[tag]
	return n, ok
}

// ✅ A pointer field: nil means "not sent", a pointer to "" means "cleared"
type ProfileUpdate struct {
	Bio *string `json:"bio"`
}
```

Reference: The Go Specification (The zero value, Map types, Index expressions) · package `encoding/json` · Internal: `err-nil-interface-is-not-nil`, `types-php-arrays-to-slices-maps-structs`
