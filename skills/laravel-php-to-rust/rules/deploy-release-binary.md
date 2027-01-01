---
title: Deploy a Release Binary, Not a PHP Release Directory
impact: HIGH
impactDescription: Avoids a server that only listens on localhost, missing views and assets, and workers running last week's code
tags: laravel-rust, laravel-php, porting, deployment, workers, scheduler, cloud
---

## Deploy a Release Binary, Not a PHP Release Directory

**Impact: HIGH (Avoids a server that only listens on localhost, missing views and assets, and workers running last week's code)**

## In Laravel PHP

```bash
composer install --no-dev --optimize-autoloader
php artisan migrate --force
php artisan optimize          # config, route and view caches
php artisan storage:link
php artisan queue:restart
npm run build
```

## What Changes

- **Build a binary**: `cargo build --release` and `npm run build`. The app is a compiled program; there is no `optimize`, `config:cache` or `route:cache` to run
- **Ship the files beside it**: deploy `public/`, `resources/views/`, `storage/` and, when the app has translations, `lang/` next to the binary. Views and the Inertia root view are read from disk at runtime, and "Laravel loads your translation files when the application starts" (0.5.0). Tested on laravel-rust 0.7.0: the same binary printed `Tablero` for `lang::get!("Dashboard")` in Spanish when started from the app's directory, and `Dashboard` when started from a directory without `lang/`
- **Assets from a CDN** (0.7.0): PHP's `ASSET_URL` works again: "set `ASSET_URL` both where you run `npm run build` and where your application runs", then upload `public/build` to the CDN as `/build` and keep the manifest on the server
- **Listen on every interface**: "The server listens on `127.0.0.1:8000` by default." In a container, or behind a load balancer on another machine, set `SERVER_HOST=0.0.0.0`
- **Idle connections close after 75 seconds** (since 0.3.0, `SERVER_IDLE_TIMEOUT`): behind nginx or a load balancer that keeps upstream connections open, "keep `SERVER_IDLE_TIMEOUT` above the proxy's upstream idle timeout so the proxy does not reuse a closing connection"
- **Slow request bodies get `408`**: "a request whose body arrives slower than 16 KB per 60 seconds on average fails with a `408` response". Where a PHP app left that limit to nginx or PHP-FPM, set `SERVER_BODY_TIMEOUT` (seconds, `0` turns it off) for clients that upload with long pauses
- **Migrate with the binary**: `./example-app migrate --force`
- **Workers**: run `./example-app queue:work` under systemd or Supervisor, and restart them on every deploy, because "workers keep running the binary they started with"
- **Scheduler**: one cron entry, `* * * * * cd /path && ./example-app schedule:run`
- **Graceful shutdown**: on `SIGTERM` the server stops accepting connections and waits for in-flight requests; "`SERVER_SHUTDOWN_TIMEOUT` controls how long the server waits, defaulting to 20 seconds. Any request still running when the timeout expires receives a `503` response." Keep it shorter than the process manager's kill timeout
- **Build time**: a release build compiles every dependency, so a cold build takes minutes where a PHP deploy takes seconds. Cache `~/.cargo/registry` and `target/` in CI
- **No `storage:link`**: the `public` disk is served at `/storage`
- **Packages**: no auto-discovery or `vendor:publish`; register providers with `with_providers` and override package config in code
- **Laravel Cloud**: the app listens on the address Cloud gives it (no `SERVER_HOST`), and "each environment gets its own `APP_KEY`". You add `cargo build --release` and `npm ci && npm run build` to the build commands and `example-app migrate --force` to the deploy commands. Queues use the `sqs` feature with `QUEUE_CONNECTION=cloud`, and the scheduler is a toggle on the environment

## Incorrect

```bash
# ❌ PHP deploy steps on a Rust app: none of these apply, and the server only accepts local connections
php artisan optimize
php artisan storage:link
./example-app &
```

## Correct

```bash
# ✅ Build, ship the runtime files, migrate, and restart the long-running processes.
# set -e stops at the first failing step, so a failed migration never restarts the services
set -euo pipefail
cargo build --release
npm run build
# copy target/release/example-app, public/, resources/views/, storage/ and lang/ to /srv/example-app
cd /srv/example-app
./example-app migrate --force
systemctl restart example-app example-app-queue   # the server and queue:work, on every deploy
```

```ini
# /etc/systemd/system/example-app.service (the worker unit is the same with `queue:work`)
[Service]
WorkingDirectory=/srv/example-app
Environment=APP_ENV=production SERVER_HOST=0.0.0.0
ExecStart=/srv/example-app/example-app
Restart=always
KillSignal=SIGTERM
```

`WorkingDirectory` matters: "Laravel looks for these directories in the directory your application starts from", and `.env` is read from there too.

## Why

- **Nothing to cache**: configuration and routes are compiled into the binary or loaded at start-up, and outside debug mode "Laravel compiles each view the first time it is rendered and caches it until the application restarts", so the PHP cache commands have no counterpart. A start-up alone does not render every template, so a broken view still shows up on its first request
- **Fresh code everywhere**: the web process and every worker run the new binary after the deploy

Reference: `<docs>/deployment.md` · `<docs>/installation.md` · `<docs>/templates.md` (Serving assets from a CDN) · `<docs>/localization.md` (Writing translations) · `<docs>/queues.md` (Running the worker) · `<docs>/scheduling.md` · `<docs>/packages.md` · Internal: `async-jobs-and-queues`, `data-migrations`
