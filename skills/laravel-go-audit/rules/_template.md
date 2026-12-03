---
title: Rule Title Here
impact: HIGH
impactDescription: What an attacker can do, or what silently breaks, when this rule is broken
tags: laravel-go, audit, tag1, tag2
---

## Rule Title Here

**Impact: HIGH (What an attacker can do, or what silently breaks, when this rule is broken)**

## Why It Matters

- **Risk**: What a user or attacker can do, with a quote from the bundled docs where it states the behaviour
- **Impact**: The consequence for the application or its users
- **How to find it**: The `route:list`, grep or `go vet` check that surfaces candidates
- **Tested on go.laravel.com v0.1.0**: what the lab's exploit test asserted against the Incorrect code, and against the Correct code

## Incorrect

```go
// ❌ The pattern to report (compiles against go.laravel.com v0.1.0)
```

## Correct

```go
// ✅ The fix (compiles against go.laravel.com v0.1.0)
```

## Why

- Why the fix closes the hole
- What it costs, if anything

Reference: `<docs>/<guide>.md` (Heading) · Internal: `related-rule`
