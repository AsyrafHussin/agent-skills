---
title: Deploy One Binary, and Move Worker Flags onto the Jobs
impact: HIGH
impactDescription: Prevents a queue worker that exits on every start, deploy scripts that call artisan commands that do not exist, and workers left running the old build
tags: laravel-go, laravel-php, porting, deployment, binary, queue-worker, systemd, scheduler, artisan
---

## Deploy One Binary, and Move Worker Flags onto the Jobs

**Impact: HIGH (Prevents a queue worker that exits on every start, deploy scripts that call artisan commands that do not exist, and workers left running the old build)**

## In Laravel PHP

```php
// deploy.sh, run on the server for each release
// php artisan down
// composer install --no-dev --optimize-autoloader
// php artisan migrate --force
// php artisan optimize          (config:cache, route:cache, view:cache)
// php artisan storage:link
// php artisan queue:restart
// php artisan up
//
// /etc/supervisor/conf.d/worker.conf
// command=php /srv/app/artisan queue:work --tries=3 --timeout=90 --backoff=10

class ImportFeed implements ShouldQueue
{
    public function __construct(public int $feedId) {}
    public function handle(): void { /* ... */ }
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `composer install --no-dev`, upload the source | `npm run build`, then `go build -o app .` (`GOOS=linux GOARCH=amd64` to cross-compile) |
| a release directory with `vendor/` | one binary (code, migrations, seeders and views built in) plus `public/`, `storage/` and, with SSR, `bootstrap/ssr/` |
| php-fpm behind nginx | `./app` under a process manager; `SERVER_HOST=0.0.0.0` in a container |
| `php artisan optimize`, `config:cache`, `route:cache`, `view:cache` | none; drop them from the deploy script |
| `php artisan storage:link` | none; the `public` disk is served at `/storage` (a route, `GET\|HEAD\|PUT /storage/{path...}` named `storage.public`) |
| `php artisan down`, `php artisan up` | none; take the app offline at the load balancer or hosting platform |
| `php artisan migrate --force` | `./app migrate --force` |
| `queue:work --tries=3 --timeout=90 --backoff=10` | `./app queue:work`; `Tries`, `Timeout` and `Backoff` in the job's `JobOptions` |
| `php artisan queue:restart` | `./app queue:restart`, with a shared cache store |
| `* * * * * php artisan schedule:run` | `* * * * * cd /path/to/app && ./app schedule:run`; `./app schedule:interrupt` after a deploy with sub-minute tasks |
| php-fpm graceful reload | `SERVER_SHUTDOWN_TIMEOUT` (20 seconds by default) a little below the process manager's kill timeout |
| nginx `client_body_timeout` for slow uploads | `SERVER_BODY_TIMEOUT` (60 seconds by default), in seconds |

- **Build once, copy the binary**: "Your application compiles to a single binary, with your migrations, seeders, and views built in." There is no autoloader or config cache to warm; deploying is "replace the binary and restart the process"
- **Worker flags moved to the job**: `queue:work` has `--queue`, `--concurrency`, `--sleep`, `--max-jobs`, `--max-time` and `--stop-when-empty`, and no `--tries`, `--timeout` or `--backoff`. An unknown flag makes the worker exit before it takes a job, so a supervisor restarts it in a loop and the queue never drains. Retries default to one attempt ("By default, a job that returns an error or panics is attempted once and not retried"), so each job that relied on `--tries` needs `JobOptions` (`async-jobs-and-queues`)
- **`Timeout` cancels the attempt instead of killing the worker**: On PHP, when the PCNTL extension is available, a job that runs past `--timeout` kills the worker process by default. In Go, "When a job exceeds its `Timeout`, the worker ends the attempt's `ctx` and fails the attempt with a `*queue.TimeoutError`. Go can't stop a goroutine from outside", so a job that ignores `ctx` keeps running past its timeout. Pass `ctx` to every query and request in `Handle`
- **Restart workers on every deploy**: "A worker runs the code it was built with, so restart your workers on every deploy, as you restart the server." `queue:restart` reaches the workers only through a shared store: "Restart signals are coordinated through your default cache store, so use a shared store like `database` or `redis`." With `memory` it warns and still exits 0, so a deploy script does not notice
- **No maintenance mode**: "Laravel no longer has a maintenance mode." Laravel for Go removed the `down` and `up` commands; "To take an application offline during a deploy, use your load balancer or hosting platform instead." Drop `down` and `up` from the deploy script: each now exits with status 2 as an unknown command
- **Slow request bodies are cut off**: the server "ends a request whose body stops arriving for 60 seconds". If clients upload large files over slow networks, raise `SERVER_BODY_TIMEOUT`
- **`ASSET_URL` carried over from the PHP `.env` now applies**: since v0.7.0, "If your environment sets `ASSET_URL`, your pages now load their built Vite assets from that URL." Upload `public/build` to that CDN as part of the deploy, or remove the variable (from the upgrade guide; not run here)
- **Settings are read at startup**: a changed `.env` or environment variable takes effect when the process restarts
- **Production environment**: set `APP_ENV=production`, `APP_DEBUG=false`, a production `APP_KEY` (`./app key:generate --show`), `APP_URL` and `DATABASE_URL`. "Always set `APP_DEBUG` to `false` in production"
- **Uploads**: "A local `storage/` directory belongs to one server, and many hosts erase it on every deploy." Use an S3-compatible or Cloud disk for files users upload
- **Tested on go.laravel.com v0.7.0**: with one `ImportFeed` job on the database queue, `queue:work --tries=3 --timeout=90 --stop-when-empty` exited with code 2 and an `unexpected argument` error naming `--tries`, and the job stayed in `jobs`; `queue:work --stop-when-empty` with the Correct job exited 0 and emptied `jobs`. `optimize`, `config:cache`, `route:cache`, `view:cache`, `storage:link`, `tinker`, `migrate:rollback`, `down` and `up` each exited with code 2, with error output whose first line is ``unknown command `<name>` ``. With `CACHE_STORE=memory`, `queue:restart` exited 0, and its whole error output was "Cache store `memory` only reaches this process. Set `CACHE_STORE` to a shared store, such as `database`." followed by `Restart signal sent.`. A file stored under `storage/app/public` was served at `/storage/<path>`, and `route:list` showed `GET|HEAD|PUT  /storage/{path...}  storage.public`. No server was started and no real deploy was run, so the build, shutdown, `SERVER_BODY_TIMEOUT` and `SERVER_HOST` rows rest on the docs

## Incorrect

```ini
# /etc/systemd/system/app-worker.service, with the flags of the PHP worker
[Service]
WorkingDirectory=/srv/app
# ❌ queue:work has no --tries, --timeout or --backoff: it exits with status 2 on every start
ExecStart=/srv/app/app queue:work --tries=3 --timeout=90 --backoff=10
Restart=always
```

## Correct

```go
package deploy

