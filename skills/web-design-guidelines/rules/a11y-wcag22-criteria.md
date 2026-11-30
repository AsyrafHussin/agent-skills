---
title: Meet the New WCAG 2.2 Success Criteria
impact: HIGH
impactDescription: "WCAG 2.2 Level A/AA - Target size, focus not obscured, dragging, redundant entry, authentication, consistent help"
tags: accessibility, wcag-2.2, target-size, focus, dragging, authentication, forms
---

## Meet the New WCAG 2.2 Success Criteria

**Impact: HIGH (WCAG 2.2 Level A/AA - Target size, focus not obscured, dragging, redundant entry, authentication, consistent help)**

WCAG 2.2 (W3C Recommendation, 5 October 2023) adds criteria that a WCAG 2.1 audit never checks, and removes 4.1.1 Parsing. These six are at Level A or AA, so a WCAG 2.2 AA claim needs all of them.

| SC | Name | Level | Requirement |
|----|------|-------|-------------|
| 2.4.11 | Focus Not Obscured (Minimum) | AA | A focused component is not entirely hidden by author-created content (sticky headers, cookie banners, chat widgets) |
| 2.5.7 | Dragging Movements | AA | Anything done by dragging can also be done with a single pointer without dragging, unless dragging is essential |
| 2.5.8 | Target Size (Minimum) | AA | Pointer targets are at least 24 by 24 CSS pixels, or meet an exception (spacing, equivalent control, inline in text, user agent control, essential) |
| 3.2.6 | Consistent Help | A | Help options repeated across pages (contact details, chat, FAQ link) appear in the same relative order |
| 3.3.7 | Redundant Entry | A | Information already entered in the same process is auto-filled or selectable, not typed again (except when re-entry is essential, for security, or the old data is no longer valid) |
| 3.3.8 | Accessible Authentication (Minimum) | AA | Sign-in does not require a cognitive function test (remembering, transcribing, solving a puzzle) unless an alternative or help is provided |

## Incorrect

```tsx
// ❌ 2.5.8: 16x16 icon buttons packed together, no spacing
<div className="flex">
  <button aria-label="Edit" className="h-4 w-4"><PencilIcon /></button>
  <button aria-label="Delete" className="h-4 w-4"><TrashIcon /></button>
</div>

// ❌ 2.5.7: reordering a list only by drag and drop
<SortableList items={items} onDragEnd={reorder} />

// ❌ 3.3.7: checkout asks for the shipping address again as the billing address
<fieldset>
  <legend>Billing address</legend>
  <input name="billing_street" autoComplete="off" />
</fieldset>

// ❌ 3.3.8: password field blocks paste, so password managers cannot fill it
<input type="password" onPaste={(e) => e.preventDefault()} />
```

```css
/* ❌ 2.4.11: sticky header covers the focused element when tabbing */
.site-header { position: sticky; top: 0; height: 80px; }
/* nothing reserves space, so focused links scroll under the header */
```

**Problems:**
- Small, crowded targets cause mis-taps for people with tremors and on touch screens
- Users who cannot drag (switch, keyboard, head pointer) cannot reorder the list at all
- Retyping the same address adds errors and effort, especially for people with memory or motor impairments
- Blocking paste forces users to remember and type a password, a cognitive function test
- Keyboard users lose track of focus when it moves under a sticky header or banner

## Correct

```tsx
// ✅ 2.5.8: targets at least 24x24 CSS px (here 40x40) with a gap
<div className="flex gap-2">
  <button aria-label="Edit" className="inline-flex h-10 w-10 items-center justify-center">
    <PencilIcon aria-hidden="true" />
  </button>
  <button aria-label="Delete" className="inline-flex h-10 w-10 items-center justify-center">
    <TrashIcon aria-hidden="true" />
  </button>
</div>

// ✅ 2.5.7: drag stays, plus single-pointer Move up / Move down buttons
<li>
  {item.name}
  <button onClick={() => move(item.id, -1)} aria-label={`Move ${item.name} up`}>↑</button>
  <button onClick={() => move(item.id, 1)} aria-label={`Move ${item.name} down`}>↓</button>
</li>

// ✅ 3.3.7: offer the address already entered
<label>
  <input type="checkbox" checked={sameAsShipping} onChange={toggleSameAsShipping} />
  Billing address same as shipping address
</label>

// ✅ 3.3.8: allow paste and password managers; offer WebAuthn (passkey) or an emailed sign-in link
<input type="password" name="password" autoComplete="current-password" />
<button type="button" onClick={signInWithPasskey}>Sign in with a passkey</button>
```

```css
/* ✅ 2.4.11: keep focused elements clear of the sticky header */
html { scroll-padding-top: 96px; }
.site-header { position: sticky; top: 0; height: 80px; }
```

```html
<!-- ✅ 3.2.6: the same help link in the same place in the footer on every page -->
<footer>
  <nav aria-label="Help">
    <a href="/help">Help centre</a>
    <a href="/contact">Contact us</a>
  </nav>
</footer>
```

**Benefits:**
- Larger, spaced targets reduce mis-taps for everyone on touch screens
- Single-pointer alternatives make drag interactions usable by keyboard and switch users
- Re-using entered data cuts form errors and time to complete
- Paste, password managers, and passkeys remove memory tests from sign-in
- Focus stays visible, so keyboard users always know where they are
- Help is easy to find because it is always in the same place

Reference: [What's New in WCAG 2.2](https://www.w3.org/WAI/standards-guidelines/wcag/new-in-22/) · [2.5.8 Target Size (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) · [2.4.11 Focus Not Obscured (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html) · [2.5.7 Dragging Movements](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html) · [3.3.7 Redundant Entry](https://www.w3.org/WAI/WCAG22/Understanding/redundant-entry.html) · [3.3.8 Accessible Authentication (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html) · [3.2.6 Consistent Help](https://www.w3.org/WAI/WCAG22/Understanding/consistent-help.html)
