---
section: layouts
priority: critical
description: Implement persistent layouts that maintain state across navigation
keywords: [layout, persistent, state, performance, remount, nested-layouts]
---

# Persistent Layouts

Persistent layouts maintain state between page visits. Without them, layouts remount on every navigation, losing state like scroll position, form inputs in navigation, or audio/video playback.

## Incorrect

```tsx
// ❌ Layout wrapping in page - remounts on every navigation
import AppLayout from '@/Layouts/AppLayout'

export default function Dashboard() {
  return (
    <AppLayout>
      <h1>Dashboard</h1>
    </AppLayout>
  )
}

// ❌ Layout in _app.jsx - still remounts
function App({ Component, pageProps }) {
  return (
    <AppLayout>
      <Component {...pageProps} />
    </AppLayout>
  )
}
```

**Problem:** Layout remounts on every page change, losing any state.

## Correct

### Using layout Property

```tsx
// resources/js/Layouts/AppLayout.tsx
import { Link, usePage } from '@inertiajs/react'
import { ReactNode } from 'react'

interface Props {
  children: ReactNode
}

export default function AppLayout({ children }: Props) {
  const { auth } = usePage().props as any

  return (
    <div className="min-h-screen bg-gray-100">
      <nav className="bg-white shadow-sm">
        <div className="max-w-7xl mx-auto px-4 py-3">
          <div className="flex justify-between items-center">
            <div className="flex space-x-4">
              <Link href="/" className="font-bold">
                Logo
              </Link>
              <Link href="/dashboard">Dashboard</Link>
              <Link href="/posts">Posts</Link>
            </div>
            <span>{auth.user?.name}</span>
          </div>
        </div>
      </nav>

      <main className="max-w-7xl mx-auto py-6 px-4">
        {children}
      </main>
    </div>
  )
}
```

```tsx
// resources/js/Pages/Dashboard.tsx
import AppLayout from '@/Layouts/AppLayout'
import { ReactNode } from 'react'

export default function Dashboard() {
  return (
    <div>
      <h1 className="text-2xl font-bold">Dashboard</h1>
      {/* Page content */}
    </div>
  )
}

// Assign persistent layout (render-function form, still valid in v3)
Dashboard.layout = (page: ReactNode) => <AppLayout>{page}</AppLayout>

// Or pass the component itself (v3; a `function` component, not an arrow function)
Dashboard.layout = AppLayout
```

### Arrow-Function Layouts Need the Array Form (v3)

Inertia v3 cannot tell an arrow-function component from a render function at runtime. Arrow functions assigned directly to `.layout` no longer work; wrap them in an array.

```tsx
// ❌ v3: treated as a render function, not a layout component
const ArrowLayout = ({ children }: { children: ReactNode }) => <main>{children}</main>
Dashboard.layout = ArrowLayout

// ✅ v3: wrap arrow-function components in an array
Dashboard.layout = [ArrowLayout]
```

### TypeScript Declaration

A function declaration accepts `.layout` without any declaration. To type a `const` page component, export a page type from your own types file (`@inertiajs/react` has no `PageComponent` type to augment).

```tsx
// resources/js/types/index.d.ts
import { ComponentType, ReactNode } from 'react'

type LayoutEntry = ComponentType<any> | [ComponentType<any>, Record<string, unknown>]

export type PageComponent<P = {}> = ((props: P) => ReactNode) & {
  // v3 accepts a render function, a component, a [Layout, props] tuple, or an array of layouts
  layout?: ((page: ReactNode) => ReactNode) | LayoutEntry | LayoutEntry[]
}

// Usage: const Dashboard: PageComponent<Props> = (props) => ...; Dashboard.layout = [AppLayout]
```

### Default Layout in app.tsx

Inertia v3 has a `layout` option on `createInertiaApp`. Per-page layouts always take precedence over it.

```tsx
// resources/js/app.tsx
import { createInertiaApp } from '@inertiajs/react'
import { createRoot } from 'react-dom/client'
import AppLayout from './Layouts/AppLayout'

createInertiaApp({
  resolve: (name) => {
    const pages = import.meta.glob('./Pages/**/*.tsx', { eager: true })
    return pages[`./Pages/${name}.tsx`] as any
  },
  // Default layout for every page that does not set its own
  layout: () => AppLayout,
  setup({ el, App, props }) {
    createRoot(el!).render(<App {...props} />)
  },
})
```

