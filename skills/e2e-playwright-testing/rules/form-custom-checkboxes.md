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