import (
	"context"
	"time"

	"go.laravel.com/queue"
)

type ImportFeed struct {
	FeedID int64 `json:"feed_id"`
}

// ✅ --tries=3 --timeout=90 --backoff=10 move from the worker's command line onto the job;
// the worker runs as plain `./app queue:work`
func (ImportFeed) JobOptions() queue.Options {
	return queue.Options{
		Tries:   3,
		Timeout: 90 * time.Second,
		Backoff: []time.Duration{10 * time.Second},
	}
}

func (j ImportFeed) Handle(ctx context.Context) error {
	return nil
}
```

```ini
# /etc/systemd/system/app-worker.service
[Service]
WorkingDirectory=/srv/app
ExecStart=/srv/app/app queue:work --concurrency=4
Restart=always
KillSignal=SIGTERM
# More than twice the longest job's Timeout, so a timed-out job can still run Failed
TimeoutStopSec=200
```

The deploy script becomes: build (`npm run build`, `go build -o app .`), copy the binary and `public/`, `./app migrate --force`, restart the server, `./app queue:restart`. `Handle` here stands for the import; give the job a real body and list it in `jobs.All`.

Reference: `<docs>/deployment.md` (Building for production, What goes on the server, Environment configuration, Running the server, Limiting connections, Stopping gracefully, Running migrations, Queue workers and the scheduler) · `<docs>/queues.md` (Retries and timeouts, Worker options, Running workers in production, Restarting workers) · `<docs>/filesystem.md` (The public disk) · `<docs>/upgrade.md` (Behavioral changes and optional cleanups) · Internal: `async-jobs-and-queues`, `port-missing-features`, `app-config-env-services`, `app-cache-storage-http`
