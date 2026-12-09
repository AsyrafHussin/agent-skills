---
title: Rule Title Here
impact: MEDIUM
impactDescription: What goes wrong without the rule, in one line
tags: laravel-rust, rust, postgresql, tag
---

## Rule Title Here

**Impact: MEDIUM (What goes wrong without the rule, in one line)**

## Why It Matters

- **The practice**: One or two sentences, with a quote from the docs bundled with laravel-rust 0.3.0
- **What goes wrong**: What the common version does on PostgreSQL: a plan node, an error, a wait, wrong data
- **Tested on laravel-rust 0.3.0 on PostgreSQL 18**: only what a test in the lab asserted, with the observed values

## Incorrect

```rust
// ❌ The common version, and what it does
```

## Correct

```rust
// ✅ The version to write
```

## Why

- **Benefit**: Specific advantage

Reference: `<docs>/database.md` (Transactions) · Internal: `related-rule`
