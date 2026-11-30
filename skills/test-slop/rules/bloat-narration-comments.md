---
title: Comments in Tests Say Why, Not What the Next Line Does
impact: MEDIUM
impactDescription: "A test file that is a third comments buries the assertions and goes stale the first time the code changes"
tags: bloat, comments, narration, readability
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

Reference: Internal: [`code-slop` → `comments-narration`](../../code-slop/rules/comments-narration.md), [`bloat-long-test`](bloat-long-test.md)
