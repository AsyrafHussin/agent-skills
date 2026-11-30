---
title: Query and Interact Like a User
impact: HIGH
impactDescription: "component tests that survive refactors and catch accessibility regressions"
tags: assertions, testing-library, user-event, react, accessibility
---

## Query and Interact Like a User

**Impact: HIGH (component tests that survive refactors and catch accessibility regressions)**

In component tests, find elements the way a user does — by role and accessible name, or by label — and drive them with `@testing-library/user-event`, not `fireEvent` or DOM selectors. Use `findBy*` for content that appears later and `queryBy*` only to assert that something is absent.

## Incorrect

```tsx
// ❌ Bad: DOM selectors, synthetic events, and no wait for async content
import { test, expect, vi } from 'vitest';
import { render, fireEvent } from '@testing-library/react';
import { CouponForm } from './CouponForm';

test('applies the coupon code', () => {
  const onApply = vi.fn();
  const { container } = render(<CouponForm onApply={onApply} />);

  // Breaks when the markup or class names change
  const input = container.querySelector('#coupon') as HTMLInputElement;
  fireEvent.change(input, { target: { value: 'SAVE10' } });
  fireEvent.click(container.querySelector('.btn-primary')!);

  expect(onApply).toHaveBeenCalledWith('SAVE10');
});

test('shows an error when the code is empty', () => {
  const { container } = render(<CouponForm onApply={vi.fn()} />);
  fireEvent.click(container.querySelector('button')!);

  // Reads markup, not what the user sees; no wait if the error renders later
  expect(container.innerHTML).toContain('Enter a coupon code');
});
```

**Problems:**
- `querySelector` couples the test to ids and class names, not behaviour
- `fireEvent.change` sets the value in one step; real typing fires key, input and focus events that the component may rely on
- A button without an accessible name still passes, so accessibility regressions go unnoticed
- `innerHTML` checks pass for hidden or detached text

## Correct

```tsx
// ✅ Good: role and label queries, user-event, findBy for async content
import { test, expect, vi, afterEach } from 'vitest';
import { render, screen, cleanup } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { CouponForm } from './CouponForm';

// Needed unless Vitest runs with globals: true (Testing Library then cleans up itself)
afterEach(cleanup);

test('applies the typed coupon code', async () => {
  const user = userEvent.setup();
  const onApply = vi.fn();
  render(<CouponForm onApply={onApply} />);

  await user.type(screen.getByLabelText('Coupon code'), 'SAVE10');
  await user.click(screen.getByRole('button', { name: 'Apply' }));

  expect(onApply).toHaveBeenCalledWith('SAVE10');
});

test('shows an error when the code is empty', async () => {
  const user = userEvent.setup();
  render(<CouponForm onApply={vi.fn()} />);

  await user.click(screen.getByRole('button', { name: 'Apply' }));

  // findBy* waits for content that renders after the event
  expect(await screen.findByRole('alert')).toHaveTextContent('Enter a coupon code');
  // queryBy* returns null instead of throwing: use it only for absence
  expect(screen.queryByText('Coupon applied')).not.toBeInTheDocument();
});
```

**Benefits:**
- `getByRole(..., { name })` and `getByLabelText` fail when a control loses its label, so the test doubles as an accessibility check
- `userEvent.setup()` + `await user.type()` replays the full event sequence a browser fires
- `findBy*` retries until the element appears, so async rendering does not make the test flaky
- Markup and styling refactors do not break tests that only describe behaviour

Guidelines:
- Query priority: `getByRole` → `getByLabelText` → `getByPlaceholderText` → `getByText` → `getByDisplayValue` → `getByAltText` / `getByTitle` → `getByTestId` as the last resort
- Call `userEvent.setup()` once per test, before `render`, and `await` every interaction
- `toHaveTextContent` and `toBeInTheDocument` come from `@testing-library/jest-dom` (import `@testing-library/jest-dom/vitest` in a setup file)
- Without `globals: true`, Vitest does not clean the DOM between tests: add `afterEach(cleanup)` or the next test finds two of every element

Reference: [Testing Library — Queries](https://testing-library.com/docs/queries/about) · [user-event](https://testing-library.com/docs/user-event/intro) · [React Testing Library setup](https://testing-library.com/docs/react-testing-library/setup)
