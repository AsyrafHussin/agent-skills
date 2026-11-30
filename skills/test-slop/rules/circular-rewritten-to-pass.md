---
title: Never Edit a Test to Match Changed Code Without a Reason
impact: HIGH
impactDescription: "An agent that 'fixes' a red test by changing its expected value ratifies the bug the test just caught"
tags: circular, regression, agents, review, red-test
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

Reference: [explainx — OpenClaw test-audit (agents rewriting tests to match code)](https://explainx.ai/blog/openclaw-test-audit-skill-deleted-400k-lines-tests-2026) · Internal: [`circular-expected-from-formula`](circular-expected-from-formula.md), [`gate-authoring-four-questions`](gate-authoring-four-questions.md)
