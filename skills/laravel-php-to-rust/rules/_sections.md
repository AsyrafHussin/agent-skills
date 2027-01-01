# Sections

This file defines all sections, their ordering, impact levels, and descriptions.
The section ID (in parentheses) is the filename prefix used to group rules.

---

## 1. Porting Method (port)

**Impact:** CRITICAL
**Description:** How to port a Laravel PHP app feature by feature against the docs for the installed version, and which Laravel PHP features have no equivalent and what replaces them.

## 2. Data (data)

**Impact:** CRITICAL
**Description:** Eloquent models as typed structs, mass assignment and PATCH writes, queries, relationships without lazy loading, forward-only migrations, factories and seeders, and replacements for soft deletes, global scopes and observers.

## 3. HTTP (http)

**Impact:** HIGH
**Description:** Routes and controllers, form requests and validation rules, handler arguments and the request body, responses and errors, middleware, sessions and cookies.

## 4. Authentication and Authorization (auth)

**Impact:** HIGH
**Description:** The Auth facade, guards, login throttling and auth pages, Fortify two-factor login and password confirmation, Sanctum tokens and abilities, gates and policies, password resets, hashing and email verification.

## 5. Application Services (app)

**Impact:** HIGH
**Description:** Configuration, env and the container without facades; cache, storage, the HTTP client and processes; Artisan commands, logging and time.

## 6. Background Work (async)

**Impact:** HIGH
**Description:** Jobs and queues, events, listeners and the schedule, mail, notifications and broadcasting.

## 7. Tests (test)

**Impact:** HIGH
**Description:** Pest and PHPUnit tests ported to `#[laravel::test]`, and what fakes and `acting_as` skip.

## 8. Deployment (deploy)

**Impact:** HIGH
**Description:** Shipping a release binary with its runtime files, workers and scheduler instead of a PHP release directory.

## 9. Views (view)

**Impact:** MEDIUM
**Description:** Blade to MiniJinja templates, and Inertia props whose helpers changed meaning.
