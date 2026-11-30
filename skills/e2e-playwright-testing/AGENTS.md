---
name: e2e-playwright-testing
description: End-to-end testing with Playwright for web applications. Use when writing E2E tests, browser automation, form submission testing, or user flow testing. Triggers on "playwright", "e2e test", "browser test", "end-to-end", "form flow testing", or test files in tests/e2e/.
license: MIT
metadata:
  author: Agent Skills Contributors
  version: "1.1.0"
  playwrightVersion: "1.65+"
  nodeVersion: "22+"
---

# E2E Playwright Testing

> Patterns and conventions for reliable end-to-end browser testing with Playwright.

Comprehensive E2E testing guide for web applications. Contains 10 rules across 6 categories covering locator strategies, authentication reuse, form testing (including React/SPA-specific gotchas), assertions, test organization, reliability, and CI/CD configuration.

## Stack Detection

**Before writing or reviewing E2E tests, detect the project stack:**

### Step 1 — Check for Playwright

```bash
# Look in package.json devDependencies:
# "@playwright/test" → Playwright is installed
# Check for playwright.config.js or playwright.config.ts
```

- If `@playwright/test` is present → **use Playwright patterns from this skill**
- If `cypress` is present → this skill does not apply

### Step 2 — Detect Frontend Framework

```bash
# Check package.json dependencies:
# "react" + "@inertiajs/react" → React + Inertia.js (SPA with server routing)
# "react" + "react-router" → React SPA
# "vue" → Vue.js
# "next" → Next.js
```

**Why this matters:**
- **React + Inertia.js**: Use `waitForURL` not `waitForLoadState('networkidle')` — Inertia uses `history.pushState`
- **React controlled inputs**: `fill()` works for text and for native date/time inputs when given the ISO value (`2026-04-16`, `14:30`); a locale-formatted value is silently ignored
- **SPA navigation**: Page doesn't do full reload — assertions must wait for content, not network idle

### Step 3 — Detect Auth Pattern

```bash
# Check for session-based (Laravel Sanctum) or token-based (JWT) auth
# Session: storageState saves cookies
# Token: may need to save tokens to localStorage
```

### Step 4 — Detect Rate Limiting

```bash
# Check routes for throttle middleware
# If present in dev, tests will hit 429 after ~5 login attempts
# Solution: production-only throttle or increase limits in test env
```

---

## Metadata

- **Version:** 1.1.0
- **Rule Count:** 10 rules across 6 categories
- **Targets:** Playwright 1.65+ on Node.js 22+ (1.65 no longer tests on Node.js 20)
- **Last Updated:** November 2026
- **License:** MIT

## When to Apply

- Writing or reviewing Playwright E2E tests
- Setting up E2E testing for a new project
- Debugging flaky browser tests
- Testing form submissions, authentication flows, or user interactions
- Choosing locator strategies for elements
- Configuring Playwright for CI/CD

## Rule Categories by Priority

| Priority | Category | Impact | Prefix |
|----------|----------|--------|--------|
| 1 | Locators | CRITICAL | `loc` |
| 2 | Authentication | CRITICAL | `auth` |
| 3 | Assertions | HIGH | `assert` |
| 4 | Forms & Inputs | HIGH | `form` |
| 5 | Test Organization | MEDIUM | `org` |
| 6 | Reliability | MEDIUM | `rel` |

## Quick Reference

### 1. Locators (CRITICAL)

- `loc-prefer-role-locators` - Use getByRole/getByLabel over CSS selectors
- `loc-strict-mode` - Handle strict mode violations with exact, scoping and filter() (not .first())

### 2. Authentication (CRITICAL)

- `auth-storage-state` - Reuse login state via setup project pattern

### 3. Assertions (HIGH)

- `assert-web-first` - Use auto-retrying expect(locator) assertions
- `assert-aria-snapshot` - Assert region structure with toMatchAriaSnapshot()

