---
title: Answer Four Questions Before Adding a Test
impact: CRITICAL
impactDescription: "Without a gate on new tests the agent writes one per change and the slop grows back faster than it is pruned"
tags: gate, authoring, prevention, ai-agents, regression-tests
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

Reference: [explainx — OpenClaw test-audit authoring gate](https://explainx.ai/blog/openclaw-test-audit-skill-deleted-400k-lines-tests-2026) · [Kent Beck — Test Desiderata](https://medium.com/@kentbeck_7670/test-desiderata-94150638a4b3) · Internal: [`redundant-same-shape-dataset`](redundant-same-shape-dataset.md), [`circular-rewritten-to-pass`](circular-rewritten-to-pass.md)
