---
title: Rule Title Here
impact: MEDIUM
impactDescription: What goes wrong without the rule, in one line
tags: laravel-go, postgresql, tag
---

## Rule Title Here

**Impact: MEDIUM (What goes wrong without the rule, in one line)**

## Why It Matters

- **The practice**: One or two sentences, with a quote from the docs bundled with go.laravel.com v0.2.0
- **What goes wrong**: What the common version does: a full table scan, a lock that blocks writes, a lost update. Say "Tested on go.laravel.com v0.2.0 on PostgreSQL 18" only when a test showed it, with the measured values (plan node types, rows, waits, errors)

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

Reference: `<docs>/<file>.md` (Exact heading in that file) · source `<package/file.go>` when a claim rests on code · lab tests `TestRuleName` · Internal: `related-rule`
