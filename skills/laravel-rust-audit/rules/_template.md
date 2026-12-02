---
title: Rule Title Here
impact: HIGH
impactDescription: What goes wrong when this rule is broken
tags: laravel-rust, audit, tag1, tag2
---

## Rule Title Here

**Impact: HIGH (What goes wrong when this rule is broken)**

## Why It Matters

- **Risk**: What a user or attacker can do, or what silently breaks
- **Impact**: The consequence for the application or its users
- **How to find it**: The grep, `route:list` or clippy check that surfaces candidates

## Incorrect

```rust
// ❌ The pattern to report, compiled against laravel-rust 0.1.4
```

## Correct

```rust
// ✅ The fix, compiled against laravel-rust 0.1.4
```

## Why

- Why the fix closes the hole
- What it costs, if anything

Reference: link to the bundled Laravel for Rust guide (`<docs>/<guide>.md`) · Internal: related rules
