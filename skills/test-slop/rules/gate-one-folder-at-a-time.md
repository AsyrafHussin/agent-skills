---
title: Prune One Folder at a Time Against a Stated Target
impact: CRITICAL
impactDescription: "A whole-suite prune in one pass cannot be reviewed or reverted, and an eager agent deletes real guards"
tags: gate, campaign, workflow, review, commits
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

Reference: [explainx — OpenClaw test-audit skill (campaign mode, measurable targets)](https://explainx.ai/blog/openclaw-test-audit-skill-deleted-400k-lines-tests-2026) · [qa.tech — When to kill a test](https://qa.tech/blog/when-kill-test-how-prune-test-suite-that-s-slowing) · Internal: [`gate-evidence-ladder`](gate-evidence-ladder.md)
