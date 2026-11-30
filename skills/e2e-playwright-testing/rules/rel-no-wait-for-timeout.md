---
title: Never Use Arbitrary waitForTimeout
impact: MEDIUM
impactDescription: "prevents slow and flaky tests"
tags: reliability, waiting, auto-wait, flaky-tests
---

## Never Use Arbitrary waitForTimeout

**Impact: MEDIUM (prevents slow and flaky tests)**

Playwright auto-waits for elements before interacting. Adding `waitForTimeout` is almost always a sign of a missing assertion or incorrect locator strategy.

## Incorrect

```javascript
// Bad: Waiting for toast to appear
await page.getByRole('button', { name: 'Submit' }).click();
await page.waitForTimeout(3000);
await expect(page.getByText('Success')).toBeVisible();

// Bad: Waiting for page transition
await page.getByRole('link', { name: 'Dashboard' }).click();
await page.waitForTimeout(2000);
await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible();

// Bad: Waiting for React re-render, then a one-shot check that never retries
await page.getByLabel('Amount').fill('100');
await page.waitForTimeout(1000);
const isEnabled = await page.getByRole('button', { name: 'Pay' }).isEnabled();
```

**Problems:**
- 3 second wait runs on every test even when page loads in 200ms
- On slow CI, 2 seconds may not be enough — still flaky
- Accumulates across test suite (30 tests x 3s = 90s wasted)
- `isEnabled()` reads the state once; it does not wait for the change

## Correct

```javascript
// Good: Wait for the element directly — auto-retries until visible
await page.getByRole('button', { name: 'Submit' }).click();
await expect(page.getByText('Success')).toBeVisible({ timeout: 8_000 });

// Good: Wait for URL change after navigation
await page.getByRole('link', { name: 'Dashboard' }).click();
await page.waitForURL('**/dashboard');
await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible();

// Good: Wait for button state to change
await page.getByLabel('Amount').fill('100');
await expect(page.getByRole('button', { name: 'Pay' })).toBeEnabled();

// Good: Wait for a network response — start waiting before the click, await after
const responsePromise = page.waitForResponse('**/api/orders');
await page.getByRole('button', { name: 'Load orders' }).click();
const response = await responsePromise;
expect(response.ok()).toBe(true);
await expect(page.getByRole('status')).toHaveText('2 orders loaded');
```

**Notes:**
- Use locator actions (`page.getByRole(...).click()`, `locator.fill()`) rather than `page.click(selector)` / `page.fill(selector)`; the Playwright API docs mark `page.click()` / `page.fill()` with "Use locator-based `locator.click()` instead"
- Create the `waitForResponse` promise before the action that triggers the request, otherwise a fast response can arrive before you start listening

**Acceptable uses of waitForTimeout (rare):**
- After clipboard operations — OS-level delay
- Debugging locally (prefer `await page.pause()`), never committed
- Never more than 500ms, and always with a comment explaining why

Reference: [Playwright Docs — Auto-waiting](https://playwright.dev/docs/actionability) · [Network — waitForResponse](https://playwright.dev/docs/api/class-page#page-wait-for-response)
