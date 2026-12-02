---
title: Borrow First, Clone Last
impact: CRITICAL
impactDescription: Avoids needless allocation and the borrow errors that come from taking ownership you do not need
tags: rust, php, laravel, borrowing, references, clone, str, slices
---

## Borrow First, Clone Last

**Impact: CRITICAL (Avoids needless allocation and the borrow errors that come from taking ownership you do not need)**

## In PHP

```php
function add(array &$arr): void   // by reference: the caller's array changes
{
    $arr[] = 1;
}

function count_words(string $text): int   // by value: PHP copies on write if needed
{
    return count(preg_split('/\s+/', $text, -1, PREG_SPLIT_NO_EMPTY));
}
```

## What Changes

- **Two kinds of borrow**: `&T` to read, `&mut T` to change. "At any given time, you can have either one mutable reference or any number of immutable references." PHP's `&$arr` parameter is `&mut Vec<T>`
- **Parameters that only read take a borrow**, and the most general one: `&str` not `&String`, `&[T]` not `&Vec<T>`. The book's advice: `&str` "allows us to use the same function on both `&String` values and `&str` values." Clippy's `ptr_arg` (warn by default) flags `&String` and `&Vec` parameters
- **Take ownership only to keep or consume**: a function that stores the value in a struct, sends it to another task, or returns a changed version takes `String` or `Vec<T>` by value
- **Whitespace differs**: `split_whitespace()` splits on Unicode whitespace, so `"a\u{a0}b"` (a no-break space) is two words, while PHP's `\s` without the `u` flag leaves it one by default, because it matches only space, `\t`, `\n`, `\x0B`, `\x0C` and `\r`. PHP's answer also depends on the locale: after `setlocale(LC_CTYPE, 'en_US.UTF-8')` on macOS, `\s` also matches the byte `\xA0` and cuts the no-break space in half, giving two words. The examples below take the Unicode rule; to match PHP's default count, split on those six characters
- **Clone is the last resort**: when the compiler says a value was moved, first ask whether the function needed ownership at all

## Incorrect

```rust
// ❌ Takes ownership just to read, so callers that still need the value must clone it
pub fn word_count(text: String) -> usize {
    text.split_whitespace().count()
}

pub fn shout(names: &Vec<String>) -> Vec<String> {
    names.iter().map(|n| n.to_uppercase()).collect()
}
```

## Correct

```rust
// ✅ Borrow the most general slice type
pub fn word_count(text: &str) -> usize {
    text.split_whitespace().count()
}

pub fn shout(names: &[String]) -> Vec<String> {
    names.iter().map(|n| n.to_uppercase()).collect()
}

// ✅ PHP's function add(array &$arr)
pub fn add_one(arr: &mut Vec<i32>) {
    arr.push(1);
}
```

## Why

- **Callers keep their values**: `word_count(&post.body)` works without a clone, and so does a string literal
- **The signature documents intent**: `&` reads, `&mut` changes, by value keeps

Reference: The Rust Programming Language, chapters 4.2 (References and Borrowing), 4.3 (The Slice Type) · Clippy `ptr_arg` · Internal: `own-move-not-copy`, `types-strings-bytes-chars`
