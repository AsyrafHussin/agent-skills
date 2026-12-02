# Laravel + Inertia.js + React Skill for AI Agents

This document provides guidance for AI agents on how to effectively use the Laravel + Inertia.js + React skill patterns.

## Using with Laravel for Rust

A Laravel for Rust app (its `Cargo.toml` depends on the `laravel-rust` crate) uses the same `@inertiajs/react` v3 on the frontend, so the React patterns in these rules apply: page components, `<Form>` and `useForm`, `<Link>` and `router`, layouts, `usePage`, and the client half of deferred props and partial reloads. Adapt these React details, and translate the PHP server code.

**React side**

- **No Ziggy**: there is no `route()` helper for the frontend. Many examples call it (16 rules, such as `nav-link-component`, `nav-programmatic` and `form-useform-basic`); write the app's URL instead, keeping parameters as path segments or query data (`route('posts.show', post.id)` becomes `` `/posts/${post.id}` ``; `route('users.index', { status: 'active' })` becomes `'/users?status=active'`). For active links, compare with `usePage().url` instead of `route().current(..)`. The official Flux starter kit (`laravel/laravel-rust-flux-react`) writes URL strings this way. `shared-ziggy-routes` does not apply
- **Flash**: `inertia::flash(..)` "delivers the value in the page's `flash` field rather than its props", so read `usePage().flash` (or `page.flash` in a visit callback), with the key the server flashed, not `props.flash`
- **Shared props are what the app shares**: the base starter shares `name` and `status`; the Flux starter adds `auth.user`, which is `null` for guests. Type and read only what `HandleInertiaRequests::share` sends, and guard `auth?.user`. The Flux starter declares shared props on `InertiaConfig` in `resources/js/types/inertia.d.ts`
- **Paginators**: a Rust `Paginator` serializes `total`, `current_page` and the page URLs at the top level, with `links` as an array; there is no `meta` object. Type paginated props to match, or map them on the server
- **Pages**: the starter resolves pages from lowercase `resources/js/pages/` through the Inertia Vite plugin; adapt the `import.meta.glob('./Pages/**')` resolver shown in `layout-persistent`
- **File uploads**: Inertia sends real `PUT` and `PATCH` requests, so `put(url)` with files works; a form that spoofs the method must put `_method` before its file inputs

**Server side**

| In this skill (Laravel PHP) | In Laravel for Rust (`laravel-rust` 0.1.x) |
|---|---|
| `Inertia::render('Posts/Show', [...])` | `inertia::render("Posts/Show", props! { post })` |
| `HandleInertiaRequests::share()` in PHP | `impl inertia::Middleware for HandleInertiaRequests { async fn share(&self, request: &Request) -> laravel::Result<Props> }` in `src/http/middleware/` |
| Session flash shared as `props.flash` | `inertia::flash("toast", "Saved")?` before the redirect |
| `Inertia::defer`, `Inertia::optional`, `Inertia::merge`, `Inertia::always`, `Inertia::once` | `inertia::defer`, `inertia::optional`, `inertia::merge`, `inertia::always`, `inertia::once`, plus `inertia::lazy` |
| Prop names | "Keys keep the exact casing you write, so `can_edit` stays `can_edit`"; write `canEdit => can_edit` if the frontend expects camelCase |
| Models in props | Models serialize every column by default; skip private fields with `#[serde(skip)]` or send a response struct |
| A controller returning JSON for `useHttp` (`nav-usehttp-requests`) | A handler returning `Json(..)`; validation errors come back as `422` JSON for JSON requests. Keep session-authenticated endpoints in the `web` group |
| Validation errors on an Inertia form | The same contract: an invalid `Valid<T>` on a web route redirects back with errors, so `form.errors` and `<Form>` errors work unchanged |

For the Rust server side, also read the app's `inertia-frontend` skill in `.agents/skills/`, `<docs>/inertia.md` bundled with the crate, and `laravel-rust-best-practices`.

## Overview

This skill provides comprehensive patterns for building modern monolithic applications with Laravel backend, Inertia.js adapter, and React frontend. It covers 27 rules across 5 categories, written for Inertia v3.

