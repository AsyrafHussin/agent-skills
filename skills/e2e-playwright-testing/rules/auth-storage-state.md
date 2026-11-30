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
