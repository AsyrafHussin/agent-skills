---
title: Drop PHP Syntax Habits: Truthiness, Mutability, Semicolons and Default Arguments
impact: HIGH
impactDescription: Avoids the first compiler errors every PHP developer hits, and the silent changes when they are fixed the wrong way
tags: rust, php, laravel, truthiness, mutability, shadowing, expressions, default-arguments
---

## Drop PHP Syntax Habits: Truthiness, Mutability, Semicolons and Default Arguments

**Impact: HIGH (Avoids the first compiler errors every PHP developer hits, and the silent changes when they are fixed the wrong way)**

## In PHP

```php
function paginate(array $items, int $perPage = 15, int $page = 1, ?string $search = null): array
{
    $total = 0;                       // every variable can change
    $total += count($items);

    if ($items) { /* ... */ }         // truthy: non-empty array
    if ($search) { /* ... */ }        // falsy for null, '', and '0'

    return array_slice($items, ($page - 1) * $perPage, $perPage);
}

paginate($posts, page: 2);            // named argument, default for $perPage
```

## What Changes

- **No truthiness**: an `if` condition must be a `bool`. "Rust will not automatically try to convert non-Boolean types to a Boolean." Write the test: `!items.is_empty()`, `count != 0`, `name.is_some()`. Decide on purpose whether `"0"` and `""` count as missing: in PHP, `if ($input)` treats the string `"0"` as false, which is rarely what a form meant
- **Immutable by default**: `let total = 0; total += 1;` is error E0384 ("cannot assign twice to immutable variable"). Write `let mut` only for values that change
- **Shadowing is idiomatic**: `let input = input.trim();` and `let quantity: u32 = quantity.parse()?;` reuse the name, even with a new type, instead of `$quantityString` and `$quantityInt`
- **Blocks are expressions**: `if`, `match` and `{ }` produce values, and the last expression without a `;` is the return value. A stray `;` turns it into `()`: error E0308 ("mismatched types ... expected `String`, found `()`"). Early exits still use `return`
- **No default or named arguments**: every argument is passed, in order. Use `Option<T>` parameters, separate functions (`paginate`, `paginate_with`), or an options struct with `Default` and `..Default::default()`

## Incorrect

```rust
// ❌ PHP habits made to compile: mut everywhere, flags for "truthy", sentinel arguments
pub fn paginate(items: &[String], per_page: usize, page: usize) -> Vec<String> {
    let mut per_page = per_page;
    if per_page == 0 {
        per_page = 15; // 0 means "use the default", like an omitted PHP argument
    }
    let mut start = (page - 1) * per_page;
    if start > items.len() {
        start = items.len();
    }
    let end = (start + per_page).min(items.len());
    return items[start..end].to_vec();
}
```

Tested with rustc 1.100: `paginate(&posts, 0, 0)` panics in a debug build with "attempt to subtract with overflow" (`page - 1` on a `usize`), and in release it wraps and returns an empty page. The `0` that means "default" for `per_page` is a panic or an empty page for `page`.

## Correct

```rust
// ✅ An options struct with defaults; values computed by expressions; no sentinels
#[derive(Debug, Clone, Copy)]
pub struct Page {
    pub per_page: usize,
    pub number: usize,
}

impl Default for Page {
    fn default() -> Self {
        Self { per_page: 15, number: 1 }
    }
}

pub fn paginate(items: &[String], page: Page) -> &[String] {
    let start = page.number.saturating_sub(1).saturating_mul(page.per_page).min(items.len());
    let end = start.saturating_add(page.per_page).min(items.len());

    &items[start..end]
}

pub fn has_name(name: Option<&str>) -> bool {
    // Say what "present" means: here, any non-blank string, including "0"
    name.is_some_and(|n| !n.trim().is_empty())
}
```

`paginate(&posts, Page { number: 2, ..Page::default() })` is PHP's `paginate($posts, page: 2)`. Page `0` is a choice here: this version treats it as page 1, while PHP's `array_slice` reads the offset `-15` from the end (items 6 to 20 of 20). Reject `0` where the request is validated if it should be an error.

## Why

- **Conditions say what they test**: no value is silently false because it is `"0"` or empty
- **Call sites stay readable** without named arguments, and defaults live in one `Default` impl

Reference: The Rust Programming Language, chapters 3.1 (Variables and Mutability, Shadowing), 3.3 (Functions: statements and expressions), 3.5 (Control Flow: `if`) · std `Default` · PHP manual: Booleans (converting to boolean), Function arguments (default and named) · Internal: `types-null-to-option`, `trait-std-conversions`
