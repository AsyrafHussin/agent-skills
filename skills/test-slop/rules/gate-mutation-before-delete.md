---
title: Gate Every Removal on Mutation, Not Coverage
impact: CRITICAL
impactDescription: "Coverage says a line ran; only a mutation run says a test would notice the line being wrong"
tags: gate, mutation-testing, pest, infection, stryker, coverage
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

Reference: [Pest — Mutation Testing](https://pestphp.com/docs/mutation-testing) · [Infection](https://infection.github.io/) · [Stryker](https://stryker-mutator.io/) · [arXiv 2506.02954 — Mutation-guided unit test generation](https://arxiv.org/abs/2506.02954) · Internal: [`gate-evidence-ladder`](gate-evidence-ladder.md)
