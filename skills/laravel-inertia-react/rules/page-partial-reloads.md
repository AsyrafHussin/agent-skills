---
section: page-components
priority: high
description: Reload only specific props with only/except options for better performance
keywords: [partial, reload, props, performance, only, except]
---

# Page Partial Reloads

Use partial reloads to refresh only specific props without reloading the entire page, improving performance and user experience.

## Bad Example

```tsx
// Anti-pattern: Full page reload for updating single data
import { router } from '@inertiajs/react';

export default function Dashboard({ stats, notifications, recentActivity }) {
  const refreshAll = () => {
    // This reloads ALL props, even unchanged ones
    router.reload();
  };

  return (
    <div>
      <button onClick={refreshAll}>Refresh Notifications</button>
      <NotificationList notifications={notifications} />
      <StatsGrid stats={stats} />
      <ActivityFeed activities={recentActivity} />
    </div>
  );
}

// Anti-pattern: Making separate API calls
const refreshNotifications = async () => {
  const response = await fetch('/api/notifications');
  const data = await response.json();
  setNotifications(data); // Mixing Inertia with manual state
};
```

## Good Example

```tsx
// resources/js/Pages/Dashboard.tsx
import { router } from '@inertiajs/react';
import { useState } from 'react';

interface DashboardProps {
  stats: Stat[];
  notifications: Notification[];
  recentActivity: Activity[];
}

export default function Dashboard({
  stats,
  notifications,
  recentActivity
}: DashboardProps) {
  const [isRefreshing, setIsRefreshing] = useState(false);

  // Reload only notifications
  const refreshNotifications = () => {
    router.reload({
      only: ['notifications'],
      onStart: () => setIsRefreshing(true),
      onFinish: () => setIsRefreshing(false),
    });
  };

  // Reload multiple specific props
  const refreshDashboardData = () => {
    router.reload({
      only: ['stats', 'recentActivity'],
      preserveScroll: true,
    });
  };

  // Reload everything except heavy data
  const refreshWithoutActivity = () => {
    router.reload({
      except: ['recentActivity'],
    });
  };

  return (
    <div>
      <div className="flex gap-4">
        <button
          onClick={refreshNotifications}
          disabled={isRefreshing}
        >
          {isRefreshing ? 'Refreshing...' : 'Refresh Notifications'}
        </button>
        <button onClick={refreshDashboardData}>
          Refresh Stats
        </button>
      </div>

      <NotificationList
        notifications={notifications}
        isLoading={isRefreshing}
      />
      <StatsGrid stats={stats} />
      <ActivityFeed activities={recentActivity} />
    </div>
  );
}

// Polling with partial reloads: usePoll stops by itself when the page unmounts
import { usePoll } from '@inertiajs/react';

function NotificationBell({ count }: { count: number }) {
  usePoll(30000, { only: ['notificationCount'] }); // Refresh every 30 seconds

  return <span className="badge">{count}</span>;
}
```

### Laravel Controller

```php
// app/Http/Controllers/DashboardController.php
use Inertia\Inertia;
use Inertia\Response;

public function index(): Response
{
    return Inertia::render('Dashboard', [
        // Closure: evaluated only when the prop is included in the response
        'stats' => fn () => $this->getStats(),
        'notifications' => fn () => auth()->user()->unreadNotifications,
        // Optional: never sent unless a partial reload asks for it with `only`
        'recentActivity' => Inertia::optional(fn () => $this->getRecentActivity()),
        // Deferred: sent in a second request right after the first render
        'charts' => Inertia::defer(fn () => $this->getCharts()),
    ]);
}
```

`Inertia::lazy()` and `LazyProp` were removed in Inertia v3. Use `Inertia::optional()` for props loaded only on request, or `Inertia::defer()` for props loaded right after the first render (see `page-deferred-props`).

## Why

Partial reloads are essential for building efficient Inertia applications:

1. **Performance**: Only transfer and process the data that actually changed
2. **Bandwidth**: Reduce network payload, especially important for mobile users
3. **Server Load**: Laravel only evaluates the requested props when using closures
4. **UX Continuity**: Other parts of the page remain stable during updates
5. **Real-time Features**: Enable efficient polling without full page refreshes
6. **On-Demand Loading**: Combine with `Inertia::optional()` or `Inertia::defer()` for data loaded only when needed

Reference: [Partial Reloads (v3)](https://inertiajs.com/docs/v3/data-props/partial-reloads) | [Polling (v3)](https://inertiajs.com/docs/v3/data-props/polling)
