# Sections

This file defines all sections, their ordering, impact levels, and descriptions.
The section ID (in parentheses) is the filename prefix used to group rules.

---

## 1. Audit Method (audit)

**Impact:** CRITICAL
**Description:** Recon of routes, middleware and registries, what the compiler and framework already reject, verdicts with calibrated severity, and proving findings with a test before reporting them.

## 2. Access Control (access)

**Impact:** CRITICAL
**Description:** Records authorized on every read and write, nested routes scoped to their parent, signed URLs, broadcast channels, and request data bound straight into models.

## 3. Input and Queries (input)

**Impact:** CRITICAL
**Description:** Raw SQL, sort and column names from the request, processes, outbound URLs, template escaping, uploads and file paths.

## 4. Data Exposure (data)

**Impact:** HIGH
**Description:** Models serialized to JSON or Inertia with private columns, and shared props every page sends.

## 5. Authentication (auth)

**Impact:** HIGH
**Description:** Password checks behind the login throttle, two-factor authentication on every sign-in path, email verification on the routes that need it, and API tokens with their scopes.

## 6. Configuration (config)

**Impact:** HIGH
**Description:** Debug mode, error messages and secrets; CSRF exclusions; trusted proxies; CORS and security headers.

## 7. Background Work (background)

**Impact:** HIGH
**Description:** Jobs, listeners and commands that are not registered or act without a user to authorize, and workflow code that repeats on replay.

## 8. Runtime (runtime)

**Impact:** MEDIUM
**Description:** Goroutines and panics that take down the server or outlive the request, and ignored errors that turn failures into success.

## 9. Tests (test)

**Impact:** MEDIUM
**Description:** Proof tests whose fakes are installed and whose clock and data are deterministic.