## When to Apply This Skill

Apply this skill when:

- Building Laravel applications with Inertia.js and React
- Creating or modifying Inertia page components
- Implementing forms with the useForm hook
- Setting up navigation with Inertia's Link component
- Configuring shared data through HandleInertiaRequests
- Implementing persistent layouts
- Working with TypeScript in Inertia React apps
- Handling file uploads, validation, or flash messages

## Skill Categories

### 1. Page Components (CRITICAL)
**Priority**: CRITICAL | **Rules**: 7

Core patterns for structuring Inertia page components:
- Component structure with TypeScript interfaces
- Props typing extending PageProps
- Head management for SEO and meta tags
- Layout assignment using the layout property
- Scroll preservation during navigation
- Partial reloads for performance, `usePoll` for polling
- Deferred props with `Inertia::defer()` and `<Deferred>`

**When to reference**: Creating new pages, typing props, managing document head, or optimizing page loads.

### 2. Forms & Validation (CRITICAL)
**Priority**: CRITICAL | **Rules**: 9

Complete form handling with Inertia's useForm hook:
- Basic useForm setup and methods
- The `<Form>` component for simple forms
- Displaying Laravel validation errors
- File uploads with progress tracking
- Form state management (dirty, processing, errors)
- Data transformation before submission
- Reset and cleanup patterns

**When to reference**: Building forms, handling validation, file uploads, or managing form state.

### 3. Navigation (HIGH)
**Priority**: CRITICAL to HIGH | **Rules**: 6

SPA-like navigation without full page reloads:
- Link component for internal navigation
- Programmatic navigation with router
- External links and download handling
- State preservation during navigation
- History management with replace option
- `useHttp` for JSON requests that are not page visits

**When to reference**: Implementing navigation, links, routing, or programmatic page transitions.

### 4. Shared Data (HIGH)
**Priority**: CRITICAL to HIGH | **Rules**: 4

