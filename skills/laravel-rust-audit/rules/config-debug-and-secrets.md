---
title: Turn Debug Off in Production and Keep APP_KEY Out of Git
impact: HIGH
impactDescription: Stops error pages from showing SQL and request data, and stops a leaked key from opening every cookie
tags: laravel-rust, audit, configuration, debug, secrets, app-key, env
---

## Turn Debug Off in Production and Keep APP_KEY Out of Git

**Impact: HIGH (Stops error pages from showing SQL and request data, and stops a leaked key from opening every cookie)**

## Why It Matters

- **Debug mode**: With `APP_DEBUG=true`, "server errors render a detailed page with the error, its causes, the route, and the request", and JSON errors include the error's type, file and line. `.env.example` turns it on for local development, so a production `.env` copied from it inherits it
- **Custom error formats**: Debug off hides details only in the responses Laravel renders. An `errors.respond(..)` or middleware that writes `error.to_string()` into the body sends the full message, SQL included. Since 0.4.0, `errors::public_message(error)` gives "the client-safe message without developer context or internal failure details outside debug mode"
- **APP_KEY**: Laravel encrypts cookies, including the session cookie, with `APP_KEY`, signs URLs with it (signed routes, email verification links, workflow resume and webhook links), and `laravel::crypt` uses it for stored secrets. A key in Git is a key every reader of the repository has
- **How to find it**: Grep `src/` for `errors.respond`, `response.error()` and `to_string()` on an error inside them. `git ls-files | grep -E '(^|/)\.env'` should list only `.env.example`; `git log --all --name-only --format='%h %s' -G 'APP_KEY[[:space:]]*=[[:space:]]*[^[:space:]#]'` lists the commits that added, changed or removed a non-empty single-line `APP_KEY` value (a quoted value that spans lines changes on lines this search does not see), with their files but not the value. In a test repository it found keys written plain, as `export APP_KEY=`, with spaces around `=`, quoted (`APP_KEY="base64:..."`, as the encryption guide writes it) and raw without `base64:`, and skipped `APP_KEY=` left empty. It can also list lines that hold no key, such as `APP_KEY=""`, so open each hit (`-S` misses a commit that swaps one key for another). Report the commit and file, never the key itself. Production values live outside the repo. Do not open a production `.env` or print a server's environment to check them: ask the owner whether production uses a key that was never committed, and mark the finding **Needs validation** until they confirm

## Incorrect

```ini
# .env committed to Git, or copied from .env.example to the server
APP_ENV=production
APP_DEBUG=true
APP_KEY=base64:J63qRTDLub5NuZvP+kb8YIorGS6qFYHKVo6u7179stY=
```

Tested on laravel-rust 0.5.0 with `APP_DEBUG=true`: a failing query rendered an HTML error page whose title held the full SQL statement, connection and driver. With `APP_DEBUG=false` the JSON body was `{"message":"Server Error"}`, but an `errors.respond` that put `error.to_string()` in the body sent the SQL; with `errors::public_message(error)` it sent `"Server Error"`.

## Correct

```ini
# Set on the server or in the deploy platform, never committed
APP_ENV=production
APP_DEBUG=false
APP_KEY=base64:<generated with laravel key:generate on that environment>
```

New apps already ignore `.env` in `.gitignore`.

A leaked key needs a different rotation from a routine one. The docs' routine rotation copies the old key into `APP_PREVIOUS_KEYS`, and Laravel keeps accepting it: it decrypts with "the current key first, then each previous key", and links signed with it "keep working". Done that way, whoever has the leaked key can still forge cookies and signed URLs. After a leak:

- Before you replace the key, keep the leaked key somewhere private (the re-encryption step below needs it) and back up the database: a value encrypted only with a key you no longer have cannot be decrypted again
- Generate a new key with `laravel key:generate --force`, and run the web servers and workers with the new key only: do **not** list the leaked key in their `APP_PREVIOUS_KEYS`. Every user is signed out and links already sent stop working; that is the point
- If columns hold values encrypted with `laravel::crypt` or `Encrypted<T>`, re-encrypt them with a one-off console command (the encryption guide's "Re-encrypting columns with a new key") that alone runs with the leaked key in `APP_PREVIOUS_KEYS`. Then remove the leaked key everywhere

## Why

- **No free recon**: With debug off, failures show "Server Error"; internal messages stay in your logs
- **A key only the server has**: Cookies, signed URLs and encrypted columns cannot be forged or read from a copy of the repository
- **Severity**: Grade a committed key by what production uses it for: anyone with the repository can decrypt and forge the app's encrypted cookies, forge signed URLs such as verification and resume links, and read values stored with `laravel::crypt`. Password reset links are not signed URLs; the key does not let anyone forge one. Grade debug mode by what its pages showed you (SQL, request data, secrets in error messages) and who can trigger them

Reference: `<docs>/configuration.md` (Debug mode) · `<docs>/errors.md` (Formatting JSON error responses) · `<docs>/encryption.md` · `<docs>/deployment.md` · Internal: `audit-verdicts`
