---
title: Prove Findings With a Test, Then Fix at the Decision Point
impact: HIGH
impactDescription: Turns a suspected vulnerability into a reproducible failing test that becomes its regression test
tags: security, audit, pest, testing, remediation, verification
---

## Prove Findings With a Test, Then Fix at the Decision Point

**Impact: HIGH (Turns a suspected vulnerability into a reproducible failing test that becomes its regression test)**

## Why It Matters

- **Risk**: A finding argued from reading code alone can be wrong in either direction: a global scope or a middleware you missed already blocks it, or a second route you missed is also open
- **Impact**: False findings waste the owner's time; unproven real ones get dismissed
- **Laravel makes proof cheap**: A feature test with two factory users on the test database shows the boundary failure in a few lines, never touching production

## Rules

1. **Prove on the test database only.** Use factories, fake users and `RefreshDatabase`. Never run proofs against production, staging data, real accounts or paid APIs (fake them with `Http::fake()`, `Mail::fake()`, `Queue::fake()`).
2. **Stop at the minimum result.** Show that user A received user B's record, or that the refund row was created. Do not go further than that.
3. **Try to disprove it before reporting.** Look for a global scope, route model binding scoping (`scopeBindings()`), a policy registered elsewhere, middleware in `bootstrap/app.php`, or a Form Request `authorize()`. When a second agent is available, give it the finding and ask it to disprove it.
4. **Fix at the last trusted decision point.** Put the check where the decision is made (policy, Form Request, scoped query), not in the React page or a wrapper that another route can skip.
5. **Keep the test.** The failing test turns green with the fix and stays as the regression test.
6. **Assert the secure behaviour.** The proof test expects what *should* happen (`assertForbidden()`, status stays `pending`), so it fails today and passes after the fix. If it fails for another reason (a 500, a missing route), that is not the proof: find the reason first; it may be a separate defect.

## Incorrect

```tsx
// "Verified" by hand in the browser, against the shared staging site, with a real customer account
// Fix: hide the "View" button for orders that are not yours
{order.user_id === auth.user.id && <Link href={route('orders.show', order.id)}>View</Link>}
```

The proof used real data and cannot be repeated. The fix only hides a link: `GET /orders/{id}` still returns the order.

## Correct

```php
// tests/Feature/Security/OrderOwnershipTest.php — fails before the fix, passes after
use App\Models\Order;
use App\Models\User;

it('does not show a customer another customer\'s order', function () {
    $owner = User::factory()->create();
    $other = User::factory()->create();
    $order = Order::factory()->for($owner)->create();

    $this->actingAs($other)
        ->get(route('orders.show', $order))
        ->assertForbidden();
});

it('still shows the owner their order', function () {
    $owner = User::factory()->create();
    $order = Order::factory()->for($owner)->create();

    $this->actingAs($owner)
        ->get(route('orders.show', $order))
        ->assertOk();
});
```

```php
// Fix at the decision point: the policy, called by the controller
// app/Policies/OrderPolicy.php
public function view(User $user, Order $order): bool
{
    return $order->user_id === $user->id;
}

// app/Http/Controllers/OrderController.php
public function show(Order $order): Response
{
    Gate::authorize('view', $order);

    return Inertia::render('Orders/Show', ['order' => OrderResource::make($order)]);
}
```

## Why

- **Reproducible**: Anyone can run the test and see the boundary failure; no screenshots or "trust me"
- **Safe**: Factories on the test database prove the issue without touching real users or systems
- **Durable**: The same test guards against the bug coming back, and the allowed-side test keeps the fix from locking out the owner

Reference: [Laravel 13 — HTTP Tests](https://laravel.com/docs/13.x/http-tests) · [Laravel 13 — Authorization: Policies](https://laravel.com/docs/13.x/authorization#creating-policies) · [Pest — Writing Tests](https://pestphp.com/docs/writing-tests) · Internal: `audit-candidate-gate`, `sec-broken-access-control`
