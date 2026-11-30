---
title: Turn Copy-Pasted Tests Into One Dataset
impact: HIGH
impactDescription: "A dozen copies of one check cost a dozen names, a dozen edits on every change, and still miss the next route"
tags: redundant, duplication, datasets, pest, access-control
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

Reference: [Pest — Datasets](https://pestphp.com/docs/datasets) · Internal: [`redundant-coverage-subset`](redundant-coverage-subset.md), [`gate-authoring-four-questions`](gate-authoring-four-questions.md)
