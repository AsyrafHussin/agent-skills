---
title: Rule Title Here
impact: HIGH
impactDescription: What goes wrong when a Laravel PHP habit is carried over
tags: laravel-rust, laravel-php, porting, tag1
---

## Rule Title Here

**Impact: HIGH (What goes wrong when a Laravel PHP habit is carried over)**

## In Laravel PHP

```php
// The Laravel 13 code being ported
```

## What Changes

- Each difference, with a quote from the bundled Laravel for Rust docs

## Incorrect

```rust
// ❌ A port that follows the PHP habit (compiles against laravel-rust 0.1.4, but is wrong)
```

## Correct

```rust
// ✅ The Laravel for Rust way (compiled against laravel-rust 0.1.4)
```

Reference: `<docs>/<guide>.md` · Internal: related rules
