# Laravel + Inertia.js + React Skill for AI Agents

This document provides guidance for AI agents on how to effectively use the Laravel + Inertia.js + React skill patterns.

## Using with Laravel for Rust

A Laravel for Rust app (`laravel-rust` crate) whose frontend is Inertia React v3, as in both official starters (the base app and `laravel/laravel-rust-flux-react` ship `@inertiajs/react` v3), uses the React patterns in these rules: page components, `<Form>` and `useForm`, `<Link>` and `router`, layouts, `usePage`, and the client half of deferred props and partial reloads. Adapt these React details, and translate the PHP server code.

**React side**

- **No Ziggy**: there is no `route()` helper for the frontend. Many examples call it (15 rules, such as `nav-link-component`, `nav-programmatic` and `form-useform-basic`); write the app's URL instead, keeping parameters as path segments or query data (`route('posts.show', post.id)` becomes `` `/posts/${post.id}` ``; `route('users.index', { status: 'active' })` becomes `'/users?status=active'`). For active links, compare with `usePage().url` instead of `route().current(..)`. The official Flux starter kit writes URL strings this way. `shared-ziggy-routes` does not apply
- **Flash**: `inertia::flash(..)` "delivers the value in the page's `flash` field rather than its props", so read `usePage().flash` (or `page.flash` in a visit callback), with the key the server flashed, not `props.flash`. Where `shared-flash-messages` and `nav-programmatic` read `props.flash.success`, a handler that calls `inertia::flash("toast", ..)` is read as `usePage().flash.toast`; flash values are typed `unknown`, so check the type before rendering
- **Shared props are what the app shares**: the base starter shares `name` and `status`, and every page also gets `errors` and a `head` prop; the Flux starter adds `auth.user`, which is `null` for guests and carries the user's columns (`id`, `name`, `email`, `email_verified_at`, timestamps) with no roles or permissions. Type and read only what `HandleInertiaRequests::share` sends: drop `flash` and `ziggy` from the `PageProps` in `page-props-typing`, share role and permission arrays yourself before using `usePermissions` from `shared-auth-user`, and share the `app`, `config`, `features` and `settings` props before using `shared-app-config`. The examples that read `auth.user.name` (`page-component-structure`, `page-default-layout`, `layout-persistent`) assume a signed-in page in an app that shares `auth`; elsewhere guard `auth?.user`. The Flux starter declares shared props on `InertiaConfig` in `resources/js/types/inertia.d.ts`
- **Paginators**: a Rust `Paginator` serializes `data`, `total`, `current_page` and the page URLs at the top level, with `links` as an array of `{ url, label, page, active }` entries (`page` is `null` on a disabled Previous/Next and left out of `...` gap entries); there is no `meta` object. That is the `PaginatedData<T>` type in `page-props-typing`. Its page links keep only the `page` parameter ("navigating to page 2 drops active search or sort filters"), so the filtered lists in `nav-preserve-state` and `nav-replace-history` need `.with_query_string()` or `.appends(&filters)` on the paginator
- **Head**: the starters render head metadata on the server (`laravel::head`) and set `serverHead: true` in `app.tsx`, so crawlers see titles and social tags without JavaScript. Set the title, description, Open Graph tags and JSON-LD with `head::merge` in the handler, leave out the client `title` callback, and "reserve Inertia's `<Head>` component for tags the server doesn't render" (`page-head-management`)
- **Pages**: the starters have no `resolve` in `app.tsx`; the Inertia Vite plugin resolves pages from lowercase `resources/js/pages/`, and the Flux starter keeps layouts in `resources/js/layouts/`. Keep that, skip the `import.meta.glob('./Pages/**')` resolvers in `layout-persistent`, and set a default layout with the `layout` option
- **File uploads**: Inertia sends real `PUT` and `PATCH` requests, so `put(url)` with files works; a form that spoofs the method must put `_method` before its file inputs, as `form-file-uploads` does
- **Expired forms**: a request that fails the `Sec-Fetch-Site` same-origin check (an older browser, or plain HTTP) must carry the CSRF token; a missing or wrong token is then a `403` `TokenMismatch` error, not PHP's `419`, and Laravel sends an `X-CSRF-Error: token-mismatch` header with it. To send the user back to the form, register a renderer for `TokenMismatch` in `src/app.rs`; to keep unsaved input, listen for Inertia's `httpException` event and check that header (`<docs>/inertia.md`, Expired pages)

**Server side**

