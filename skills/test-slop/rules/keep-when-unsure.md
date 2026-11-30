---
title: When Unsure, Keep the Test and Write the Doubt Down
impact: CRITICAL
impactDescription: "A kept weak test costs seconds; a deleted only-guard costs an incident and the trust in every later prune"
tags: keep, doubt, ledger, review, safety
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

Reference: [qa.tech — When to kill a test (audit with two people, one flow at a time)](https://qa.tech/blog/when-kill-test-how-prune-test-suite-that-s-slowing) · Internal: [`gate-evidence-ladder`](gate-evidence-ladder.md), [`keep-protected-contracts`](keep-protected-contracts.md)
