# Sections

This file defines all sections, their ordering, impact levels, and descriptions.
The section ID (in parentheses) is the filename prefix used to group rules.

---

## 1. Locators (loc)

**Impact:** CRITICAL
**Description:** Choosing the right locators is the foundation of reliable E2E tests. Prefer user-facing attributes (role, label, text) over implementation details (CSS classes, IDs). Use `getByRole` as the primary strategy, `getByText`/`getByLabel` as secondary, `getByTestId` as the documented fallback, and CSS/XPath only as a last resort. Handle strict mode violations with `{ exact: true }`, scoped locators and `filter()` rather than `.first()`.

## 2. Authentication (auth)

**Impact:** CRITICAL
**Description:** Authentication is the most common E2E bottleneck. Log in once per role using the setup project pattern, save browser state (cookies + localStorage, plus IndexedDB when asked) to git-ignored files in `playwright/.auth`, and reuse it via `storageState` in the project config or `test.use()`. Never log in per-test — it wastes time and creates flaky rate-limit failures.

## 3. Assertions (assert)

**Impact:** HIGH
**Description:** Use Playwright's web-first assertions (`expect(locator)`) which auto-retry until the condition is met or timeout. Never use `page.$(selector)` + manual checks. Assert on user-visible state (text content, visibility, enabled/disabled), not internal implementation. Use `toMatchAriaSnapshot()` to check the structure of a whole region.

## 4. Forms & Inputs (form)

**Impact:** HIGH
**Description:** Form testing catches the most real bugs in web apps. Handle React controlled inputs correctly — `fill()` works for text, and for native date/time inputs when given ISO values (`YYYY-MM-DD`, `HH:mm`). Custom checkbox components using `sr-only` patterns block `check()` when the styled box covers the input: click the label, and fix components that toggle twice.

## 5. Test Organization (org)

**Impact:** MEDIUM
**Description:** Organize tests by feature area mirroring your route structure. Use custom fixtures for role-based authentication. Keep test files focused — one `describe` block per page or feature.

## 6. Reliability (rel)

**Impact:** MEDIUM
**Description:** Flaky tests destroy CI confidence. Never use arbitrary `waitForTimeout` — use auto-waiting locators and web-first assertions instead. Run tests sequentially when they share mutable database state. Use `--repeat-each`, `--last-failed`, `--only-changed` and `failOnFlakyTests` to find flaky tests and stop them passing on retry.
