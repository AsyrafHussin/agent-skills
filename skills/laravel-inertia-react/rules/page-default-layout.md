---
section: page-components
priority: critical
description: Assign layouts using static layout property for persistent layouts
keywords: [layout, persistent, page, assignment, property]
---

# Page Default Layout

Assign layouts to pages using the static layout property pattern to enable persistent layouts and avoid unnecessary re-renders.

## Bad Example

```tsx
// Anti-pattern: Wrapping layout inside the component
import AuthenticatedLayout from '@/Layouts/AuthenticatedLayout';

export default function Dashboard({ auth }) {
  return (
    <AuthenticatedLayout user={auth.user}>
      <div className="py-12">
        <h1>Dashboard</h1>
      </div>
    </AuthenticatedLayout>
  );
}

// Anti-pattern: Using a wrapper component
function DashboardWithLayout(props) {
  return (
    <AuthenticatedLayout>
      <Dashboard {...props} />
    </AuthenticatedLayout>
  );
}

export default DashboardWithLayout;
```

## Good Example

```tsx
// resources/js/Pages/Dashboard.tsx
import { Head } from '@inertiajs/react';
import AuthenticatedLayout from '@/Layouts/AuthenticatedLayout';
import type { PageProps } from '@/types';

export default function Dashboard({ auth }: PageProps) {
  return (
    <>
      <Head title="Dashboard" />
      <div className="py-12">
        <div className="mx-auto max-w-7xl sm:px-6 lg:px-8">
          <h1>Welcome, {auth.user.name}</h1>
        </div>
      </div>
    </>
  );
}

Dashboard.layout = (page: React.ReactNode) => (
  <AuthenticatedLayout children={page} />
);

// TypeScript accepts `.layout` on a function declaration as is. For a `const`
// page component, export a page type from your own types file (the same type
// as in layout-persistent)
// resources/js/types/index.d.ts
import type { ComponentType, ReactNode } from 'react';

type LayoutEntry = ComponentType<any> | [ComponentType<any>, Record<string, unknown>];

export type PageComponent<P = {}> = ((props: P) => ReactNode) & {
  // v3 accepts a render function, a component, a [Layout, props] tuple, or an array of layouts
  layout?: ((page: ReactNode) => ReactNode) | LayoutEntry | LayoutEntry[];
};
```

```tsx
// Alternative: Typed page component
import { Head } from '@inertiajs/react';
import type { ReactNode } from 'react';
import AuthenticatedLayout from '@/Layouts/AuthenticatedLayout';
import type { PageComponent, PageProps } from '@/types';

const Dashboard: PageComponent<PageProps> = ({ auth }) => {
  return (
    <>
      <Head title="Dashboard" />
      <div>Dashboard content</div>
    </>
  );
};

// Annotate `page`: the union type of `.layout` gives it no contextual type
Dashboard.layout = (page: ReactNode) => <AuthenticatedLayout children={page} />;

export default Dashboard;
```

### App-Wide Default Layout (v3)

Set one default for every page with the `layout` option on `createInertiaApp`; a page's own `.layout` still wins. If a layout is an arrow-function component, assign it as `[Layout]`, because Inertia v3 treats a bare arrow function as a render function (see `layout-persistent`).

```tsx
// resources/js/app.tsx
createInertiaApp({
  layout: () => AuthenticatedLayout,
  // ...
});
```

## Why

Using the static layout property pattern is important because:

1. **Persistent Layouts**: Layouts remain mounted between page visits, preserving their state
2. **Performance**: Audio players, video, scroll position, and form state persist across navigation
3. **Fewer Re-renders**: The layout doesn't unmount/remount on every page change
4. **Cleaner Components**: Page components focus on their content, not layout wrapping
5. **Consistency**: All pages follow the same pattern, making the codebase predictable
6. **Flexibility**: Easy to switch layouts or use conditional layouts per page

Reference: [Inertia.js Layouts (v3)](https://inertiajs.com/docs/v3/the-basics/layouts)
