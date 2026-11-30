---
title: Prefer Role-Based Locators
impact: CRITICAL
impactDescription: "test resilience to UI changes"
tags: locators, accessibility, getByRole, best-practice
---

## Prefer Role-Based Locators

**Impact: CRITICAL (test resilience to UI changes)**

Use `getByRole`, `getByText` and `getByLabel` over CSS selectors. Role-based locators mirror how users and assistive technology interact with the page, making tests resilient to refactoring. Test ids (`getByTestId`) are the documented fallback when an element has no usable role or text — not the first choice.

## Incorrect

```javascript
// Bad: CSS selectors break when classes change
await page.locator('.btn-primary').click();
await page.locator('#submit-form').click();
await page.locator('div > form > button:nth-child(2)').click();

// Bad: test id for a button that already has an accessible name
await page.getByTestId('login-button').click();
```

**Problems:**
- CSS classes are styling concerns, not behavior contracts
- Selectors break on every UI redesign
- Tests don't verify accessibility (screen readers can't find `.btn-primary`)
- A test id on a named button hides accessibility regressions: the test still passes if the button loses its label

## Correct

```javascript
// Good: Role-based — mirrors user interaction
await page.getByRole('button', { name: 'Sign In' }).click();
await page.getByRole('tab', { name: 'Network' }).click();
await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible();

// Good: Label-based — matches form field labels
await page.getByLabel('Email').fill('user@example.com');

// Good: Text-based — for non-interactive content
await expect(page.getByText('Welcome back')).toBeVisible();

// Good: Use exact when text is ambiguous
await page.getByRole('button', { name: 'Verified', exact: true }).click();

// Acceptable: test id for an element with no role or stable text (e.g., a chart canvas)
await expect(page.getByTestId('revenue-chart')).toBeVisible();
```

**Priority order (as listed in the Playwright locators guide):**
1. `getByRole` — buttons, tabs, headings, links, checkboxes
2. `getByText` — non-interactive content, with `{ exact: true }` when needed
3. `getByLabel` — form controls with a label (the first choice for inputs)
4. `getByPlaceholder` — inputs with a placeholder but no label
5. `getByAltText` / `getByTitle` — images and elements with a `title`
6. `getByTestId` — when you can't locate by role or text, or the team uses the test-id method
7. CSS / XPath (`locator('#id')`, `locator('.class')`) — last resort for complex DOM structures

Reference: [Playwright Docs — Locators](https://playwright.dev/docs/locators)
