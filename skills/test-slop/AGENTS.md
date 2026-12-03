# Test Slop - Complete Reference

**Version:** 1.0.3
**Organization:** Agent Skills Contributors
**Date:** December 2026
**License:** MIT

**Not for Laravel for Rust.** If the project is a Laravel for Rust app (its `Cargo.toml` depends on the `laravel-rust` crate), this skill does not apply: its workflow and mutation gate assume a Pest or PHPUnit suite. Use the agent skills the app ships in `.agents/skills/` and the version-matched docs bundled with the crate.

**Not for Laravel for Go.** If the project is a Laravel for Go app (its `go.mod` requires the `go.laravel.com` module), this skill does not apply: its workflow and mutation gate assume a Pest or PHPUnit suite. Use the agent skills the app ships in `.agents/skills/` and the version-matched docs bundled with the module.

## Abstract

Audit and safely prune a bloated **Laravel** test suite (Pest or PHPUnit), especially one grown by AI agents. Contains 34 rules across 9 categories covering gates, protected tests, redundancy, weak assertions, circular tests, change-detectors, dead tests, bloat and slow tests. Every removal is gated on mutation testing: no mutant the old tests killed may survive the tests that remain. Ships a scanner, a slowest-tests report and a Pest / Infection mutation gate.

## How to Use

When asked to "audit the tests", "clean up the test suite" or "find useless tests", run the workflow below: detect the setup, scan, measure, write a ledger (KEEP / MERGE / STRENGTHEN / DELETE with evidence), and only in campaign mode apply one folder at a time behind the mutation gate.

## Modes

| Mode | When | Changes files? | Output |
|---|---|---|---|
| **Audit** (default) | "audit the tests", "how bad is it" | No | Scan summary + ledger (KEEP / MERGE / STRENGTHEN / DELETE per test, with evidence) |
| **Campaign** | "clean up tests/Feature/Orders", "prune the suite" | Yes, one folder per step, after the ledger is approved | Changed tests, gate results, `.test-slop/CAMPAIGN.md`, one commit per folder |
| **Authoring gate** | Writing or reviewing new tests | No (review) | The four answers per new test, or "extend test X instead" |

Never start a campaign without an approved ledger for that folder. Never commit or push unless the user asks.

## Workflow

### Step 1: Detect the setup

| Signal | Meaning |
|---|---|
| `vendor/pestphp/pest` | Pest (runs PHPUnit classes too) |
| `vendor/pestphp/pest-plugin-mutate` | Mutation gate engine: Pest (`--mutate`) |
| `vendor/bin/infection` | Mutation gate engine: Infection (plain PHPUnit) |
| neither mutation tool | Suggest `composer require --dev pestphp/pest-plugin-mutate` (Pest) or `infection/infection` (PHPUnit); audit still runs, campaign does not delete |
| `php -m` lists `xdebug` or `pcov` | Coverage driver present (required for mutation) |
| `package.json` with vitest / jest / @playwright/test | Frontend tests: scanned; mutation via Stryker (manual) |
| `.test-slop/protected.txt` | Project's own protected list (one path or test-name fragment per line) |
| `.test-slop/CAMPAIGN.md` | A campaign is in progress: read it first and continue from it |

### Step 2: Scan (changes nothing)

Commands run from the project root. `$TEST_SLOP` is the folder this skill is installed in, for example `TEST_SLOP=.claude/skills/test-slop` (project install) or `TEST_SLOP=~/.claude/skills/test-slop` (global).

```bash
python3 $TEST_SLOP/scripts/scan.py . --json .test-slop/scan.json          # whole suite
python3 $TEST_SLOP/scripts/scan.py . --tests tests/Feature/Orders          # one folder
```

Flags: `same-shape` groups, `status-only`, `no-assertion`, `type-only`, `reads-source`, `exact-copy` (sentences that exist in the lang files), `long`, `sleeps`, `skipped`, giant and comment-heavy files. Tests matching `.test-slop/protected.txt` are marked `[protected]`. Every flag is a candidate to read, not a verdict.

### Step 3: Measure

```bash
vendor/bin/pest --parallel --log-junit .test-slop/junit.xml     # or: vendor/bin/phpunit --log-junit .test-slop/junit.xml
python3 $TEST_SLOP/scripts/slowest.py .test-slop/junit.xml --top 20
bash $TEST_SLOP/scripts/mutate-gate.sh baseline 'App\Services\OrderService' tests/Feature/Orders
```

Large controllers make slow runs (hundreds of mutants, several minutes each), so start from the class the flagged test is about and the test file next to it. Take a baseline for **every app class the tests you will change cover**: the controller, the service, the policy, the FormRequest, the middleware. That is usually a handful per folder, not the whole app. Route files and config are not mutated, so a merged access test must keep every route as a dataset row (diff the URIs before and after). Change only tests between `baseline` and `check`; deleting a feature's own code is `dead-removed-feature`, outside the gate.

### Step 4: Write the ledger

In audit mode you can prove a DELETE without editing anything: arguments after `--` go to the test runner, so the check leaves the candidate out.

```bash
bash $TEST_SLOP/scripts/mutate-gate.sh check 'App\Http\Controllers\OrderController' tests/Feature/Orders \
  -- --exclude-filter='customer can view the orders page'
```

Read every flagged test and its neighbours. One line per test that changes; KEEP lines only where there was doubt:

```markdown
## Ledger: tests/Feature/Orders (2026-11-30)

| Test | Verdict | Reason | Holder / change | Gate |
|---|---|---|---|---|
| OrdersPageTest.php:14 "turns a guest away" | MERGE | 1 of 12 identical guest checks | → Auth/GuestAccessTest dataset row `orders` | Authenticate middleware: killed 18 → 18 |
| OrdersPageTest.php:40 "admin views orders" | STRENGTHEN | only assertOk | + assertInertia on count and totals, + other-branch row | OrderController: killed 31 → 39 |
| OrderTotalTest.php:22 "displays the total" | DELETE | subset of :10 (same request, fewer assertions) | holder OrderTotalTest.php:10 | Order: killed 44 → 44 |
| ExportTest.php:40 "csv header" | KEEP (doubt) | partner may read the CSV | ask: is this CSV imported elsewhere? | — |
```

Save it as `.test-slop/ledger-<folder>.md` and show it to the user before changing anything.

### Step 5: Apply one folder (campaign only)

1. Apply the approved lines only. MERGE keeps every case as a dataset row. STRENGTHEN uses literal expected values.
2. `$TEST_SLOP/scripts/mutate-gate.sh check '<Class>' <paths>` for every class with a baseline. Exit 1 = a kill was lost: put the test back or strengthen another.
3. Run the folder's tests (`--parallel`), then the whole suite before the commit.
4. Update `.test-slop/CAMPAIGN.md` (before/after counts, killed before → after, time) and commit that folder alone, when the user asks.

### Step 6: Report

Tests before → after, killed mutants per gated class (never lower), suite wall time before → after, doubts left open, next folder.

## Verdicts

| Verdict | Means | Evidence needed |
|---|---|---|
| **KEEP** | Leave as is | — (write the doubt if there was one) |
| **MERGE** | Fold into a dataset or another test, keeping every case | reason, mutation gate, green |
| **STRENGTHEN** | Add the missing assertion, case or fake | reason, green; killed should rise |
| **DELETE** | Remove | reason, holder, mutation gate, green; never for `[protected]` or `keep-*` tests |

Slow, long, static or ugly is never on its own a reason for DELETE.

## Scripts

| Script | Does | Needs |
|---|---|---|
| `$TEST_SLOP/scripts/scan.py [root] [--tests DIR] [--json FILE] [--top N] [--long N]` | Lists candidates per flag; never touches tests or app code (writes only the `--json` file you name) | Python 3.9+ |
| `$TEST_SLOP/scripts/slowest.py junit.xml [--top N]` | Slowest tests and files from any JUnit log | Python 3.9+ |
| `$TEST_SLOP/scripts/mutate-gate.sh baseline\|check '<Class>' <test paths…>` | Mutation baseline and check per class; exit 0 pass, 1 lost a kill, 2 could not run | Pest mutate plugin or Infection; Xdebug or PCOV |