### 4. Forms & Inputs (HIGH)

- `form-react-date-inputs` - fill() date/time inputs with ISO values (YYYY-MM-DD, HH:mm)
- `form-custom-checkboxes` - Click the label of sr-only checkboxes; check() is blocked when covered

### 5. Test Organization (MEDIUM)

- `org-mirror-routes` - Directory structure mirrors route groups

### 6. Reliability (MEDIUM)

- `rel-no-wait-for-timeout` - Never use arbitrary waitForTimeout
- `rel-flaky-tooling` - --repeat-each, --last-failed, --only-changed, failOnFlakyTests

## Essential Patterns

### Locator Priority

```javascript
// Order as listed in the Playwright locators guide
// 1st: Role (best — mirrors accessibility)
page.getByRole('button', { name: 'Submit' })
page.getByRole('tab', { name: 'Network' })
page.getByRole('heading', { name: 'Dashboard' })

// 2nd: Text (for non-interactive content, use exact when ambiguous)
page.getByText('Welcome', { exact: true })

// 3rd: Label (the first choice for form fields)
page.getByLabel('Email')

// Then: placeholder, alt text, title
page.getByPlaceholder('Search orders')
page.getByAltText('Company logo')

// Fallback: test id (no usable role or text)
page.getByTestId('revenue-chart')

// Last resort: CSS / XPath
page.locator('button.submit-btn')
```

### Auth Setup Pattern

```javascript
// Setup project logs in once per role and saves playwright/.auth/<role>.json
// (git-ignored); the config sets the default role's storageState
// 2 logins for 90+ tests (not 90 logins)

// In a test file that needs another role:
test.use({ storageState: 'playwright/.auth/admin.json' });
test('shows the approval queue', async ({ page }) => {
    await page.goto('/admin/orders');
    await expect(page.getByRole('heading', { name: 'Approval queue' })).toBeVisible();
});
```

### Date and Time Input Values

```javascript
// fill() native date/time inputs with the ISO value, whatever locale the browser shows
await page.getByLabel('Preferred date').fill('2026-04-16'); // YYYY-MM-DD
await page.getByLabel('Preferred time').fill('14:30');      // HH:mm, 24-hour
await expect(page.getByLabel('Preferred date')).toHaveValue('2026-04-16');

// Locale formats ('16/04/2026', '10:00 AM') are ignored and keyboard.type() into the
// date segments depends on locale and focus — both leave React state empty
```

### Strict Mode Fix

```javascript
// Bad: matches "Verified" AND "Unverified"
page.getByRole('button', { name: 'Verified' })

// Good: exact match
page.getByRole('button', { name: 'Verified', exact: true })

// Bad: matches heading AND breadcrumb
page.getByText('Order Summary')

// Good: use role to disambiguate
page.getByRole('heading', { name: 'Order Summary' })

// Bad: .first() silently picks another row when the order changes
page.getByRole('button', { name: 'View' }).first()

// Good: filter the row, then act inside it
page.getByRole('row').filter({ hasText: 'INV-1002' }).getByRole('button', { name: 'View' })
```

### Parallelism Decision

```javascript
// Playwright default (fullyParallel: false): test FILES run in parallel across
// workers; tests inside one file run in order in the same worker

// fullyParallel: true — every test may run in parallel, including tests in one file
// Use this when: tests are independent, each test creates its own data

// workers: 1 — everything runs one at a time
// Use this when: tests share a seeded database with mutable state
// Without this, one test's checkout changes the stock count another test expects
```

## Configuration Template

