---
section: page-components
priority: high
description: Load slow props after the first render with Inertia::defer() and the Deferred component
keywords: [deferred, defer, props, performance, loading, fallback, rescue]
---

# Page Deferred Props

Send the fast props with the page and load the slow ones in a follow-up request with `Inertia::defer()`. On the client, wrap the parts that need them in `<Deferred>` so the page renders at once and shows a fallback until the data arrives.

## Bad Example

```php
// Anti-pattern: one slow query holds back the whole page
public function index(): Response
{
    return Inertia::render('Reports/Index', [
        'filters' => request()->only('from', 'to'),
        'summary' => $this->reports->summary(),      // fast
        'breakdown' => $this->reports->breakdown(),  // slow: the user waits for this
    ]);
}
```

```tsx
// Anti-pattern: fetching the slow data by hand after mount
useEffect(() => {
  fetch('/reports/breakdown')
    .then((r) => r.json())
    .then(setBreakdown); // second source of truth, no CSRF, no Inertia errors
}, []);
```

## Good Example

```php
// app/Http/Controllers/ReportController.php
use Inertia\Inertia;
use Inertia\Response;

public function index(): Response
{
    return Inertia::render('Reports/Index', [
        'filters' => request()->only('from', 'to'),
        'summary' => $this->reports->summary(),
        // Fetched in a separate request right after the first render
        'breakdown' => Inertia::defer(fn () => $this->reports->breakdown()),
        // Same group name = fetched together; other groups load in parallel
        'trend' => Inertia::defer(fn () => $this->reports->trend(), 'charts'),
        'topItems' => Inertia::defer(fn () => $this->reports->topItems(), 'charts'),
        // rescue: true omits the prop and reports the exception instead of failing the response
        'forecast' => Inertia::defer(fn () => $this->reports->forecast(), rescue: true),
    ]);
}
```

```tsx
// resources/js/Pages/Reports/Index.tsx
import { Deferred, router } from '@inertiajs/react';

interface Props {
  summary: Summary;
  breakdown?: BreakdownRow[];
  trend?: TrendPoint[];
  topItems?: Item[];
  forecast?: Forecast;
}

export default function Index({ summary, breakdown, trend, topItems, forecast }: Props) {
  return (
    <>
      <SummaryCards summary={summary} />

      <Deferred data="breakdown" fallback={<TableSkeleton />}>
        {({ reloading }) => (
          // reloading is true during a partial reload; the old data stays visible
          <div className={reloading ? 'opacity-50' : ''}>
            <BreakdownTable rows={breakdown!} />
          </div>
        )}
      </Deferred>

      <Deferred data={['trend', 'topItems']} fallback={<ChartSkeleton />}>
        <TrendChart points={trend!} items={topItems!} />
      </Deferred>

      <Deferred
        data="forecast"
        fallback={<ChartSkeleton />}
        rescue={({ reloading }) => (
          <button disabled={reloading} onClick={() => router.reload({ only: ['forecast'] })}>
            Retry
          </button>
        )}
      >
        <ForecastChart forecast={forecast!} />
      </Deferred>
    </>
  );
}
```

## Why

1. **Faster First Paint**: The page renders with the fast props; slow ones never block it
2. **No Manual Fetching**: The follow-up request is an Inertia partial reload, so CSRF, errors and props stay in one place
3. **Parallel Groups**: Group names split slow props into parallel requests
4. **v3 Reload Behaviour**: In v3 `<Deferred>` keeps the existing content during a partial reload instead of showing the fallback again; use the `reloading` slot prop for an indicator
5. **Failure Handling**: `rescue: true` on the server plus the `rescue` slot on the client show a retry instead of an error page

Reference: [Deferred Props (v3)](https://inertiajs.com/docs/v3/data-props/deferred-props)