`mutate-gate.sh` environment: `TEST_SLOP_ENGINE=pest|infection` (else auto), `TEST_SLOP_PHP_FLAGS` (coverage driver flags), `TEST_SLOP_DIR` (where baselines go; default `.test-slop/mutate`), `TEST_SLOP_MEMORY` (Pest memory limit; default 2G). It compares the set of surviving mutants, so change only tests between `baseline` and `check`, never app code. With Infection, test paths become a PHPUnit `--filter` on their namespace (`tests/Feature/Orders` → `Tests\Feature\Orders\`), which assumes the Laravel default `Tests\` → `tests/` mapping.

Add `.test-slop/` to `.gitignore` except `CAMPAIGN.md` and `protected.txt`, which the team should see.

## References

- [Pest — Mutation Testing](https://pestphp.com/docs/mutation-testing) · [Pest — Architecture Testing](https://pestphp.com/docs/arch-testing) · [Pest — Datasets](https://pestphp.com/docs/datasets)
- [Infection](https://infection.github.io/) · [Stryker](https://stryker-mutator.io/)
- [Gyori et al. — Comparing coverage- and mutation-based test-suite reduction (FSE 2014)](https://mir.cs.illinois.edu/gyori/pubs/fse14reduction.pdf)
- [arXiv 2506.02954 — Mutation-guided unit test generation](https://arxiv.org/abs/2506.02954)
- [Panichella et al. — Test smells 20 years later](https://link.springer.com/article/10.1007/s10664-022-10207-5)
- [Google Testing Blog — Change-detector tests considered harmful](https://testing.googleblog.com/2015/01/testing-on-toilet-change-detector-tests.html)
- [Kent Beck — Test Desiderata](https://medium.com/@kentbeck_7670/test-desiderata-94150638a4b3)
- [explainx — A test-audit skill that pruned 400K lines of tests](https://explainx.ai/blog/openclaw-test-audit-skill-deleted-400k-lines-tests-2026) · [qa.tech — When to kill a test](https://qa.tech/blog/when-kill-test-how-prune-test-suite-that-s-slowing)

---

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

---

## Answer Four Questions Before Adding a Test

**Impact: CRITICAL (Without a gate on new tests the agent writes one per change and the slop grows back faster than it is pruned)**

Pruning treats the symptom. The cause is an agent that adds a test for every small change, often copied from the test above it. Before a new test is written, it must answer four questions in one line each. If it cannot, the change does not get a new test: it extends an existing one (a dataset row, one more assertion) or gets none.

## The four questions

1. **Behaviour:** what rule a user or the business relies on does this protect? (not "the method returns")
2. **Failure:** what realistic bug would turn it red? Name it.
3. **Gap:** which existing test should have caught that, and why does it not? If one does, add a case there.
4. **Seam:** does it need production code to exist only for the test (a public getter, a flag, a wrapper)? If yes, test through the public path instead.

## Incorrect

```php
// ❌ One more copy for one more route, written because "every change gets a test"
it('turns a guest away from the voucher page', function () {
    $this->get('/vouchers')->assertRedirect('/login');
});
// Behaviour: the auth middleware. Already covered by a dozen identical tests.
// Failure:   removing the route from the auth group — but nothing ties this test to that.
// Gap:       none; the guest dataset should get one more row.
```

## Correct

```php
// ✅ Gap found: add a row to the existing guest dataset instead of a new test
it('turns a guest away from every member page', function (string $uri) {
    $this->get($uri)->assertRedirect('/login');
})->with(['/wallet', '/orders', '/rewards', '/vouchers']);
```

```php
// ✅ A new test that earns its place: all four answered
// Behaviour: a cancelled subscription is never charged again (billing rule).
// Failure:   the renewal run ignores status and charges cancelled subscriptions.
// Gap:       RenewalRunTest only uses active subscriptions.
// Seam:      none, goes through the artisan command.
it('charges nothing to a cancelled subscription', function () {
    $subscription = Subscription::factory()->active()->create();
    $subscription->cancel(reason: 'customer asked');

    $this->artisan('billing:renew', ['--date' => '2026-12-31'])->assertSuccessful();

    expect(Charge::where('subscription_id', $subscription->id)->count())->toBe(0);
});
```

**Why it's better:**
- The dataset row costs one line and one test run; the copy cost a test, a name and a future cleanup
- The real new test names the rule and the bug, so a later prune knows it is a keeper

## Verdict

Applies to new tests (authoring mode, and every PR in a pruned folder). A test written without answers is a candidate in the next audit.

## Detection

```bash
# New tests in a branch, to check against the questions
git diff main --unified=0 -- tests | grep -E "^[+][[:space:]]*(it|test)\(|^[+][[:space:]]*public function test_"
```

Reference: [explainx — OpenClaw test-audit authoring gate](https://explainx.ai/blog/openclaw-test-audit-skill-deleted-400k-lines-tests-2026) · [Kent Beck — Test Desiderata](https://medium.com/@kentbeck_7670/test-desiderata-94150638a4b3) · Internal: [`redundant-same-shape-dataset`](rules/redundant-same-shape-dataset.md), [`circular-rewritten-to-pass`](rules/circular-rewritten-to-pass.md)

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

Reference: [Gyori et al. — Comparing coverage- and mutation-based test-suite reduction (FSE 2014)](https://mir.cs.illinois.edu/gyori/pubs/fse14reduction.pdf) · [Panichella et al. — Test smells 20 years later](https://link.springer.com/article/10.1007/s10664-022-10207-5) · Internal: [`gate-mutation-before-delete`](rules/gate-mutation-before-delete.md), [`keep-when-unsure`](rules/keep-when-unsure.md)

---

## Gate Every Removal on Mutation, Not Coverage

**Impact: CRITICAL (Coverage says a line ran; only a mutation run says a test would notice the line being wrong)**

Coverage is a weak signal, and suites grown by agents make it weaker: test suites have been measured at 100% coverage with a 4% mutation score. Mutation testing changes the code (`>` to `>=`, removes a call, flips an `if`) and reruns the tests; a mutant no test fails on is behaviour nobody checks. Before a prune, record which mutants the tests kill; after it, the same mutants must still be killed.

## Incorrect

```bash
# ❌ Coverage before and after: same percentage, so "nothing lost"
vendor/bin/pest --coverage --min=80
# delete 40 tests
vendor/bin/pest --coverage --min=80   # still 81%: ships
```

```bash
# ❌ Mutating everything to "be thorough"
vendor/bin/pest --mutate --everything --class='App\Services\WalletLedger'
# --everything overrides --class: every covered file is mutated, the run takes an hour, nobody reads it
```

**Why it's slop:**
- Deleted tests that only re-ran covered lines leave coverage flat while their assertions are gone
- A whole-app mutation run is too slow to repeat per folder, so it gets skipped

## Correct

```bash
# ✅ One class, the tests that cover it, before and after (scripts/mutate-gate.sh wraps this)
vendor/bin/pest tests/Feature/Wallet --mutate --class='App\Services\WalletLedger' --no-cache
#   Mutations: 9 untested, 2 uncovered, 99 tested
#   Score: 90.00%

bash $TEST_SLOP/scripts/mutate-gate.sh baseline 'App\Services\WalletLedger' tests/Feature/Wallet
# ... merge the copies into a dataset ...
bash $TEST_SLOP/scripts/mutate-gate.sh check    'App\Services\WalletLedger' tests/Feature/Wallet
#   PASS: every mutant killed before is still killed.
```

```php
// ✅ Declare what a file is for, so `--mutate` alone knows the class (Pest)
covers(App\Services\WalletLedger::class);   // or mutates(...): same for mutation, covers() also filters coverage
```

```bash
# TypeScript: Stryker on the file the tests cover
npx stryker run --mutate "src/lib/money.ts"
# Plain PHPUnit (no Pest): Infection, one source file, tests picked by namespace
# (Infection 0.33.1+ unescapes these options once: four backslashes here, two before 0.33.1)
php -d auto_prepend_file= vendor/bin/infection run --filter=app/Services/WalletLedger.php \
  --test-framework-options='--filter=^Tests\\\\Feature\\\\Wallet\\\\' --threads=max --logger-summary-json=summary.json
# scripts/mutate-gate.sh picks Pest or Infection itself and writes the Infection config for you
```

**Why it's better:**
- The gate compares **killed mutants**, so it fails the moment a removed test was the only one that noticed a bug
- Scoped to one class and its tests, a run takes seconds to minutes, so it is actually run every time

## Compare which mutants survive, never the score

Measured on a two-test class with Infection, before and after deleting one test:

| | Killed | Survived | Uncovered | Score |
|---|---:|---:|---:|---:|
| Both tests | 6 | 4 | 0 | 60% |
| One test deleted, Infection defaults (uncovered code not mutated) | 4 | 1 | — | 80% |
| One test deleted, `--with-uncovered` | 4 | 1 | 5 | 40% |

- With Infection's defaults the score went **up** after a deletion, because the line the deleted test reached was no longer mutated at all. A gate on `--min` or on the score would have passed it.
- Even the killed **count** is not enough: a change that kills 3 new mutants and loses 2 old ones raises the count. The gate therefore stores the *set* of surviving mutants (Pest's mutant IDs; Infection's file, line, mutator and diff) and fails when any mutant that was killed before survives now, and also when the killed count drops.
- The gate runs Infection with `--with-uncovered`, so a mutant that loses its last covering test shows up as a survivor instead of vanishing.

## Practical notes

- Runs are serial, and the gate refuses `--parallel`. Parallel mutation runs gave nothing comparable in the versions tested: Pest 4.5 ran no mutations, and Pest 5.3 either lost the coverage driver in its workers or reported every mutant tested with no per-mutant lines (and a different score from the serial run). A controller with several hundred mutants takes several minutes, so start with the class the flagged test is about.
- In audit mode, prove a DELETE without editing a file: `mutate-gate.sh check '<Class>' <paths> -- --exclude-filter='<test name>'` runs the same tests minus that one.

- Both tools need Xdebug 3 or PCOV. If `php -m` shows neither, pass the extension with `-d zend_extension=… -d xdebug.mode=coverage` (`TEST_SLOP_PHP_FLAGS`); the script also finds the Xdebug that Laravel Herd bundles on macOS.
- Pest: `--class` alone limits the mutants; adding `--everything` turns the limit off.
- Infection: `--test-framework-options` takes PHPUnit *options*, not paths, so tests are chosen with PHPUnit's `--filter` on their namespace. From 0.33.1 those options are parsed as console input, which removes one level of backslashes, so write each namespace backslash twice more than before (the gate does this for you). From 0.35 Infection refuses to run while `auto_prepend_file` is set (Laravel Herd sets one); run it as `php -d auto_prepend_file= vendor/bin/infection`. Its own message says it runs the suite in random order first and refuses to start if that fails: that is a real order dependency to fix (`dead-flaky`).
- Surviving mutants are not all bugs: some are equivalent (the change cannot alter behaviour). The gate compares before/after, so equivalent mutants cancel out.
- A survivor is not yet a gap. Laravel's global middleware hides some: `TrimStrings` and `ConvertEmptyStringsToNull` already clean the input, so removing a `trim()` in a controller changes nothing a request can see. Write the test that should kill it, then re-run the check: if `killed` did not rise, the mutant is equivalent; drop the new test and mark the survivor equivalent in the ledger.
- Pick the classes that matter (money, ledger, auth, state machines); a mutation baseline of the whole app is not the goal.

## Verdict

Required rung 4 for DELETE and MERGE. A STRENGTHEN should show `killed` going up.

## Detection

```bash
bash $TEST_SLOP/scripts/mutate-gate.sh check 'App\Services\X' tests/Feature/X; echo $?   # 0 pass, 1 lost a kill, 2 could not run
```

Reference: [Pest — Mutation Testing](https://pestphp.com/docs/mutation-testing) · [Infection](https://infection.github.io/) · [Stryker](https://stryker-mutator.io/) · [arXiv 2506.02954 — Mutation-guided unit test generation](https://arxiv.org/abs/2506.02954) · Internal: [`gate-evidence-ladder`](rules/gate-evidence-ladder.md)

---

## Prune One Folder at a Time Against a Stated Target

**Impact: CRITICAL (A whole-suite prune in one pass cannot be reviewed or reverted, and an eager agent deletes real guards)**

A cleanup of thousands of tests is a campaign, not a commit. Agree a measurable target first ("every flagged test in this folder has a verdict, no killed mutant lost, the folder runs faster"), never a deletion quota, then take one folder or feature at a time: ledger, change, gate, commit. A reviewer reads one folder's ledger in minutes; a 15,000-line deletion nobody reads.

## Incorrect

```text
❌ "Cleaned the test suite: -3,412 tests, all green." (one commit, 600 files)
   - no target agreed, so "done" is whenever the agent stopped
   - no per-folder mutation check
   - one bad deletion means reverting everything
```

## Correct

```markdown
<!-- ✅ .test-slop/CAMPAIGN.md: read first on every session, updated after each folder -->
# Test-slop campaign: shop-app
Target: every flag in the folder has a verdict; killed mutants never fewer; folder time not higher. No deletion quota.
Protected: WalletLedger, PayoutRun, InventoryReservation, auth/policies, migrations (keep-protected-contracts).

| Folder | Before | After | Killed before → after | Commit | Status |
|---|---|---|---|---|---|
| tests/Feature/Wallet | 182 | 141 | WalletLedger 99 → 99, RefundService 64 → 66 | a1b2c3d | done |
| tests/Feature/Admin | 560 | | | | ledger written, waiting review |

Next: tests/Feature/Admin after the ledger is approved.
```

```bash
# ✅ One folder: scan, ledger, baseline, change, gate, commit
python3 $TEST_SLOP/scripts/scan.py . --tests tests/Feature/Wallet
bash $TEST_SLOP/scripts/mutate-gate.sh baseline 'App\Services\WalletLedger' tests/Feature/Wallet
# apply the approved ledger lines only
bash $TEST_SLOP/scripts/mutate-gate.sh check 'App\Services\WalletLedger' tests/Feature/Wallet
vendor/bin/pest tests/Feature/Wallet --parallel
git add tests/Feature/Wallet .test-slop/CAMPAIGN.md && git commit -m "test(wallet): merge 38 copied access tests into datasets"
```

**Why it's better:**
- Each commit is one folder and one ledger, so a wrong verdict is a one-line revert
- `CAMPAIGN.md` carries the state between sessions; the next session does not re-audit from zero
- The target stops both failure modes: an agent that deletes to hit a number, and one that never decides anything

## Verdict

Campaign mode only (`SKILL.md` → Modes). Audit mode writes the ledger and changes nothing.

## Detection

```bash
git show --stat HEAD | tail -1     # one prune commit should touch one folder's tests
```

Reference: [explainx — OpenClaw test-audit skill (campaign mode, measurable targets)](https://explainx.ai/blog/openclaw-test-audit-skill-deleted-400k-lines-tests-2026) · [qa.tech — When to kill a test](https://qa.tech/blog/when-kill-test-how-prune-test-suite-that-s-slowing) · Internal: [`gate-evidence-ladder`](rules/gate-evidence-ladder.md)

---

## Never Delete Tests That Guard a Contract

**Impact: CRITICAL (Money, permission and data-shape tests look repetitive and slow; deleting one is how a pruning pass causes an incident)**

Some tests exist because being wrong is expensive or irreversible. They often *look* like slop: long setup, many near-identical cases, odd edge values, slow. For these, the only verdicts are KEEP, MERGE (into a dataset that keeps every case) and STRENGTHEN. "Static or slow is not a deletion reason."

## The protected list

| Area | Examples | Why |
|---|---|---|
| Money and ledgers | balances, payouts, refunds, rounding, currency, idempotency of a charge | a wrong number is paid out and hard to claw back |
| Auth and permissions | policies, gates, role middleware, "user A cannot see user B's record" | a missed 403 is a data leak |
| Data shape | migrations, casts, unique keys, append-only tables | a bad migration is not undone by a revert |
| External contracts | webhook signatures, API responses an app or partner reads, file exports | the other side breaks, not your suite |
| Real-bug regressions | a test named for an incident, ticket or date | the bug already happened once |
| State machines | an order or subscription that may only move pending → active → closed | an illegal jump corrupts later steps |

Projects add their own entries in `.test-slop/protected.txt` (one path or test-name fragment per line, `#` for comments); `scan.py` marks matching tests `[protected]` and the audit reads the file first.

## Incorrect

```php
// ❌ Flagged "same-shape" and "long", so deleted
it('rounds a 0.005 refund half-up to the customer', function () { /* 40 lines of fixtures */ });
it('rounds a 0.004 refund down', function () { /* the same 40 lines, one number different */ });
```

**Why it's slop (the deletion, not the tests):**
- The two tests differ by one number because the rule is *about* that number
- The duplication is the honest shape of a boundary test; deleting one leaves the boundary unchecked

## Correct

```php
// ✅ MERGE: one test, every boundary kept as a named row
it('rounds a refund to the cent, half up', function (string $raw, string $paid) {
    $refund = RefundService::issue(Order::factory()->paid('100.00')->create(), $raw);

    expect($refund->amount)->toBe($paid);
})->with([
    'half rounds up'   => ['0.005', '0.01'],
    'below half down'  => ['0.004', '0.00'],
    'whole cents kept' => ['12.30', '12.30'],
]);
```

**Why it's better:**
- Same cases, same mutants killed, one body to maintain
- The row names say what the rule is, which the two copies never did

## Verdict

KEEP, MERGE or STRENGTHEN only. A ledger line that says DELETE for anything on this list is a review failure.

## Detection

```bash
# Tests touching protected areas (adjust the words to the project)
grep -rlE "Ledger|Payout|Refund|Balance|Policy|Gate::|authorize|Schema::|webhook|signature" tests | sort
```

Reference: [explainx — OpenClaw test-audit (retention list: public API, protocol, migration, storage, security)](https://explainx.ai/blog/openclaw-test-audit-skill-deleted-400k-lines-tests-2026) · [Pest — Datasets](https://pestphp.com/docs/datasets) · Internal: [`keep-when-unsure`](rules/keep-when-unsure.md), [`redundant-same-shape-dataset`](rules/redundant-same-shape-dataset.md)

---

## When Unsure, Keep the Test and Write the Doubt Down

**Impact: CRITICAL (A kept weak test costs seconds; a deleted only-guard costs an incident and the trust in every later prune)**

The costs are not symmetric. Keeping a test that turns out useless costs a little run time. Deleting a test that turns out to be the only guard costs a production bug, and after that nobody trusts the cleanup. So any test the ladder cannot clear stays, with the doubt written in the ledger for a human, or for the next pass once more evidence exists.

## Incorrect

```text
❌ Ledger
| tests/Feature/Export/CsvTest.php:40 | DELETE | probably covered by the API tests |
```

**Why it's slop:**
- "Probably" is not a holder: no file:line, no mutation result
- The CSV may be read by a partner's import script that the API tests know nothing about

## Correct

```text
✅ Ledger
| tests/Feature/Export/CsvTest.php:40 | KEEP (doubt) | Asserts only the header row. Could not find a test of the
  column order a partner import relies on. Ask: is the CSV read by anyone outside the app? If yes, STRENGTHEN with
  the full header and one data row; if no, DELETE with ExportApiTest.php:22 as holder. |
```

**Why it's better:**
- The question goes to the person who knows; the agent does not guess
- The next pass starts from the question, not from zero

## Verdict

`KEEP (doubt: …)` is a valid, expected verdict. A campaign where most lines are DELETE and none are doubts was not careful.

## Detection

```bash
grep -c "KEEP (doubt" .test-slop/ledger-*.md    # every campaign should have some
```

Reference: [qa.tech — When to kill a test (audit with two people, one flow at a time)](https://qa.tech/blog/when-kill-test-how-prune-test-suite-that-s-slowing) · Internal: [`gate-evidence-ladder`](rules/gate-evidence-ladder.md), [`keep-protected-contracts`](rules/keep-protected-contracts.md)

---

## Find Tests Whose Kills Are a Subset of Another's

**Impact: HIGH (A test that runs the same lines and kills no mutant the others miss is pure run time)**

Not all duplicates look alike. Two tests can be written differently and still check the same thing: the "happy path" test and the "shows the total" test both create an order, open the page and assert the total. Redundancy is a property of what a test *catches*, not how it reads. The test whose killed mutants are all killed by others is the candidate; which one to remove is chosen by readability, not by order in the file.

## Incorrect

```php
// ❌ Three tests, one behaviour
it('shows the order page', function () {
    $order = Order::factory()->withItems(2, price: '10.00')->create();
    $this->actingAs($order->user)->get("/orders/{$order->id}")->assertOk()->assertSee('20.00');
});

it('calculates the order total', function () {
    $order = Order::factory()->withItems(2, price: '10.00')->create();
    expect($order->total())->toBe('20.00');
});

it('displays the total on the page', function () {
    $order = Order::factory()->withItems(2, price: '10.00')->create();
    $this->actingAs($order->user)->get("/orders/{$order->id}")->assertSee('20.00');
});
```

**Why it's slop:**
- Test 3 is test 1 without the status check: every mutant it kills, test 1 kills
- The real rule (totals, discounts, rounding) has one example; the suite has three copies of that one example

## Correct

```php
// ✅ One page test (it renders, with the total) and one rule test with real cases
it('shows the order with its total', function () {
    $order = Order::factory()->withItems(2, price: '10.00')->create();

    $this->actingAs($order->user)->get("/orders/{$order->id}")
        ->assertOk()
        ->assertInertia(fn ($page) => $page->where('order.total', '20.00'));
});

it('totals the items after the discount', function (array $prices, ?string $code, string $total) {
    $order = Order::factory()->withItemPrices($prices)->create(['discount_code' => $code]);

    expect($order->total())->toBe($total);
})->with([
    'two items'       => [['10.00', '10.00'], null, '20.00'],
    '10% off'         => [['10.00', '10.00'], 'TEN', '18.00'],
    'rounds the cent' => [['0.335'], null, '0.34'],
]);
```

**Why it's better:**
- The duplicate is gone and the freed effort went into cases that kill new mutants (discount, rounding)
- `mutate-gate check` shows `killed` equal or higher

## Verdict

DELETE the subset test (holder: the superset test), or MERGE when each holds one distinct assertion. Confirm with the mutation gate; coverage overlap alone is not enough (`gate-mutation-before-delete`).

## Detection

```bash
# Per-test coverage is not built into Pest; use the mutation gate as the oracle:
bash $TEST_SLOP/scripts/mutate-gate.sh baseline 'App\Models\Order' tests/Feature/Orders
# remove the candidate, then
bash $TEST_SLOP/scripts/mutate-gate.sh check    'App\Models\Order' tests/Feature/Orders
```

Reference: [Gyori et al. — Comparing coverage- and mutation-based test-suite reduction](https://mir.cs.illinois.edu/gyori/pubs/fse14reduction.pdf) · Internal: [`redundant-same-shape-dataset`](rules/redundant-same-shape-dataset.md), [`redundant-same-flow-twice`](rules/redundant-same-flow-twice.md)

---

## Do Not Test the Framework

**Impact: HIGH (Tests that Eloquent saves, that `required` rejects empty, or that a relation returns a model test Laravel, which Laravel already tests)**

A favourite AI filler: "it has a user relation", "it casts amount to decimal", "it can be created with a factory", "it requires the name field". These pass as long as the framework works and fail only when someone renames something. What *is* worth a test is your decision on top of the framework: which fields are required for which user, what the cast means for the money, who may see the relation.

## Incorrect

```php
// ❌ Testing Eloquent and the validator
it('belongs to a user', function () {
    $order = Order::factory()->create();
    expect($order->user)->toBeInstanceOf(User::class);
});

it('can be created', function () {
    $order = Order::factory()->create();
    $this->assertDatabaseHas('orders', ['id' => $order->id]);
});

it('requires a name', function () {
    $this->post('/products', [])->assertSessionHasErrors('name');
});
```

**Why it's slop:**
- `belongsTo` and `create()` are Laravel's code; the test proves the factory works
- Which fields are required is *your* rule and is worth a test, but as one dataset over the whole rule set (missing, too long, duplicate), not one test per field that stops at `required`

## Correct

```php
// ✅ Your rule on top of the framework
it('refuses a product name already used in the same shop, allows it in another', function () {
    $shop = Shop::factory()->create();
    Product::factory()->for($shop)->create(['name' => 'Blue Mug']);

    $this->actingAs($shop->owner)->post('/products', ['name' => 'Blue Mug'])->assertSessionHasErrors('name');
    $this->actingAs(Shop::factory()->create()->owner)->post('/products', ['name' => 'Blue Mug'])->assertSessionHasNoErrors();
});

it('keeps cents exact when it adds the items up', function () {
    $order = Order::factory()->withItemPrices(['0.10', '0.20'])->create();

    expect($order->total())->toBe('0.30');   // summing as floats gives 0.30000000000000004
});
```

**Why it's better:**
- Each test fails on a decision a developer could get wrong, not on the framework
- The relation and the `required` row are still exercised, as setup of tests that check something

## Verdict

DELETE pure framework tests when a behaviour test exercises the same model or request (holder: that test). STRENGTHEN when the model has a real rule nobody tests.

## Detection

```bash
grep -rnE "it\('(belongs to|has (many|one)|can be created|has fillable|casts)" tests
grep -rnE "toBeInstanceOf\((User|BelongsTo|HasMany)::class\)" tests
```

Reference: [Laravel — Testing](https://laravel.com/docs/13.x/testing) · Internal: [`weak-asserts-the-fixture`](rules/weak-asserts-the-fixture.md), [`weak-type-only`](rules/weak-type-only.md)

---

## Test a Rule at One Layer, Not at Every Layer

**Impact: HIGH (The same rule checked in a unit test, a feature test, an API test and an E2E spec breaks four tests per change and runs the slowest copy every time)**

Agents add a test at whatever layer they happen to be editing, so one rule ends up asserted in the service test, the controller test, the mobile-API test and the browser spec. Each layer should check what only it can: the service the rule, the controller the wiring (validation, auth, the response shape), the E2E spec that a real user can complete the flow. The rule's cases belong in the fastest layer.

## Incorrect

```php
// ❌ Unit: the rule
it('refuses a withdrawal over the balance', function () { /* service throws */ });
// ❌ Feature (web): the same rule again, with 3 boundary cases
it('refuses a withdrawal over the balance on the web', function () { /* 3 cases */ });
// ❌ Feature (API): the same rule and the same 3 cases
it('refuses a withdrawal over the balance in the app API', function () { /* 3 cases */ });
```

```ts
// ❌ E2E: the same 3 boundary cases through a real browser, 12 seconds each
test('refuses 100.01 on a 100.00 balance', async ({ page }) => { /* ... */ });
```

## Correct

```php
// ✅ Service: every boundary of the rule (fast, many cases)
it('allows up to the balance and no more', function (string $amount, bool $ok) {
    $wallet = Wallet::factory()->balance('100.00')->create();
    $attempt = fn () => app(WithdrawalService::class)->request($wallet, $amount);

    $ok ? expect($attempt()->amount)->toBe($amount)
        : expect($attempt)->toThrow(InsufficientBalance::class);
})->with([['50.00', true], ['100.00', true], ['100.01', false]]);

// ✅ Web and API: one case each, proving the wiring turns the refusal into the right response
it('answers an over-balance withdrawal with the error', function (string $uri) {
    $this->actingAs(User::factory()->withBalance('100.00')->create())
        ->postJson($uri, ['amount' => '100.01'])
        ->assertUnprocessable()
        ->assertJsonValidationErrors('amount');
})->with(['/withdrawals', '/api/v1/withdrawals']);
```

```ts
// ✅ E2E: one happy path; the rule is not re-tested in the browser
test('a member withdraws part of the balance', async ({ page }) => { /* ... */ });
```

**Why it's better:**
- Boundaries run in milliseconds at the service layer; the browser runs once
- A rule change edits one dataset, not four files

## Verdict

MERGE the boundary cases into the lowest layer that can hold them; keep one wiring case per upper layer; DELETE the rest with the service test as holder. Gate on the service class.

## Detection

```bash
# The same rule words across layers
grep -rlE "over the balance|insufficient" tests/Unit tests/Feature tests/e2e | sort
```

Reference: [Google Testing Blog — Just say no to more end-to-end tests](https://testing.googleblog.com/2015/04/just-say-no-to-more-end-to-end-tests.html) · Internal: [`redundant-coverage-subset`](rules/redundant-coverage-subset.md), [`slow-heavy-setup`](rules/slow-heavy-setup.md)

---

## Turn Copy-Pasted Tests Into One Dataset

**Impact: HIGH (A dozen copies of one check cost a dozen names, a dozen edits on every change, and still miss the next route)**

The most common AI-suite shape: the same three lines written once per feature, differing only by a URL, a role or a number. Access checks are the usual case ("a guest is sent to login", "a customer gets 403 on the admin page"). Each copy lives in a different file, so nobody sees there are a dozen of them. One dataset keeps every case and makes the gap visible.

## Incorrect

```php
// ❌ tests/Feature/Wallet/WalletPageTest.php
it('turns a guest away', function () {
    $this->get('/wallet')->assertRedirect('/login');
});

// ❌ tests/Feature/Orders/OrdersPageTest.php
it('asks a guest to sign in', function () {
    $this->get('/orders')->assertRedirect('/login');
});

// ❌ ... ten more files, each with the same two lines and a different name
```

**Why it's slop:**
- The behaviour under test is the `auth` middleware group, once; the copies test it a dozen times
- Adding a route means remembering to add one more copy; the dataset makes the list the thing you edit

## Correct

```php
// ✅ tests/Feature/Auth/GuestAccessTest.php — one place, every page
it('sends a guest to sign in', function (string $uri) {
    $this->get($uri)->assertRedirect('/login');
})->with([
    'wallet'  => '/wallet',
    'orders'  => '/orders',
    'rewards' => '/rewards',
]);

// ✅ Or, stronger: every route in the member group, so a new route is covered without editing the test
it('puts every member route behind sign-in', function () {
    $member = collect(Route::getRoutes())->filter(fn ($r) => str_starts_with($r->getName() ?? '', 'member.'));
    expect($member)->not->toBeEmpty();   // a renamed prefix must not make this pass on zero routes

    // Resolved middleware (groups and aliases expanded), matched by class, not by name
    $open = $member->reject(fn ($r) => collect(app('router')->gatherRouteMiddleware($r))
        ->contains(fn ($m) => is_string($m) && is_a(explode(':', $m)[0], \Illuminate\Auth\Middleware\Authenticate::class, true)));

    expect($open->map->getName()->values()->all())->toBe([]);
});
```

**Why it's better:**
- Every case from the copies survives as a dataset row, so the mutation gate passes
- The route-list version fails on the day someone adds an unprotected route, which no copy ever did

## When the gate cannot see it

The behaviour of a guest check is Laravel's `Authenticate` middleware (in `vendor/`) and your route files; neither is mutated, so `mutate-gate` has nothing to compare. The evidence for the merge is the URI list: every URI the old copies requested is a row in the dataset, and the route-inventory test (if you add it) is not empty.

```bash
# URIs the copies requested, then the dataset rows: the second list must contain the first
grep -rhoE -e "->get\('[^']+'\)->assertRedirect\('/login'\)" tests | grep -oE "'/[^']*'" | sort -u
```

The scanner only groups bodies that are identical once strings and numbers are blanked. Copies that build their user differently ("an editor / an owner / an auditor can open /admin/reports", one factory call each) are the same check with a different actor, and are a MERGE into an actor dataset too; find them by reading the folder, not by the scan.

## Verdict

MERGE. Keep every distinct input as a row (never drop a row to "simplify"): route files are not mutated, so the mutation gate cannot notice a dropped route. Diff the old URIs against the dataset rows, then run `mutate-gate` on the middleware or policy class.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/same-shape groups/,/^$/p'   # groups of identical bodies, strings and numbers blanked
```

Reference: [Pest — Datasets](https://pestphp.com/docs/datasets) · Internal: [`redundant-coverage-subset`](rules/redundant-coverage-subset.md), [`gate-authoring-four-questions`](rules/gate-authoring-four-questions.md)

---

## Do Not Assert the Value You Just Set

**Impact: HIGH (A test that creates a row with status 'paid' and asserts the status is 'paid' tests the factory)**

The arrange step writes a value, the act step does nothing to it, and the assert step reads it back. It looks like a test because it has all three parts, but no application code ran between the write and the read. Common forms: assert the factory's attributes, assert the request payload echoed in the database row the controller just copied, assert a mock's return value.

## Incorrect

```php
// ❌ Reads back what the arrange step wrote
it('creates a paid order', function () {
    $order = Order::factory()->create(['status' => 'paid', 'total' => '50.00']);

    expect($order->status)->toBe('paid')
        ->and($order->total)->toBe('50.00');
});

// ❌ Asserts the stub's own answer
it('gets the rate', function () {
    $rates = Mockery::mock(RateProvider::class);
    $rates->shouldReceive('rate')->andReturn('0.92');

    expect($rates->rate('EUR'))->toBe('0.92');
});
```

**Why it's slop:**
- No line of `app/` changes the outcome; mutation testing reports every mutant in the model as surviving
- The mock test calls the mock

## Correct

```php
// ✅ The app decides the value
it('marks the order paid and stamps the time when the payment succeeds', function () {
    $this->travelTo('2026-11-30 10:00');
    $order = Order::factory()->pending()->create(['total' => '50.00']);

    app(PaymentService::class)->capture($order, gatewayRef: 'ch_1');

    $order->refresh();
    expect($order->status)->toBe(OrderStatus::Paid)
        ->and($order->paid_at->toDateTimeString())->toBe('2026-11-30 10:00:00');
});

// ✅ The stub is input; the assertion is on what your code did with it
it('converts the price at the provider rate, rounded to the cent', function () {
    $this->mock(RateProvider::class)->shouldReceive('rate')->with('EUR')->andReturn('0.9234');

    expect(app(PriceConverter::class)->toLocal('10.00', 'EUR'))->toBe('9.23');
});
```

**Why it's better:**
- The asserted values are produced by `PaymentService` and `PriceConverter`, so their mutants die
- The fixture values stay as inputs, not as answers

## Verdict

STRENGTHEN by putting the real act step in (usually what the test name promised). DELETE when the act step already has a test (holder).

## Detection

```bash
# Values written in arrange and read back unchanged: review by hand; mutation survivors in the model confirm it
bash $TEST_SLOP/scripts/mutate-gate.sh baseline 'App\Models\Order' tests/Feature/Orders    # untested mutants in the model are the leads
```

Reference: [Infection — Mutation testing explained](https://infection.github.io/guide/) · Internal: [`circular-mock-is-the-behaviour`](rules/circular-mock-is-the-behaviour.md), [`redundant-framework-behaviour`](rules/redundant-framework-behaviour.md)

---

## Every Test Asserts Something It Could Get Wrong

**Impact: HIGH (A test with no assertion passes whenever the code does not throw, which is almost always)**

"It runs the import", "it handles the webhook", "it processes the queue": the body calls the code and ends. PHPUnit marks such a test *risky* only when it makes no assertion at all, and many suites silence that. Before acting, rule out the false positives the scanner already skips: `->throws()`, `expectException()`, mock expectations (`shouldReceive`, `shouldNotHaveReceived`), artisan `expectsOutput`, Playwright `waitForURL`, and helpers named `assert*`/`expect*`.

## Incorrect

```php
// ❌ Green as long as nothing throws
it('processes the payment webhook', function () {
    $this->postJson('/webhooks/payments', ['id' => 'evt_1', 'status' => 'paid']);
});

it('runs the nightly import', function () {
    $this->artisan('import:products');
});
```

**Why it's slop:**
- The webhook test passes when the controller ignores the payload, and when it answers 500 (no status check)
- The import passes when it imports nothing

## Correct

```php
// ✅ The effect, and the response the sender relies on
it('marks the order paid when the payment webhook says paid', function () {
    $order = Order::factory()->pending()->create(['payment_ref' => 'evt_1']);

    $this->postJson('/webhooks/payments', ['id' => 'evt_1', 'status' => 'paid'])->assertNoContent();

    expect($order->fresh()->status)->toBe(OrderStatus::Paid);
});

it('imports each product in the feed once', function () {
    Http::fake(['feed.example.test/*' => Http::response([['sku' => 'A1'], ['sku' => 'B2']])]);

    $this->artisan('import:products')->assertSuccessful();
    $this->artisan('import:products')->assertSuccessful();

    expect(Product::pluck('sku')->sort()->values()->all())->toBe(['A1', 'B2']);
});
```

**Why it's better:**
- Each test names the effect it protects, so mutants that drop the effect die
- Running the import twice turns "idempotent" from a hope into a check

## Verdict

STRENGTHEN (almost always: the test was written for a reason, it just never checked it). DELETE only when the same call is asserted elsewhere (holder).

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## no-assertion/,/^$/p'
# PHPUnit: do not hide risky tests
grep -n "beStrictAboutTestsThatDoNotTestAnything" phpunit.xml   # should not be "false"
```

Reference: [PHPUnit — Risky tests](https://docs.phpunit.de/en/12.5/risky-tests.html) · Internal: [`weak-status-only`](rules/weak-status-only.md), [`weak-type-only`](rules/weak-type-only.md)

---

## A Test Must Not Skip Itself When the Code Breaks

**Impact: HIGH (A test that catches its own failure and marks itself skipped reports green on the exact day the feature breaks)**

When an agent cannot make a test pass in the test environment (SQLite instead of MySQL, a missing extension, a route that only exists behind a flag), it often wraps the body in `try { … } catch { markTestSkipped() }` or adds `->skip(fn () => …)`. The suite turns green and nobody notices that the test has not run in months. A skip must be visible and for a reason outside the code under test; otherwise, fix the environment or delete the test.

## Incorrect

```php
// ❌ Any query error, including a real bug, becomes a skip
test('analytics returns the overview', function () {
    try {
        $data = app(AnalyticsService::class)->overview();
        expect($data)->toHaveKey('totalRevenue');
    } catch (QueryException $e) {
        $this->markTestSkipped('MySQL-specific SQL not supported on SQLite');
    }
});

// ❌ Skips forever once the route is renamed
it('opens the beta reports page', function () { /* ... */ })
    ->skip(fn () => ! Route::has('reports.beta'), 'no beta reports route');
```

**Why it's slop:**
- A typo in the SQL throws `QueryException` too, so the bug is reported as "skipped"
- Renaming the route turns the test off instead of red

## Correct

```php
// ✅ Run it where it can run: a MySQL group in CI, skipped by an explicit, environment-only check
test('analytics returns the overview totals', function () {
    Sale::factory()->count(2)->create(['amount' => '10.00']);

    expect(app(AnalyticsService::class)->overview())
        ->toMatchArray(['totalRevenue' => '20.00', 'totalOrders' => 2]);
})->group('mysql')
  ->skip(fn () => DB::connection()->getDriverName() !== 'mysql', 'needs MySQL; run with --group=mysql in CI');

// ✅ A feature behind a switch: test both states instead of skipping one
it('opens the beta reports page when the flag is on and 404s when it is off', function () {
    Feature::activateForEveryone('beta-reports');      // Laravel Pennant
    $this->actingAs($this->user)->get(route('reports.beta'))->assertOk();

    Feature::deactivateForEveryone('beta-reports');
    $this->actingAs($this->user)->get(route('reports.beta'))->assertNotFound();
});
```

**Why it's better:**
- The skip condition is the environment, never the outcome of the code
- `route('reports.beta')` throws if the route is renamed, so the test goes red instead of quiet

## Verdict

STRENGTHEN (make it run, or make the skip depend on the environment only). DELETE if the feature is gone (`dead-removed-feature`). A skip older than a month without an owner is `dead-long-skipped`.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## skipped/,/^$/p'
grep -rnB3 "markTestSkipped" tests | grep -E "catch \(" # skips inside a catch
vendor/bin/pest --list-tests | wc -l; vendor/bin/pest 2>&1 | grep -E "skipped"   # how many never run
```

Reference: [Pest — Skipping Tests](https://pestphp.com/docs/skipping-tests) · Internal: [`dead-long-skipped`](rules/dead-long-skipped.md), [`weak-no-assertion`](rules/weak-no-assertion.md)

---

## A 200 Is Not a Test of the Page

**Impact: HIGH (A page test that checks only the status passes with an empty list, wrong totals and another user's data)**

`->assertOk()` proves the route exists, the middleware let the user in and nothing threw. It says nothing about what the user sees. AI suites are full of "admin can view the report" tests that would stay green if the report showed zero rows or another branch's numbers. A 403, 404 or redirect check is different: there the status *is* the behaviour (access control), and the scanner does not flag those.

## Incorrect

```php
// ❌ Green with an empty, wrong or leaking page
it('admin can view the sales report', function () {
    $this->actingAs(User::factory()->admin()->create())
        ->get('/admin/reports/sales')
        ->assertOk();
});
```

**Why it's slop:**
- The report's job is its numbers and its scope; neither is checked
- Mutating the query (drop a `where`, change `sum` to `count`) leaves it green

## Correct

```php
// ✅ The status plus what the page is for
it('shows the admin the sales of their own branch only, totalled', function () {
    $branch = Branch::factory()->create();
    Sale::factory()->for($branch)->count(2)->create(['amount' => '50.00']);
    Sale::factory()->create(['amount' => '999.00']);   // another branch

    $this->actingAs(User::factory()->admin($branch)->create())
        ->get('/admin/reports/sales')
        ->assertOk()
        ->assertInertia(fn ($page) => $page
            ->component('Admin/Reports/Sales')
            ->where('totals.count', 2)
            ->where('totals.amount', '100.00'));
});
```

```ts
// ✅ Playwright: assert the content, not just that navigation finished
await page.goto('/admin/reports/sales');
await expect(page.getByRole('cell', { name: '100.00' })).toBeVisible();
```

**Why it's better:**
- The other-branch row makes the scope part of the test: a missing `where` turns it red
- The totals turn `sum`/`count` mutants red

## When the 200 is the behaviour

Keep a status-only test when the status is exactly what it protects:

- **A crash regression.** "Opens the dashboard with two pending transfers" was written after that page threw (an N+1 guard, a lazy-loading violation, a null relation). The 200 proves the crash is gone; the test name or a comment should say which crash.
- **The allowed side of a gate.** "A paid plan may export" next to "a free plan gets 403", or "an editor may open the settings page" next to "a viewer gets 403". The pair is the rule; deleting the allowed side lets the gate close for everyone.

Those are KEEP. If several of them differ only by the actor or the version, MERGE them into one dataset of actors or versions.

## Verdict

STRENGTHEN when nothing else checks the page's content. DELETE only when another test opens the same page as the same role and checks its content (holder required); a pure "can open" test for a role that a dataset access test covers is a MERGE into that dataset.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## status-only/,/^$/p'
```

Reference: [Laravel — HTTP Tests](https://laravel.com/docs/13.x/http-tests) · [Playwright — Assertions](https://playwright.dev/docs/test-assertions) · Internal: [`weak-no-assertion`](rules/weak-no-assertion.md), [`redundant-same-shape-dataset`](rules/redundant-same-shape-dataset.md)

---

## Check the Value, Not Just Its Type

**Impact: HIGH (`toBeInstanceOf`, `toBeArray` and `not->toBeNull` pass for every wrong value of the right type)**

A type check is what an agent writes when it does not know the right answer: "it returns a collection", "the result is not null", "it resolves the service". With PHP 8 return types and PHPStan, most of these are already guaranteed before the test runs. The value is the behaviour.

## Incorrect

```php
// ❌ Every wrong answer of the right type passes
it('returns the monthly summary', function () {
    $summary = app(ReportService::class)->monthly(2026, 11);

    expect($summary)->toBeArray()->not->toBeEmpty();
});

it('resolves the sms gateway', function () {
    expect(app(SmsGateway::class))->toBeInstanceOf(SmsGateway::class);
});
```

**Why it's slop:**
- The summary test passes with last month's numbers, or with `['error' => true]`
- The container test asserts what the type system already promised

## Correct

```php
// ✅ Known input, exact output
it('totals November only', function () {
    Sale::factory()->create(['amount' => '10.00', 'sold_at' => '2026-11-03']);
    Sale::factory()->create(['amount' => '99.00', 'sold_at' => '2026-10-31']);

    expect(app(ReportService::class)->monthly(2026, 11))
        ->toMatchArray(['count' => 1, 'amount' => '10.00']);
});

// ✅ The binding that is a decision: which gateway in which environment
it('uses the log gateway outside production', function () {
    config(['services.sms.driver' => 'log']);

    expect(app(SmsGateway::class))->toBeInstanceOf(LogSmsGateway::class);
});
```

**Why it's better:**
- The October row makes the date range part of the test
- The container test now checks a choice (driver → class) instead of the interface

## Verdict

STRENGTHEN to the exact value. DELETE when the type check is a duplicate of a typed return (`: array`) and another test checks the value (holder).

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## type-only/,/^$/p'
```

Reference: [Pest — Expectations](https://pestphp.com/docs/expectations) · Internal: [`weak-no-assertion`](rules/weak-no-assertion.md), [`redundant-framework-behaviour`](rules/redundant-framework-behaviour.md)

---

## Write the Expected Answer, Not the Formula

**Impact: HIGH (When the test computes its expected value the way the code does, a wrong formula passes on both sides)**

The agent reads the method, sees `seats * rate * months`, and writes `expect($total)->toBe($seats * $rate * $months)`. Both sides are the same expression, so the test checks `x === x`. Worse, the test often calls the app's own helper or constant to build the expected value (`Fee::RATE`, `Money::round()`), so changing the constant changes both sides. A real expected value is a literal someone worked out from the rule: by hand, from a spreadsheet, or from the spec. This rule goes deeper than `code-slop`'s `test-mirror-implementation` on the PHP money cases.

## Incorrect

```php
// ❌ The same formula on both sides
it('computes the monthly fee', function () {
    $plan = Plan::factory()->create(['seats' => 10, 'rate' => '0.30']);

    expect($plan->monthlyFee())->toBe(round(10 * 0.30 * (1 + Fee::TAX), 2));
});

// ❌ The expected value comes from the class under test
it('totals the cart', function () {
    $cart = Cart::factory()->withItems(['19.90', '5.10'])->create();

    expect($cart->total())->toBe($cart->items->sum('price'));
});
```

**Why it's slop:**
- If `Fee::TAX` is wrong, or the rounding is wrong, the expected value is wrong in the same way
- `items->sum('price')` is the implementation; the test cannot disagree with it

## Correct

```php
// ✅ Worked answers, with the rule in the row name
it('charges the monthly fee with tax, rounded to the cent', function (int $seats, string $rate, string $fee) {
    $plan = Plan::factory()->create(['seats' => $seats, 'rate' => $rate]);

    expect($plan->monthlyFee())->toBe($fee);
})->with([
    '10 seats at 0.30 + 6% tax' => [10, '0.30', '3.18'],
    '0.3445 rounds to 0.34' => [1, '0.325', '0.34'],
    '0.3975 rounds to 0.40' => [1, '0.375', '0.40'],
    'zero seats'            => [0, '0.30', '0.00'],
]);

it('totals the cart', function () {
    $cart = Cart::factory()->withItems(['19.90', '5.10'])->create();

    expect($cart->total())->toBe('25.00');
});
```

**Why it's better:**
- A wrong tax constant fails `'3.18'`; truncating instead of rounding fails `'0.40'` (0.3975 would become 0.39)
- The row names document the rule for the next reader

## Verdict

STRENGTHEN (replace the computed side with literals). On money, ledger and payout code this is always worth doing; the rule is protected (`keep-protected-contracts`).

## Detection

```bash
# Expected values built from app constants or arithmetic
grep -rnE "toBe\([^)'\"]*([*/+]|-[^>])[^)]*\)|assert(Same|Equals)\([^,'\"]*([*/+]|-[^>])" tests | head   # "-[^>]" skips ->
grep -rnE "toBe\([A-Z]\w+::[A-Z_]+" tests | head          # expected = an app constant
```

Reference: [Infection — Mutation testing guide](https://infection.github.io/guide/) · Internal: [`circular-mock-is-the-behaviour`](rules/circular-mock-is-the-behaviour.md), [`gate-mutation-before-delete`](rules/gate-mutation-before-delete.md)

---

## Do Not Mock the Thing You Are Testing

**Impact: HIGH (When the mock performs the behaviour, the test passes with the real code deleted)**

An agent that cannot get the setup right mocks its way past it, and sometimes mocks the very method the test is about: a partial mock of the service with `calculate()` stubbed, a `vi.mock` of the module whose function is asserted, a fake repository that returns the answer the test expects. Mock the edges you do not own (HTTP, the clock, a payment gateway), never the unit under test. `code-slop`'s `test-mock-everything` covers the general overuse; this rule is the circular case.

## Incorrect

```php
// ❌ The method under test is stubbed
it('applies the member discount', function () {
    $pricing = Mockery::mock(PricingService::class)->makePartial();
    $pricing->shouldReceive('discountFor')->andReturn('5.00');

    expect($pricing->priceFor(Member::factory()->create(), '50.00'))->toBe('45.00');
});
```

```ts
// ❌ The module under test is mocked, then asserted
vi.mock('./total', () => ({ total: () => 25 }));
import { total } from './total';

it('totals the cart', () => {
  expect(total([19.9, 5.1])).toBe(25);
});
```

**Why it's slop:**
- `discountFor` is the discount rule; with it stubbed, the test checks one subtraction
- The TS test asserts the mock's own return value: delete `total.ts`'s body and it stays green

## Correct

```php
// ✅ Real service; only the edge it does not own is faked
it('gives a premium member 10% off', function () {
    $member = Member::factory()->tier('premium')->create();

    expect(app(PricingService::class)->priceFor($member, '50.00'))->toBe('45.00');
});

it('prices in the local currency at the provider rate', function () {
    Http::fake(['rates.example.test/*' => Http::response(['EUR' => '0.92'])]);

    expect(app(PricingService::class)->localPrice('10.00', 'EUR'))->toBe('9.20');
});
```

```ts
// ✅ Import the real function
import { total } from './total';

it('totals the cart to the cent', () => {
  expect(total(['19.90', '5.10'])).toBe('25.00');
});
```

**Why it's better:**
- The discount and total rules run for real, so their mutants die
- The only fake is the network, which the test does not own

## Verdict

STRENGTHEN (remove the mock of the unit, fake only the edge). If the test cannot run without mocking its own subject, it is testing nothing: DELETE with a holder, or rewrite through the public path.

## Detection

```bash
grep -rnE "makePartial\(\)|partialMock\(" tests | head
grep -rnE "vi\.mock\('\./|jest\.mock\('\./" --include=*.test.* -r . | head   # mocks of a sibling module
```

Reference: [Laravel — Mocking](https://laravel.com/docs/13.x/mocking) · [Google Testing Blog — Change-detector tests](https://testing.googleblog.com/2015/01/testing-on-toilet-change-detector-tests.html) · Internal: [`weak-asserts-the-fixture`](rules/weak-asserts-the-fixture.md), [`brittle-implementation-calls`](rules/brittle-implementation-calls.md)

---

## Never Edit a Test to Match Changed Code Without a Reason

**Impact: HIGH (An agent that 'fixes' a red test by changing its expected value ratifies the bug the test just caught)**

The most expensive failure in an AI-maintained suite. The agent changes code, a test goes red, and the fastest way to green is to change the test's expected value to whatever the code now returns. The test was doing its job; now it guards the bug. Practitioners running large pruning campaigns name this as the main way agent-maintained tests lose their value. A red test is a question: did the rule change (then the test changes with a reason), or did the code break (then the code changes)?

## Incorrect

```diff
 it('charges the late fee after 7 days', function () {
     $invoice = Invoice::factory()->dueDaysAgo(8)->create(['amount' => '100.00']);

-    expect($invoice->lateFee())->toBe('5.00');
+    expect($invoice->lateFee())->toBe('0.00');   // updated to match new behaviour
 });
```

**Why it's slop:**
- "Updated to match new behaviour" names no rule; the code change was a refactor that broke the day count
- The diff passes review because it is one line in a test file

## Correct

```diff
 // ✅ The rule really changed: the test says so and keeps the boundary
-it('charges the late fee after 7 days', function () {
-    $invoice = Invoice::factory()->dueDaysAgo(8)->create(['amount' => '100.00']);
-
-    expect($invoice->lateFee())->toBe('5.00');
-});
+// Late fee from day 15 (finance, 30 Nov 2026; was day 8).
+it('charges the late fee from day 15, not before', function (int $days, string $fee) {
+    $invoice = Invoice::factory()->dueDaysAgo($days)->create(['amount' => '100.00']);
+
+    expect($invoice->lateFee())->toBe($fee);
+})->with([[14, '0.00'], [15, '5.00']]);
```

```text
✅ Or the rule did not change: the test stays, the code is fixed, and the commit says
   "fix(invoice): late-fee day count off by one after the due-date refactor"
```

**Why it's better:**
- An expected-value change in a test always comes with the rule change and who made it
- The boundary row keeps the new rule as checked as the old one was

## Verdict

Not a pruning verdict: a review rule for every diff. In a campaign, any test whose expected value changed in the same commit as the code it covers is re-read before anything else.

## Detection

```bash
# Commits that change app code and the expected values of its tests together
git log -p --since=3.months -- tests | grep -nE "^[-+].*(toBe|assertSame|assertEquals)\(" | head -40
git log --format='%h %s' --since=3.months -- tests | grep -iE "match|update.*test|fix.*test" | head
```

Reference: [explainx — OpenClaw test-audit (agents rewriting tests to match code)](https://explainx.ai/blog/openclaw-test-audit-skill-deleted-400k-lines-tests-2026) · Internal: [`circular-expected-from-formula`](rules/circular-expected-from-formula.md), [`gate-authoring-four-questions`](rules/gate-authoring-four-questions.md)

---

## Assert the Translation Key or the Data, Not the Sentence

**Impact: MEDIUM (Pinning a full sentence from the lang file breaks the test on every wording change and checks nothing about the logic)**

`assertSee('Your withdrawal of $50.00 is on its way and should arrive in 1-3 working days.')` fails when someone fixes a typo, although nothing about the feature changed. The logic is which message was chosen and which values went into it. Wording belongs to the dictionary and its own checks (every key in every language, matching placeholders), not to feature tests.

Exception: a test whose *subject* is the wording (a legal clause that must read exactly so, a product name that must never be translated) keeps the sentence, once, in one place.

## Incorrect

```php
// ❌ The whole sentence, copied from en.json
it('tells the member the withdrawal is on its way', function () {
    $this->actingAs($this->member)->post('/withdrawals', ['amount' => '50.00'])
        ->assertSessionHas('success', 'Your withdrawal of $50.00 is on its way and should arrive in 1-3 working days.');
});
```

**Why it's slop:**
- A copy edit in `en.json` turns a working feature red
- The assertion is on English only; the French string can be missing and this passes

## Correct

```php
// ✅ The key chosen and the values given to it
it('tells the member the withdrawal is on its way, with the amount', function () {
    $this->actingAs($this->member)->post('/withdrawals', ['amount' => '50.00'])
        ->assertSessionHas('success', __('withdrawal.on_its_way', ['amount' => '$50.00']));
});

// ✅ The dictionary checked once, for every key and language (a separate test)
it('has every key in every language with the same placeholders', function () {
    $en = json_decode(file_get_contents(lang_path('en.json')), true);
    $fr = json_decode(file_get_contents(lang_path('fr.json')), true);

    expect(array_keys($fr))->toEqualCanonicalizing(array_keys($en));
    foreach ($en as $key => $text) {
        preg_match_all('/:\w+/', $text, $a);
        preg_match_all('/:\w+/', $fr[$key], $b);
        expect($b[0])->toEqualCanonicalizing($a[0], $key);
    }
});
```

**Why it's better:**
- The feature test fails if the wrong message or the wrong amount is used, and never on a copy edit
- Missing translations are caught for every key, not for the few sentences someone pinned

## Verdict

STRENGTHEN (swap the literal for `__('key', [...])` or a data assertion). Keep the literal only when the wording is the subject, and then once.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## exact-copy/,/^$/p'    # literals that also appear in lang/*.json
```

Reference: [Laravel — Localization](https://laravel.com/docs/13.x/localization) · Internal: [`brittle-source-grep`](rules/brittle-source-grep.md)

---

## Assert Outcomes, Not Which Internal Methods Were Called

**Impact: MEDIUM (Expecting exact internal calls locks the implementation in place: every refactor breaks the test, no bug does)**

`shouldReceive('loadRates')->once()`, `shouldReceive('applyDiscount')->with(...)` on your own collaborators, or calling a private method through reflection: the test now describes *how* the code works today. Merge two methods, cache a call, reorder steps, and it goes red while the result is identical. Call expectations are right at the edges you do not own (a gateway charged once, a mail sent, a job dispatched), where the call *is* the outcome.

## Incorrect

```php
// ❌ The internal steps, in order
it('checks out the cart', function () {
    $pricing = Mockery::mock(PricingService::class);
    $pricing->shouldReceive('loadRates')->once()->ordered();
    $pricing->shouldReceive('applyDiscount')->once()->ordered()->andReturn('45.00');
    app()->instance(PricingService::class, $pricing);

    app(CheckoutService::class)->checkout($this->cart);
});

// ❌ A private method through reflection
it('rounds in the helper', function () {
    $m = new ReflectionMethod(CheckoutService::class, 'roundCents');

    expect($m->invoke(app(CheckoutService::class), '0.335'))->toBe('0.34');
});
```

**Why it's slop:**
- Caching `loadRates` or folding it into `applyDiscount` breaks the test; charging the wrong amount does not
- The private helper's test survives deleting the only caller

## Correct

```php
// ✅ What the customer and the gateway see
it('charges the discounted total once and records the order', function () {
    $gateway = $this->mock(PaymentGateway::class);   // an edge we do not own: the call is the outcome
    $gateway->shouldReceive('charge')->once()->with('45.00', 'tok_1')->andReturn('ch_1');

    $order = app(CheckoutService::class)->checkout($this->cartWorth('50.00'), token: 'tok_1');

    expect($order->total)->toBe('45.00')->and($order->gateway_ref)->toBe('ch_1');
});

// ✅ The rounding through the public path
it('rounds the total to the cent, half up', function () {
    expect(app(CheckoutService::class)->checkout($this->cartWorth('0.335'))->total)->toBe('0.34');
});
```

**Why it's better:**
- Internals can be refactored freely; the test fails only when the amount or the charge is wrong
- The private helper is covered by the behaviour that uses it

## Verdict

STRENGTHEN (move the assertion to the outcome). DELETE a reflection test when a public-path test covers the helper (holder + mutation gate).

## Detection

```bash
grep -rnE "ReflectionMethod|ReflectionProperty|setAccessible\(true\)" tests | head
grep -rnE -e "->ordered\(\)|shouldReceive\('[a-z]\w+'\)->once\(\)" tests | head   # then check: own class or an edge?
```

Reference: [Google Testing Blog — Prefer testing public APIs over implementation-detail classes](https://testing.googleblog.com/2015/01/testing-on-toilet-prefer-testing-public.html) · Internal: [`circular-mock-is-the-behaviour`](rules/circular-mock-is-the-behaviour.md)

---

## Do Not Assert Details the Rule Does Not Care About

**Impact: MEDIUM (Exact ids, array order, timestamps and whole payloads make tests fail on harmless changes and hide what they check)**

`assertExactJson` on a 40-field payload, `toBe([1, 2, 3])` on ids from auto-increment, `toBe('2026-11-30 10:00:01')` on `now()`, the order of a list the UI sorts anyway. When the test fails, nobody can tell which of the 40 fields mattered. Assert what the rule is about; let the rest vary. Order is asserted only when order is the rule (a sorted report, a queue).

## Incorrect

```php
// ❌ Every field, every id, the order, the timestamp
it('lists the member orders', function () {
    Order::factory()->for($this->member)->count(2)->create();

    $this->actingAs($this->member)->getJson('/api/orders')->assertExactJson([
        'data' => [
            ['id' => 1, 'total' => '10.00', 'status' => 'paid', 'created_at' => '2026-11-30T10:00:00.000000Z', /* 12 more */],
            ['id' => 2, 'total' => '10.00', 'status' => 'paid', 'created_at' => '2026-11-30T10:00:00.000000Z', /* 12 more */],
        ],
    ]);
});
```

**Why it's slop:**
- Adding a field to the resource, running tests in parallel (ids differ), or a slow second breaks it
- The real rules (only my orders, newest first, paginated) are buried or missing

## Correct

```php
// ✅ The rules: scope, order, and the fields the app reads
it('lists only the member orders, newest first', function () {
    $old = Order::factory()->for($this->member)->create(['created_at' => now()->subDay()]);
    $new = Order::factory()->for($this->member)->create();
    Order::factory()->create();   // someone else's

    $this->actingAs($this->member)->getJson('/api/orders')
        ->assertOk()
        ->assertJsonCount(2, 'data')
        ->assertJsonPath('data.0.id', $new->id)
        ->assertJsonPath('data.1.id', $old->id)
        ->assertJsonStructure(['data' => ['*' => ['id', 'total', 'status']]]);
});
```

**Why it's better:**
- The other member's order makes the scope part of the test
- Ids come from the created models, so parallel runs and new fields do not matter

## Verdict

STRENGTHEN (narrow the assertion to the rule, add the missing rule cases). Keep exact payloads only for an external contract a partner parses (`keep-protected-contracts`), and then pin the contract, not the ids and timestamps.

## Detection

```bash
grep -rnc "assertExactJson" tests | sort -t: -k2 -rn | head
grep -rnE "'id' => [0-9]+|toBe\(\[1, ?2" tests | head
```

Reference: [Laravel — HTTP Tests (fluent JSON)](https://laravel.com/docs/13.x/http-tests) · Internal: [`brittle-snapshot`](rules/brittle-snapshot.md), [`dead-flaky`](rules/dead-flaky.md)

---

## A Snapshot Nobody Reads Is Not an Assertion

**Impact: MEDIUM (Snapshots get re-recorded on every diff, so they ratify whatever the code now outputs)**

A snapshot of a whole rendered page, a 300-line JSON or a PDF's text changes on every small edit. The fix is always `--update-snapshots`, nobody reads the diff, and the snapshot has become a record of the current output, bug included. Snapshots earn their place for small, stable outputs that are reviewed (a CLI help text, a generated SQL string). `code-slop`'s `test-snapshot-abuse` covers the UI side; this rule covers the pruning verdict.

## Incorrect

```ts
// ❌ The whole page, re-recorded on every change
it('renders the order page', () => {
  const { container } = render(<OrderPage order={order} />);
  expect(container).toMatchSnapshot();
});
```

```php
// ❌ A whole response body as a snapshot
it('exports the report', function () {
    expect($this->get('/reports/export')->getContent())->toMatchSnapshot();
});
```

## Correct

```ts
// ✅ What the page must show
it('shows the total and the paid badge', () => {
  render(<OrderPage order={{ ...order, total: '45.00', status: 'paid' }} />);
  expect(screen.getByText('45.00')).toBeInTheDocument();
  expect(screen.getByRole('status')).toHaveTextContent(/paid/i);
});
```

```php
// ✅ The export's contract: header and one known row
it('exports the header and one row per sale', function () {
    Sale::factory()->create(['ref' => 'S-1', 'amount' => '10.00']);

    $rows = array_map('str_getcsv', explode("\n", trim($this->get('/reports/export')->streamedContent())));

    expect($rows[0])->toBe(['ref', 'amount'])->and($rows[1])->toBe(['S-1', '10.00']);
});
```

**Why it's better:**
- A failure names the broken fact, not a 300-line diff
- Harmless markup changes do not need a re-record

## Verdict

STRENGTHEN (replace with the 2–5 facts that matter). DELETE a page snapshot when behaviour tests cover the page (holder). Keep small reviewed snapshots.

## Detection

```bash
grep -rnE "toMatchSnapshot|toMatchInlineSnapshot|assertMatchesSnapshot" tests resources src 2>/dev/null | wc -l
git log --since=3.months --format=%h -- '**/__snapshots__/**' '**/.pest/snapshots/**' | wc -l   # how often re-recorded
```

Reference: [Vitest — Snapshot](https://vitest.dev/guide/snapshot) · Internal: [`brittle-incidental-detail`](rules/brittle-incidental-detail.md)

---

## Do Not Grep Source Files in Feature Tests

**Impact: MEDIUM (A test that reads a .jsx or .php file as text breaks on a rename and passes when the code is wrong but the string is there)**

`file_get_contents(resource_path('js/Pages/Wallet.jsx'))` followed by `toContain('formatMoney(')` is how an agent "tests" a frontend it cannot run. It is a change-detector: moving the call into a component breaks it, and a commented-out call passes it. There are two honest replacements: test the behaviour (the page props, a component test, a browser test), or, when the rule really is about the source ("no `dd()` in app/", "controllers never use the DB facade"), write it as an architecture test or a lint rule that understands code.

## Incorrect

```php
// ❌ Text search over a component file
it('formats the balance on the wallet page', function () {
    $source = file_get_contents(resource_path('js/Pages/Wallet.jsx'));

    expect($source)->toContain('formatMoney(balance)');
});

// ❌ A code rule written as a grep
it('never dumps in app code', function () {
    foreach (File::allFiles(app_path()) as $file) {
        expect(file_get_contents($file))->not->toContain('dd(');
    }
});
```

**Why it's slop:**
- The first passes with `// formatMoney(balance)` and fails after a harmless extract-component refactor
- The second matches `odd(` and `add(`, and misses `dump(`

## Correct

```php
// ✅ Behaviour: the server sends the formatted value the page shows
it('sends the wallet page the balance formatted as money', function () {
    $member = Member::factory()->withBalance('1234.5')->create();

    $this->actingAs($member)->get('/wallet')
        ->assertInertia(fn ($page) => $page->where('balance.formatted', '$1,234.50'));
});

// ✅ A code rule as an architecture test (Pest arch plugin)
arch('no debugging calls in app code')
    ->expect(['dd', 'dump', 'ray', 'var_dump'])
    ->not->toBeUsed();

arch('controllers do not use the DB facade')
    ->expect('App\Http\Controllers')
    ->not->toUse('Illuminate\Support\Facades\DB');
```

**Why it's better:**
- The behaviour test fails when the user would see the wrong number, wherever the formatting lives
- Arch tests read code as code: function calls and imports, not substrings

## Verdict

STRENGTHEN into a behaviour test, or MOVE into an `arch()` test / lint rule. Keep a text check only for files that are data, not code (a lang JSON, a config list), and say so in the name.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## reads-source/,/^$/p'
```

Reference: [Pest — Architecture Testing](https://pestphp.com/docs/arch-testing) · [Google Testing Blog — Change-detector tests considered harmful](https://testing.googleblog.com/2015/01/testing-on-toilet-change-detector-tests.html) · Internal: [`brittle-copy-pinned`](rules/brittle-copy-pinned.md), [`brittle-implementation-calls`](rules/brittle-implementation-calls.md)

---

## Fix the Cause of a Flaky Test, or Quarantine It

**Impact: MEDIUM (A test that fails one run in ten teaches everyone to re-run red builds, which hides the real failures too)**

Flakiness almost always has one of five causes: the real clock (`now()` crossing midnight or a month end), randomness (`fake()->randomFloat()` hitting an edge), order (a test relying on another's data or a static cache), shared state in parallel runs (the same file path or cache key), or a real network or timer. Retrying hides it. Find the cause, fix it, and if it cannot be fixed today, move it to a quarantine group that does not block merges and has an owner.

## Incorrect

```php
// ❌ Fails on the last day of the month and when the factory rolls 0
it('counts this month sales', function () {
    Sale::factory()->count(3)->create(['amount' => fake()->randomFloat(2, 0, 100)]);

    expect(app(ReportService::class)->thisMonth()['count'])->toBe(3);   // created_at = now(), month may roll
});
```

```ts
// ❌ "Fixed" with retries
test.describe.configure({ retries: 3 });
```

## Correct

```php
// ✅ Fixed clock, fixed values
it('counts this month sales', function () {
    $this->travelTo('2026-11-15 12:00');
    Sale::factory()->count(3)->create(['amount' => '10.00']);
    Sale::factory()->create(['amount' => '10.00', 'created_at' => '2026-10-31 23:59']);

    expect(app(ReportService::class)->thisMonth()['count'])->toBe(3);
});
```

```php
// ✅ When it cannot be fixed today: quarantined, owned, dated
it('renders the PDF with the embedded font', function () { /* ... */ })
    ->group('quarantine');   // owner: payments team, since 2026-11-30, cause: PDF temp dir shared across processes
// CI: vendor/bin/pest --exclude-group=quarantine   (blocking)
//     vendor/bin/pest --group=quarantine           (non-blocking, reported)
```

**Why it's better:**
- The clock and the data are fixed, so the result is the same every run, in any order
- Quarantine keeps the signal without blocking everyone, and the owner and date stop it living forever

## Verdict

STRENGTHEN (fix the cause). Quarantine is a holding state with an owner and a date; a quarantined test older than a month is `dead-long-skipped`.

## Detection

```bash
# Run the folder several times in random order; anything that changes result is flaky
for i in 1 2 3 4 5; do vendor/bin/pest tests/Feature/Reports --order-by=random --parallel 2>&1 | tail -1; done
grep -rnE "fake\(\)->random|rand\(|mt_rand|now\(\)" tests | grep -v travel | head
```

Reference: [Martin Fowler — Eradicating Non-Determinism in Tests](https://martinfowler.com/articles/nonDeterminism.html) · Internal: [`slow-sleep-real-time`](rules/slow-sleep-real-time.md), [`brittle-incidental-detail`](rules/brittle-incidental-detail.md)

---

## Fix or Delete Tests Skipped for More Than a Month

**Impact: MEDIUM (A test skipped with no owner is a deleted test that still looks like coverage)**

`->skip('flaky, fix later')`, `->todo()`, `markTestIncomplete()`, `it.skip(`. Each was meant to be temporary. After a month nobody remembers why, the code it covered has moved on, and un-skipping it now means rewriting it. Treat a skip like a TODO with a deadline: an owner and a date, or a decision.

## Incorrect

```php
// ❌ Skipped since spring, reason gone stale
it('syncs the stock with the warehouse', function () {
    // ...
})->skip('warehouse sandbox down');

it('refunds a partial shipment')->todo();
```

## Correct

```php
// ✅ Either it runs (with the edge faked) ...
it('syncs the stock with the warehouse', function () {
    Http::fake(['warehouse.example.test/*' => Http::response(['A1' => 7])]);

    $this->artisan('stock:sync')->assertSuccessful();

    expect(Product::whereSku('A1')->value('stock'))->toBe(7);
});

// ✅ ... or the gap is an issue, not a test that never runs
// (refund of a partial shipment: tracked in the issue tracker, no ->todo() in the suite)
```

**Why it's better:**
- The skip was hiding a missing fake, not an impossible test
- A `todo()` in the suite reads as coverage in reports; an issue reads as work

## Verdict

STRENGTHEN (make it run) when the behaviour exists; DELETE when it does not (`dead-removed-feature`) or the todo was never written. Skips that depend on the environment only (`weak-silent-skip`) are fine.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## skipped/,/^$/p'
# Age of each skip
grep -rnE -e "->skip\(|->todo\(|markTestSkipped|markTestIncomplete|it\.skip\(|it\.todo\(" tests | cut -d: -f1,2 | \
  while IFS=: read f l; do echo "$(git blame -L $l,$l --date=short -- "$f" | grep -oE '[0-9]{4}-[0-9]{2}-[0-9]{2}') $f:$l"; done | sort
```

Reference: [Pest — Skipping Tests](https://pestphp.com/docs/skipping-tests) · [qa.tech — When to kill a test (disabled for a month or more)](https://qa.tech/blog/when-kill-test-how-prune-test-suite-that-s-slowing) · Internal: [`weak-silent-skip`](rules/weak-silent-skip.md)

---

## Delete Tests for Features That No Longer Exist

**Impact: MEDIUM (Tests kept alive for removed features run, get maintained, and keep dead code paths from being deleted)**

A campaign ended, a payment provider was replaced, a screen was taken off. Its tests often survive: some still pass because the service class was left behind, some were changed to assert the feature is *off*, a few were skipped. The leftover tests are then the only reason the dead code is "used". When a feature is removed in code (route, menu, service), its tests go in the same change, except one test that proves it is really off, if being off matters.

## Incorrect

```php
// ❌ The promotion ended in March; its service and 14 tests are still here
it('gives double points during the spring promotion', function () {
    $this->travelTo('2026-03-10');
    expect(app(SpringPromotion::class)->multiplier())->toBe(2);
});
// ... 13 more, all with travelTo inside the old window
```

**Why it's slop:**
- `SpringPromotion` has no caller left in `app/` except the tests
- Every refactor of the points code has to keep this class compiling

## Correct

```php
// ✅ The class and its tests are deleted together; one test keeps the promise that matters
it('pays normal points after the spring promotion ended', function () {
    $this->travelTo('2026-04-01');

    expect(app(PointsService::class)->multiplierFor($this->member))->toBe(1);
});
```

**Why it's better:**
- The dead class goes, and with it the maintenance
- The one kept test checks the live behaviour, not the dead code

## Verdict

DELETE with the feature. The mutation gate does not apply here (the mutated code itself is removed); instead check that nothing still calls the code (routes, jobs, schedule, views, other services) and keep or add a test that the route or screen is really gone. KEEP one "is off" test when a switch-off must hold (money, access).

## Detection

```bash
# App classes referenced only from tests
for c in $(grep -rhoE "^(final )?class \w+" app | awk '{print $NF}' | sort -u); do
  a=$(grep -rlw "$c" app routes config resources database bootstrap | wc -l); t=$(grep -rlw "$c" tests | wc -l)
  [ "$a" -le 1 ] && [ "$t" -ge 1 ] && echo "$c only in tests ($t files)"
done
# Not proof: Laravel also finds classes by convention (commands, listeners, policies, Livewire/Blade components,
# observers). Check the feature is gone from the UI and routes too before deleting.
```

Reference: [qa.tech — When to kill a test (tests for features that no longer exist)](https://qa.tech/blog/when-kill-test-how-prune-test-suite-that-s-slowing) · Internal: [`dead-long-skipped`](rules/dead-long-skipped.md)

---

## Move Repeated Setup Into Factory States and Helpers

**Impact: MEDIUM (The same twelve setup lines pasted into forty tests turn one schema change into forty edits)**

The arrange block an agent wrote once is copied into every test after it: create the shop, the owner, the plan, the wallet, attach the role, set three settings. When the schema changes, forty tests break for one reason. Worse, a fixture copied with one value changed hides which value the test is about. Put the common world in a factory state or a named helper; leave in the test only the value it is about.

## Incorrect

```php
// ❌ Pasted into every test in the file, one value different in some
it('refunds a paid order', function () {
    $shop = Shop::factory()->create(['currency' => 'EUR']);
    $owner = User::factory()->create();
    $shop->owners()->attach($owner, ['role' => 'owner']);
    config(['refunds.enabled' => true, 'refunds.window_days' => 14]);
    $customer = User::factory()->create();
    $order = Order::factory()->for($shop)->for($customer)->create(['status' => 'paid', 'total' => '50.00', 'paid_at' => now()->subDays(3)]);
    // ... the test
});
```

## Correct

```php
// ✅ tests/Pest.php: a named helper for the common world
function paidOrder(array $attributes = []): Order
{
    config(['refunds.enabled' => true, 'refunds.window_days' => 14]);

    return Order::factory()->forShopWithOwner()->paid()->create($attributes);
}

// ✅ Each test shows only the value it is about
it('refunds a paid order inside the window', function () {
    $order = paidOrder(['paid_at' => now()->subDays(3)]);
    // ...
});

it('refuses a refund after the window', function () {
    $order = paidOrder(['paid_at' => now()->subDays(15)]);
    // ...
});
```

**Why it's better:**
- A schema change is one edit in the factory state
- The difference between the two tests (3 days vs 15) is the only thing visible, which is the rule

## Verdict

Not a deletion reason. Restructure; often it reveals that two "different" tests were the same (`redundant-same-shape-dataset`).

## Detection

```bash
# The most repeated setup lines across tests
grep -rhE "^[[:space:]]+[$][a-zA-Z_]+ = [A-Za-z_]+::factory\(\)" tests | sed 's/^[[:space:]]*//' | sort | uniq -c | sort -rn | head
```

Reference: [Laravel — Database Testing (factory states)](https://laravel.com/docs/13.x/eloquent-factories) · Internal: [`bloat-giant-file`](rules/bloat-giant-file.md), [`slow-heavy-setup`](rules/slow-heavy-setup.md)

---

## Give a 1,000-Line Test File a Structure or Split It

**Impact: MEDIUM (A test file nobody can scroll through collects duplicates, because nobody sees the test that already exists)**

Agents append. A feature's test file grows by one test per change until it is 1,500 lines with sixty `it()` blocks in the order they were written. Nobody reads it end to end, so the next change adds a sixty-first test that duplicates the fourth. Group by rule with `describe()`, or split into one file per area, so the existing test is where the next person looks.

## Incorrect

```text
❌ tests/Feature/CheckoutTest.php   1,500 lines, 60 tests, no describe, setup repeated in 40 of them
```

## Correct

```php
// ✅ tests/Feature/Checkout/PricingTest.php, PaymentTest.php, StockTest.php — or one file with describes:
describe('pricing', function () {
    beforeEach(fn () => $this->cart = Cart::factory()->withItems(['10.00', '5.00'])->create());

    it('totals the items', fn () => expect($this->cart->total())->toBe('15.00'));
    it('applies one discount code only', function () { /* ... */ });
});

describe('payment', function () {
    it('charges the total once', function () { /* ... */ });
    it('releases the stock when the charge fails', function () { /* ... */ });
});
```

**Why it's better:**
- The next pricing test goes next to the other pricing tests, where its duplicate would be visible
- `beforeEach` per group removes the repeated setup (`bloat-copied-setup`)

## Verdict

Not a deletion reason. Restructure in the campaign step for that folder; the scan then shows the duplicates the split made visible.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## Giant files/,$p'
```

Reference: [Pest — Writing tests (describe)](https://pestphp.com/docs/writing-tests) · Internal: [`bloat-copied-setup`](rules/bloat-copied-setup.md), [`redundant-same-shape-dataset`](rules/redundant-same-shape-dataset.md)

---

## Split a Test That Checks Five Rules

**Impact: MEDIUM (An 80-line test that walks a whole flow fails at line 61 and tells you nothing about which rule broke)**

Agents grow one test per feature: open, submit, approve, pay, refund, check the email, all in one body with twenty assertions. When it fails, the name ("handles the order lifecycle") does not say what broke, and every later step is untested until the first is fixed. Split by rule when the steps are independent rules. Keep one walk-through when the *sequence* is the behaviour (a state machine), and then name the steps.

Note: research finds "Eager Test" is a contested smell; length alone is not the problem. The question is whether a failure would point at one rule.

## Incorrect

```php
// ❌ One name, five rules, 80 lines
it('handles the order lifecycle', function () {
    // create, 12 lines ... assert pending
    // pay, 10 lines ... assert paid, assert mail
    // ship, 15 lines ... assert shipped, assert stock
    // refund, 20 lines ... assert refunded, assert balance, assert ledger
    // reorder, 15 lines ... assert new order
});
```

## Correct

```php
// ✅ One rule per test, shared setup in a helper or factory state
it('takes the stock when the order is paid', function () { /* 8 lines */ });
it('emails the receipt once when the order is paid', function () { /* 7 lines */ });
it('refunds to the original payment and writes one ledger line', function () { /* 10 lines */ });

// ✅ The sequence is the rule: one test, steps named in the dataset or the assertions
it('moves an order only forward: pending → paid → shipped → refunded', function () {
    $order = Order::factory()->pending()->create();

    foreach (['pay', 'ship', 'refund'] as $step) {
        app(OrderFlow::class)->{$step}($order);
    }

    expect($order->fresh()->history->pluck('status')->all())->toBe(['pending', 'paid', 'shipped', 'refunded'])
        ->and(fn () => app(OrderFlow::class)->ship($order->fresh()))->toThrow(IllegalTransition::class);
});
```

**Why it's better:**
- A failure names the rule; the other rules still run and report
- The one kept walk-through is short because it checks the sequence, not every side effect

## Verdict

Not a deletion reason. MERGE-split (one test becomes several); run the mutation gate on the classes it covered so no assertion is lost in the split.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . --long 60 | sed -n '/## long/,/^$/p'
```

Reference: [Panichella et al. — Test smells 20 years later (Eager Test contested)](https://link.springer.com/article/10.1007/s10664-022-10207-5) · Internal: [`bloat-copied-setup`](rules/bloat-copied-setup.md), [`bloat-giant-file`](rules/bloat-giant-file.md)

---

## Comments in Tests Say Why, Not What the Next Line Does

**Impact: MEDIUM (A test file that is a third comments buries the assertions and goes stale the first time the code changes)**

Agents narrate tests: `// Arrange: create a user`, `// Act: call the endpoint`, `// Assert: the response is 200`, plus a docblock repeating the test name. Comments that carry information the code cannot are valuable in tests: *why* this edge value, which rule or incident the case comes from, why a fake is needed. Keep those; strip the narration. A project's own useful convention (for example a ticket link on each case) is fine; this rule is only about narration.

## Incorrect

```php
/**
 * Test that a user can withdraw money.
 */
it('lets a user withdraw', function () {
    // Arrange: create a user with a balance
    $user = User::factory()->withBalance('100.00')->create();

    // Act: post the withdrawal request
    $response = $this->actingAs($user)->post('/withdrawals', ['amount' => '40.00']);

    // Assert: the balance went down
    expect($user->fresh()->balance)->toBe('60.00');
});
```

## Correct

```php
it('takes a withdrawal off the balance at once, before it is paid', function () {
    $user = User::factory()->withBalance('100.00')->create();

    $this->actingAs($user)->post('/withdrawals', ['amount' => '40.00']);

    // Held at request time, not at payout: a second request the same day cannot spend it twice.
    expect($user->fresh()->balance)->toBe('60.00');
});
```

**Why it's better:**
- The one comment left says something the code cannot (why the balance drops before payout)
- The name says the rule, so the docblock is not needed

## Verdict

Not a deletion reason. STRENGTHEN-in-place: strip narration, keep reasons, rename the test to the rule. Do it in the same commit as other changes to that file, not as a separate churn commit.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## comment-heavy/,/^$/p'
grep -rnE "^[[:space:]]*// (Arrange|Act|Assert|Given|When|Then)\b" tests | wc -l
```

Reference: Internal: [`code-slop` → `comments-narration`](../code-slop/rules/comments-narration.md), [`bloat-long-test`](rules/bloat-long-test.md)

---

## Build Only the Rows the Test Needs

**Impact: MEDIUM (Seeding the whole database or a 200-row world for each test multiplies suite time for no added checking)**

`$this->seed()` in `beforeEach`, `Model::factory()->count(200)` to "be realistic", a factory that creates five related models nobody asserts on, a unit test that boots the database for a pure function. Each costs milliseconds; across thousands of tests it is the difference between a three-minute and a twenty-minute suite. Find the slow files with the JUnit log, then cut the setup to what the assertion reads.

## Incorrect

```php
// ❌ The whole seeder for one row
beforeEach(fn () => $this->seed());

it('formats the invoice number', function () {
    expect(Invoice::factory()->create(['seq' => 7])->number)->toBe('INV-0007');
});
```

```php
// ❌ A pure function test that boots the app and the database
uses(Tests\TestCase::class, RefreshDatabase::class)->in('Unit');

it('pads the sequence', fn () => expect(InvoiceNumber::format(7))->toBe('INV-0007'));
```

## Correct

```php
// ✅ No database for a pure function: a plain unit test
it('pads the sequence', fn () => expect(InvoiceNumber::format(7))->toBe('INV-0007'));

// ✅ Only what the assertion reads; make() when it does not need to be saved
it('formats the invoice number', function () {
    expect(Invoice::factory()->make(['seq' => 7])->number)->toBe('INV-0007');
});

// ✅ Shared reference data seeded once, in the one place that needs it
beforeEach(fn () => $this->seed(CurrencySeeder::class));
```

**Why it's better:**
- The pure test runs in microseconds and needs no database at all
- `make()` skips the insert; a targeted seeder seeds 3 rows, not 3,000

## Verdict

STRENGTHEN (cut the setup). Never DELETE for speed; measure before and after with the JUnit log.

## Detection

```bash
vendor/bin/pest --parallel --log-junit .test-slop/junit.xml
python3 $TEST_SLOP/scripts/slowest.py .test-slop/junit.xml --top 20
grep -rn "seed()" tests | head; grep -rnE "count\([0-9]{3,}\)" tests | head
```

Reference: [Pest — Optimizing Tests](https://pestphp.com/docs/optimizing-tests) · [Laravel — Database Testing](https://laravel.com/docs/13.x/database-testing) · Internal: [`slow-not-parallel`](rules/slow-not-parallel.md), [`bloat-copied-setup`](rules/bloat-copied-setup.md)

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

Reference: [Pest — Optimizing Tests](https://pestphp.com/docs/optimizing-tests) · Internal: [`slow-heavy-setup`](rules/slow-heavy-setup.md), [`dead-flaky`](rules/dead-flaky.md)

---

## No Test Reaches the Real Network

**Impact: MEDIUM (A real HTTP call makes the test slow, flaky, dependent on someone else's uptime, and sometimes it charges or messages for real)**

One forgotten `Http::fake()` and the test calls the payment provider's sandbox, the SMS gateway or a currency API on every run. It passes until the sandbox is down, the rate limit hits, or the "sandbox" key was a live one. Turn stray requests into failures for the whole suite, then fake per test.

## Incorrect

```php
// ❌ Calls the real rates API
it('converts at today rate', function () {
    expect(app(Rates::class)->usdToEur('10.00'))->not->toBeNull();
});
```

## Correct

```php
// ✅ tests/TestCase.php: every Laravel HTTP client request that is not faked fails the test (Pest and PHPUnit alike)
protected function setUp(): void
{
    parent::setUp();
    Http::preventStrayRequests();
}

// ✅ The test fakes the one call it needs, and checks the value
it('converts at the provider rate', function () {
    Http::fake(['rates.example.test/*' => Http::response(['EUR' => '0.92'])]);

    expect(app(Rates::class)->usdToEur('10.00'))->toBe('9.20');
});
```

```ts
// ✅ Vitest/Jest + MSW: unhandled requests are errors
const server = setupServer(http.get('https://rates.example.test/*', () => HttpResponse.json({ EUR: '0.92' })));
beforeAll(() => server.listen({ onUnhandledRequest: 'error' }));
afterEach(() => server.resetHandlers());   // a test's own handlers do not leak into the next
afterAll(() => server.close());
```

**Why it's better:**
- The suite fails loudly the first time a test would have gone out through `Http::`; code that builds its own Guzzle client or calls `curl_*` is not covered, so fake or wrap it too
- The fake makes the value known, so the test can check it instead of `not->toBeNull()`

## Verdict

STRENGTHEN (add the fake and a real assertion). A test whose only purpose was to "ping" a live service is a monitoring check, not a test: move it out of the suite.

## Detection

```bash
grep -rn "preventStrayRequests" tests/Pest.php tests/TestCase.php    # should exist
grep -rLE "Http::fake|preventStrayRequests" $(grep -rlE "Http::|Guzzle|curl_" tests) 2>/dev/null | head   # HTTP-using tests with no fake
```

Reference: [Laravel — HTTP Client (testing, preventing stray requests)](https://laravel.com/docs/13.x/http-client) · Internal: [`dead-flaky`](rules/dead-flaky.md), [`weak-type-only`](rules/weak-type-only.md)

---

## Fake the Clock and the Sleep

**Impact: MEDIUM (A real sleep costs its full length on every run, and a real clock makes the test depend on when it runs)**

`sleep(2)` to wait for a retry, `usleep()` around a rate limiter, `await new Promise(r => setTimeout(r, 1000))` in a component test, or a test that waits for a real minute to pass a cache TTL. Laravel and the JS runners can move time instead: `travel()`/`travelTo()`, `Sleep::fake()`, `vi.useFakeTimers()`. Slow is never a reason to delete; it is a reason to fake time.

## Incorrect

```php
// ❌ Waits for real
it('retries the gateway after a pause', function () {
    Http::fakeSequence()->pushStatus(503)->push(['ok' => true]);

    app(GatewayClient::class)->send($payload);   // calls sleep(2) between tries

    Http::assertSentCount(2);
});

it('expires the code after five minutes', function () {
    $code = app(OtpService::class)->issue($this->user);
    sleep(301);
    expect(app(OtpService::class)->check($this->user, $code))->toBeFalse();
});
```

```ts
// ❌ A real second per run
it('hides the toast', async () => {
  render(<Toast />);
  await new Promise((r) => setTimeout(r, 1000));
  expect(screen.queryByRole('status')).toBeNull();
});
```

## Correct

```php
// ✅ Laravel's Sleep facade (the client calls Sleep::for(2)->seconds()) and time travel
it('retries the gateway after a two-second pause', function () {
    Sleep::fake();
    Http::fakeSequence()->pushStatus(503)->push(['ok' => true]);

    app(GatewayClient::class)->send($payload);

    Http::assertSentCount(2);
    Sleep::assertSlept(fn ($duration) => (int) $duration->totalSeconds === 2, times: 1);
});

it('expires the code after five minutes, not before', function () {
    $code = app(OtpService::class)->issue($this->user);

    $this->travel(299)->seconds();
    expect(app(OtpService::class)->check($this->user, $code))->toBeTrue();

    $this->travel(2)->seconds();
    expect(app(OtpService::class)->check($this->user, $code))->toBeFalse();
});
```

```ts
// ✅ Fake timers
beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());   // restored even when an assertion fails

it('hides the toast after a second', () => {
  render(<Toast />);
  act(() => { vi.advanceTimersByTime(1000); });
  expect(screen.queryByRole('status')).toBeNull();
});
```

**Why it's better:**
- Milliseconds instead of minutes, and the boundary (299 vs 301 seconds) is now checked
- The app code must use `Sleep::for()` instead of `sleep()` for the fake to work, which is a small, worthwhile change

## Verdict

STRENGTHEN (fake time). Never DELETE for speed.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## sleeps/,/^$/p'
grep -rnE "\bu?sleep\(" app | head      # app code that the tests cannot fake
```

Reference: [Laravel — Helpers (Sleep)](https://laravel.com/docs/13.x/helpers) · [Laravel — Mocking (time)](https://laravel.com/docs/13.x/mocking) · Internal: [`dead-flaky`](rules/dead-flaky.md)
