---
title: Never Pass Request Input to process.Shell
impact: CRITICAL
impactDescription: Prevents running commands on the server through a shell line or an argument read as an option
tags: laravel-go, audit, command-injection, processes, shell
---

## Never Pass Request Input to process.Shell

**Impact: CRITICAL (Prevents running commands on the server through a shell line or an argument read as an option)**

## Why It Matters

- **Risk**: `process.Run` is safe by design: "No shell runs in between, so the program receives each argument exactly as you wrote it." `process.Shell` "runs a command line with the system's shell, which is `sh -c` on Unix and `cmd /C` on Windows", and the docs warn "Never build a shell command from user input." `process.Run(ctx, "sh", "-c", line)` is the same hole. Even with `Run`, a value that starts with `-` is read as an option by most programs
- **Impact**: The attacker runs any command as the app's OS user: reads `.env` and the database, or installs a backdoor
- **How to find it**: `grep -rnE '\.?(Shell|StartShell)\(|"(sh|bash|zsh)", *"-c"|"cmd", *"/C"' --include=*.go .` and report every command line built from a variable you can trace to the request or the database. Then read each `process.Run` and `process.Start`: if a request value is an argument, check that it cannot start with `-` or that the program is told where options end (`-e`, `--`)
- **Tested on go.laravel.com v0.4.0**: against the Incorrect handler, `?term=x' /dev/null; id; echo '` returned the output of `id` (`uid=...`). Against the Correct handler it returned `0`, and an invalid pattern (`[`, grep's exit code `2`) returned `500`. Through `Run` without `-e`, `?term=--version` printed grep's version instead of a count; with `-e` it returned `0`. A user who is not an admin got `403`

## Incorrect

```go
package logs

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/process"
	"go.laravel.com/web"

	"app/models"
)

type CountQuery struct {
	Term string `json:"term"`
}

func searchLogs(_ context.Context, user *models.User) error {
	return auth.Allow(user.IsAdmin)
}

// ❌ The term is pasted into a shell command line
func Count(r *web.Request) *web.Response {
	if err := auth.Authorize(r, searchLogs); err != nil {
		return web.Fail(err)
	}
	q, err := r.Query[CountQuery]()
	if err != nil {
		return web.Fail(err)
	}

	res, err := process.Shell(r, "grep -c '"+q.Term+"' storage/logs/laravel.log")
	if err != nil {
		return web.Fail(err)
	}

	return web.Text(res.Output)
}
```

## Correct

```go
package logs

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/process"
	"go.laravel.com/web"

	"app/models"
)

type CountQuery struct {
	Term string `json:"term"`
}

func searchLogs(_ context.Context, user *models.User) error {
	return auth.Allow(user.IsAdmin)
}

// ✅ No shell, and -e keeps a term that starts with - from being read as an option
func Count(r *web.Request) *web.Response {
	if err := auth.Authorize(r, searchLogs); err != nil {
		return web.Fail(err)
	}
	q, err := r.Query[CountQuery]()
	if err != nil {
		return web.Fail(err)
	}

	res, err := process.Run(r, "grep", "-c", "-e", q.Term, "storage/logs/laravel.log")
	if err == nil && res.ExitCode != 0 && res.ExitCode != 1 { // 1 only means no line matched
		err = res.EnsureSuccessful()
	}
	if err != nil {
		return web.Fail(err)
	}

	return web.Text(res.Output)
}
```

## Why

- **No shell parses the term**: it reaches `grep` as one argument, so quotes and `;` are only text. The docs: "Pass user input to `Run` as an argument instead, where it stays one argument whatever it contains."
- **`-e` marks the next argument as the pattern**, so `--version` is searched for, not run. Other programs use `--` or their own syntax; check each one
- **If a command needs a shell feature** (a pipe, a glob), keep the shell line a constant with no request input in it

Reference: `<docs>/processes.md` (Running processes, Shell commands) · Internal: `audit-prove-with-tests`
