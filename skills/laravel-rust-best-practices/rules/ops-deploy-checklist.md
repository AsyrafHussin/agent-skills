---
title: Deploy a Release Build, and Restart Every Long-Running Process
impact: MEDIUM
impactDescription: Prevents debug pages in production, workers running the old binary, and requests cut off mid-flight on restart
tags: laravel-rust, rust, deployment, release, systemd, workers, shutdown
---

## Deploy a Release Build, and Restart Every Long-Running Process

**Impact: MEDIUM (Prevents debug pages in production, workers running the old binary, and requests cut off mid-flight on restart)**

## Why It Matters

- **Release build, debug off**: "always deploy a release build", and "Always set `APP_DEBUG` to `false` in production"; debug pages show the error, the route and the request to anyone
- **Translations ship too**: "Laravel loads your translation files when the application starts", from `lang/` in the base path. Deploy `lang/` with the binary: "If the directory is missing, your application still starts, but it shows your text in English"
- **`ASSET_URL`** (since 0.7.0): when the environment sets it, "your pages now load their built Vite assets from that URL". Upload `public/build` to the CDN before the new release starts, with `ASSET_URL` set where `npm run build` runs too, and keep the manifest on the server; or remove the variable. Tested on laravel-rust 0.7.0: with `ASSET_URL=https://cdn.example.com`, the page's script tag pointed at `https://cdn.example.com/build/assets/..`
- **Runtime files**: deploy `public/` and `resources/views/` next to the binary, with a writable `storage/` that stays on the server between deploys (copying a local `storage/` over it replaces its logs and files), and start it from that directory (`WorkingDirectory=`) or set `APP_BASE_PATH` in the process manager. Keep uploads on S3 or Cloud storage, not local `storage/`
- **Every process runs the code it started with**: "A worker runs the code it was compiled with, so restart your workers on every deploy, just as you restart the server." `queue:restart` signals through the default cache store, so use a shared store
- **Graceful shutdown**: on `SIGTERM` the server waits for in-flight requests; "`SERVER_SHUTDOWN_TIMEOUT` ... defaulting to 20 seconds. Any request still running when the timeout expires receives a `503` response. Keep this value shorter than your process manager's kill grace period." For workers: "Set your supervisor's stop timeout to more than twice your longest job's `timeout`"
- **Behind a proxy**: the server closes a connection that sends no request for 75 seconds (`SERVER_IDLE_TIMEOUT`, `0` turns it off). "If a reverse proxy or load balancer sits in front of your server, keep `SERVER_IDLE_TIMEOUT` above the proxy's upstream idle timeout so the proxy does not reuse a closing connection"
- **Slow uploads**: "a request whose body arrives slower than 16 KB per 60 seconds on average fails with a `408` response". If clients upload large files over slow networks, raise `SERVER_BODY_TIMEOUT` (seconds; `0` turns it off)
- **Production settings**: at least `APP_KEY` (its own key, not your machine's), `APP_URL`, `DATABASE_URL` and `APP_DEBUG=false`, for the services and for CLI commands such as `migrate`
- **Migrations once**: run `migrate --force` from one server only, and restart only if it succeeds. Apps with sub-minute scheduled tasks also run `schedule:interrupt` on deploy
- **Health**: point load balancer checks at `/up`, which "responds with a `200` once your application has started"

## Incorrect

```bash
# ❌ A debug build, run in the foreground from wherever the shell is, workers never restarted
cargo build
APP_DEBUG=true ./target/debug/example-app
```

## Correct

```bash
# ✅ Build, ship, migrate once, restart the server and the workers
cargo build --release
npm run build
# copy target/release/example-app, public/, resources/views/ and lang/ to /srv/example-app
# (its storage/ stays in place: the app writes there, so do not overwrite it)
cd /srv/example-app && ./example-app migrate --force && systemctl restart example-app example-app-queue
```

```ini
# /etc/systemd/system/example-app.service (the worker unit runs `queue:work`, with TimeoutStopSec above 2x the longest job timeout)
[Service]
WorkingDirectory=/srv/example-app
Environment=APP_ENV=production APP_DEBUG=false SERVER_HOST=0.0.0.0
ExecStart=/srv/example-app/example-app
Restart=always
KillSignal=SIGTERM
TimeoutStopSec=30
```

## Why

- **Every process runs the new code** after a deploy
- **Restarts are graceful**: in-flight requests get up to `SERVER_SHUTDOWN_TIMEOUT` to finish (run several instances and restart them in turn for no gap at all)

For porting a Laravel PHP deployment, `laravel-php-to-rust` covers the PHP steps that no longer apply.

Reference: `<docs>/deployment.md` (Building for production, Running the server, Stopping gracefully, Health checks, Limiting connections, Queue workers and the scheduler) · `<docs>/configuration.md` (The base path) · `<docs>/queues.md` (Running workers in production) · `<docs>/localization.md` (Writing translations) · `<docs>/templates.md` (Serving assets from a CDN) · Internal: `ops-cargo-features-and-drivers`