Return `null` to leave some pages without the default layout. The callback also receives the page object as its second argument.

```tsx
createInertiaApp({
  layout: (name) => (name.startsWith('Public/') ? null : AppLayout),
  // ...
})
```

The older approach of setting `page.default.layout` inside `resolve` still works when you need it:

```tsx
resolve: (name) => {
  const pages = import.meta.glob('./Pages/**/*.tsx', { eager: true })
  const page = pages[`./Pages/${name}.tsx`] as any
  page.default.layout = page.default.layout || ((page: ReactNode) => <AppLayout>{page}</AppLayout>)
  return page
},
```

### Nested Layouts

```tsx
// resources/js/Layouts/SettingsLayout.tsx
import { Link } from '@inertiajs/react'
import { ReactNode } from 'react'

interface Props {
  children: ReactNode
}

export default function SettingsLayout({ children }: Props) {
  return (
    <div className="flex">
      <aside className="w-64 border-r p-4">
        <nav className="space-y-2">
          <Link href="/settings/profile">Profile</Link>
          <Link href="/settings/password">Password</Link>
          <Link href="/settings/notifications">Notifications</Link>
        </nav>
      </aside>
      <main className="flex-1 p-6">{children}</main>
    </div>
  )
}
```

```tsx
// resources/js/Pages/Settings/Profile.tsx
import AppLayout from '@/Layouts/AppLayout'
import SettingsLayout from '@/Layouts/SettingsLayout'
import { ReactNode } from 'react'

export default function Profile() {
  return (
    <div>
      <h2>Profile Settings</h2>
      {/* Content */}
    </div>
  )
}

// Nested persistent layouts: an array, outermost first
Profile.layout = [AppLayout, SettingsLayout]

// The render-function form also works
// Profile.layout = (page: ReactNode) => (
//   <AppLayout>
//     <SettingsLayout>{page}</SettingsLayout>
//   </AppLayout>
// )
```

### Layout Props (v3)

A layout declares defaults on its own props. A page can pass static props with a `[Layout, props]` tuple, or change them at runtime with `setLayoutProps()`. Props set with `setLayoutProps()` reset on the next visit unless `preserveState` is on; `resetLayoutProps()` clears them by hand.

```tsx
// resources/js/Layouts/AppLayout.tsx
export default function AppLayout({
  title = 'My App',
  showSidebar = true,
  children,
}: {
  title?: string
  showSidebar?: boolean
  children: ReactNode
}) {
  return (
    <>
      <header>{title}</header>
      {showSidebar && <aside>Sidebar</aside>}
      <main>{children}</main>
    </>
  )
}
```

```tsx
// Static props: set once in the layout definition
Dashboard.layout = [AppLayout, { title: 'Dashboard' }]
```

```tsx
// Dynamic props: set from the page component
import { setLayoutProps } from '@inertiajs/react'

export default function Reports() {
  setLayoutProps({ title: 'Reports', showSidebar: false })

  return <h1>Reports</h1>
}
```

Priority, highest first: `setLayoutProps()`, then tuple props, then the layout's own defaults.

### Conditional Layouts

```tsx
// resources/js/Pages/Login.tsx
import GuestLayout from '@/Layouts/GuestLayout'
import { ReactNode } from 'react'

export default function Login() {
  return (
    <div>
      <h1>Login</h1>
      {/* Login form */}
    </div>
  )
}

// Different layout for auth pages
Login.layout = (page: ReactNode) => <GuestLayout>{page}</GuestLayout>
```

### Layout Without Persistence

```tsx
// When you DON'T want persistence (rare)
export default function SpecialPage() {
  return <div>No layout</div>
}

// Explicitly no layout
SpecialPage.layout = (page: ReactNode) => page
```

## Benefits

- State preserved between page navigations
- Audio/video continues playing
- Form inputs in navigation preserved
- Scroll position in sidebars maintained
- Better perceived performance

Reference: [Inertia.js Layouts (v3)](https://inertiajs.com/docs/v3/the-basics/layouts)
