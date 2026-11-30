---
title: Handle Strict Mode Violations
impact: CRITICAL
impactDescription: "prevents test failures from ambiguous selectors"
tags: locators, strict-mode, exact, disambiguation
---

## Handle Strict Mode Violations

**Impact: CRITICAL (prevents test failures from ambiguous selectors)**

Playwright runs in strict mode by default — locators that match multiple elements throw an error. Handle this with `{ exact: true }`, a more specific role, a scoped container, or `filter({ has, hasText, visible })`. The locators guide does not recommend `.first()`, `.last()` or `.nth()`: when the page changes, they silently pick a different element.

## Incorrect

```javascript
// Bad: "Verified" also matches "Unverified"
await page.getByRole('button', { name: 'Verified' }).click();

// Bad: "Order Summary" appears in heading AND breadcrumb
await expect(page.getByText('Order Summary')).toBeVisible();

// Bad: /export/i matches both the "Export" and "Export report" buttons
await page.getByRole('button', { name: /export/i }).click();

// Bad: .first() hides the ambiguity — picks whichever row renders first
await page.getByRole('button', { name: 'View' }).first().click();
```

**Problems:**
- Strict mode throws: "resolved to 2 elements"
- Different elements have the same visible text
- `.first()` keeps passing after a re-order, but now acts on the wrong row

## Correct

```javascript
// Good: exact match prevents substring matching
await page.getByRole('button', { name: 'Verified', exact: true }).click();

// Good: use role to disambiguate heading vs breadcrumb
await expect(page.getByRole('heading', { name: 'Order Summary' })).toBeVisible();

// Good: use the full accessible name
await page.getByRole('button', { name: 'Export report' }).click();

// Good: scope to a landmark or container with a role
await page.getByRole('region', { name: 'Filters' }).getByRole('button', { name: 'Paid' }).click();

// Good: filter rows by what they contain, then act inside the match
await page
  .getByRole('row')
  .filter({ hasText: 'INV-1002' })
  .getByRole('button', { name: 'View' })
  .click();

// Good: filter by a child locator
const paidRow = page.getByRole('row').filter({ has: page.getByRole('cell', { name: 'Paid', exact: true }) });
await expect(paidRow).toHaveCount(1);

// Good: skip hidden duplicates (e.g., a collapsed mobile menu)
// getByRole already ignores hidden elements; getByText and locator() do not
await page.getByText('Invoices').filter({ visible: true }).click();

// Good (1.64+): combine two locators you already have
const dialog = page.getByRole('dialog', { name: 'Edit invoice' });
await page.getByRole('button', { name: 'Save' }).within(dialog).click();
```

**Strategies (in order of preference):**
1. `{ exact: true }` — prevents "Verified" matching "Unverified"
2. A more specific role or full name — `getByRole('heading', ...)`, `{ name: 'Export report' }`
3. Scope to a container — `page.getByRole('region', { name }).getByRole(...)` or `locator.within(container)`
4. `.filter({ hasText })`, `.filter({ has })`, `.filter({ visible: true })` — narrow a list to the one you mean
5. `.first()` / `.nth()` — only when the order itself is what you are testing

Reference: [Playwright Docs — Strictness](https://playwright.dev/docs/locators#strictness) · [Filtering locators](https://playwright.dev/docs/locators#filtering-locators)