| In this skill (Laravel PHP) | In Laravel for Rust (`laravel-rust` 0.5.x) |
|---|---|
| `Inertia::render('Posts/Show', [...])` | `inertia::render("Posts/Show", props! { post => PostSummary::from(post) })` with a response struct; `props! { post }` would send every column (see `laravel-rust-best-practices`, `http-responses-send-only-needed`) |
| `HandleInertiaRequests::share()` in PHP | `impl inertia::Middleware for HandleInertiaRequests { async fn share(&self, request: &Request) -> laravel::Result<Props> }` in `src/http/middleware/` |
| Session flash shared as `props.flash` | `inertia::flash("toast", "Saved")?` before the redirect |
| `Inertia::defer`, `Inertia::optional`, `Inertia::merge`, `Inertia::always`, `Inertia::once` | `inertia::defer`, `inertia::optional`, `inertia::merge`, `inertia::always`, `inertia::once`, plus `inertia::lazy` |
| `Inertia::defer(fn () => .., 'charts')` and `rescue: true` | `inertia::defer(..).group("charts")` and `.rescue()` |
| Prop names | "Keys keep the exact casing you write, so `can_edit` stays `can_edit`"; write `canEdit => can_edit` if the frontend expects camelCase |
| Models in props | Models serialize every column by default; skip private fields with `#[serde(skip)]` or send a response struct |
| A controller returning JSON for `useHttp` (`nav-usehttp-requests`) | A handler returning `Json(..)`. Invalid input comes back as `422` JSON when the request expects JSON: an `api` route, an `Accept: application/json` header (which `useHttp` sends), or a non-Inertia XHR that accepts anything. Keep session-authenticated endpoints in the `web` group |
| Validation errors on an Inertia form | The same contract: an Inertia visit does not expect JSON, so an invalid `Valid<T>` on a web route with a session redirects back with the errors and old input, and `form.errors` and `<Form>` errors work unchanged. Only validation failures redirect this way; other errors keep their own response |

For the Rust server side, also read the app's `inertia-frontend` skill in `.agents/skills/`, `<docs>/inertia.md` and `<docs>/head.md` bundled with the crate, and `laravel-rust-best-practices`.

## Using with Laravel for Go

A Laravel for Go app (`go.laravel.com` module) is set up with Inertia React v3 from the start: the starter app (`laravel/go`) ships `@inertiajs/react` v3 with TypeScript and Vite, renders pages from `inertia.Render` and mounts them in `resources/js/app.tsx`. It uses the React patterns in these rules: page components, `<Form>` and `useForm`, `<Link>` and `router`, layouts, `usePage`, and the client half of deferred props and partial reloads. Adapt these React details, and translate the PHP server code.

**React side**

