---
title: Replace null, ?? and ?-> With Option
impact: CRITICAL
impactDescription: Removes the null errors PHP finds at runtime, and avoids unwrap and eager defaults in their place
tags: rust, php, laravel, option, null, nullsafe, null-coalescing
---

## Replace null, ?? and ?-> With Option

**Impact: CRITICAL (Removes the null errors PHP finds at runtime, and avoids unwrap and eager defaults in their place)**

## In PHP

```php
function nickname(?User $user): string
{
    return $user?->nickname ?? 'guest';   // nullsafe, then null coalescing
}

$user = null;
$user->name();   // Error: Call to a member function name() on null
```

`?T` means "`T` or `null`", `??` "evaluates to expr2 if expr1 is null", and `?->` returns null instead of throwing.

## What Changes

- **No null**: "Rust doesn't have the null feature that many other languages have." A value that may be absent is `Option<T>`: `Some(value)` or `None`, and "you have to convert an `Option<T>` to a `T` before you can perform `T` operations with it"
- **The PHP operators**:

| PHP | Rust |
|---|---|
| `?User $user` | `user: Option<User>` (or `Option<&User>`) |
| `$a ?? 'guest'` | `a.unwrap_or("guest")`; computed default: `unwrap_or_else(\|\| ..)`; type's default: `unwrap_or_default()` |
| `$user?->name`, `$user?->nickname` | `user.map(\|u\| u.name)` for a field that is always set (`name: String`), `user.and_then(\|u\| u.nickname)` when the field is itself optional (`nickname: Option<String>`; for an owned `Option<User>`; with `Option<&User>`, borrow: `user.and_then(\|u\| u.nickname.as_deref())`) |
| `if ($x !== null) { .. }` | `if let Some(x) = x { .. }` |
| early `return` on null | `let Some(x) = x else { return .. };`, or `x?` in a function that returns `Option` |
| `$x ?? throw new ..` | `x.ok_or(MyError::Missing)?` in a function that returns `Result` |

- **Defaults are evaluated eagerly**: "Arguments passed to `unwrap_or` are eagerly evaluated". `unwrap_or(load_default())` always calls `load_default()`; use `unwrap_or_else`
- **`unwrap()` is not `??`**: it panics on `None`, the Rust version of the "on null" error
- **Two states, not three**: with serde, an omitted JSON field and an explicit `null` both become `None`. A PATCH that must tell "leave it" from "clear it" needs a third state (Laravel for Rust's `Sometimes<Option<T>>`; see `laravel-php-to-rust`, rule `data-writes`)

## Incorrect

```rust
pub struct User {
    pub nickname: Option<String>,
}

fn default_nickname() -> String {
    "guest".to_owned()
}

// ❌ PHP's $user->nickname, as unwrap: panics on a guest; and the default is always built
pub fn nickname(user: Option<&User>) -> String {
    let user = user.unwrap();

    user.nickname.clone().unwrap_or(default_nickname())
}
```

## Correct

```rust
pub struct User {
    pub nickname: Option<String>,
}

fn default_nickname() -> String {
    "guest".to_owned()
}

// ✅ $user?->nickname ?? 'guest'
pub fn nickname(user: Option<&User>) -> String {
    user.and_then(|u| u.nickname.clone()).unwrap_or_else(default_nickname)
}
```

## Why

- **Absence is in the type**: a function that takes `&User` can never receive a missing user; one that takes `Option<&User>` must handle it
- **The same shape as PHP's operators**, without the runtime error when one is forgotten

Reference: The Rust Programming Language, chapters 6.1 (Option), 6.3 (if let, let else) · std `Option` · PHP manual: Type declarations, Comparison operators (`??`), Nullsafe operator · Internal: `err-exceptions-to-result`, `err-panic-unwrap-expect`
