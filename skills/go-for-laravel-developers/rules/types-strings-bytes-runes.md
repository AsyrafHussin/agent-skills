---
title: Strings Are UTF-8 Bytes; Count and Cut Runes for Text
impact: CRITICAL
impactDescription: Prevents excerpts and limits that cut a character in half and produce invalid UTF-8
tags: go, php, laravel, strings, utf-8, bytes, runes, mb-string
---

## Strings Are UTF-8 Bytes; Count and Cut Runes for Text

**Impact: CRITICAL (Prevents excerpts and limits that cut a character in half and produce invalid UTF-8)**

## In PHP

```php
<?php
$s = 'café au lait';

assert(strlen('é') === 2 && mb_strlen('é') === 1);
assert(substr($s, 0, 4) === "caf\xC3");   // substr cuts bytes
assert(mb_substr($s, 0, 4) === 'café');
assert(strtoupper('café') === 'CAFé');    // ASCII letters only
assert(mb_strtoupper('café') === 'CAFÉ');
assert(mb_strtoupper('straße') === 'STRASSE'); // full case mapping: ß becomes SS
assert(substr('café', 0, 10) === 'café' && mb_substr('café', 0, 10) === 'café'); // past the end: clamped
```

PHP developers know to reach for `mb_` functions. Go has no `mb_` prefix, so the byte-based operations look like the only ones.

## What Changes

| PHP | Go |
|---|---|
| `strlen($s)` | `len(s)` (bytes) |
| `mb_strlen($s)` | `utf8.RuneCountInString(s)` |
| `substr($s, 0, $n)` | `s[:n]` (bytes; panics when `n` is past the end, where `substr` stops at the end) |
| `mb_substr($s, 0, $n)` | `string([]rune(s)[:n])`, after checking `n <= len(runes)` |
| `$s[$i]` (a one-byte string) | `s[i]` (a `byte`, a number) |
| `mb_strtoupper($s)` | `strings.ToUpper(s)` (simple case mapping: `ß` stays `ß`) |
| `mb_strtolower($a) === mb_strtolower($b)` | `strings.EqualFold(a, b)` |

- **A string is bytes**: "A string value is a (possibly empty) sequence of bytes." `len` counts bytes, so `len("é")` is `2`, and "s[i] is the i'th byte of a string"
- **`range` walks runes, not bytes**: it "iterates over the Unicode code points in the string starting at byte index 0". The index is a byte offset, so for `"café"` the indexes are `0, 1, 2, 3` and the last rune `é` starts at byte 3 and ends at byte 4
- **Cut text as runes**: "Converting a value of a string type to a slice of runes type yields a slice containing the individual Unicode code points of the string." Slice the `[]rune` and convert back
- **Check the length before slicing**: `s[:10]` on a 5-byte string panics with `runtime error: slice bounds out of range [:10] with length 5`. A `[]rune` is worse: "The capacity of the resulting slice is implementation-specific and may be larger than the slice length", so with `r := []rune(s)` for `s := "café"`, `r[:10]` may return `café` plus six NUL runes instead of panicking, or may panic, depending on how the compiler allocated `r`. Compare with `len`, as `Excerpt` does
- **The `strings` package is Unicode-aware**: `strings.ToUpper` "returns s with all Unicode letters mapped to their upper case", as `mb_strtoupper` does for most text, while PHP's `strtoupper` changes only ASCII letters. Go maps one rune to one rune, so `strings.ToUpper("straße")` is `STRAßE`, where PHP 8.4's `mb_strtoupper` gives `STRASSE`; `strings.EqualFold("straße", "STRASSE")` is false
- **A rune is not always a visible character**: `"cafe\u0301"` (an `e` plus a combining accent) is 5 runes in Go and 5 for `mb_strlen`. Counting what the user sees needs grapheme segmentation, which the standard library does not provide
- **Tested with Go 1.27**: the Incorrect `Excerpt("café au lait", 4)` returns `"caf\xc3..."`, and `utf8.ValidString` reports it invalid; the Correct one returns `"café..."` and leaves `"café"` alone; `len("café")` is `5`, `utf8.RuneCountInString` is `4`, `s[3]` is `0xc3`; `range` yields 4 runes with the last at index 3; `strings.ToUpper("café")` is `"CAFÉ"`; `strings.EqualFold("CAFÉ", "café")` is true; `"cafe\u0301"` is 5 runes; `s[:10]` on `"café"` panics with the message above; for `r := []rune(s)`, `r[:10]` gives `café` plus six NUL runes when `cap(r)` is at least 10 and panics otherwise, and slicing past `cap(r)` panics; `strings.ToUpper("straße")` is `STRAßE` and `EqualFold` with `STRASSE` is false. The PHP file asserts `mb_strtoupper('straße')` is `STRASSE` and that `substr` and `mb_substr` stop at the end

## Incorrect

```go
package incorrect

// ❌ PHP habit: strlen and substr, on text that is not ASCII
func Excerpt(s string, n int) string {
	if len(s) <= n {
		return s
	}
	return s[:n] + "..."
}
```

## Correct

```go
package correct

// ✅ Count and cut runes (code points), like mb_strlen and mb_substr
func Excerpt(s string, n int) string {
	runes := []rune(s)
	if len(runes) <= n {
		return s
	}
	return string(runes[:n]) + "..."
}
```

Reference: The Go Specification (String types, For statements with range clause, Conversions to and from a string type) · package `unicode/utf8` · package `strings` · Internal: `types-numbers-and-conversions`
