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
