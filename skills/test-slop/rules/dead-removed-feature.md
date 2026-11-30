---
title: Delete Tests for Features That No Longer Exist
impact: MEDIUM
impactDescription: "Tests kept alive for removed features run, get maintained, and keep dead code paths from being deleted"
tags: dead, removed-features, dead-code, cleanup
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

Reference: [qa.tech — When to kill a test (tests for features that no longer exist)](https://qa.tech/blog/when-kill-test-how-prune-test-suite-that-s-slowing) · Internal: [`dead-long-skipped`](dead-long-skipped.md)
