---
title: Keep the Secure Session Defaults
impact: HIGH
impactDescription: Session fixation, cookie theft by script and cross-site request forgery protections on by default
tags: security, sessions, cookies, csrf, ini, php86
phpVersion: "8.6+"
---

# Keep the Secure Session Defaults

PHP 8.6 turns on three session protections by default. Keep them on, and on older versions set them yourself.

| Setting | Before 8.6 | 8.6 default | Protects against |
|---|---|---|---|
| `session.use_strict_mode` | `0` | `1` | Session fixation: an ID the server never issued is rejected |
| `session.cookie_httponly` | `0` | `1` | Script (XSS) reading the session cookie |
| `session.cookie_samesite` | unset | `Lax` | The cookie riding along on cross-site POSTs (CSRF) |

## Bad Example

```php
<?php

declare(strict_types=1);

// Turning the protections off to make an old integration work
ini_set('session.use_strict_mode', '0');
ini_set('session.cookie_httponly', '0');

// Front-end code reads the session cookie
// document.cookie.match(/PHPSESSID=([^;]+)/)

// A custom handler that accepts any ID it is given and has no validateId()
final class RedisSessionHandler implements SessionHandlerInterface
{
    public function open(string $path, string $name): bool { return true; }
    public function close(): bool { return true; }
    public function read(string $id): string|false { return $this->redis->get("sess:$id") ?: ''; }
    public function write(string $id, string $data): bool { return $this->redis->set("sess:$id", $data); }
    public function destroy(string $id): bool { return (bool) $this->redis->del("sess:$id"); }
    public function gc(int $max): int|false { return 0; }
}
```

## Good Example

```php
<?php

declare(strict_types=1);

// Leave the 8.6 defaults alone. On 8.5 and older set them explicitly (php.ini or bootstrap):
// session.use_strict_mode = 1
// session.cookie_httponly = 1
// session.cookie_samesite = Lax
// session.cookie_secure   = 1   ; HTTPS only

// The front end asks an endpoint for what it needs; it never reads the session cookie

// A custom handler supports strict mode: it says which IDs exist and creates new ones
final class RedisSessionHandler implements SessionHandlerInterface, SessionUpdateTimestampHandlerInterface
{
    // open, close, read, write, destroy, gc as before

    public function validateId(string $id): bool
    {
        return (bool) $this->redis->exists("sess:$id");
    }

    public function updateTimestamp(string $id, string $data): bool
    {
        return (bool) $this->redis->expire("sess:$id", (int) ini_get('session.gc_maxlifetime'));
    }

    public function create_sid(): string
    {
        return session_create_id();
    }
}

// Regenerate the ID when privilege changes
session_regenerate_id(true); // after login
```

## Upgrade checks

- **Cross-site flows**: a payment provider or identity provider (SAML) that POSTs back to your site no longer gets the session cookie with `Lax`. Prefer a token-based callback that does not need the session (verify its signature, look the order up by its reference). If the session is really needed there, set `SameSite=None` with `Secure` for that flow; browsers reject `None` without `Secure`.
- **`session.cookie_secure` is unchanged** (still `0`). On HTTPS sites set it to `1` yourself.
- **Custom save handlers**: with strict mode on, a handler must recognise unknown IDs. 8.6 warns for a `SessionHandlerInterface` class without `create_sid()` and `validateId()`: both "will be required in PHP 9.0".
- **Frameworks**: Laravel and Symfony set their own session cookie flags (Laravel `config/session.php`: `http_only`, `same_site`, `secure`; Symfony `framework.session`: `cookie_httponly`, `cookie_samesite`, `cookie_secure`). Check those values; the PHP defaults matter most for code that calls `session_start()` with PHP's own settings.

## Why

- **Fixation**: Strict mode refuses IDs an attacker planted
- **XSS impact**: An injected script cannot read an HttpOnly cookie
- **CSRF**: `Lax` keeps the cookie off cross-site POSTs
- **Secure by default**: Turning one off should be a reviewed decision, not a fix for a broken callback

Reference: [RFC: Session security defaults](https://wiki.php.net/rfc/session_security_defaults) | [Session security (manual)](https://www.php.net/manual/en/session.security.php) | [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
