---
title: A Snapshot Nobody Reads Is Not an Assertion
impact: MEDIUM
impactDescription: "Snapshots get re-recorded on every diff, so they ratify whatever the code now outputs"
tags: brittle, snapshots, toMatchSnapshot, change-detector
---

## A Snapshot Nobody Reads Is Not an Assertion

**Impact: MEDIUM (Snapshots get re-recorded on every diff, so they ratify whatever the code now outputs)**

A snapshot of a whole rendered page, a 300-line JSON or a PDF's text changes on every small edit. The fix is always `--update-snapshots`, nobody reads the diff, and the snapshot has become a record of the current output, bug included. Snapshots earn their place for small, stable outputs that are reviewed (a CLI help text, a generated SQL string). `code-slop`'s `test-snapshot-abuse` covers the UI side; this rule covers the pruning verdict.

## Incorrect

```ts
// ❌ The whole page, re-recorded on every change
it('renders the order page', () => {
  const { container } = render(<OrderPage order={order} />);
  expect(container).toMatchSnapshot();
});
```

```php
// ❌ A whole response body as a snapshot
it('exports the report', function () {
    expect($this->get('/reports/export')->getContent())->toMatchSnapshot();
});
```

## Correct

```ts
// ✅ What the page must show
it('shows the total and the paid badge', () => {
  render(<OrderPage order={{ ...order, total: '45.00', status: 'paid' }} />);
  expect(screen.getByText('45.00')).toBeInTheDocument();
  expect(screen.getByRole('status')).toHaveTextContent(/paid/i);
});
```

```php
// ✅ The export's contract: header and one known row
it('exports the header and one row per sale', function () {
    Sale::factory()->create(['ref' => 'S-1', 'amount' => '10.00']);

    $rows = array_map('str_getcsv', explode("\n", trim($this->get('/reports/export')->streamedContent())));

    expect($rows[0])->toBe(['ref', 'amount'])->and($rows[1])->toBe(['S-1', '10.00']);
});
```

**Why it's better:**
- A failure names the broken fact, not a 300-line diff
- Harmless markup changes do not need a re-record

## Verdict

STRENGTHEN (replace with the 2–5 facts that matter). DELETE a page snapshot when behaviour tests cover the page (holder). Keep small reviewed snapshots.

## Detection

```bash
grep -rnE "toMatchSnapshot|toMatchInlineSnapshot|assertMatchesSnapshot" tests resources src 2>/dev/null | wc -l
git log --since=3.months --format=%h -- '**/__snapshots__/**' '**/.pest/snapshots/**' | wc -l   # how often re-recorded
```

Reference: [Vitest — Snapshot](https://vitest.dev/guide/snapshot) · Internal: [`brittle-incidental-detail`](brittle-incidental-detail.md)
