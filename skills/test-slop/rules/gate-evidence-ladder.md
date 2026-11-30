---
title: Climb the Evidence Ladder Before Any DELETE
impact: CRITICAL
impactDescription: "A test deleted on a smell can be the only guard of a rule; the suite stays green and the bug ships"
tags: gate, deletion, evidence, mutation-testing, safety
---

## Climb the Evidence Ladder Before Any DELETE

**Impact: CRITICAL (A test deleted on a smell can be the only guard of a rule; the suite stays green and the bug ships)**

Removing a test is the one change in this skill that can lose protection silently: the suite still passes the day after. So a DELETE (or a MERGE that drops cases) needs evidence, in order, and stops at the first rung it cannot reach. Smell names are hints, not evidence: research shows several classic smells (Assertion Roulette, Eager Test) are contested and detected with low accuracy.

## The ladder

| Rung | Evidence | Who gives it |
|---|---|---|
| 1. Flag | `$TEST_SLOP/scripts/scan.py` or a rule's detection lists it | script |
| 2. Reason | One plain sentence: what it checks and why that is worthless or held elsewhere | agent, written in the ledger |
| 3. Holder | The test (file:line) that still checks the same behaviour, including what mutation cannot see: strings such as the Inertia component or view name, a message, a route | agent |
| 4. Mutation | `$TEST_SLOP/scripts/mutate-gate.sh check` on every app class the test covers (controller, service, policy, FormRequest, middleware): no mutant the old tests killed survives; routes and config are checked by keeping every case as a row | script |
| 5. Green | The folder's tests pass, then the whole suite in CI | runner |

A DELETE needs all five. A MERGE needs 2, 4 and 5 (the merged test is the holder). A STRENGTHEN needs 2 and 5, and should *raise* the mutation count.

## Incorrect

```text
❌ "tests/Feature/Admin/ReportTest.php:88 only checks assertOk, deleting."
   - no reason beyond the flag
   - no check that another test holds the page's rules
   - no mutation run on the controller it covers
```

**Why it's slop:**
- `status-only` is a flag, not a verdict: the 200 may be the only test that the route exists and the policy lets an admin in
- Coverage alone is not enough either: reducing a suite by statement coverage kept the coverage and lost up to 20.5% of the killed mutants (Gyori et al., FSE 2014)

## Correct

```text
✅ ReportTest.php:88 "admin opens the report"            → STRENGTHEN
   Reason: checks only 200; the page's totals are not checked anywhere.
   Change: assertInertia on totals.count and totals.sum with known fixtures.
   Gate:   mutate-gate check 'App\Http\Controllers\Admin\ReportController' tests/Feature/Admin
           Before killed=41  After killed=47  PASS

✅ ReportTest.php:102 "superadmin opens the report"      → DELETE
   Reason: same request as :88 with a role that the Gate::before bypass already covers.
   Holder: tests/Feature/Auth/SuperadminBypassTest.php:12 (every admin route, dataset).
   Gate:   mutate-gate check 'App\Http\Controllers\Admin\ReportController' tests/Feature/Admin
           Before killed=47  After killed=47  PASS
```

**Why it's better:**
- Every removal has a named holder and a mutation result someone can re-run
- The ledger lets a reviewer reject one line without redoing the audit

## Verdict

This rule decides the verdict for every other rule. No rung, no DELETE: mark it `KEEP (doubt: …)` per `keep-when-unsure`.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . --json .test-slop/scan.json      # rung 1
bash $TEST_SLOP/scripts/mutate-gate.sh baseline 'App\Services\X' tests/Feature/X   # before the change
bash $TEST_SLOP/scripts/mutate-gate.sh check    'App\Services\X' tests/Feature/X   # rung 4
```

Reference: [Gyori et al. — Comparing coverage- and mutation-based test-suite reduction (FSE 2014)](https://mir.cs.illinois.edu/gyori/pubs/fse14reduction.pdf) · [Panichella et al. — Test smells 20 years later](https://link.springer.com/article/10.1007/s10664-022-10207-5) · Internal: [`gate-mutation-before-delete`](gate-mutation-before-delete.md), [`keep-when-unsure`](keep-when-unsure.md)
