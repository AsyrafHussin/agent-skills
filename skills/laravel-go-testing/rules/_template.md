---
title: Rule Title Here
impact: MEDIUM
impactDescription: What goes wrong without the rule, in one line
tags: laravel-go, testing, tag
---

## Rule Title Here

**Impact: MEDIUM (What goes wrong without the rule, in one line)**

## Why It Matters

- **The practice**: One or two sentences, with a quote from the docs bundled with go.laravel.com v0.1.0
- **What goes wrong**: How the common test passes while the app is broken, fails for the wrong reason, or is flaky. Say "Tested on go.laravel.com v0.1.0" only when a test or command showed it

## Incorrect

```go
package feature_test

// ❌ The common test, as a complete file that compiles, and what it misses
```

## Correct

```go
package feature_test

// ✅ The test to write, as a complete file that compiles
```

## Why

- **Benefit**: Specific advantage

Reference: `<docs>/guide.md` (Section) · Internal: `related-rule`
