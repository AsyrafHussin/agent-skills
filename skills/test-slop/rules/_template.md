---
title: Rule Title Here
impact: CRITICAL|HIGH|MEDIUM
impactDescription: "Specific consequence, e.g. 'Runs the code but would pass with the feature broken'"
tags: tag1, tag2, tag3
---

## Rule Title Here

**Impact: LEVEL (impactDescription)**

1-2 sentences: what the pattern is and why it costs the suite.

## Incorrect

```php
// ❌ The slop
```

**Why it's slop:**
- Reason 1
- Reason 2

## Correct

```php
// ✅ What it becomes (merged, strengthened, moved or deleted)
```

**Why it's better:**
- Reason 1
- Reason 2

## Verdict

KEEP / MERGE / STRENGTHEN / DELETE, and the evidence that verdict needs (see `gate-evidence-ladder`).

## Detection

```bash
# $TEST_SLOP/scripts/scan.py flag, grep, or tool invocation
```

Reference: [Link](url) · Internal: [`related-rule`](related-rule.md)
