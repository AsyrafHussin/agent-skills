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
