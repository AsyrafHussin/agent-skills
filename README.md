# Agent Skills

![Release](https://img.shields.io/github/v/release/AsyrafHussin/agent-skills?style=flat-square) ![Stars](https://img.shields.io/github/stars/AsyrafHussin/agent-skills?style=flat-square) ![License](https://img.shields.io/github/license/AsyrafHussin/agent-skills?style=flat-square)

A collection of skills for AI coding agents. Works with Claude Code, Cursor, Codex, and [70+ agents](https://github.com/vercel-labs/skills#supported-agents).

Skills follow the [Agent Skills](https://agentskills.io/) specification. Discover more at [skills.sh](https://skills.sh).

## Skills at a glance

| Area | Skills |
|---|---|
| **Laravel & PHP** | [laravel-best-practices](#laravel-best-practices) · [php-best-practices](#php-best-practices) · [laravel-inertia-react](#laravel-inertia-react) · [laravel-owasp-security](#laravel-owasp-security) · [laravel-database-optimization](#laravel-database-optimization) · [laravel-testing](#laravel-testing) · [laravel-queues](#laravel-queues) · [laravel-ai-sdk](#laravel-ai-sdk) · [laravel-mcp](#laravel-mcp) |
| **Laravel for Rust** | [laravel-rust-best-practices](#laravel-rust-best-practices) · [laravel-rust-testing](#laravel-rust-testing) · [laravel-php-to-rust](#laravel-php-to-rust) · [laravel-rust-audit](#laravel-rust-audit) · [rust-for-laravel-developers](#rust-for-laravel-developers) |
| **Laravel for Go** | [laravel-go-best-practices](#laravel-go-best-practices) · [laravel-go-testing](#laravel-go-testing) · [laravel-php-to-go](#laravel-php-to-go) · [laravel-go-audit](#laravel-go-audit) · [go-for-laravel-developers](#go-for-laravel-developers) |
| **React & Frontend** | [typescript-react-patterns](#typescript-react-patterns) · [react-vite-best-practices](#react-vite-best-practices) · [state-management](#state-management) · [tailwind-best-practices](#tailwind-best-practices) · [web-design-guidelines](#web-design-guidelines) |
| **Testing** | [testing-best-practices](#testing-best-practices) · [e2e-playwright-testing](#e2e-playwright-testing) · [test-slop](#test-slop) |
| **Code Quality** | [code-slop](#code-slop) · [technical-debt](#technical-debt) · [clean-code-principles](#clean-code-principles) |
| **API, SEO & Workflow** | [api-design-patterns](#api-design-patterns) · [seo-best-practices](#seo-best-practices) · [git-workflow](#git-workflow) · [project-docs](#project-docs) · [prd-writing](#prd-writing) |

35 skills. Install all with `npx skills add AsyrafHussin/agent-skills`, or pick one with `--skill <name>`.

## Installation

### Using npx (recommended)

```bash
# Install all skills
npx skills add AsyrafHussin/agent-skills

# Install a specific skill
npx skills add AsyrafHussin/agent-skills --skill laravel-best-practices

# Install multiple skills
npx skills add AsyrafHussin/agent-skills --skill laravel-best-practices --skill seo-best-practices

# Install globally (available across all projects)
npx skills add AsyrafHussin/agent-skills -g

# Install to a specific agent
npx skills add AsyrafHussin/agent-skills -a claude-code

# List available skills without installing
npx skills add AsyrafHussin/agent-skills --list
```

| Scope | Flag | Location (Claude Code) | Use Case |
|-------|------|----------|----------|
| Project | (default) | `.claude/skills/` | Shared with team via git |
| Global | `-g` | `~/.claude/skills/` | Available across all projects |

Other agents use their own folder (see the CLI's [agent list](https://github.com/vercel-labs/skills/blob/main/docs/agents.md)). A project install keeps one copy in `.agents/skills/` and links each agent's folder to it.

### Manual installation

```bash
git clone https://github.com/AsyrafHussin/agent-skills.git

# Copy all skills
cp -r agent-skills/skills/* .claude/skills/

# Or copy a single skill
cp -r agent-skills/skills/laravel-best-practices .claude/skills/
```

Each skill contains `SKILL.md`, `AGENTS.md`, `README.md`, `metadata.json` and `rules/` (some also ship `scripts/`).

### Managing skills

```bash
npx skills list              # List installed skills
npx skills find laravel      # Search for skills
npx skills remove            # Remove installed skills
npx skills update            # Update all skills to latest
```

### Using with Laravel Boost

[Laravel Boost](https://laravel.com/docs/boost) ships two skills with the same names as skills in this repo: `laravel-best-practices` and `testing-best-practices`. Both tools write the skill to the same folder (for Claude Code, `.claude/skills/<name>/`), so the last one to install or update wins. The other 33 skills here do not clash.

Pick one of these (each was tested with Laravel 13 and Boost 2.10):

**1. Keep both: install ours under another name.** The renamed skills survive `boost:update`, and `npx skills update` keeps the new names.

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-best-practices --rename laravel-13-patterns
npx skills add AsyrafHussin/agent-skills --skill testing-best-practices --rename ts-testing-best-practices
```

**2. Use ours instead of Boost's.** Run `boost:update` once after excluding, before installing ours: that update deletes the excluded folders, including our copy if it is already there.

```bash
php artisan vendor:publish --tag=boost-config   # config/boost.php is not published by default
```

```php
// config/boost.php
'skills' => [
    'exclude' => ['laravel-best-practices', 'testing-best-practices'],
],
```

```bash
php artisan boost:update        # removes Boost's copies
npx skills add AsyrafHussin/agent-skills --skill laravel-best-practices --skill testing-best-practices
```

**3. Make ours Boost's override.** Boost uses a skill in `.ai/skills/<name>/` in place of its built-in one with the same name, and links `.claude/skills/<name>` to it.

```bash
git clone --depth 1 https://github.com/AsyrafHussin/agent-skills /tmp/agent-skills
mkdir -p .ai/skills
cp -R /tmp/agent-skills/skills/laravel-best-practices /tmp/agent-skills/skills/testing-best-practices .ai/skills/
php artisan boost:update
```

`npx skills update` does not refresh `.ai/skills`; copy the folders again to update them.

### Using with Laravel for Rust

[Laravel for Rust](https://laravel.com/rust) (in beta) ships its own agent skills: every new app has `AGENTS.md`, `CLAUDE.md` and seven skills in `.agents/skills/`, and the `laravel-rust` crate bundles docs that match the installed version. Use those to write the Rust side, with [laravel-rust-best-practices](#laravel-rust-best-practices) for the mistakes that compile but behave wrongly and [laravel-rust-testing](#laravel-rust-testing) for tests that pass while the app is broken. To move an existing Laravel PHP app over, use [laravel-php-to-rust](#laravel-php-to-rust); to write, review or explain the Rust language itself in PHP terms, use [rust-for-laravel-developers](#rust-for-laravel-developers). None of the seven audits an app, so use [laravel-rust-audit](#laravel-rust-audit) for that. The `laravel-*` skills for Laravel on PHP (all but the Rust and Go ones, and `laravel-inertia-react`, below) and `test-slop` each say they do not apply when `Cargo.toml` depends on `laravel-rust`. `code-slop` and `technical-debt` still review the frontend, and say the Rust code was not reviewed.

A new Laravel for Rust app comes with Inertia, React, TypeScript and Tailwind. [laravel-inertia-react](#laravel-inertia-react) applies to its React side: its "Using with Laravel for Rust" section lists what to adapt (URL strings instead of Ziggy's `route()`, flash on `usePage().flash`, the app's shared props and paginator shape) and maps the PHP server code to Rust. These skills, which are not tied to PHP, also fit its frontend: [typescript-react-patterns](#typescript-react-patterns), [tailwind-best-practices](#tailwind-best-practices), [web-design-guidelines](#web-design-guidelines) and [e2e-playwright-testing](#e2e-playwright-testing). Skip their few Laravel PHP examples, such as the Sanctum auth check in e2e-playwright-testing and the Blade path in the Tailwind v3 config. [api-design-patterns](#api-design-patterns) is not tied to a language either.

### Using with Laravel for Go

[Laravel for Go](https://laravel.com/go) (in beta) also ships its own agent skills: every new app has `AGENTS.md`, `CLAUDE.md` and seven skills in `.agents/skills/`, and the `go.laravel.com` module bundles docs that match the installed version (`.agents/skills/writing-laravel-go-apps/scripts/docs-path.sh` prints their path). Use those to write the Go side, with [laravel-go-best-practices](#laravel-go-best-practices) for the mistakes that compile but behave wrongly and [laravel-go-testing](#laravel-go-testing) for tests that pass while the app is broken. To move an existing Laravel PHP app over, use [laravel-php-to-go](#laravel-php-to-go); to write, review or explain the Go language itself in PHP terms, use [go-for-laravel-developers](#go-for-laravel-developers). None of the seven audits an app, so use [laravel-go-audit](#laravel-go-audit) for that. The `laravel-*` skills for Laravel on PHP (all but the Rust and Go ones, and `laravel-inertia-react`, below) and `test-slop` each say they do not apply when `go.mod` requires `go.laravel.com`. `code-slop` and `technical-debt` still review the frontend, and say the Go code was not reviewed.

A new Laravel for Go app comes with Inertia, React, TypeScript and Tailwind. [laravel-inertia-react](#laravel-inertia-react) applies to its React side: its "Using with Laravel for Go" section lists what to adapt (URL strings instead of Ziggy's `route()`, flash on `usePage().flash`, the app's shared props and paginator shape, `inertia.Optional` rather than `inertia.Lazy`) and maps the PHP server code to Go. [typescript-react-patterns](#typescript-react-patterns), [tailwind-best-practices](#tailwind-best-practices), [web-design-guidelines](#web-design-guidelines), [e2e-playwright-testing](#e2e-playwright-testing) and [api-design-patterns](#api-design-patterns) are not tied to PHP; skip their few Laravel PHP examples.

## Available Skills

### Laravel & PHP

#### [laravel-best-practices](skills/laravel-best-practices)

Laravel 13 conventions and architecture. Contains 32 rules across 7 categories, including controller attributes, Eloquent model attributes, JSON:API resources and vector search.

**Example:** `Review this Laravel controller for best practices`

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-best-practices
```

Using Laravel Boost? See [Using with Laravel Boost](#using-with-laravel-boost): Boost ships a skill with the same name.

---

#### [php-best-practices](skills/php-best-practices)

Modern PHP 8.0–8.6 patterns, type system, PSR standards, and SOLID principles. Contains 57 rules across 7 categories, each annotated with its minimum PHP version, so advice matches the project's `composer.json`. Covers PHP 8.6: partial function application (`str_replace(' ', '-', ?)`), readonly property defaults, `clamp()`, `Time\Duration`, stream errors as exceptions, the new secure session defaults, and a table of 8.6 deprecations to flag in reviews.

**Example:** `Review my PHP class for SOLID principles` · `What should change when we move this project to PHP 8.6?`

```bash
npx skills add AsyrafHussin/agent-skills --skill php-best-practices
```

---

#### [laravel-inertia-react](skills/laravel-inertia-react)

Laravel + Inertia.js 3 + React 19 full-stack patterns, written for Laravel 13 (Inertia 3 needs Laravel 11.35 or later). Contains 27 rules across 5 categories covering page components, deferred props, the `<Form>` component and `useForm`, `useHttp`, navigation, shared data, and layouts, with an Inertia v3 upgrade notes section. Also covers the React side of Laravel for Rust and Laravel for Go apps, with the server code mapped to each (see [Using with Laravel for Rust](#using-with-laravel-for-rust) and [Using with Laravel for Go](#using-with-laravel-for-go)).

**Example:** `How do I share data from Laravel to a React component with Inertia?`

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-inertia-react
```

---

#### [laravel-owasp-security](skills/laravel-owasp-security)

OWASP Top 10:2025 security audit and secure coding guide for Laravel + React/Inertia.js. Contains 12 rules, including Inertia data exposure and CSRF with Inertia 3. Audit mode reports real vulnerabilities, not a checklist: each finding states who can do what, is proved with a Pest test, and is marked Confirmed, Needs validation or Hardening. In a blind test on an app with planted flaws, it found all three and raised no false alarms.

**Example:** `Run OWASP security audit on my Laravel app`

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-owasp-security
```

---

#### [laravel-database-optimization](skills/laravel-database-optimization)

Laravel 13 database optimization. Contains 33 rules across 9 categories covering N+1 prevention, indexing strategies, Eloquent performance, Redis caching, cursor pagination, transactions, zero-downtime migrations, naming conventions, and query debugging.

**Example:** `Optimize the database queries in this controller`

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-database-optimization
```

---

#### [laravel-testing](skills/laravel-testing)

Laravel 13 testing with Pest 4 (PHP 8.3) or Pest 5 (PHP 8.4+), and PHPUnit 12 or 13. Contains 24 rules across 6 categories covering HTTP feature tests, model factories, database assertions, facade faking (Mail, Queue, Notification, Event, Storage, AI SDK), authentication testing, and test organisation patterns. Detects Pest or PHPUnit automatically from `composer.json`.

**Example:** `Write feature tests for this Laravel controller`

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-testing
```

---

#### [laravel-queues](skills/laravel-queues)

Production-grade queue patterns for **Laravel 13 (MySQL + Redis)**. 22 rules across 6 categories: driver choice (database/redis/sqs), job design (`ShouldQueue`, `#[WithoutRelations]`, idempotency, `#[DebounceFor]`), retry & failure (`#[Tries]`, `#[Backoff]`, `#[FailOnTimeout]`, `#[RetryFor]`, `FailOnException`, `failed()`), worker scaling and Supervisor config, `Bus::batch` vs `Bus::chain`, and when to adopt Horizon.

**Example:** `Audit our queue setup` or `Review this job class`

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-queues
```

---

#### [laravel-ai-sdk](skills/laravel-ai-sdk)

Laravel AI SDK (`laravel/ai` 1.x) for building AI-powered features. Contains 19 rules across 7 categories covering agents, step middleware, tools with human approval, prompt caching and usage, structured output, streaming, images, audio, embeddings, vector stores, failover, and testing with fakes.

**Example:** `Create an AI agent that analyzes sales transcripts`

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-ai-sdk
```

---

#### [laravel-mcp](skills/laravel-mcp)

Laravel MCP server development (`laravel/mcp` 1.x, MCP revision 2026-07-28). Contains 8 rules across 5 categories covering server creation, tools with schemas, tool catalogs and progress, prompts, resources, authentication (OAuth/Sanctum), and testing.

**Example:** `Create an MCP tool that exposes weather data to AI clients`

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-mcp
```

---

### Laravel for Rust

#### [laravel-rust-best-practices](skills/laravel-rust-best-practices)

Best practices for apps built with Laravel for Rust (`laravel-rust` 0.1.x). Contains 30 rules across 7 categories covering data, authorization, architecture, HTTP, runtime, background work and operations. Each rule shows the common version, usually code that compiles but behaves wrongly, such as a relationship read without eager loading (a `500`), a PATCH that clears omitted columns, a nested route that serves another user's record, an HTTP `500` handled as success, or a background task lost on restart, and the version to write. Includes a review checklist. Every Rust example compiles against `laravel-rust` 0.1.4, and the main claims were tested on that version.

**Example:** `Review this Laravel for Rust handler module for bugs that compile`

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-rust-best-practices
```

---

#### [laravel-rust-testing](skills/laravel-rust-testing)

Testing Laravel for Rust apps with `#[laravel::test]` (`laravel-rust` 0.1.x). Contains 20 rules across 6 categories covering fakes, HTTP, setup, database, background work and time. Each rule shows a test that passes while the app is broken (or fails for the wrong reason), such as a dropped fake, `acting_as` hiding a broken logout, `assert_valid` passing on a `500`, an unawaited database assertion, an unasserted job or stacked fakes, and the test to write. Includes a review checklist for test suites. Every example compiles against `laravel-rust` 0.1.4, every recommended test was run and passes against a test app on that version, and the main claims were tested there.

**Example:** `Review these Laravel for Rust tests for ones that pass while the app is broken`

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-rust-testing
```

---

#### [laravel-php-to-rust](skills/laravel-php-to-rust)

Port a Laravel PHP (Laravel 13) app, or Laravel PHP habits, to Laravel for Rust (`laravel-rust` 0.1.x). Contains 28 rules across 9 categories that map each Laravel PHP concept to its Rust equivalent, list the PHP features with no equivalent and what replaces them, and flag differences that compile but behave differently. Every Rust example compiles against `laravel-rust` 0.1.4, and the main differences were tested on that version.

**Example:** `Port this Laravel controller and its form request to Laravel for Rust`

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-php-to-rust
```

---

#### [laravel-rust-audit](skills/laravel-rust-audit)

Security and correctness audit for Laravel for Rust apps (`laravel-rust` 0.1.x). Contains 26 rules across 9 categories, covering authorization, nested routes, broadcast channels, signed links, raw SQL, shell commands, templates, data sent to the browser, uploads, login throttling, email verification, configuration and CORS, background jobs and workflows, runtime errors and tests. Every Rust example compiles against `laravel-rust` 0.1.4, and the main claims were tested on that version.

**Example:** `Audit this Laravel for Rust app for security issues`

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-rust-audit
```

---

#### [rust-for-laravel-developers](skills/rust-for-laravel-developers)

Write Rust for Laravel and PHP developers, review existing Rust for PHP habits, and explain Rust errors in PHP terms, in Laravel for Rust or any other Rust project. Contains 25 rules across 9 categories covering truthiness and mutability, ownership, `Option` instead of null, PHP arrays to structs and maps, strings and numbers, `Result` instead of exceptions, traits instead of inheritance, iterators instead of Collection chains, async, modules, Cargo and tooling. Each rule shows the PHP behaviour (checked on PHP 8.4, and on Laravel 13 for Collections), what the PHP habit does in Rust, and the idiomatic version. Every Rust code block compiles with rustc 1.100 (edition 2024).

**Example:** `Review this Rust module for PHP habits` or `I know Laravel; explain this Rust borrow error`

```bash
npx skills add AsyrafHussin/agent-skills --skill rust-for-laravel-developers
```

---

### Laravel for Go

#### [laravel-go-best-practices](skills/laravel-go-best-practices)

Best practices for apps built with Laravel for Go (`go.laravel.com` 0.1.x, in beta). Contains 42 rules across 7 categories covering data, authorization, architecture, HTTP, runtime, background work and operations. Each rule shows the common version, usually code that compiles but behaves wrongly, such as `model.Save` zeroing columns a form did not send, `r` inside `db.Transaction` escaping the transaction, `r.Bind` skipping a form's `Authorize`, a bare goroutine that dies with the request, or a job that runs once and is never retried, and the version to write. Includes a review checklist. Every Go example compiles against `go.laravel.com` v0.1.0, and the main claims were tested on that version.

**Example:** `Review this Laravel for Go handler package for bugs that compile`

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-go-best-practices
```

---

#### [laravel-go-testing](skills/laravel-go-testing)

Testing Laravel for Go apps with `go test` and `laraveltest` (`go.laravel.com` 0.1.x). Contains 28 rules across 6 categories covering fakes, HTTP, setup, database, background work and time. Each rule shows a test that passes while the app is broken (or fails for the wrong reason, or is flaky), such as the sync queue hiding a missing delay, a fake installed after the request, `ActingAs` hiding a broken logout or API guard, `AssertValid` passing on a `500`, a followed redirect hiding a `500`, a hard-coded ID on SQLite, or `AssertSucceeded` on a job that did nothing, and the test to write. Includes a review checklist for test suites. Every example compiles against `go.laravel.com` v0.1.0, and the examples were run against a working and a deliberately broken test app (two rules are proved by repeated runs instead).

**Example:** `Review these Laravel for Go tests for ones that pass while the app is broken`

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-go-testing
```

---

#### [laravel-php-to-go](skills/laravel-php-to-go)

Port a Laravel PHP (Laravel 13) application, or Laravel PHP habits, to Laravel for Go (`go.laravel.com` 0.1.x). Contains 32 rules across 9 categories covering the porting method, data, HTTP, auth, application services, background work, tests, deployment and views. Each rule maps the PHP concepts to their Go equivalents, lists the PHP features with no equivalent and what replaces them, and shows the PHP habit that compiles in Go but behaves differently, such as a listener left out of `listeners.All` never running, `model.Save` overwriting another request's change, morph types stored as `App\Models\Post` becoming invisible, a form's `Authorize` running before the body is bound, a Sanctum token rejected by the docs' guard, or `ActingAs` written as a statement. Every Go example compiles against `go.laravel.com` v0.1.0 as a file of a test app, and the main differences were tested there.

**Example:** `Port this Laravel controller and its form request to Laravel for Go`

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-php-to-go
```

---

#### [laravel-go-audit](skills/laravel-go-audit)

Security and correctness audit for Laravel for Go apps (`go.laravel.com` 0.1.x). Contains 28 rules across 9 categories covering the audit method, access control, input and queries, data exposure, authentication, configuration, background work, runtime and proof tests. A four-step method (version and bundled docs, `route:list --json`, search patterns, proof tests) with verdicts, calibrated severity, a report template and a list of what the framework already rejects. Each rule says how to find the hole, such as a dropped `auth.Authorize` result, a nested child found by its own ID, `r.Bind` into a model, `WhereRaw(fmt.Sprintf(...))`, `process.Shell`, SSRF through the HTTP client, `template.HTML`, an upload stored under the browser's name, a hidden Inertia prop, or trusted proxies set to any address. Every Go example compiles against `go.laravel.com` v0.1.0 as a file of a test app, and the main exploits were proven there by tests.

**Example:** `Audit this Laravel for Go app for security holes`

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-go-audit
```

---

#### [go-for-laravel-developers](skills/go-for-laravel-developers)

Write Go for Laravel and PHP developers, review Go for PHP habits, and explain Go errors in PHP terms, in Laravel for Go or any other Go project. Contains 29 rules across 9 categories covering mindset, values and pointers, types, errors, interfaces and generics, collections, concurrency, modules and tooling. Each rule shows the PHP behaviour, what changes in Go, and what the PHP habit does there, such as a sorted or appended slice changing the caller's data, a write to a nil map panicking, `strconv.Atoi` rejecting what `(int)` accepts, a nil pointer returned as `error` not being `nil`, `==` failing on a wrapped error, or a package-level map ending the server with `concurrent map writes`. Every Go block compiles with Go 1.27 as a file of a test lab, every PHP block runs with assertions on PHP 8.4, and the behaviour claims were checked by tests.

**Example:** `Review this Go code for PHP habits`

```bash
npx skills add AsyrafHussin/agent-skills --skill go-for-laravel-developers
```

---

### React & Frontend

#### [typescript-react-patterns](skills/typescript-react-patterns)

Type-safe React 19 with TypeScript (5.x to 7). Contains 36 rules across 7 categories covering component typing (`ref` as a prop), hooks (`useActionState`, `useOptimistic`, `useEffectEvent`), event handling, refs, generics, context, utility types, and a TypeScript 7 tsconfig.

**Example:** `How do I properly type this React component with TypeScript?`

```bash
npx skills add AsyrafHussin/agent-skills --skill typescript-react-patterns
```

---

#### [react-vite-best-practices](skills/react-vite-best-practices)

React + Vite 8 performance optimization (Rolldown, Oxc, `@vitejs/plugin-react` 6). Contains 24 rules across 6 categories covering build config (`rolldownOptions`, `codeSplitting` groups, Oxc minification, tree shaking), code splitting (React.lazy, Suspense), asset handling, environment config, React Compiler setup, and bundle analysis.

**Example:** `Optimize the Vite build and bundle size for this React app`

```bash
npx skills add AsyrafHussin/agent-skills --skill react-vite-best-practices
```

---

#### [state-management](skills/state-management)

Server state with TanStack Query v5 and client state with Zustand v5. Contains 27 rules across 5 categories covering queries, `queryOptions` and `skipToken`, Suspense, mutations, optimistic updates, caching, and Zustand stores.

**Example:** `How do I manage server state with React Query?`

```bash
npx skills add AsyrafHussin/agent-skills --skill state-management
```

---

#### [tailwind-best-practices](skills/tailwind-best-practices)

Tailwind CSS v4 best practices (tested on 4.3), with v3.4 as legacy. Contains 30 rules across 5 categories covering responsive design, dark mode (media by default, class via `@custom-variant`), component patterns, configuration, v4.1–4.3 utilities, and v3-to-v4 migration.

**Example:** `Review my Tailwind classes for best practices`

```bash
npx skills add AsyrafHussin/agent-skills --skill tailwind-best-practices
```

---

#### [web-design-guidelines](skills/web-design-guidelines)

WCAG 2.2 accessibility, semantic HTML, keyboard navigation, forms, and performance. Contains 24 rules across 4 categories, including the criteria new in WCAG 2.2. Supports accessibility audit mode with PASS/FAIL checklist output.

**Example:** `Run accessibility audit on this project` or `Review this component for accessibility`

```bash
npx skills add AsyrafHussin/agent-skills --skill web-design-guidelines
```

---

### Testing

#### [testing-best-practices](skills/testing-best-practices)

Unit, integration, and E2E testing with TypeScript and Vitest 5 (MSW 3, Testing Library). Contains 36 rules across 7 categories covering test structure (AAA), isolation, fake timers, user-facing queries, assertions, test data factories, mocking, coverage strategy, and test performance (`test.projects`, `maxWorkers`).

**Example:** `Write Vitest tests for this TypeScript module`

```bash
npx skills add AsyrafHussin/agent-skills --skill testing-best-practices
```

Using Laravel Boost? See [Using with Laravel Boost](#using-with-laravel-boost): Boost ships a skill with the same name.

---

#### [e2e-playwright-testing](skills/e2e-playwright-testing)

End-to-end browser testing with Playwright 1.65+ (Node 22+). Contains 10 rules across 6 categories covering locator strategies, authentication reuse (storageState per role), React form gotchas (ISO values for date inputs, sr-only checkboxes), web-first assertions, aria snapshots, flaky-test tooling, and reliability. Includes stack detection for React/Inertia/Vue projects.

**Example:** `Write E2E tests for this login flow` or `Set up Playwright for this project`

```bash
npx skills add AsyrafHussin/agent-skills --skill e2e-playwright-testing
```

---

#### [test-slop](skills/test-slop)

Audit and safely prune a bloated **Laravel** test suite (Pest or PHPUnit), especially one grown by AI agents: copy-pasted tests, status-only checks, circular expectations, change-detectors, silent skips, slow setup. Every removal is gated on mutation testing — the tests that remain must still kill every mutant the removed test killed — and work goes one folder at a time. Ships a scanner, a slowest-tests report and a Pest / Infection mutation gate. 34 rules across 9 categories. Verdicts: KEEP / MERGE / STRENGTHEN / DELETE.

**`test-slop` vs `code-slop` vs `laravel-testing` — which to pick?**

| Use `test-slop` when… | Use `code-slop` when… | Use `laravel-testing` when… |
|---|---|---|
| The suite already exists and nobody trusts it | Reviewing code (and its tests) for AI patterns | Writing new tests |
| Question: "Which tests can go, and how do we prove it?" | Question: "Is this clean code?" | Question: "How do I test this?" |
| Output: ledger + gated, per-folder changes | Output: diff verdicts | Output: tests written the Laravel way |

**Example:** `Audit the test suite for slop` or `Clean up tests/Feature/Orders without losing coverage`

```bash
npx skills add AsyrafHussin/agent-skills --skill test-slop
```

---

### Code Quality

#### [code-slop](skills/code-slop)

Code-quality enforcement for **PHP/Laravel and TypeScript/React** — catches the sloppy patterns that pass every metric but degrade the codebase: narration comments, generic names, premature interfaces, defensive overdose, mock-everything tests. 24 rules across 6 categories. Verdicts: CLEAN / SUSPICIOUS / INFLATED / CRITICAL.

**`code-slop` vs `technical-debt` — which to pick?**

| Use `code-slop` when… | Use `technical-debt` when… |
|---|---|
| Reviewing a PR — keeping the bar for clean code | Auditing the codebase for ranked debt to pay down |
| Concern is **taste**: comments, naming, over-engineering, defensive overdose, test quality | Concern is **metrics**: complexity, duplication, CVEs, missing indexes, N+1 queries |
| Question: "Is this clean code or sloppy patterns to reject?" | Question: "What should we refactor first?" |
| Output: classified diff verdicts (CLEAN / SUSPICIOUS / INFLATED / CRITICAL) | Output: ranked debt ledger (P0–P3) |

Run **both** for a full audit — taste check (`code-slop`) catches what metrics miss; metric audit (`technical-debt`) catches what taste-review misses.

**Example:** `Review this PR for code quality` or `Find sloppy patterns in app/Services/`

```bash
npx skills add AsyrafHussin/agent-skills --skill code-slop
```

---

#### [technical-debt](skills/technical-debt)

Technical debt audit and prioritization for **PHP/Laravel (MySQL) and Node/TypeScript/React**. Contains 42 rules across 10 categories. Produces a ranked debt ledger (effort × impact, P0–P3) and supports audit mode with PASS/FAIL/N/A output.

**Example:** `Audit technical debt in this project` or `What should we refactor first?`

```bash
npx skills add AsyrafHussin/agent-skills --skill technical-debt
```

---

#### [clean-code-principles](skills/clean-code-principles)

Language-agnostic SOLID, DRY, KISS principles and the repository pattern. Contains 23 rules for maintainable software.

**Example:** `Review this class for code smells and SOLID violations`

```bash
npx skills add AsyrafHussin/agent-skills --skill clean-code-principles
```

---

### API, SEO & Workflow

#### [api-design-patterns](skills/api-design-patterns)

RESTful API design patterns. Contains 38 rules across 7 categories covering resource design, error handling, security, pagination, versioning, response format, and OpenAPI documentation.

**Example:** `Review my API endpoints for REST best practices`

```bash
npx skills add AsyrafHussin/agent-skills --skill api-design-patterns
```

---

#### [seo-best-practices](skills/seo-best-practices)

SEO patterns for Laravel Blade and Laravel + Inertia.js + React. Contains 32 rules across 8 categories covering Core Web Vitals, meta tags, structured data (JSON-LD) including which rich results Google has retired, Open Graph, performance, and mobile-first indexing. Supports SEO audit mode with PASS/FAIL checklist output. Auto-detects project type.

**Example:** `Run SEO audit on this project` or `Set up Open Graph meta tags`

```bash
npx skills add AsyrafHussin/agent-skills --skill seo-best-practices
```

---

#### [git-workflow](skills/git-workflow)

Git workflow conventions for commits, branching, pull requests, and history management. Contains 31 rules covering conventional commits, git hooks, workflow strategies (GitHub Flow, GitFlow, Trunk-Based), monorepo workflows, git worktree, and .gitignore best practices.

**Example:** `Review my git workflow and suggest improvements`

```bash
npx skills add AsyrafHussin/agent-skills --skill git-workflow
```

---

#### [project-docs](skills/project-docs)

Documentation lifecycle for **PHP/Laravel and Node/TypeScript/React**. Contains 25 rules across 6 categories (structure, naming, essential files, quality, cleanup, lifecycle). Supports bootstrap, audit, and reference modes — including AI-slop detection in both file names (PLAN.md, IMPLEMENTATION-SUMMARY.md) and content (filler phrases, generic praise, closing sign-offs).

**Example:** `Set up docs for this project` or `Audit the markdown files in this repo`

```bash
npx skills add AsyrafHussin/agent-skills --skill project-docs
```

---

#### [prd-writing](skills/prd-writing)

Step-by-step workflow for writing Product Requirements Documents. 6-step process: assess project state, ask clarifying questions (with lettered options), draft using 12-section template, review, revise, and save. Contains 25 rules across 7 categories as supporting knowledge.

**Example:** `Write a PRD for this feature`

```bash
npx skills add AsyrafHussin/agent-skills --skill prd-writing
```

---

## License

[MIT](LICENSE)