```javascript
import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
    testDir: './tests',
    fullyParallel: false,              // the default; true if tests are independent
    workers: 1,                        // increase if no shared mutable state
    forbidOnly: !!process.env.CI,
    retries: process.env.CI ? 2 : 0,
    failOnFlakyTests: !!process.env.CI, // a pass-on-retry fails the CI run
    reporter: [['html', { open: 'never' }], ['list']],
    use: {
        baseURL: process.env.PLAYWRIGHT_BASE_URL || 'http://localhost:8000',
        trace: 'on-first-retry',
        screenshot: 'only-on-failure',
        video: 'retain-on-failure',
    },
    projects: [
        { name: 'setup', testMatch: /.*\.setup\.js/ },
        {
            name: 'chrome',
            use: { ...devices['Desktop Chrome'], storageState: 'playwright/.auth/customer.json' },
            dependencies: ['setup'],
        },
        {
            name: 'mobile',
            use: { ...devices['iPhone 14'], storageState: 'playwright/.auth/customer.json' },
            dependencies: ['setup'],
            testMatch: /responsive/,
        },
    ],
});
```

## References

- [Playwright Documentation](https://playwright.dev)
- [Best Practices](https://playwright.dev/docs/best-practices)
- [Locators Guide](https://playwright.dev/docs/locators)
- [Authentication Guide](https://playwright.dev/docs/auth)
- [Test Assertions](https://playwright.dev/docs/test-assertions)
- [Auto-waiting](https://playwright.dev/docs/actionability)
- [ARIA Snapshots](https://playwright.dev/docs/aria-snapshots)
- [Retries](https://playwright.dev/docs/test-retries)
- [Release Notes](https://playwright.dev/docs/release-notes)

## Full Compiled Document

For the complete guide with all rules expanded: `AGENTS.md`


---

# Full Rule Reference


---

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

---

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

---

---
title: Reuse Authentication with Storage State
impact: CRITICAL
impactDescription: "eliminates login overhead and rate-limit failures"
tags: authentication, storage-state, setup-project, session
---

## Reuse Authentication with Storage State

**Impact: CRITICAL (eliminates login overhead and rate-limit failures)**

Log in once per role in a setup project, save browser state to `playwright/.auth/<role>.json` (git-ignored), and reuse it with `storageState` — in the project config for the default role and `test.use({ storageState })` for others. Never log in per-test.

## Incorrect

```javascript
// Bad: Logging in at the start of every test
test('dashboard shows data', async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Email').fill('user@example.com');
    await page.locator('#password').fill('password');
    await page.getByRole('button', { name: 'Sign In' }).click();
    await page.waitForURL('**/dashboard');

    // Now the actual test...
    await expect(page.getByText('Welcome')).toBeVisible();
});

test('profile shows name', async ({ page }) => {
    // Same login repeated — slow, hits rate limits
    await page.goto('/login');
    await page.getByLabel('Email').fill('user@example.com');
    // ...
});
```

**Problems:**
- Each test wastes 1-2 seconds on login
- Login rate limits (429) block the entire suite after ~5 tests
- Login failures cascade — every test fails, not just auth tests

## Correct

```javascript
// tests/auth.setup.js — runs once before the browser projects
import { test as setup, expect } from '@playwright/test';

const users = [
    { role: 'customer', email: 'customer@example.com' },
    { role: 'admin', email: 'admin@example.com' },
];

for (const user of users) {
    setup(`authenticate as ${user.role}`, async ({ page }) => {
        await page.goto('/login');
        await page.getByLabel('Email').fill(user.email);
        await page.getByLabel('Password').fill(process.env.E2E_PASSWORD ?? 'password');
        await page.getByRole('button', { name: 'Sign In' }).click();

        // Wait for the redirect, then prove the session works before saving it
        await page.waitForURL('**/dashboard');
        await expect(page.getByText(`Signed in as ${user.email}`)).toBeVisible();

        // indexedDB: true (1.51+) also saves IndexedDB, for apps that keep tokens there
        await page.context().storageState({
            path: `playwright/.auth/${user.role}.json`,
            indexedDB: true,
        });
    });
}
```

```javascript
// playwright.config.js — setup project runs first; the default role is set here
import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
    testDir: './tests',
    projects: [
        { name: 'setup', testMatch: /.*\.setup\.js/ },
        {
            name: 'chromium',
            use: { ...devices['Desktop Chrome'], storageState: 'playwright/.auth/customer.json' },
            dependencies: ['setup'],
        },
    ],
});
```

```javascript
// tests/admin/orders.spec.js — switch role per file or describe block
import { test, expect } from '@playwright/test';

test.use({ storageState: 'playwright/.auth/admin.json' });

test('admin sees the approval queue', async ({ page }) => {
    await page.goto('/admin/orders');
    await expect(page.getByRole('heading', { name: 'Approval queue' })).toBeVisible();
});
```

```javascript
// tests/auth/login.spec.js — opt out to test the signed-out experience
import { test, expect } from '@playwright/test';

test.use({ storageState: { cookies: [], origins: [] } });

test('redirects guests to the login page', async ({ page }) => {
    await page.goto('/dashboard');
    await expect(page).toHaveURL(/\/login/);
});
```

```gitignore
# .gitignore — state files hold live session cookies
playwright/.auth
```

**Benefits:**
- Login happens once per role (2 logins for 90+ tests)
- No rate-limit issues even with strict throttling
- Each test starts instantly with pre-loaded cookies and storage
- The assertion after `waitForURL` stops a failed login from being saved as "authenticated" state
- Role switching is one line: `test.use({ storageState: 'playwright/.auth/admin.json' })`

**Notes:**
- `playwright/.auth` holds real session cookies: keep it out of git
- Relative `path` / `storageState` values resolve from the directory Playwright runs in; run `npx playwright test` from the project root, next to the config
- For per-worker accounts (tests that change the user's own data), see the worker-scoped fixture pattern in the authentication guide

Reference: [Playwright Docs — Authentication](https://playwright.dev/docs/auth)

---

---
title: Use Web-First Assertions
impact: HIGH
impactDescription: "eliminates flaky timing-dependent tests"
tags: assertions, auto-retry, web-first, expect
---

## Use Web-First Assertions

**Impact: HIGH (eliminates flaky timing-dependent tests)**

Playwright's `expect(locator)` assertions auto-retry until the condition is met or timeout. Never use manual waits or DOM queries followed by manual checks.

## Incorrect

```javascript
// Bad: Manual DOM query — no auto-retry, race condition
const button = await page.$('.submit-btn');
expect(button).not.toBeNull();

// Bad: Using waitForTimeout — arbitrary delay, still flaky
await page.waitForTimeout(2000);
const text = await page.textContent('.status');
expect(text).toBe('Success');

// Bad: isVisible() returns immediately — no retry
const visible = await page.locator('.toast').isVisible();
expect(visible).toBe(true);

// Bad: Checking count for existence
await expect(page.locator('.item')).toHaveCount(1);
```

**Problems:**
- `page.$()` returns null if element hasn't rendered yet
- `waitForTimeout` wastes time on fast environments, still flaky on slow ones
- `isVisible()` is a snapshot — doesn't wait for animations or lazy rendering
- `toHaveCount(1)` is fragile — `toBeVisible()` expresses intent better

## Correct

```javascript
// Good: Web-first assertions auto-retry with configurable timeout
await expect(page.getByText('Success')).toBeVisible();
await expect(page.getByRole('button')).toBeEnabled();
await expect(page.getByRole('button')).toBeDisabled();
await expect(page.getByRole('dialog')).toBeVisible();
await expect(page.getByRole('dialog')).not.toBeVisible();

// Good: Custom timeout for slow operations
await expect(page.getByText('Uploaded')).toBeVisible({ timeout: 10_000 });

// Good: Text content assertions
await expect(page.getByRole('heading')).toHaveText('Dashboard');
await expect(page.getByRole('status')).toContainText('2 orders loaded');

// Good: Attribute assertions
await expect(page.locator('input')).toHaveValue('100');
await expect(page.locator('html')).toHaveClass(/dark/);

// Good: URL assertion after navigation
await expect(page).toHaveURL(/\/dashboard/);
```

**Common assertions:**
- `toBeVisible()` / `toBeHidden()` — element visibility
- `toBeEnabled()` / `toBeDisabled()` — button/input state
- `toHaveText()` / `toContainText()` — text content
- `toHaveValue()` — input value
- `toHaveAttribute()` — HTML attribute
- `toHaveURL()` — page URL
- `toHaveClass()` — CSS class

Reference: [Playwright Docs — Assertions](https://playwright.dev/docs/test-assertions)

---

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

---

---
title: Handle Custom Checkbox Components
impact: HIGH
impactDescription: "prevents click-no-effect bugs on styled checkboxes"
tags: forms, checkbox, sr-only, custom-components, react
---

## Handle Custom Checkbox Components

**Impact: HIGH (prevents click-no-effect bugs on styled checkboxes)**

Custom checkbox components (like those using Tailwind's `sr-only` pattern) shrink the native `<input>` to 1px and draw a styled box over or next to it. Playwright's `check()` targets the input itself, so when the styled box or the label text sits on top of that 1px spot, `check()` retries until it times out with "`<span …>` intercepts pointer events". Click what the user clicks — the label — and assert on the checkbox by role. A label that also toggles state in its own `onClick` toggles twice: once from the handler and once from the native label click.

## Incorrect

```javascript
// Bad: check() on an sr-only input covered by the styled box
// Times out: "<span class="box"> intercepts pointer events"
await page.getByRole('checkbox', { name: 'Remember me' }).check();

// Bad: force: true skips the actionability checks — it toggles here, but it
// also passes when a real user could not click the box (overlay, disabled styling)
await page.locator('#remember').check({ force: true });

// Bad: the component toggles in the label's onClick AND the label clicks the input
// <label htmlFor="gift" onClick={() => setGift(v => !v)}>
//   <input id="gift" type="checkbox" className="sr-only" checked={gift} onChange={...} />
//   Gift wrap
// </label>
await page.getByText('Gift wrap').click(); // toggles twice: state ends up false
```

**Problems:**
- The sr-only input counts as visible, but another element receives the click, so `check()` waits out its timeout
- `force: true` hides real usability bugs
- Two toggles per click (handler + native label activation) leave the state unchanged
- Asserting on a CSS class of the styled box does not prove the input is checked

## Correct

```javascript
// Good: click the visible label text, like a user
await page.getByText('Remember me').click();

// Good: assert on the real input through its accessible name
await expect(page.getByRole('checkbox', { name: 'Remember me' })).toBeChecked();

// Good: clicking again unchecks
await page.getByText('Remember me').click();
await expect(page.getByRole('checkbox', { name: 'Remember me' })).not.toBeChecked();

// Good: check() still works for checkboxes whose input is not covered
await page.getByRole('checkbox', { name: 'Subscribe' }).check();
```

**Fix the component if a click toggles twice (code bug):**
```jsx
// Bad: the label toggles in onClick and also activates the input
<label htmlFor="gift" onClick={() => setGift(v => !v)}>
  <input id="gift" type="checkbox" className="sr-only" checked={gift}
         onChange={e => setGift(e.target.checked)} />
  Gift wrap
</label>

// Good: one source of truth — the native input's onChange
<label htmlFor="gift">
  <input id="gift" type="checkbox" className="sr-only" checked={gift}
         onChange={e => setGift(e.target.checked)} />
  <span className="box" aria-hidden="true" />
  Gift wrap
</label>
```

Reference: [Playwright Docs — Checkboxes and radio buttons](https://playwright.dev/docs/input#checkboxes-and-radio-buttons) · [Actionability](https://playwright.dev/docs/actionability) · [MDN — Label Element](https://developer.mozilla.org/en-US/docs/Web/HTML/Element/label)

---

---
title: Fill Date and Time Inputs with ISO Values
impact: HIGH
impactDescription: "prevents silent form state desync"
tags: forms, date-input, time-input, react, controlled-components
---

## Fill Date and Time Inputs with ISO Values

**Impact: HIGH (prevents silent form state desync)**

For native `<input type="date">` and `<input type="time">`, call `fill()` with the value in the format the input stores — `YYYY-MM-DD` for dates, `HH:mm` (24-hour) for times — whatever locale the browser shows. `fill()` with that value fires the events React listens to, so controlled components update. A value in the displayed locale format (`16/04/2026`, `10:00 AM`) is not applied: the field stays empty and React state never changes. Typing digits with `keyboard.type()` depends on the browser locale and on which segment has focus, so it is not a reliable workaround.

## Incorrect

```javascript
// Bad: locale display format — the input ignores it, React state stays ''
await page.getByLabel('Preferred date').fill('16/04/2026');
await page.getByLabel('Preferred time').fill('10:00 AM');

// Bad: typing digits into the date segments
// The result depends on the browser locale (DD/MM vs MM/DD) and on which
// segment the click focused; a wrong or empty date is common
await page.getByLabel('Preferred date').click();
await page.keyboard.type('16042026');
await page.waitForTimeout(200);

// The submit button stays disabled because React state is still:
// { preferred_date: '', preferred_time: '' }
```

**Problems:**
- The display format of a date input is not its value format, so `fill('16/04/2026')` leaves it empty
- Keyboard typing into date segments gives different results on different machines and CI images
- The test fails later (disabled submit, timeout) with no hint that the date was never set
- `waitForTimeout` hides the race instead of asserting the value

## Correct

```javascript
// Good: ISO value formats — fill() updates the input AND the React state
const date = page.getByLabel('Preferred date');
const time = page.getByLabel('Preferred time');

await date.fill('2026-04-16'); // YYYY-MM-DD
await time.fill('14:30');      // HH:mm, 24-hour

// Assert the stored value, then the UI that depends on React state
await expect(date).toHaveValue('2026-04-16');
await expect(time).toHaveValue('14:30');
await expect(page.getByRole('button', { name: 'Book delivery' })).toBeEnabled();
```

```javascript
// For standard text/number inputs, fill() works the same way
await page.getByLabel('Amount').fill('100');
await page.getByLabel('Email').fill('user@example.com');
await page.getByLabel('Quantity').fill('3');
```

**Value formats for `fill()`:**
- `date` — `YYYY-MM-DD`
- `time` — `HH:mm` (or `HH:mm:ss`)
- `datetime-local` — `YYYY-MM-DDTHH:mm`
- Custom date pickers (a text input plus a popup calendar) are not native date inputs: drive them like a user — open the picker and click the day by role, or `fill()` the text input in the format the component parses

Reference: [Playwright Docs — Input: Text input](https://playwright.dev/docs/input#text-input)

---

---
title: Mirror Route Structure in Test Organization
impact: MEDIUM
impactDescription: "scalable test organization as app grows"
tags: organization, structure, routes, feature-based
---

## Mirror Route Structure in Test Organization

**Impact: MEDIUM (scalable test organization as app grows)**

Organize E2E test files to mirror your application's route groups. This makes tests discoverable and scalable as features are added.

## Incorrect

```
tests/e2e/specs/
  test1.spec.js          # What does this test?
  test2.spec.js          # No grouping
  all-tests.spec.js      # One giant file with 200 tests
  login-and-checkout.spec.js  # Mixed concerns
```

**Problems:**
- Can't find the test for a specific feature
- Adding a new feature means figuring out which file to edit
- One giant file causes merge conflicts
- Mixed concerns make failures hard to diagnose

## Correct

```
tests/e2e/specs/
  auth/
    login.spec.js
    register.spec.js
  customer/                    # matches role:customer routes
    orders/
      checkout.spec.js
      cancel.spec.js
      refund.spec.js
      verify-gate.spec.js
    subscriptions/
      new-plan.spec.js
    billing/
      payment-methods.spec.js
    invoices/
      download.spec.js
    profile/
      edit-profile.spec.js
  admin/                       # matches role:admin routes
    customers/
      verify-approve.spec.js
    orders/
      approve-reject.spec.js
    reports/
      export.spec.js
  management/                  # matches role:superadmin routes
    stores/
      create-edit.spec.js
    pricing/
      add-price.spec.js
  ui/                          # cross-cutting concerns
    dark-mode.spec.js
    responsive.spec.js
    navigation.spec.js
    global-search.spec.js
```

**Naming convention:**
- Folders match route prefixes (`/admin/*` → `admin/`)
- Files match the feature or page name
- `ui/` folder for cross-cutting concerns (theme, responsive, navigation)
- One `describe` block per file, focused on one page/feature

Reference: [Playwright Docs — Test Organization](https://playwright.dev/docs/test-configuration)

---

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

---

---
title: Find and Block Flaky Tests with Built-in Tooling
impact: MEDIUM
impactDescription: "flaky tests are caught before merge instead of hidden by retries"
tags: reliability, flaky-tests, retries, repeat-each, last-failed, ci
---

## Find and Block Flaky Tests with Built-in Tooling

**Impact: MEDIUM (flaky tests are caught before merge instead of hidden by retries)**

Retries keep CI green, but a test that only passes on retry is reported as "flaky" and still counts as passed. Use Playwright's own tools to find and stop flakiness: `--repeat-each` to stress a new or changed test, `--last-failed` and `--only-changed` for fast local loops, and `failOnFlakyTests` (1.52+) so a flaky result fails the CI run instead of slipping through.

## Incorrect

```javascript
// playwright.config.js
// Bad: high retries everywhere and nothing fails on flakiness
export default defineConfig({
    retries: 5,
});
```

```bash
# Bad: re-running the whole suite until it goes green
npx playwright test || npx playwright test || npx playwright test
```

**Problems:**
- A test that fails 4 times and passes on the 5th is reported as passed (flaky)
- Retries locally hide flakiness while you are still writing the test
- Re-running the full suite to chase one failure wastes minutes per loop
- Nobody notices a test getting flakier until it blocks a release

## Correct

```javascript
// playwright.config.js
import { defineConfig } from '@playwright/test';

export default defineConfig({
    // Retry only in CI, so flakiness shows up locally while writing the test
    retries: process.env.CI ? 2 : 0,
    // A test that needed a retry fails the run instead of passing as "flaky"
    failOnFlakyTests: !!process.env.CI,
    use: {
        trace: 'on-first-retry',
    },
});
```

```bash
# Stress a new or changed test before pushing: run it 20 times
npx playwright test tests/orders/checkout.spec.js --repeat-each=20

# Re-run only the tests that failed in the previous run
npx playwright test --last-failed

# Run only test files changed since the last commit (or since a branch)
npx playwright test --only-changed
npx playwright test --only-changed=origin/main
```

**Benefits:**
- `--repeat-each` shows a 1-in-10 failure before it reaches CI
- `failOnFlakyTests` turns "1 flaky" from a warning into a failed job
- `trace: 'on-first-retry'` records a trace exactly when a test first fails in CI
- `--last-failed` and `--only-changed` cut the local loop to the tests you are working on

Guidelines:
- Fix the cause (missing web-first assertion, shared data, race on navigation) rather than raising `retries`
- `--only-changed` uses Git; it runs every uncommitted test file by default
- Combine with `--workers=1` when a test only fails under parallel load, to check for shared state

Reference: [Playwright Docs — Retries](https://playwright.dev/docs/test-retries) · [Command line](https://playwright.dev/docs/test-cli) · [TestConfig.failOnFlakyTests](https://playwright.dev/docs/api/class-testconfig)
