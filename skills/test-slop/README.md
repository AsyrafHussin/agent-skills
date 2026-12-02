# Test Slop

Audit and safely prune a bloated **Laravel** test suite (Pest or PHPUnit), especially one grown by AI agents. Finds copy-pasted tests, status-only checks, circular expectations, change-detectors, silent skips and slow setup, and removes a test only when mutation testing proves nothing it caught is lost.

**Version:** 1.0.2

## Overview

- Three modes: **audit** (read-only ledger), **campaign** (one folder at a time, gated), **authoring gate** (four questions before a new test)
- Every DELETE climbs an evidence ladder: flag → reason → holder → mutation gate → green
- The mutation gate compares **which mutants survive** (by ID, on the same run), never the score: deleting a test can raise the score
- Protected areas (money, permissions, migrations, external contracts, real-bug regressions) are never deleted, only merged or strengthened
- Stack: Laravel 10+, Pest 3–5 or PHPUnit 10–13; frontend tests (Vitest / Jest / Playwright) in Inertia or Livewire apps are scanned too
- 34 rules across 9 categories, 3 bundled scripts

## What it catches that coverage misses

| Pattern | Why coverage misses it |
|---|---|
| A dozen copies of one access check | Each copy covers the same lines; coverage cannot see duplicates |
| `assertOk()` and nothing else | The page's lines run, so they count as covered |
| Expected value computed with the same formula | Covered and green while the formula is wrong |
| The unit under test mocked | The mock's lines are not yours; the real code may not run at all |
| Expected value edited to match a bug | Coverage is unchanged by the edit |
| `try { … } catch { markTestSkipped() }` | A skipped test simply drops out of the report |

## Categories

### 1. Gates (CRITICAL)
Evidence ladder, mutation gate on surviving mutants, one folder at a time, authoring gate.

### 2. Keep (CRITICAL)
Protected contracts, keep-when-unsure.

### 3. Redundant (HIGH)
Copy-paste to datasets, kill subsets, the same rule at every layer, testing the framework.

### 4. Weak (HIGH)
Status-only, no assertion, type-only, asserting the fixture, silent skips.

### 5. Circular (HIGH)
Expected from the formula, mocking the unit, rewritten to pass.

### 6. Change-detector (MEDIUM)
Pinned copy, source greps, internal call expectations, incidental details, snapshots.

### 7. Dead (MEDIUM)
Removed features, long skips, flaky tests.

### 8. Bloat (MEDIUM)
Narration comments, long tests, giant files, copied setup.

### 9. Slow (MEDIUM)
Real sleeps and clocks, real network, heavy setup, serial runs.

## Scripts

```bash
python3 $TEST_SLOP/scripts/scan.py . --json .test-slop/scan.json                       # candidates; never touches tests or app code
python3 $TEST_SLOP/scripts/slowest.py .test-slop/junit.xml                             # slowest tests from a JUnit log
bash $TEST_SLOP/scripts/mutate-gate.sh baseline 'App\Services\OrderService' tests/Feature/Orders
bash $TEST_SLOP/scripts/mutate-gate.sh check    'App\Services\OrderService' tests/Feature/Orders   # 0 pass, 1 lost a kill
```

The gate uses Pest's mutation plugin when it is installed, otherwise Infection, and needs Xdebug or PCOV.

## Usage

```
Audit the test suite for slop
Clean up tests/Feature/Orders without losing coverage
Which of these tests are useless?
Our tests take 20 minutes — what can go?
Review the tests in this PR against the authoring gate
```

## Differentiator

| Skill | Lens |
|---|---|
| `test-slop` | The suite you already have: what to merge, strengthen or remove, with proof |
| `code-slop` | AI patterns in code, with four test rules |
| `laravel-testing` / `testing-best-practices` | How to write good tests |

## Installation

```bash
npx skills add AsyrafHussin/agent-skills --skill test-slop
```

## License

MIT
