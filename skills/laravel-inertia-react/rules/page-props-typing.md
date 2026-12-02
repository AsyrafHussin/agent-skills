---
section: page-components
priority: critical
description: Type-safe page props with TypeScript interfaces extending base PageProps
keywords: [typescript, props, typing, interfaces, type-safety]
---

# Page Props Typing

All Inertia page props should be strongly typed using TypeScript interfaces that extend a base PageProps type containing shared data.

## Bad Example

```tsx
// Anti-pattern: Using any or missing types
export default function Users({ users, filters }: any) {
  return (
    <div>
      {users.map((user) => (
        <div key={user.id}>{user.name}</div>
      ))}
    </div>
  );
}

// Anti-pattern: Inline typing without extending base props
export default function Users({
  users
}: {
  users: { id: number; name: string }[]
}) {
  // Missing auth, flash, and other shared props
}
```

## Good Example

```tsx
// resources/js/types/index.d.ts
import type { PageProps as InertiaPageProps } from '@inertiajs/core';

export interface User {
  id: number;
  name: string;
  email: string;
  email_verified_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PaginationLink {
  url: string | null; // null for a disabled Previous/Next and for "..." gaps
  label: string;
  page?: number | null; // target page; null for a disabled Previous/Next, absent on "..." gaps
  active: boolean;
}

// What a paginator from ->paginate() sends: everything at the top level, with
// `links` as an array. (An API resource collection instead nests the counts under
// `meta` and the first/last/prev/next URLs under `links`: type that separately.)
export interface PaginatedData<T> {
  data: T[];
  links: PaginationLink[];
  current_page: number;
  from: number | null;
  last_page: number;
  path: string;
  per_page: number;
  to: number | null;
  total: number;
  first_page_url: string;
  last_page_url: string;
  next_page_url: string | null;
  prev_page_url: string | null;
}

// Extend Inertia's base type: usePage<T>() requires T to satisfy it
export interface PageProps extends InertiaPageProps {
  auth: {
    user: User;
  };
  flash: {
    success?: string;
    error?: string;
  };
  ziggy: {
    url: string;
    port: number | null;
    defaults: Record<string, unknown>;
    routes: Record<string, unknown>;
  };
}

// resources/js/Pages/Users/Index.tsx
import { PageProps, PaginatedData, User } from '@/types';

interface Filters {
  search: string;
  role: string;
  status: 'active' | 'inactive' | 'all';
}

interface UsersIndexProps extends PageProps {
  users: PaginatedData<User>;
  filters: Filters;
  roles: { value: string; label: string }[];
}

export default function Index({ auth, users, filters, roles }: UsersIndexProps) {
  return (
    <div>
      <h1>Users ({users.total})</h1>
      {users.data.map((user) => (
        <UserCard key={user.id} user={user} />
      ))}
    </div>
  );
}
```

## Why

Proper props typing is essential for Inertia applications:

1. **Contract Enforcement**: Types create a contract between Laravel controllers and React components
2. **IDE Support**: Autocomplete and inline documentation improve developer productivity
3. **Error Prevention**: Catch typos and missing properties before runtime
4. **Refactoring Safety**: TypeScript will flag all affected components when data shapes change
5. **Documentation**: Types serve as living documentation for the data flow
6. **Shared Data Access**: Extending PageProps ensures access to auth, flash messages, and Ziggy routes
