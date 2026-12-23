# Agent Skills Repository

This repository contains comprehensive skills for AI coding agents, optimized for:
- React + Vite
- React + TypeScript
- Laravel 13 + Inertia.js 3 + React 19
- Laravel for Rust (best practices, testing, PostgreSQL database, porting from Laravel PHP, audit, AI SDK, and the Rust language for Laravel developers)
- Laravel for Go (best practices, testing, PostgreSQL database, porting from Laravel PHP, security audit, AI SDK, and the Go language for PHP developers)
- Tailwind CSS
- React Query + Zustand
- PHP 8.x (to 8.6)
- Clean Code & Design Patterns

## Skills Overview

| Skill | Rules | Priority Focus |
|-------|-------|----------------|
| api-design-patterns | 38 | REST, RFC 9457 errors, pagination, OpenAPI 3.2 |
| clean-code-principles | 23 | SOLID, DRY, KISS, repository pattern |
| code-slop | 24 | AI-slop in PHP/Laravel and TypeScript/React code |
| e2e-playwright-testing | 10 | Playwright 1.65 locators, auth, aria snapshots, flaky tests |
| git-workflow | 31 | Commits, branching, PRs (Git 2.23+) |
| laravel-ai-sdk | 21 | laravel/ai 1.x agents, sub-agents, tools, approvals, classification, embeddings, testing |
| laravel-best-practices | 32 | Architecture, Eloquent, security |
| laravel-database-optimization | 33 | Eloquent queries, indexing, caching, N+1 |
| laravel-go-best-practices | 42 | Laravel for Go (go.laravel.com 0.5.x) best practices: bugs that compile, with the fix |
| laravel-go-database | 29 | Laravel for Go (go.laravel.com 0.5.x) on PostgreSQL: indexes, locking, live schema changes, queries, types, connections, EXPLAIN |
| laravel-go-testing | 28 | Laravel for Go (go.laravel.com 0.5.x) tests: ones that pass while the app is broken, with the fix |
| laravel-php-to-go | 32 | Porting Laravel PHP (13.x) apps to Laravel for Go: the Go equivalents, what has none, and habits that behave differently |
| laravel-go-ai | 21 | Laravel for Go (go.laravel.com 0.5.x) AI SDK: tools, approvals, conversations, RAG and fakes, bugs that compile with the fix |
| laravel-go-audit | 28 | Security and correctness audit for Laravel for Go (go.laravel.com 0.5.x) apps, with the main exploits proven by tests |
| go-for-laravel-developers | 29 | The Go language for Laravel and PHP developers: PHP habits that compile in Go and do something else |
| laravel-inertia-react | 27 | Inertia 3 + React 19 pages, forms, deferred props |
| laravel-mcp | 9 | laravel/mcp 1.x servers, tools, prompts, resources, skills |
| laravel-owasp-security | 12 | OWASP Top 10:2025, secure coding, gated and test-proved audits |
| laravel-php-to-rust | 28 | Port Laravel PHP apps to Laravel for Rust (laravel-rust 0.5.x) |
| laravel-queues | 22 | Jobs, retries, batches, workers, Horizon |
| laravel-rust-ai | 18 | Laravel for Rust (laravel-rust 0.5.x) AI SDK: tools, approvals, conversations, RAG and fakes, bugs that compile with the fix |
| laravel-rust-audit | 26 | Laravel for Rust (laravel-rust 0.5.x) security and correctness audit |
| laravel-rust-best-practices | 30 | Laravel for Rust (laravel-rust 0.5.x) best practices: bugs that compile, with the fix |
| laravel-rust-database | 29 | Laravel for Rust (laravel-rust 0.5.x) on PostgreSQL: locking, queries, indexes, live schema changes, EXPLAIN, types, connections |
| laravel-rust-testing | 20 | Laravel for Rust (laravel-rust 0.5.x) tests: ones that pass while the app is broken, with the fix |
| laravel-testing | 24 | Pest 4/5 and PHPUnit 12/13, HTTP tests, factories, faking |
| php-best-practices | 57 | PHP 8.x (8.0–8.6), PSR, SOLID |
| prd-writing | 25 | PRD workflow, feature specs, requirements |
| project-docs | 25 | README, docs structure, freshness, AI-slop in docs |
| react-vite-best-practices | 24 | Vite 8 build optimization, code splitting |
| rust-for-laravel-developers | 25 | Write Rust for PHP developers, review Rust for PHP habits, explain Rust errors in PHP terms (edition 2024) |
| seo-best-practices | 32 | Meta tags, structured data, Core Web Vitals, SEO audit |
| state-management | 27 | TanStack Query v5, Zustand v5 |
| tailwind-best-practices | 30 | Tailwind v4 (3.4 legacy), responsive, dark mode |
| technical-debt | 42 | Debt audit and ledger for PHP/Laravel and Node/React |
| test-slop | 34 | Audit and prune a Laravel test suite, mutation-gated removals |
| testing-best-practices | 36 | Vitest 5, MSW 3, Testing Library, mocking, coverage |
| typescript-react-patterns | 36 | React 19 + TypeScript 7 type safety, generics |
| web-design-guidelines | 24 | Accessibility (WCAG 2.2), UX, audit |

## Usage

Skills in `skills/` directory follow the Agent Skills format. Each skill has:
- `SKILL.md` - Main instructions with YAML frontmatter
- `rules/` - Detailed rules (loaded on demand)

## Contributing

When adding new rules:
1. Follow the existing rule template in `rules/_template.md`
2. Include incorrect and correct code examples
3. Explain the "why" not just the "what"
4. Add appropriate priority level
