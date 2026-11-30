# E2E Playwright Testing

End-to-end testing patterns with Playwright for web applications.

## Overview

10 rules across 6 categories covering locator strategies, authentication reuse, form testing (including React-specific gotchas), assertions, test organization, and reliability.

Targets Playwright 1.65+ on Node.js 22+. Version 1.1.0, updated November 2026.

## Key Patterns

- **Locators:** Role-based over CSS selectors, test ids as the fallback, strict mode handling with filter() instead of .first()
- **Auth:** Setup project + storageState in git-ignored `playwright/.auth`, per-role `test.use({ storageState })`
- **Assertions:** web-first `expect(locator)` and `toMatchAriaSnapshot()` for region structure
- **Forms:** ISO values with fill() for date/time inputs, label clicks for sr-only checkboxes
- **Reliability:** No arbitrary waits, single worker for shared DB, SPA navigation, `--repeat-each` and `failOnFlakyTests` for flaky tests

## Based On

Patterns derived from real E2E implementation on a production Laravel + React + Inertia.js application. Bugs discovered during implementation informed the rules:

1. CSRF 419 failures from rate limiting during auth
2. React date inputs left empty by locale-formatted values
3. Checkbox labels that toggle state twice (onClick + native label click)
4. Strict mode violations from ambiguous text locators

The date-input and checkbox rules were re-checked in November 2026 against Playwright 1.65 and React 19 in Chrome.

## Installation

Copy the `e2e-playwright-testing` folder to your `.claude/skills/` directory.
