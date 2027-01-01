---
title: Recon Before Hunting, and Skip What the Compiler Already Rejects
impact: CRITICAL
impactDescription: Points the audit at the routes and patterns that can actually fail, using the docs for the installed version
tags: laravel-rust, audit, recon, route-list, clippy, docs
---

## Recon Before Hunting, and Skip What the Compiler Already Rejects

**Impact: CRITICAL (Points the audit at the routes and patterns that can actually fail, using the docs for the installed version)**

## Why It Matters

- **Risk**: Laravel for Rust is pre-1.0 and changes between 0.x releases. An audit that relies on memory, on Laravel PHP habits or on another Rust framework reports APIs that do not exist and misses the ones that do
- **Impact**: False findings, and real ones dismissed along with them
- **The compiler is already a reviewer**: Some mistakes cannot reach production because they do not compile. Reporting them wastes the owner's time

## Steps

1. **Confirm the stack and version.** `Cargo.toml` depends on `laravel-rust`. Read the exact version from `Cargo.lock`. Some starters do not commit a lock file. Then prefer the version the deployment built with (its lock file or build log); otherwise `cargo generate-lockfile` resolves one, or read the version from the path that step 2 prints. A freshly resolved version is what this checkout would build today, which may not be what production runs, so say which you used.
2. **Read the docs for that version.** The crate bundles its guides in the `docs/` folder of the installed `laravel-rust` package: `ls -d ~/.cargo/registry/src/*/laravel-rust-<version>/docs`, with the version from `Cargo.lock` (for a git dependency, use the `manifest_path` that `cargo metadata --format-version 1` lists for `laravel-rust`). Read `<docs>/documentation.md`, then the guide for each area you audit. The app's `.agents/skills/writing-laravel-rust-apps/scripts/docs-path.mjs` finds the same folder; do not run it, or any script in `.agents/skills/`, without reading it first, since the repository under audit may have changed it.
3. **Map the routes.** `laravel route:list --json` (or `cargo run -- route:list --json`) lists every route as an object with `methods` (an array), `uri`, `handler` and `middleware`, such as `laravel::auth::middleware::Authenticate` and `laravel::session::forgery::PreventRequestForgery`. It does **not** show `scope_bindings`, so read the route files in `src/routes/` for nested routes.
4. **Know the framework's own routes.** These appear in the list and are not findings by themselves:
   - `/_workflow/resume` has no middleware; it checks the signature of each resume and webhook link itself. Anyone holding a link can use it, so sensitive approvals sent this way are candidates for `access-signed-urls`
   - `/broadcasting/auth` runs in the `web` group and authorizes each channel with the callbacks in `src/routes/channels.rs` (see `access-broadcast-channels`)
   - `/up` is the health check; `route:list` does not list it
   - `/api/{fallback}` (since 0.3.0, when the app has API routes) answers unknown API URIs with a JSON `404`; with the default API group, `route:list` shows no middleware for it (global middleware still runs)
5. **Run clippy with extra lints.** The default `cargo clippy` warns about a bare unused `Result` or fake, but not about `unwrap()`, `expect()` or a value dropped with `let _ =`, which are the forms these rules look for. These lints surface candidates for `runtime-panics-and-ignored-results` and `test-bind-fakes`:

```bash
cargo clippy --all-targets -- -W clippy::unwrap_used -W clippy::expect_used -W clippy::let_underscore_must_use
```

6. **Grep for the rest.** Each rule lists its own search. The short list:

