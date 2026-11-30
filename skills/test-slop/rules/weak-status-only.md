---
title: A 200 Is Not a Test of the Page
impact: HIGH
impactDescription: "A page test that checks only the status passes with an empty list, wrong totals and another user's data"
tags: weak, http, status, inertia, assertions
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

Reference: [Laravel — HTTP Tests](https://laravel.com/docs/13.x/http-tests) · [Playwright — Assertions](https://playwright.dev/docs/test-assertions) · Internal: [`weak-no-assertion`](weak-no-assertion.md), [`redundant-same-shape-dataset`](redundant-same-shape-dataset.md)
