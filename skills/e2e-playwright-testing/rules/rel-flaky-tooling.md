---
title: Find and Block Flaky Tests with Built-in Tooling
impact: MEDIUM
impactDescription: "flaky tests are caught before merge instead of hidden by retries"
tags: reliability, flaky-tests, retries, repeat-each, last-failed, ci
---

## Find and Block Flaky Tests with Built-in Tooling

**Impact: MEDIUM (flaky tests are caught before merge instead of hidden by retries)**

Retries keep CI green, but a test that only passes on retry is reported as "flaky" and still counts as passed. Use Playwright's own tools to find and stop flakiness: `--repeat-each` to stress a new or changed test, `--last-failed` and `--only-changed` for fast local loops, and `failOnFlakyTests` (1.52+) so a flaky result fails the CI run instead of slipping through.

## Incorrect

```javascript
// playwright.config.js
// Bad: high retries everywhere and nothing fails on flakiness
export default defineConfig({
    retries: 5,
});
```

```bash
# Bad: re-running the whole suite until it goes green
npx playwright test || npx playwright test || npx playwright test
```

**Problems:**
- A test that fails 4 times and passes on the 5th is reported as passed (flaky)
- Retries locally hide flakiness while you are still writing the test
- Re-running the full suite to chase one failure wastes minutes per loop
- Nobody notices a test getting flakier until it blocks a release

## Correct

```javascript
// playwright.config.js
import { defineConfig } from '@playwright/test';

export default defineConfig({
    // Retry only in CI, so flakiness shows up locally while writing the test
    retries: process.env.CI ? 2 : 0,
    // A test that needed a retry fails the run instead of passing as "flaky"
    failOnFlakyTests: !!process.env.CI,
    use: {
        trace: 'on-first-retry',
    },
});
```

```bash
# Stress a new or changed test before pushing: run it 20 times
npx playwright test tests/orders/checkout.spec.js --repeat-each=20

# Re-run only the tests that failed in the previous run
npx playwright test --last-failed

# Run only test files changed since the last commit (or since a branch)
npx playwright test --only-changed
npx playwright test --only-changed=origin/main
```

**Benefits:**
- `--repeat-each` shows a 1-in-10 failure before it reaches CI
- `failOnFlakyTests` turns "1 flaky" from a warning into a failed job
- `trace: 'on-first-retry'` records a trace exactly when a test first fails in CI
- `--last-failed` and `--only-changed` cut the local loop to the tests you are working on

Guidelines:
- Fix the cause (missing web-first assertion, shared data, race on navigation) rather than raising `retries`
- `--only-changed` uses Git; it runs every uncommitted test file by default
- Combine with `--workers=1` when a test only fails under parallel load, to check for shared state

Reference: [Playwright Docs — Retries](https://playwright.dev/docs/test-retries) · [Command line](https://playwright.dev/docs/test-cli) · [TestConfig.failOnFlakyTests](https://playwright.dev/docs/api/class-testconfig)
