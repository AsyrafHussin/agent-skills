---
title: Organize Tests for Fast Feedback
impact: LOW
impactDescription: "reduces developer wait time by running only relevant tests during development"
tags: performance, organization, ci, watch-mode
---

## Organize Tests for Fast Feedback

**Impact: LOW (reduces developer wait time by running only relevant tests during development)**

Organize tests by speed tier (unit/integration/e2e). Run fast tests in watch mode during development and the full suite in CI.

## Incorrect

```typescript
// ❌ Bad: all tests in one flat directory, no way to run subsets
// tests/
//   user.test.ts          (unit — 10ms)
//   order.test.ts         (unit — 15ms)
//   checkout.test.ts      (integration — 2s, hits DB)
//   payment.test.ts       (integration — 3s, hits API)
//   full-purchase.test.ts (e2e — 15s, launches browser)
//   signup-flow.test.ts   (e2e — 12s, launches browser)

// vitest.config.ts
import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    include: ['tests/**/*.test.ts'],
    // Every file change runs ALL tests — unit, integration, and e2e
    // Developer waits 30+ seconds for feedback on a one-line change
  },
});
```

**Problems:**
- Changing a utility function triggers 30+ seconds of e2e tests
- No way to run just unit tests during development
- Watch mode becomes useless when every save triggers slow integration tests
- Developers stop running tests locally because the feedback loop is too slow

## Correct

```typescript
// ✅ Good: organized by speed tier, one config with named projects
// src/
//   services/
//     user-service.ts
//     user-service.unit.test.ts        (fast — pure logic)
//     user-service.integration.test.ts (medium — hits DB)
// e2e/
//   signup.spec.ts                     (slow — browser, run by Playwright)

// vitest.config.ts — one file, one project per tier
import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    projects: [
      {
        test: {
          name: 'unit',
          include: ['src/**/*.unit.test.ts'],
          environment: 'node',
        },
      },
      {
        test: {
          name: 'integration',
          include: ['src/**/*.integration.test.ts'],
          testTimeout: 10_000,
          hookTimeout: 15_000,
          fileParallelism: false, // the tier that shares one database
        },
      },
    ],
  },
});

// Browser end-to-end tests live in e2e/ and run with Playwright (playwright.config.ts),
// not Vitest — so they never slow down the Vitest watch loop.

// package.json scripts for each tier
// {
//   "scripts": {
//     "test": "vitest --project unit",
//     "test:integration": "vitest run --project integration",
//     "test:e2e": "playwright test",
//     "test:ci": "vitest run --coverage && playwright test"
//   }
// }

// --- Use Vitest's built-in filtering for quick targeted runs ---

// Run one project (-p is the short form; repeat it for several)
// $ vitest -p unit

// Run only tests affected by uncommitted changes (or since a branch/commit)
// $ vitest run --changed
// $ vitest run --changed origin/main

// Re-run only the tests that failed in the last run
// $ vitest run --last-failed

// Run tests matching a file name pattern
// $ vitest user-service

// --- CI pipeline runs tiers in order: fast failures first ---
// .github/workflows/test.yml
// jobs:
//   unit:        vitest run --project unit        (~10s)
//   integration: vitest run --project integration (~60s, needs unit to pass)
//   e2e:         playwright test                  (~5min, needs integration to pass)
```

**Benefits:**
- One config with `test.projects` replaces separate config files (Vitest 4 removed `vitest.workspace`); `vitest -p unit` picks a tier
- `--changed` and `--last-failed` re-run only what a change or a failure touches
- Browser E2E runs in Playwright, so the Vitest watch loop stays fast
- CI runs tiers in order — if unit tests fail, slow integration/e2e tests are skipped
- Developers can run the right level of testing for their current task

Reference: [Vitest - Projects](https://vitest.dev/guide/projects) · [Vitest - Filtering Tests](https://vitest.dev/guide/filtering) · [Vitest CLI](https://vitest.dev/guide/cli)
