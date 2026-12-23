---
title: Rule Title Here
impact: MEDIUM
impactDescription: What goes wrong without the rule, in one line
tags: laravel-rust, rust, ai, tag
---

## Rule Title Here

**Impact: MEDIUM (What goes wrong without the rule, in one line)**

## Why It Matters

- **The practice**: One or two sentences, with a quote from the bundled docs for laravel-rust 0.5.0 (`docs/ai.md`)
- **What goes wrong**: What the common version does: another user's data in a tool result, a tool that runs without approval, a placeholder stored as output. Cite source as `laravel-rust-ai-0.5.0/src/ai/<file>.rs:<lines>` when the docs do not say it
- **Tested on laravel-rust 0.5.0**: only what a named lab test asserts, with the SDK's fakes (no live provider calls)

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

Reference: `<docs>/ai.md` (Section) · Internal: `related-rule`
