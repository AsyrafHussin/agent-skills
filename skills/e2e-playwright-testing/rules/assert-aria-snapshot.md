---
title: Assert Page Structure with ARIA Snapshots
impact: HIGH
impactDescription: "one retrying assertion for a whole region instead of many brittle checks"
tags: assertions, aria-snapshot, accessibility, toMatchAriaSnapshot
---

## Assert Page Structure with ARIA Snapshots

**Impact: HIGH (one retrying assertion for a whole region instead of many brittle checks)**

To check the structure of a region — headings, lists, links, buttons and their names — use `expect(locator).toMatchAriaSnapshot()` (Playwright 1.49+). It compares the accessibility tree against a YAML template, retries like other web-first assertions, and matches partially: list only what matters. Regular expressions handle changing values. Pixel screenshots break on fonts and colours; an ARIA snapshot only changes when what a screen reader would announce changes.

## Incorrect

```javascript
// Bad: a long list of one-off checks, each re-querying the page
const details = page.locator('.order-card');
expect(await details.locator('h2').textContent()).toBe('Order 1042');
expect(await details.locator('li').count()).toBe(2);
expect(await details.locator('li').nth(1).innerText()).toContain('Shipped');
expect(await details.locator('a').isVisible()).toBe(true);

// Bad: a pixel screenshot to check structure — fails on font or colour changes
await expect(details).toHaveScreenshot();
```

**Problems:**
- `textContent()` / `count()` read once and never retry: flaky while data loads
- CSS selectors pass even when the heading is not a heading or the button has no name
- Screenshots fail for visual changes that do not matter to this test
- Many small assertions are hard to read and to update

## Correct

```javascript
// Good: one retrying assertion over the accessibility tree
await expect(page.getByRole('region', { name: 'Order details' })).toMatchAriaSnapshot(`
  - region "Order details":
    - heading "Order 1042" [level=2]
    - list:
      - listitem: 3 items
      - listitem: "Status: Shipped"
    - link "Track package"
    - button "Download invoice"
`);

// Good: partial match — only the nodes this test cares about, with a regex for the id
await expect(page.getByRole('region', { name: 'Order details' })).toMatchAriaSnapshot(`
  - heading /Order \\d+/ [level=2]
  - button "Download invoice"
`);
```

```javascript
// Generate the template instead of writing it by hand:
// leave it empty, then run: npx playwright test --update-snapshots
await expect(page.getByRole('region', { name: 'Order details' })).toMatchAriaSnapshot(``);
// Playwright writes the current tree into the test source (as a patch by default;
// --update-source-method=overwrite edits the file in place)
```

**Benefits:**
- Retries until the tree matches, so content that loads late does not need an explicit wait
- Checks roles and accessible names, so a lost label or a `div` posing as a button fails the test
- Partial templates stay stable when unrelated parts of the page change
- `locator.ariaSnapshot()` prints the current tree when you need to debug a mismatch

Guidelines:
- Snapshot a region (`getByRole('region' | 'dialog' | 'navigation', { name })`), not the whole page
- Quote text that contains `:` or starts with `#` — the template is YAML (`- listitem: "Status: Shipped"`)
- Inside a JavaScript template literal, write regex escapes doubled: `/Order \\d+/`
- Keep `toHaveText` / `toBeVisible` for single values; use ARIA snapshots for structure

Reference: [Playwright Docs — ARIA snapshots](https://playwright.dev/docs/aria-snapshots)
