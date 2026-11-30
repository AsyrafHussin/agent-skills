---
title: Run the Suite in Parallel and Shard It in CI
impact: MEDIUM
impactDescription: "A serial run of thousands of tests wastes most of the machine; slow feedback is why agents skip running the suite"
tags: slow, parallel, sharding, ci, feedback
---

## Run the Suite in Parallel and Shard It in CI

**Impact: MEDIUM (A serial run of thousands of tests wastes most of the machine; slow feedback is why agents skip running the suite)**

A large suite run serially uses one core. Pest's `--parallel` splits it across processes (each with its own test database), and `--shard` splits it across CI machines. Tests that fail only in parallel are telling you about shared state (`dead-flaky`), not about parallelism. A fast suite also matters for agents: an agent runs the tests when they take one minute, and guesses when they take twenty.

## Incorrect

```bash
# ❌ One process for thousands of tests
vendor/bin/pest
# ❌ "Parallel is flaky", so it is turned off for everyone
```

## Correct

```bash
# ✅ Local: all cores (memory limit raised for big suites)
php -d memory_limit=4G vendor/bin/pest --parallel

# ✅ Only what changed while working, the whole suite before merging
vendor/bin/pest --dirty

# ✅ CI: time-balanced shards across 4 machines
vendor/bin/pest --parallel --update-shards        # once, writes shards.json from timings (Pest 4.x and 5; commit tests/.pest/shards.json)
vendor/bin/pest --parallel --shard=1/4            # on machine 1, and so on
```

```ts
// ✅ Vitest runs files in parallel by default; Playwright shards the same way
// npx playwright test --shard=1/4
```

**Why it's better:**
- Wall time drops roughly with the core count; shards cut CI time further
- Tests that break in parallel point to shared state worth fixing anyway

## Verdict

Not a test verdict: a suite setting. Measure the wall time before and after a campaign (`gate-one-folder-at-a-time` target).

## Detection

```bash
grep -nE "pest[^\"]*--parallel|paratest" composer.json .github/workflows/* 2>/dev/null
```

Reference: [Pest — Optimizing Tests](https://pestphp.com/docs/optimizing-tests) · Internal: [`slow-heavy-setup`](slow-heavy-setup.md), [`dead-flaky`](dead-flaky.md)