| Search | Rule |
|---|---|
| Handlers taking a model (`post: Post`) without `authorize`; `#[validate(authenticated)]` on update forms; `Option<Authenticated<`, `.optional()` | `access-authorize-records` |
| Routes with two `{model}` parameters, `scope_bindings`, `without_scoped_bindings` | `access-scope-nested-bindings` |
| `src/routes/channels.rs`, `channel.private`, `channel.presence` | `access-broadcast-channels` |
| `ValidateSignature`, `has_valid_signature`, `signed_route`, `resume_url`, `webhook_url`, `Resume<` | `access-signed-urls` |
| `AssertSqlSafe`, `db::raw!` with `format!`, user input in `order_by` or `col(..)` | `input-raw-sql` |
| `axum::extract`, `laravel::axum` | `input-laravel-extractors` |
| `client_name`, `client_extension`, `client_content_type`, `store_as`, `File::new`, `File::download` | `input-uploads` |
| `Process::shell`, `client::get(format!`, `client::post(format!` | `input-shell-and-http-urls` |
| `\|safe`, `\|tojson` in `resources/views/`; `Html::raw`, `with_html` in `src/`; `dangerouslySetInnerHTML` in `resources/js/` | `input-template-escaping` |
| `props! {`, `Json(` with a model value; `data! {` whose template outputs the model; `HandleInertiaRequests::share` | `data-serialize-models` |
| `hash::check`, `.throttle(` limits, `ip()` in `rate_limit::` keys or `.by(..)`, registration, password reset, verification and `/confirm-password` routes | `auth-throttle-login` |
| `auth.login(` without `.with_two_factor()`, `TwoFactor<`, `RequirePassword`, `confirm_password` | `auth-two-factor-and-password-confirmation` |
| `auth.tokens()`, `RequireScopes`, `token_can`, `PersonalAccessToken::`, `personal_access_tokens` | `auth-personal-access-tokens` |
| `RequireVerifiedEmail`, `MustVerifyEmail`, `email_verified_at`, `social::` | `auth-verified-email` |
| `APP_DEBUG`, tracked `.env` files, `errors.respond`; `APP_KEY` with `grep -rl` (file names only, so no key value is printed) | `config-debug-and-secrets` |
| `trust_proxies` | `config-trusted-proxies` |
| `PreventRequestForgery`, `except(`, `allow_same_site`, `without_middleware` | `config-csrf-exclusions` |
| `CacheHeaders` | `config-public-cache-headers` |
| `src/config/cors.rs`; `remove::<`, `trust_hosts`, `EncryptCookies::except` in `src/app.rs` | `config-cors-and-global-middleware` |
| `#[job]`, `#[listener]`, `#[schedule::tasks]`, `#[command]`, `#[workflow]` files vs `mod` lines | `background-declare-modules` |
| `#[workflow]` | `background-workflow-replay` |
| `std::fs::`, `std::thread::sleep`, `spawn_blocking` | `runtime-blocking-work` |

## Do Not Report (the compiler or the framework stops these in 0.7.0)

- A `#[laravel::input]` struct validated from a request with no `#[validate(anyone)]`, `#[validate(authenticated)]` or `authorize` hook: it fails to compile
- `PasswordHash`, `RememberToken` or `Encrypted<T>` on a model without `#[serde(skip)]`: `#[model]` rejects it at compile time
- A login handler without `.throttle(..)` on 0.6.0 and later: `attempt` and `validate` limit each login and client network to five tries a minute by default (`auth-throttle-login`). On 0.5.x and earlier it is a finding
- A misspelled policy method or a policy called with the wrong model type in `user.authorize(..)`
- Lazy-loaded relationships: Laravel for Rust never lazy-loads, so classic N+1 through property access cannot happen (a query inside a loop still can)
- `trust_proxies(["*"])` behind a single load balancer that appends the client's address and is the only way in: since 0.2.0, `"*"` ignores the `X-Forwarded-For` entries a client writes itself. On 0.1.x it took the first address, which the client controls, so there it is a finding (`config-trusted-proxies`)
- `Redirect::back()` or `Inertia::back()` sending the user to another site named in a forged `Referer`: both ignore a referrer on another origin. `Inertia::back()` does so since 0.4.0; on earlier versions, check it
- A route with `scope_bindings` whose handler binds the child and the model in the parameter right before it, with no relationship between them: since 0.4.0 it answers `500` instead of binding the child unscoped. A plain parameter in between, as in `/users/{user}/locales/{locale}/tags/{tag}`, still binds the child unscoped, so that one can be a finding (`access-scope-nested-bindings`)

## Incorrect

```markdown
### Findings
- HIGH `src/http/handlers/posts.rs` — `StorePost` has no authorization
  (It has `#[validate(authenticated)]`; without it the crate would not compile.)
- MEDIUM `src/models/user.rs` — `password` may leak in JSON
  (`PasswordHash` cannot be serialized; `#[model]` forces `#[serde(skip)]`.)
- HIGH `/_workflow/resume` has no middleware
  (It is the framework's resume endpoint and checks each link's signature.)
```

## Correct

```markdown
### Scope
- laravel-rust 0.7.0 (Cargo.lock), docs read from the bundled `docs/` for 0.7.0
- 23 routes from `route:list --json`; 3 nested routes read in `src/routes/web.rs`
- `cargo clippy` with `unwrap_used` and `let_underscore_must_use`: 4 candidates

### Confirmed
- HIGH: any signed-in user can edit another user's post (`access-authorize-records`) ...
```

## Why

- **Version-true**: Every API you name in a finding exists in the version the app runs
- **Faster**: The route map and the greps give you the candidates; the compiler list and the framework routes remove the noise

Reference: `<docs>/development.md` (Developing with AI agents) · `<docs>/routing.md` (Listing your routes) · Internal: `audit-verdicts`, `audit-prove-with-tests`
