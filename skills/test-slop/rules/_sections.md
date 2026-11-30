# Sections

This file defines all sections, their ordering, impact levels, and descriptions.
The section ID (in parentheses) is the filename prefix used to group rules.

---

## 1. Gates (gate)

**Impact:** CRITICAL
**Description:** How a test is allowed to leave the suite. Nothing is deleted on a smell, a scanner flag or a feeling: every DELETE climbs an evidence ladder that ends in a mutation check, work goes one folder at a time against a stated target, and new tests pass an authoring gate so the slop does not grow back. Read this section before any other.

## 2. Keep (keep)

**Impact:** CRITICAL
**Description:** What is never deleted, only merged or strengthened: money and ledger rules, auth and permissions, migrations and data shape, external contracts, and regression tests for a bug that really happened. When unsure, keep the test and write the doubt down.

## 3. Redundant (redundant)

**Impact:** HIGH
**Description:** The same check written many times. Copy-pasted access tests that differ by one route, tests whose covered lines and killed mutants are a subset of another test's, the same flow tested at two layers, and tests of the framework instead of the app. The fix is usually a dataset, not a deletion.

## 4. Weak (weak)

**Impact:** HIGH
**Description:** Tests that run code but check almost nothing: a 200 status and nothing else, no assertion at all, an `instanceof` check, asserting the value the factory was just given, and tests that quietly skip themselves. They add run time and false confidence. The fix is STRENGTHEN first, DELETE only when another test already holds the behaviour.

## 5. Circular (circular)

**Impact:** HIGH
**Description:** Tests that cannot fail for the right reason because the expected value comes from the code under test: the same formula on both sides, a mock that performs the behaviour being asserted, or a test the agent rewrote to match changed code. Mutation testing finds them; reading finds them faster once you know the shape.

## 6. Change-detector (brittle)

**Impact:** MEDIUM
**Description:** Tests that break when the implementation changes even though the behaviour did not: pinned copy instead of the lang key, grepping source files, asserting which internal methods were called, incidental order and ids, and snapshots that nobody reads. They make every refactor and every wording change cost a test fix.

## 7. Dead (dead)

**Impact:** MEDIUM
**Description:** Tests for features that no longer exist, tests skipped for months, and flaky tests that fail one run in ten. A dead test is pure cost; a flaky one is worse, because it teaches the team to re-run red builds.

## 8. Bloat (bloat)

**Impact:** MEDIUM
**Description:** Size without value: narration comments that repeat the next line, 80-line tests doing six things, 1,500-line files with no structure, and the same twelve lines of setup pasted into every test. Bloat is not a deletion reason by itself; it is a reason to restructure.

## 9. Slow (slow)

**Impact:** MEDIUM
**Description:** Real sleeps and real clocks, real network calls, seeding the whole database for one row, and a suite that never runs in parallel. Slow is never a reason to delete a test: it is a reason to make it faster or move it.
