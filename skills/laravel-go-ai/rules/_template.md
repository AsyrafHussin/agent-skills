---
title: Rule Title Here
impact: MEDIUM
impactDescription: What goes wrong without the rule, in one line
tags: laravel-go, ai, tag
---

## Rule Title Here

**Impact: MEDIUM (What goes wrong without the rule, in one line)**

## Why It Matters

- **The practice**: One or two sentences, with a quote from the docs bundled with go.laravel.com v0.5.0
- **What goes wrong**: What the common version does: a leak, a wrong write, a paid call too many. Say "Tested on go.laravel.com v0.5.0" only when a named lab test showed it, and cite source files for the rest

## Incorrect

```go
package example

// ❌ The common version, as a complete file that compiles, and what it does
```

## Correct

```go
package example

// ✅ The version to write, as a complete file that compiles
```

## Why

- **Benefit**: Specific advantage

Reference: `<docs>/ai.md` (Section) · Internal: `related-rule`