- **No Ziggy or Wayfinder**: Go has named routes, but only on the server (`urls.Route` in a handler, `route` in a template, `web.RedirectRoute`); the starter's `package.json` has neither Ziggy nor Wayfinder, and the bundled docs' React examples write URL strings (`<Link href="/dashboard">`, `post("/posts")`). In the 15 rules that call `route()` (such as `nav-link-component`, `nav-programmatic` and `form-useform-basic`), write the app's URL instead, keeping parameters as path segments or query data (`route('posts.show', post.id)` becomes `` `/posts/${post.id}` ``; `route('users.index', { status: 'active' })` becomes `'/users?status=active'`). For active links, compare with `usePage().url` instead of `route().current(..)`. When a page needs a URL only the server can build, such as a signed link, build it with `urls.Route` or `urls.SignedRoute` in the handler and pass it as a prop. `shared-ziggy-routes` does not apply
- **Flash**: `inertia.Flash(r, key, value)` "delivers the value in the page's `flash` field rather than its props", so read `usePage().flash` (or `page.flash` in a visit callback), with the key the server flashed, not `props.flash`. Where `shared-flash-messages` and `nav-programmatic` read `props.flash`, a handler that calls `inertia.Flash(r, "toast", ..)` is read as `usePage().flash.toast`; "Inertia types flash values as `unknown` by default", so check the type before rendering. Session flash set with `With` on a redirect is not page flash: the starter shares the session's `status`, so "The destination page receives the notice as `props.status`, not in its `flash` field"
- **Shared props are what the app shares**: the starter's `share` function in `bootstrap/app.go` sends `name` and `status`, and every page also gets `errors` and a `head` prop. It shares no `auth`: add `"auth.user"` to `share` first (the docs use `models.CurrentUser(r)`, which sends the user's JSON fields `id`, `name`, `email`, `email_verified_at`, `created_at` and `updated_at`, with no roles or permissions; "Pages receive `null` for guests"). Type and read only what `share` sends: drop `flash` and `ziggy` from the `PageProps` in `page-props-typing`, share role and permission arrays yourself before using `usePermissions` from `shared-auth-user` (a dotted key such as `"auth.permissions"` nests inside `auth`), and share the `app`, `config`, `features` and `settings` props before using `shared-app-config`. The examples that read `auth.user.name` (`page-component-structure`, `page-default-layout`, `layout-persistent`) assume a signed-in page in an app that shares `auth`; elsewhere guard `auth?.user`
- **Paginators**: a Go paginator from `Paginate` serializes `data`, `total`, `current_page` and the page URLs at the top level, with `links` as an array of `{ url, label, page, active }` entries (`page` is `null` on a disabled Previous/Next and left out of `...` gap entries); there is no `meta` object. That is the `PaginatedData<T>` type in `page-props-typing`. Its page links keep only the `page` parameter ("navigating to page 2 drops an active search or sort order"), so the filtered lists in `nav-preserve-state` and `nav-replace-history` need `.WithQueryString()` or `.Appends(url.Values{..})` on the paginator. `SimplePaginate` and `CursorPaginate` return other shapes ("`SimplePaginator` omits `last_page`, `last_page_url`, `links`, and `total`")
- **Head**: the starter renders head metadata on the server (`{{.Head}}` in `resources/views/app.html`) and sets `serverHead: true` in `app.tsx`, so crawlers see titles and social tags without JavaScript. Set the title, description and social tags with `head.Merge` in the handler, leave out the client `title` callback, and "keep Inertia's `<Head>` component for tags the server doesn't render" (`page-head-management`)
- **Pages**: the starter has no `resolve` in `app.tsx`; the Inertia Vite plugin resolves pages from lowercase `resources/js/pages/` ("Page components live in `resources/js/pages`"), and the app's `inertia-frontend` skill puts layouts in `resources/js/layouts/`. Keep that, skip the `import.meta.glob('./Pages/**')` resolvers in `layout-persistent`, and set a default layout with the `layout` option
- **File uploads**: Inertia sends real `PUT`, `PATCH` and `DELETE` requests, "so they don't need `_method`", and `put(url)` with files works; a form that spoofs the method must put `_method` before its file inputs, "because Laravel only looks for the field at the start of the body", as `form-file-uploads` does
- **CSRF**: as in Laravel PHP, the `ValidateCSRFToken` middleware puts the token in an `XSRF-TOKEN` cookie on `web` responses, and the Inertia client sends it back as `X-XSRF-TOKEN`, so `<Form>`, `useForm`, `router` and `useHttp` need nothing extra. The starter's root view has no `csrf-token` meta tag; a bare `fetch` does not read the cookie, so for requests that fail the same-origin check render `<meta name="csrf-token" content="{{csrfToken}}">` in `resources/views/app.html` and send it in an `X-CSRF-TOKEN` header
- **Expired forms**: a request that fails the `Sec-Fetch-Site` same-origin check (an older browser, or plain HTTP) must carry the CSRF token; a missing or wrong token is then a `403` `middleware.ErrCSRFTokenMismatch` error, not PHP's `419`, and Laravel sends an `X-CSRF-Error: token-mismatch` header with it. To send the user back to the form, match the error with `errors.Is` in the `Render` function of `web.Errors`; to keep unsaved input, listen for Inertia's `httpException` event and check that header (`<docs>/inertia.md`, Expired pages)

**Server side**

| In this skill (Laravel PHP) | In Laravel for Go (`go.laravel.com` 0.5.x) |
|---|---|
| `Inertia::render('Posts/Show', [...])` | `inertia.Render("Posts/Show", inertia.Props{"post": post})`, or `inertia.RenderPage` with a struct whose `json` tags name the props; `route.Inertia("/about", "About")` for a page with no handler logic |
| `HandleInertiaRequests::share()` in PHP | The `Share` function of `inertia.Middleware` in `bootstrap/app.go`, `func share(r *web.Request) (inertia.Props, error)`, plus `inertia.Share(r, key, value)` from a route group's middleware or a handler. "`Share` runs on every request before your handler", so wrap a value the handler changes in `inertia.Lazy` (see `laravel-go-best-practices`, `http-inertia-shared-props`) |
| Session flash shared as `props.flash` | `inertia.Flash(r, "toast", "Saved")` before `return web.Back()` or another redirect |
| `Inertia::optional(fn () => ..)` | `inertia.Optional(fn)`, "Sent only when a partial reload explicitly requests it." Not `inertia.Lazy`: Go's `Lazy` is "Evaluated only when the response includes the prop", and a first visit includes it |
| `Inertia::defer`, `Inertia::merge`, `Inertia::always`, `Inertia::once` | `inertia.Defer`, `inertia.Merge` (and `inertia.DeepMerge`), `inertia.Always`, `inertia.Once`, plus `inertia.Scroll` for `<InfiniteScroll>`. A prop function is `func(context.Context) (T, error)`, so a query's `Get` fits as it is |
| `Inertia::defer(fn () => .., 'charts')` and `rescue: true` | `inertia.Defer(fn, "charts")` and `.Rescue()` |
| Prop names | "Keys keep the exact casing you write", so `can_edit` stays `can_edit`; write `"canEdit": canEdit` if the frontend expects camelCase. A dotted key such as `"auth.permissions"` sets a nested prop |
| Models in props | A model encodes with its `json` tags (the starter's `User` sends `email_verified_at`); skip private fields with `json:"-"`, or send a response struct (see `laravel-go-best-practices`, `http-responses-send-only-needed`) |
| `redirect()->route('posts.index')` after a form | `web.RedirectRoute("posts.index")`, `web.Redirect("/posts")` or `web.Back()`. After a `PUT`, `PATCH` or `DELETE`, `inertia.Middleware` turns a `302` into a `303`, so the browser follows it with `GET` |
| A controller returning JSON for `useHttp` (`nav-usehttp-requests`) | A handler returning `web.JSON(..)`. Invalid input comes back as `422` JSON (`{"message": .., "errors": {"title": ["The title field is required."]}}`) when the request expects JSON: a route in `routes/api.go`, an `Accept` header that prefers JSON (which `useHttp` sends), or an `X-Requested-With: XMLHttpRequest` request whose `Accept` allows anything. Keep session-authenticated endpoints in `routes/web.go` |
| Validation errors on an Inertia form | The same contract: an Inertia visit does not expect JSON, so `r.Validate` with `web.Fail(err)` redirects back and "populates the page's `errors` prop with each field's first message", and `form.errors` and `<Form>` errors work unchanged. `AllErrors: true` on `inertia.Middleware` sends lists instead; `web.Invalid("name", "..")` adds an error the rules did not catch; a named bag arrives as `errors.login.email` |

For the Go server side, also read the app's `inertia-frontend` skill in `.agents/skills/`, `<docs>/inertia.md`, `<docs>/head.md` and `<docs>/pagination.md` bundled with the module, and `laravel-go-best-practices`; to port a Laravel PHP Inertia app, read `laravel-php-to-go` (`view-inertia`).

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

Each **Priority** below is the category's level, the same as in `SKILL.md`, `README.md`, `rules/_sections.md` and `metadata.json`. Individual rules carry their own priority in their frontmatter, which can be higher or lower than their category's (`nav-link-component` is critical, `shared-app-config` is medium).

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
**Priority**: HIGH | **Rules**: 6

SPA-like navigation without full page reloads:
- Link component for internal navigation
- Programmatic navigation with router
- External links and download handling
- State preservation during navigation
- History management with replace option
- `useHttp` for JSON requests that are not page visits

**When to reference**: Implementing navigation, links, routing, or programmatic page transitions.

### 4. Shared Data (HIGH)
**Priority**: HIGH | **Rules**: 4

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
import type { ReactNode } from 'react';

Dashboard.layout = (page: ReactNode) => <AppLayout>{page}</AppLayout>;

// v3: arrow-function layout components must be wrapped in an array
Dashboard.layout = [AppLayout];
```

## Best Practices for AI Agents

1. **Always Type Props**: Use TypeScript interfaces extending PageProps
2. **Use Named Routes**: In a Laravel PHP app, never hardcode URLs; use Ziggy's `route()` or Wayfinder, whichever the project uses (a Laravel for Rust or Laravel for Go app has neither: see Using with Laravel for Rust and Using with Laravel for Go)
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

- **PHP**: >= 8.2 (>= 8.3 for Laravel 13)
- **Laravel**: >= 11.35 (13.x)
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

**Version**: 1.3.4
**Last Updated**: December 2026
**Maintainer**: Asyraf Hussin