Global props shared across all pages:
- Authentication user data
- Flash messages from Laravel
- Ziggy routes for type-safe routing (Laravel's starter kits use Wayfinder)
- App configuration and feature flags

**When to reference**: Accessing user data, displaying flash messages, using Laravel routes in JS, or sharing global config.

### 5. Layouts (MEDIUM)
**Priority**: MEDIUM | **Rules**: 1

Persistent layout implementation:
- Layout property pattern
- Nested layouts (array form)
- Default layout with `createInertiaApp({ layout })`
- Layout props (tuple and `setLayoutProps`)
- State preservation across navigation
- Performance benefits

**When to reference**: Setting up layouts, preventing layout re-renders, or optimizing navigation performance.

## Integration Patterns

### Laravel Controller → Inertia Page

```php
// Laravel Controller
public function index(): Response
{
    return Inertia::render('Users/Index', [
        'users' => User::paginate(10),
        'filters' => request()->only('search', 'role'),
    ]);
}
```

```tsx
// React Page Component
interface Props extends PageProps {
    users: PaginatedData<User>;
    filters: { search: string; role: string };
}

export default function Index({ users, filters }: Props) {
    // Implementation
}
```

### HandleInertiaRequests → Shared Props

```php
// Laravel Middleware
public function share(Request $request): array
{
    return [
        'auth' => ['user' => $request->user()],
        'flash' => ['success' => session('success')],
    ];
}
```

```tsx
// React Usage
const { auth, flash } = usePage<PageProps>().props;
```

### Form Submission → Laravel Validation

```tsx
// React Form
const { data, setData, post, errors } = useForm({
    name: '',
    email: '',
});

post(route('users.store'));
```

```php
// Laravel Controller
public function store(StoreUserRequest $request)
{
    User::create($request->validated());
    return redirect()->route('users.index')
        ->with('success', 'User created!');
}
```

## Common Patterns to Recommend

### 1. Type-Safe Page Components

Always extend PageProps and define interfaces:

```tsx
interface Props extends PageProps {
    users: User[];
    stats: Stats;
}

export default function Dashboard({ auth, users, stats }: Props) {
    // auth comes from PageProps (shared data)
    // users and stats are page-specific props
}
```

### 2. Form Handling with useForm

Use the useForm hook for all forms:

```tsx
const { data, setData, post, processing, errors } = useForm({
    // initial values
});
```

### 3. Navigation with Link

Use Link for internal navigation:

```tsx
<Link href={route('users.show', user.id)}>View User</Link>
```

### 4. Programmatic Navigation

Use router for programmatic navigation:

```tsx
router.post(route('users.store'), data, {
    onSuccess: () => reset(),
});
```

### 5. Persistent Layouts

Assign layouts using the layout property:

```tsx
Dashboard.layout = (page) => <AppLayout>{page}</AppLayout>;

// v3: arrow-function layout components must be wrapped in an array
Dashboard.layout = [AppLayout];
```

## Best Practices for AI Agents

1. **Always Type Props**: Use TypeScript interfaces extending PageProps
2. **Use Named Routes**: In a Laravel PHP app, never hardcode URLs; use Ziggy's `route()` or Wayfinder, whichever the project uses (a Laravel for Rust app has neither: see Using with Laravel for Rust)
3. **Handle Errors**: Display validation errors inline with proper UX
4. **Preserve State**: Use preserveState for filters and preserveScroll for pagination
5. **Load on Demand**: Use `Inertia::optional()` or `Inertia::defer()` for expensive props (`Inertia::lazy()` was removed in v3)
6. **Flash Messages**: Set up flash message handling in layouts
7. **File Uploads**: Use progress tracking for file uploads
8. **External Links**: Use regular <a> tags, not Link component
9. **Dirty Tracking**: Warn users about unsaved changes
10. **Replace History**: Use replace: true for filters and search
11. **Non-Visit Requests**: Use `useHttp`, not Axios (Inertia v3 no longer ships it)

## Rule File Structure

Each rule file follows this pattern:

```markdown
---
section: [category]
priority: [level]
description: [one-line description]
keywords: [relevant, keywords]
---

# Rule Title

Explanation

## Bad Example
(anti-patterns)

## Good Example
(best practices with TypeScript and Laravel)

## Why
(benefits and reasoning)
```

## Quick Reference

| Task | Reference Rules |
|------|----------------|
| Create page component | page-component-structure, page-props-typing |
| Add form | form-useform-basic, form-validation-errors |
| Handle file upload | form-file-uploads, form-progress-indicator |
| Set up navigation | nav-link-component, nav-programmatic |
| Display flash messages | shared-flash-messages |
| Access current user | shared-auth-user |
| Use Laravel routes | shared-ziggy-routes |
| Create layout | layout-persistent |
| Partial reload / polling | page-partial-reloads |
| Load slow props after render | page-deferred-props |
| Simple form without state | form-component |
| JSON request, no page visit | nav-usehttp-requests |
| Preserve scroll | page-scroll-preservation |

## Tech Stack Requirements

- **PHP**: >= 8.3
- **Laravel**: >= 11.0 (13.x)
- **inertiajs/inertia-laravel**: >= 3.0
- **@inertiajs/react**: >= 3.0
- **React**: >= 19.0
- **Vite**: 8
- **TypeScript**: >= 6.0

## Official Documentation

- [Inertia.js](https://inertiajs.com/) - Core concepts and API
- [Laravel](https://laravel.com/docs) - Backend framework
- [React](https://react.dev/) - Frontend library
- [Inertia.js v3 Upgrade Guide](https://inertiajs.com/docs/v3/getting-started/upgrade-guide) - Breaking changes from v2
- [Ziggy](https://github.com/tighten/ziggy) - Laravel routes in JavaScript
- [Wayfinder](https://github.com/laravel/wayfinder) - Type-safe routes used by Laravel's starter kits

## Support

For issues or questions about this skill:
- Review the rule files in the `rules/` directory
- Check the examples in SKILL.md
- Refer to official documentation links above

---

**Version**: 1.2.0
**Last Updated**: December 2026
**Maintainer**: Asyraf Hussin
