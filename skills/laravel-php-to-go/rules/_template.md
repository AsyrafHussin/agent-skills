---
title: Rule Title Here
impact: HIGH
impactDescription: What goes wrong when a Laravel PHP habit is carried over
tags: laravel-go, laravel-php, porting, tag1
---

## Rule Title Here

**Impact: HIGH (What goes wrong when a Laravel PHP habit is carried over)**

## In Laravel PHP

```php
// The Laravel 13 code being ported
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `concept` | `equivalent` |

- Each difference, with a quote from the bundled Laravel for Go docs
- **No equivalent**: the PHP feature that does not exist, and what replaces it
- **Tested on go.laravel.com v0.1.0**: what a test in the lab observed

## Incorrect

```go
// ❌ A port that follows the PHP habit (compiles against go.laravel.com v0.1.0, but is wrong)
```

## Correct

```go
// ✅ The Laravel for Go way (compiles against go.laravel.com v0.1.0)
```

Reference: `<docs>/<guide>.md` (Heading) · Internal: `related-rule`
