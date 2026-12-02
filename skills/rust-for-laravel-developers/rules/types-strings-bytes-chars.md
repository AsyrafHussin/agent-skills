---
title: Know String From &str, and Bytes From Characters
impact: HIGH
impactDescription: Avoids panics when slicing non-ASCII text, wrong lengths, and string concatenation that does not compile
tags: rust, php, laravel, strings, utf-8, str, format
---

## Know String From &str, and Bytes From Characters

**Impact: HIGH (Avoids panics when slicing non-ASCII text, wrong lengths, and string concatenation that does not compile)**

## In PHP

```php
$s = "héllo";
strlen($s);          // 6 (bytes)
mb_strlen($s);       // 5 (characters)
substr($s, 0, 2);    // cuts "é" in half, silently
mb_substr($s, 0, 2); // "hé"
$greeting = 'Hello, ' . $name;
```

"Internally, PHP strings are byte arrays", and the `mb_` functions count characters.

## What Changes

- **Two types**: `String` is owned and growable; `&str` is a borrowed view. Both are always UTF-8. Parameters that only read take `&str`
- **`len()` is bytes**: `"héllo".len()` is 6; `"héllo".chars().count()` is 5
- **No indexing**: "Rust strings don't support indexing." `s[0]` does not compile
- **Byte slicing can panic**: `&s[0..2]` on `"héllo"` panics with "byte index 2 is not a char boundary; it is inside 'é'". Use `s.get(0..2)` (returns `Option`) or work with `chars()`
- **Concatenation**: `"a" + "b"` does not compile (`cannot add &str to &str`). Use `format!("Hello, {name}")`, or `String + &str`, or `push_str`
- **The PHP functions**:

| PHP | Rust |
|---|---|
| `explode(',', $s)` | `s.split(',')` (lazy; keeps empty pieces) |
| `implode(', ', $a)` | `a.join(", ")` |
| `str_contains`, `str_starts_with` | `contains`, `starts_with` |
| `trim`, `rtrim($s, '/')` | `trim()`, `trim_end_matches('/')`. Not identical: PHP's default `trim` strips NUL bytes and leaves a non-breaking space; Rust's strips Unicode whitespace (including the non-breaking space) and leaves NUL |
| `strtoupper`, `mb_strtoupper` | `to_uppercase()` (Unicode-aware, like `mb_`) |
| `str_replace` | `replace` (returns a new `String`) |
| `sprintf('%05.2f', $x)` | `format!("{:05.2}", x)` |
| `mb_substr($s, 1, 3)` | `s.chars().skip(1).take(3).collect::<String>()` |

- **A `char` is a Unicode scalar value**, like a PHP `mb_` character. An emoji with a skin tone or a letter with a combining accent is several `char`s; to count what a reader sees as one character, use grapheme clusters (the `unicode-segmentation` crate)

## Incorrect

```rust
// ❌ PHP's substr($title, 0, 20): panics when byte 20 falls inside a character
pub fn excerpt(title: &str) -> &str {
    if title.len() > 20 { &title[..20] } else { title }
}
```

## Correct

```rust
// ✅ Count characters, like mb_substr
pub fn excerpt(title: &str) -> String {
    title.chars().take(20).collect()
}

pub fn greeting(name: &str) -> String {
    format!("Hello, {name}")
}
```

## Why

- **No panics on user input**: names, titles and messages are often not ASCII
- **Lengths that mean what the UI means**: validation limits are about characters, not bytes

Reference: The Rust Programming Language, chapters 4.3 (String slices), 8.2 (Storing UTF-8 Encoded Text with Strings) · std `str`, `String` · PHP manual: Strings · Internal: `own-borrow-before-clone`
